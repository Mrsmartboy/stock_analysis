from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create tables if missing and seed singleton application settings."""
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        existing = db.query(models.AppSettings).filter(models.AppSettings.id == 1).first()
        if not existing:
            db.add(
                models.AppSettings(
                    id=1,
                    telegram_bot_token=settings.TELEGRAM_BOT_TOKEN,
                    telegram_chat_id=settings.TELEGRAM_CHAT_ID,
                    alerts_enabled=True,
                    auto_create_best_buy_alerts=True,
                    check_interval_minutes=settings.ALERT_CHECK_INTERVAL_MINUTES,
                    market_hours_only=settings.MARKET_HOURS_ONLY,
                    default_near_best_pct=settings.DEFAULT_NEAR_BEST_PCT,
                )
            )
            db.commit()
        else:
            changed = False
            if settings.TELEGRAM_BOT_TOKEN and existing.telegram_bot_token != settings.TELEGRAM_BOT_TOKEN:
                existing.telegram_bot_token = settings.TELEGRAM_BOT_TOKEN
                changed = True
            if settings.TELEGRAM_CHAT_ID and existing.telegram_chat_id != settings.TELEGRAM_CHAT_ID:
                existing.telegram_chat_id = settings.TELEGRAM_CHAT_ID
                changed = True
            if changed:
                db.commit()

        # Ensure all existing stocks have default price-drop & best-buy alert rules
        from app.services.alert_engine import ensure_default_best_buy_rules

        cfg_row = db.query(models.AppSettings).filter(models.AppSettings.id == 1).first()
        if cfg_row and cfg_row.auto_create_best_buy_alerts:
            tol = cfg_row.default_near_best_pct or settings.DEFAULT_NEAR_BEST_PCT
            for stock in db.query(models.Stock).all():
                ensure_default_best_buy_rules(db, stock, tolerance_pct=tol)
            db.commit()

