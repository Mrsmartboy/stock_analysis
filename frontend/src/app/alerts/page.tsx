"use client";

import { useCallback, useEffect, useState } from "react";
import {
  BellRing,
  CheckCircle2,
  Loader2,
  Plus,
  Radio,
  Save,
  Send,
  Trash2,
} from "lucide-react";
import { api, formatINR } from "@/lib/api";
import type { AlertLog, AlertRule, AppSettings, StockItem } from "@/types/stock";

export default function AlertsPage() {
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [stocks, setStocks] = useState<StockItem[]>([]);
  const [rules, setRules] = useState<AlertRule[]>([]);
  const [logs, setLogs] = useState<AlertLog[]>([]);

  const [botToken, setBotToken] = useState("");
  const [chatId, setChatId] = useState("");
  const [alertsEnabled, setAlertsEnabled] = useState(true);
  const [autoCreate, setAutoCreate] = useState(true);
  const [marketHoursOnly, setMarketHoursOnly] = useState(true);
  const [intervalMins, setIntervalMins] = useState("15");
  const [nearBestPct, setNearBestPct] = useState("3");

  const [detectedChats, setDetectedChats] = useState<
    Array<{
      chat_id: string;
      username?: string;
      first_name?: string;
      last_text?: string;
    }>
  >([]);

  // New rule form
  const [newStockId, setNewStockId] = useState("");
  const [newRuleType, setNewRuleType] =
    useState<AlertRule["rule_type"]>("BELOW_BEST_BUY");
  const [newThreshold, setNewThreshold] = useState("");
  const [newTolerance, setNewTolerance] = useState("3");
  const [newCooldown, setNewCooldown] = useState("240");

  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [cfg, stks, rls, lgs] = await Promise.all([
        api.getSettings(),
        api.getStocks(),
        api.getAlertRules(),
        api.getAlertLogs(50),
      ]);
      setSettings(cfg);
      setChatId(cfg.telegram_chat_id);
      setAlertsEnabled(cfg.alerts_enabled);
      setAutoCreate(cfg.auto_create_best_buy_alerts);
      setMarketHoursOnly(cfg.market_hours_only);
      setIntervalMins(String(cfg.check_interval_minutes));
      setNearBestPct(String(cfg.default_near_best_pct));
      setStocks(stks);
      if (stks.length > 0 && !newStockId) {
        setNewStockId(String(stks[0].id));
      }
      setRules(rls);
      setLogs(lgs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load alerts.");
    }
  }, [newStockId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleSaveSettings(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await api.updateSettings({
        telegram_bot_token: botToken.trim() || undefined,
        telegram_chat_id: chatId.trim(),
        alerts_enabled: alertsEnabled,
        auto_create_best_buy_alerts: autoCreate,
        market_hours_only: marketHoursOnly,
        check_interval_minutes: Number(intervalMins) || 15,
        default_near_best_pct: Number(nearBestPct) || 3,
      });
      setSettings(updated);
      setBotToken("");
      setMessage("Telegram & scheduler settings saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save settings.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDetectChat() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.detectTelegramChats(botToken.trim() || undefined);
      setDetectedChats(res.chats);
      if (res.chats.length === 0) {
        setMessage(
          "No recent messages found. Open Telegram, send '/start' to your bot, then click Detect again."
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not detect Chat ID.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSendTest() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await api.sendTestTelegram(
        botToken.trim() || undefined,
        chatId.trim() || undefined
      );
      setMessage("Test alert sent! Check your Telegram app.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Test message failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSendDropSummary() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.sendDropSummary(false);
      setMessage(
        `Sent Telegram summary for ${res.dropped_count} dropped stock(s) in ${res.chunks_sent} message(s).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send drop summary.");
    } finally {
      setBusy(false);
    }
  }

  async function handleScanNow(ignoreCooldown: boolean) {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.scanAlerts(true, ignoreCooldown);
      setMessage(
        `Scanned ${res.checked_stocks} stocks: ${res.triggered_count} triggered, ${res.sent_count} sent, ${res.failed_count} failed, ${res.skipped_cooldown_count} cooldown-skipped.`
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scan failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateRule(e: React.FormEvent) {
    e.preventDefault();
    if (!newStockId) return;
    setBusy(true);
    setError(null);
    try {
      await api.createAlertRule({
        stock_id: Number(newStockId),
        rule_type: newRuleType,
        threshold_value:
          newRuleType === "TARGET_PRICE" && newThreshold
            ? Number(newThreshold)
            : null,
        tolerance_pct: Number(newTolerance) || 3,
        cooldown_minutes: Number(newCooldown) || 240,
      });
      setMessage("Alert rule added.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create rule.");
    } finally {
      setBusy(false);
    }
  }

  async function handleToggleRule(rule: AlertRule) {
    try {
      await api.updateAlertRule(rule.id, { is_active: !rule.is_active });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update rule.");
    }
  }

  async function handleDeleteRule(ruleId: number) {
    try {
      await api.deleteAlertRule(ruleId);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete rule.");
    }
  }

  return (
    <div className="space-y-6 max-w-6xl">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            Telegram Alerts &amp; Price Rules
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Connect your Telegram Bot and configure automated price checks for
            stocks trading near or below your best buy prices.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={handleSendDropSummary}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 px-3.5 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            Send Price Drops Now
          </button>
          <button
            onClick={() => handleScanNow(false)}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 px-3.5 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            {busy ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <BellRing className="w-4 h-4" />
            )}
            Scan &amp; Alert Now
          </button>
          <button
            onClick={() => handleScanNow(true)}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700 px-3.5 py-2 text-sm font-medium text-slate-200 disabled:opacity-50"
          >
            Force Scan (Ignore Cooldown)
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
          {message}
        </div>
      )}

      {/* Telegram & Scheduler Settings */}
      <form
        onSubmit={handleSaveSettings}
        className="rounded-2xl border border-slate-800 bg-[#111827] p-6 space-y-5"
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-white">
              Telegram Bot Setup
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              1) Create a bot via @BotFather on Telegram → 2) Paste Bot Token →
              3) Send &quot;/start&quot; to your bot and click &quot;Detect My
              Chat ID&quot;.
            </p>
          </div>
          {settings?.telegram_bot_configured && (
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 rounded-full px-3 py-1">
              <CheckCircle2 className="w-3.5 h-3.5" /> Connected
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Telegram Bot Token{" "}
              {settings?.telegram_bot_token_masked
                ? `(Current: ${settings.telegram_bot_token_masked})`
                : ""}
            </label>
            <input
              type="password"
              value={botToken}
              onChange={(e) => setBotToken(e.target.value)}
              placeholder={
                settings?.telegram_bot_token_masked
                  ? "Leave blank to keep existing token"
                  : "123456789:ABCdef..."
              }
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Telegram Chat ID
            </label>
            <div className="flex gap-2">
              <input
                value={chatId}
                onChange={(e) => setChatId(e.target.value)}
                placeholder="e.g. 987654321"
                className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
              />
              <button
                type="button"
                onClick={handleDetectChat}
                disabled={busy}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700 px-3 py-2 text-xs font-medium text-slate-200 whitespace-nowrap"
              >
                <Radio className="w-3.5 h-3.5 text-emerald-400" />
                Detect Chat ID
              </button>
            </div>
          </div>
        </div>

        {detectedChats.length > 0 && (
          <div className="rounded-xl border border-slate-700 bg-slate-900/80 p-3 space-y-2">
            <div className="text-xs font-medium text-slate-300">
              Select your Telegram chat:
            </div>
            <div className="flex flex-wrap gap-2">
              {detectedChats.map((c) => (
                <button
                  key={c.chat_id}
                  type="button"
                  onClick={() => setChatId(c.chat_id)}
                  className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-1.5 text-xs text-emerald-200 hover:bg-emerald-500/20"
                >
                  {c.first_name || c.username || "Chat"} ({c.chat_id})
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t border-slate-800">
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Scan Interval (Minutes)
            </label>
            <input
              type="number"
              min="1"
              max="1440"
              value={intervalMins}
              onChange={(e) => setIntervalMins(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Default &quot;Near Best Buy&quot; (%)
            </label>
            <input
              type="number"
              step="0.5"
              min="0.5"
              max="50"
              value={nearBestPct}
              onChange={(e) => setNearBestPct(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500"
            />
          </div>
          <div className="flex flex-col justify-center gap-2 text-xs text-slate-300 pt-2">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={alertsEnabled}
                onChange={(e) => setAlertsEnabled(e.target.checked)}
                className="rounded border-slate-600 bg-slate-900 text-emerald-500"
              />
              Enable Background Telegram Alerts
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={marketHoursOnly}
                onChange={(e) => setMarketHoursOnly(e.target.checked)}
                className="rounded border-slate-600 bg-slate-900 text-emerald-500"
              />
              NSE Market Hours Only (Mon–Fri 09:15–15:35 IST)
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={autoCreate}
                onChange={(e) => setAutoCreate(e.target.checked)}
                className="rounded border-slate-600 bg-slate-900 text-emerald-500"
              />
              Auto-create Best-Buy rules on Excel upload
            </label>
          </div>
        </div>

        <div className="flex flex-wrap gap-2.5">
          <button
            type="submit"
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            <Save className="w-4 h-4" />
            Save Settings
          </button>
          <button
            type="button"
            onClick={handleSendTest}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-lg border border-indigo-500/40 bg-indigo-500/15 hover:bg-indigo-500/25 px-4 py-2 text-sm font-medium text-indigo-200 disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            Send Test Telegram Message
          </button>
        </div>
      </form>

      {/* Create Alert Rule */}
      {stocks.length > 0 && (
        <form
          onSubmit={handleCreateRule}
          className="rounded-2xl border border-slate-800 bg-[#111827] p-5 space-y-4"
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-white">
              Add Alert Rule
            </h2>
            <button
              type="button"
              onClick={async () => {
                await api.ensureBestBuyRules();
                setMessage("Ensured Best-Buy alert rules for all uploaded stocks.");
                loadAll();
              }}
              className="text-xs font-medium text-emerald-300 hover:text-emerald-200"
            >
              + Auto-Create Best-Buy Rules for All Stocks
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Stock</label>
              <select
                value={newStockId}
                onChange={(e) => setNewStockId(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                {stocks.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.symbol || s.company_name} (Best: ₹{s.lowest_buy_price})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Rule Type
              </label>
              <select
                value={newRuleType}
                onChange={(e) =>
                  setNewRuleType(e.target.value as AlertRule["rule_type"])
                }
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="BELOW_BEST_BUY">Below Best Buy Price</option>
                <option value="NEAR_BEST_BUY">Near Best Buy (%)</option>
                <option value="TARGET_PRICE">Target Price (&gt;= ₹)</option>
                <option value="DROP_FROM_AVG_PCT">Drop Below Avg (%)</option>
              </select>
            </div>

            {newRuleType === "TARGET_PRICE" ? (
              <div>
                <label className="block text-xs text-slate-400 mb-1">
                  Target Price (₹)
                </label>
                <input
                  type="number"
                  step="0.01"
                  required
                  value={newThreshold}
                  onChange={(e) => setNewThreshold(e.target.value)}
                  placeholder="e.g. 1600"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
            ) : (
              <div>
                <label className="block text-xs text-slate-400 mb-1">
                  Tolerance (%)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={newTolerance}
                  onChange={(e) => setNewTolerance(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
            )}

            <div>
              <label className="block text-xs text-slate-400 mb-1">
                Cooldown (Mins)
              </label>
              <input
                type="number"
                min="1"
                value={newCooldown}
                onChange={(e) => setNewCooldown(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
            </div>

            <button
              type="submit"
              disabled={busy}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-sm font-medium text-white"
            >
              <Plus className="w-4 h-4" />
              Add Rule
            </button>
          </div>
        </form>
      )}

      {/* Active Rules */}
      <section className="rounded-2xl border border-slate-800 bg-[#111827] p-5 space-y-3">
        <h2 className="text-base font-semibold text-white">
          Configured Alert Rules ({rules.length})
        </h2>
        {rules.length === 0 ? (
          <p className="text-sm text-slate-400">
            No alert rules yet. Upload a Groww Excel report or click Add Rule
            above.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs uppercase text-slate-400">
                  <th className="py-2.5 pr-3">Stock</th>
                  <th className="py-2.5 pr-3">Rule</th>
                  <th className="py-2.5 pr-3">Condition</th>
                  <th className="py-2.5 pr-3">Cooldown</th>
                  <th className="py-2.5 pr-3">Status</th>
                  <th className="py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {rules.map((r) => (
                  <tr key={r.id}>
                    <td className="py-2.5 pr-3">
                      <div className="font-medium text-white">
                        {r.stock_symbol || r.stock_name}
                      </div>
                      <div className="text-xs text-slate-400">
                        {r.stock_name}
                      </div>
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-xs text-slate-200">
                      {r.rule_type}
                    </td>
                    <td className="py-2.5 pr-3 text-slate-300 tabular-nums">
                      {r.rule_type === "TARGET_PRICE"
                        ? `>= ${formatINR(r.threshold_value)}`
                        : r.rule_type === "BELOW_BEST_BUY"
                        ? "<= Best Buy Price"
                        : `${r.tolerance_pct}%`}
                    </td>
                    <td className="py-2.5 pr-3 text-slate-400 text-xs">
                      {r.cooldown_minutes} min
                    </td>
                    <td className="py-2.5 pr-3">
                      <button
                        onClick={() => handleToggleRule(r)}
                        className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          r.is_active
                            ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                            : "bg-slate-800 text-slate-400 border border-slate-700"
                        }`}
                      >
                        {r.is_active ? "Active" : "Paused"}
                      </button>
                    </td>
                    <td className="py-2.5 text-right">
                      <button
                        onClick={() => handleDeleteRule(r.id)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-800"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Alert Logs */}
      <section className="rounded-2xl border border-slate-800 bg-[#111827] p-5 space-y-3">
        <h2 className="text-base font-semibold text-white">
          Telegram Alert History ({logs.length})
        </h2>
        {logs.length === 0 ? (
          <p className="text-sm text-slate-400">No alerts triggered yet.</p>
        ) : (
          <div className="space-y-2.5">
            {logs.map((l) => (
              <div
                key={l.id}
                className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5 text-xs space-y-1.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-white text-sm">
                      {l.stock_symbol || l.stock_name}
                    </span>
                    <span className="font-mono text-slate-400">
                      {l.rule_type}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 font-medium ${
                        l.status === "SENT"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : l.status === "FAILED"
                          ? "bg-rose-500/15 text-rose-300"
                          : "bg-amber-500/15 text-amber-300"
                      }`}
                    >
                      {l.status}
                    </span>
                  </div>
                  <span className="text-slate-400">
                    {new Date(l.created_at).toLocaleString()}
                  </span>
                </div>
                <div className="text-slate-300 tabular-nums">
                  Trigger Price: {formatINR(l.trigger_price)} | Reference:{" "}
                  {formatINR(l.reference_price)}
                </div>
                {l.ai_insight && (
                  <div className="text-indigo-200 bg-indigo-950/30 border border-indigo-500/20 rounded-lg p-2">
                    AI Insight: {l.ai_insight}
                  </div>
                )}
                {l.error_message && (
                  <div className="text-rose-300">Error: {l.error_message}</div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

