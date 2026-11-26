from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AppSettings, Stock, Transaction, UploadBatch
from app.routers.helpers import get_default_near_best_pct, serialize_stock
from app.schemas import UploadBatchOut, UploadResponse
from app.services.alert_engine import ensure_default_best_buy_rules, scan_and_dispatch_alerts
from app.services.groww_parser import generate_sample_groww_workbook, parse_groww_report
from app.services.market_data import apply_snapshot_to_stock, fetch_snapshots_batch
from app.services.symbol_mapper import normalize_company_name, resolve_stock_symbol

router = APIRouter(prefix="/api/uploads", tags=["uploads"])


def _find_existing_stock(
    db: Session,
    isin: str | None,
    symbol: str | None,
    company_name: str,
) -> Stock | None:
    if isin:
        found = db.query(Stock).filter(Stock.isin == isin.strip().upper()).first()
        if found:
            return found
    if symbol:
        found = db.query(Stock).filter(Stock.symbol == symbol.strip().upper()).first()
        if found:
            return found

    target_norm = normalize_company_name(company_name)
    for candidate in db.query(Stock).all():
        if normalize_company_name(candidate.company_name) == target_norm:
            return candidate
    return None


@router.post("/groww", response_model=UploadResponse)
async def upload_groww_report(
    file: UploadFile = File(...),
    sync_prices: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    filename = file.filename or "groww_report.xlsx"
    if not filename.lower().endswith((".xlsx", ".xls", ".csv")):
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Please upload an .xlsx, .xls, or .csv Groww report.",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        parsed = parse_groww_report(raw_bytes, filename)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Failed to parse Excel/CSV file: {exc}") from exc

    app_cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    auto_alerts = app_cfg.auto_create_best_buy_alerts if app_cfg else True
    default_near = get_default_near_best_pct(db)

    batch = UploadBatch(
        filename=filename,
        report_type=parsed.report_type,
        rows_parsed=parsed.rows_parsed,
        stocks_upserted=0,
        notes="; ".join(parsed.warnings) if parsed.warnings else None,
    )
    db.add(batch)
    db.flush()

    upserted_stocks: list[Stock] = []
    warnings = list(parsed.warnings)

    for item in parsed.stocks:
        resolved = resolve_stock_symbol(
            company_name=item.company_name,
            isin=item.isin,
            explicit_symbol=item.explicit_symbol,
            allow_online_lookup=True,
        )
        clean_isin = item.isin.strip().upper() if item.isin else None

        existing = _find_existing_stock(db, clean_isin, resolved.symbol, item.company_name)
        if existing:
            if clean_isin and not existing.isin:
                existing.isin = clean_isin
            if resolved.symbol and not existing.symbol:
                existing.symbol = resolved.symbol
                existing.exchange = resolved.exchange
            existing.quantity = item.quantity
            existing.avg_buy_price = item.avg_buy_price
            existing.lowest_buy_price = round(
                min(existing.lowest_buy_price, item.lowest_buy_price), 4
            )
            if item.highest_buy_price:
                existing.highest_buy_price = round(
                    max(existing.highest_buy_price or 0.0, item.highest_buy_price), 4
                )
            existing.invested_amount = item.invested_amount
            stock_obj = existing
        else:
            stock_obj = Stock(
                isin=clean_isin,
                company_name=item.company_name,
                symbol=resolved.symbol,
                exchange=resolved.exchange,
                quantity=item.quantity,
                avg_buy_price=item.avg_buy_price,
                lowest_buy_price=item.lowest_buy_price,
                highest_buy_price=item.highest_buy_price,
                invested_amount=item.invested_amount,
                near_best_pct=default_near,
            )
            db.add(stock_obj)
            db.flush()

        if not stock_obj.symbol:
            warnings.append(
                f"Could not auto-detect NSE/BSE symbol for '{stock_obj.company_name}'. Edit its symbol in the dashboard to track live prices."
            )

        # Save transaction history avoiding duplicates
        for tx in item.transactions:
            dup = (
                db.query(Transaction)
                .filter(
                    Transaction.stock_id == stock_obj.id,
                    Transaction.order_type == tx.order_type,
                    Transaction.quantity == tx.quantity,
                    Transaction.price == tx.price,
                    Transaction.trade_date == tx.trade_date,
                )
                .first()
            )
            if not dup:
                db.add(
                    Transaction(
                        stock_id=stock_obj.id,
                        batch_id=batch.id,
                        order_type=tx.order_type,
                        quantity=tx.quantity,
                        price=tx.price,
                        trade_date=tx.trade_date,
                        order_id=tx.order_id,
                    )
                )

        if auto_alerts:
            ensure_default_best_buy_rules(db, stock_obj, tolerance_pct=default_near)

        upserted_stocks.append(stock_obj)

    batch.stocks_upserted = len(upserted_stocks)
    db.commit()

    if sync_prices:
        symbols = [s.symbol for s in upserted_stocks if s.symbol]
        if symbols:
            snapshots = fetch_snapshots_batch(symbols)
            for s in upserted_stocks:
                if s.symbol and s.symbol in snapshots:
                    apply_snapshot_to_stock(s, snapshots[s.symbol])
            db.commit()
            await scan_and_dispatch_alerts(db, ignore_cooldown=False, use_gemma=True)

    for s in upserted_stocks:
        db.refresh(s)

    return UploadResponse(
        batch=UploadBatchOut.model_validate(batch),
        stocks=[serialize_stock(s, default_near) for s in upserted_stocks],
        warnings=warnings,
    )


@router.get("/batches", response_model=list[UploadBatchOut])
def list_upload_batches(db: Session = Depends(get_db)):
    return (
        db.query(UploadBatch)
        .order_by(UploadBatch.created_at.desc())
        .limit(30)
        .all()
    )


@router.get("/sample")
def download_sample_groww_excel():
    data = generate_sample_groww_workbook()
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="sample_groww_order_history.xlsx"'
        },
    )

