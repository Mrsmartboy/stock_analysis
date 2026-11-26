import io

import openpyxl
import pandas as pd

from app.services.groww_parser import generate_sample_groww_workbook, parse_groww_report
from app.services.symbol_mapper import resolve_symbol_offline


def test_parse_sample_order_history_detects_lowest_buy_price():
    xlsx_bytes = generate_sample_groww_workbook()
    parsed = parse_groww_report(xlsx_bytes, "sample_groww_order_history.xlsx")

    assert parsed.report_type == "ORDER_HISTORY"
    assert len(parsed.stocks) == 6

    reliance = next(s for s in parsed.stocks if s.explicit_symbol == "RELIANCE")
    assert reliance.quantity == 18
    assert reliance.lowest_buy_price == 1240.0
    assert reliance.highest_buy_price == 1310.0
    # Weighted avg: (10*1240 + 8*1310) / 18 = 22880 / 18 = 1271.1111
    assert round(reliance.avg_buy_price, 2) == 1271.11
    assert len(reliance.transactions) == 2


def test_parse_holdings_with_banner_rows_and_rupee_formatting():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Groww Holdings Statement"])
    ws.append(["Generated on", "11 Nov 2026"])
    ws.append([])
    ws.append(["Stock Name", "ISIN", "Quantity", "Average Buy Price", "Buy Value"])
    ws.append(["Tata Power Company Ltd", "INE245A01021", 25, "₹390.50", "₹9,762.50"])
    ws.append(["Infosys Limited", "INE009A01021", 10, "1,450.00", "14,500.00"])
    ws.append(["Total", "", "", "", "₹24,262.50"])

    buf = io.BytesIO()
    wb.save(buf)

    parsed = parse_groww_report(buf.getvalue(), "holdings.xlsx")
    assert parsed.report_type == "HOLDINGS"
    assert len(parsed.stocks) == 2

    tp = parsed.stocks[0]
    assert tp.isin == "INE245A01021"
    assert tp.quantity == 25
    assert tp.avg_buy_price == 390.5
    assert tp.lowest_buy_price == 390.5


def test_parse_csv_order_history_skips_cancelled_and_handles_sell():
    df = pd.DataFrame(
        [
            {
                "Stock Name": "ITC Ltd",
                "ISIN": "INE154A01025",
                "Type": "BUY",
                "Quantity": 20,
                "Execution Price": 400.0,
                "Order Status": "Executed",
            },
            {
                "Stock Name": "ITC Ltd",
                "ISIN": "INE154A01025",
                "Type": "BUY",
                "Quantity": 10,
                "Execution Price": 430.0,
                "Order Status": "Executed",
            },
            {
                "Stock Name": "ITC Ltd",
                "ISIN": "INE154A01025",
                "Type": "BUY",
                "Quantity": 50,
                "Execution Price": 350.0,
                "Order Status": "Cancelled",
            },
            {
                "Stock Name": "ITC Ltd",
                "ISIN": "INE154A01025",
                "Type": "SELL",
                "Quantity": 5,
                "Execution Price": 450.0,
                "Order Status": "Executed",
            },
        ]
    )
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    parsed = parse_groww_report(csv_bytes, "orders.csv")

    assert parsed.report_type == "ORDER_HISTORY"
    assert len(parsed.stocks) == 1
    itc = parsed.stocks[0]
    assert itc.quantity == 25
    assert itc.lowest_buy_price == 400.0
    assert round(itc.avg_buy_price, 2) == 410.0


def test_symbol_mapper_resolves_isin_and_company_names():
    m1 = resolve_symbol_offline("Reliance Industries Limited", isin="INE002A01018")
    assert m1.symbol == "RELIANCE.NS"

    m2 = resolve_symbol_offline("Tata Consultancy Services Ltd")
    assert m2.symbol == "TCS.NS"

    m3 = resolve_symbol_offline("Custom Co", explicit_symbol="DIXON")
    assert m3.symbol == "DIXON.NS"


def test_parse_multi_purchase_grouped_into_single_stock():
    # Simulate buying HDFC Bank 5 times at different dates and prices
    df = pd.DataFrame(
        [
            {"Stock Name": "HDFC Bank Ltd", "ISIN": "INE040A01034", "Quantity": 10, "Average Buy Price": 1450.0, "Trade Date": "01-02-2025"},
            {"Stock Name": "HDFC Bank Ltd", "ISIN": "INE040A01034", "Quantity": 15, "Average Buy Price": 1500.0, "Trade Date": "15-03-2025"},
            {"Stock Name": "HDFC Bank Ltd", "ISIN": "INE040A01034", "Quantity": 20, "Average Buy Price": 1380.0, "Trade Date": "20-05-2025"}, # Lowest buy!
            {"Stock Name": "HDFC Bank Ltd", "ISIN": "INE040A01034", "Quantity": 10, "Average Buy Price": 1550.0, "Trade Date": "10-07-2025"},
            {"Stock Name": "HDFC Bank Ltd", "ISIN": "INE040A01034", "Quantity": 5, "Average Buy Price": 1420.0, "Trade Date": "12-09-2025"},
        ]
    )
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    parsed = parse_groww_report(csv_bytes, "hdfc_multi_buys.csv")

    # MUST be kept as a single consolidated stock, never 5 duplicate stocks!
    assert len(parsed.stocks) == 1
    stock = parsed.stocks[0]
    assert stock.company_name == "HDFC Bank Ltd"
    assert stock.quantity == 60  # 10 + 15 + 20 + 10 + 5
    assert stock.lowest_buy_price == 1380.0  # true minimum purchase price
    assert stock.highest_buy_price == 1550.0 # true maximum purchase price
    # Weighted avg: (10*1450 + 15*1500 + 20*1380 + 10*1550 + 5*1420) / 60 = 87200 / 60 = 1453.3333
    assert round(stock.avg_buy_price, 2) == 1453.33
    # All 5 transactions preserved for "When I Bought" breakdown
    assert len(stock.transactions) == 5


