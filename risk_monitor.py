"""
Market Risk Monitor
===================
One refreshable panel that fuses everything we had scattered across separate
tools: VIX term structure, VVIX, MOVE, credit spreads, breadth, concentration
and cross-asset correlation.

Runs daily after the US close via GitHub Actions, writes docs/data.json,
which the dashboard in docs/index.html reads. No API keys anywhere.

Design:
  - every raw series is converted to its PERCENTILE over a trailing 3-year
    window, so a VIX of 22 and an OAS of 340bp are on the same footing
  - percentiles are oriented so that 100 always means "more dangerous"
  - the composite is a weighted mean of whatever survived the fetch;
    weights renormalise when a source fails, so one dead feed doesn't
    silently drag the score toward zero
  - regime is kept SEPARATE from the score. Score = stress level,
    regime = trend health. Regime multiplies, it does not add.

Run:
    python risk_monitor.py                 # full daily run
    python risk_monitor.py --no-breadth    # skip the 500-ticker download
    python risk_monitor.py --selftest      # offline, synthetic, no network
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import backtest as B
import guide as G
import lows as L
import plumbing as P
import thrusts as T
import validate as V

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(HERE, "docs", "data.json")
# Per-day history of every gauge. Kept out of data.json so the page opens
# fast; it is fetched only when a history panel is opened.
GAUGES_PATH = os.path.join(HERE, "docs", "gauges.json")
# Index prices back to 1950 for the low-finding section; also loaded only
# when that chart is scrolled to.
LOWS_PATH = os.path.join(HERE, "docs", "lows.json")

PCTL_WINDOW = 756        # ~3 years of sessions for percentile ranking
# Retention has to outlive the oldest turning point we test against, or the
# pivot report silently loses the cases that matter most. 1300 sessions was
# ~5.2 years, which quietly dropped Covid and both 2018 pivots off the end.
HISTORY_MAX = 4200
SP500_LIST = ("https://raw.githubusercontent.com/Ate329/top-us-stock-tickers"
              "/main/tickers/sp500.csv")
# Who was in the index, and when: one row per stint, maintained publicly.
MEMBERSHIP_URL = ("https://raw.githubusercontent.com/fja05680/sp500/master/"
                  "sp500_ticker_start_end.csv")
# Official GICS sector and industry for each current member.
GICS_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
BREADTH_START = "2016-01-01"
# Same company, new symbol -- Yahoo keeps the whole price record under the new
# one. Each pair was checked against the membership file (old symbol ends the
# day the new one starts), and is only applied where the file confirms it.
# Mergers that created a new company are deliberately NOT listed.
RENAMES = {
    "FB": "META", "ANTM": "ELV", "PKI": "RVTY", "FLT": "CPAY", "RE": "EG",
    "ABC": "COR", "WLTW": "WTW", "BLL": "BALL", "SYMC": "NLOK", "NLOK": "GEN",
    "HCP": "PEAK", "PEAK": "DOC", "COG": "CTRA", "CTL": "LUMN", "UTX": "RTX",
    "TMK": "GL", "JEC": "J", "CBS": "VIAC", "VIAC": "PARA", "PARA": "PSKY",
    "FISV": "FI", "FI": "FISV", "HRS": "LHX", "BBT": "TFC", "MMC": "MRSH",
}
# Yahoo serves ^VIX3M, ^VIX9D and ^MOVE erratically -- they were stale on most
# runs. CBOE publishes the volatility indices itself, daily and free, so it is
# tried as the authoritative source with Yahoo kept as the fallback.
CBOE = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{}_History.csv"
CBOE_SERIES = {"vix": "VIX", "vix3m": "VIX3M", "vix9d": "VIX9D", "vvix": "VVIX"}

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
FRED_SERIES = {
    "hy_oas": "BAMLH0A0HYM2",      # high yield spread
    "ccc_oas": "BAMLH0A3HYC",      # CCC and lower -- the junk end
    "bb_oas": "BAMLH0A1HYBB",      # BB -- the quality end of junk
    "nfci": "NFCI",                # Chicago Fed financial conditions, weekly
    "fed_assets": "WALCL",         # balance sheet, weekly
    "tga": "WTREGEN",              # Treasury General Account
    "rrp": "RRPONTSYD",            # overnight reverse repo
}

YAHOO_SERIES = {
    "vix9d": "^VIX9D", "vix": "^VIX", "vix3m": "^VIX3M", "vvix": "^VVIX",
    "move": "^MOVE", "spy": "SPY", "rsp": "RSP", "tlt": "TLT",
    "xlu": "XLU", "xlp": "XLP",
    # cross-asset risk appetite: dollar, two funding currencies, gold, broad market
    "uup": "UUP", "fxy": "FXY", "fxf": "FXF", "gld": "GLD", "iwv": "IWV",
}


# ---------------------------------------------------------------------------
# Fetch
# ---------------------------------------------------------------------------

def _yahoo(tickers: list[str], start: str = "2015-01-01", with_volume: bool = False):
    import yfinance as yf
    df = yf.download(tickers, start=start, progress=False,
                     auto_adjust=False, threads=True)
    close = df["Close"] if "Close" in df else df
    close = close if isinstance(close, pd.DataFrame) else close.to_frame()
    if not with_volume:
        return close
    # Volume comes with the same download, so the thrust gauges that count
    # money rather than stocks cost nothing extra to fetch.
    vol = df["Volume"] if "Volume" in df else None
    if isinstance(vol, pd.Series):
        vol = vol.to_frame()
    return close, vol


def fetch_cboe(errors: list) -> dict[str, pd.Series]:
    """Volatility indices straight from CBOE. A miss is not fatal -- Yahoo covers it."""
    out = {}
    for key, sym in CBOE_SERIES.items():
        try:
            with urllib.request.urlopen(CBOE.format(sym), timeout=30) as r:
                df = pd.read_csv(io.StringIO(r.read().decode()))
            df.columns = [c.strip().upper() for c in df.columns]
            # VIX/VIX3M/VIX9D publish OPEN/HIGH/LOW/CLOSE; VVIX publishes a
            # single value column named after the index. Assuming CLOSE existed
            # raised StopIteration and silently dropped VVIX to Yahoo.
            dc = next((c for c in df.columns if "DATE" in c), df.columns[0])
            cc = next((c for c in df.columns if "CLOSE" in c), None)
            if cc is None:
                nums = [c for c in df.columns
                        if c != dc and pd.to_numeric(df[c], errors="coerce").notna().sum()
                        > len(df) * 0.5]
                if not nums:
                    raise ValueError(f"no numeric column in {list(df.columns)}")
                cc = nums[-1]
            ser = pd.Series(pd.to_numeric(df[cc], errors="coerce").values,
                            index=pd.to_datetime(df[dc], errors="coerce"))
            ser = ser[ser.index.notna()].dropna().sort_index()
            if len(ser) > 200:
                out[key] = ser
        except Exception as exc:
            errors.append(f"cboe {sym} unavailable ({type(exc).__name__})")
    return out


def fetch_market(errors: list) -> dict[str, pd.Series]:
    out = {}
    try:
        px = _yahoo(list(YAHOO_SERIES.values()))
        for key, tic in YAHOO_SERIES.items():
            if tic in px.columns and px[tic].notna().sum() > 100:
                out[key] = px[tic].dropna()
            else:
                errors.append(f"empty series: {tic}")
    except Exception as exc:
        errors.append(f"yahoo failed: {exc}")

    # Take whichever source is fresher, per series.
    for key, ser in fetch_cboe(errors).items():
        cur = out.get(key)
        if cur is None or ser.index[-1] > cur.index[-1]:
            out[key] = ser

    # MOVE has no free daily source, so it was permanently stale. Realised
    # volatility of long Treasuries fills the same slot in the panel: it is not
    # MOVE, but it measures rates volatility and it is never stale.
    mv, tlt = out.get("move"), out.get("tlt")
    fresh = max((v.index[-1] for v in out.values()), default=None)
    if tlt is not None and fresh is not None and (
            mv is None or (fresh - mv.index[-1]).days > 6):
        out["move"] = (tlt.pct_change().rolling(21).std()
                       * np.sqrt(252) * 100).dropna()
        out["_move_is_proxy"] = True
        errors.append("MOVE stale -- substituted 21d realised volatility of "
                      "long Treasuries")
    return out


def fetch_long(errors: list) -> tuple[dict, dict]:
    """Index closes and volumes back to 1950, for the low-finding conditions."""
    try:
        close, vol = _yahoo(list(L.LONG_TICKERS.values()), start=L.LONG_START,
                            with_volume=True)
    except Exception as exc:
        errors.append(f"long index history failed: {type(exc).__name__}")
        return {}, {}
    px, vv = {}, {}
    for key, tic in L.LONG_TICKERS.items():
        if tic in close.columns and close[tic].notna().sum() > 300:
            px[key] = close[tic].dropna()
            if vol is not None and tic in vol.columns:
                vv[key] = vol[tic].reindex(px[key].index)
        else:
            errors.append(f"long history: {tic} empty")
    return px, vv


FRED_API = ("https://api.stlouisfed.org/fred/series/observations"
            "?series_id={}&api_key={}&file_type=json")


def _fred(series_id: str, errors: list) -> pd.Series | None:
    """FRED's official API when a free key is set (GitHub secret FRED_API_KEY);
    otherwise the public chart download, which FRED may refuse from cloud servers."""
    key = os.environ.get("FRED_API_KEY", "").strip()
    try:
        if key:
            with urllib.request.urlopen(FRED_API.format(series_id, key), timeout=30) as r:
                obs = json.loads(r.read().decode())["observations"]
            s = pd.Series(pd.to_numeric([o["value"] for o in obs], errors="coerce"),
                          index=pd.to_datetime([o["date"] for o in obs]))
            return s.dropna()
        with urllib.request.urlopen(FRED.format(series_id), timeout=30) as r:
            raw = r.read().decode()
        df = pd.read_csv(io.StringIO(raw))
        df.columns = ["date", "value"]
        s = pd.Series(pd.to_numeric(df["value"], errors="coerce").values,
                      index=pd.to_datetime(df["date"]))
        return s.dropna()
    except Exception as exc:
        msg = str(exc).replace(key, "***") if key else str(exc)   # never print the key
        errors.append(f"fred {series_id} failed ({'API' if key else 'public download'}): {msg}")
        return None


def fetch_fred(errors: list) -> dict[str, pd.Series]:
    """Every FRED series in one place. A miss drops that gauge, nothing more."""
    return {k: v for k, v in
            ((k, _fred(sid, errors)) for k, sid in FRED_SERIES.items())
            if v is not None}


# ---------------------------------------------------------------------------
# Breadth universe: who was actually in the index, on which day
# ---------------------------------------------------------------------------
#
# The old version took TODAY's member list and pretended it had always been
# the index. Two biases followed. Companies that later dropped out -- mostly
# losers -- vanished from the past, and companies that were added -- mostly
# because they had been rising -- were counted during the run-up before they
# joined. Both make past breadth look healthier than it was, so today looked
# worse by comparison.
#
# Now every stock only counts on the days it was really a member, using a
# public membership history. What cannot be fixed for free: companies that
# were taken over or went bankrupt are no longer served by Yahoo, so they are
# missing on the days they were members. The page reports how much of the
# index that leaves out.

def _ysym(sym: str) -> str:
    """Index-list spelling (BRK.B, BRK/B) to Yahoo spelling (BRK-B)."""
    return str(sym).strip().upper().replace(".", "-").replace("/", "-")


def resolve_membership(rows: pd.DataFrame, current: list[str] | None,
                       renames: dict = RENAMES) -> pd.DataFrame:
    """
    Turn the membership file into Yahoo-symbol intervals.

    rows: ticker, start_date, end_date (end blank = still a member).
    A rename is only applied where the file itself shows the old symbol ending
    the same day the new one starts, so a wrong entry in RENAMES is inert.
    `current` (today's list, Yahoo spelling) overrides the file at its end,
    because the file is updated less often than the index changes.
    """
    r = rows.copy()
    r["ticker"] = r["ticker"].astype(str).str.strip().str.upper()
    r["start"] = pd.to_datetime(r["start_date"], errors="coerce")
    r["end"] = pd.to_datetime(r["end_date"], errors="coerce")
    r = r.dropna(subset=["start"])
    starts = {(t, s) for t, s in zip(r["ticker"], r["start"])}

    def final(tic, end):
        # follow a chain of renames forward in time: SYMC -> NLOK -> GEN
        seen = 0
        while pd.notna(end) and tic in renames and seen < 10:
            nxt = renames[tic]
            if (nxt, end) not in starts:
                break
            row = r[(r["ticker"] == nxt) & (r["start"] == end)].iloc[0]
            tic, end = nxt, row["end"]
            seen += 1
        return tic

    r["symbol"] = [_ysym(final(t, e)) for t, e in zip(r["ticker"], r["end"])]
    out = r[["symbol", "start", "end"]].reset_index(drop=True)

    if current:
        file_last = max(out["start"].max(), out["end"].max())
        cur = set(current)
        live = set(out.loc[out["end"].isna(), "symbol"])
        # added since the file was last updated
        for s in sorted(cur - live):
            out.loc[len(out)] = [s, file_last, pd.NaT]
        # removed since the file was last updated
        gone = out["end"].isna() & ~out["symbol"].isin(cur)
        out.loc[gone, "end"] = file_last
    return out


def membership_mask(intervals: pd.DataFrame, index: pd.DatetimeIndex,
                    columns) -> pd.DataFrame:
    """True where that stock was in the index on that day."""
    mask = pd.DataFrame(False, index=index, columns=list(columns))
    for sym, start, end in intervals.itertuples(index=False):
        if sym not in mask.columns:
            continue
        on = index >= start
        if pd.notna(end):
            on &= index < end
        mask.loc[on, sym] = True
    return mask


def compute_breadth(px: pd.DataFrame, mask: pd.DataFrame | None = None,
                    errors: list | None = None,
                    vol: pd.DataFrame | None = None) -> dict[str, pd.Series]:
    """
    Every breadth series from member prices. Moving averages and 52-week
    highs use each stock's full price record (prices before it joined are
    real prices); only the COUNTING is limited to days it was a member.
    """
    errors = errors if errors is not None else []
    if mask is None:
        mask = pd.DataFrame(True, index=px.index, columns=px.columns)
    mask = mask.reindex(index=px.index, columns=px.columns, fill_value=False)
    live = mask & px.notna()

    # A batch pull can end on a partial row -- a handful of names printed,
    # the rest still empty. Every breadth measure then divides by that
    # handful and returns nonsense (0% above the 20-day, exactly zero net
    # new highs) which looks like a market event rather than a gap in the
    # data. Drop any date without broad coverage before computing anything.
    cov = live.sum(axis=1)
    keep = cov >= max(100, int(cov[cov > 0].median() * 0.8))
    dropped = int((~keep).sum())
    if not keep.any():
        raise RuntimeError("no dates with sufficient constituent coverage")
    if dropped:
        errors.append(f"breadth: skipped {dropped} thinly-covered date(s), "
                      f"latest good {keep[keep].index[-1].date()}")

    ret = px.pct_change(fill_method=None)
    ma20 = px.rolling(20).mean()
    hi = px.rolling(252).max()
    lo = px.rolling(252).min()

    adv = ((ret > 0) & live).sum(axis=1)
    dec = ((ret < 0) & live).sum(axis=1)
    valid20 = live & ma20.notna()
    above20 = ((px > ma20) & valid20).sum(axis=1) / valid20.sum(axis=1).replace(0, np.nan) * 100
    hi52 = ((px >= hi) & live & hi.notna()).sum(axis=1)
    lo52 = ((px <= lo) & live & lo.notna()).sum(axis=1)

    # share of members closing at a 20-day high (the 20-day-highs thrust)
    hi20 = px.rolling(20).max()
    v20 = live & hi20.notna()
    pct_hi20 = ((px >= hi20) & v20).sum(axis=1) / v20.sum(axis=1).replace(0, np.nan) * 100

    adv, dec, above20, hi52, lo52, pct_hi20 = (
        s[keep] for s in (adv, dec, above20, hi52, lo52, pct_hi20))
    out = {
        "nhnl_line": (hi52 - lo52).cumsum().dropna(),
        "ad_line": (adv - dec).cumsum().dropna(),
        "pct_above_20": above20.dropna(),
        "nh_nl": (hi52 - lo52).dropna(),
        "adv_ratio": (adv / (adv + dec).replace(0, np.nan)).dropna(),
        # raw counts, for the thrusts that sum them over several days
        "adv": adv.astype(float), "dec": dec.astype(float),
        "pct_hi20": pct_hi20.dropna(),
    }
    if vol is not None:
        # Shares traded in members that closed up, and down, each day.
        v = vol.reindex(index=px.index, columns=px.columns).where(live).fillna(0)
        up_vol = (v * (ret > 0)).sum(axis=1)[keep]
        dn_vol = (v * (ret < 0)).sum(axis=1)[keep]
        okv = (up_vol + dn_vol) > 0
        if okv.mean() > 0.8:
            out["up_vol"], out["dn_vol"] = up_vol[okv], dn_vol[okv]
        else:
            errors.append("breadth: volume missing on most days, volume thrusts skipped")
    return out


def universe_coverage(px: pd.DataFrame, mask: pd.DataFrame) -> dict:
    """How much of the real index we actually have prices for, by date."""
    # The mask must span every member, including the ones Yahoo returned
    # nothing for -- those missing names are exactly what this measures.
    mask = mask.reindex(index=px.index, fill_value=False)
    members = mask.sum(axis=1)
    have = (mask & px.reindex(columns=mask.columns).notna()).sum(axis=1)
    share = (have / members.replace(0, np.nan)).dropna()
    if share.empty:
        return {}
    yearly = share.groupby(share.index.year).mean()
    return {
        "avg": round(float(share.mean()) * 100, 1),
        "worst": round(float(share.min()) * 100, 1),
        "worst_date": str(share.idxmin().date()),
        "today": round(float(share.iloc[-1]) * 100, 1),
        "by_year": {int(y): round(float(v) * 100, 1) for y, v in yearly.items()},
    }


def sector_breadth(px: pd.DataFrame, mask: pd.DataFrame, sector_of: dict,
                   sub_of: dict | None = None, spy: pd.Series | None = None,
                   min_group: int = 4) -> dict:
    """
    Today's breadth split by sector, so a weak total can be traced to the
    groups doing the damage. Equal-weighted throughout -- each company is one
    vote, exactly as in the totals above it.
    """
    sub_of = sub_of or {}
    last = px.index[-1]
    today = mask.reindex(index=px.index, columns=px.columns,
                         fill_value=False).loc[last] & px.loc[last].notna()
    names = [s for s in px.columns if today.get(s, False)]
    if not names:
        return {}
    p = px[names]
    ma20, ma200 = p.rolling(20).mean(), p.rolling(200).mean()
    hi, lo = p.rolling(252).max(), p.rolling(252).min()
    a20_now = p.iloc[-1] > ma20.iloc[-1]
    a20_then = p.iloc[-22] > ma20.iloc[-22] if len(p) > 22 else a20_now
    a200 = p.iloc[-1] > ma200.iloc[-1]
    r63 = p.iloc[-1] / p.iloc[-64] - 1 if len(p) > 64 else p.iloc[-1] * np.nan
    nh20 = (p >= hi).iloc[-20:].any()
    nl20 = (p <= lo).iloc[-20:].any()
    spy63 = None
    if spy is not None and len(spy.dropna()) > 64:
        s = spy.dropna()
        spy63 = float(s.iloc[-1] / s.iloc[-64] - 1)

    weak_total = int((~a20_now).sum())

    def row(label, members):
        members = [m for m in members if m in p.columns]
        n = len(members)
        if n == 0:
            return None
        med = r63[members].median()
        weak = int((~a20_now[members]).sum())
        return {
            "name": label, "n": n,
            "above20": round(float(a20_now[members].mean()) * 100),
            "above20_month_ago": round(float(a20_then[members].mean()) * 100),
            "above200": round(float(a200[members].mean()) * 100),
            "median_3m": None if pd.isna(med) else round(float(med) * 100, 1),
            "vs_index_3m": (None if pd.isna(med) or spy63 is None
                            else round((float(med) - spy63) * 100, 1)),
            "new_highs_20d": int(nh20[members].sum()),
            "new_lows_20d": int(nl20[members].sum()),
            "share_of_weak": (round(weak / weak_total * 100) if weak_total else 0),
            "share_of_index": round(n / len(names) * 100),
        }

    groups: dict[str, list] = {}
    for s in names:
        groups.setdefault(sector_of.get(s) or "Unclassified", []).append(s)
    sectors = [x for x in (row(k, v) for k, v in groups.items()) if x]
    sectors.sort(key=lambda x: x["above20"])

    subs: dict[str, list] = {}
    for s in names:
        if sub_of.get(s):
            subs.setdefault(sub_of[s], []).append(s)
    industries = [x for x in (row(k, v) for k, v in subs.items()
                              if len(v) >= min_group) if x]
    for x in industries:
        members = subs[x["name"]]
        x["sector"] = max(set(sector_of.get(m) for m in members),
                          key=lambda k: sum(sector_of.get(m) == k for m in members))
    industries.sort(key=lambda x: (x["above20"], x["median_3m"] or 0))

    return {
        "as_of": str(last.date()),
        "total": row("All members", names),
        "index_3m": None if spy63 is None else round(spy63 * 100, 1),
        "sectors": sectors,
        "weakest_groups": industries[:8],
        "strongest_groups": sorted(industries, key=lambda x: (-x["above20"],
                                   -(x["median_3m"] or 0)))[:5],
    }


def fetch_sectors(fallback: dict, errors: list) -> tuple[dict, dict, str]:
    """
    Official GICS sectors and industry groups from the Wikipedia member table.
    If that page cannot be read, fall back to the coarser labels that come
    with the daily member list -- coarser, and a few are odd, but never empty.
    """
    try:
        req = urllib.request.Request(GICS_URL, headers={
            "User-Agent": "risk-monitor/1.0 (GitHub Actions; daily breadth)"})
        with urllib.request.urlopen(req, timeout=30) as r:
            html = r.read().decode("utf-8", "replace")
        t = pd.read_html(io.StringIO(html), attrs={"id": "constituents"})[0]
        t.columns = [str(c).strip() for c in t.columns]
        sym = t["Symbol"].map(_ysym)
        sector = dict(zip(sym, t["GICS Sector"].astype(str).str.strip()))
        sub = dict(zip(sym, t["GICS Sub-Industry"].astype(str).str.strip()))
        if len(sector) < 400:
            raise RuntimeError(f"only {len(sector)} rows")
        # members the table has not caught up with keep the fallback label
        for s, v in fallback.items():
            sector.setdefault(s, v)
        return sector, sub, "GICS"
    except Exception as exc:
        # display-only detail, so this goes to the notes, not the red banner
        errors.append(f"sectors: GICS source unavailable, used the member "
                      f"list's own labels ({type(exc).__name__})")
        return dict(fallback), {}, "member list labels"


def fetch_breadth(errors: list, spy: pd.Series | None = None
                  ) -> tuple[dict[str, pd.Series], dict]:
    """
    Breadth built directly from S&P 500 members -- no paid ADD/S5TW feed.
    Returns the breadth series plus a detail block for the page (sector
    split, and how complete the historical universe is).
    """
    try:
        with urllib.request.urlopen(SP500_LIST, timeout=30) as r:
            lst = pd.read_csv(io.StringIO(r.read().decode()))
        lst = lst.dropna(subset=["symbol"])
        lst["y"] = lst["symbol"].map(_ysym)
        current = [s for s in lst["y"] if s.replace("-", "").isalpha()][:510]
        fallback_sector = dict(zip(lst["y"], lst.get("industry", pd.Series(
            index=lst.index, dtype=object)).fillna("Unclassified")))
    except Exception as exc:
        errors.append(f"breadth failed: member list ({exc})")
        return {}, {}

    intervals, survivorship_fixed = None, False
    try:
        with urllib.request.urlopen(MEMBERSHIP_URL, timeout=30) as r:
            rows = pd.read_csv(io.StringIO(r.read().decode()))
        intervals = resolve_membership(rows, current)
        intervals = intervals[intervals["end"].isna()
                              | (intervals["end"] > pd.Timestamp(BREADTH_START))]
        survivorship_fixed = True
    except Exception as exc:
        errors.append(f"membership history unavailable -- breadth uses today's "
                      f"members for the whole record ({type(exc).__name__})")

    try:
        universe = sorted(set(current) | (set(intervals["symbol"])
                                          if intervals is not None else set()))
        px, vol = _yahoo(universe, start=BREADTH_START, with_volume=True)
        px = px.dropna(how="all", axis=1)
        if px.shape[1] < 100:
            raise RuntimeError(f"only {px.shape[1]} constituents returned")
        if intervals is not None:
            # built over everything requested, not just what Yahoo returned,
            # so the coverage figure can see the members that are missing
            mask = membership_mask(intervals, px.index, universe)
        else:
            mask = pd.DataFrame(px.columns.isin(current)[None, :].repeat(len(px), 0),
                                index=px.index, columns=px.columns)
        br = compute_breadth(px, mask, errors, vol=vol)
    except Exception as exc:
        errors.append(f"breadth failed: {exc}")
        return {}, {}

    detail = {"survivorship_fixed": survivorship_fixed,
              "symbols_downloaded": int(px.shape[1]),
              "symbols_requested": len(universe)}
    if survivorship_fixed:
        detail["coverage"] = universe_coverage(px, mask)
    try:
        sector_of, sub_of, source = fetch_sectors(fallback_sector, errors)
        sec = sector_breadth(px, mask, sector_of, sub_of, spy)
        if sec:
            sec["classification"] = source
            detail["sectors"] = sec
    except Exception as exc:
        errors.append(f"sector breadth failed: {exc}")
    return br, detail


# ---------------------------------------------------------------------------
# Indicator construction
# ---------------------------------------------------------------------------

def pctl(series: pd.Series, window: int = PCTL_WINDOW) -> float:
    """Rank of the latest value within the trailing window, 0-100."""
    s = series.dropna().iloc[-window:]
    if len(s) < 60:
        return float("nan")
    v = s.iloc[-1]
    # Midrank: the average of the strict and inclusive ranks. Matters for the
    # count gauges, which are mostly zero -- an inclusive rank would score a
    # perfectly healthy zero at the 90th percentile of danger. This also
    # matches pandas' rolling rank, so today's dot sits on the same scale as
    # the history curve behind it.
    return round(float(((s < v).mean() + (s <= v).mean()) / 2 * 100), 1)


def _spec(out, key, label, series, weight, invert=False, fmt="{:.2f}",
          note="", check="", scale=None, max_lag=4, family="Other"):
    """
    `scale=(lo, hi)` reads the gauge on a fixed absolute scale rather than a
    percentile. Percentiles are wrong for two shapes: a mostly-zero count
    (where any non-zero value ranks near the top) and a trending series
    (where the newest value ranks near the top by construction). Both produce
    an alarming number from an unremarkable reading.
    """
    if series is None:
        return
    ser = series.dropna()
    if ser.empty:
        return
    out.append({"id": key, "label": label, "series": ser, "weight": weight,
                "invert": invert, "fmt": fmt, "note": note, "check": check,
                "scale": scale, "max_lag": max_lag, "family": family})


def _near_high(spy: pd.Series, lookback: int = 63, tol: float = 0.01) -> pd.Series:
    """True on days the index sat within tol of its own recent high."""
    return spy >= spy.rolling(lookback).max() * (1 - tol)


def indicator_specs(m: dict, fr: dict, br: dict) -> list[dict]:
    """
    Single source of truth for what a gauge IS. Both the daily reading and the
    historical backfill consume this, so the number on the page and the number
    in the history curve can never be computed two different ways.

    Every gauge carries a `check`: what to compare it against on the chart.
    A number with no stated comparison is decoration.
    """
    m = {k: v for k, v in (m or {}).items()
         if not k.startswith("_") or k == "_move_is_proxy"}
    if fr is None:                        # every FRED series failed
        fr = {}
    elif isinstance(fr, pd.Series):       # tolerate the old single-series call
        fr = {"hy_oas": fr}
    out: list[dict] = []
    g, f = m.get, fr.get
    spy = g("spy")

    # ---- volatility -------------------------------------------------------
    if g("vix") is not None and g("vix3m") is not None:
        _spec(out, "ts_vix_vix3m", "VIX / VIX3M term structure",
              (m["vix"] / m["vix3m"]), 12, fmt="{:.3f}", scale=(0.85, 1.10),
              note="above 1.00 = backwardation, the classic risk-off trigger",
              check="Crossing 1.00 while the index is still near its highs is the "
                    "meaningful case. Above 1.00 during an active selloff is normal "
                    "and usually marks the panic, not the start of one.", family="Volatility")
    if g("vix9d") is not None and g("vix") is not None:
        _spec(out, "ts_vix9d_vix", "VIX9D / VIX near-term stress",
              (m["vix9d"] / m["vix"]), 8, fmt="{:.3f}", scale=(0.85, 1.15),
              check="Rising while price is flat means a dated event is being priced "
                    "-- look for what is on the calendar rather than on the chart.", family="Volatility")
    _spec(out, "vix", "VIX level", g("vix"), 8,
          check="Direction against price is what counts. VIX rising while the index "
                "also rises is rare and is worth stopping on.", family="Volatility")
    _spec(out, "vvix", "VVIX (vol of vol)", g("vvix"), 8, fmt="{:.1f}",
          note="rises when people start paying up for tail protection",
          check="Rising VVIX with a flat VIX means someone is buying protection "
                "before any move shows in price. This leads more often than VIX does.", family="Volatility")
    if g("vvix") is not None and g("vix") is not None:
        _spec(out, "vvix_vix", "VVIX / VIX", (m["vvix"] / m["vix"]), 6, fmt="{:.2f}",
              check="High ratio with a low VIX = complacent spot, expensive tails. "
                    "Protection is cheapest to own exactly here.", family="Volatility")
    if g("vix") is not None:
        _spec(out, "vol_floor", "Volatility floor, 126d change",
              m["vix"].rolling(63).min().diff(126), 6, fmt="{:+.1f}",
              note="the calmest VIX of the last quarter, versus six months ago",
              check="A rising floor while the index makes highs is the classic "
                    "late-cycle tell: the market is no longer able to get as "
                    "quiet as it used to, even as price goes up.", family="Volatility")
    _spec(out, "move",
          "Rates volatility (Treasury realised)" if m.get("_move_is_proxy")
          else "MOVE (rates volatility)", g("move"), 8, fmt="{:.1f}",
          check="If this leads VIX higher, the shock is coming from bonds or policy "
                "rather than from equities -- a different playbook.", family="Volatility")

    # ---- credit -----------------------------------------------------------
    if f("hy_oas") is not None:
        _spec(out, "hy_oas", "High yield OAS", fr["hy_oas"], 12, fmt="{:.2f}",
              max_lag=6,
              note="credit is usually early to price real trouble",
              check="The level matters less than the direction. Check it every time "
                    "the index prints a new high.", family="Credit")
        _spec(out, "hy_oas_chg", "HY OAS, 20-day change", fr["hy_oas"].diff(20), 8,
              fmt="{:+.2f}", max_lag=6, scale=(-0.60, 0.60),
              check="Positive while the index makes new highs is the single most "
                    "reliable non-confirmation in this whole panel. Read on an "
                    "absolute scale so that no change reads neutral -- ranked "
                    "against its own history, a flat reading scored 60 purely "
                    "because spreads have mostly been tightening.", family="Credit")
    if f("ccc_oas") is not None and f("bb_oas") is not None:
        _spec(out, "quality_spread", "Quality spread (CCC minus BB)",
              (fr["ccc_oas"] - fr["bb_oas"]), 8, fmt="{:.2f}",
              # FRED truncated these series to three years in April 2026, so a
              # percentile here is ranked against a window that cannot see 2022
              # -- every drift wider reads as a record. Anchored instead:
              # ~3-5 is normal, 8+ is genuinely wide, 15+ is crisis.
              scale=(2.0, 14.0), max_lag=6,
              note="the junk end versus the decent end of high yield",
              check="Widening while equities hold up means risk appetite is leaving "
                    "from the bottom. The weakest borrowers crack first, and this "
                    "gap opens before the index-level spread does.", family="Credit")

    # ---- financial conditions and liquidity -------------------------------
    if f("nfci") is not None:
        _spec(out, "nfci", "Financial conditions (NFCI)", fr["nfci"], 6, fmt="{:+.2f}",
              max_lag=14,
              note="above zero = tighter than average",
              check="Tightening while the index is at highs is a warning. Loosening "
                    "during a selloff usually marks the end of it. Weekly, so treat "
                    "it as background rather than a trigger.", family="Liquidity")
    if all(f(k) is not None for k in ("fed_assets", "tga", "rrp")):
        # Forward-fill only as far as the slowest component actually reports.
        # Filling to today would stamp weekly data with today's date, making
        # this gauge look the freshest on the page and every other feed look
        # stale against it.
        last = min(fr[k].index[-1] for k in ("fed_assets", "tga", "rrp"))
        idx = pd.date_range(fr["fed_assets"].index[0], last, freq="D")
        # Everything in billions before subtracting. FRED sends the balance
        # sheet and the Treasury account in millions and reverse repo in
        # billions; dividing the last two by 1000 (as this used to) shrank them
        # to near nothing, so the gauge only tracked the size of the balance
        # sheet and missed every swing in the Treasury account.
        parts = [P.to_billions(fr[k]).reindex(idx).ffill()
                 for k in ("fed_assets", "tga", "rrp")]
        netliq = (parts[0] - parts[1] - parts[2]).dropna()
        _spec(out, "net_liquidity", "Fed net liquidity, 63d change",
              netliq.pct_change(63) * 100, 4, invert=True, fmt="{:+.1f}%",
              max_lag=12,
              note="reserves less the Treasury account less reverse repo",
              check="Falling while the index makes highs means the advance is running "
                    "on positioning rather than on new money. Short history and "
                    "contested -- treat as supporting evidence, never as a trigger.", family="Liquidity")
    # Funding plumbing (plumbing.py). Weight 0: shown and charted, never scored.
    P.add_specs(out, fr, _spec)

    # ---- structure --------------------------------------------------------
    if spy is not None and g("rsp") is not None:
        _spec(out, "concentration", "Cap-weight vs equal-weight, 63d",
              (m["spy"] / m["rsp"]).pct_change(63) * 100, 8, fmt="{:+.1f}%",
              note="rising = the index is being carried by fewer names",
              check="Compare directly with the index. Both rising together means the "
                    "gain is narrowing into a handful of names.", family="Structure")
    if spy is not None and g("tlt") is not None:
        _spec(out, "corr_spy_tlt", "Stock/bond correlation, 63d",
              m["spy"].pct_change().rolling(63).corr(m["tlt"].pct_change()), 6,
              fmt="{:+.2f}", scale=(-1.0, 1.0), note="above zero means bonds stop cushioning equities",
              check="Check this before you need the hedge, not after. It says nothing "
                    "about whether a drawdown is coming, only what it will cost you.", family="Structure")
    # Risk-on versus risk-off across assets: broad equities and gold against the
    # dollar and the two classic funding currencies. Equity-internal breadth
    # cannot see a flight into the dollar or the yen, so this is the one gauge
    # here looking outside the stock market. Deliberately built as a simple
    # ratio of two equal-weighted baskets -- no tuned weights, no chosen
    # smoothing window beyond the 63d change every other structural gauge uses.
    riskon = [g(k) for k in ("iwv", "gld") if g(k) is not None]
    riskoff = [g(k) for k in ("uup", "fxy", "fxf") if g(k) is not None]
    if len(riskon) >= 1 and len(riskoff) >= 2:
        def basket(parts):
            norm = [p / p.dropna().iloc[0] for p in parts]
            df = pd.concat(norm, axis=1).dropna()
            return df.mean(axis=1)
        ratio = (basket(riskon) / basket(riskoff)).dropna()
        _spec(out, "risk_appetite", "Cross-asset risk appetite, 63d",
              ratio.pct_change(63) * 100, 6, invert=True, fmt="{:+.1f}%",
              family="Structure", scale=(-12, 12),
              note="equities and gold versus dollar, yen and Swiss franc",
              check="Falling means money is moving to the dollar and funding "
                    "currencies while equities may still look fine -- the one "
                    "measure here that can see outside the stock market. "
                    "Unproven: judge it on the turning-point section, not on "
                    "the reasoning.")

    if spy is not None and g("xlu") is not None and g("xlp") is not None:
        defens = ((m["xlu"] / m["xlu"].iloc[0] + m["xlp"] / m["xlp"].iloc[0]) / 2)
        _spec(out, "defensive_rotation", "Defensives vs index, 63d",
              (defens / (m["spy"] / m["spy"].iloc[0])).pct_change(63) * 100, 4,
              fmt="{:+.1f}%", scale=(-10, 10), note="utilities and staples relative to the index",
              check="Rising while the index makes highs means money is moving to "
                    "safety inside the rally. Confirms more often than it leads.", family="Structure")

    # ---- breadth ----------------------------------------------------------
    if br:
        ad = br["ad_line"]
        adz = (ad - ad.rolling(63).mean()) / ad.rolling(63).std()
        _spec(out, "breadth_ad_z", "Advance/decline line, 63d z-score", adz, 5,
              invert=True, fmt="{:+.2f}", scale=(-2.5, 2.5),
              note="level of breadth momentum, not a divergence measure",
              check="Read this as breadth strength only. For non-confirmation use "
                    "the A/D confirmation gap above, which compares it against "
                    "price -- this gauge does not know where price is.", family="Breadth")
        # The proper divergence construct: rank the A/D line and the index over
        # the SAME window and subtract. Shared trend cancels, so what remains is
        # non-confirmation itself rather than the level of breadth. This is what
        # "the A/D line failed to confirm the high" actually means, and unlike
        # the z-score it cannot be satisfied by a strong tape.
        if spy is not None:
            adr = ad.rolling(252).rank(pct=True) * 100
            pxr = spy.reindex(ad.index).ffill().rolling(252).rank(pct=True) * 100
            _spec(out, "ad_confirmation", "A/D confirmation gap, 252d", (adr - pxr),
                  12, invert=True, fmt="{:+.0f}", scale=(-40, 40), family="Divergence",
                  note="A/D line's rank minus the index's rank, same window",
                  check="Negative means the index is higher in its own range than "
                        "participation is in its own -- the textbook non-confirmation. "
                        "Around zero means breadth is keeping up. Positive means "
                        "participation is running ahead of price, which is healthy.")

        # A cumulative NH-NL line z-scored over a year. Cumulative because a
        # running total has memory -- the daily net count is mostly noise, and
        # the line is what people actually mean by "the NH-NL line". Kept as a
        # LEVEL gauge, not a divergence one: in the record it identifies bear
        # regimes, and it turns down at tops late or not at all.
        if "nhnl_line" in br:
            nl = br["nhnl_line"]
            nlz = (nl - nl.rolling(252).mean()) / nl.rolling(252).std()
            _spec(out, "nhnl_cum_z", "Cumulative NH-NL line, 252d z-score", nlz,
                  10, invert=True, fmt="{:+.2f}", scale=(-2.5, 2.5), family="Breadth",
                  note="running total of net new highs, ranked against its own year",
                  check="Below zero has marked bear regimes -- 2001-03, 2008-09, "
                        "2015-16, 2022. Treat it as a filter on whether dips are "
                        "worth buying, not as a warning before a top: it turned "
                        "down well after the 2000 and 2007 highs.")

        _spec(out, "pct_above_20", "% of S&P 500 above 20-day average",
              br["pct_above_20"], 8, invert=True, fmt="{:.0f}%", scale=(0, 100),
              check="Short-horizon. Under 15% is washout territory -- check whether "
                    "price has actually broken structure or merely dipped.", family="Breadth")
        _spec(out, "nh_nl", "New 52w highs minus new lows", br["nh_nl"], 6,
              invert=True, fmt="{:+.0f}", scale=(-150, 150),
              check="Negative while the index is at a new high is the textbook "
                    "non-confirmation. It was present at 1972, 2000, 2007 and 2021.", family="Breadth")

        # ---- the divergence constructs: price and internals disagreeing ----
        # A day only counts once the other series actually has data. Before
        # that the count is missing, not zero: a missing comparison is not a
        # calm one. (FRED cut the credit spreads to three years in April 2026,
        # and counting those empty years as zero filled nine years of this
        # gauge's history -- and the score's -- with invented calm.)
        def _count(cond, known, window=63):
            return cond.astype(float).where(known).rolling(window).sum()

        if spy is not None:
            hi = _near_high(spy)
            a = adz.reindex(hi.index).ffill()
            _spec(out, "breadth_divergence", "Breadth non-confirmation, 63d count",
                  _count(hi & (a < 0), a.notna()), 10, fmt="{:.0f}",
                  scale=(0, 25),
                  note="days near a high with breadth already negative",
                  check="This IS the price comparison, counted for you. A rising "
                        "count is the November 2021 pattern: index still making "
                        "highs, participation already gone. Zero is healthy.", family="Divergence")
            if f("hy_oas") is not None:
                oc = fr["hy_oas"].diff(20).reindex(hi.index).ffill()
                _spec(out, "credit_divergence", "Credit non-confirmation, 63d count",
                      _count(hi & (oc > 0), oc.notna()), 10, fmt="{:.0f}",
                      scale=(0, 25),
                      note="days near a high with credit spreads widening",
                      check="Counts the days equities made highs while credit "
                            "disagreed. Spread data here only starts in late 2023, "
                            "so its own record is short. A count climbing off zero "
                            "is the thing to watch; a count falling in a selloff "
                            "means nothing -- it can only add days near a high.",
                      family="Divergence")
    return out


def build_indicators(m: dict, oas, br: dict) -> list[dict]:
    """Today's reading for each gauge, with a freshness stamp."""
    specs = indicator_specs(m, oas, br)
    if not specs:
        return []
    # Freshness is judged against the scored gauges. A display-only gauge
    # (plumbing, typed in by hand or monthly) must never make the score's
    # own feeds look stale -- or look current when they are not.
    scored = [sp for sp in specs if sp["weight"] > 0] or specs
    newest = max(sp["series"].index[-1] for sp in scored)

    out = []
    for sp in specs:
        s = sp["series"]
        clipped = False
        if sp.get("scale"):
            lo, hi = sp["scale"]
            v0 = float(s.iloc[-1])
            # A gauge sitting on its floor or ceiling has stopped conveying
            # anything: 0.77 and 0.85 both read zero. Worth showing, because a
            # bar pinned left looks identical to a bar that is merely calm.
            clipped = v0 <= lo or v0 >= hi
            p = float(np.clip((v0 - lo) / (hi - lo), 0, 1) * 100)
        else:
            p = pctl(s)
        if p != p:
            continue
        as_of = s.index[-1]
        val = float(s.iloc[-1])
        # A pinned 0% / 100% breadth print alongside a calm VIX is a data
        # artifact, not a market state. Drop it rather than let it dominate.
        if sp["id"] == "pct_above_20" and val in (0.0, 100.0):
            continue
        out.append({
            "id": sp["id"], "label": sp["label"],
            "value": round(float(s.iloc[-1]), 4),
            "display": sp["fmt"].format(float(s.iloc[-1])),
            "percentile": round(100 - p, 1) if sp["invert"] else round(p, 1),
            "weight": sp["weight"], "note": sp["note"],
            "check": sp["check"], "family": sp["family"],
            # weight 0 = on the page and charted, but not in the stress score
            "scored": bool(sp["weight"] > 0),
            # plain-language reading guide, kept in guide.py
            **{k: v for k, v in G.GUIDE.get(sp["id"], {}).items()},
            "as_of": str(as_of.date()),
            "basis": ("absolute scale" if sp.get("scale")
                      else f"ranked vs {min(len(s), PCTL_WINDOW)} sessions"),
            "inverted": bool(sp["invert"]), "clipped": bool(clipped),
            "scale_lo": None if not sp.get("scale") else sp["scale"][0],
            "scale_hi": None if not sp.get("scale") else sp["scale"][1],
            "thin_history": bool(not sp.get("scale")
                                 and len(s) < PCTL_WINDOW),
            # a feed that has quietly stopped updating still returns a number;
            # this is what stops that number being read as current
            # Staleness is judged against each gauge's OWN update cadence.
            # A weekly series is not stale at six days -- it is weekly. A flat
            # daily rule flagged NFCI and net liquidity every single run, and
            # a warning that fires every day gets ignored on the day it counts.
            "stale": bool((newest - as_of).days > sp["max_lag"]),
            # A gauge that stopped updating a fortnight ago is not a reading,
            # it is a fossil. Keep showing it, but stop it voting.
            "excluded": bool((newest - as_of).days > 3 * sp["max_lag"]),
        })
    return out


