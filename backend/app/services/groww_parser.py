import io
import re
from dataclasses import dataclass, field
from typing import Any

import openpyxl
import pandas as pd


@dataclass
class ParsedTransaction:
    order_type: str
    quantity: float
    price: float
    trade_date: str | None = None
    order_id: str | None = None


@dataclass
class ParsedStock:
    company_name: str
    isin: str | None
    explicit_symbol: str | None
    quantity: float
    avg_buy_price: float
    lowest_buy_price: float
    highest_buy_price: float | None
    invested_amount: float
    transactions: list[ParsedTransaction] = field(default_factory=list)


@dataclass
class ParsedReport:
    report_type: str  # HOLDINGS | ORDER_HISTORY
    rows_parsed: int
    stocks: list[ParsedStock]
    warnings: list[str] = field(default_factory=list)


COLUMN_ALIASES: dict[str, set[str]] = {
    "company_name": {
        "stock name",
        "company name",
        "scrip name",
        "security name",
        "instrument",
        "stock",
        "name",
    },
    "symbol": {
        "symbol",
        "nse symbol",
        "trading symbol",
        "ticker",
        "scrip code",
    },
    "isin": {
        "isin",
        "isin code",
        "isin number",
    },
    "quantity": {
        "quantity",
        "qty",
        "available qty",
        "net qty",
        "shares",
        "total qty",
    },
    "avg_buy_price": {
        "average buy price",
        "avg buy price",
        "avg price",
        "average price",
        "buy price",
        "avg cost",
        "average cost",
    },
    "exec_price": {
        "execution price",
        "trade price",
        "price",
        "rate",
        "order price",
    },
    "invested_amount": {
        "buy value",
        "invested value",
        "invested amount",
        "investment",
        "value",
        "total value",
    },
    "order_type": {
        "type",
        "order type",
        "transaction type",
        "buy sell",
        "side",
    },
    "status": {
        "order status",
        "status",
    },
    "trade_date": {
        "execution date and time",
        "execution date",
        "trade date",
        "order date",
        "buy date",
        "date",
    },
    "order_id": {
        "order id",
        "groww order id",
        "exchange order id",
        "trade id",
    },
}


