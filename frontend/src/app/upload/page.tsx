"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Loader2,
  UploadCloud,
} from "lucide-react";
import { ZoneBadge } from "@/components/ZoneBadge";
import { api, formatINR } from "@/lib/api";
import type { UploadBatch, UploadResponse } from "@/types/stock";

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [syncPrices, setSyncPrices] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState<UploadResponse | null>(null);
  const [batches, setBatches] = useState<UploadBatch[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getUploadBatches()
      .then(setBatches)
      .catch(() => {});
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setError(null);
    setResult(null);

    try {
      const res = await api.uploadGrowwReport(file, syncPrices);
      setResult(res);
      const updatedBatches = await api.getUploadBatches();
      setBatches(updatedBatches);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Upload or parsing failed."
      );
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            Upload Groww Excel / CSV Report
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Supports Groww Holdings Statements and Order History exports
            (.xlsx, .xls, .csv). Upload Order History to automatically detect
            your lowest (&quot;best&quot;) buy price across trades.
          </p>
        </div>

        <a
          href={api.sampleExcelUrl}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700 px-3.5 py-2 text-sm font-medium text-slate-200 shrink-0"
        >
          <Download className="w-4 h-4 text-emerald-400" />
          Download Sample Groww Excel
        </a>
      </div>

      <form
        onSubmit={handleSubmit}
        className="rounded-2xl border border-slate-800 bg-[#111827] p-6 space-y-5"
      >
        <label className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 hover:border-emerald-500/60 bg-slate-900/50 p-8 cursor-pointer transition-colors">
          <UploadCloud className="w-10 h-10 text-emerald-400 mb-3" />
          <div className="text-sm font-medium text-white">
            {file ? file.name : "Click to select your Groww Excel or CSV file"}
          </div>
          <div className="text-xs text-slate-400 mt-1">
            Supports Holdings, Order History, and multi-row Groww headers
          </div>
          <input
            type="file"
            accept=".xlsx,.xls,.csv"
            className="hidden"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
        </label>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <label className="inline-flex items-center gap-2.5 text-sm text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={syncPrices}
              onChange={(e) => setSyncPrices(e.target.checked)}
              className="rounded border-slate-600 bg-slate-900 text-emerald-500 focus:ring-emerald-500"
            />
            Sync live NSE/BSE prices &amp; calculate RSI / 52W levels right
            after upload
          </label>

          <button
            type="submit"
            disabled={!file || uploading}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 px-5 py-2.5 text-sm font-medium text-white disabled:opacity-50"
          >
            {uploading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <FileSpreadsheet className="w-4 h-4" />
            )}
            {uploading ? "Parsing & Syncing..." : "Upload & Analyze Report"}
          </button>
        </div>
      </form>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {result && (
        <div className="rounded-2xl border border-emerald-500/30 bg-[#0e1a24] p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-emerald-300 font-semibold">
              <CheckCircle2 className="w-5 h-5" />
              Parsed {result.batch.rows_parsed} rows ({result.batch.report_type}
              ) — {result.stocks.length} stocks saved
            </div>
            <Link
              href="/"
              className="text-sm font-medium text-indigo-300 hover:text-indigo-200"
            >
              View on Dashboard →
            </Link>
          </div>

          {result.warnings.length > 0 && (
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3.5 space-y-1">
              {result.warnings.map((w, idx) => (
                <div
                  key={idx}
                  className="flex items-start gap-2 text-xs text-amber-200"
                >
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs uppercase text-slate-400">
                  <th className="py-2 pr-3">Company</th>
                  <th className="py-2 pr-3">Symbol</th>
                  <th className="py-2 pr-3 text-right">Qty</th>
                  <th className="py-2 pr-3 text-right">Avg Buy</th>
                  <th className="py-2 pr-3 text-right">Best (Lowest)</th>
                  <th className="py-2 pr-3 text-right">Worst (Highest)</th>
                  <th className="py-2 pr-3 text-right text-yellow-300 font-semibold">Current Price</th>
                  <th className="py-2">Zone</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {result.stocks.map((s) => (
                  <tr key={s.id}>
                    <td className="py-2.5 pr-3 text-white font-medium">
                      {s.company_name}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-xs text-slate-300">
                      {s.symbol || "Unresolved"}
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">
                      {s.quantity}
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">
                      {formatINR(s.avg_buy_price)}
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums text-emerald-300 font-medium">
                      {formatINR(s.lowest_buy_price)}
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums text-rose-300 font-medium">
                      {formatINR(s.highest_buy_price ?? s.avg_buy_price)}
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">
                      <span className="font-bold text-yellow-300 bg-yellow-400/10 border border-yellow-400/30 px-1.5 py-0.5 rounded">
                        {formatINR(s.last_price)}
                      </span>
                    </td>
                    <td className="py-2.5">
                      <ZoneBadge zone={s.zone_status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {batches.length > 0 && (
        <div className="rounded-2xl border border-slate-800 bg-[#111827] p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">
            Recent Upload History
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 pr-4">File</th>
                  <th className="py-2 pr-4">Detected Type</th>
                  <th className="py-2 pr-4 text-right">Rows</th>
                  <th className="py-2 pr-4 text-right">Stocks</th>
                  <th className="py-2">Uploaded At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {batches.map((b) => (
                  <tr key={b.id} className="text-slate-300">
                    <td className="py-2 pr-4 font-medium text-white">
                      {b.filename}
                    </td>
                    <td className="py-2 pr-4">{b.report_type}</td>
                    <td className="py-2 pr-4 text-right tabular-nums">
                      {b.rows_parsed}
                    </td>
                    <td className="py-2 pr-4 text-right tabular-nums">
                      {b.stocks_upserted}
                    </td>
                    <td className="py-2 text-slate-400">
                      {new Date(b.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

