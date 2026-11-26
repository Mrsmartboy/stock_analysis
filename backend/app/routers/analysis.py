from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Stock
from app.routers.helpers import (
    build_portfolio_summary,
    get_default_near_best_pct,
    serialize_stock,
)
from app.schemas import AnalysisResponse, ChatRequest
from app.services.gemma_service import (
    analyze_portfolio,
    analyze_portfolio_entry_rankings,
    analyze_single_stock,
    analyze_stock_entry_advice,
    chat_about_portfolio,
)
from app.services.market_data import fetch_stock_news

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


def _portfolio_context(db: Session) -> tuple[dict, list[dict]]:
    default_near = get_default_near_best_pct(db)
    summary = build_portfolio_summary(db).model_dump(mode="json")
    stocks = [serialize_stock(s, default_near).model_dump(mode="json") for s in db.query(Stock).all()]
    return summary, stocks


@router.post("/portfolio", response_model=AnalysisResponse)
async def run_portfolio_analysis(db: Session = Depends(get_db)):
    summary, stocks = _portfolio_context(db)
    if not stocks:
        raise HTTPException(
            status_code=400,
            detail="No stocks found. Upload a Groww Excel report before running AI analysis.",
        )

    try:
        text = await analyze_portfolio(summary, stocks)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI request failed: {exc}") from exc

    return AnalysisResponse(
        analysis=text,
        model="AI",
        generated_at=datetime.now(timezone.utc),
    )


@router.post("/stock/{stock_id}", response_model=AnalysisResponse)
async def run_stock_analysis(stock_id: int, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter(Stock.id == stock_id).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found.")

    default_near = get_default_near_best_pct(db)
    payload = serialize_stock(stock, default_near).model_dump(mode="json")

    try:
        text = await analyze_single_stock(payload)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI request failed: {exc}") from exc

    now = datetime.now(timezone.utc)
    stock.ai_summary = text
    stock.ai_updated_at = now
    db.commit()

    return AnalysisResponse(
        analysis=text,
        model="AI",
        generated_at=datetime.now(timezone.utc),
    )


@router.post("/stock/{stock_id}/entry-advice")
async def get_entry_advice(stock_id: int, db: Session = Depends(get_db)):
    """Fetch recent news + generate AI-powered best entry price advice for an owned stock."""
    stock = db.query(Stock).filter(Stock.id == stock_id).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found.")
    if not stock.symbol:
        raise HTTPException(
            status_code=422,
            detail="Stock has no NSE/BSE symbol set. Edit the stock and add a symbol (e.g. RELIANCE.NS) first.",
        )

    default_near = get_default_near_best_pct(db)
    stock_dict = serialize_stock(stock, default_near).model_dump(mode="json")
    news = fetch_stock_news(stock.symbol, company_name=stock.company_name)

    try:
        advice = await analyze_stock_entry_advice(stock_dict, news)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI request failed: {exc}") from exc

    now = datetime.now(timezone.utc)
    stock.ai_summary = advice
    stock.ai_updated_at = now
    db.commit()

    return {"advice": advice, "news": news, "generated_at": now.isoformat()}


@router.post("/entry-overview")
async def run_entry_overview(db: Session = Depends(get_db)):
    """Rank portfolio into Best Price to Enter (biggest drop vs avg) and Worst Price to Enter, with live news."""
    default_near = get_default_near_best_pct(db)
    all_stocks = [
        serialize_stock(s, default_near).model_dump(mode="json")
        for s in db.query(Stock).all()
    ]
    tracked = [
        s
        for s in all_stocks
        if s.get("last_price") is not None and s.get("pct_vs_avg_buy") is not None
    ]
    if not tracked:
        raise HTTPException(
            status_code=400,
            detail="No stocks with live prices found. Upload your report and click Sync Live Prices first.",
        )

    best_candidates = sorted(tracked, key=lambda x: x["pct_vs_avg_buy"])[:6]
    worst_candidates = sorted(
        tracked, key=lambda x: x["pct_vs_avg_buy"], reverse=True
    )[:4]

    target_stocks = {s["id"]: s for s in (best_candidates + worst_candidates)}
    news_by_symbol: dict[str, list[dict]] = {}

    def _load_news(item: dict) -> tuple[str, list[dict]]:
        sym = item.get("symbol") or item["company_name"]
        items = fetch_stock_news(sym, company_name=item["company_name"], max_items=3)
        return sym, items

    with ThreadPoolExecutor(max_workers=6) as pool:
        for sym, items in pool.map(_load_news, target_stocks.values()):
            news_by_symbol[sym] = items

    def _compact(item: dict) -> dict:
        sym = item.get("symbol") or item["company_name"]
        return {
            "symbol": item.get("symbol"),
            "company_name": item.get("company_name"),
            "avg_buy_price": item.get("avg_buy_price"),
            "lowest_buy_price": item.get("lowest_buy_price"),
            "highest_buy_price": item.get("highest_buy_price"),
            "last_price": item.get("last_price"),
            "pct_vs_avg_buy": item.get("pct_vs_avg_buy"),
            "price_drop_vs_avg": item.get("price_drop_vs_avg"),
            "week52_low": item.get("week52_low"),
            "week52_high": item.get("week52_high"),
            "dma_20": item.get("dma_20"),
            "dma_50": item.get("dma_50"),
            "dma_200": item.get("dma_200"),
            "rsi_14": item.get("rsi_14"),
            "recent_news": [
                {
                    "title": n.get("title", ""),
                    "publisher": n.get("publisher", ""),
                    "published": n.get("published", ""),
                }
                for n in news_by_symbol.get(sym, [])[:2]
            ],
        }

    best_payload = [_compact(s) for s in best_candidates]
    worst_payload = [_compact(s) for s in worst_candidates]

    try:
        analysis = await analyze_portfolio_entry_rankings(best_payload, worst_payload)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"AI request failed: {str(exc) or type(exc).__name__}",
        ) from exc

    return {
        "analysis": analysis,
        "best_candidates": best_payload,
        "worst_candidates": worst_payload,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/chat", response_model=AnalysisResponse)
async def chat_portfolio(req: ChatRequest, db: Session = Depends(get_db)):
    summary, stocks = _portfolio_context(db)
    if not stocks:
        raise HTTPException(
            status_code=400,
            detail="Upload a Groww Excel report first so AI has your stocks to analyze.",
        )

    try:
        text = await chat_about_portfolio(req.question, summary, stocks)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI request failed: {exc}") from exc

    return AnalysisResponse(
        analysis=text,
        model="AI",
        generated_at=datetime.now(timezone.utc),
    )

