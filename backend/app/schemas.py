from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_type: str
    quantity: float
    price: float
    trade_date: str | None = None
    order_id: str | None = None


class StockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    isin: str | None = None
    company_name: str
    symbol: str | None = None
    exchange: str
    quantity: float
    avg_buy_price: float
    lowest_buy_price: float
    highest_buy_price: float | None = None
    invested_amount: float
    target_price: float | None = None
    near_best_pct: float
    last_price: float | None = None
    prev_close: float | None = None
    day_change_pct: float | None = None
    week52_high: float | None = None
    week52_low: float | None = None
    dma_20: float | None = None
    dma_50: float | None = None
    dma_200: float | None = None
    rsi_14: float | None = None
    ai_summary: str | None = None
    ai_updated_at: datetime | None = None
    last_synced_at: datetime | None = None

    # Computed fields populated in service/router
    current_value: float | None = None
    unrealized_pnl: float | None = None
    unrealized_pnl_pct: float | None = None
    pct_vs_avg_buy: float | None = None
    price_drop_vs_avg: float | None = None
    pct_vs_best_buy: float | None = None
    pct_vs_worst_buy: float | None = None
    zone_status: str = "NO_LIVE_PRICE"


class StockUpdate(BaseModel):
    symbol: str | None = None
    exchange: str | None = None
    lowest_buy_price: float | None = Field(default=None, gt=0)
    highest_buy_price: float | None = Field(default=None, gt=0)
    avg_buy_price: float | None = Field(default=None, gt=0)
    quantity: float | None = Field(default=None, ge=0)
    target_price: float | None = Field(default=None, gt=0)
    near_best_pct: float | None = Field(default=None, ge=0.1, le=50.0)


class PortfolioSummary(BaseModel):
    total_stocks: int
    tracked_stocks: int
    unresolved_symbols: int
    total_invested: float
    total_current_value: float
    total_pnl: float
    total_pnl_pct: float
    below_best_buy_count: int
    near_best_buy_count: int
    active_alert_rules: int
    alerts_sent_count: int
    last_synced_at: datetime | None = None


class UploadBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    report_type: str
    rows_parsed: int
    stocks_upserted: int
    notes: str | None = None
    created_at: datetime


class UploadResponse(BaseModel):
    batch: UploadBatchOut
    stocks: list[StockOut]
    warnings: list[str] = []


class AlertRuleCreate(BaseModel):
    stock_id: int
    rule_type: str = Field(
        pattern="^(BELOW_BEST_BUY|NEAR_BEST_BUY|TARGET_PRICE|DROP_FROM_AVG_PCT)$"
    )
    threshold_value: float | None = Field(default=None, gt=0)
    tolerance_pct: float = Field(default=3.0, ge=0.1, le=80.0)
    cooldown_minutes: int = Field(default=240, ge=1, le=10080)
    is_active: bool = True


class AlertRuleUpdate(BaseModel):
    threshold_value: float | None = Field(default=None, gt=0)
    tolerance_pct: float | None = Field(default=None, ge=0.1, le=80.0)
    cooldown_minutes: int | None = Field(default=None, ge=1, le=10080)
    is_active: bool | None = None


class AlertRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stock_id: int
    stock_name: str | None = None
    stock_symbol: str | None = None
    rule_type: str
    threshold_value: float | None = None
    tolerance_pct: float
    is_active: bool
    cooldown_minutes: int
    last_triggered_at: datetime | None = None
    created_at: datetime


class AlertLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stock_id: int
    stock_name: str | None = None
    stock_symbol: str | None = None
    rule_id: int | None = None
    rule_type: str
    trigger_price: float
    reference_price: float
    message: str
    ai_insight: str | None = None
    channel: str
    status: str
    error_message: str | None = None
    created_at: datetime


class AppSettingsOut(BaseModel):
    telegram_bot_token_masked: str
    telegram_bot_configured: bool
    telegram_chat_id: str
    alerts_enabled: bool
    auto_create_best_buy_alerts: bool
    check_interval_minutes: int
    market_hours_only: bool
    default_near_best_pct: float
    llm_model: str
    llm_base_url: str
    llm_configured: bool


class AppSettingsUpdate(BaseModel):
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    alerts_enabled: bool | None = None
    auto_create_best_buy_alerts: bool | None = None
    check_interval_minutes: int | None = Field(default=None, ge=1, le=1440)
    market_hours_only: bool | None = None
    default_near_best_pct: float | None = Field(default=None, ge=0.5, le=50.0)


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class AnalysisResponse(BaseModel):
    analysis: str
    model: str
    generated_at: datetime


class ScanAlertsResult(BaseModel):
    checked_stocks: int
    triggered_count: int
    sent_count: int
    skipped_cooldown_count: int
    failed_count: int
    logs: list[AlertLogOut]

