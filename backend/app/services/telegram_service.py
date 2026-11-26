import html
from typing import Any

import httpx


async def send_telegram_message(
    bot_token: str,
    chat_id: str,
    text: str,
) -> tuple[bool, str | None]:
    """Send an HTML-formatted message via Telegram Bot API."""
    if not bot_token or not chat_id:
        return False, "Telegram Bot Token or Chat ID is missing."

    url = f"https://api.telegram.org/bot{bot_token.strip()}/sendMessage"
    payload = {
        "chat_id": chat_id.strip(),
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            data = resp.json()
            if resp.status_code == 200 and data.get("ok"):
                return True, None
            return False, data.get("description") or f"HTTP {resp.status_code}"
    except Exception as exc:
        return False, str(exc)


async def detect_recent_chat_ids(bot_token: str) -> list[dict[str, Any]]:
    """Fetch recent chats that messaged the Telegram bot so the user can pick their Chat ID."""
    if not bot_token:
        raise ValueError("Telegram Bot Token is required first.")

    url = f"https://api.telegram.org/bot{bot_token.strip()}/getUpdates"
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(url)
        data = resp.json()
        if resp.status_code != 200 or not data.get("ok"):
            raise RuntimeError(data.get("description") or f"Telegram error HTTP {resp.status_code}")

    chats: dict[str, dict[str, Any]] = {}
    for update in data.get("result", []):
        msg = update.get("message") or update.get("edited_message") or {}
        chat = msg.get("chat") or {}
        cid = chat.get("id")
        if cid is not None:
            key = str(cid)
            chats[key] = {
                "chat_id": key,
                "username": chat.get("username"),
                "first_name": chat.get("first_name"),
                "type": chat.get("type"),
                "last_text": msg.get("text"),
            }
    return list(chats.values())


def format_stock_alert_html(
    company_name: str,
    symbol: str | None,
    rule_type: str,
    trigger_price: float,
    reference_price: float,
    avg_buy_price: float,
    lowest_buy_price: float,
    rsi_14: float | None = None,
    ai_insight: str | None = None,
) -> str:
    safe_name = html.escape(company_name)
    safe_sym = html.escape(symbol or "N/A")
    diff_best = ((trigger_price - lowest_buy_price) / lowest_buy_price * 100.0) if lowest_buy_price > 0 else 0.0

    label_map = {
        "BELOW_BEST_BUY": "Price At/Below Best Buy Price",
        "NEAR_BEST_BUY": "Near Best Buy Re-Entry Zone",
        "TARGET_PRICE": "Target Price Reached",
        "DROP_FROM_AVG_PCT": "Price Drop Alert — Best Entry Zone",
    }
    title = html.escape(label_map.get(rule_type, rule_type))
    diff_avg = ((trigger_price - avg_buy_price) / avg_buy_price * 100.0) if avg_buy_price > 0 else 0.0
    rupee_drop_avg = avg_buy_price - trigger_price

    lines = [
        f"<b>📉 {title}</b>",
        f"<b>{safe_name}</b> (<code>{safe_sym}</code>)",
        "",
        f"• <b>Current Price:</b> ₹{trigger_price:,.2f}",
        f"• <b>Avg Buy Price:</b> ₹{avg_buy_price:,.2f} ({diff_avg:+.2f}% / ₹{abs(rupee_drop_avg):,.2f} {'drop' if rupee_drop_avg > 0 else 'gain'})",
        f"• <b>Lowest Buy Price:</b> ₹{lowest_buy_price:,.2f} ({diff_best:+.2f}%)",
        f"• <b>Trigger Reference:</b> ₹{reference_price:,.2f}",
    ]
    if rsi_14 is not None:
        lines.append(f"• <b>RSI (14):</b> {rsi_14:.1f}")
    if ai_insight:
        lines.extend(["", f"🤖 <b>AI Insight:</b> {html.escape(ai_insight)}"])

    return "\n".join(lines)


def format_price_drops_summary_chunks(dropped_items: list[dict[str, Any]]) -> list[str]:
    """Build concise HTML Telegram summary chunks for stocks currently below Avg Buy Price."""
    if not dropped_items:
        return [
            "<b>✅ Portfolio Price Check</b>\n\nNo holdings are currently trading below your Avg Buy Price."
        ]

    header = (
        f"<b>📉 Best Price to Enter — {len(dropped_items)} Stock(s) Down vs Avg Buy</b>\n"
        "<i>Ranked by biggest price drop below your Avg Buy Price:</i>\n"
    )
    chunks: list[str] = []
    current_lines = [header]
    current_len = len(header)

    for idx, item in enumerate(dropped_items, start=1):
        sym = html.escape(str(item.get("symbol") or item.get("company_name") or ""))
        name = html.escape(str(item.get("company_name") or "")[:32])
        cur = float(item["last_price"])
        avg = float(item["avg_buy_price"])
        drop_rs = float(item["price_drop_vs_avg"])
        pct = float(item["pct_vs_avg_buy"])
        rsi = item.get("rsi_14")
        rsi_txt = f" | RSI {rsi:.1f}" if rsi is not None else ""
        entry = (
            f"\n<b>#{idx} {sym}</b> ({name})\n"
            f"   Now: <b>₹{cur:,.2f}</b> | Avg: ₹{avg:,.2f} | Drop: <b>-₹{drop_rs:,.2f} ({pct:.2f}%)</b>{rsi_txt}"
        )
        if current_len + len(entry) > 3700:
            chunks.append("\n".join(current_lines))
            current_lines = [
                f"<b>📉 Best Price to Enter (continued)</b>\n",
                entry,
            ]
            current_len = len(current_lines[0]) + len(entry)
        else:
            current_lines.append(entry)
            current_len += len(entry)

    if current_lines:
        chunks.append("\n".join(current_lines))
    return chunks

