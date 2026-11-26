from sqlalchemy.orm import Session

from app.models import AlertLog, AlertRule, AppSettings, Stock
from app.schemas import PortfolioSummary, StockOut
from app.services.market_data import compute_stock_view_fields


def get_default_near_best_pct(db: Session) -> float:
    cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    return cfg.default_near_best_pct if cfg else 3.0


def serialize_stock(stock: Stock, default_near_best_pct: float = 3.0) -> StockOut:
    computed = compute_stock_view_fields(stock, default_near_best_pct)
    base = StockOut.model_validate(stock)
    return base.model_copy(update=computed)


def build_portfolio_summary(db: Session) -> PortfolioSummary:
    default_near = get_default_near_best_pct(db)
    stocks = db.query(Stock).all()

    total_invested = 0.0
    total_current = 0.0
    tracked_stocks = 0
    unresolved_symbols = 0
    below_best = 0
    near_best = 0
    last_synced = None

    for s in stocks:
        cost_basis = s.quantity * s.avg_buy_price if s.quantity > 0 else s.invested_amount
        total_invested += cost_basis
        if not s.symbol:
            unresolved_symbols += 1
        fields = compute_stock_view_fields(s, default_near)
        if fields["current_value"] is not None:
            tracked_stocks += 1
            total_current += fields["current_value"]
        else:
            total_current += cost_basis

        if fields["zone_status"] == "BELOW_BEST_BUY":
            below_best += 1
        elif fields["zone_status"] == "NEAR_BEST_BUY":
            near_best += 1

        if s.last_synced_at and (last_synced is None or s.last_synced_at > last_synced):
            last_synced = s.last_synced_at

    total_pnl = round(total_current - total_invested, 2)
    total_pnl_pct = round((total_pnl / total_invested) * 100.0, 2) if total_invested > 0 else 0.0

    active_rules = db.query(AlertRule).filter(AlertRule.is_active.is_(True)).count()
    sent_logs = db.query(AlertLog).filter(AlertLog.status == "SENT").count()

    return PortfolioSummary(
        total_stocks=len(stocks),
        tracked_stocks=tracked_stocks,
        unresolved_symbols=unresolved_symbols,
        total_invested=round(total_invested, 2),
        total_current_value=round(total_current, 2),
        total_pnl=total_pnl,
        total_pnl_pct=total_pnl_pct,
        below_best_buy_count=below_best,
        near_best_buy_count=near_best,
        active_alert_rules=active_rules,
        alerts_sent_count=sent_logs,
        last_synced_at=last_synced,
    )

