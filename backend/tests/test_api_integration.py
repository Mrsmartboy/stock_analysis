from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import AppSettings
from app.services.groww_parser import generate_sample_groww_workbook


def _create_test_client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestingSessionLocal() as db:
        db.add(
            AppSettings(
                id=1,
                telegram_bot_token="123456:TEST_TOKEN",
                telegram_chat_id="999999",
                alerts_enabled=True,
                auto_create_best_buy_alerts=True,
                check_interval_minutes=15,
                market_hours_only=False,
                default_near_best_pct=3.0,
            )
        )
        db.commit()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), TestingSessionLocal


def test_upload_list_update_and_alert_scan(monkeypatch):
    client, _ = _create_test_client()

    # Avoid network calls during test
    monkeypatch.setattr(
        "app.routers.uploads.resolve_stock_symbol",
        lambda company_name, isin=None, explicit_symbol=None, allow_online_lookup=True: __import__(
            "app.services.symbol_mapper", fromlist=["resolve_symbol_offline"]
        ).resolve_symbol_offline(company_name, isin, explicit_symbol),
    )

    sample_bytes = generate_sample_groww_workbook()
    resp = client.post(
        "/api/uploads/groww?sync_prices=false",
        files={
            "file": (
                "sample_groww.xlsx",
                sample_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["batch"]["report_type"] == "ORDER_HISTORY"
    assert len(data["stocks"]) == 6

    # Check summary
    summary = client.get("/api/stocks/summary").json()
    assert summary["total_stocks"] == 6
    assert summary["active_alert_rules"] == 12  # 2 default best-buy rules per stock

    # Simulate a price drop via snapshot mock or direct PATCH + market_data mock
    rel = next(s for s in data["stocks"] if s["symbol"] == "RELIANCE.NS")
    # Update lowest_buy_price to test best-buy editing
    patch_resp = client.patch(
        f"/api/stocks/{rel['id']}",
        json={"lowest_buy_price": 1225.0, "target_price": 1500.0},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["lowest_buy_price"] == 1225.0

    # Mock fetch_snapshots_batch so scan triggers BELOW_BEST_BUY on RELIANCE.NS
    from app.services.market_data import MarketSnapshot

    def fake_batch(symbols):
        return {
            "RELIANCE.NS": MarketSnapshot(
                symbol="RELIANCE.NS",
                last_price=1210.0,
                prev_close=1245.0,
                day_change_pct=-2.81,
                week52_high=1600.0,
                week52_low=1180.0,
                dma_20=1260.0,
                dma_50=1290.0,
                dma_200=1320.0,
                rsi_14=31.4,
            )
        }

    async def fake_insight(**kwargs):
        return "Trading below your best entry with RSI at 31.4 near 52W support."

    sent_messages = []

    async def fake_send(bot_token, chat_id, text):
        sent_messages.append((bot_token, chat_id, text))
        return True, None

    monkeypatch.setattr("app.routers.alerts.fetch_snapshots_batch", fake_batch)
    monkeypatch.setattr("app.services.alert_engine.generate_alert_insight", fake_insight)
    monkeypatch.setattr("app.services.alert_engine.send_telegram_message", fake_send)

    scan_resp = client.post("/api/alerts/scan?refresh_first=true&ignore_cooldown=true")
    assert scan_resp.status_code == 200
    scan_data = scan_resp.json()
    assert scan_data["triggered_count"] == 2  # BELOW_BEST_BUY and NEAR_BEST_BUY
    assert scan_data["sent_count"] == 2
    assert len(sent_messages) == 2

    logs = client.get("/api/alerts/logs").json()
    assert len(logs) == 2
    assert logs[0]["status"] == "SENT"

    app.dependency_overrides.clear()