def gauge_readings(specs: list[dict], window: int = PCTL_WINDOW) -> dict[str, pd.Series]:
    """
    Every gauge's 0-100 reading for every past day -- the same oriented
    number its bar shows, where 100 always means "more concerning".
    Each day is ranked only against the days before it, so no reading
    knows the future. The score history, the topping history and the
    what-happened-next tables all read from here, so they cannot drift
    apart.
    """
    out = {}
    for sp in specs:
        s = sp["series"].dropna()
        if len(s) < window // 4:
            continue
        if sp.get("scale"):
            lo, hi = sp["scale"]
            r = ((s - lo) / (hi - lo)).clip(0, 1) * 100
        else:
            r = s.rolling(window, min_periods=120).rank(pct=True) * 100
        out[sp["id"]] = (100 - r) if sp["invert"] else r
    return out


def historical_scores(m: dict, oas, br: dict,
                      window: int = PCTL_WINDOW) -> list[dict]:
    """
    Recompute the composite for every day in the past, using only the
    information available on that day: each gauge is ranked inside its own
    trailing window as it stood then. No lookahead.
    """
    specs = indicator_specs(m, oas, br)
    if not specs:
        return []

    ranks = gauge_readings(specs, window)
    weights = {sp["id"]: sp["weight"] for sp in specs
               if sp["id"] in ranks and sp["weight"] > 0}
    if not ranks:
        return []

    ranks = {k: v for k, v in ranks.items() if k in weights}
    ranks = {k: v for k, v in ranks.items()
             if k not in ("breadth_divergence", "credit_divergence",
                          "ad_confirmation")}
    weights = {k: v for k, v in weights.items() if k in ranks}
    R = pd.DataFrame(ranks)
    # Score only on real trading days. One gauge (net liquidity) is built on a
    # calendar index, and its weekend rows were producing scores computed from
    # a single input -- which is what turned the history curve into noise.
    if m.get("spy") is not None:
        R = R.reindex(m["spy"].index.intersection(R.index))
    R = R.dropna(how="all")

    W = pd.Series(weights)
    present = R.notna()
    den = (present * W).sum(axis=1)
    # and never publish a score built on a thin slice of the panel
    den = den.where(den >= 0.6 * W.sum())
    num = (R.fillna(0) * W).sum(axis=1)
    score = (num / den).dropna()

    n_live = present.sum(axis=1).reindex(score.index)
    # the index price alongside, so the chart can show it on hover
    px = (m["spy"].reindex(score.index) if m.get("spy") is not None
          else pd.Series(np.nan, index=score.index))
    return [{"date": str(d.date()), "score": round(float(v), 1),
             "n": int(n_live.loc[d]),
             **({} if px.loc[d] != px.loc[d] else {"spy": round(float(px.loc[d]), 2)})}
            for d, v in score.items()]


