import re
from dataclasses import dataclass

import httpx

# Curated ISIN -> NSE ticker mapping for widely held Indian equities
ISIN_TO_SYMBOL: dict[str, str] = {
    "INE002A01018": "RELIANCE.NS",
    "INE467B01029": "TCS.NS",
    "INE040A01034": "HDFCBANK.NS",
    "INE009A01021": "INFY.NS",
    "INE090A01021": "ICICIBANK.NS",
    "INE062A01020": "SBIN.NS",
    "INE154A01025": "ITC.NS",
    "INE397D01024": "BHARTIARTL.NS",
    "INE018A01030": "LT.NS",
    "INE238A01034": "AXISBANK.NS",
    "INE237A01028": "KOTAKBANK.NS",
    "INE030A01027": "HINDUNILVR.NS",
    "INE296A01024": "BAJFINANCE.NS",
    "INE021A01026": "ASIANPAINT.NS",
    "INE585B01010": "MARUTI.NS",
    "INE044A01036": "SUNPHARMA.NS",
    "INE280A01028": "TITAN.NS",
    "INE155A01022": "TATAMOTORS.NS",
    "INE081A01020": "TATASTEEL.NS",
    "INE245A01021": "TATAPOWER.NS",
    "INE075A01022": "WIPRO.NS",
    "INE860A01027": "HCLTECH.NS",
    "INE423A01024": "ADANIENT.NS",
    "INE742F01042": "ADANIPORTS.NS",
    "INE758T01015": "ETERNAL.NS",
    "INE982J01020": "PAYTM.NS",
    "INE388Y01029": "NYKAA.NS",
    "INE335Y01020": "IRCTC.NS",
    "INE066F01020": "HAL.NS",
    "INE263A01024": "BEL.NS",
    "INE522F01014": "COALINDIA.NS",
    "INE733E01010": "NTPC.NS",
    "INE752E01010": "POWERGRID.NS",
    "INE213A01029": "ONGC.NS",
    "INE242A01010": "IOC.NS",
    "INE481G01011": "ULTRACEMCO.NS",
    "INE239A01024": "NESTLEIND.NS",
    "INE216A01030": "BRITANNIA.NS",
    "INE019A01038": "JSWSTEEL.NS",
    "INE101A01026": "M&M.NS",
    "INE669C01036": "TECHM.NS",
    "INE089A01031": "DRREDDY.NS",
    "INE059A01026": "CIPLA.NS",
    "INE361B01024": "DIVISLAB.NS",
    "INE917I01010": "BAJAJ-AUTO.NS",
    "INE066A01021": "EICHERMOT.NS",
    "INE158A01026": "HEROMOTOCO.NS",
    "INE095A01012": "INDUSINDBK.NS",
    "INE849A01020": "TRENT.NS",
    "INE758E01017": "JIOFIN.NS",
    "INE205A01025": "VEDL.NS",
    "INE271C01023": "DLF.NS",
    "INE040H01021": "SUZLON.NS",
    "INE528G01035": "YESBANK.NS",
    "INE669E01016": "IDEA.NS",
    "INE415G01027": "RVNL.NS",
    "INE053F01010": "IRFC.NS",
    "INE249Z01012": "MAZDOCK.NS",
    "INE04I401011": "KPITTECH.NS",
    "INE935N01020": "DIXON.NS",
    "INE417T01026": "POLICYBZR.NS",
    "INE00H001014": "SWIGGY.NS",
    "INE192R01011": "DMART.NS",
    "INE121J01017": "INDUSINDBK.NS",
    "INE918I01026": "BAJAJFINSV.NS",
    "INE192A01025": "TATACONSUM.NS",
    "INE003A01024": "SIEMENS.NS",
    "INE117A01022": "ABB.NS",
    "INE257A01026": "BHEL.NS",
    "INE795G01014": "HDFCLIFE.NS",
    "INE123W01016": "SBILIFE.NS",
    "INE765G01017": "ICICIGI.NS",
    "INE028A01039": "BANKBARODA.NS",
    "INE160A01022": "PNB.NS",
    "INE476A01022": "CANBK.NS",
    "INE094A01015": "HINDPETRO.NS",
    "INE029A01011": "BPCL.NS",
    "INE129A01019": "GAIL.NS",
    "INE203G01027": "IGL.NS",
    "INE318A01026": "PIDILITIND.NS",
    "INE176B01034": "HAVELLS.NS",
    "INE226A01021": "VOLTAS.NS",
    "INE079A01024": "AMBUJACEM.NS",
    "INE012A01025": "ACC.NS",
    "INE047A01021": "GRASIM.NS",
    "INE038A01020": "HINDALCO.NS",
    "INE114A01011": "SAIL.NS",
    "INE584A01023": "NMDC.NS",
    "INE020B01018": "RECLTD.NS",
    "INE134E01011": "PFC.NS",
    "INE848E01016": "NHPC.NS",
    "INE646L01027": "INDIGO.NS",
    "INE070A01015": "SHREECEM.NS",
    "INE628A01036": "UPL.NS",
    "INE775A01035": "MOTHERSON.NS",
    "INE323A01026": "BOSCHLTD.NS",
    "INE769A01020": "AARTIIND.NS",
    "INE00R701025": "DEEPAKNTR.NS",
    "INE092T01019": "IDFCFIRSTB.NS",
    "INE171A01029": "FEDERALBNK.NS",
    "INE949L01017": "AUBANK.NS",
    "INE302A01020": "EXIDEIND.NS",
    "INE885A01032": "ARE&M.NS",
    "INE152A01029": "THERMAX.NS",
    "INE010B01027": "ZYDUSLIFE.NS",
    "INE376G01013": "BIOCON.NS",
    "INE437A01024": "APOLLOHOSP.NS",
    "INE016A01026": "DABUR.NS",
    "INE196A01026": "MARICO.NS",
    "INE102D01028": "GODREJCP.NS",
    "INE259A01022": "COLPAL.NS",
    "INE883A01011": "MRF.NS",
    "INE761H01022": "PAGEIND.NS",
    "INE262H01021": "PERSISTENT.NS",
    "INE591G01017": "COFORGE.NS",
    "INE214T01019": "LTIM.NS",
    "INE356A01018": "MPHASIS.NS",
    "INE118H01025": "BSE.NS",
    "INE736A01011": "CDSL.NS",
    "INE765L01010": "ANGELONE.NS",
    "INE399L01023": "ATGL.NS",
    "INE931S01010": "ADANIGREEN.NS",
    "INE814H01011": "ADANIPOWER.NS",
}

