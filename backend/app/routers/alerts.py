from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import AlertLog, AlertRule, AppSettings, Stock
from app.schemas import (
    AlertLogOut,
    AlertRuleCreate,
    AlertRuleOut,
    AlertRuleUpdate,
    AppSettingsOut,
    AppSettingsUpdate,
    ScanAlertsResult,
)
from app.services.alert_engine import (
    ensure_default_best_buy_rules,
    scan_and_dispatch_alerts,
)
from app.services.market_data import (
    apply_snapshot_to_stock,
    compute_stock_view_fields,
    fetch_snapshots_batch,
)
from app.services.scheduler import reschedule_interval
from app.services.telegram_service import (
    detect_recent_chat_ids,
    format_price_drops_summary_chunks,
    send_telegram_message,
)

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


def _mask_token(token: str) -> str:
    if not token:
        return ""
    if len(token) <= 10:
        return "*" * len(token)
    return f"{token[:6]}...{token[-4:]}"


def _serialize_rule(rule: AlertRule) -> AlertRuleOut:
    return AlertRuleOut(
        id=rule.id,
        stock_id=rule.stock_id,
        stock_name=rule.stock.company_name if rule.stock else None,
        stock_symbol=rule.stock.symbol if rule.stock else None,
        rule_type=rule.rule_type,
        threshold_value=rule.threshold_value,
        tolerance_pct=rule.tolerance_pct,
        is_active=rule.is_active,
        cooldown_minutes=rule.cooldown_minutes,
        last_triggered_at=rule.last_triggered_at,
        created_at=rule.created_at,
    )


def _serialize_log(log: AlertLog) -> AlertLogOut:
    return AlertLogOut(
        id=log.id,
        stock_id=log.stock_id,
        stock_name=log.stock.company_name if log.stock else None,
        stock_symbol=log.stock.symbol if log.stock else None,
        rule_id=log.rule_id,
        rule_type=log.rule_type,
        trigger_price=log.trigger_price,
        reference_price=log.reference_price,
        message=log.message,
        ai_insight=log.ai_insight,
        channel=log.channel,
        status=log.status,
        error_message=log.error_message,
        created_at=log.created_at,
    )


@router.get("/rules", response_model=list[AlertRuleOut])
def list_alert_rules(db: Session = Depends(get_db)):
    rules = db.query(AlertRule).order_by(AlertRule.id.desc()).all()
    return [_serialize_rule(r) for r in rules]