# Which family each gauge belongs to. Stress gauges measure the surface and
# peak at LOWS. Internal gauges measure whether price and its own internals
# agree, and are the only things that can move before a top.
SURFACE_IDS = ("vix", "vvix", "move", "hy_oas", "hy_oas_chg",
               "ts_vix_vix3m", "ts_vix9d_vix", "vvix_vix", "nfci")
INTERNAL_IDS = ("breadth_divergence", "credit_divergence", "ad_confirmation",
                "concentration",
                "quality_spread", "defensive_rotation", "vol_floor",
                "breadth_ad_z", "nh_nl", "net_liquidity")


def _topping(surface: pd.Series, internals: pd.DataFrame,
             smooth: int = 21) -> pd.Series:
    """
    Topping risk = deteriorating internals WHILE the surface is calm.

    It has to be a product, not a sum. A top is not a stressed market; it is a
    quiet market whose internals have already turned. Averaging everything into
    one number cannot express that -- the calm majority outvotes the few gauges
    trying to say something, so the composite reads mid-range at every top in
    the record. That is a property of the mean, not of the data.

    Internals are the mean of the top THREE of the family. The max, or the top
    two, swaps membership almost daily and the result jitters across the whole
    range; the plain mean washes out a genuine minority divergence, which is
    exactly the November 2021 case where breadth broke months before credit.

    Then smoothed. A top is a process that unfolds over weeks -- day-to-day
    movement in this number is noise by construction, and an unsmoothed line
    is both unreadable and untradeable.
    """
    top3 = internals.apply(
        lambda r: np.nan if r.dropna().empty
        else float(np.mean(sorted(r.dropna())[-3:])), axis=1)
    calm = ((70.0 - surface) / 50.0).clip(0.0, 1.0)
    raw = top3 * calm
    return raw.ewm(span=smooth, adjust=False).mean().rename("top_risk")


