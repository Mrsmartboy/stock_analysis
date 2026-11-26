"use client";

import { useState } from "react";
import { Bot, Loader2, Send, Sparkles } from "lucide-react";
import { api } from "@/lib/api";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

const QUICK_PROMPTS = [
  "Which of my uploaded stocks are trading near or below my lowest (best) buy price right now?",
  "Analyze my portfolio risk concentration and highlight stocks with oversold RSI.",
  "Which stocks are in good profit and where should I consider setting target alerts?",
  "For each of my stocks, what is the best price to accumulate more based on technical support levels and current RSI?",
  "Which of my stocks have the most negative news sentiment and should I avoid averaging down?",
];

export default function AnalystPage() {
  const [report, setReport] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [entryOverview, setEntryOverview] = useState<{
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
  } | null>(null);
  const [loadingEntryOverview, setLoadingEntryOverview] = useState(false);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleGenerateFullReport() {
    setGenerating(true);
    setError(null);
    try {
      const res = await api.analyzePortfolio();
      setReport(res.analysis);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to run AI analysis."
      );
    } finally {
      setGenerating(false);
    }
  }

  async function handleGenerateEntryOverview() {
    setLoadingEntryOverview(true);
    setError(null);
    try {
      const res = await api.getEntryOverview();
      setEntryOverview(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to run Best & Worst Entry + News analysis."
      );
    } finally {
      setLoadingEntryOverview(false);
    }
  }

  async function submitQuestion(text: string) {
    const trimmed = text.trim();
    if (!trimmed || chatLoading) return;

    setError(null);
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setQuestion("");
    setChatLoading(true);

    try {
      const res = await api.chatPortfolio(trimmed);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: res.analysis },
      ]);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "AI chat request failed."
      );
    } finally {
      setChatLoading(false);
    }
  }

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
            <Bot className="w-6 h-6 text-emerald-400" />
            AI Portfolio Analyst
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Grounded AI insights over your Groww holdings, lowest buy entries,
            and live NSE/BSE technicals.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <button
            onClick={handleGenerateEntryOverview}
            disabled={loadingEntryOverview}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 px-4 py-2.5 text-sm font-medium text-white disabled:opacity-50"
          >
            {loadingEntryOverview ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Sparkles className="w-4 h-4" />
            )}
            {loadingEntryOverview
              ? "Analyzing Entries + News..."
              : "Best & Worst Entry + News"}
          </button>
          <button
            onClick={handleGenerateFullReport}
            disabled={generating}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 px-4 py-2.5 text-sm font-medium text-white disabled:opacity-50"
          >
            {generating ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Bot className="w-4 h-4" />
            )}
            {generating ? "Analyzing Portfolio..." : "Generate Portfolio Review"}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {entryOverview && (
        <section className="rounded-2xl border border-emerald-500/30 bg-[#0d1822] p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="text-xs font-semibold uppercase tracking-wider text-emerald-300">
              Best &amp; Worst Price to Enter — Drop vs Avg Buy + Live News
            </div>
            <span className="text-[11px] text-slate-400">
              Includes latest market headlines
            </span>
          </div>
          <div className="text-sm text-slate-200 whitespace-pre-wrap leading-relaxed">
            {entryOverview.analysis}
          </div>
          {entryOverview.best_candidates.some((c) => c.recent_news.length > 0) && (
            <div className="pt-2 border-t border-slate-800 space-y-2">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Latest News Checked for Top Discount Stocks
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {entryOverview.best_candidates
                  .filter((c) => c.recent_news.length > 0)
                  .slice(0, 4)
                  .map((c, idx) => (
                    <div
                      key={idx}
                      className="rounded-xl border border-slate-800 bg-slate-900/70 p-3 space-y-1.5"
                    >
                      <div className="flex items-center justify-between text-xs font-semibold text-white">
                        <span>{c.symbol || c.company_name}</span>
                        <span className="text-emerald-400 tabular-nums">
                          {c.pct_vs_avg_buy}% vs avg
                        </span>
                      </div>
                      {c.recent_news.slice(0, 2).map((n, j) => (
                        <div key={j} className="text-[11px] text-slate-300">
                          • {n.title}{" "}
                          <span className="text-slate-500">({n.publisher})</span>
                        </div>
                      ))}
                    </div>
                  ))}
              </div>
            </div>
          )}
        </section>
      )}

      {report && (
        <section className="rounded-2xl border border-indigo-500/30 bg-[#111827] p-6 space-y-3">
          <div className="text-xs font-medium uppercase tracking-wider text-indigo-300">
            Full Portfolio AI Report
          </div>
          <div className="text-sm text-slate-200 whitespace-pre-wrap leading-relaxed">
            {report}
          </div>
        </section>
      )}

      <section className="rounded-2xl border border-slate-800 bg-[#111827] flex flex-col overflow-hidden">
        <div className="p-4 border-b border-slate-800 space-y-2.5">
          <div className="text-sm font-semibold text-white">
            Ask AI About Your Uploaded Stocks
          </div>
          <div className="flex flex-wrap gap-2">
            {QUICK_PROMPTS.map((q, idx) => (
              <button
                key={idx}
                onClick={() => submitQuestion(q)}
                disabled={chatLoading}
                className="text-left text-xs rounded-lg border border-slate-700 bg-slate-900/80 hover:border-emerald-500/50 hover:text-emerald-300 px-3 py-1.5 text-slate-300 transition-colors"
              >
                {q}
              </button>
            ))}
          </div>
        </div>

        <div className="p-4 space-y-4 min-h-[260px] max-h-[480px] overflow-y-auto bg-slate-950/40">
          {messages.length === 0 ? (
            <div className="text-center text-sm text-slate-500 py-14">
              Click a quick prompt above or ask any question about your Groww
              stocks, lowest buy prices, or RSI levels.
            </div>
          ) : (
            messages.map((m, idx) => (
              <div
                key={idx}
                className={`flex ${
                  m.role === "user" ? "justify-end" : "justify-start"
                }`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm whitespace-pre-wrap leading-relaxed ${
                    m.role === "user"
                      ? "bg-emerald-600 text-white"
                      : "bg-slate-800/90 border border-slate-700 text-slate-200"
                  }`}
                >
                  {m.content}
                </div>
              </div>
            ))
          )}
          {chatLoading && (
            <div className="flex items-center gap-2 text-xs text-slate-400">
              <Loader2 className="w-4 h-4 animate-spin text-emerald-400" />
              AI is analyzing your portfolio metrics...
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitQuestion(question);
          }}
          className="p-3 border-t border-slate-800 flex items-center gap-2 bg-[#111827]"
        >
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask e.g. 'Which stock is closest to my best buy price?'"
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:outline-none focus:border-emerald-500"
          />
          <button
            type="submit"
            disabled={!question.trim() || chatLoading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 px-4 py-2.5 text-sm font-medium text-white disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            Ask
          </button>
        </form>
      </section>
    </div>
  );
}

