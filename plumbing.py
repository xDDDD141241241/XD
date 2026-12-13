"""
Funding plumbing: is there enough cash in the system, and is anyone
struggling to get dollars?

Six gauges, all shown in the Liquidity family on the page:

  reserve_cushion  bank reserves + reverse repo, as % of bank assets
  sofr_iorb        overnight repo rate minus the rate the Fed pays on reserves
  srf_usage        use of the Fed's standing repo facility (its backstop)
  swap_lines       dollars lent by the Fed to other central banks
  oat_bund         France minus Germany 10-year yield (monthly, OECD)
  eurusd_basis     3-month EUR/USD cross-currency basis -- typed in by hand,
                   because no free feed exists (inputs/manual.csv)

DISPLAY ONLY. Every gauge here carries weight 0, so none of them moves the
stress score, its history, topping risk or the track record. They were added
after the score was built and checked; letting them vote would rewrite the
score's past without any evidence they improve it. Each has a history panel,
so that question can be answered later from the record.

Plumbing gauges rarely move. Green most of the time is the expected state;
their value is that they light up BEFORE stress shows in stocks (2019 repo
spike, March 2020).

Feed problems here are reported as notes, never as score errors: a missing
swap-line number says nothing about whether the stress score is right.
"""

from __future__ import annotations

import io
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
MANUAL_PATH = os.path.join(HERE, "inputs", "manual.csv")

# Fetched with the monitor's own FRED reader (no API key).
FRED_SERIES = {
    "reserves": "WRESBAL",            # reserve balances, weekly average
    "bank_assets": "TLAACBW027SBOG",  # total assets, all commercial banks (H.8)
    "sofr": "SOFR",                   # overnight repo rate
    "iorb": "IORB",                   # rate paid on reserves, since Jul 2021
    "ioer": "IOER",                   # its predecessor, until Jul 2021
    "srf": "RPONTSYD",                # Fed repo operations (standing repo facility)
    "swaplines": "SWPT",              # central bank liquidity swaps
    "fr10": "IRLTLT01FRM156N",        # France 10y, monthly average (OECD)
    "de10": "IRLTLT01DEM156N",        # Germany 10y, monthly average (OECD)
}

# Names allowed in inputs/manual.csv, and the key each becomes.
MANUAL_SERIES = {"eurusd_basis_3m": "eurusd_basis"}

PLUMBING_IDS = ("reserve_cushion", "sofr_iorb", "srf_usage", "swap_lines",
                "oat_bund", "eurusd_basis")

# Traffic lights, on the raw value. (watch_at, stress_at, direction):
# direction +1 means higher is worse, -1 means lower is worse.
# Starting points, not fitted to anything -- see each gauge's note.
LIGHTS = {
    "reserve_cushion": (11.0, 10.0, -1),   # Conks' "ample floor" bands
    "sofr_iorb":       (0.0, 10.0, +1),    # bp; above the Fed's rate = cash is short
    "srf_usage":       (2.0, 10.0, +1),    # $bn, 5-day average
    "swap_lines":      (5.0, 25.0, +1),    # $bn
    "oat_bund":        (0.9, 1.5, +1),     # percentage points
    "eurusd_basis":    (-3.0, -8.0, -1),   # bp
}
RULES = {
    "reserve_cushion": "green at 11% or more, amber 10–11%, red under 10%",
    "sofr_iorb": "green at or below the Fed's rate, amber up to +10 bp, red above",
    "srf_usage": "green under $2bn a day, amber $2–10bn, red above $10bn",
    "swap_lines": "green under $5bn, amber $5–25bn, red above $25bn",
    "oat_bund": "green under 0.9 points, amber 0.9–1.5, red above 1.5",
    "eurusd_basis": "green above −3 bp, amber −3 to −8, red below −8",
}
# What each gauge means when it is not green, for the summary sentence.
SAY = {
    "reserve_cushion": "the banks' cash cushion is thin",
    "sofr_iorb": "overnight cash costs more than the Fed pays on reserves",
    "srf_usage": "banks are using the Fed's emergency repo window",
    "swap_lines": "foreign central banks are borrowing dollars from the Fed",
    "oat_bund": "France is paying a wide premium over Germany",
    "eurusd_basis": "dollars are expensive to borrow against euros",
}