def composite_score(indicators: list[dict]) -> float:
    """
    Weighted mean of percentiles, renormalised over surviving inputs.

    Divergence gauges are deliberately EXCLUDED. They measure price and
    internals disagreeing, which is a topping phenomenon -- in an actual
    selloff price and breadth are both beaten down, so there is no divergence
    and these gauges go quiet exactly when stress peaks. Leaving them in the
    stress composite muted it during crises. They now drive the topping score
    only, so each number measures one thing.
    """
    ok = [i for i in indicators
          if i["percentile"] == i["percentile"] and not i.get("excluded")
          and i.get("family") != "Divergence" and i["weight"] > 0]
    if not ok:
        return float("nan")
    w = sum(i["weight"] for i in ok)
    return round(sum(i["percentile"] * i["weight"] for i in ok) / w, 1)


# ---------------------------------------------------------------------------
# Regime and signals -- kept separate from the score on purpose
# ---------------------------------------------------------------------------

def trend_table(spy: pd.Series | None) -> list[dict]:
    """
    Price against several horizons rather than one. 'Above trend' is
    meaningless without saying which trend -- a market can sit above its
    200-day and below its 9-day at the same time, and usually does during
    an ordinary pullback.
    """
    if spy is None or len(spy) < 210:
        return []
    last = float(spy.iloc[-1])
    out = []
    for span, kind in ((9, "ema"), (21, "ema"), (50, "sma"), (200, "sma")):
        ref = (spy.ewm(span=span, adjust=False).mean() if kind == "ema"
               else spy.rolling(span).mean())
        r = float(ref.iloc[-1])
        out.append({"span": span, "kind": kind, "above": bool(last > r),
                    "dist_pct": round((last / r - 1) * 100, 2)})
    return out


