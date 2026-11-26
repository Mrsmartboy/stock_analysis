"use client";

import { useEffect, useState } from "react";
import { BellPlus, Bot, Loader2, Save, Sparkles, X } from "lucide-react";
import { api, formatINR } from "@/lib/api";
import type { StockItem, TransactionItem } from "@/types/stock";
import { ZoneBadge } from "./ZoneBadge";

interface EntryAdvice {
  advice: string;
  news: Array<{ title: string; summary: string; publisher: string; published: string }>;
}

interface Props {
  stockId: number | null;
  onClose: () => void;
  onUpdated: () => void;
}

export function StockDetailModal({ stockId, onClose, onUpdated }: Props) {
  const [stock, setStock] = useState<StockItem | null>(null);
  const [transactions, setTransactions] = useState<TransactionItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [entryAdvice, setEntryAdvice] = useState<EntryAdvice | null>(null);
  const [loadingAdvice, setLoadingAdvice] = useState(false);

  const [symbol, setSymbol] = useState("");
  const [lowestBuy, setLowestBuy] = useState("");
  const [highestBuy, setHighestBuy] = useState("");
  const [avgBuy, setAvgBuy] = useState("");
  const [targetPrice, setTargetPrice] = useState("");
  const [nearPct, setNearPct] = useState("3");

  useEffect(() => {
    if (!stockId) return;
    setLoading(true);
    setError(null);
    setNotice(null);
    api
      .getStockDetail(stockId)
      .then((res) => {
        setStock(res.stock);
        setTransactions(res.transactions);
        setSymbol(res.stock.symbol || "");
        setLowestBuy(String(res.stock.lowest_buy_price));
        setHighestBuy(
          res.stock.highest_buy_price ? String(res.stock.highest_buy_price) : ""
        );
        setAvgBuy(String(res.stock.avg_buy_price));
        setTargetPrice(
          res.stock.target_price ? String(res.stock.target_price) : ""
        );
        setNearPct(String(res.stock.near_best_pct ?? 3));
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [stockId]);

  if (!stockId) return null;

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!stock) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.updateStock(stock.id, {
        symbol: symbol.trim() || undefined,
        lowest_buy_price: Number(lowestBuy),
        highest_buy_price: highestBuy.trim() ? Number(highestBuy) : undefined,
        avg_buy_price: Number(avgBuy),
        target_price: targetPrice.trim() ? Number(targetPrice) : undefined,
        near_best_pct: Number(nearPct),
      });
      setStock(updated);
      setNotice("Saved stock settings & synced symbol.");
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update stock.");
    } finally {
      setSaving(false);
    }
  }

  async function handleAnalyze() {
    if (!stock) return;
    setAnalyzing(true);
    setError(null);
    try {
      const res = await api.analyzeStock(stock.id);
      setStock({ ...stock, ai_summary: res.analysis, ai_updated_at: res.generated_at });
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleCreateBestBuyAlert() {    if (!stock) return;
    setError(null);
    try {
      await api.createAlertRule({
        stock_id: stock.id,
        rule_type: "BELOW_BEST_BUY",
        tolerance_pct: 0,
        cooldown_minutes: 240,
      });
      setNotice("Added Telegram alert for Below Best Buy Price.");
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add alert rule.");
    }
  }

  async function handleEntryAdvice() {
    if (!stock) return;
    setLoadingAdvice(true);
    setError(null);
    try {
      const res = await api.getEntryAdvice(stock.id);
      setEntryAdvice({ advice: res.advice, news: res.news });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Entry advice request failed.");
    } finally {
      setLoadingAdvice(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-[#111827] border border-slate-800 rounded-2xl max-w-3xl w-full max-h-[90vh] overflow-y-auto shadow-2xl">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800 sticky top-0 bg-[#111827] z-10">
          <div>
            <h2 className="text-lg font-semibold text-white">
              {stock ? stock.company_name : "Loading Stock..."}
            </h2>
            {stock && (
              <div className="flex items-center gap-2 mt-1 text-xs text-slate-400">
                <span className="font-mono text-slate-300">
                  {stock.symbol || "Unresolved Symbol"}
                </span>
                {stock.isin && <span>• ISIN: {stock.isin}</span>}
                <ZoneBadge zone={stock.zone_status} />
              </div>
            )}
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-6">
          {loading && (
            <div className="flex items-center gap-2 text-slate-400 text-sm">
              <Loader2 className="w-4 h-4 animate-spin" /> Loading details...
            </div>
          )}

          {error && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-300">
              {error}
            </div>
          )}
          {notice && (
            <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-300">
              {notice}
            </div>
          )}

          {stock && (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
                <div className="rounded-xl border border-yellow-500/40 bg-yellow-500/10 p-3">
                  <div className="text-xs font-semibold text-yellow-300/90 uppercase tracking-wider">
                    Current Price (Live)
                  </div>
                  <div className="text-lg font-bold text-yellow-300 tabular-nums mt-0.5">
                    {formatINR(stock.last_price)}
                  </div>
                </div>
                <div className="rounded-xl border border-emerald-500/30 bg-slate-900/60 p-3">
                  <div className="text-xs text-slate-400">Best (Lowest) Buy</div>
                  <div className="text-base font-semibold text-emerald-300 tabular-nums mt-0.5">
                    {formatINR(stock.lowest_buy_price)}
                  </div>
                  <div className="text-[11px] text-emerald-400 font-medium tabular-nums mt-0.5">
                    {stock.pct_vs_best_buy !== null
                      ? `${stock.pct_vs_best_buy >= 0 ? "+" : ""}${stock.pct_vs_best_buy}% vs best`
                      : "—"}
                  </div>
                </div>
                <div className="rounded-xl border border-rose-500/30 bg-slate-900/60 p-3">
                  <div className="text-xs text-slate-400">Worst (Highest) Buy</div>
                  <div className="text-base font-semibold text-rose-300 tabular-nums mt-0.5">
                    {formatINR(stock.highest_buy_price ?? stock.avg_buy_price)}
                  </div>
                  <div className={`text-[11px] font-medium tabular-nums mt-0.5 ${
                    (stock.pct_vs_worst_buy ?? 0) >= 0 ? "text-emerald-400" : "text-rose-400"
                  }`}>
                    {stock.pct_vs_worst_buy !== null
                      ? `${stock.pct_vs_worst_buy >= 0 ? "+" : ""}${stock.pct_vs_worst_buy}% vs worst`
                      : "—"}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
                  <div className="text-xs text-slate-400">Avg Buy Price</div>
                  <div className="text-base font-semibold text-slate-200 tabular-nums mt-0.5">
                    {formatINR(stock.avg_buy_price)}
                  </div>
                  <div className="text-[11px] text-slate-400 tabular-nums mt-0.5">
                    {stock.quantity} shares
                  </div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3 col-span-2 sm:col-span-1">
                  <div className="text-xs text-slate-400">RSI (14) / 52W Range</div>
                  <div className="text-xs font-medium text-slate-200 tabular-nums mt-1">
                    {stock.rsi_14 !== null ? `RSI ${stock.rsi_14.toFixed(1)}` : "—"}
                  </div>
                  <div className="text-[11px] text-slate-400 tabular-nums mt-0.5">
                    {formatINR(stock.week52_low)}–{formatINR(stock.week52_high)}
                  </div>
                </div>
              </div>

              {/* Best Price & Worst Price Comparison Breakdown */}
              <div className="rounded-xl border border-slate-800 bg-[#0e1626] p-4 space-y-2.5">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Entry Price Comparison (vs Avg Buy, Lowest &amp; Peak Buy)
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-1 text-sm">
                  <div className="rounded-lg border border-emerald-500/25 bg-slate-900/80 p-3">
                    <div className="text-xs text-emerald-400 font-medium">★ Best Price to Enter Check (vs Avg Buy):</div>
                    <div className="text-sm font-semibold text-white mt-1">
                      {stock.avg_buy_price > 0 && stock.last_price !== null ? (
                        stock.last_price < stock.avg_buy_price ? (
                          <span className="text-emerald-400">
                            Dropped {formatINR(stock.avg_buy_price - stock.last_price)} ({stock.pct_vs_avg_buy}%) below your Avg Buy of {formatINR(stock.avg_buy_price)} — Discount Entry Zone!
                          </span>
                        ) : (
                          <span className="text-amber-300">
                            +{formatINR(stock.last_price - stock.avg_buy_price)} (+{stock.pct_vs_avg_buy}%) above your Avg Buy of {formatINR(stock.avg_buy_price)} — Higher than average
                          </span>
                        )
                      ) : "—"}
                    </div>
                  </div>

                  <div className="rounded-lg border border-rose-500/20 bg-slate-900/80 p-3">
                    <div className="text-xs text-rose-400 font-medium">⚠️ Historical Buy Range (Best vs Peak):</div>
                    <div className="text-sm font-semibold text-white mt-1">
                      {stock.highest_buy_price && stock.highest_buy_price > 0 && stock.last_price !== null ? (
                        stock.last_price >= stock.highest_buy_price ? (
                          <span className="text-emerald-400">
                            Above peak buy {formatINR(stock.highest_buy_price)} (+{stock.pct_vs_worst_buy}%) &amp; lowest buy {formatINR(stock.lowest_buy_price)} (+{stock.pct_vs_best_buy}%)
                          </span>
                        ) : (
                          <span className="text-rose-400">
                            {stock.pct_vs_worst_buy}% vs peak buy {formatINR(stock.highest_buy_price)} • Lowest buy was {formatINR(stock.lowest_buy_price)}
                          </span>
                        )
                      ) : (
                        <span className="text-slate-300">
                          Single buy entry recorded at {formatINR(stock.avg_buy_price)}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="rounded-lg border border-slate-800/80 bg-slate-900/80 p-3">
                    <div className="text-xs text-slate-400">Overall Position &amp; P&amp;L:</div>
                    <div className="text-sm font-semibold text-white mt-1">
                      {stock.unrealized_pnl !== null ? (
                        <span className={stock.unrealized_pnl >= 0 ? "text-emerald-400" : "text-rose-400"}>
                          {stock.unrealized_pnl >= 0 ? "+" : ""}{formatINR(stock.unrealized_pnl)} ({stock.unrealized_pnl_pct}%) on {stock.quantity} shares
                        </span>
                      ) : "—"}
                    </div>
                  </div>
                </div>
              </div>

              <form onSubmit={handleSave} className="rounded-xl border border-slate-800 bg-slate-900/40 p-4 space-y-4">
                <div className="text-sm font-medium text-slate-200">
                  Edit Ticker &amp; Buy-Price Thresholds
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">
                      NSE/BSE Symbol
                    </label>
                    <input
                      value={symbol}
                      onChange={(e) => setSymbol(e.target.value)}
                      placeholder="e.g. RELIANCE.NS"
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">
                      Best (Lowest) Buy Price
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={lowestBuy}
                      onChange={(e) => setLowestBuy(e.target.value)}
                      required
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">
                      Worst (Highest) Buy Price
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={highestBuy}
                      onChange={(e) => setHighestBuy(e.target.value)}
                      placeholder="e.g. 520.00"
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">
                      Avg Buy Price
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={avgBuy}
                      onChange={(e) => setAvgBuy(e.target.value)}
                      required
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">
                      Target Profit Price (Optional)
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={targetPrice}
                      onChange={(e) => setTargetPrice(e.target.value)}
                      placeholder="e.g. 1600"
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">
                      Near Best Tolerance (%)
                    </label>
                    <input
                      type="number"
                      step="0.5"
                      value={nearPct}
                      onChange={(e) => setNearPct(e.target.value)}
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
                    />
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="submit"
                    disabled={saving}
                    className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
                  >
                    {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
                    Save Changes
                  </button>
                  <button
                    type="button"
                    onClick={handleCreateBestBuyAlert}
                    className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700 px-4 py-2 text-sm font-medium text-slate-200"
                  >
                    <BellPlus className="w-4 h-4" />
                    Add Best-Buy Alert
                  </button>
                </div>
              </form>

              <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-sm font-medium text-white">
                    <Bot className="w-4 h-4 text-emerald-400" />
                    AI Stock Analysis
                  </div>
                  <button
                    onClick={handleAnalyze}
                    disabled={analyzing}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
                  >
                    {analyzing ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Bot className="w-3.5 h-3.5" />
                    )}
                    {stock.ai_summary ? "Refresh AI Analysis" : "Analyze with AI"}
                  </button>
                </div>
                {stock.ai_summary ? (
                  <div className="text-sm text-slate-300 whitespace-pre-wrap leading-relaxed bg-slate-950/70 rounded-lg p-3.5 border border-slate-800">
                    {stock.ai_summary}
                  </div>
                ) : (
                  <p className="text-xs text-slate-400">
                    Click &quot;Analyze with AI&quot; to evaluate this stock&apos;s current price against your lowest buy entry, 52W range, and RSI.
                  </p>
                )}
              </div>

              {/* Smart Entry Advisor */}
              <div className="rounded-xl border border-indigo-500/30 bg-[#0d1428] p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-sm font-semibold text-indigo-300">
                    <Sparkles className="w-4 h-4" />
                    Smart Entry Advisor — Best Price to Accumulate
                  </div>
                  <button
                    onClick={handleEntryAdvice}
                    disabled={loadingAdvice || !stock.symbol}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
                  >
                    {loadingAdvice ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Sparkles className="w-3.5 h-3.5" />
                    )}
                    {entryAdvice ? "Refresh Entry Advice" : "Analyse Entry Price + News"}
                  </button>
                </div>
                {!stock.symbol && (
                  <p className="text-xs text-amber-300">
                    ⚠ Set the NSE/BSE symbol above first to enable news-based entry analysis.
                  </p>
                )}
                {!entryAdvice && stock.symbol && !loadingAdvice && (
                  <p className="text-xs text-slate-400">
                    Click &quot;Analyse Entry Price + News&quot; to get an AI-powered entry zone recommendation based on
                    technical support levels, 52W low, DMAs, RSI, and live news sentiment.
                  </p>
                )}
                {loadingAdvice && (
                  <div className="flex items-center gap-2 text-xs text-indigo-300">
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    Fetching news &amp; computing entry zones...
                  </div>
                )}
                {entryAdvice && (
                  <>
                    <div className="text-sm text-slate-200 whitespace-pre-wrap leading-relaxed bg-slate-950/70 rounded-lg p-3.5 border border-slate-800">
                      {entryAdvice.advice}
                    </div>
                    {entryAdvice.news.length > 0 && (
                      <div className="space-y-1.5">
                        <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
                          Recent News Used in Analysis
                        </div>
                        {entryAdvice.news.map((n, i) => (
                          <div
                            key={i}
                            className="rounded-lg border border-slate-800/80 bg-slate-900/60 px-3 py-2"
                          >
                            <div className="text-xs font-medium text-white">{n.title}</div>
                            <div className="text-[11px] text-slate-400 mt-0.5">
                              {n.publisher} • {n.published}
                            </div>
                            {n.summary && (
                              <div className="text-[11px] text-slate-500 mt-0.5 line-clamp-2">
                                {n.summary}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                    {entryAdvice.news.length === 0 && (
                      <p className="text-[11px] text-slate-500">
                        No recent news found for this stock — analysis based on technicals only.
                      </p>
                    )}
                  </>
                )}
              </div>

              {transactions.length > 0 ? (
                <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-4">
                  <div className="flex items-center justify-between mb-3">
                    <div className="text-sm font-semibold text-white">
                      When I Bought — Purchase History ({transactions.length} trade{transactions.length > 1 ? "s" : ""})
                    </div>
                    <span className="text-xs text-slate-400">
                      Consolidated as 1 stock ({stock.quantity} shares total)
                    </span>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="text-slate-400 border-b border-slate-800">
                          <th className="py-2 pr-3">Date Bought</th>
                          <th className="py-2 pr-3">Type</th>
                          <th className="py-2 pr-3 text-right">Qty</th>
                          <th className="py-2 pr-3 text-right">Buy Price</th>
                          <th className="py-2 pr-3 text-right">Total Cost</th>
                          <th className="py-2 pr-3 text-right">vs Current Price</th>
                          <th className="py-2">Note</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/60">
                        {(() => {
                          const buyTxs = transactions.filter((x) => x.order_type === "BUY");
                          const minP = buyTxs.length > 0 ? Math.min(...buyTxs.map((x) => x.price)) : stock.lowest_buy_price;
                          const maxP = buyTxs.length > 0 ? Math.max(...buyTxs.map((x) => x.price)) : (stock.highest_buy_price ?? stock.avg_buy_price);
                          const hasMulti = maxP > minP;

                          return transactions.map((t) => {
                            const isBest = t.order_type === "BUY" && Math.abs(t.price - minP) < 0.001;
                            const isWorst = t.order_type === "BUY" && hasMulti && Math.abs(t.price - maxP) < 0.001;
                            const diffVsCurrent =
                              stock.last_price !== null && t.price > 0
                                ? ((stock.last_price - t.price) / t.price) * 100
                                : null;
                            return (
                              <tr key={t.id} className="text-slate-300">
                                <td className="py-2.5 pr-3 text-white font-medium">
                                  {t.trade_date || "Recorded Purchase"}
                                </td>
                                <td className="py-2.5 pr-3 font-medium">
                                  <span
                                    className={
                                      t.order_type === "BUY"
                                        ? "text-emerald-400"
                                        : "text-rose-400"
                                    }
                                  >
                                    {t.order_type}
                                  </span>
                                </td>
                                <td className="py-2.5 pr-3 text-right tabular-nums text-slate-200">
                                  {t.quantity}
                                </td>
                                <td className="py-2.5 pr-3 text-right tabular-nums font-medium text-white">
                                  {formatINR(t.price)}
                                </td>
                                <td className="py-2.5 pr-3 text-right tabular-nums text-slate-300">
                                  {formatINR(t.quantity * t.price)}
                                </td>
                                <td className="py-2.5 pr-3 text-right tabular-nums font-semibold">
                                  {diffVsCurrent !== null ? (
                                    <span className={diffVsCurrent >= 0 ? "text-emerald-400" : "text-rose-400"}>
                                      {diffVsCurrent >= 0 ? "+" : ""}{diffVsCurrent.toFixed(1)}%
                                    </span>
                                  ) : "—"}
                                </td>
                                <td className="py-2.5">
                                  {isBest && (
                                    <span className="inline-flex items-center rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 px-2 py-0.5 text-[10px] font-semibold whitespace-nowrap mr-1">
                                      ★ Best Buy (Lowest)
                                    </span>
                                  )}
                                  {isWorst && (
                                    <span className="inline-flex items-center rounded-full bg-rose-500/20 text-rose-300 border border-rose-500/40 px-2 py-0.5 text-[10px] font-semibold whitespace-nowrap">
                                      ⚠️ Worst Buy (Highest)
                                    </span>
                                  )}
                                  {!isBest && !isWorst && !hasMulti && (
                                    <span className="inline-flex items-center rounded-full bg-slate-800 text-slate-300 border border-slate-700 px-2 py-0.5 text-[10px] font-medium whitespace-nowrap">
                                      Single Entry
                                    </span>
                                  )}
                                </td>
                              </tr>
                            );
                          });
                        })()}
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : (
                <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-4">
                  <div className="text-sm font-semibold text-white mb-1">
                    When I Bought — Entry Summary
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed">
                    Recorded position of <strong className="text-slate-200">{stock.quantity} shares</strong> at an average buy price of <strong className="text-emerald-300">{formatINR(stock.avg_buy_price)}</strong> (Lowest entry: <strong className="text-emerald-300">{formatINR(stock.lowest_buy_price)}</strong>, Peak/Worst entry: <strong className="text-rose-300">{formatINR(stock.highest_buy_price ?? stock.avg_buy_price)}</strong>).
                    Upload your Groww <em>Order History</em> report to automatically display date-by-date timestamps for each lot you purchased.
                  </p>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

