"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BellRing,
  Bot,
  FileSpreadsheet,
  LayoutDashboard,
  TrendingUp,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/", label: "Portfolio Dashboard", icon: LayoutDashboard },
  { href: "/upload", label: "Upload Groww Excel", icon: FileSpreadsheet },
  { href: "/analyst", label: "AI Analyst", icon: Bot },
  { href: "/alerts", label: "Alerts & Telegram", icon: BellRing },
];

export function SidebarNav() {
  const pathname = usePathname();

  return (
    <aside className="w-full md:w-64 shrink-0 h-auto md:h-screen border-b md:border-b-0 md:border-r border-slate-800 bg-[#0c1220] px-4 py-5 flex flex-col justify-between md:overflow-y-auto">
      <div>
        <div className="flex items-center gap-2.5 px-2 mb-7">
          <div className="h-9 w-9 rounded-lg bg-emerald-500/15 border border-emerald-500/40 flex items-center justify-center text-emerald-400">
            <TrendingUp className="w-5 h-5" />
          </div>
          <div>
            <div className="text-sm font-semibold text-white tracking-tight">
              GrowwPulse AI
            </div>
            <div className="text-xs text-slate-400">
              Best-Price &amp; AI Tracker
            </div>
          </div>
        </div>

        <nav className="flex md:flex-col gap-1.5 overflow-x-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors whitespace-nowrap ${
                  active
                    ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                    : "text-slate-300 hover:bg-slate-800/70 hover:text-white border border-transparent"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="hidden md:block mt-8 rounded-lg border border-slate-800 bg-slate-900/60 p-3 text-xs text-slate-400 leading-relaxed">
        <div className="font-medium text-slate-200 mb-1">Hybrid Engine</div>
        Python computes exact prices, RSI &amp; buy-zone triggers. AI analyzes
        context &amp; formats Telegram alerts.
      </div>
    </aside>
  );
}

