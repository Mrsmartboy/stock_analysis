import type { StockItem } from "@/types/stock";

const ZONE_STYLES: Record<
  StockItem["zone_status"],
  { label: string; classes: string }
> = {
  BELOW_BEST_BUY: {
    label: "Below Best Buy",
    classes:
      "bg-emerald-500/15 text-emerald-300 border border-emerald-500/40",
  },
  NEAR_BEST_BUY: {
    label: "Near Best Buy",
    classes: "bg-amber-500/15 text-amber-300 border border-amber-500/40",
  },
  PROFIT_ZONE: {
    label: "In Profit",
    classes: "bg-sky-500/15 text-sky-300 border border-sky-500/40",
  },
  UNDERWATER: {
    label: "Below Avg",
    classes: "bg-rose-500/15 text-rose-300 border border-rose-500/40",
  },
  NO_LIVE_PRICE: {
    label: "Pending Sync",
    classes: "bg-slate-700/40 text-slate-300 border border-slate-600",
  },
};

export function ZoneBadge({ zone }: { zone: StockItem["zone_status"] }) {
  const cfg = ZONE_STYLES[zone] || ZONE_STYLES.NO_LIVE_PRICE;
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${cfg.classes}`}
    >
      {cfg.label}
    </span>
  );
}

