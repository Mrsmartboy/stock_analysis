from datetime import datetime, time, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.database import SessionLocal
from app.models import AppSettings, Stock
from app.services.alert_engine import scan_and_dispatch_alerts
from app.services.market_data import apply_snapshot_to_stock, fetch_snapshots_batch

IST = timezone(timedelta(hours=5, minutes=30))
scheduler = AsyncIOScheduler(timezone=IST)
JOB_ID = "nse_price_alert_scan"


def is_nse_market_open(now_ist: datetime | None = None) -> bool:
    now = now_ist or datetime.now(IST)
    if now.weekday() >= 5:  # Saturday or Sunday
        return False
    current_t = now.time()
    return time(9, 15) <= current_t <= time(15, 35)


async def periodic_market_scan() -> None:
    """Background job: refresh prices and dispatch Telegram alerts if rules trigger."""
    with SessionLocal() as db:
        cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
        if cfg and not cfg.alerts_enabled:
            return
        if cfg and cfg.market_hours_only and not is_nse_market_open():
            return

        stocks = db.query(Stock).filter(Stock.symbol.isnot(None)).all()
        symbols = [s.symbol for s in stocks if s.symbol]
        if not symbols:
            return

        snapshots = fetch_snapshots_batch(symbols)
        for stock in stocks:
            if stock.symbol and stock.symbol in snapshots:
                apply_snapshot_to_stock(stock, snapshots[stock.symbol])
        db.commit()

        await scan_and_dispatch_alerts(db, ignore_cooldown=False, use_gemma=True)


def start_scheduler(interval_minutes: int = 15) -> None:
    if not scheduler.running:
        scheduler.add_job(
            periodic_market_scan,
            trigger=IntervalTrigger(minutes=max(1, interval_minutes)),
            id=JOB_ID,
            replace_existing=True,
        )
        scheduler.start()


def reschedule_interval(interval_minutes: int) -> None:
    if scheduler.running:
        scheduler.reschedule_job(
            JOB_ID,
            trigger=IntervalTrigger(minutes=max(1, interval_minutes)),
        )


def shutdown_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
