export interface StockItem {
  id: number;
  isin: string | null;
  company_name: string;
  symbol: string | null;
  exchange: string;
  quantity: number;
  avg_buy_price: number;
  lowest_buy_price: number;
  highest_buy_price: number | null;
  invested_amount: number;
  target_price: number | null;
  near_best_pct: number;
  last_price: number | null;
  prev_close: number | null;
  day_change_pct: number | null;
  week52_high: number | null;
  week52_low: number | null;
  dma_20: number | null;
  dma_50: number | null;
  dma_200: number | null;
  rsi_14: number | null;
  ai_summary: string | null;
  ai_updated_at: string | null;
  last_synced_at: string | null;
  current_value: number | null;
  unrealized_pnl: number | null;
  unrealized_pnl_pct: number | null;
  pct_vs_avg_buy: number | null;
  price_drop_vs_avg: number | null;
  pct_vs_best_buy: number | null;
  pct_vs_worst_buy: number | null;
  zone_status:
    | "BELOW_BEST_BUY"
    | "NEAR_BEST_BUY"
    | "UNDERWATER"
    | "PROFIT_ZONE"
    | "NO_LIVE_PRICE";
}

export interface TransactionItem {
  id: number;
  order_type: string;
  quantity: number;
  price: number;
  trade_date: string | null;
  order_id: string | null;
}

export interface PortfolioSummary {
  total_stocks: number;
  tracked_stocks: number;
  unresolved_symbols: number;
  total_invested: number;
  total_current_value: number;
  total_pnl: number;
  total_pnl_pct: number;
  below_best_buy_count: number;
  near_best_buy_count: number;
  active_alert_rules: number;
  alerts_sent_count: number;
  last_synced_at: string | null;
}

export interface UploadBatch {
  id: number;
  filename: string;
  report_type: string;
  rows_parsed: number;
  stocks_upserted: number;
  notes: string | null;
  created_at: string;
}

export interface UploadResponse {
  batch: UploadBatch;
  stocks: StockItem[];
  warnings: string[];
}

export interface AlertRule {
  id: number;
  stock_id: number;
  stock_name: string | null;
  stock_symbol: string | null;
  rule_type:
    | "BELOW_BEST_BUY"
    | "NEAR_BEST_BUY"
    | "TARGET_PRICE"
    | "DROP_FROM_AVG_PCT";
  threshold_value: number | null;
  tolerance_pct: number;
  is_active: boolean;
  cooldown_minutes: number;
  last_triggered_at: string | null;
  created_at: string;
}

export interface AlertLog {
  id: number;
  stock_id: number;
  stock_name: string | null;
  stock_symbol: string | null;
  rule_id: number | null;
  rule_type: string;
  trigger_price: number;
  reference_price: number;
  message: string;
  ai_insight: string | null;
  channel: string;
  status: string;
  error_message: string | null;
  created_at: string;
}

export interface AppSettings {
  telegram_bot_token_masked: string;
  telegram_bot_configured: boolean;
  telegram_chat_id: string;
  alerts_enabled: boolean;
  auto_create_best_buy_alerts: boolean;
  check_interval_minutes: number;
  market_hours_only: boolean;
  default_near_best_pct: number;
  llm_model: string;
  llm_base_url: string;
  llm_configured: boolean;
}

export interface ScanAlertsResult {
  checked_stocks: number;
  triggered_count: number;
  sent_count: number;
  skipped_cooldown_count: number;
  failed_count: number;
  logs: AlertLog[];
}

export interface AnalysisResponse {
  analysis: string;
  model: string;
  generated_at: string;
}