NAME_TO_SYMBOL: dict[str, str] = {
    "reliance industries": "RELIANCE.NS",
    "reliance": "RELIANCE.NS",
    "tata consultancy services": "TCS.NS",
    "tcs": "TCS.NS",
    "hdfc bank": "HDFCBANK.NS",
    "infosys": "INFY.NS",
    "icici bank": "ICICIBANK.NS",
    "state bank of india": "SBIN.NS",
    "sbi": "SBIN.NS",
    "itc": "ITC.NS",
    "bharti airtel": "BHARTIARTL.NS",
    "larsen toubro": "LT.NS",
    "larsen and toubro": "LT.NS",
    "axis bank": "AXISBANK.NS",
    "kotak mahindra bank": "KOTAKBANK.NS",
    "hindustan unilever": "HINDUNILVR.NS",
    "bajaj finance": "BAJFINANCE.NS",
    "asian paints": "ASIANPAINT.NS",
    "maruti suzuki": "MARUTI.NS",
    "sun pharmaceutical industries": "SUNPHARMA.NS",
    "sun pharma": "SUNPHARMA.NS",
    "titan company": "TITAN.NS",
    "titan": "TITAN.NS",
    "tata motors": "TATAMOTORS.NS",
    "tata steel": "TATASTEEL.NS",
    "tata power": "TATAPOWER.NS",
    "tata power company": "TATAPOWER.NS",
    "wipro": "WIPRO.NS",
    "hcl technologies": "HCLTECH.NS",
    "hcl tech": "HCLTECH.NS",
    "adani enterprises": "ADANIENT.NS",
    "adani ports": "ADANIPORTS.NS",
    "adani ports and special economic zone": "ADANIPORTS.NS",
    "zomato": "ETERNAL.NS",
    "eternal": "ETERNAL.NS",
    "one97 communications": "PAYTM.NS",
    "paytm": "PAYTM.NS",
    "fsn e commerce ventures": "NYKAA.NS",
    "nykaa": "NYKAA.NS",
    "indian railway catering and tourism corporation": "IRCTC.NS",
    "irctc": "IRCTC.NS",
    "hindustan aeronautics": "HAL.NS",
    "bharat electronics": "BEL.NS",
    "coal india": "COALINDIA.NS",
    "ntpc": "NTPC.NS",
    "power grid corporation": "POWERGRID.NS",
    "oil and natural gas corporation": "ONGC.NS",
    "ongc": "ONGC.NS",
    "indian oil corporation": "IOC.NS",
    "ultratech cement": "ULTRACEMCO.NS",
    "nestle": "NESTLEIND.NS",
    "britannia industries": "BRITANNIA.NS",
    "jsw steel": "JSWSTEEL.NS",
    "mahindra and mahindra": "M&M.NS",
    "mahindra mahindra": "M&M.NS",
    "tech mahindra": "TECHM.NS",
    "dr reddys laboratories": "DRREDDY.NS",
    "cipla": "CIPLA.NS",
    "divis laboratories": "DIVISLAB.NS",
    "bajaj auto": "BAJAJ-AUTO.NS",
    "eicher motors": "EICHERMOT.NS",
    "hero motocorp": "HEROMOTOCO.NS",
    "indusind bank": "INDUSINDBK.NS",
    "trent": "TRENT.NS",
    "jio financial services": "JIOFIN.NS",
    "vedanta": "VEDL.NS",
    "dlf": "DLF.NS",
    "suzlon energy": "SUZLON.NS",
    "yes bank": "YESBANK.NS",
    "vodafone idea": "IDEA.NS",
    "rail vikas nigam": "RVNL.NS",
    "indian railway finance corporation": "IRFC.NS",
    "mazagon dock shipbuilders": "MAZDOCK.NS",
    "kpit technologies": "KPITTECH.NS",
    "dixon technologies": "DIXON.NS",
    "pb fintech": "POLICYBZR.NS",
    "swiggy": "SWIGGY.NS",
    "avenue supermarts": "DMART.NS",
    "dmart": "DMART.NS",
    "bajaj finserv": "BAJAJFINSV.NS",
    "tata consumer products": "TATACONSUM.NS",
    "siemens": "SIEMENS.NS",
    "abb": "ABB.NS",
    "bharat heavy electricals": "BHEL.NS",
    "hdfc life insurance": "HDFCLIFE.NS",
    "sbi life insurance": "SBILIFE.NS",
    "bank of baroda": "BANKBARODA.NS",
    "punjab national bank": "PNB.NS",
    "canara bank": "CANBK.NS",
    "pidilite industries": "PIDILITIND.NS",
    "havells": "HAVELLS.NS",
    "voltas": "VOLTAS.NS",
    "ambuja cements": "AMBUJACEM.NS",
    "acc": "ACC.NS",
    "grasim industries": "GRASIM.NS",
    "hindalco industries": "HINDALCO.NS",
    "steel authority of": "SAIL.NS",
    "nmdc": "NMDC.NS",
    "rec": "RECLTD.NS",
    "power finance corporation": "PFC.NS",
    "nhpc": "NHPC.NS",
    "interglobe aviation": "INDIGO.NS",
    "indigo": "INDIGO.NS",
    "idfc first bank": "IDFCFIRSTB.NS",
    "federal bank": "FEDERALBNK.NS",
    "au small finance bank": "AUBANK.NS",
    "apollo hospitals enterprise": "APOLLOHOSP.NS",
    "dabur": "DABUR.NS",
    "marico": "MARICO.NS",
    "godrej consumer products": "GODREJCP.NS",
    "colgate palmolive": "COLPAL.NS",
    "persistent systems": "PERSISTENT.NS",
    "coforge": "COFORGE.NS",
    "ltimindtree": "LTIM.NS",
    "mphasis": "MPHASIS.NS",
    "bse": "BSE.NS",
    "central depository services": "CDSL.NS",
    "angel one": "ANGELONE.NS",
    "adani total gas": "ATGL.NS",
    "adani green energy": "ADANIGREEN.NS",
    "adani power": "ADANIPOWER.NS",
}


