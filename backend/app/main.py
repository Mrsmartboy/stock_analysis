from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import SessionLocal, init_db
from app.models import AppSettings
from app.routers import alerts, analysis, stocks, uploads
from app.services.scheduler import shutdown_scheduler, start_scheduler


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        cfg = db.query(AppSettings).filter(AppSettings.id == 1).first()
        interval = cfg.check_interval_minutes if cfg else settings.ALERT_CHECK_INTERVAL_MINUTES
    start_scheduler(interval_minutes=interval)
    try:
        yield
    finally:
        shutdown_scheduler()


app = FastAPI(
    title="Groww Stock Analysis & AI Alert API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(uploads.router)
app.include_router(stocks.router)
app.include_router(analysis.router)
app.include_router(alerts.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "ai_configured": bool(settings.LLM_API_KEY),
    }