# Where the index sits against its own year. The divergence gauges were
# written around "while the index makes new highs", which left a market
# that stalls a percent or two under its high -- for weeks -- unnamed. These
# states name it. Thresholds are the conventional round numbers (5 / 10 / 20
# percent off the high, a week and a month without a new one); they were not
# tuned against the record and must not be.
STATE_LABELS = {
    "at_high":    "AT HIGHS",
    "pause":      "PAUSING NEAR HIGHS",
    "range_high": "RANGE-BOUND NEAR HIGHS",
    "pullback":   "PULLBACK",
    "correction": "CORRECTION",
    "deep":       "DRAWDOWN 20%+",
}
STATE_SAY = {
    "at_high":    "printing new one-year highs within the last week",
    "pause":      "within 5% of the one-year high, a new high within the last month",
    "range_high": "within 5% of the one-year high, but no new high for a month or more",
    "pullback":   "5–10% below the one-year high",
    "correction": "10–20% below the one-year high",
    "deep":       "more than 20% below the one-year high",
}


def price_state_frame(spy: pd.Series | None, lookback: int = 252) -> pd.DataFrame:
    """Daily price-state record: distance from high, days since it, range position."""
    if spy is None or len(spy.dropna()) < lookback + 5:
        return pd.DataFrame()
    s = spy.dropna().astype(float)
    hi = s.rolling(lookback).max()
    lo = s.rolling(lookback).min()
    dist = (s / hi - 1) * 100
    pos = np.arange(len(s), dtype=float)
    last_hi = pd.Series(np.where(s >= hi, pos, np.nan), index=s.index).ffill()
    days = pd.Series(pos, index=s.index) - last_hi
    rng_pos = (s - lo) / (hi - lo).replace(0, np.nan) * 100
    band42 = (s.rolling(42).max() / s.rolling(42).min() - 1) * 100
    state = pd.Series(np.select(
        [dist <= -20, dist <= -10, dist <= -5, days <= 5, days < 21],
        ["deep", "correction", "pullback", "at_high", "pause"],
        default="range_high"), index=s.index)
    state[hi.isna()] = None
    return pd.DataFrame({"dist": dist, "days": days, "range_pos": rng_pos,
                         "band42": band42, "state": state}).dropna(subset=["state", "days"])