# ---------------------------------------------------------------------------
# Fetch
# ---------------------------------------------------------------------------

def fetch(fred_reader, errors: list) -> dict[str, pd.Series]:
    """
    Pull the FRED series with the monitor's reader and add the hand-typed
    inputs. Anything that fails is reported with a 'plumbing:' prefix, which
    the page shows as a note rather than as a broken score feed.
    """
    local: list = []
    out = {}
    for key, sid in FRED_SERIES.items():
        s = fred_reader(sid, local)
        if s is not None and len(s):
            out[key] = s
    # IOER was discontinued in 2021, so its absence is expected eventually.
    errors.extend(f"plumbing: {e}" for e in local if "IOER" not in e)
    out.update(load_manual(errors))
    return out


def load_manual(errors: list, path: str = MANUAL_PATH) -> dict[str, pd.Series]:
    """inputs/manual.csv -> one series per known name. Lines starting with # are notes."""
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            df = pd.read_csv(io.StringIO(f.read()), comment="#", skipinitialspace=True)
        df.columns = [str(c).strip().lower() for c in df.columns]
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df["series"] = df["series"].astype(str).str.strip().str.lower()
    except Exception as exc:
        errors.append(f"plumbing: could not read inputs/manual.csv ({type(exc).__name__})")
        return {}
    bad = df[df["date"].isna() | df["value"].isna()]
    if len(bad):
        errors.append(f"plumbing: {len(bad)} line(s) in inputs/manual.csv could not be read")
    df = df.dropna(subset=["date", "value"])
    out = {}
    for name, key in MANUAL_SERIES.items():
        rows = df[df["series"] == name]
        if len(rows):
            # the last line typed for a date wins, so a correction is just a new line
            s = rows.groupby("date")["value"].last().sort_index()
            # a date in the future is a typo, not a reading
            s = s[s.index <= pd.Timestamp.today().normalize()]
            if len(s):
                out[key] = s
    unknown = sorted(set(df["series"]) - set(MANUAL_SERIES))
    if unknown:
        errors.append(f"plumbing: unknown name(s) in inputs/manual.csv ignored: {', '.join(unknown)}")
    return out


# ---------------------------------------------------------------------------
# Series
# ---------------------------------------------------------------------------

def to_billions(s: pd.Series) -> pd.Series:
    """
    FRED publishes some Fed balance-sheet series in millions and some in
    billions, and has changed this before. Every series used here has had
    readings far above 100,000 if it is in millions and far below if it is in
    billions, so the unit is read off the data instead of assumed.
    """
    return s / 1000.0 if float(s.abs().max()) > 1e5 else s


def units_report(fr: dict) -> dict:
    """Which unit each dollar series arrived in -- shown on the page for checking."""
    out = {}
    for k in ("reserves", "bank_assets", "rrp", "srf", "swaplines", "fed_assets", "tga"):
        s = fr.get(k) if fr else None
        if s is not None and len(s):
            out[k] = "millions" if float(s.abs().max()) > 1e5 else "billions"
    return out


def _asof(values: pd.Series, on: pd.DatetimeIndex, lag_days: int = 0,
          max_gap_days: int = 21) -> pd.Series:
    """For each date in `on`, the latest value at least `lag_days` older. Never looks forward."""
    v = values.dropna().sort_index()
    left = pd.DataFrame({"t": on - pd.Timedelta(days=lag_days)}, index=on)
    right = pd.DataFrame({"t": v.index, "v": v.values})
    left = left.astype({"t": "datetime64[ns]"})
    right = right.astype({"t": "datetime64[ns]"})
    m = pd.merge_asof(left.sort_values("t"), right, on="t", direction="backward",
                      tolerance=pd.Timedelta(days=max_gap_days))
    return pd.Series(m["v"].values, index=on)


