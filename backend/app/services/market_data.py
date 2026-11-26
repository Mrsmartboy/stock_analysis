from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import quote_plus
import xml.etree.ElementTree as ET

import httpx
import pandas as pd
import yfinance as yf

from app.models import Stock


def _fetch_google_news_india(query: str, max_items: int = 5) -> list[dict]:
    """Fallback news fetch via Google News India RSS for NSE/BSE stocks and ETFs."""
    try:
        url = (
            f"https://news.google.com/rss/search?q={quote_plus(query)}"
            "&hl=en-IN&gl=IN&ceid=IN:en"
        )
        resp = httpx.get(url, timeout=8.0, follow_redirects=True)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)
        items: list[dict] = []
        for item in root.findall(".//item")[:max_items]:
            title = (item.findtext("title") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            source_el = item.find("source")
            publisher = (source_el.text or "").strip() if source_el is not None else "Google News"
            if title:
                items.append(
                    {
                        "title": title,
                        "summary": "",
                        "publisher": publisher or "Google News",
                        "published": pub_date,
                    }
                )
        return items
    except Exception:
        return []


def fetch_stock_news(
    symbol: str,
    company_name: str | None = None,
    max_items: int = 5,
) -> list[dict]:
    """Fetch recent news for an Indian stock/ETF via yfinance + Google News India fallback."""
    result: list[dict] = []
    seen_titles: set[str] = set()

    try:
        ticker = yf.Ticker(symbol)
        raw_news = ticker.news or []
        for item in raw_news[:max_items]:
            content = item.get("content", {})
            title = (content.get("title") or item.get("title", "")).strip()
            summary = (content.get("summary") or item.get("summary", "")).strip()
            publisher = (
                content.get("provider", {}).get("displayName")
                if isinstance(content.get("provider"), dict)
                else item.get("publisher", "")
            )
            pub_time = content.get("pubDate") or str(item.get("providerPublishTime", ""))
            if title and title.lower() not in seen_titles:
                seen_titles.add(title.lower())
                result.append(
                    {
                        "title": title,
                        "summary": summary,
                        "publisher": publisher or "Yahoo Finance",
                        "published": pub_time,
                    }
                )
    except Exception:
        pass

    if len(result) < max_items:
        clean_base = symbol.replace(".NS", "").replace(".BO", "").strip()
        search_label = (company_name or clean_base).strip()
        # Strip noisy ETF/company suffixes for broader news matches
        query = f"{search_label} OR {clean_base} share price news India"
        for item in _fetch_google_news_india(query, max_items=max_items):
            if item["title"].lower() not in seen_titles:
                seen_titles.add(item["title"].lower())
                result.append(item)
            if len(result) >= max_items:
                break

    return result[:max_items]


@dataclass
class MarketSnapshot:
    symbol: str
    last_price: float
    prev_close: float | None
    day_change_pct: float | None
    week52_high: float | None
    week52_low: float | None
    dma_20: float | None
    dma_50: float | None
    dma_200: float | None
    rsi_14: float | None


def compute_rsi_14(closes: pd.Series) -> float | None:
    """Calculate 14-period Wilder-style RSI from closing prices."""
    if len(closes) < 15:
        return None
    delta = closes.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()

    last_loss = float(avg_loss.iloc[-1])
    last_gain = float(avg_gain.iloc[-1])
    if last_loss == 0:
        return 100.0 if last_gain > 0 else 50.0
    rs = last_gain / last_loss
    return round(100.0 - (100.0 / (1.0 + rs)), 2)


def fetch_symbol_snapshot(symbol: str) -> MarketSnapshot | None:
    """Fetch 1Y daily history + latest intraday/close price for an NSE/BSE ticker."""
    candidates = [symbol]
    if symbol.endswith(".NS"):
        candidates.append(symbol[:-3] + ".BO")

    for candidate in candidates:
        try:
            ticker = yf.Ticker(candidate)
            hist = ticker.history(period="1y", interval="1d", auto_adjust=True)
            if hist.empty or "Close" not in hist.columns:
                continue

            closes = hist["Close"].dropna()
            if closes.empty:
                continue

            last_price = float(closes.iloc[-1])
            prev_close = float(closes.iloc[-2]) if len(closes) >= 2 else None

            # Try fast_info for fresher intraday price if available
            try:
                fi = ticker.fast_info
                fi_last = fi.get("lastPrice") or fi.get("last_price")
                fi_prev = fi.get("previousClose") or fi.get("previous_close")
                if fi_last and float(fi_last) > 0:
                    last_price = float(fi_last)
                if fi_prev and float(fi_prev) > 0:
                    prev_close = float(fi_prev)
            except Exception:
                pass

            day_change_pct = (
                round(((last_price - prev_close) / prev_close) * 100.0, 2)
                if prev_close and prev_close > 0
                else None
            )

            highs = hist["High"].dropna() if "High" in hist.columns else closes
            lows = hist["Low"].dropna() if "Low" in hist.columns else closes

            week52_high = round(float(highs.max()), 2) if not highs.empty else None
            week52_low = round(float(lows.min()), 2) if not lows.empty else None
            dma_20 = round(float(closes.tail(20).mean()), 2) if len(closes) >= 20 else None
            dma_50 = round(float(closes.tail(50).mean()), 2) if len(closes) >= 50 else None
            dma_200 = round(float(closes.tail(200).mean()), 2) if len(closes) >= 200 else None
            rsi_14 = compute_rsi_14(closes)

            return MarketSnapshot(
                symbol=candidate,
                last_price=round(last_price, 2),
                prev_close=round(prev_close, 2) if prev_close else None,
                day_change_pct=day_change_pct,
                week52_high=week52_high,
                week52_low=week52_low,
                dma_20=dma_20,
                dma_50=dma_50,
                dma_200=dma_200,
                rsi_14=rsi_14,
            )
        except Exception:
            continue

    return None


def fetch_snapshots_batch(symbols: list[str], max_workers: int = 5) -> dict[str, MarketSnapshot]:
    unique_symbols = sorted({s for s in symbols if s})
    results: dict[str, MarketSnapshot] = {}
    if not unique_symbols:
        return results

    with ThreadPoolExecutor(max_workers=min(max_workers, len(unique_symbols))) as pool:
        future_map = {pool.submit(fetch_symbol_snapshot, sym): sym for sym in unique_symbols}
        for future in as_completed(future_map):
            orig_sym = future_map[future]
            try:
                snap = future.result()
                if snap:
                    results[orig_sym] = snap
            except Exception:
                continue
    return results


def apply_snapshot_to_stock(stock: Stock, snap: MarketSnapshot) -> None:
    stock.symbol = snap.symbol
    stock.exchange = "BSE" if snap.symbol.endswith(".BO") else "NSE"
    stock.last_price = snap.last_price
    stock.prev_close = snap.prev_close
    stock.day_change_pct = snap.day_change_pct
    stock.week52_high = snap.week52_high
    stock.week52_low = snap.week52_low
    stock.dma_20 = snap.dma_20
    stock.dma_50 = snap.dma_50
    stock.dma_200 = snap.dma_200
    stock.rsi_14 = snap.rsi_14
    stock.last_synced_at = datetime.now(timezone.utc)


def compute_stock_view_fields(stock: Stock, default_near_best_pct: float = 3.0) -> dict:
    """Compute live P&L, distance vs best buy price, and zone status cleanly."""
    near_pct = stock.near_best_pct if stock.near_best_pct is not None else default_near_best_pct

    if stock.last_price is None or stock.last_price <= 0:
        return {
            "current_value": None,
            "unrealized_pnl": None,
            "unrealized_pnl_pct": None,
            "pct_vs_avg_buy": None,
            "price_drop_vs_avg": None,
            "pct_vs_best_buy": None,
            "pct_vs_worst_buy": None,
            "zone_status": "NO_LIVE_PRICE",
        }

    current_value = round(stock.quantity * stock.last_price, 2)
    cost_basis = stock.quantity * stock.avg_buy_price if stock.quantity > 0 else stock.invested_amount
    unrealized_pnl = round(current_value - cost_basis, 2) if stock.quantity > 0 else 0.0
    unrealized_pnl_pct = (
        round(((stock.last_price - stock.avg_buy_price) / stock.avg_buy_price) * 100.0, 2)
        if stock.avg_buy_price > 0
        else 0.0
    )
    pct_vs_avg_buy = unrealized_pnl_pct
    price_drop_vs_avg = (
        round(stock.avg_buy_price - stock.last_price, 2)
        if stock.avg_buy_price > 0
        else 0.0
    )
    pct_vs_best_buy = (
        round(((stock.last_price - stock.lowest_buy_price) / stock.lowest_buy_price) * 100.0, 2)
        if stock.lowest_buy_price > 0
        else 0.0
    )
    worst_buy = (
        stock.highest_buy_price
        if (stock.highest_buy_price is not None and stock.highest_buy_price > 0)
        else stock.avg_buy_price
    )
    pct_vs_worst_buy = (
        round(((stock.last_price - worst_buy) / worst_buy) * 100.0, 2)
        if (worst_buy and worst_buy > 0)
        else 0.0
    )

    near_threshold = stock.lowest_buy_price * (1.0 + near_pct / 100.0)
    if stock.last_price <= stock.lowest_buy_price:
        zone = "BELOW_BEST_BUY"
    elif stock.last_price <= near_threshold:
        zone = "NEAR_BEST_BUY"
    elif stock.last_price < stock.avg_buy_price:
        zone = "UNDERWATER"
    else:
        zone = "PROFIT_ZONE"

    return {
        "current_value": current_value,
        "unrealized_pnl": unrealized_pnl,
        "unrealized_pnl_pct": unrealized_pnl_pct,
        "pct_vs_avg_buy": pct_vs_avg_buy,
        "price_drop_vs_avg": price_drop_vs_avg,
        "pct_vs_best_buy": pct_vs_best_buy,
        "pct_vs_worst_buy": pct_vs_worst_buy,
        "zone_status": zone,
    }

