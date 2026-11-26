import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.models import AlertLog, AlertRule, AppSettings, Stock
from app.services.gemma_service import generate_alert_insight
from app.services.market_data import compute_stock_view_fields
from app.services.telegram_service import format_stock_alert_html, send_telegram_message

RULE_PRIORITY = {
    "BELOW_BEST_BUY": 1,
    "DROP_FROM_AVG_PCT": 2,
    "NEAR_BEST_BUY": 3,
    "TARGET_PRICE": 4,
}


def evaluate_rule_condition(rule: AlertRule, stock: Stock) -> tuple[bool, float]:
    """Return (triggered, reference_price) using deterministic numeric comparison."""
    price = stock.last_price
    if price is None or price <= 0:
        return False, 0.0

    if rule.rule_type == "BELOW_BEST_BUY":
        ref = stock.lowest_buy_price
        return (price <= ref and ref > 0), ref

    if rule.rule_type == "NEAR_BEST_BUY":
        ref = stock.lowest_buy_price
        tol = rule.tolerance_pct if rule.tolerance_pct is not None else 3.0
        upper = ref * (1.0 + tol / 100.0)
        return (ref > 0 and price <= upper), ref

    if rule.rule_type == "TARGET_PRICE":
        ref = rule.threshold_value or stock.target_price or 0.0
        return (ref > 0 and price >= ref), ref

    if rule.rule_type == "DROP_FROM_AVG_PCT":
        tol = rule.tolerance_pct if rule.tolerance_pct is not None else 5.0
        ref = stock.avg_buy_price * (1.0 - tol / 100.0)
        return (ref > 0 and price <= ref), ref

    return False, 0.0


def is_in_cooldown(rule: AlertRule, now: datetime) -> bool:
    if rule.last_triggered_at is None:
        return False
    last_ts = rule.last_triggered_at
    if last_ts.tzinfo is None:
        last_ts = last_ts.replace(tzinfo=timezone.utc)
    return (last_ts + timedelta(minutes=rule.cooldown_minutes)) > now


def ensure_default_best_buy_rules(db: Session, stock: Stock, tolerance_pct: float = 3.0) -> None:
    """Create default BELOW_BEST_BUY, NEAR_BEST_BUY, and DROP_FROM_AVG_PCT rules if missing."""
    existing = (
        db.query(AlertRule)
        .filter(
            AlertRule.stock_id == stock.id,
            AlertRule.rule_type.in_(["BELOW_BEST_BUY", "NEAR_BEST_BUY", "DROP_FROM_AVG_PCT"]),
        )
        .all()
    )
    existing_types = {r.rule_type for r in existing}
    if "BELOW_BEST_BUY" not in existing_types:
        db.add(
            AlertRule(
                stock_id=stock.id,
                rule_type="BELOW_BEST_BUY",
                tolerance_pct=0.0,
                cooldown_minutes=240,
                is_active=True,
            )
        )
    if "NEAR_BEST_BUY" not in existing_types:
        db.add(
            AlertRule(
                stock_id=stock.id,
                rule_type="NEAR_BEST_BUY",
                tolerance_pct=tolerance_pct,
                cooldown_minutes=360,
                is_active=True,
            )
        )
    if "DROP_FROM_AVG_PCT" not in existing_types:
        db.add(
            AlertRule(
                stock_id=stock.id,
                rule_type="DROP_FROM_AVG_PCT",
                tolerance_pct=5.0,
                cooldown_minutes=240,
                is_active=True,
            )
        )