def series(fr: dict) -> dict[str, pd.Series]:
    """Every plumbing gauge as a dated series, using only data known on each date."""
    f = (fr or {}).get
    out: dict[str, pd.Series] = {}

    # Cash cushion: reserves plus reverse repo, against bank balance sheets.
    # H.8 bank assets come out about nine days after the date they carry, so
    # each week is divided by the assets figure that was public by then.
    if f("reserves") is not None and f("bank_assets") is not None:
        res = to_billions(fr["reserves"]).dropna()
        assets = _asof(to_billions(fr["bank_assets"]), res.index, lag_days=9)
        rrp = (_asof(to_billions(fr["rrp"]).rolling(5, min_periods=1).mean(),
                     res.index, max_gap_days=7)
               if f("rrp") is not None else pd.Series(0.0, index=res.index))
        ratio = (res + rrp.fillna(0.0)) / assets * 100
        out["reserve_cushion"] = ratio.replace([np.inf, -np.inf], np.nan).dropna()

    # Overnight funding cost against the rate the Fed pays on reserves.
    # Five-day median, so a single month-end print does not flip the light.
    pol = None
    if f("iorb") is not None and f("ioer") is not None:
        pol = fr["iorb"].combine_first(fr["ioer"])
    else:
        pol = f("iorb") if f("iorb") is not None else f("ioer")
    if f("sofr") is not None and pol is not None:
        sofr = fr["sofr"].dropna()
        p = _asof(pol, sofr.index, max_gap_days=10)
        spread = ((sofr - p) * 100).dropna()
        out["sofr_iorb"] = spread.rolling(5, min_periods=3).median().dropna()

    # The Fed's backstop window. Five-day average for the same reason.
    if f("srf") is not None:
        out["srf_usage"] = to_billions(fr["srf"]).rolling(5, min_periods=3).mean().dropna()

    if f("swaplines") is not None:
        out["swap_lines"] = to_billions(fr["swaplines"]).dropna()

    # Monthly averages are stamped on the 1st of their month but only known
    # weeks later. Re-dated to mid next month so no past reading knows early.
    if f("fr10") is not None and f("de10") is not None:
        sp = (fr["fr10"] - fr["de10"]).dropna()
        known = sp.index + pd.offsets.MonthBegin(1) + pd.Timedelta(days=14)
        # ...but never later than today: a figure already on FRED is known now
        today = pd.Timestamp.today().normalize()
        sp.index = known.where(known <= today, today)
        sp = sp[~sp.index.duplicated(keep="last")].sort_index()
        # Carried across the business days of each month so its history chart
        # has no holes -- but only up to the last date actually known, so the
        # page never stamps a monthly number with today's date.
        days = pd.bdate_range(sp.index[0], sp.index[-1])
        out["oat_bund"] = sp.reindex(days.union(sp.index)).ffill()

    if f("eurusd_basis") is not None:
        out["eurusd_basis"] = fr["eurusd_basis"].dropna()
    return out