@router.post("/rules", response_model=AlertRuleOut)
def create_alert_rule(payload: AlertRuleCreate, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter(Stock.id == payload.stock_id).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found.")
    if payload.rule_type == "TARGET_PRICE" and not payload.threshold_value:
        raise HTTPException(
            status_code=400, detail="threshold_value is required for TARGET_PRICE rules."
        )

    rule = AlertRule(
        stock_id=payload.stock_id,
        rule_type=payload.rule_type,
        threshold_value=payload.threshold_value,
        tolerance_pct=payload.tolerance_pct,
        cooldown_minutes=payload.cooldown_minutes,
        is_active=payload.is_active,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return _serialize_rule(rule)


@router.patch("/rules/{rule_id}", response_model=AlertRuleOut)
def update_alert_rule(
    rule_id: int,
    payload: AlertRuleUpdate,
    db: Session = Depends(get_db),
):
    rule = db.query(AlertRule).filter(AlertRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Alert rule not found.")

    if payload.threshold_value is not None:
        rule.threshold_value = payload.threshold_value
    if payload.tolerance_pct is not None:
        rule.tolerance_pct = payload.tolerance_pct
    if payload.cooldown_minutes is not None:
        rule.cooldown_minutes = payload.cooldown_minutes
    if payload.is_active is not None:
        rule.is_active = payload.is_active

    db.commit()
    db.refresh(rule)
    return _serialize_rule(rule)


@router.delete("/rules/{rule_id}")
def delete_alert_rule(rule_id: int, db: Session = Depends(get_db)):
    rule = db.query(AlertRule).filter(AlertRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Alert rule not found.")
    db.delete(rule)
    db.commit()
    return {"deleted": True, "rule_id": rule_id}


@router.post("/rules/ensure-best-buy", response_model=dict)
def ensure_best_buy_rules_for_all(db: Session = Depends(get_db)):
    cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    tol = cfg.default_near_best_pct if cfg else 3.0
    stocks = db.query(Stock).all()
    for stock in stocks:
        ensure_default_best_buy_rules(db, stock, tolerance_pct=tol)
    db.commit()
    return {"stocks_processed": len(stocks)}


@router.post("/scan", response_model=ScanAlertsResult)
async def scan_alerts_now(
    refresh_first: bool = Query(default=True),
    ignore_cooldown: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    if refresh_first:
        stocks = db.query(Stock).filter(Stock.symbol.isnot(None)).all()
        symbols = [s.symbol for s in stocks if s.symbol]
        if symbols:
            snapshots = fetch_snapshots_batch(symbols)
            for s in stocks:
                if s.symbol and s.symbol in snapshots:
                    apply_snapshot_to_stock(s, snapshots[s.symbol])
            db.commit()

    result = await scan_and_dispatch_alerts(db, ignore_cooldown=ignore_cooldown, use_gemma=True)
    return ScanAlertsResult(
        checked_stocks=result["checked_stocks"],
        triggered_count=result["triggered_count"],
        sent_count=result["sent_count"],
        skipped_cooldown_count=result["skipped_cooldown_count"],
        failed_count=result["failed_count"],
        logs=[_serialize_log(l) for l in result["logs"]],
    )


@router.get("/logs", response_model=list[AlertLogOut])
def list_alert_logs(limit: int = Query(default=50, le=200), db: Session = Depends(get_db)):
    logs = db.query(AlertLog).order_by(AlertLog.created_at.desc()).limit(limit).all()
    return [_serialize_log(l) for l in logs]


@router.get("/settings", response_model=AppSettingsOut)
def get_app_settings(db: Session = Depends(get_db)):
    cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    if not cfg:
        raise HTTPException(status_code=404, detail="Settings not initialized.")

    bot_token = cfg.telegram_bot_token or settings.TELEGRAM_BOT_TOKEN
    chat_id = cfg.telegram_chat_id or settings.TELEGRAM_CHAT_ID

    return AppSettingsOut(
        telegram_bot_token_masked=_mask_token(bot_token),
        telegram_bot_configured=bool(bot_token and chat_id),
        telegram_chat_id=chat_id,
        alerts_enabled=cfg.alerts_enabled,
        auto_create_best_buy_alerts=cfg.auto_create_best_buy_alerts,
        check_interval_minutes=cfg.check_interval_minutes,
        market_hours_only=cfg.market_hours_only,
        default_near_best_pct=cfg.default_near_best_pct,
        llm_model=settings.LLM_MODEL,
        llm_base_url=settings.LLM_BASE_URL,
        llm_configured=bool(settings.LLM_API_KEY),
    )


@router.put("/settings", response_model=AppSettingsOut)
def update_app_settings(payload: AppSettingsUpdate, db: Session = Depends(get_db)):
    cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    if not cfg:
        raise HTTPException(status_code=404, detail="Settings not initialized.")

    if payload.telegram_bot_token is not None and payload.telegram_bot_token.strip():
        cfg.telegram_bot_token = payload.telegram_bot_token.strip()
    if payload.telegram_chat_id is not None:
        cfg.telegram_chat_id = payload.telegram_chat_id.strip()
    if payload.alerts_enabled is not None:
        cfg.alerts_enabled = payload.alerts_enabled
    if payload.auto_create_best_buy_alerts is not None:
        cfg.auto_create_best_buy_alerts = payload.auto_create_best_buy_alerts
    if payload.check_interval_minutes is not None:
        cfg.check_interval_minutes = payload.check_interval_minutes
        reschedule_interval(payload.check_interval_minutes)
    if payload.market_hours_only is not None:
        cfg.market_hours_only = payload.market_hours_only
    if payload.default_near_best_pct is not None:
        cfg.default_near_best_pct = payload.default_near_best_pct

    db.commit()
    db.refresh(cfg)
    return get_app_settings(db)


@router.post("/telegram/detect-chat", response_model=dict)
async def detect_telegram_chats(
    bot_token: str | None = Body(default=None, embed=True),
    db: Session = Depends(get_db),
):
    cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    token = (
        (bot_token or "").strip()
        or (cfg.telegram_bot_token if cfg else "")
        or settings.TELEGRAM_BOT_TOKEN
    )
    if not token:
        raise HTTPException(
            status_code=400,
            detail="Provide a Telegram Bot Token first, then send any message to your bot in Telegram.",
        )

    try:
        chats = await detect_recent_chat_ids(token)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Telegram API error: {exc}") from exc

    return {"chats": chats}


@router.post("/telegram/test", response_model=dict)
async def send_test_telegram(
    bot_token: str | None = Body(default=None, embed=True),
    chat_id: str | None = Body(default=None, embed=True),
    db: Session = Depends(get_db),
):
    cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    token = (
        (bot_token or "").strip()
        or (cfg.telegram_bot_token if cfg else "")
        or settings.TELEGRAM_BOT_TOKEN
    )
    target_chat = (
        (chat_id or "").strip()
        or (cfg.telegram_chat_id if cfg else "")
        or settings.TELEGRAM_CHAT_ID
    )

    ok, err = await send_telegram_message(
        token,
        target_chat,
        (
            "<b>✅ Groww Stock Analysis Bot Connected!</b>\n\n"
            "Your Telegram account will receive live alerts whenever uploaded stocks trade "
            "at or near your best (lowest) buy price or drop below your Avg Buy Price."
        ),
    )
    if not ok:
        raise HTTPException(status_code=400, detail=err or "Failed to send Telegram test message.")
    return {"sent": True}


@router.post("/send-drop-summary", response_model=dict)
async def send_price_drops_summary(
    refresh_first: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    """Send a ranked summary of all stocks trading below Avg Buy Price directly to Telegram."""
    cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
    token = (cfg.telegram_bot_token if cfg else "") or settings.TELEGRAM_BOT_TOKEN
    target_chat = (cfg.telegram_chat_id if cfg else "") or settings.TELEGRAM_CHAT_ID
    default_near = cfg.default_near_best_pct if cfg else settings.DEFAULT_NEAR_BEST_PCT

    if not token or not target_chat:
        raise HTTPException(
            status_code=400,
            detail="Telegram Bot Token or Chat ID is missing in .env and Settings.",
        )

    if refresh_first:
        stocks_with_sym = db.query(Stock).filter(Stock.symbol.isnot(None)).all()
        symbols = [s.symbol for s in stocks_with_sym if s.symbol]
        if symbols:
            snapshots = fetch_snapshots_batch(symbols)
            for s in stocks_with_sym:
                if s.symbol and s.symbol in snapshots:
                    apply_snapshot_to_stock(s, snapshots[s.symbol])
            db.commit()

    dropped: list[dict] = []
    for s in db.query(Stock).all():
        if s.last_price is None or s.avg_buy_price <= 0:
            continue
        fields = compute_stock_view_fields(s, default_near)
        if fields["pct_vs_avg_buy"] is not None and fields["pct_vs_avg_buy"] < 0:
            dropped.append(
                {
                    "symbol": s.symbol,
                    "company_name": s.company_name,
                    "last_price": s.last_price,
                    "avg_buy_price": s.avg_buy_price,
                    "price_drop_vs_avg": fields["price_drop_vs_avg"],
                    "pct_vs_avg_buy": fields["pct_vs_avg_buy"],
                    "rsi_14": s.rsi_14,
                }
            )

    dropped.sort(key=lambda x: x["pct_vs_avg_buy"])
    chunks = format_price_drops_summary_chunks(dropped)
    for chunk in chunks:
        ok, err = await send_telegram_message(token, target_chat, chunk)
        if not ok:
            raise HTTPException(
                status_code=400, detail=err or "Failed to deliver Telegram drop summary."
            )

    return {"sent": True, "dropped_count": len(dropped), "chunks_sent": len(chunks)}

