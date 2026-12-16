"""Data robot for the Value section of the Risk Monitor (docs/value/).

Runs on GitHub Actions. Modes:
  python value_robot.py prices          -> refresh prices (+ company figures older than 20h)
  python value_robot.py full            -> refresh all company figures and prices
  python value_robot.py add "XETR:SAP"  -> add a stock (answer text goes to $VALUE_ACTION_TXT)
  python value_robot.py remove "SAP.DE" -> remove a stock

All valuation maths happens in the browser; this script only collects raw figures.
"""
import datetime as dt
import json
import math
import os
import re
import sys
import time

import requests
import yfinance as yf

ROOT = os.path.dirname(os.path.abspath(__file__))
DDIR = os.path.join(ROOT, "docs", "value", "data")
TICKERS = os.path.join(ROOT, "inputs", "value_tickers.txt")
FUND = os.path.join(DDIR, "fundamentals.json")
PRICES = os.path.join(DDIR, "prices.json")
ACTION_TXT = os.environ.get("VALUE_ACTION_TXT", "/tmp/value_action.txt")  # not published

SEC_HEADERS = {"User-Agent": "Private research value-robot xDDDD141241241@users.noreply.github.com",
               "Accept-Encoding": "gzip, deflate"}
FUND_MAX_AGE_H = 20
SUBUNIT = {"GBp": ("GBP", 0.01), "GBX": ("GBP", 0.01), "ZAc": ("ZAR", 0.01), "ILA": ("ILS", 0.01)}

EXCH = {
    "NASDAQ": [""], "NYSE": [""], "AMEX": [""], "NYSEARCA": [""], "ARCA": [""], "BATS": [""], "CBOE": [""], "OTC": [""],
    "XETR": [".DE"], "XETRA": [".DE"], "FWB": [".F"], "FRA": [".F"], "GETTEX": [".DE"], "TRADEGATE": [".DE"], "SWB": [".SG"],
    "LSE": [".L"], "LON": [".L"], "EURONEXT": [".AS", ".PA", ".BR", ".LS", ".IR"], "AMS": [".AS"], "EPA": [".PA"],
    "MIL": [".MI"], "BIT": [".MI"], "SIX": [".SW"], "BME": [".MC"], "OMXSTO": [".ST"], "OMXCOP": [".CO"], "OMXHEX": [".HE"],
    "OSL": [".OL"], "VIE": [".VI"], "TSE": [".T"], "TYO": [".T"], "HKEX": [".HK"], "KRX": [".KS"], "TSX": [".TO"], "ASX": [".AX"],
}


def now_iso():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True, allow_nan=False)
    os.replace(tmp, path)


def read_tickers():
    out = []
    with open(TICKERS) as f:
        for line in f:
            s = line.split("#")[0].strip()
            if s and s not in out:
                out.append(s)
    return out


def write_tickers(symbols, names):
    lines = [l for l in open(TICKERS).read().splitlines() if l.startswith("#")]
    for s in symbols:
        nm = names.get(s, "")
        lines.append(f"{s:<10}# {nm}" if nm else s)
    with open(TICKERS, "w") as f:
        f.write("\n".join(lines) + "\n")


def num(x):
    try:
        v = float(x)
        return None if (math.isnan(v) or math.isinf(v)) else v
    except Exception:
        return None


def row(df, names, col):
    if df is None or df.empty:
        return None
    for n in names:
        if n in df.index:
            return num(df.at[n, col])
    return None


def retry(fn, tries=3, wait=4):
    last = None
    for i in range(tries):
        try:
            return fn()
        except Exception as e:  # Yahoo sometimes rate-limits; wait and retry
            last = e
            time.sleep(wait * (i + 1))
    raise last


