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

SEC_HEADERS = {"User-Agent": "Private research value-robot contact-removed",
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
    old = {}
    for l in open(TICKERS).read().splitlines():
        code, _, comment = l.partition("#")
        if code.strip() and "|" in comment:
            old[code.strip()] = " |" + comment.split("|", 1)[1].rstrip()
    lines = [l for l in open(TICKERS).read().splitlines() if l.startswith("#")]
    for s in symbols:
        nm = names.get(s, "")
        lines.append((f"{s:<10}# {nm}" if nm else f"{s:<10}#") + old.get(s, ""))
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
YF_FIELDS = {  # our name: (statement, [Yahoo row names in order of preference])
    "revenue": ("inc", ["Total Revenue", "Operating Revenue"]),
    "op_income": ("inc", ["Operating Income", "EBIT"]),
    "net_income": ("inc", ["Net Income Common Stockholders", "Net Income"]),
    "pretax": ("inc", ["Pretax Income"]),
    "tax": ("inc", ["Tax Provision"]),
    "ebitda": ("inc", ["EBITDA", "Normalized EBITDA"]),
    "shares": ("inc", ["Diluted Average Shares"]),
    "ocf": ("cf", ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"]),
    "capex": ("cf", ["Capital Expenditure", "Purchase Of PPE"]),
    "sbc": ("cf", ["Stock Based Compensation"]),
    "da": ("cf", ["Depreciation And Amortization", "Depreciation Amortization Depletion"]),
    "equity": ("bs", ["Stockholders Equity", "Common Stock Equity"]),
    "invested_capital": ("bs", ["Invested Capital"]),
    "goodwill": ("bs", ["Goodwill And Other Intangible Assets", "Goodwill"]),
    "debt": ("bs", ["Total Debt"]),
    "cash": ("bs", ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"]),
    "shares_bs": ("bs", ["Ordinary Shares Number", "Share Issued"]),
}


def fetch_yahoo(sym):
    t = yf.Ticker(sym)
    info = retry(lambda: t.info) or {}
    if not info or (info.get("quoteType") is None and info.get("longName") is None):
        raise RuntimeError("no data from Yahoo")
    st = {"cf": retry(lambda: t.cashflow), "inc": retry(lambda: t.income_stmt), "bs": retry(lambda: t.balance_sheet)}
    if st["inc"] is not None and not st["inc"].empty and "Reconciled Depreciation" in st["inc"].index:
        pass
    cols = sorted({c for df in st.values() if df is not None and not df.empty for c in df.columns})
    years = []
    for c in cols:
        y = {"end": str(c.date()), "src": "Yahoo"}
        for k, (where, names) in YF_FIELDS.items():
            df = st[where]
            y[k] = row(df, names, c) if (df is not None and not df.empty and c in df.columns) else None
        if y["da"] is None and st["inc"] is not None and not st["inc"].empty and c in st["inc"].columns:
            y["da"] = row(st["inc"], ["Reconciled Depreciation"], c)
        if y["capex"] is not None:
            y["capex"] = -abs(y["capex"])
        if y["shares"] is None:
            y["shares"] = y["shares_bs"]
        if any(v is not None for k, v in y.items() if k not in ("end", "src")):
            years.append(y)

    quarters = yahoo_quarters(t)

    px_ccy = info.get("currency") or ""
    fin_ccy = info.get("financialCurrency") or px_ccy
    px_ccy_norm, px_factor = SUBUNIT.get(px_ccy, (px_ccy, 1.0))
    fx = 1.0
    if fin_ccy and px_ccy_norm and fin_ccy != px_ccy_norm:
        fx = fx_rate(fin_ccy, px_ccy_norm)
    last = years[-1] if years else {}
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
        "balance": {"asof": last.get("end"), "debt": last.get("debt"), "cash": last.get("cash"),
                    "equity": last.get("equity"), "shares": last.get("shares_bs")},
        "quarters": quarters,
        # Yahoo's own "latest quarter vs same quarter a year earlier", used when quarterly figures are missing
        "q_growth": {"revenue": num(info.get("revenueGrowth")), "earnings": num(info.get("earningsQuarterlyGrowth"))},
    }


YQ_FIELDS = {"revenue": ["Total Revenue", "Operating Revenue"],
             "net_income": ["Net Income Common Stockholders", "Net Income"],
             "shares": ["Diluted Average Shares", "Basic Average Shares"]}


def yahoo_quarters(t):
    """Quarterly (or half-yearly, for companies that only report twice a year) figures from Yahoo.
    Only needed for growth ratios, so no currency conversion."""
    try:
        q = retry(lambda: t.quarterly_income_stmt)
    except Exception:
        return []
    if q is None or q.empty:
        return []
    out = []
    for c in sorted(q.columns):
        r = {"end": str(c.date()), "src": "Yahoo"}
        for k, names in YQ_FIELDS.items():
            r[k] = row(q, names, c)
        if r["revenue"] is not None or r["net_income"] is not None:
            out.append(r)
    return out[-12:]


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


# ---------------------------------------------------------------- SEC filings (US-listed companies)
_sec_map = None
_sec_fail = None

SEC_FLOW = {  # our name: XBRL tags, first that has data wins per year
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "RevenuesNetOfInterestExpense"],
    "op_income": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"],
    "pretax": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
               "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
    "tax": ["IncomeTaxExpenseBenefit"],
    "ocf": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "da": ["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet", "DepreciationAndAmortization",
           "Depreciation"],
    "sbc": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
}
SEC_INSTANT = {
    "equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
}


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


def _sec_vals(gaap, tag, unit_pref):
    units = gaap.get(tag, {}).get("units", {})
    for u in unit_pref:
        if u in units:
            return units[u]
    return []


def sec_series(gaap, tags, flow=True, units=("USD",), pick="latest", agg="first"):
    """{fiscal-year end: value} from 10-K filings. pick='latest' uses the most recent filing
    (restated figures), 'first' the original one (needed for share counts, see split check)."""
    merged = {}
    for tag in tags:
        best = {}
        for v in _sec_vals(gaap, tag, units):
            if not str(v.get("form", "")).startswith("10-K") or v.get("fp") not in (None, "FY"):
                continue
            end = v.get("end")
            if flow:
                st = v.get("start")
                if not st:
                    continue
                days = (dt.date.fromisoformat(end) - dt.date.fromisoformat(st)).days
                if days < 350 or days > 380:
                    continue
            filed = v.get("filed", "")
            cur = best.get(end)
            if cur is None or (filed > cur[0] if pick == "latest" else filed < cur[0]):
                best[end] = (filed, v.get("val"))
        for end, (_, val) in best.items():
            if agg == "max" and val is not None and end in merged and merged[end] is not None:
                merged[end] = max(merged[end], val)  # revenue: the most complete figure (e.g. incl. insurance premiums)
            else:
                merged.setdefault(end, val)  # earlier tags in the list win
    return dict(sorted(merged.items())[-12:])


def _d(s):
    return dt.date.fromisoformat(s)


def sec_quarterly(gaap, tags, units=("USD",), flow=True):
    """{quarter end: value} for 3-month periods. 10-Qs only report three quarters a year,
    so the 4th is the 10-K full-year figure minus those three (per tag, so the pieces match).
    For share counts (flow=False) the full-year average stands in for the 4th quarter."""
    merged = {}
    for tag in tags:
        q, fy = {}, {}
        for v in _sec_vals(gaap, tag, units):
            form = str(v.get("form", ""))
            st, end = v.get("start"), v.get("end")
            if not (form.startswith("10-Q") or form.startswith("10-K")) or not st or not end or v.get("val") is None:
                continue
            days = (_d(end) - _d(st)).days
            tgt = q if 80 <= days <= 100 else fy if 350 <= days <= 380 else None
            if tgt is None:
                continue
            filed = v.get("filed", "")
            if end not in tgt or filed > tgt[end][0]:  # latest filing = restated figure
                tgt[end] = (filed, v["val"], st)
        for end, (_, val, st) in fy.items():
            if end in q:
                continue
            if not flow:
                q[end] = ("", val, st)
                continue
            inside = [x for e, x in q.items() if x[2] and _d(st) - dt.timedelta(days=10) <= _d(x[2]) and _d(e) < _d(end) - dt.timedelta(days=45)
                      and _d(e) > _d(st)]
            if len(inside) == 3:
                q[end] = ("", val - sum(x[1] for x in inside), None)
        for end, x in q.items():
            merged.setdefault(end, x[1])  # earlier tags in the list win
    return dict(sorted(merged.items())[-12:])


def fetch_sec(sym):
    cik = sec_cik(sym)
    if not cik:
        return None
    r = requests.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", headers=SEC_HEADERS, timeout=60)
    r.raise_for_status()
    gaap = r.json().get("facts", {}).get("us-gaap", {})
    out = {k: sec_series(gaap, tags, agg=("max" if k == "revenue" else "first")) for k, tags in SEC_FLOW.items()}
    out.update({k: sec_series(gaap, tags, flow=False) for k, tags in SEC_INSTANT.items()})
    out["shares"] = sec_series(gaap, ["WeightedAverageNumberOfDilutedSharesOutstanding"], units=("shares",), pick="first")
    out["q"] = {"revenue": sec_quarterly(gaap, SEC_FLOW["revenue"]),
                "net_income": sec_quarterly(gaap, SEC_FLOW["net_income"]),
                "shares": sec_quarterly(gaap, ["WeightedAverageNumberOfDilutedSharesOutstanding"], units=("shares",), flow=False)}
    out["cik"] = cik
    return out


def merge_quarters(yahoo_q, secq):
    """Official SEC quarters first; Yahoo fills gaps and adds quarters the SEC data doesn't have yet."""
    rows = {}
    for k, ser in (secq or {}).items():
        for end, v in ser.items():
            rows.setdefault(end, {"end": end, "src": "SEC"})[k] = v
    for y in yahoo_q or []:
        near = next((e for e in rows if abs((_d(e) - _d(y["end"])).days) <= 20), None)
        if near:
            for k in YQ_FIELDS:
                if rows[near].get(k) is None and y.get(k) is not None:
                    rows[near][k] = y[k]
                    rows[near]["src"] = "SEC+Yahoo"
        else:
            rows[y["end"]] = dict(y)
    return [rows[e] for e in sorted(rows)][-12:]


def merge_years(yahoo_years, sec):
    """One yearly table: SEC (official) where it has a figure, Yahoo fills the gaps."""
    if not sec:
        return yahoo_years, None
    ends = sorted({e for k, ser in sec.items() if isinstance(ser, dict) for e in ser})
    ybyend = {y["end"]: y for y in yahoo_years}

    def near(end):
        for ye, y in ybyend.items():
            if abs((dt.date.fromisoformat(ye) - dt.date.fromisoformat(end)).days) <= 20:
                return ye
        return None
    rows = {}
    yda = {}  # SEC year end -> Yahoo depreciation for the same year
    for e in ends:
        r = {"end": e, "src": "SEC"}
        for k in list(SEC_FLOW) + list(SEC_INSTANT) + ["shares"]:
            v = sec.get(k, {}).get(e)
            r[k] = (-abs(v) if (k == "capex" and v is not None) else v)
        ye = near(e)
        if ye:
            y = ybyend.pop(ye)
            if y.get("da"):
                yda[e] = y["da"]
            for k, v in y.items():
                if k not in ("end", "src") and r.get(k) is None and v is not None:
                    r[k] = v
                    r["src"] = "SEC+Yahoo"
        rows[e] = r
    for ye, y in ybyend.items():  # Yahoo-only years
        rows[ye] = y
    # Depreciation: SEC tags sometimes cover only part of it (e.g. McDonald's). Where both sources
    # have a year, take the larger; if Yahoo is consistently larger, scale the SEC-only years too.
    ratios = []
    for e, r in rows.items():
        sv = sec.get("da", {}).get(e)
        yv = yda.get(e)
        if sv and yv:
            ratios.append(yv / sv)
            r["da"] = max(sv, yv)
    if ratios:
        ratios.sort()
        med = ratios[len(ratios) // 2]
        if med > 1.3:
            for e, r in rows.items():
                if e in sec.get("da", {}) and yda.get(e) is None and r.get("da"):
                    r["da"] = r["da"] * med
                    r["da_scaled"] = round(med, 2)
    years = [rows[k] for k in sorted(rows)]
    years = [y for y in years if y.get("revenue") is not None or y.get("net_income") is not None]
    # cross-check: latest year Yahoo revenue vs SEC revenue
    check = None
    for y in reversed(yahoo_years):
        e = near_sec = None
        for se in sec.get("revenue", {}):
            if abs((dt.date.fromisoformat(se) - dt.date.fromisoformat(y["end"])).days) <= 20:
                near_sec = se
        if near_sec and y.get("revenue"):
            check = {"end": y["end"], "yahoo": y["revenue"], "sec": sec["revenue"][near_sec]}
            break
    return years, check


def fetch_company(sym):
    d = fetch_yahoo(sym)
    d["sec"] = None
    if d["fin_currency"] == "USD" and "." not in sym:  # US-listed, reports in dollars -> files with the SEC
        try:
            sec = fetch_sec(sym)
            if sec:
                d["years"], d["check"] = merge_years(d["years"], sec)
                d["quarters"] = merge_quarters(d.get("quarters"), sec.get("q"))
                d["sec"] = {"cik": sec["cik"], "years": len(sec.get("revenue", {}))}
        except Exception as e:
            d["sec_error"] = str(e)[:200]
    for y in d["years"]:  # old field names, used by the previous page version
        y.setdefault("diluted_shares", y.get("shares"))
        y.setdefault("equity_bs", y.get("equity"))
    d["fetched"] = now_iso()
    return d


def fetch_price_history(symbols, fund):
    """Monthly closes for ~12 years (split-adjusted), for the 'own history' comparison."""
    out = {}
    try:
        data = retry(lambda: yf.download(symbols, period="12y", interval="1mo", group_by="ticker",
                                         progress=False, auto_adjust=False, threads=False))
    except Exception as e:
        print("price history failed:", e)
        return out
    for s in symbols:
        try:
            ser = (data[s]["Close"] if len(symbols) > 1 else data["Close"]).dropna()
            fac = (fund.get(s) or {}).get("px_factor", 1.0)
            out[s] = [[str(i.date()), round(float(v) * fac, 4)] for i, v in ser.items()]
        except Exception:
            continue
    return out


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
        if age_ok and not force and "quarters" in cur:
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
    names, types = {}, {}
    for line in open(TICKERS).read().splitlines():
        code, _, comment = line.partition("#")
        if code.strip():
            nm, _, opts = comment.partition("|")
            names[code.strip()] = nm.strip()
            m = re.search(r"type\s*=\s*(\w+)", opts)
            if m:
                types[code.strip()] = m.group(1).lower()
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
    if mode in ("full", "add") or any("px_hist" not in v for v in fund["stocks"].values()):
        hist = fetch_price_history(symbols, fund["stocks"])
        for k, v in hist.items():
            if k in fund["stocks"]:
                fund["stocks"][k]["px_hist"] = v

    # drop stocks no longer on the list
    fund["stocks"] = {k: v for k, v in fund["stocks"].items() if k in symbols}
    fund["updated"] = now_iso()
    fund["order"] = symbols
    fund["types"] = {k: v for k, v in types.items() if k in symbols}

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