async def scan_and_dispatch_alerts(
    db: Session,
    ignore_cooldown: bool = False,
    use_gemma: bool = True,
) -> dict:
    """Evaluate all active alert rules against latest stock prices and send Telegram alerts."""
    app_cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    alerts_enabled = app_cfg.alerts_enabled if app_cfg else True
    bot_token = (app_cfg.telegram_bot_token if app_cfg else "") or settings.TELEGRAM_BOT_TOKEN
    chat_id = (app_cfg.telegram_chat_id if app_cfg else "") or settings.TELEGRAM_CHAT_ID
    default_near = app_cfg.default_near_best_pct if app_cfg else settings.DEFAULT_NEAR_BEST_PCT

    rules = (
        db.query(AlertRule)
        .join(Stock, AlertRule.stock_id == Stock.id)
        .filter(AlertRule.is_active.is_(True))
        .all()
    )

    now = datetime.now(timezone.utc)
    checked_stock_ids: set[int] = set()
    triggered_by_stock: dict[int, list[tuple[AlertRule, float]]] = {}

    for rule in rules:
        stock = rule.stock
        checked_stock_ids.add(stock.id)

        triggered, ref_price = evaluate_rule_condition(rule, stock)
        if not triggered:
            continue

        triggered_by_stock.setdefault(stock.id, []).append((rule, ref_price))

    triggered_count = 0
    sent_count = 0
    skipped_cooldown_count = 0
    failed_count = 0
    created_logs: list[AlertLog] = []

    for stock_id, matches in triggered_by_stock.items():
        # Pick single highest-priority triggered rule per stock so user isn't spammed by 3 rules on the same dip
        matches.sort(key=lambda pair: RULE_PRIORITY.get(pair[0].rule_type, 99))
        rule, ref_price = matches[0]
        stock = rule.stock

        triggered_count += 1
        if not ignore_cooldown and any(is_in_cooldown(r, now) for r, _ in matches):
            skipped_cooldown_count += 1
            continue

        ai_insight: str | None = None
        if use_gemma:
            computed = compute_stock_view_fields(stock, default_near)
            stock_payload = {
                "company_name": stock.company_name,
                "symbol": stock.symbol,
                "last_price": stock.last_price,
                "avg_buy_price": stock.avg_buy_price,
                "lowest_buy_price": stock.lowest_buy_price,
                "week52_low": stock.week52_low,
                "week52_high": stock.week52_high,
                "dma_50": stock.dma_50,
                "dma_200": stock.dma_200,
                "rsi_14": stock.rsi_14,
                "pct_vs_avg_buy": computed["pct_vs_avg_buy"],
                "pct_vs_best_buy": computed["pct_vs_best_buy"],
            }
            ai_insight = await generate_alert_insight(
                stock_payload=stock_payload,
                rule_type=rule.rule_type,
                reference_price=ref_price,
                trigger_price=stock.last_price or 0.0,
            )

        message_html = format_stock_alert_html(
            company_name=stock.company_name,
            symbol=stock.symbol,
            rule_type=rule.rule_type,
            trigger_price=stock.last_price or 0.0,
            reference_price=ref_price,
            avg_buy_price=stock.avg_buy_price,
            lowest_buy_price=stock.lowest_buy_price,
            rsi_14=stock.rsi_14,
            ai_insight=ai_insight,
        )

        if not alerts_enabled:
            status = "DRY_RUN"
            err = "Alerts disabled in Settings."
        elif not bot_token or not chat_id:
            status = "FAILED"
            err = "Telegram Bot Token or Chat ID not configured."
            failed_count += 1
        else:
            ok, err = await send_telegram_message(bot_token, chat_id, message_html)
            if ok:
                status = "SENT"
                sent_count += 1
                for matched_rule, _ in matches:
                    matched_rule.last_triggered_at = now
                await asyncio.sleep(0.25)
            else:
                status = "FAILED"
                failed_count += 1

        log = AlertLog(
            stock_id=stock.id,
            rule_id=rule.id,
            rule_type=rule.rule_type,
            trigger_price=stock.last_price or 0.0,
            reference_price=ref_price,
            message=message_html,
            ai_insight=ai_insight,
            channel="TELEGRAM",
            status=status,
            error_message=err,
        )
        db.add(log)
        created_logs.append(log)

    db.commit()
    for log in created_logs:
        db.refresh(log)

    return {
        "checked_stocks": len(checked_stock_ids),
        "triggered_count": triggered_count,
        "sent_count": sent_count,
        "skipped_cooldown_count": skipped_cooldown_count,
        "failed_count": failed_count,
        "logs": created_logs,
    }