# ---------------------------------------------------------------- Yahoo figures
def fetch_yahoo(sym):
    t = yf.Ticker(sym)
    info = retry(lambda: t.info) or {}
    if not info or (info.get("quoteType") is None and info.get("longName") is None):
        raise RuntimeError("no data from Yahoo")
    cf = retry(lambda: t.cashflow)
    inc = retry(lambda: t.income_stmt)
    bs = retry(lambda: t.balance_sheet)

    cols = []
    for df in (cf, inc, bs):
        if df is not None and not df.empty:
            cols += list(df.columns)
    cols = sorted(set(cols))
    years = []
    for c in cols:
        y = {
            "end": str(c.date()),
            "revenue": row(inc, ["Total Revenue", "Operating Revenue"], c) if c in getattr(inc, "columns", []) else None,
            "op_income": row(inc, ["Operating Income", "EBIT"], c) if c in getattr(inc, "columns", []) else None,
            "net_income": row(inc, ["Net Income Common Stockholders", "Net Income"], c) if c in getattr(inc, "columns", []) else None,
            "diluted_shares": row(inc, ["Diluted Average Shares"], c) if c in getattr(inc, "columns", []) else None,
            "ocf": row(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"], c) if c in getattr(cf, "columns", []) else None,
            "capex": row(cf, ["Capital Expenditure", "Purchase Of PPE"], c) if c in getattr(cf, "columns", []) else None,
            "sbc": row(cf, ["Stock Based Compensation"], c) if c in getattr(cf, "columns", []) else None,
            "equity_bs": row(bs, ["Stockholders Equity", "Common Stock Equity"], c) if c in getattr(bs, "columns", []) else None,
            "shares_bs": row(bs, ["Ordinary Shares Number", "Share Issued"], c) if c in getattr(bs, "columns", []) else None,
        }
        if any(v is not None for k, v in y.items() if k != "end"):
            years.append(y)

    bal = {}
    if bs is not None and not bs.empty:
        c = max(bs.columns)
        bal = {
            "asof": str(c.date()),
            "debt": row(bs, ["Total Debt"], c),
            "cash": row(bs, ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"], c),
            "equity": row(bs, ["Stockholders Equity", "Common Stock Equity"], c),
            "shares": row(bs, ["Ordinary Shares Number", "Share Issued"], c),
        }

    px_ccy = info.get("currency") or ""
    fin_ccy = info.get("financialCurrency") or px_ccy
    px_ccy_norm, px_factor = SUBUNIT.get(px_ccy, (px_ccy, 1.0))
    fx = 1.0
    if fin_ccy and px_ccy_norm and fin_ccy != px_ccy_norm:
        fx = fx_rate(fin_ccy, px_ccy_norm)

    return {
        "symbol": sym,
        "name": info.get("longName") or info.get("shortName") or sym,
        "sector": info.get("sector") or "",
        "industry": info.get("industry") or "",
        "country": info.get("country") or "",
        "quote_type": info.get("quoteType") or "",
        "currency": px_ccy_norm,
        "px_factor": px_factor,
        "fin_currency": fin_ccy,
        "fx": fx,
        "shares_now": effective_shares(info, px_factor),
        "shares_class": num(info.get("sharesOutstanding")),
        "years": years,
        "balance": bal,
    }


def effective_shares(info, px_factor):
    """Total shares across all share classes, in units of the quoted share.

    Yahoo's sharesOutstanding only counts the quoted class (e.g. GOOG = class C only),
    so we derive it from market cap / price. London prices are in pence while market cap
    is in pounds, so both readings are tried and the one closest to the class count wins."""
    so = num(info.get("sharesOutstanding"))
    mc = num(info.get("marketCap"))
    px = num(info.get("regularMarketPrice")) or num(info.get("currentPrice")) or num(info.get("previousClose"))
    cands = []
    if mc and px:
        cands.append(mc / px)
        if px_factor != 1.0:
            cands.append(mc / (px * px_factor))
    if not cands:
        return so or num(info.get("impliedSharesOutstanding"))
    if not so:
        return cands[0]
    return min(cands, key=lambda c: abs(math.log(c / so)))


def fx_rate(frm, to):
    pair = f"{frm}{to}=X"
    h = retry(lambda: yf.Ticker(pair).history(period="5d"))
    if h is None or h.empty:
        raise RuntimeError(f"no FX rate {pair}")
    return float(h["Close"].dropna().iloc[-1])


# ---------------------------------------------------------------- SEC cross-check (US only)
_sec_map = None


_sec_fail = None


def sec_cik(sym):
    global _sec_map, _sec_fail
    if _sec_fail:  # SEC refused once this run: don't keep asking
        raise RuntimeError(_sec_fail)
    if _sec_map is None:
        r = requests.get("https://www.sec.gov/files/company_tickers.json", headers=SEC_HEADERS, timeout=30)
        if r.status_code != 200:
            _sec_fail = f"SEC refused the request (HTTP {r.status_code})"
            raise RuntimeError(_sec_fail)
        _sec_map = {v["ticker"].upper(): int(v["cik_str"]) for v in r.json().values()}
    return _sec_map.get(sym.upper()) or _sec_map.get(sym.upper().replace("-", "."))


def sec_series(facts, tags, flow=True):
    """Annual values (10-K, full year) for the first tags that have them; merged by fiscal year end."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    merged = {}
    for tag in tags:
        units = gaap.get(tag, {}).get("units", {})
        vals = units.get("USD") or units.get("shares") or []
        for v in vals:
            if not str(v.get("form", "")).startswith("10-K"):
                continue
            end = v.get("end")
            if flow:
                st = v.get("start")
                if not st:
                    continue
                days = (dt.date.fromisoformat(end) - dt.date.fromisoformat(st)).days
                if days < 350 or days > 380:
                    continue
            if end not in merged:  # earlier tags win
                merged[end] = v.get("val")
    return [{"end": k, "val": merged[k]} for k in sorted(merged)][-11:]


def fetch_sec(sym):
    cik = sec_cik(sym)
    if not cik:
        return None
    r = requests.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", headers=SEC_HEADERS, timeout=60)
    r.raise_for_status()
    facts = r.json()
    return {
        "cik": cik,
        "revenue": sec_series(facts, ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
                                      "RevenueFromContractWithCustomerIncludingAssessedTax"]),
        "ocf": sec_series(facts, ["NetCashProvidedByUsedInOperatingActivities"]),
        "capex": sec_series(facts, ["PaymentsToAcquirePropertyPlantAndEquipment"]),
        "diluted_shares": sec_series(facts, ["WeightedAverageNumberOfDilutedSharesOutstanding"]),
    }


def fetch_company(sym):
    d = fetch_yahoo(sym)
    d["sec"] = None
    if d["fin_currency"] == "USD" and "." not in sym:  # US-listed, reports in dollars -> files with the SEC
        try:
            d["sec"] = fetch_sec(sym)
        except Exception as e:
            d["sec_error"] = str(e)[:200]
    d["fetched"] = now_iso()
    return d


# ---------------------------------------------------------------- prices
def fetch_prices(symbols, fund):
    out = {}
    data = retry(lambda: yf.download(symbols, period="5d", interval="15m", group_by="ticker",
                                     progress=False, auto_adjust=False, threads=False))
    daily = retry(lambda: yf.download(symbols, period="10d", interval="1d", group_by="ticker",
                                      progress=False, auto_adjust=False, threads=False))
    for s in symbols:
        try:
            ser = data[s]["Close"].dropna() if len(symbols) > 1 else data["Close"].dropna()
            dser = daily[s]["Close"].dropna() if len(symbols) > 1 else daily["Close"].dropna()
            if ser.empty:
                continue
            last = float(ser.iloc[-1])
            when = ser.index[-1].to_pydatetime().astimezone(dt.timezone.utc).replace(microsecond=0).isoformat()
            today = ser.index[-1].date()
            prev = [float(v) for i, v in dser.items() if i.date() < today]
            # Yahoo quotes London stocks in pence: convert to pounds
            factor = (fund.get(s) or {}).get("px_factor", 1.0)
            out[s] = {"price": last * factor, "prev_close": (prev[-1] * factor) if prev else None, "time": when}
        except Exception:
            continue
    return out


# ---------------------------------------------------------------- symbol lookup for "add"
def resolve(query):
    q = query.strip().strip('"').strip()
    cands = []
    if ":" in q:
        ex, code = [p.strip().upper() for p in q.split(":", 1)]
        for suf in EXCH.get(ex, [""]):
            c = code.replace(".", "-") if suf == "" else code
            cands.append(c + suf)
    else:
        cands.append(q.upper())
        if "." in q and q.upper().split(".")[-1] in ("A", "B", "C"):
            cands.append(q.upper().replace(".", "-"))
    for c in cands:
        try:
            h = yf.Ticker(c).history(period="5d")
            if h is not None and not h.empty:
                return c
        except Exception:
            pass
    try:
        for r in yf.Search(q, max_results=8).quotes:
            if r.get("quoteType") == "EQUITY":
                return r["symbol"]
    except Exception:
        pass
    return None


# ---------------------------------------------------------------- main
def refresh(symbols, fund, force):
    errors = {}
    for s in symbols:
        cur = fund["stocks"].get(s)
        age_ok = False
        if cur and cur.get("fetched"):
            age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(cur["fetched"])
            age_ok = age.total_seconds() < FUND_MAX_AGE_H * 3600
        if age_ok and not force:
            continue
        try:
            fund["stocks"][s] = fetch_company(s)
            print("ok   ", s, fund["stocks"][s]["name"])
        except Exception as e:
            errors[s] = str(e)[:200]
            if cur:
                cur["last_error"] = errors[s]
                cur["last_error_at"] = now_iso()
            print("FAIL ", s, errors[s])
        time.sleep(1.5)
    return errors


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "prices"
    arg = sys.argv[2] if len(sys.argv) > 2 else ""
    os.makedirs(DDIR, exist_ok=True)
    fund = load(FUND, {"stocks": {}})
    fund.setdefault("stocks", {})
    prices = load(PRICES, {"prices": {}})
    symbols = read_tickers()
    names = {}
    for line in open(TICKERS).read().splitlines():
        code, _, comment = line.partition("#")
        if code.strip():
            names[code.strip()] = comment.strip()
    for s in symbols:
        names[s] = fund["stocks"].get(s, {}).get("name") or names.get(s, "")

    msg = ""
    if mode == "add":
        sym = resolve(arg)
        if not sym:
            msg = f"Could not find a stock for '{arg}'. Try the Yahoo symbol (e.g. SAP.DE) or the TradingView form (e.g. XETR:SAP)."
        elif sym in symbols:
            msg = f"{sym} is already on the page."
        else:
            symbols.append(sym)
            refresh([sym], fund, force=True)
            nm = fund["stocks"].get(sym, {}).get("name", "")
            names[sym] = nm
            msg = f"Added {nm or sym} ({sym}). It shows up on the page in about a minute."
        write_tickers(symbols, names)
    elif mode == "remove":
        sym = arg.strip().upper()
        match = [s for s in symbols if s.upper() == sym]
        if not match:
            msg = f"{arg} is not on the list, nothing removed."
        else:
            symbols.remove(match[0])
            fund["stocks"].pop(match[0], None)
            prices["prices"].pop(match[0], None)
            msg = f"Removed {names.get(match[0]) or match[0]} ({match[0]})."
        write_tickers(symbols, names)
    else:
        refresh(symbols, fund, force=(mode == "full"))

    # drop stocks no longer on the list
    fund["stocks"] = {k: v for k, v in fund["stocks"].items() if k in symbols}
    fund["updated"] = now_iso()
    fund["order"] = symbols

    # prices
    try:
        newp = fetch_prices(symbols, fund["stocks"]) if symbols else {}
        prices["prices"].update(newp)
        prices["updated"] = now_iso()
        prices["missing"] = [s for s in symbols if s not in newp]
    except Exception as e:
        prices["error"] = str(e)[:200]
        prices["error_at"] = now_iso()
    prices["prices"] = {k: v for k, v in prices["prices"].items() if k in symbols}

    save(FUND, fund)
    save(PRICES, prices)
    if msg:
        with open(ACTION_TXT, "w") as f:
            f.write(msg + "\n")
        print(msg)


if __name__ == "__main__":
    main()
