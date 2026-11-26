import type {
  AlertLog,
  AlertRule,
  AnalysisResponse,
  AppSettings,
  PortfolioSummary,
  ScanAlertsResult,
  StockItem,
  TransactionItem,
  UploadBatch,
  UploadResponse,
} from "@/types/stock";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getSummary: () => apiFetch<PortfolioSummary>("/api/stocks/summary"),

  getStocks: (zone?: string) =>
    apiFetch<StockItem[]>(
      zone ? `/api/stocks?zone=${encodeURIComponent(zone)}` : "/api/stocks"
    ),

  getStockDetail: (id: number) =>
    apiFetch<{ stock: StockItem; transactions: TransactionItem[] }>(
      `/api/stocks/${id}`
    ),

  updateStock: (
    id: number,
    payload: Partial<{
      symbol: string;
      exchange: string;
      lowest_buy_price: number;
      highest_buy_price: number;
      avg_buy_price: number;
      quantity: number;
      target_price: number;
      near_best_pct: number;
    }>
  ) =>
    apiFetch<StockItem>(`/api/stocks/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  deleteStock: (id: number) =>
    apiFetch<{ deleted: boolean }>(`/api/stocks/${id}`, {
      method: "DELETE",
    }),

  refreshPrices: (stockId?: number) =>
    apiFetch<{
      refreshed: number;
      total_with_symbols: number;
      alerts_triggered?: number;
      alerts_sent?: number;
    }>(
      stockId
        ? `/api/stocks/refresh-prices?stock_id=${stockId}`
        : "/api/stocks/refresh-prices",
      { method: "POST" }
    ),

  uploadGrowwReport: async (
    file: File,
    syncPrices = true
  ): Promise<UploadResponse> => {
    const formData = new FormData();
    formData.append("file", file);
    return apiFetch<UploadResponse>(
      `/api/uploads/groww?sync_prices=${syncPrices}`,
      {
        method: "POST",
        body: formData,
      }
    );
  },

  getUploadBatches: () => apiFetch<UploadBatch[]>("/api/uploads/batches"),

  sampleExcelUrl: `${API_BASE}/api/uploads/sample`,

  analyzePortfolio: () =>
    apiFetch<AnalysisResponse>("/api/analysis/portfolio", { method: "POST" }),

  analyzeStock: (stockId: number) =>
    apiFetch<AnalysisResponse>(`/api/analysis/stock/${stockId}`, {
      method: "POST",
    }),

  chatPortfolio: (question: string) =>
    apiFetch<AnalysisResponse>("/api/analysis/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    }),

  getAlertRules: () => apiFetch<AlertRule[]>("/api/alerts/rules"),

  createAlertRule: (payload: {
    stock_id: number;
    rule_type: AlertRule["rule_type"];
    threshold_value?: number | null;
    tolerance_pct?: number;
    cooldown_minutes?: number;
  }) =>
    apiFetch<AlertRule>("/api/alerts/rules", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  updateAlertRule: (
    ruleId: number,
    payload: Partial<{
      threshold_value: number;
      tolerance_pct: number;
      cooldown_minutes: number;
      is_active: boolean;
    }>
  ) =>
    apiFetch<AlertRule>(`/api/alerts/rules/${ruleId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  deleteAlertRule: (ruleId: number) =>
    apiFetch<{ deleted: boolean }>(`/api/alerts/rules/${ruleId}`, {
      method: "DELETE",
    }),

  ensureBestBuyRules: () =>
    apiFetch<{ stocks_processed: number }>(
      "/api/alerts/rules/ensure-best-buy",
      { method: "POST" }
    ),

  scanAlerts: (refreshFirst = true, ignoreCooldown = false) =>
    apiFetch<ScanAlertsResult>(
      `/api/alerts/scan?refresh_first=${refreshFirst}&ignore_cooldown=${ignoreCooldown}`,
      { method: "POST" }
    ),

  getAlertLogs: (limit = 50) =>
    apiFetch<AlertLog[]>(`/api/alerts/logs?limit=${limit}`),

  getSettings: () => apiFetch<AppSettings>("/api/alerts/settings"),

  updateSettings: (
    payload: Partial<{
      telegram_bot_token: string;
      telegram_chat_id: string;
      alerts_enabled: boolean;
      auto_create_best_buy_alerts: boolean;
      check_interval_minutes: number;
      market_hours_only: boolean;
      default_near_best_pct: number;
    }>
  ) =>
    apiFetch<AppSettings>("/api/alerts/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  detectTelegramChats: (botToken?: string) =>
    apiFetch<{
      chats: Array<{
        chat_id: string;
        username?: string;
        first_name?: string;
        type?: string;
        last_text?: string;
      }>;
    }>("/api/alerts/telegram/detect-chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ bot_token: botToken || null }),
    }),

  sendTestTelegram: (botToken?: string, chatId?: string) =>
    apiFetch<{ sent: boolean }>("/api/alerts/telegram/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        bot_token: botToken || null,
        chat_id: chatId || null,
      }),
    }),

  sendDropSummary: (refreshFirst = false) =>
    apiFetch<{ sent: boolean; dropped_count: number; chunks_sent: number }>(
      `/api/alerts/send-drop-summary?refresh_first=${refreshFirst}`,
      { method: "POST" }
    ),

  getEntryAdvice: (id: number) =>
    apiFetch<{
      advice: string;
      news: Array<{
        title: string;
        summary: string;
        publisher: string;
        published: string;
      }>;
      generated_at: string;
    }>(`/api/analysis/stock/${id}/entry-advice`, { method: "POST" }),

  getEntryOverview: () =>
    apiFetch<{
      analysis: string;
      best_candidates: Array<{
        symbol: string | null;
        company_name: string;
        avg_buy_price: number;
        last_price: number | null;
        pct_vs_avg_buy: number | null;
        price_drop_vs_avg: number | null;
        rsi_14: number | null;
        recent_news: Array<{
          title: string;
          publisher: string;
          published: string;
        }>;
      }>;
      worst_candidates: Array<{
        symbol: string | null;
        company_name: string;
        avg_buy_price: number;
        last_price: number | null;
        pct_vs_avg_buy: number | null;
        price_drop_vs_avg: number | null;
        rsi_14: number | null;
        recent_news: Array<{
          title: string;
          publisher: string;
          published: string;
        }>;
      }>;
      generated_at: string;
    }>("/api/analysis/entry-overview", { method: "POST" }),
};

export function formatINR(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(value);
}