def normalize_company_name(name: str) -> str:
    cleaned = name.lower().strip()
    cleaned = cleaned.replace("&", " and ")
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    # Strip standard corporate suffixes at the end
    suffixes = {"limited", "ltd", "india", "ind", "corp", "corporation", "co", "plc"}
    tokens = [t for t in cleaned.split() if t]
    while len(tokens) > 1 and tokens[-1] in suffixes:
        tokens.pop()
    return " ".join(tokens)


def normalize_symbol_input(raw_symbol: str, exchange: str = "NSE") -> str:
    sym = raw_symbol.strip().upper()
    if not sym:
        return ""
    if sym.endswith(".NS") or sym.endswith(".BO"):
        return sym
    suffix = ".BO" if exchange.upper() == "BSE" else ".NS"
    return f"{sym}{suffix}"


@dataclass
class SymbolMatch:
    symbol: str | None
    exchange: str
    source: str


def resolve_symbol_offline(
    company_name: str,
    isin: str | None = None,
    explicit_symbol: str | None = None,
) -> SymbolMatch:
    """Resolve Indian NSE/BSE Yahoo Finance symbol using explicit symbol, ISIN, or name table."""
    if explicit_symbol and explicit_symbol.strip():
        sym = normalize_symbol_input(explicit_symbol)
        exch = "BSE" if sym.endswith(".BO") else "NSE"
        return SymbolMatch(symbol=sym, exchange=exch, source="EXPLICIT")

    if isin:
        clean_isin = isin.strip().upper()
        if clean_isin in ISIN_TO_SYMBOL:
            sym = ISIN_TO_SYMBOL[clean_isin]
            return SymbolMatch(symbol=sym, exchange="NSE", source="ISIN")

    norm = normalize_company_name(company_name)
    if norm in NAME_TO_SYMBOL:
        return SymbolMatch(symbol=NAME_TO_SYMBOL[norm], exchange="NSE", source="NAME_EXACT")

    # Partial prefix / token fallback against curated names
    for known_name, sym in NAME_TO_SYMBOL.items():
        if len(norm) >= 4 and (norm.startswith(known_name) or known_name.startswith(norm)):
            return SymbolMatch(symbol=sym, exchange="NSE", source="NAME_PREFIX")

    return SymbolMatch(symbol=None, exchange="NSE", source="UNRESOLVED")