def price_state_now(spy: pd.Series | None) -> dict:
    f = price_state_frame(spy)
    if f.empty:
        return {}
    r = f.iloc[-1]
    key = r["state"]
    out = {
        "state": key, "label": STATE_LABELS[key], "say": STATE_SAY[key],
        "pct_from_high": round(float(r["dist"]), 2),
        "days_since_high": int(r["days"]),
        "range_position": round(float(r["range_pos"]), 0),
        "band_42d": round(float(r["band42"]), 1),
    }
    out["history"] = B.state_history(f["state"], spy, key, STATE_LABELS)
    return out


def topping_now(indicators: list[dict]) -> dict:
    """Today's topping risk, plus which internals are driving it."""
    live = {i["id"]: i for i in indicators if not i.get("excluded")}
    surf = [live[k] for k in SURFACE_IDS if k in live]
    inte = [live[k] for k in INTERNAL_IDS if k in live]
    if not surf or len(inte) < 2:
        return {"score": None}
    sw = sum(i["weight"] for i in surf)
    surface = sum(i["percentile"] * i["weight"] for i in surf) / sw
    ranked = sorted(inte, key=lambda i: -i["percentile"])
    top3 = float(np.mean([r["percentile"] for r in ranked[:3]]))
    calm = float(np.clip((70.0 - surface) / 50.0, 0.0, 1.0))
    return {
        "score_raw": round(top3 * calm, 1),
        "surface": round(surface, 1),
        "internals": round(top3, 1),
        "calm_factor": round(calm, 2),
        "drivers": [{"label": r["label"], "percentile": r["percentile"]}
                    for r in ranked[:3]],
    }