def _normalize_col(val: Any) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    text = str(val).strip().lower()
    text = re.sub(r"[\n\r\t]+", " ", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _parse_number(val: Any) -> float | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    text = str(val).strip()
    if not text or text in {"-", "--", "N/A", "na", "NA", "null", "None"}:
        return None
    text = text.replace("₹", "").replace("Rs.", "").replace("Rs", "").replace(",", "").strip()
    try:
        return float(text)
    except ValueError:
        return None


def _clean_str(val: Any) -> str | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    return s if s and s.lower() not in {"nan", "none", "-", "--"} else None


def _map_columns(headers: list[Any]) -> dict[str, int]:
    """Map canonical field names to column indices for a candidate header row."""
    mapping: dict[str, int] = {}
    for idx, raw_header in enumerate(headers):
        norm = _normalize_col(raw_header)
        if not norm:
            continue
        for canonical, aliases in COLUMN_ALIASES.items():
            if canonical in mapping:
                continue
            if norm in aliases:
                mapping[canonical] = idx
                break
    return mapping


def _find_best_table(raw_df: pd.DataFrame) -> tuple[int, dict[str, int]] | None:
    """Scan top rows to locate the real header row (handles Groww metadata rows)."""
    best_row = -1
    best_map: dict[str, int] = {}
    max_scan = min(len(raw_df), 45)

    for row_idx in range(max_scan):
        row_values = raw_df.iloc[row_idx].tolist()
        col_map = _map_columns(row_values)
        has_name_or_sym = "company_name" in col_map or "symbol" in col_map
        has_price_or_qty = (
            "avg_buy_price" in col_map
            or "exec_price" in col_map
            or "quantity" in col_map
            or "invested_amount" in col_map
        )
        if has_name_or_sym and has_price_or_qty and len(col_map) > len(best_map):
            best_row = row_idx
            best_map = col_map

    if best_row == -1:
        return None
    return best_row, best_map


def _load_candidate_frames(file_bytes: bytes, filename: str) -> list[pd.DataFrame]:
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext == "csv":
        return [pd.read_csv(io.BytesIO(file_bytes), header=None)]

    excel_file = pd.ExcelFile(io.BytesIO(file_bytes))
    frames: list[pd.DataFrame] = []
    for sheet in excel_file.sheet_names:
        frames.append(pd.read_excel(excel_file, sheet_name=sheet, header=None))
    return frames


def parse_groww_report(file_bytes: bytes, filename: str) -> ParsedReport:
    """Parse Groww Holdings or Order History Excel/CSV report into normalized stocks."""
    frames = _load_candidate_frames(file_bytes, filename)
    selected_df: pd.DataFrame | None = None
    header_row = -1
    col_map: dict[str, int] = {}

    for df in frames:
        if df.empty:
            continue
        found = _find_best_table(df)
        if found:
            r_idx, c_map = found
            if len(c_map) > len(col_map):
                selected_df = df
                header_row = r_idx
                col_map = c_map

    if selected_df is None or header_row < 0:
        raise ValueError(
            "Could not recognize a Groww Holdings or Order History table in this file. "
            "Expected columns like 'Stock Name', 'ISIN', 'Quantity', and 'Average Buy Price' or 'Execution Price'."
        )

    data_df = selected_df.iloc[header_row + 1 :].reset_index(drop=True)
    is_order_history = "order_type" in col_map or (
        "exec_price" in col_map and "avg_buy_price" not in col_map
    )

    warnings: list[str] = []
    rows_parsed = 0

    if is_order_history:
        grouped: dict[str, dict[str, Any]] = {}
        for _, row in data_df.iterrows():
            raw_name = _clean_str(row.iloc[col_map["company_name"]]) if "company_name" in col_map else None
            raw_sym = _clean_str(row.iloc[col_map["symbol"]]) if "symbol" in col_map else None
            raw_isin = _clean_str(row.iloc[col_map["isin"]]) if "isin" in col_map else None

            if not raw_name and not raw_sym:
                continue
            if raw_name and raw_name.lower().startswith(("total", "disclaimer", "note", "grand total")):
                continue

            status = _clean_str(row.iloc[col_map["status"]]) if "status" in col_map else None
            if status and status.upper() not in {"EXECUTED", "COMPLETE", "COMPLETED", "FILLED", "SUCCESS"}:
                continue

            order_type = (
                (_clean_str(row.iloc[col_map["order_type"]]) or "BUY").upper()
                if "order_type" in col_map
                else "BUY"
            )
            if "SELL" in order_type:
                order_type = "SELL"
            elif "BUY" in order_type:
                order_type = "BUY"
            else:
                continue

            qty = _parse_number(row.iloc[col_map["quantity"]]) if "quantity" in col_map else None
            price = (
                _parse_number(row.iloc[col_map["exec_price"]])
                if "exec_price" in col_map
                else (
                    _parse_number(row.iloc[col_map["avg_buy_price"]])
                    if "avg_buy_price" in col_map
                    else None
                )
            )
            if qty is None or qty <= 0:
                continue

            if (price is None or price <= 0) and "invested_amount" in col_map:
                val = _parse_number(row.iloc[col_map["invested_amount"]])
                if val and val > 0:
                    price = val / qty

            if price is None or price <= 0:
                continue

            trade_date = _clean_str(row.iloc[col_map["trade_date"]]) if "trade_date" in col_map else None
            order_id = _clean_str(row.iloc[col_map["order_id"]]) if "order_id" in col_map else None

            key = (raw_isin or raw_sym or raw_name or "").upper()
            if key not in grouped:
                grouped[key] = {
                    "company_name": raw_name or raw_sym or key,
                    "isin": raw_isin,
                    "explicit_symbol": raw_sym,
                    "buy_qty": 0.0,
                    "buy_value": 0.0,
                    "sell_qty": 0.0,
                    "buy_prices": [],
                    "transactions": [],
                }

            entry = grouped[key]
            if raw_isin and not entry["isin"]:
                entry["isin"] = raw_isin
            if raw_sym and not entry["explicit_symbol"]:
                entry["explicit_symbol"] = raw_sym

            if order_type == "BUY":
                entry["buy_qty"] += qty
                entry["buy_value"] += qty * price
                entry["buy_prices"].append(price)
            else:
                entry["sell_qty"] += qty

            entry["transactions"].append(
                ParsedTransaction(
                    order_type=order_type,
                    quantity=qty,
                    price=round(price, 4),
                    trade_date=trade_date,
                    order_id=order_id,
                )
            )
            rows_parsed += 1

        stocks: list[ParsedStock] = []
        for entry in grouped.values():
            if not entry["buy_prices"]:
                continue
            avg_buy = entry["buy_value"] / entry["buy_qty"]
            lowest_buy = min(entry["buy_prices"])
            highest_buy = max(entry["buy_prices"])
            net_qty = max(entry["buy_qty"] - entry["sell_qty"], 0.0)
            invested = net_qty * avg_buy if net_qty > 0 else entry["buy_value"]
            stocks.append(
                ParsedStock(
                    company_name=entry["company_name"],
                    isin=entry["isin"],
                    explicit_symbol=entry["explicit_symbol"],
                    quantity=round(net_qty, 4),
                    avg_buy_price=round(avg_buy, 4),
                    lowest_buy_price=round(lowest_buy, 4),
                    highest_buy_price=round(highest_buy, 4),
                    invested_amount=round(invested, 2),
                    transactions=entry["transactions"],
                )
            )

        if not stocks:
            raise ValueError("No valid BUY transactions were found in the uploaded Order History file.")

        return ParsedReport(
            report_type="ORDER_HISTORY",
            rows_parsed=rows_parsed,
            stocks=stocks,
            warnings=warnings,
        )

    # Holdings / Multi-Purchase Report parsing
    grouped_holdings: dict[str, dict[str, Any]] = {}
    for _, row in data_df.iterrows():
        raw_name = _clean_str(row.iloc[col_map["company_name"]]) if "company_name" in col_map else None
        raw_sym = _clean_str(row.iloc[col_map["symbol"]]) if "symbol" in col_map else None
        raw_isin = _clean_str(row.iloc[col_map["isin"]]) if "isin" in col_map else None

        if not raw_name and not raw_sym:
            continue
        if raw_name and raw_name.lower().startswith(("total", "disclaimer", "note", "grand total", "summary")):
            continue

        qty = _parse_number(row.iloc[col_map["quantity"]]) if "quantity" in col_map else None
        avg_price = (
            _parse_number(row.iloc[col_map["avg_buy_price"]])
            if "avg_buy_price" in col_map
            else (
                _parse_number(row.iloc[col_map["exec_price"]])
                if "exec_price" in col_map
                else None
            )
        )
        invested = _parse_number(row.iloc[col_map["invested_amount"]]) if "invested_amount" in col_map else None

        if (avg_price is None or avg_price <= 0) and invested and qty and qty > 0:
            avg_price = invested / qty

        if avg_price is None or avg_price <= 0:
            continue

        if qty is None:
            qty = (invested / avg_price) if (invested and avg_price > 0) else 1.0

        if invested is None:
            invested = qty * avg_price

        trade_date = _clean_str(row.iloc[col_map["trade_date"]]) if "trade_date" in col_map else None
        order_id = _clean_str(row.iloc[col_map["order_id"]]) if "order_id" in col_map else None

        key = (raw_isin or raw_sym or _normalize_col(raw_name) or "").strip().upper()
        if key not in grouped_holdings:
            grouped_holdings[key] = {
                "company_name": raw_name or raw_sym or key,
                "isin": raw_isin,
                "explicit_symbol": raw_sym,
                "total_qty": 0.0,
                "total_invested": 0.0,
                "buy_prices": [],
                "transactions": [],
            }

        entry = grouped_holdings[key]
        if raw_isin and not entry["isin"]:
            entry["isin"] = raw_isin
        if raw_sym and not entry["explicit_symbol"]:
            entry["explicit_symbol"] = raw_sym

        entry["total_qty"] += qty
        entry["total_invested"] += invested
        entry["buy_prices"].append(avg_price)
        entry["transactions"].append(
            ParsedTransaction(
                order_type="BUY",
                quantity=qty,
                price=round(avg_price, 4),
                trade_date=trade_date,
                order_id=order_id,
            )
        )
        rows_parsed += 1

    stocks = []
    for entry in grouped_holdings.values():
        if entry["total_qty"] <= 0:
            continue
        calc_avg = entry["total_invested"] / entry["total_qty"]
        lowest_buy = min(entry["buy_prices"]) if entry["buy_prices"] else calc_avg
        highest_buy = max(entry["buy_prices"]) if entry["buy_prices"] else calc_avg
        stocks.append(
            ParsedStock(
                company_name=entry["company_name"],
                isin=entry["isin"],
                explicit_symbol=entry["explicit_symbol"],
                quantity=round(entry["total_qty"], 4),
                avg_buy_price=round(calc_avg, 4),
                lowest_buy_price=round(lowest_buy, 4),
                highest_buy_price=round(highest_buy, 4),
                invested_amount=round(entry["total_invested"], 2),
                transactions=entry["transactions"],
            )
        )

    if not stocks:
        raise ValueError("No stock holdings with valid buy prices were found in this report.")

    warnings.append(
        "Holdings report consolidated. If you bought stocks multiple times, all purchases are kept as a single stock with individual trade dates preserved."
    )
    return ParsedReport(
        report_type="HOLDINGS",
        rows_parsed=rows_parsed,
        stocks=stocks,
        warnings=warnings,
    )


def generate_sample_groww_workbook() -> bytes:
    """Create a realistic sample Groww Order History Excel workbook for testing."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Order History"

    # Typical Groww metadata banner rows before actual table header
    ws.append(["Groww Equity Order History Report"])
    ws.append(["Client Name", "Demo Investor"])
    ws.append(["Period", "01-01-2024 to 11-11-2026"])
    ws.append([])
    ws.append([
        "Stock Name",
        "Symbol",
        "ISIN",
        "Type",
        "Quantity",
        "Execution Price",
        "Value",
        "Execution Date and Time",
        "Order Status",
    ])

    sample_rows = [
        ["Reliance Industries Ltd", "RELIANCE", "INE002A01018", "BUY", 10, 1240.00, 12400.00, "15-03-2025 10:15", "Executed"],
        ["Reliance Industries Ltd", "RELIANCE", "INE002A01018", "BUY", 8, 1310.00, 10480.00, "20-07-2025 14:22", "Executed"],
        ["Tata Consultancy Services Ltd", "TCS", "INE467B01029", "BUY", 5, 3450.00, 17250.00, "10-02-2025 11:05", "Executed"],
        ["Tata Consultancy Services Ltd", "TCS", "INE467B01029", "BUY", 5, 3820.00, 19100.00, "18-09-2025 13:40", "Executed"],
        ["HDFC Bank Ltd", "HDFCBANK", "INE040A01034", "BUY", 15, 1520.00, 22800.00, "05-04-2025 09:45", "Executed"],
        ["HDFC Bank Ltd", "HDFCBANK", "INE040A01034", "BUY", 10, 1690.00, 16900.00, "12-10-2025 15:10", "Executed"],
        ["Infosys Ltd", "INFY", "INE009A01021", "BUY", 12, 1480.00, 17760.00, "22-05-2025 12:30", "Executed"],
        ["Tata Motors Ltd", "TATAMOTORS", "INE155A01022", "BUY", 20, 740.00, 14800.00, "14-06-2025 10:20", "Executed"],
        ["ITC Ltd", "ITC", "INE154A01025", "BUY", 40, 415.00, 16600.00, "08-08-2025 14:05", "Executed"],
    ]
    for r in sample_rows:
        ws.append(r)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()
