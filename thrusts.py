"""
Breadth thrusts
===============
A breadth thrust is a short burst where almost everything goes up at once --
the market flipping from heavy selling to heavy buying within days. The
famous ones are rare and have historically clustered near the start of big
advances. Milton Berg's approach is essentially many of these "rare event"
signals watched together: one firing is interesting, several firing in the
same few weeks is the thing to notice.

This module computes six of the published ones, every past occurrence of
each, what the index did afterwards, and how many fired close together.

Honest limits, shown on the page as well:
  - Every rule here was designed on the NYSE (all issues, NYSE volume). This
    uses the S&P 500 members, which is a narrower, large-cap universe. The
    thresholds are the authors' originals, not re-tuned -- re-tuning them
    until the past looks good is exactly how a signal stops working. So they
    will fire somewhat more or less often than the NYSE versions.
  - The record starts in 2016, which is all the free member data allows.
    That is a handful of events per signal. Read the forward-return columns
    as "did it behave", not as a proven edge.
  - Every series looks only backwards. An event on a given date uses data up
    to that date's close and nothing after it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

EPISODE = 63          # sessions: a re-trigger inside this counts as the same event
CLUSTER_WINDOW = 21   # sessions: "fired together" means within about a month
CLUSTER_MIN = 3       # round number, chosen before looking -- not tuned
FWD = (21, 63, 126, 252)   # 1, 3, 6, 12 months
DD_WINDOW = 63


# ---------------------------------------------------------------------------
# The definitions. Each builder returns (indicator series, trigger series,
# armed series or None). `trigger` is True on the day the rule is met;
# `armed` is True when the set-up is in place but the thrust has not come.
# ---------------------------------------------------------------------------

def _cross_up(s: pd.Series, level: float) -> pd.Series:
    return (s > level) & (s.shift(1) <= level)


def _zweig(br):
    if "adv_ratio" not in br:
        return None
    ema = br["adv_ratio"].ewm(span=10, adjust=False).mean() * 100
    low_recent = ema.shift(1).rolling(10, min_periods=1).min() < 40
    trig = (ema > 61.5) & low_recent
    # only the first qualifying day of a run, like every other rule here
    trig = trig & ~trig.shift(1, fill_value=False)
    armed = (ema.rolling(10, min_periods=1).min() < 40) & (ema <= 61.5)
    return ema, trig, armed


def _whaley_breadth(br):
    if "adv" not in br or "dec" not in br:
        return None
    a5, d5 = br["adv"].rolling(5).sum(), br["dec"].rolling(5).sum()
    ind = a5 / (a5 + d5).replace(0, np.nan) * 100
    return ind, _cross_up(ind, 73.66), None


def _whaley_volume(br):
    if "up_vol" not in br or "dn_vol" not in br:
        return None
    u5, d5 = br["up_vol"].rolling(5).sum(), br["dn_vol"].rolling(5).sum()
    ind = u5 / (u5 + d5).replace(0, np.nan) * 100
    return ind, _cross_up(ind, 77.88), None


def _deemer(br):
    if "adv" not in br or "dec" not in br:
        return None
    ind = br["adv"].rolling(10).sum() / br["dec"].rolling(10).sum().replace(0, np.nan)
    return ind, _cross_up(ind, 1.97), None


def _lowry(br):
    if "up_vol" not in br or "dn_vol" not in br:
        return None
    share = br["up_vol"] / (br["up_vol"] + br["dn_vol"]).replace(0, np.nan) * 100
    up90 = share >= 90
    up80_pair = (share >= 80) & (share.shift(1) >= 80)
    down90 = share <= 10
    # a 90% down day somewhere in the 30 sessions BEFORE today
    after_panic = down90.astype(float).shift(1, fill_value=0).rolling(30, min_periods=1).max() > 0
    trig = (up90 | up80_pair) & after_panic
    trig = trig & ~trig.shift(1, fill_value=False)
    # waiting: a panic day in the last 30 sessions and no thrust since
    armed = ((down90.astype(float).rolling(30, min_periods=1).max() > 0)
             & ~(trig.astype(float).rolling(30, min_periods=1).max() > 0))
    return share, trig, armed


def _hi20(br):
    if "pct_hi20" not in br:
        return None
    ind = br["pct_hi20"]
    return ind, _cross_up(ind, 55), None


DEFS = [
    {"id": "zweig", "name": "Zweig breadth thrust", "author": "Martin Zweig, 1986",
     "build": _zweig, "unit": "%", "threshold": 61.5, "low": 40.0, "fmt": "{:.1f}",
     "series_label": "10-day average share of stocks rising",
     "rule": "The 10-day average of the share of stocks rising goes from under 40% "
             "to over 61.5% within ten sessions.",
     "plain": "Within two weeks the market goes from mostly falling to mostly rising, "
              "day after day. The most famous of the thrusts and the rarest.",
     "armed_say": "Set-up in place: the 10-day average was under 40% within the last "
                  "ten sessions. A thrust needs it above 61.5% before that window closes."},
    {"id": "whaley_breadth", "name": "Whaley breadth thrust", "author": "Wayne Whaley, 2010",
     "build": _whaley_breadth, "unit": "%", "threshold": 73.66, "fmt": "{:.1f}",
     "series_label": "5-day share of rising stocks",
     "rule": "Over five sessions, rising stocks make up more than 73.66% of all "
             "stocks that moved.",
     "plain": "A single week in which roughly three out of four stocks rise, day after "
              "day. Shorter and sharper than Zweig's version."},
    {"id": "whaley_volume", "name": "Whaley up-volume thrust", "author": "Wayne Whaley, 2010",
     "build": _whaley_volume, "unit": "%", "threshold": 77.88, "fmt": "{:.1f}",
     "series_label": "5-day share of volume in rising stocks",
     "rule": "Over five sessions, more than 77.88% of all traded volume is in stocks "
             "that closed higher.",
     "plain": "Same idea as the one above, but counting money instead of stocks: "
              "where the shares are actually changing hands."},
    {"id": "deemer", "name": "Breakaway momentum", "author": "Walter Deemer",
     "build": _deemer, "unit": "×", "threshold": 1.97, "fmt": "{:.2f}",
     "series_label": "10-day rising stocks ÷ falling stocks",
     "rule": "Over ten sessions, rising stocks outnumber falling ones by at least "
             "1.97 to 1.",
     "plain": "For two weeks, about two stocks go up for every one that goes down. "
              "Deemer's view: this only happens at the start of a new bull leg."},
    {"id": "lowry", "name": "90% days after a panic", "author": "Paul Desmond / Lowry Research",
     "build": _lowry, "unit": "%", "threshold": 90.0, "low": 10.0, "fmt": "{:.0f}",
     "series_label": "share of the day's volume in rising stocks",
     "rule": "A day with 90% or more of volume in rising stocks (or two days in a row "
             "above 80%), coming within 30 sessions of a 90% down day.",
     "plain": "First a day of near-total selling, then soon after a day of near-total "
              "buying. Desmond found that genuine bottoms almost always show this "
              "pattern, and that rallies without it tend to fail.",
     "armed_say": "Set-up in place: there was a 90% down day within the last 30 "
                  "sessions. The signal needs a 90% up day (or two 80% days in a row) "
                  "before that window closes."},
    {"id": "hi20", "name": "20-day highs thrust", "author": "as used by Willie Delwiche",
     "build": _hi20, "unit": "%", "threshold": 55.0, "fmt": "{:.0f}",
     "series_label": "% of stocks at a new 20-day closing high",
     "rule": "More than 55% of stocks close at a new 20-day high on the same day.",
     "plain": "Over half the index breaks out to a one-month high on a single day. "
              "Delwiche's research: what follows tends to be a year of quiet, "
              "steady strength with only shallow pullbacks."},
]


# ---------------------------------------------------------------------------

def _dedupe(trig: pd.Series, gap: int = EPISODE) -> list[int]:
    """Positions of the first trigger of each episode."""
    out, last = [], -10**9
    for p in np.flatnonzero(trig.fillna(False).to_numpy(dtype=bool)):
        if p - last >= gap:
            out.append(int(p))
            last = p
    return out


def _fwd_frame(spy: pd.Series) -> pd.DataFrame:
    s = spy.dropna().astype(float)
    f = pd.DataFrame(index=s.index)
    for h in FWD:
        f[f"r{h}"] = (s.shift(-h) / s - 1) * 100
    fut_min = s.rolling(DD_WINDOW).min().shift(-DD_WINDOW)
    f["dd"] = ((fut_min / s - 1) * 100).clip(upper=0)
    f["spy"] = s
    return f


def _r(v, nd=1):
    return None if v is None or v != v else round(float(v), nd)


def _event_row(date, fwd: pd.DataFrame, extra: dict) -> dict:
    row = {"date": str(date.date()), **extra}
    if date in fwd.index:
        f = fwd.loc[date]
        row["spy"] = _r(f["spy"], 2)
        for h in FWD:
            row[f"r{h}"] = _r(f[f"r{h}"])
        row["dd"] = _r(f["dd"])
    return row


def _stats(rows: list[dict]) -> dict:
    out = {"n": len(rows)}
    for h in (63, 126, 252):
        v = [r[f"r{h}"] for r in rows if r.get(f"r{h}") is not None]
        out[f"done{h}"] = len(v)
        out[f"pos{h}"] = round(100 * np.mean([x > 0 for x in v])) if v else None
        out[f"med{h}"] = _r(np.median(v)) if v else None
    d = [r["dd"] for r in rows if r.get("dd") is not None]
    out["med_dd"] = _r(np.median(d)) if d else None
    return out


def _baseline(fwd: pd.DataFrame) -> dict:
    out = {}
    for h in (63, 126, 252):
        v = fwd[f"r{h}"].dropna()
        out[f"pos{h}"] = round(100 * float((v > 0).mean())) if len(v) else None
        out[f"med{h}"] = _r(v.median()) if len(v) else None
    out["med_dd"] = _r(fwd["dd"].dropna().median())
    return out


def build_all(br: dict) -> dict:
    """Every definition that the available breadth data supports."""
    built = {}
    for d in DEFS:
        try:
            r = d["build"](br or {})
        except Exception:
            r = None
        if r is None:
            continue
        ind, trig, armed = r
        ind = ind.replace([np.inf, -np.inf], np.nan)
        built[d["id"]] = {"def": d, "ind": ind, "trig": trig.fillna(False).astype(bool),
                          "armed": None if armed is None else armed.fillna(False).astype(bool)}
    return built


def confluence_count(built: dict, window: int = CLUSTER_WINDOW) -> pd.DataFrame:
    """For each day: which thrusts fired within the trailing window (1/0)."""
    if not built:
        return pd.DataFrame()
    lit = pd.DataFrame({k: v["trig"].astype(int).rolling(window, min_periods=1).max()
                        for k, v in built.items()}).fillna(0)
    return lit


def thrust_report(br: dict, spy: pd.Series | None) -> dict:
    """Everything the page shows in the thrusts section."""
    built = build_all(br)
    if not built or spy is None or spy.dropna().empty:
        return {}
    fwd = _fwd_frame(spy)
    start = min(v["ind"].dropna().index[0] for v in built.values()
                if not v["ind"].dropna().empty)
    fwd_here = fwd.loc[fwd.index >= start]

    items = []
    for k, v in built.items():
        d, ind, trig = v["def"], v["ind"], v["trig"]
        events = []
        for p in _dedupe(trig):
            date = trig.index[p]
            val = ind.iloc[p]
            events.append(_event_row(date, fwd, {"value": _r(val, 3)}))
        s = ind.dropna()
        now = float(s.iloc[-1]) if len(s) else None
        last = events[-1]["date"] if events else None
        since = None
        if last is not None:
            since = int((trig.index > pd.Timestamp(last)).sum())
        armed = None
        if v["armed"] is not None and len(v["armed"]):
            armed = bool(v["armed"].iloc[-1])
        items.append({
            "id": k, "name": d["name"], "author": d["author"], "rule": d["rule"],
            "plain": d["plain"], "unit": d["unit"], "threshold": d["threshold"],
            "low": d.get("low"), "series_label": d["series_label"],
            "value": _r(now, 3), "display": None if now is None else d["fmt"].format(now),
            "as_of": None if not len(s) else str(s.index[-1].date()),
            "armed": armed, "armed_say": d.get("armed_say") if armed else None,
            "fired_today": bool(trig.iloc[-1]) if len(trig) else False,
            "last_fired": last, "sessions_since": since,
            "events": events, "stats": _stats(events),
        })

    # Confluence: how many DIFFERENT thrusts fired within about a month
    lit = confluence_count(built)
    count = lit.sum(axis=1)
    cl_trig = (count >= CLUSTER_MIN) & (count.shift(1, fill_value=0) < CLUSTER_MIN)
    cl_events = []
    for p in _dedupe(cl_trig):
        date = count.index[p]
        ids = [c for c in lit.columns if lit.iloc[p][c] > 0]
        cl_events.append(_event_row(date, fwd, {"count": int(count.iloc[p]), "ids": ids}))
    today_ids = [c for c in lit.columns if lit.iloc[-1][c] > 0]

    return {
        "as_of": str(count.index[-1].date()),
        "since": str(start.date()),
        "universe": "S&P 500 members",
        "window": CLUSTER_WINDOW, "cluster_min": CLUSTER_MIN, "episode_gap": EPISODE,
        "items": items,
        "baseline": _baseline(fwd_here),
        "confluence": {"count": int(count.iloc[-1]), "of": len(built),
                       "ids": today_ids, "events": cl_events,
                       "stats": _stats(cl_events)},
    }


def chart_series(br: dict, dates: list[str]) -> dict:
    """Indicator values aligned to the gauge file's date axis, for the charts."""
    built = build_all(br)
    if not built:
        return {}
    idx = pd.to_datetime(pd.Index(dates))
    out = {}
    for k, v in built.items():
        s = v["ind"].reindex(idx)
        nd = 3 if v["def"]["unit"] == "×" else 1
        out[k] = [None if x != x else round(float(x), nd) for x in s.to_numpy()]
    lit = confluence_count(built)
    c = lit.sum(axis=1).reindex(idx)
    out["_count"] = [None if x != x else int(x) for x in c.to_numpy()]
    return out