def resolve_symbol_online(company_name: str) -> SymbolMatch:
    """Fallback lookup via Yahoo Finance search API prioritizing Indian NSE/BSE listings."""
    query = normalize_company_name(company_name) or company_name.strip()
    if not query:
        return SymbolMatch(symbol=None, exchange="NSE", source="UNRESOLVED")

    url = "https://query2.finance.yahoo.com/v1/finance/search"
    try:
        with httpx.Client(timeout=5.0, headers={"User-Agent": "Mozilla/5.0"}) as client:
            resp = client.get(url, params={"q": query, "quotesCount": 6, "newsCount": 0})
            resp.raise_for_status()
            quotes = resp.json().get("quotes", [])
            for q in quotes:
                sym = str(q.get("symbol", "")).upper()
                if sym.endswith(".NS"):
                    return SymbolMatch(symbol=sym, exchange="NSE", source="YAHOO_SEARCH")
            for q in quotes:
                sym = str(q.get("symbol", "")).upper()
                if sym.endswith(".BO"):
                    return SymbolMatch(symbol=sym, exchange="BSE", source="YAHOO_SEARCH")
    except Exception:
        pass

    return SymbolMatch(symbol=None, exchange="NSE", source="UNRESOLVED")


def resolve_stock_symbol(
    company_name: str,
    isin: str | None = None,
    explicit_symbol: str | None = None,
    allow_online_lookup: bool = True,
) -> SymbolMatch:
    match = resolve_symbol_offline(
        company_name=company_name,
        isin=isin,
        explicit_symbol=explicit_symbol,
    )
    if match.symbol or not allow_online_lookup:
        return match
    return resolve_symbol_online(company_name)

