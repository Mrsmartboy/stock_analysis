"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowDownRight,
  ArrowUpRight,
  BellRing,
  Bot,
  FileSpreadsheet,
  Loader2,
  RefreshCw,
  Search,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  TrendingDown,
  Trophy,
} from "lucide-react";
import { StockDetailModal } from "@/components/StockDetailModal";
import { ZoneBadge } from "@/components/ZoneBadge";
import { api, formatINR } from "@/lib/api";
import type { PortfolioSummary, StockItem } from "@/types/stock";

type RankingMode =
  | "BEST_ENTRY"
  | "WORST_ENTRY"
  | "WORST_BUY"
  | "BEST_BUY"
  | "INVESTED";

function RankBadge({ rank }: { rank: number }) {
  if (rank === 1) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/40 px-2 py-0.5 text-xs font-bold tabular-nums">
        🥇 #1
      </span>
    );
  }
  if (rank === 2) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-slate-300/20 text-slate-200 border border-slate-300/40 px-2 py-0.5 text-xs font-bold tabular-nums">
        🥈 #2
      </span>
    );
  }
  if (rank === 3) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-700/20 text-amber-400 border border-amber-700/40 px-2 py-0.5 text-xs font-bold tabular-nums">
        🥉 #3
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded-md bg-slate-800 text-slate-400 border border-slate-700 px-1.5 py-0.5 text-xs font-medium tabular-nums">
      #{rank}
    </span>
  );
}