def topping_series(m: dict, fr, br: dict, window: int = PCTL_WINDOW) -> list[dict]:
    """The same construct, recomputed for every past session."""
    specs = indicator_specs(m, fr, br)
    ranks = gauge_readings(specs, window)
    weights = {sp["id"]: sp["weight"] for sp in specs if sp["id"] in ranks}
    if not ranks:
        return []
    R_ = pd.DataFrame(ranks)
    if m.get("spy") is not None:
        R_ = R_.reindex(m["spy"].index.intersection(R_.index))
    sc = [c for c in SURFACE_IDS if c in R_]
    ic = [c for c in INTERNAL_IDS if c in R_]
    if not sc or len(ic) < 2:
        return []
    W_ = pd.Series({c: weights[c] for c in sc})
    surface = (R_[sc].fillna(0) * W_).sum(axis=1) / (R_[sc].notna() * W_).sum(axis=1)
    t = _topping(surface, R_[ic]).dropna()
    return [{"date": str(d.date()), "top": round(float(v), 1)} for d, v in t.items()]


def zweig_thrusts(br: dict, spy: pd.Series | None = None) -> list[dict]:
    """
    Every Zweig Breadth Thrust in the record, not just today's yes/no.

    Zweig's definition: the 10-day exponential average of
    advances / (advances + declines) travels from below 0.40 to above 0.615
    within ten trading days. It is meant to mark the start of a major advance
    -- a sudden, total shift from selling to buying.

    Two honest departures from the original. Zweig used NYSE all-issues; this
    uses the S&P 500, which is a narrower and higher-quality universe, so the
    thresholds are not calibrated to it and it will fire somewhat differently.
    And the signal is genuinely rare -- roughly a dozen or so instances in
    decades of NYSE history -- so "not fired" is its normal state and carries
    no information at all.
    """
    if not br or "adv_ratio" not in br:
        return []
    ar = br["adv_ratio"].ewm(span=10, adjust=False).mean().dropna()
    if len(ar) < 30:
        return []
    vals, idx = ar.to_numpy(), ar.index
    out: list[dict] = []
    for i in range(10, len(vals)):
        if vals[i] <= 0.615:
            continue
        window = vals[max(0, i - 10):i]
        if not (window < 0.40).any():
            continue
        # one event per episode, not one per day above the trigger
        if out and (idx[i] - pd.Timestamp(out[-1]["date"])).days < 90:
            continue
        row = {"date": str(idx[i].date()), "ratio": round(float(vals[i]), 3)}
        if spy is not None:
            fwd = spy.reindex(spy.index.union([idx[i]])).ffill()
            try:
                p0 = float(fwd.asof(idx[i]))
                p6 = float(fwd.asof(idx[i] + pd.Timedelta(days=182)))
                if p0 and p6 == p6:
                    row["fwd_6m_pct"] = round((p6 / p0 - 1) * 100, 1)
            except Exception:
                pass
        out.append(row)
    return out


def classify_regime(spy: pd.Series | None, br: dict) -> dict:
    trend_up = ad_ok = True
    if spy is not None and len(spy) > 200:
        trend_up = bool(spy.iloc[-1] > spy.rolling(200).mean().iloc[-1])
    if br:
        ad = br["ad_line"]
        z = ((ad - ad.rolling(63).mean()) / ad.rolling(63).std()).dropna()
        ad_ok = bool(z.iloc[-1] > -0.5) if len(z) else True

    if trend_up and ad_ok:
        name = "BULL"
        desc = "above the 200-day and participation is broad"
    elif trend_up and not ad_ok:
        name = "DETERIORATING"
        desc = "above the 200-day, but participation is narrowing"
    elif not trend_up and ad_ok:
        name = "CORRECTION"
        desc = "below the 200-day, breadth not confirming damage"
    else:
        name = "BEAR"
        desc = "below the 200-day and participation is broken"
    return {"name": name, "description": desc,
            "trend_up": trend_up, "breadth_ok": ad_ok,
            "horizon": "200-day"}


def build_signals(m: dict, br: dict) -> list[dict]:
    sig, spy = [], m.get("spy")

    if m.get("vix") is not None and m.get("vix3m") is not None:
        ts = (m["vix"] / m["vix3m"]).dropna()
        if len(ts) > 25:
            back = bool((ts.iloc[-20:] > 1.0).any())
            sig.append({"id": "ts_swing_low", "label": "Volatility term structure reset",
                        "fired": bool(back and ts.iloc[-1] < 0.95),
                        "meaning": "panic priced in and now unwinding — historically a buy window"})
            sig.append({"id": "ts_swing_high", "label": "Term structure inverted",
                        "fired": bool(ts.iloc[-1] > 1.0),
                        "meaning": "near-term risk priced above 3-month — risk-off trigger"})

    if br:
        pa = br["pct_above_20"]
        sig.append({"id": "washout_buy", "label": "Breadth washout",
                    "fired": bool(pa.iloc[-10:].min() < 15 and pa.iloc[-1] > pa.iloc[-4]),
                    "meaning": "selling exhausted, breadth turning up off the floor"})
        ar = br["adv_ratio"].ewm(span=10, adjust=False).mean()
        if len(ar) > 12:
            sig.append({"id": "zweig_thrust", "label": "Breadth thrust",
                        "fired": bool(ar.iloc[-11:-1].min() < 0.40 and ar.iloc[-1] > 0.615),
                        "meaning": "rare, powerful buying surge — strongly bullish"})

    if all(k in m for k in ("vvix", "spy")) and br:
        v = m["vvix"]
        vz = ((v - v.rolling(252).mean()) / v.rolling(252).std()).dropna()
        near_high = bool(spy.iloc[-1] >= spy.rolling(63).max().iloc[-1] * 0.98)
        corr_up = False
        if m.get("tlt") is not None:
            c = m["spy"].pct_change().rolling(63).corr(m["tlt"].pct_change()).dropna()
            corr_up = bool(len(c) > 25 and c.iloc[-1] > 0 and c.iloc[-1] > c.iloc[-21])
        sig.append({"id": "major_top", "label": "Major top cluster",
                    "fired": bool(len(vz) and vz.iloc[-1] > 1.5 and near_high and corr_up),
                    "meaning": "tail hedging bid, bonds no longer cushioning, price at highs"})
    return sig


# ---------------------------------------------------------------------------

def code_fingerprint() -> str:
    """
    Short hash of the code that produced this run. Pasting a file into GitHub
    and forgetting to trigger the workflow -- or updating one file and not its
    pair -- produces a page that looks current and is not. This makes that
    visible instead of leaving it to be inferred from behaviour.
    """
    h = hashlib.sha256()
    for fn in ("risk_monitor.py", "validate.py", "backtest.py", "thrusts.py", "lows.py",
               "plumbing.py"):
        try:
            with open(os.path.join(HERE, fn), "rb") as f:
                h.update(f.read())
        except OSError:
            h.update(b"<missing>")
    return h.hexdigest()[:8]


