from datetime import datetime, timedelta, timezone

from app.models import AlertRule, Stock
from app.services.alert_engine import evaluate_rule_condition, is_in_cooldown
from app.services.market_data import compute_stock_view_fields
from app.services.telegram_service import format_stock_alert_html


def _make_stock(
    avg_buy: float = 1300.0,
    lowest_buy: float = 1200.0,
    last_price: float | None = 1190.0,
    target_price: float | None = None,
) -> Stock:
    return Stock(
        id=1,
        company_name="Reliance Industries Ltd",
        symbol="RELIANCE.NS",
        exchange="NSE",
        quantity=10,
        avg_buy_price=avg_buy,
        lowest_buy_price=lowest_buy,
        invested_amount=10 * avg_buy,
        target_price=target_price,
        near_best_pct=3.0,
        last_price=last_price,
    )


def test_zone_status_classification():
    below = compute_stock_view_fields(_make_stock(last_price=1190.0))
    assert below["zone_status"] == "BELOW_BEST_BUY"
    assert below["pct_vs_best_buy"] == -0.83

    near = compute_stock_view_fields(_make_stock(last_price=1230.0))
    assert near["zone_status"] == "NEAR_BEST_BUY"

    underwater = compute_stock_view_fields(_make_stock(last_price=1270.0))
    assert underwater["zone_status"] == "UNDERWATER"

    profit = compute_stock_view_fields(_make_stock(last_price=1400.0))
    assert profit["zone_status"] == "PROFIT_ZONE"
    assert profit["unrealized_pnl"] == 1000.0


def test_avg_buy_drop_entry_metrics():
    dropped = compute_stock_view_fields(
        _make_stock(avg_buy=210.0, lowest_buy=190.0, last_price=140.0)
    )
    assert dropped["pct_vs_avg_buy"] == -33.33
    assert dropped["price_drop_vs_avg"] == 70.0
    assert dropped["zone_status"] == "BELOW_BEST_BUY"


def test_alert_rule_evaluations():
    stock = _make_stock(avg_buy=1300.0, lowest_buy=1200.0, last_price=1195.0)

    r_below = AlertRule(stock_id=1, rule_type="BELOW_BEST_BUY", tolerance_pct=0.0)
    triggered, ref = evaluate_rule_condition(r_below, stock)
    assert triggered is True
    assert ref == 1200.0

    stock.last_price = 1230.0  # +2.5% above 1200
    r_near = AlertRule(stock_id=1, rule_type="NEAR_BEST_BUY", tolerance_pct=3.0)
    triggered_near, _ = evaluate_rule_condition(r_near, stock)
    assert triggered_near is True

    stock.last_price = 1520.0
    r_target = AlertRule(stock_id=1, rule_type="TARGET_PRICE", threshold_value=1500.0)
    triggered_target, ref_target = evaluate_rule_condition(r_target, stock)
    assert triggered_target is True
    assert ref_target == 1500.0


def test_cooldown_prevents_spam():
    now = datetime.now(timezone.utc)
    rule = AlertRule(
        stock_id=1,
        rule_type="BELOW_BEST_BUY",
        cooldown_minutes=240,
        last_triggered_at=now - timedelta(minutes=30),
    )
    assert is_in_cooldown(rule, now) is True

    rule.last_triggered_at = now - timedelta(minutes=245)
    assert is_in_cooldown(rule, now) is False


def test_telegram_html_escaping():
    msg = format_stock_alert_html(
        company_name="Mahindra & Mahindra Ltd",
        symbol="M&M.NS",
        rule_type="BELOW_BEST_BUY",
        trigger_price=2800.0,
        reference_price=2850.0,
        avg_buy_price=2900.0,
        lowest_buy_price=2850.0,
        rsi_14=32.5,
        ai_insight="RSI < 35 & near support.",
    )
    assert "Mahindra &amp; Mahindra Ltd" in msg
    assert "M&amp;M.NS" in msg
    assert "RSI &lt; 35 &amp; near support." in msg

