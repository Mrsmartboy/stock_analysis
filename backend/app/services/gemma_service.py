import json
from typing import Any

import httpx

from app.config import settings

SYSTEM_PROMPT = (
    "You are an objective Indian equity portfolio AI analyst assistant. "
    "You ONLY analyze the exact verified metrics provided in JSON (buy prices, lowest/best buy price, "
    "current NSE/BSE market prices, 52-week ranges, moving averages, and RSI). "
    "Never invent or guess stock prices. Highlight stocks near or below the user's lowest (best) buy price, "
    "mention risk/trend context (such as RSI or 50/200 DMA), and keep insights concise and actionable. "
    "Always note briefly that this is data analysis for personal tracking, not SEBI-registered investment advice."
)


def _chat_completions_url() -> str:
    base = settings.LLM_BASE_URL.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    if base.endswith("/v1"):
        return f"{base}/chat/completions"
    return f"{base}/v1/chat/completions"


async def call_gemma(
    user_prompt: str,
    system_prompt: str = SYSTEM_PROMPT,
    temperature: float = 0.25,
    max_tokens: int = 900,
    timeout_seconds: float = 45.0,
) -> str:
    if not settings.LLM_API_KEY:
        raise RuntimeError("LLM_API_KEY is not configured in backend/.env.")

    url = _chat_completions_url()
    headers = {
        "Authorization": f"Bearer {settings.LLM_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.LLM_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code == 404 and not settings.LLM_BASE_URL.rstrip("/").endswith("/v1"):
            # Fallback in case the endpoint mounts /chat/completions directly without /v1
            alt_url = f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions"
            resp = await client.post(alt_url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()

    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"Unexpected LLM response structure: {data}")
    content = choices[0].get("message", {}).get("content", "")
    if not content:
        raise RuntimeError("LLM returned empty content.")
    return content.strip()


async def analyze_portfolio(summary: dict[str, Any], stocks: list[dict[str, Any]]) -> str:
    prompt = (
        "Analyze this Groww stock portfolio snapshot (all prices in INR):\n\n"
        f"Portfolio Summary:\n{json.dumps(summary, indent=2)}\n\n"
        f"Holdings & Technicals:\n{json.dumps(stocks, indent=2)}\n\n"
        "Important definition for this portfolio:\n"
        "- **Best Price to Enter**: Stocks where the current market price has DROPPED the most compared to the user's `avg_buy_price` (deepest negative `pct_vs_avg_buy`), making them top averaging-down / re-entry candidates if technicals and fundamentals support it.\n"
        "- **Worst Price to Enter**: Stocks trading highest ABOVE `avg_buy_price` (extended / overbought RSI) or breaking support on weak sentiment.\n\n"
        "Provide a clear structured report covering:\n"
        "1. **Best Price to Enter (Biggest Drops vs Avg Buy Price)**: Rank the top discount opportunities where current price is significantly below `avg_buy_price`, noting whether RSI/DMAs suggest a healthy accumulation zone or caution.\n"
        "2. **Worst Price to Enter (Extended Above Avg Buy)**: Highlight stocks already trading high above `avg_buy_price` where chasing/averaging up is unfavorable.\n"
        "3. **Risk & Concentration Check**: Any over-concentrated stocks or technical breakdown warnings.\n"
        "4. **Suggested Entry & Alert Thresholds**: Practical next buy-zone & profit-target price levels."
    )
    return await call_gemma(prompt, max_tokens=1150)


async def analyze_single_stock(stock: dict[str, Any]) -> str:
    prompt = (
        "Analyze this single Indian stock position from the user's Groww report (prices in INR):\n\n"
        f"{json.dumps(stock, indent=2)}\n\n"
        "Cover in 4 concise bullet points:\n"
        "- Current price vs user's Average Buy Price and Lowest (Best) Buy Price\n"
        "- Position in 52-week high/low range\n"
        "- Trend & momentum context (20/50/200 DMA and RSI 14 if available)\n"
        "- What to watch next (accumulation/support vs profit-booking zone)."
    )
    return await call_gemma(prompt, max_tokens=550)


async def chat_about_portfolio(
    question: str,
    summary: dict[str, Any],
    stocks: list[dict[str, Any]],
) -> str:
    prompt = (
        "Answer the user's question using ONLY this live Groww portfolio dataset (all prices in INR):\n\n"
        f"Summary:\n{json.dumps(summary, indent=2)}\n\n"
        f"Stocks:\n{json.dumps(stocks, indent=2)}\n\n"
        f"User Question: {question}"
    )
    return await call_gemma(prompt, max_tokens=850)


async def analyze_stock_entry_advice(stock: dict[str, Any], news_items: list[dict]) -> str:
    """Generate a Smart Entry Advisor analysis — best price to enter vs avg buy price + news."""
    news_text = "\n".join(
        [
            f"- [{n.get('publisher', '')}] {n.get('title', '')} ({n.get('published', '')})"
            + (f": {n.get('summary', '')[:200]}" if n.get("summary") else "")
            for n in news_items
        ]
    ) or "No recent news headlines retrieved."

    prompt = (
        "You are an expert Indian equity analyst. The user already owns this stock and defines:\n"
        "- **BEST PRICE TO ENTER**: Current price has DROPPED significantly compared to their `avg_buy_price` (e.g. Avg ₹210 -> Current ₹140 = -33.3% discount), offering a low-cost accumulation point — UNLESS news events show permanent fundamental damage.\n"
        "- **WORST PRICE TO ENTER**: Current price is well ABOVE their `avg_buy_price` or RSI is overbought, so adding now increases average cost.\n\n"
        f"Stock Data (INR):\n{json.dumps(stock, indent=2)}\n\n"
        f"Recent News & Events:\n{news_text}\n\n"
        "Analyze and provide:\n"
        "1. **Drop vs Avg Buy Assessment**: State exact `avg_buy_price`, current `last_price`, INR difference (`price_drop_vs_avg`), and % change (`pct_vs_avg_buy`). Explicitly classify whether current price is a **Best Entry Discount** or **Extended / Worst Entry** relative to their avg buy.\n"
        "2. **Suggested Best Entry Price Zone (INR range)**: Based on 52W low, 20/50/200 DMA support levels, and RSI — give a specific price range like '₹X – ₹Y' where entering/accumulating is optimal.\n"
        "3. **News & Events Analysis**: Summarize sentiment (Positive/Negative/Neutral) from the news headlines above and explain how macro/company/sector events affect whether to buy the dip now or wait.\n"
        "4. **Risk Warning**: One sentence on downside support risk.\n"
        "5. **Verdict**: One crisp line — `BEST PRICE TO ENTER (Accumulate Now)` / `GOOD DIP — ENTER IN TRANCHES (Target ₹X–₹Y)` / `WAIT FOR LOWER SUPPORT (₹X)` / `WORST PRICE TO ENTER RIGHT NOW (Extended Above Avg)`.\n\n"
        "Use exact INR numbers from the JSON. Do NOT mention any AI model name."
    )
    return await call_gemma(prompt, max_tokens=800, temperature=0.25)


async def analyze_portfolio_entry_rankings(
    best_candidates: list[dict[str, Any]],
    worst_candidates: list[dict[str, Any]],
) -> str:
    """Analyze the top dropped (best entry) and top extended (worst entry) stocks with live news."""
    prompt = (
        "You are an expert Indian equity portfolio strategist. Analyze the user's ALREADY-OWNED holdings to tell them:\n"
        "1. **Which stocks are currently at the BEST PRICE TO ENTER** (biggest price drop vs `avg_buy_price` — discount/averaging-down zones), exact INR price levels to enter, and whether recent news supports buying the dip or requires caution.\n"
        "2. **Which stocks are currently at the WORST PRICE TO ENTER** (trading highest ABOVE `avg_buy_price` or overbought), where adding now hurts risk-reward, and suggested pullback levels if they want more.\n\n"
        f"TOP DROPPED STOCKS (Best Entry Candidates — biggest drop vs avg_buy_price):\n{json.dumps(best_candidates, indent=2)}\n\n"
        f"MOST EXTENDED STOCKS (Worst Entry Candidates — highest above avg_buy_price):\n{json.dumps(worst_candidates, indent=2)}\n\n"
        "Produce a structured action table/list in clean markdown with:\n"
        "- **Top Best-Price Entries (Ranked #1..N)**: Ticker, Avg Buy -> Current Price (% Drop), Recent News Sentiment, Suggested Entry Price Range (₹), Action.\n"
        "- **Worst Entries Right Now (Avoid Chasing)**: Ticker, Avg Buy -> Current Price (% Above Avg), Risk/News Context, Pullback Wait Level (₹).\n"
        "Keep it crisp, specific with exact INR prices from the JSON, and never mention any AI model name."
    )
    return await call_gemma(prompt, max_tokens=1100, timeout_seconds=90.0, temperature=0.25)


async def generate_alert_insight(
    stock_payload: dict[str, Any],
    rule_type: str,
    reference_price: float,
    trigger_price: float,
) -> str | None:
    """Generate a concise 2-sentence Gemma insight for a Telegram alert, failing gracefully."""
    if not settings.LLM_API_KEY:
        return None
    prompt = (
        f"A price alert just triggered ({rule_type}) for this stock:\n"
        f"Trigger Price: INR {trigger_price:.2f} | Reference Price: INR {reference_price:.2f}\n"
        f"Stock Context:\n{json.dumps(stock_payload, indent=2)}\n\n"
        "Write 2 crisp sentences (no markdown headers, under 280 chars) interpreting this move using RSI, 52W low/high, and distance from the user's best buy price."
    )
    try:
        return await call_gemma(prompt, temperature=0.2, max_tokens=160, timeout_seconds=15.0)
    except Exception:
        return None