def prev_payload() -> dict | None:
    try:
        with open(DATA_PATH, encoding="utf-8") as f:
            p = json.load(f)
        return None if p.get("demo") else p
    except Exception:
        return None


def load_history() -> list:
    """
    Previous readings, unless the file still holds the shipped sample. That
    sample carries 180 fabricated points; inheriting them would have drawn a
    curve of invented history under a real reading.
    """
    try:
        with open(DATA_PATH, encoding="utf-8") as f:
            prev = json.load(f)
        if prev.get("demo"):
            return []
        return prev.get("history", [])
    except Exception:
        return []


def assemble(m, oas, br, errors, backfill: bool = False,
             breadth_detail: dict | None = None,
             long: tuple | None = None) -> dict:
    notes: list = []
    ind = build_indicators(m, oas, br)
    score = composite_score(ind)
    regime = classify_regime(m.get("spy"), br)
    sigs = build_signals(m, br)

    # The coverage gate firing is the system working, not a feed failing.
    # Leaving it in `errors` painted a red banner over a routine, correct
    # outcome -- and a warning that cries wolf daily gets ignored when it
    # matters.
    routine = [e for e in errors if e.startswith("breadth: skipped")]
    for e in routine:
        errors.remove(e)
        notes.append(e.replace("breadth: skipped", "breadth data lagged by"))
    for e in [e for e in errors if e.startswith(("sectors:", "plumbing:"))]:
        errors.remove(e)
        notes.append(e)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    hist = load_history()

    # The history is ALWAYS recomputed from source rather than accumulated.
    # Accumulating meant any bad entry -- notably the fabricated points in the
    # shipped sample file -- stayed in the curve forever, and nothing in the
    # stored record showed it was fake. Recomputing is cheap, deterministic,
    # and self-healing: a wrong past reading can only survive one run.
    computed = historical_scores(m, oas, br)
    if computed:
        hist = computed
        notes.append(f"score history rebuilt from {len(computed)} sessions")
    elif backfill:
        notes.append("history rebuild produced nothing -- kept stored readings")

    hist = [h for h in hist if h.get("date") != today]
    hist.append({"date": today, "score": score, "regime": regime["name"],
                 **({"spy": round(float(m["spy"].iloc[-1]), 2)}
                    if m.get("spy") is not None else {})})

    spy = m.get("spy")
    payload = {
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "build": code_fingerprint(),
        "score": score,
        "band": ("CALM" if score < 35 else "ELEVATED" if score < 60
                 else "STRESSED" if score < 80 else "ACUTE"),
        "regime": regime,
        "trend": trend_table(m.get("spy")),
        "indicators": sorted(ind, key=lambda i: -i["percentile"]),
        "signals": sigs,
        "spx_proxy": None if spy is None else {
            "last": round(float(spy.iloc[-1]), 2),
            "pct_from_high": round(float(spy.iloc[-1] / spy.cummax().iloc[-1] - 1) * 100, 2),
        },
        "history": hist[-HISTORY_MAX:],
        "notes": notes,
        "errors": errors,
    }
    payload["thrusts"] = zweig_thrusts(br, m.get("spy"))
    # funding plumbing: traffic lights and one sentence, display only
    try:
        payload["plumbing"] = P.verdict(ind, oas if isinstance(oas, dict) else None)
    except Exception as exc:
        notes.append(f"plumbing: summary failed ({type(exc).__name__}: {exc})")
    payload["topping"] = topping_now(ind)
    payload["top_history"] = topping_series(m, oas, br)[-HISTORY_MAX:]
    # publish the smoothed value, so the headline number and the chart line
    # are the same series rather than two things that nearly agree
    if payload["top_history"] and payload["topping"].get("score_raw") is not None:
        payload["topping"]["score"] = payload["top_history"][-1]["top"]
    _t = [x["top"] for x in payload["top_history"]
          if isinstance(x.get("top"), (int, float))]
    if _t and payload["topping"].get("score") is not None:
        payload["topping"]["percentile"] = round(
            float(np.mean([v <= payload["topping"]["score"] for v in _t]) * 100), 1)
    # ---- where price sits, and what happened next ----------------------
    payload["price_state"] = price_state_now(spy)
    specs = indicator_specs(m, oas, br)
    today = {i["id"]: i["percentile"] for i in ind}
    summaries, detail = B.gauge_history(specs, gauge_readings(specs), spy, today)
    for i in payload["indicators"]:
        if i["id"] in summaries:
            i["history"] = summaries[i["id"]]
    # ---- breadth thrusts: every published one, and how many fired together
    try:
        payload["thrust_panel"] = T.thrust_report(br, spy)
    except Exception as exc:
        errors.append(f"thrusts failed: {type(exc).__name__}: {exc}")
    if detail and br:
        try:
            detail["thrusts"] = T.chart_series(br, detail["dates"])
        except Exception as exc:
            errors.append(f"thrust charts failed: {type(exc).__name__}")
    # ---- finding lows: price patterns on the indexes since 1950 ---------
    if long and long[0]:
        try:
            lows, chart = L.report(*long)
            if lows:
                payload["lows"] = lows
                chart["updated"] = payload["updated"]
                payload["_lows"] = chart          # written to lows.json
                payload["lows_file"] = "lows.json"
        except Exception as exc:
            errors.append(f"lows failed: {type(exc).__name__}: {exc}")
    if detail:
        detail["updated"] = payload["updated"]
        detail["build"] = payload["build"]
        payload["_gauges"] = detail          # written to gauges.json, not data.json
        payload["gauge_file"] = "gauges.json"

    # sector split and universe completeness -- display only, never scored
    if breadth_detail:
        payload["breadth_universe"] = {k: v for k, v in breadth_detail.items()
                                       if k != "sectors"}
        if breadth_detail.get("sectors"):
            payload["sectors"] = breadth_detail["sectors"]

    payload["quality"] = V.quality_report(payload, prev_payload())
    payload["events"] = V.event_report(payload["history"])
    payload["pivots"] = V.pivot_report(payload["history"],
                                       top_history=payload["top_history"])
    _h = [x["score"] for x in payload["history"]
          if isinstance(x.get("score"), (int, float))]
    payload["score_percentile"] = (
        round(float(np.mean([v <= payload["score"] for v in _h]) * 100), 1)
        if _h else None)
    return payload


def write(payload: dict) -> None:
    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    detail = payload.pop("_gauges", None)
    lows_chart = payload.pop("_lows", None)
    if lows_chart:
        with open(LOWS_PATH, "w", encoding="utf-8") as f:
            json.dump(lows_chart, f, ensure_ascii=False, separators=(",", ":"))
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1, default=str)
    if detail:
        # compact on purpose: this file is ~20x the size of the daily numbers
        with open(GAUGES_PATH, "w", encoding="utf-8") as f:
            json.dump(detail, f, ensure_ascii=False, separators=(",", ":"),
                      default=str)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--no-breadth", action="store_true")
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--backfill", action="store_true",
                   help="recompute the whole score history from scratch")
    a = p.parse_args()

    if a.selftest:
        from selftest import run_selftest
        return run_selftest()

    errors: list = []
    m = fetch_market(errors)
    oas = fetch_fred(errors)
    oas.update(P.fetch(_fred, errors))
    br, bdetail = ({}, {}) if a.no_breadth else fetch_breadth(errors, m.get("spy"))
    long = fetch_long(errors)

    if not m:
        print("no market data at all — aborting", file=sys.stderr)
        return 1

    payload = assemble(m, oas, br, errors, backfill=a.backfill,
                       breadth_detail=bdetail, long=long)
    write(payload)

    print(f"score {payload['score']}  band {payload['band']}  "
          f"regime {payload['regime']['name']}")
    ps = payload.get("price_state") or {}
    if ps:
        print(f"price {ps['label']}  {ps['pct_from_high']:+.1f}% from high, "
              f"{ps['days_since_high']} sessions since it")
    for i in payload["indicators"]:
        print(f"  {i['id']:<16} {i['display']:>9}   pctl {i['percentile']:>5}")
    for s in payload["signals"]:
        if s["fired"]:
            print(f"  SIGNAL: {s['label']}")
    lw = payload.get("lows") or {}
    if lw:
        print(f"lows: panic {lw['panic_share']}%  recovery {lw['recovery_share']}%  "
              f"setup {'YES' if lw['setup_now'] else 'no'}  "
              f"({len(lw['setups'])} past setups since {lw['since']})")
    tp = payload.get("thrust_panel") or {}
    if tp:
        print(f"thrusts: {tp['confluence']['count']} of {tp['confluence']['of']} "
              f"fired in the last {tp['window']} sessions")
        for it in tp["items"]:
            print(f"  {it['id']:<15} {it['display'] or '-':>7}  "
                  f"{len(it['events'])} events, last {it['last_fired']}")
    for e in errors:
        print(f"  ! {e}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
