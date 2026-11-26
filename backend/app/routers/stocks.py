from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Stock, Transaction
from app.routers.helpers import (
    build_portfolio_summary,
    get_default_near_best_pct,
    serialize_stock,
)
from app.schemas import PortfolioSummary, StockOut, StockUpdate, TransactionOut
from app.services.alert_engine import scan_and_dispatch_alerts
from app.services.market_data import (
    apply_snapshot_to_stock,
    fetch_snapshots_batch,
    fetch_symbol_snapshot,
)
from app.services.symbol_mapper import normalize_symbol_input

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


@router.get("/summary", response_model=PortfolioSummary)
def get_portfolio_summary(db: Session = Depends(get_db)):
    return build_portfolio_summary(db)


@router.get("", response_model=list[StockOut])
def list_stocks(
    zone: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    default_near = get_default_near_best_pct(db)
    stocks = db.query(Stock).order_by(Stock.company_name.asc()).all()
    items = [serialize_stock(s, default_near) for s in stocks]
    if zone:
        items = [i for i in items if i.zone_status == zone.upper()]
    return items


@router.get("/{stock_id}", response_model=dict)
def get_stock_detail(stock_id: int, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter(Stock.id == stock_id).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found.")
    default_near = get_default_near_best_pct(db)
    txs = (
        db.query(Transaction)
        .filter(Transaction.stock_id == stock.id)
        .order_by(Transaction.id.desc())
        .all()
    )
    return {
        "stock": serialize_stock(stock, default_near),
        "transactions": [TransactionOut.model_validate(t) for t in txs],
    }


@router.patch("/{stock_id}", response_model=StockOut)
def update_stock(
    stock_id: int,
    payload: StockUpdate,
    db: Session = Depends(get_db),
):
    stock = db.query(Stock).filter(Stock.id == stock_id).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found.")

    symbol_changed = False
    if payload.symbol is not None:
        exchange = payload.exchange or stock.exchange or "NSE"
        norm_sym = normalize_symbol_input(payload.symbol, exchange)
        if norm_sym != stock.symbol:
            stock.symbol = norm_sym or None
            stock.exchange = "BSE" if norm_sym.endswith(".BO") else "NSE"
            symbol_changed = True
    elif payload.exchange is not None:
        stock.exchange = payload.exchange.upper()

    if payload.lowest_buy_price is not None:
        stock.lowest_buy_price = payload.lowest_buy_price
    if payload.highest_buy_price is not None:
        stock.highest_buy_price = payload.highest_buy_price
    if payload.avg_buy_price is not None:
        stock.avg_buy_price = payload.avg_buy_price
    if payload.quantity is not None:
        stock.quantity = payload.quantity
        stock.invested_amount = round(stock.quantity * stock.avg_buy_price, 2)
    if payload.target_price is not None:
        stock.target_price = payload.target_price
    if payload.near_best_pct is not None:
        stock.near_best_pct = payload.near_best_pct

    if symbol_changed and stock.symbol:
        snap = fetch_symbol_snapshot(stock.symbol)
        if snap:
            apply_snapshot_to_stock(stock, snap)

    db.commit()
    db.refresh(stock)
    return serialize_stock(stock, get_default_near_best_pct(db))


@router.delete("/{stock_id}")
def delete_stock(stock_id: int, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter(Stock.id == stock_id).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found.")
    db.delete(stock)
    db.commit()
    return {"deleted": True, "stock_id": stock_id}


@router.post("/refresh-prices", response_model=dict)
async def refresh_prices(
    stock_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Stock).filter(Stock.symbol.isnot(None))
    if stock_id is not None:
        query = query.filter(Stock.id == stock_id)
    stocks = query.all()

    symbols = [s.symbol for s in stocks if s.symbol]
    if not symbols:
        return {"refreshed": 0, "total_with_symbols": 0, "alerts_sent": 0}

    snapshots = fetch_snapshots_batch(symbols)
    refreshed = 0
    for s in stocks:
        if s.symbol and s.symbol in snapshots:
            apply_snapshot_to_stock(s, snapshots[s.symbol])
            refreshed += 1

    db.commit()

    alert_res = await scan_and_dispatch_alerts(db, ignore_cooldown=False, use_gemma=True)
    return {
        "refreshed": refreshed,
        "total_with_symbols": len(stocks),
        "alerts_triggered": alert_res["triggered_count"],
        "alerts_sent": alert_res["sent_count"],
    }