def add_specs(out: list, fr: dict, spec) -> None:
    """Register the gauges through the monitor's own _spec, weight 0 = display only."""
    s = series(fr)
    fam = "Liquidity"
    spec(out, "reserve_cushion", "Bank cash cushion (reserves + RRP, % of bank assets)",
         s.get("reserve_cushion"), 0, invert=True, fmt="{:.1f}%", scale=(9.0, 13.0),
         max_lag=14, family=fam,
         note="display only — not part of the stress score",
         check="Below 11% the Fed has historically started adding cash. Below 10% "
               "funding rates start to jump on tax days and month-ends.")
    spec(out, "sofr_iorb", "Overnight funding cost vs Fed's reserve rate (5d median)",
         s.get("sofr_iorb"), 0, fmt="{:+.0f} bp", scale=(-15.0, 15.0), max_lag=5,
         family=fam, note="display only — not part of the stress score",
         check="Above zero means banks pay more for overnight cash than the Fed pays "
               "on reserves — the first sign cash is getting short.")
    spec(out, "srf_usage", "Fed emergency repo use (5-day average)",
         s.get("srf_usage"), 0, fmt="${:.1f}bn", scale=(0.0, 25.0), max_lag=5,
         family=fam, note="display only — not part of the stress score",
         check="Normally zero. Regular use outside month- and quarter-ends means "
               "banks cannot get cash in the market at the Fed's rate.")
    spec(out, "swap_lines", "Fed dollar swap lines to other central banks",
         s.get("swap_lines"), 0, fmt="${:.1f}bn", scale=(0.0, 50.0), max_lag=12,
         family=fam, note="display only — not part of the stress score",
         check="Small routine amounts are normal. A jump means dollar shortage "
               "abroad bad enough that central banks step in (2008, March 2020).")
    spec(out, "oat_bund", "France minus Germany 10y yield (monthly)",
         s.get("oat_bund"), 0, fmt="{:.2f} pts", scale=(0.2, 2.0), max_lag=50,
         family=fam, note="display only — monthly averages, so slow",
         check="A widening gap is euro-area fiscal stress, which has spilled into "
               "dollar funding this year. Monthly data: use it for direction, not timing.")
    spec(out, "eurusd_basis", "EUR/USD 3-month cross-currency basis (typed in)",
         s.get("eurusd_basis"), 0, invert=True, fmt="{:+.1f} bp", scale=(-15.0, 5.0),
         max_lag=10, family=fam, note="display only — entered by hand in inputs/manual.csv",
         check="More negative = dollars harder to get abroad. Only as current as "
               "the last line you typed in.")


# ---------------------------------------------------------------------------
# Verdict
# ---------------------------------------------------------------------------

def light(gid: str, value: float) -> str:
    watch, stress, d = LIGHTS[gid]
    if d > 0:
        return "red" if value > stress else "amber" if value > watch else "green"
    return "red" if value < stress else "amber" if value < watch else "green"


def verdict(indicators: list[dict], fr: dict | None = None) -> dict | None:
    """The plain-language box at the top of the Liquidity family."""
    got = {i["id"]: i for i in indicators if i["id"] in PLUMBING_IDS}
    if not got:
        return None
    items, reds, ambers, old = [], [], [], []
    for gid in PLUMBING_IDS:
        i = got.get(gid)
        if i is None:
            items.append({"id": gid, "light": "missing", "rule": RULES[gid]})
            continue
        lt = light(gid, i["value"])
        if i.get("stale"):
            old.append(i["label"].split(" (")[0])
        items.append({"id": gid, "label": i["label"], "display": i["display"],
                      "as_of": i["as_of"], "stale": bool(i.get("stale")),
                      "light": lt, "rule": RULES[gid]})
        if not i.get("excluded"):
            (reds if lt == "red" else ambers if lt == "amber" else []).append(gid)

    if reds:
        head = "Funding plumbing is under strain: " + "; ".join(SAY[g] for g in reds) + "."
        if ambers:
            head += " Also on watch: " + "; ".join(SAY[g] for g in ambers) + "."
        tone = "red"
    elif ambers:
        head = ("Plumbing is working, but not everywhere comfortably: "
                + "; ".join(SAY[g] for g in ambers) + ".")
        tone = "amber"
    else:
        head = ("Plumbing is calm: banks have enough cash, overnight funding is cheap "
                "and nobody is reaching for the Fed's backstops.")
        tone = "green"
    if old:
        head += f" Out of date: {', '.join(old)}."
    missing = [x["id"] for x in items if x["light"] == "missing"]
    return {"summary": head, "tone": tone, "items": items, "missing": missing,
            "units": units_report(fr or {}),
            "display_only": True,
            "why": "Display only: these gauges do not change the stress score. "
                   "Green most days is normal; they matter when they turn."}