export default function DashboardPage() {
  const [summary, setSummary] = useState<PortfolioSummary | null>(null);
  const [stocks, setStocks] = useState<StockItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [zoneFilter, setZoneFilter] = useState<string>("ALL");
  const [rankingMode, setRankingMode] = useState<RankingMode>("BEST_ENTRY");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedStockId, setSelectedStockId] = useState<number | null>(null);

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [sumRes, stocksRes] = await Promise.all([
        api.getSummary(),
        api.getStocks(),
      ]);
      setSummary(sumRes);
      setStocks(stocksRes);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Cannot connect to FastAPI backend on port 8000."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleRefreshPrices() {
    setRefreshing(true);
    setStatusMsg(null);
    setError(null);
    try {
      const res = await api.refreshPrices();
      const alertInfo =
        res.alerts_sent && res.alerts_sent > 0
          ? ` Sent ${res.alerts_sent} Telegram price-drop alert(s)!`
          : "";
      setStatusMsg(
        `Synced live NSE/BSE prices for ${res.refreshed} of ${res.total_with_symbols} stocks.${alertInfo}`
      );
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to refresh prices.");
    } finally {
      setRefreshing(false);
    }
  }

  async function handleScanAlerts() {
    setScanning(true);
    setStatusMsg(null);
    setError(null);
    try {
      const res = await api.scanAlerts(true, false);
      setStatusMsg(
        `Scanned ${res.checked_stocks} stocks: ${res.triggered_count} triggered, ${res.sent_count} Telegram alert(s) sent, ${res.skipped_cooldown_count} skipped (cooldown).`
      );
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Alert scan failed.");
    } finally {
      setScanning(false);
    }
  }

  async function handleDelete(stock: StockItem) {
    try {
      await api.deleteStock(stock.id);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    }
  }

  const bestBuyOpportunities = useMemo(() => {
    return stocks
      .filter(
        (s) =>
          s.last_price !== null &&
          ((s.pct_vs_avg_buy ?? 0) < 0 ||
            s.zone_status === "BELOW_BEST_BUY" ||
            s.zone_status === "NEAR_BEST_BUY")
      )
      .sort(
        (a, b) =>
          (a.pct_vs_avg_buy ?? Infinity) - (b.pct_vs_avg_buy ?? Infinity)
      );
  }, [stocks]);

  const bestEntriesToBuy = useMemo(() => {
    return [...stocks]
      .filter(
        (s) =>
          s.last_price !== null &&
          s.pct_vs_avg_buy !== null &&
          s.pct_vs_avg_buy < 0
      )
      .sort(
        (a, b) =>
          (a.pct_vs_avg_buy ?? Infinity) - (b.pct_vs_avg_buy ?? Infinity)
      );
  }, [stocks]);

  const worstEntriesToBuy = useMemo(() => {
    return [...stocks]
      .filter(
        (s) =>
          s.last_price !== null &&
          s.pct_vs_avg_buy !== null &&
          s.pct_vs_avg_buy > 0
      )
      .sort(
        (a, b) =>
          (b.pct_vs_avg_buy ?? -Infinity) - (a.pct_vs_avg_buy ?? -Infinity)
      );
  }, [stocks]);

  const rankedStocks = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const filtered = stocks.filter((s) => {
      if (zoneFilter !== "ALL" && s.zone_status !== zoneFilter) return false;
      if (!q) return true;
      return (
        s.company_name.toLowerCase().includes(q) ||
        (s.symbol || "").toLowerCase().includes(q) ||
        (s.isin || "").toLowerCase().includes(q)
      );
    });

    const sorted = [...filtered].sort((a, b) => {
      if (rankingMode === "BEST_ENTRY") {
        // Biggest price drop compared to Avg Buy Price first (best discount to enter)
        return (a.pct_vs_avg_buy ?? Infinity) - (b.pct_vs_avg_buy ?? Infinity);
      }
      if (rankingMode === "WORST_ENTRY") {
        // Highest above Avg Buy Price first (most expensive / worst price to add)
        return (
          (b.pct_vs_avg_buy ?? -Infinity) - (a.pct_vs_avg_buy ?? -Infinity)
        );
      }
      if (rankingMode === "WORST_BUY") {
        return (
          (a.pct_vs_worst_buy ?? Infinity) - (b.pct_vs_worst_buy ?? Infinity)
        );
      }
      if (rankingMode === "BEST_BUY") {
        return (
          (b.pct_vs_best_buy ?? -Infinity) - (a.pct_vs_best_buy ?? -Infinity)
        );
      }
      if (rankingMode === "INVESTED") {
        return b.invested_amount - a.invested_amount;
      }
      return 0;
    });

    return sorted.map((s, idx) => ({
      ...s,
      rank: idx + 1,
    }));
  }, [stocks, zoneFilter, searchQuery, rankingMode]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            Groww Portfolio &amp; Best-Price Tracker
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Compare live NSE/BSE prices against your lowest buy entries and get
            AI-enriched Telegram alerts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={handleRefreshPrices}
            disabled={refreshing || stocks.length === 0}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700 px-3.5 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            <RefreshCw
              className={`w-4 h-4 ${refreshing ? "animate-spin" : ""}`}
            />
            Sync Live Prices
          </button>
          <button
            onClick={handleScanAlerts}
            disabled={scanning || stocks.length === 0}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 px-3.5 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            {scanning ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <BellRing className="w-4 h-4" />
            )}
            Scan &amp; Alert Now
          </button>
          <Link
            href="/upload"
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 px-3.5 py-2 text-sm font-medium text-white"
          >
            <FileSpreadsheet className="w-4 h-4" />
            Upload Groww Excel
          </Link>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}
      {statusMsg && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
          {statusMsg}
        </div>
      )}

      {/* KPI Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-2xl border border-slate-800 bg-[#111827] p-5">
          <div className="text-xs font-medium text-slate-400 uppercase tracking-wider">
            Total Invested
          </div>
          <div className="text-2xl font-bold text-white tabular-nums mt-2">
            {formatINR(summary?.total_invested)}
          </div>
          <div className="text-xs text-slate-400 mt-1">
            {summary?.total_stocks ?? 0} uploaded stock(s)
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-[#111827] p-5">
          <div className="text-xs font-medium text-slate-400 uppercase tracking-wider">
            Current Value &amp; P&amp;L
          </div>
          <div className="text-2xl font-bold text-white tabular-nums mt-2">
            {formatINR(summary?.total_current_value)}
          </div>
          <div
            className={`text-xs font-medium mt-1 flex items-center gap-1 tabular-nums ${
              (summary?.total_pnl ?? 0) >= 0
                ? "text-emerald-400"
                : "text-rose-400"
            }`}
          >
            {(summary?.total_pnl ?? 0) >= 0 ? (
              <ArrowUpRight className="w-3.5 h-3.5" />
            ) : (
              <ArrowDownRight className="w-3.5 h-3.5" />
            )}
            {formatINR(summary?.total_pnl)} ({summary?.total_pnl_pct ?? 0}%)
          </div>
        </div>

        <div className="rounded-2xl border border-emerald-500/30 bg-emerald-950/20 p-5">
          <div className="text-xs font-medium text-emerald-300 uppercase tracking-wider">
            Best-Buy Zone Stocks
          </div>
          <div className="text-2xl font-bold text-emerald-300 tabular-nums mt-2">
            {(summary?.below_best_buy_count ?? 0) +
              (summary?.near_best_buy_count ?? 0)}
          </div>
          <div className="text-xs text-slate-300 mt-1">
            {summary?.below_best_buy_count ?? 0} below best •{" "}
            {summary?.near_best_buy_count ?? 0} near best
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-[#111827] p-5">
          <div className="text-xs font-medium text-slate-400 uppercase tracking-wider">
            Telegram Alerts
          </div>
          <div className="text-2xl font-bold text-white tabular-nums mt-2">
            {summary?.active_alert_rules ?? 0} rules
          </div>
          <div className="text-xs text-slate-400 mt-1">
            {summary?.alerts_sent_count ?? 0} alert(s) delivered
          </div>
        </div>
      </div>

      {/* Empty State */}
      {!loading && stocks.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-700 bg-[#111827]/70 p-10 text-center space-y-3">
          <FileSpreadsheet className="w-10 h-10 text-emerald-400 mx-auto" />
          <h2 className="text-lg font-semibold text-white">
            No Groww Reports Uploaded Yet
          </h2>
          <p className="text-sm text-slate-400 max-w-md mx-auto">
            Upload your Groww Holdings or Order History Excel file (or download
            our sample Groww report) to analyze your lowest buy prices and
            enable Telegram alerts.
          </p>
          <div className="pt-2">
            <Link
              href="/upload"
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 px-5 py-2.5 text-sm font-medium text-white"
            >
              Go to Upload Page
            </Link>
          </div>
        </div>
      )}

      {/* Best Price to Enter vs Worst Price to Enter Leaderboard */}
      {stocks.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {/* Top Best Price to Enter Showcase */}
          <div className="rounded-2xl border border-emerald-500/30 bg-[#0c1820] p-4 sm:p-5 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Trophy className="w-5 h-5 text-amber-400" />
                <h2 className="text-sm sm:text-base font-semibold text-white">
                  Best Price to Enter — Biggest Drop vs Avg Buy
                </h2>
              </div>
              <Link
                href="/analyst"
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-300 hover:text-indigo-200 whitespace-nowrap"
              >
                <Sparkles className="w-3.5 h-3.5" /> AI + News Advice
              </Link>
            </div>
            <p className="text-xs text-slate-400">
              Stocks where the current price has dropped the most compared to your previous Avg Buy Price — best discount zones to enter or average down.
            </p>
            <div className="space-y-2 pt-1">
              {bestEntriesToBuy.length === 0 ? (
                <div className="text-xs text-slate-500 py-3">
                  No stocks are currently trading below your average buy price.
                </div>
              ) : (
                bestEntriesToBuy.slice(0, 3).map((s, idx) => (
                  <div
                    key={s.id}
                    onClick={() => setSelectedStockId(s.id)}
                    className="cursor-pointer rounded-xl border border-slate-800 bg-slate-900/60 hover:border-emerald-500/50 p-3 flex items-center justify-between gap-3 transition-colors"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <RankBadge rank={idx + 1} />
                      <div className="min-w-0">
                        <div className="text-sm font-semibold text-white truncate">
                          {s.company_name}
                        </div>
                        <div className="text-xs font-mono text-slate-400">
                          {s.symbol || "—"} • Avg Buy: {formatINR(s.avg_buy_price)}
                        </div>
                      </div>
                    </div>
                    <div className="text-right shrink-0">
                      <div className="font-bold text-yellow-300 bg-yellow-400/10 border border-yellow-400/30 px-2 py-0.5 rounded text-xs tabular-nums inline-block">
                        {formatINR(s.last_price)}
                      </div>
                      <div className="text-xs font-semibold text-emerald-400 tabular-nums mt-0.5">
                        {s.pct_vs_avg_buy}% ({formatINR(s.price_drop_vs_avg)} drop)
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Worst Price to Enter Showcase */}
          <div className="rounded-2xl border border-rose-500/30 bg-[#180f15] p-4 sm:p-5 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <TrendingDown className="w-5 h-5 text-rose-400" />
                <h2 className="text-sm sm:text-base font-semibold text-white">
                  Worst Price to Enter — Extended Above Avg Buy
                </h2>
              </div>
              <span className="text-[11px] text-rose-400 font-semibold uppercase tracking-wider">
                Premium vs Avg Buy
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Stocks trading highest above your Avg Buy Price right now — adding more at these levels pulls your average cost up.
            </p>
            <div className="space-y-2 pt-1">
              {worstEntriesToBuy.length === 0 ? (
                <div className="text-xs text-slate-500 py-3">
                  No stocks are currently trading above your average buy price.
                </div>
              ) : (
                worstEntriesToBuy.slice(0, 3).map((s, idx) => (
                  <div
                    key={s.id}
                    onClick={() => setSelectedStockId(s.id)}
                    className="cursor-pointer rounded-xl border border-slate-800 bg-slate-900/60 hover:border-rose-500/50 p-3 flex items-center justify-between gap-3 transition-colors"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span className="inline-flex items-center rounded-md bg-rose-500/20 text-rose-300 border border-rose-500/30 px-1.5 py-0.5 text-xs font-bold tabular-nums">
                        #{idx + 1}
                      </span>
                      <div className="min-w-0">
                        <div className="text-sm font-semibold text-white truncate">
                          {s.company_name}
                        </div>
                        <div className="text-xs font-mono text-slate-400">
                          {s.symbol || "—"} • Avg Buy: {formatINR(s.avg_buy_price)}
                        </div>
                      </div>
                    </div>
                    <div className="text-right shrink-0">
                      <div className="font-bold text-yellow-300 bg-yellow-400/10 border border-yellow-400/30 px-2 py-0.5 rounded text-xs tabular-nums inline-block">
                        {formatINR(s.last_price)}
                      </div>
                      <div className="text-xs font-semibold text-rose-400 tabular-nums mt-0.5">
                        +{s.pct_vs_avg_buy}% above Avg
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Spotlight: Best-Price Re-Entry Opportunities (Discount vs Avg Buy) */}
      {bestBuyOpportunities.length > 0 && (
        <section className="rounded-2xl border border-emerald-500/30 bg-[#0e1925] p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-emerald-300">
                Best-Price Re-Entry Opportunities ({bestBuyOpportunities.length})
              </h2>
              <p className="text-xs text-slate-400">
                Ranked from biggest drop vs Avg Buy Price — click any stock to inspect news &amp; AI entry price levels.
              </p>
            </div>
            <Link
              href="/analyst"
              className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-300 hover:text-indigo-200"
            >
              <Bot className="w-4 h-4" /> Analyze All Entries + News
            </Link>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {bestBuyOpportunities.map((s, idx) => (
              <div
                key={s.id}
                onClick={() => setSelectedStockId(s.id)}
                className="cursor-pointer rounded-xl border border-slate-800 bg-slate-900/70 hover:border-emerald-500/50 p-4 transition-colors space-y-2.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-start gap-2 min-w-0">
                    <RankBadge rank={idx + 1} />
                    <div className="min-w-0">
                      <div className="text-sm font-semibold text-white truncate">
                        {s.symbol || s.company_name}
                      </div>
                      <div className="text-xs text-slate-400 truncate max-w-[170px]">
                        {s.company_name}
                      </div>
                    </div>
                  </div>
                  <ZoneBadge zone={s.zone_status} />
                </div>
                <div className="grid grid-cols-3 gap-2 pt-1 text-xs">
                  <div>
                    <div className="text-slate-400 text-[11px]">Current Price</div>
                    <div className="font-bold text-yellow-300 bg-yellow-400/10 border border-yellow-400/30 px-1.5 py-0.5 rounded inline-block tabular-nums text-xs mt-0.5">
                      {formatINR(s.last_price)}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-400 text-[11px]">Prev Avg Buy</div>
                    <div className="font-semibold text-slate-200 tabular-nums mt-1">
                      {formatINR(s.avg_buy_price)}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-400 text-[11px]">Price Drop</div>
                    <div className="font-semibold text-emerald-400 tabular-nums mt-0.5">
                      {s.price_drop_vs_avg !== null && s.price_drop_vs_avg > 0
                        ? `-${formatINR(s.price_drop_vs_avg)}`
                        : s.price_drop_vs_avg !== null
                        ? `+${formatINR(Math.abs(s.price_drop_vs_avg))}`
                        : "—"}
                    </div>
                    <div className="text-[11px] font-medium text-emerald-300/90 tabular-nums">
                      {s.pct_vs_avg_buy !== null
                        ? `${s.pct_vs_avg_buy > 0 ? "+" : ""}${s.pct_vs_avg_buy}%`
                        : ""}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Full Holdings Table with Rank Based Ordering */}
      {stocks.length > 0 && (
        <section className="rounded-2xl border border-slate-800 bg-[#111827] overflow-hidden">
          <div className="p-4 border-b border-slate-800 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div className="relative flex-1 max-w-sm">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search stock, symbol, or ISIN..."
                className="w-full rounded-lg border border-slate-700 bg-slate-950 pl-9 pr-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
              />
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center gap-3">
              {/* Ranking Mode Selector */}
              <div className="flex flex-wrap items-center gap-1.5 text-xs bg-slate-950/70 border border-slate-800 p-1 rounded-xl">
                <span className="text-slate-400 px-2 font-medium">Rank by:</span>
                {[
                  { key: "BEST_ENTRY", label: "📉 Best to Enter (Drop vs Avg)" },
                  { key: "WORST_ENTRY", label: "⛔ Worst to Enter (Above Avg)" },
                  { key: "WORST_BUY", label: "⚠️ Peak Entry Drawdown" },
                  { key: "BEST_BUY", label: "🏆 Best Historical Gain" },
                  { key: "INVESTED", label: "💰 Invested" },
                ].map((mode) => (
                  <button
                    key={mode.key}
                    onClick={() => setRankingMode(mode.key as RankingMode)}
                    className={`rounded-lg px-2.5 py-1 font-medium transition-colors ${
                      rankingMode === mode.key
                        ? "bg-indigo-600 text-white shadow-sm"
                        : "text-slate-400 hover:text-white"
                    }`}
                  >
                    {mode.label}
                  </button>
                ))}
              </div>

              {/* Zone Filter */}
              <div className="flex flex-wrap items-center gap-1 text-xs">
                {[
                  { key: "ALL", label: "All" },
                  { key: "BELOW_BEST_BUY", label: "Below Best" },
                  { key: "NEAR_BEST_BUY", label: "Near Best" },
                  { key: "UNDERWATER", label: "Below Avg" },
                  { key: "PROFIT_ZONE", label: "In Profit" },
                ].map((tab) => (
                  <button
                    key={tab.key}
                    onClick={() => setZoneFilter(tab.key)}
                    className={`rounded-lg px-2.5 py-1.5 font-medium transition-colors ${
                      zoneFilter === tab.key
                        ? "bg-emerald-600 text-white"
                        : "bg-slate-800/80 text-slate-300 hover:bg-slate-700"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs uppercase text-slate-400 bg-slate-900/60">
                  <th className="py-3 px-3">Rank</th>
                  <th className="py-3 px-4">Stock</th>
                  <th className="py-3 px-3 text-right">Qty</th>
                  <th className="py-3 px-3 text-right">Avg Buy</th>
                  <th className="py-3 px-3 text-right text-yellow-300 font-semibold">Current Price</th>
                  <th className="py-3 px-3 text-right">vs Avg % (Entry)</th>
                  <th className="py-3 px-3 text-right">Best (Lowest) Buy</th>
                  <th className="py-3 px-3 text-right">Worst (Highest) Buy</th>
                  <th className="py-3 px-3 text-right">vs Worst %</th>
                  <th className="py-3 px-3 text-right">P&amp;L</th>
                  <th className="py-3 px-3 text-right">RSI</th>
                  <th className="py-3 px-3">Zone</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {rankedStocks.map((s) => (
                  <tr
                    key={s.id}
                    className="hover:bg-slate-800/40 transition-colors"
                  >
                    <td className="py-3 px-3 whitespace-nowrap">
                      <RankBadge rank={s.rank} />
                    </td>
                    <td className="py-3 px-4">
                      <button
                        onClick={() => setSelectedStockId(s.id)}
                        className="text-left group"
                      >
                        <div className="font-medium text-white group-hover:text-emerald-300">
                          {s.company_name}
                        </div>
                        <div className="text-xs font-mono text-slate-400">
                          {s.symbol || "⚠ Set Symbol"}
                        </div>
                      </button>
                    </td>
                    <td className="py-3 px-3 text-right tabular-nums text-slate-200">
                      {s.quantity}
                    </td>
                    <td className="py-3 px-3 text-right tabular-nums text-slate-200 font-medium">
                      {formatINR(s.avg_buy_price)}
                    </td>
                    <td className="py-3 px-3 text-right tabular-nums">
                      <span className="font-bold text-yellow-300 bg-yellow-400/10 border border-yellow-400/30 px-2 py-0.5 rounded shadow-sm inline-block">
                        {formatINR(s.last_price)}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-right tabular-nums">
                      {s.pct_vs_avg_buy !== null ? (
                        <div>
                          <div
                            className={`font-bold ${
                              s.pct_vs_avg_buy < 0
                                ? "text-emerald-400"
                                : "text-rose-400"
                            }`}
                          >
                            {s.pct_vs_avg_buy >= 0 ? "+" : ""}
                            {s.pct_vs_avg_buy}%
                          </div>
                          <div className="text-[10px] text-slate-400">
                            {s.price_drop_vs_avg !== null && s.price_drop_vs_avg > 0
                              ? `-${formatINR(s.price_drop_vs_avg)} drop`
                              : s.price_drop_vs_avg !== null
                              ? `+${formatINR(Math.abs(s.price_drop_vs_avg))} above`
                              : "—"}
                          </div>
                        </div>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-3 px-3 text-right tabular-nums font-medium text-emerald-300">
                      {formatINR(s.lowest_buy_price)}
                    </td>
                    <td className="py-3 px-3 text-right tabular-nums font-medium text-rose-300">
                      {formatINR(s.highest_buy_price ?? s.avg_buy_price)}
                    </td>
                    <td
                      className={`py-3 px-3 text-right tabular-nums font-semibold ${
                        (s.pct_vs_worst_buy ?? 0) >= 0
                          ? "text-emerald-400"
                          : "text-rose-400"
                      }`}
                    >
                      {s.pct_vs_worst_buy !== null
                        ? `${s.pct_vs_worst_buy >= 0 ? "+" : ""}${s.pct_vs_worst_buy}%`
                        : "—"}
                    </td>
                    <td
                      className={`py-3 px-3 text-right tabular-nums font-medium ${
                        (s.unrealized_pnl ?? 0) >= 0
                          ? "text-emerald-400"
                          : "text-rose-400"
                      }`}
                    >
                      {s.unrealized_pnl !== null ? (
                        <div>
                          <div>{formatINR(s.unrealized_pnl)}</div>
                          <div className="text-xs opacity-80">
                            {s.unrealized_pnl_pct}%
                          </div>
                        </div>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-3 px-3 text-right tabular-nums text-slate-300">
                      {s.rsi_14 !== null ? s.rsi_14.toFixed(1) : "—"}
                    </td>
                    <td className="py-3 px-3">
                      <ZoneBadge zone={s.zone_status} />
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          onClick={() => setSelectedStockId(s.id)}
                          title="Inspect / Edit / AI Analysis"
                          className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-700"
                        >
                          <SlidersHorizontal className="w-4 h-4" />
                        </button>
                        <button
                          onClick={() => handleDelete(s)}
                          title="Delete stock"
                          className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-700"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <StockDetailModal
        stockId={selectedStockId}
        onClose={() => setSelectedStockId(null)}
        onUpdated={loadData}
      />
    </div>
  );
}

