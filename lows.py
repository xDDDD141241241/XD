"""
Finding lows
============
Price-pattern conditions on the major indexes, in the style Milton Berg
describes: "S&P 500 declined at least 10% and held its low for 5 days",
"NASDAQ 5-day gain greatest in 350 days", "VIX 3/45 deviation above 135%".
Unlike the breadth gauges, these need only index prices, so they can be
tested back to 1950 instead of 2016.

Two kinds of condition, kept apart on purpose:
  PANIC     -- things that happen AT or near a low: crash days, the weakest
               week in a year, VIX far above its own trend, heavy volume.
  RECOVERY  -- things that happen AFTER it: the low holding for days, the
               strongest week in a long time, strong days back to back.
Panic alone is not a buy -- falling knives also show panic. The setup the
page marks is panic and recovery showing up together.

Rules that keep it honest:
  - Every setting is a round number or one quoted from published work,
    chosen before looking at results. Nothing is tuned to the record.
  - Every condition looks only backwards.
  - Results are always shown beside the same figure for "any day", and
    neighbouring days are counted as one episode.
  - 1,200 models fitted to 54 turning points will look perfect on paper.
    This deliberately stays small enough to inspect by eye.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

LONG_TICKERS = {"spx": "^GSPC", "comp": "^IXIC", "ndx": "^NDX",
                "sox": "^SOX", "rut": "^RUT", "vix": "^VIX"}
LONG_START = "1950-01-01"
NAMES = {"spx": "S&P 500", "comp": "Nasdaq", "ndx": "Nasdaq 100",
         "sox": "Semiconductors (SOX)", "rut": "Russell 2000", "vix": "VIX"}

WIN = 10            # "within the last 10 sessions"
SETUP_SHARE = 1/3   # a third of each kind active at once -- round, not tuned
EPISODE = 63        # sessions: a re-trigger inside this is the same event
COND_EPISODE = 21
SIM_MIN = 0.5       # precedent must share at least half of the active signs
FWD = (21, 63, 126, 252)


# ---------------------------------------------------------------------------
# building blocks
# ---------------------------------------------------------------------------

def _within(cond: pd.Series, w: int = WIN) -> pd.Series:
    return cond.fillna(False).astype(float).rolling(w, min_periods=1).max() > 0


def _ready(s: pd.Series, warm: int = 260) -> pd.Series:
    """True once a series has enough history for year-long lookbacks."""
    ok = s.notna()
    return ok & (ok.cumsum() > warm)


def _days_since_low(close: pd.Series, w: int = 63) -> pd.Series:
    """Sessions since the lowest close of the last w sessions."""
    v = close.to_numpy(dtype=float)
    out = np.full(len(v), np.nan)
    if len(v) >= w:
        win = np.lib.stride_tricks.sliding_window_view(v, w)
        bad = np.isnan(win).any(axis=1)
        am = np.argmin(np.where(np.isnan(win), np.inf, win), axis=1)
        res = (w - 1 - am).astype(float)
        res[bad] = np.nan
        out[w - 1:] = res
    return pd.Series(out, index=close.index)


def _kth_max(s: pd.Series, w: int, k: int) -> pd.Series:
    """k-th largest value of the last w sessions (today included)."""
    v = s.to_numpy(dtype=float)
    out = np.full(len(v), np.nan)
    if len(v) >= w:
        win = np.lib.stride_tricks.sliding_window_view(np.nan_to_num(v, nan=-np.inf), w)
        out[w - 1:] = -np.partition(-win, k - 1, axis=1)[:, k - 1]
    out[~np.isfinite(out)] = np.nan
    return pd.Series(out, index=s.index)


def conditions(px: dict, vol: dict) -> list[dict]:
    """
    The condition library. Each entry: id, label (plain words), kind
    ('panic' or 'recovery'), index, on (bool series), avail (bool series).
    """
    out = []
    RAW = {}

    def add(cid, label, kind, ix, on, avail):
        out.append({"id": cid, "label": label, "kind": kind, "index": ix,
                    "on": on.fillna(False).astype(bool) & avail,
                    "avail": avail.fillna(False).astype(bool)})

    for ix in ("spx", "comp", "ndx"):
        c = px.get(ix)
        if c is None or c.dropna().empty:
            continue
        nm, ok = NAMES[ix], _ready(c)
        r1, r5 = c.pct_change(fill_method=None), c.pct_change(5, fill_method=None)
        hi = c.rolling(252, min_periods=60).max()
        dd = c / hi - 1
        # the fall measured at the recent LOW, not at today's price -- a bounce
        # must not switch the panic reading off while the low is still fresh
        fall = c.rolling(WIN).min() / hi - 1
        lo63 = c.rolling(63).min()
        r10 = c.pct_change(10, fill_method=None)
        long_ok = ok & (c.notna().cumsum() > 360)
        weak10 = (r10 <= r10.rolling(350).min()) & (r10 < 0)
        top2 = (r1 >= _kth_max(r1, 350, 2)) & (r1 > 0)
        RAW[ix] = {"weak10": weak10 & long_ok, "top2": top2 & long_ok, "r1": r1}
        since = _days_since_low(c)
        low_dd = lo63 / hi - 1

        # ---- panic ----
        for x in ((10, 15, 20) if ix == "spx" else (10, 20)):
            add(f"{ix}_dd{x}", f"{nm} fell {x}%+ from its one-year high (low in the last {WIN} sessions)",
                "panic", ix, fall <= -x / 100, ok)
        add(f"{ix}_weak10", f"{nm} had its weakest 10 days in 350 sessions (last {WIN} sessions)",
            "panic", ix, _within(weak10), long_ok)
        d = 3.0 if ix == "spx" else 4.5
        add(f"{ix}_crash", f"{nm} fell {d:g}% or more in one day (last {WIN} sessions)",
            "panic", ix, _within(r1 <= -d / 100), ok)
        add(f"{ix}_weak5", f"{nm} had its weakest 5 days in a year (last {WIN} sessions)",
            "panic", ix, _within((r5 <= r5.rolling(252).min()) & (r5 < 0)), ok)
        l5 = 7 if ix == "spx" else 10
        add(f"{ix}_loss5", f"{nm} lost {l5}% or more in 5 days (last {WIN} sessions)",
            "panic", ix, _within(r5 <= -l5 / 100), ok)

        # ---- recovery ----
        for x, n in (((10, 5), (10, 10), (20, 5), (20, 10)) if ix == "spx"
                     else ((10, 5), (20, 5))):
            add(f"{ix}_held{x}_{n}",
                f"{nm} fell {x}%+ and has held its low for {n} sessions",
                "recovery", ix,
                (low_dd <= -x / 100) & (since >= n) & (since <= n + WIN), ok)
        for m in (150, 350):
            add(f"{ix}_best5_{m}", f"{nm} 5-day gain the biggest in {m} sessions (last {WIN})",
                "recovery", ix, _within((r5 >= r5.rolling(m).max()) & (r5 > 0)),
                ok & (c.notna().cumsum() > m + 5))
        add(f"{ix}_top2", f"{nm} had one of its two best days in 350 sessions (last {WIN} sessions)",
            "recovery", ix, _within(top2), long_ok)
        add(f"{ix}_reversal", f"{nm} reversal: weakest 10 days in 350, then within a week one of its two best days (last {WIN})",
            "recovery", ix, _within(top2 & _within(weak10, 5)), long_ok)
        big = 3.0 if ix == "spx" else 4.0
        add(f"{ix}_up{big:g}", f"{nm} rose {big:g}% or more in one day (last {WIN} sessions)",
            "recovery", ix, _within(r1 >= big / 100), ok)
        add(f"{ix}_two", f"{nm} up 1.25%+ two days in a row (last {WIN} sessions)",
            "recovery", ix, _within((r1 >= .0125) & (r1.shift(1) >= .0125)), ok)
        g5 = 5 if ix == "spx" else 8
        add(f"{ix}_gain5", f"{nm} gained {g5}% or more in 5 days (last {WIN} sessions)",
            "recovery", ix, _within(r5 >= g5 / 100), ok)
        if ix == "spx":
            ma50 = c.rolling(50).mean()
            cross = (c > ma50) & (c.shift(1) <= ma50.shift(1))
            add("spx_ma50", f"S&P 500 back above its 50-day average after a 10%+ fall (last {WIN})",
                "recovery", ix, _within(cross & (dd.rolling(63).min() <= -0.10)), ok)

        # ---- volume ----
        v = vol.get(ix)
        if v is not None and ix in ("spx", "comp"):
            v = v.where(v > 0)
            vok = ok & _ready(v, 60)
            v50 = v.rolling(50, min_periods=40).mean()
            add(f"{ix}_vol5", f"{nm} 5-day volume 25%+ above normal (last {WIN} sessions)",
                "panic", ix, _within(v.rolling(5).mean() >= 1.25 * v50), vok)
            add(f"{ix}_upvol", f"{nm} up 1%+ on above-normal volume (last {WIN} sessions)",
                "recovery", ix, _within((r1 >= .01) & (v > v50)), vok)

    if "spx" in RAW and "comp" in RAW:
        both = RAW["spx"]["top2"] & RAW["comp"]["top2"]
        add("both_top2", f"S&P 500 and Nasdaq both had one of their two best days in 350 sessions, same day (last {WIN})",
            "recovery", "spx", _within(both), RAW["spx"]["top2"].notna() & (px["comp"].notna().cumsum() > 360))

    sox = px.get("sox")
    if sox is not None and not sox.dropna().empty:
        sok = _ready(sox)
        shi = sox.rolling(252, min_periods=60).max()
        sfall = sox.rolling(WIN).min() / shi - 1
        for x in (20, 30):
            add(f"sox_dd{x}", f"Semiconductors fell {x}%+ from their one-year high (low in the last {WIN} sessions)",
                "panic", "sox", sfall <= -x / 100, sok)
        add("sox_roc10", f"Semiconductors lost 10%+ in 10 days (last {WIN} sessions)",
            "panic", "sox", _within(sox.pct_change(10, fill_method=None) <= -0.10), sok)
        add("sox_gain5", f"Semiconductors gained 12%+ in 5 days (last {WIN} sessions)",
            "recovery", "sox", _within(sox.pct_change(5, fill_method=None) >= .12), _ready(sox))
    rut = px.get("rut")
    if rut is not None and not rut.dropna().empty:
        add("rut_gain5", f"Russell 2000 gained 7%+ in 5 days (last {WIN} sessions)",
            "recovery", "rut", _within(rut.pct_change(5, fill_method=None) >= .07), _ready(rut))

    vx = px.get("vix")
    if vx is not None and not vx.dropna().empty:
        ok = _ready(vx, 60)
        dev = vx.rolling(3).mean() / vx.rolling(45).mean()
        add("vix_dev", f"VIX 3-day average 35%+ above its 45-day average (last {WIN} sessions)",
            "panic", "vix", _within(dev >= 1.35), ok)
        add("vix_30", f"VIX closed above 30 (last {WIN} sessions)", "panic", "vix",
            _within(vx > 30), ok)
        add("vix_calm", "VIX back below its 45-day average after a spike in the last 20 sessions",
            "recovery", "vix", _within(dev >= 1.35, 20) & (dev < 1.0), ok)
    return out


# ---------------------------------------------------------------------------
# outcomes
# ---------------------------------------------------------------------------

def _fwd(spx: pd.Series) -> pd.DataFrame:
    s = spx.dropna().astype(float)
    f = pd.DataFrame(index=s.index)
    for h in FWD:
        f[f"r{h}"] = (s.shift(-h) / s - 1) * 100
    nxt = s[::-1].rolling(63, min_periods=63).min()[::-1].shift(-1)  # min of next 63
    f["dd"] = ((nxt / s - 1) * 100).clip(upper=0)
    prior = s.rolling(63, min_periods=20).min()
    f["undercut"] = (nxt < prior).where(nxt.notna())
    # Berg's measure: how far below this day's close did the market still go
    # within the next year, and how many sessions until that final low
    v = s.to_numpy()
    dd252 = np.full(len(v), np.nan); dlow = np.full(len(v), np.nan)
    if len(v) > 252:
        win = np.lib.stride_tricks.sliding_window_view(v[1:], 252)   # next 252 sessions
        am = np.argmin(win, axis=1)
        mn = win[np.arange(len(win)), am]
        n = len(win)
        dd252[:n] = np.minimum(mn / v[:n] - 1, 0) * 100
        dlow[:n] = np.where(mn < v[:n], am + 1, 0)
    f["dd252"] = dd252
    f["dlow"] = dlow
    f["spx"] = s
    return f


def _r(v, nd=1):
    return None if v is None or v != v else round(float(v), nd)


def _row(date, F, extra=None):
    row = {"date": str(date.date()), **(extra or {})}
    if date in F.index:
        f = F.loc[date]
        row["spx"] = _r(f["spx"], 2)
        for h in FWD:
            row[f"r{h}"] = _r(f[f"r{h}"])
        row["dd"] = _r(f["dd"])
        row["dd252"] = _r(f["dd252"])
        row["dlow"] = None if f["dlow"] != f["dlow"] else int(f["dlow"])
        row["undercut"] = None if f["undercut"] != f["undercut"] else bool(f["undercut"])
    return row


def _stats(rows):
    out = {"n": len(rows)}
    for h in (63, 126, 252):
        v = [r[f"r{h}"] for r in rows if r.get(f"r{h}") is not None]
        out[f"done{h}"] = len(v)
        out[f"pos{h}"] = round(100 * np.mean([x > 0 for x in v])) if v else None
        out[f"med{h}"] = _r(np.median(v)) if v else None
    u = [r["undercut"] for r in rows if r.get("undercut") is not None]
    out["undercut_n"] = len(u)
    out["undercut"] = round(100 * np.mean(u)) if u else None
    d = [r["dd252"] for r in rows if r.get("dd252") is not None]
    out["drop_n"] = len(d)
    out["drop_med"] = _r(np.median(d)) if d else None
    out["drop_worst"] = _r(min(d)) if d else None
    out["drop_5"] = round(100 * np.mean([x <= -5 for x in d])) if d else None
    dl = [r["dlow"] for r in rows if r.get("dlow")]
    out["dlow_med"] = int(np.median(dl)) if dl else None
    return out


def _baseline(F):
    out = {}
    for h in (63, 126, 252):
        v = F[f"r{h}"].dropna()
        out[f"pos{h}"] = round(100 * float((v > 0).mean())) if len(v) else None
        out[f"med{h}"] = _r(v.median()) if len(v) else None
    u = F["undercut"].dropna()
    out["undercut"] = round(100 * float(u.astype(float).mean())) if len(u) else None
    d = F["dd252"].dropna()
    out["drop_med"] = _r(d.median()) if len(d) else None
    out["drop_5"] = round(100 * float((d <= -5).mean())) if len(d) else None
    return out


def _dedupe(trig: pd.Series, gap: int) -> list[int]:
    out, last = [], -10**9
    for p in np.flatnonzero(trig.fillna(False).to_numpy(dtype=bool)):
        if p - last >= gap:
            out.append(int(p)); last = p
    return out


# ---------------------------------------------------------------------------

def _frames(px: dict, vol: dict):
    spx = px.get("spx")
    if spx is None or spx.dropna().empty:
        return None
    idx = spx.dropna().index
    px = {k: v.reindex(idx).ffill(limit=3) if v is not None else None
          for k, v in px.items()}
    vol = {k: v.reindex(idx) for k, v in (vol or {}).items() if v is not None}
    conds = conditions(px, vol)
    if not conds:
        return None
    ON = pd.DataFrame({c["id"]: c["on"] for c in conds}).reindex(idx).fillna(False)
    AV = pd.DataFrame({c["id"]: c["avail"] for c in conds}).reindex(idx).fillna(False)
    kind = pd.Series({c["id"]: c["kind"] for c in conds})
    P, R = kind.index[kind == "panic"], kind.index[kind == "recovery"]
    p_share = ON[P].sum(axis=1) / AV[P].sum(axis=1).replace(0, np.nan)
    r_share = ON[R].sum(axis=1) / AV[R].sum(axis=1).replace(0, np.nan)
    enough = (AV[P].sum(axis=1) >= 3) & (AV[R].sum(axis=1) >= 3)
    setup = (p_share >= SETUP_SHARE) & (r_share >= SETUP_SHARE) & enough
    return px["spx"].dropna(), conds, ON, AV, p_share, r_share, setup


def report(px: dict, vol: dict) -> tuple[dict, dict]:
    """(summary for data.json, chart series for lows.json)"""
    fr = _frames(px, vol)
    if fr is None:
        return {}, {}
    spx, conds, ON, AV, p_share, r_share, setup = fr
    F = _fwd(spx)
    meta = {c["id"]: c for c in conds}
    today = ON.index[-1]

    # ---- setups: panic and recovery together -------------------------
    # Each setup is also tagged with the long-term trend: was the S&P's
    # 200-day average still rising (a correction inside an uptrend) or
    # falling (an established bear market)? One common rule, picked before
    # looking -- the failed setups cluster in the second group.
    s200 = spx.reindex(ON.index).rolling(200).mean()
    up = (s200 > s200.shift(21)).fillna(False)
    trig = setup & ~setup.shift(1, fill_value=False)
    setups = []
    for p in _dedupe(trig, EPISODE):
        d = ON.index[p]
        setups.append(_row(d, F, {"panic": round(float(p_share.iloc[p]) * 100),
                                  "recovery": round(float(r_share.iloc[p]) * 100),
                                  "uptrend": bool(up.iloc[p])}))

    # ---- each condition on its own -----------------------------------
    lib = []
    for c in conds:
        on = ON[c["id"]]
        first = on & ~on.shift(1, fill_value=False)
        rows = [_row(ON.index[p], F) for p in _dedupe(first, COND_EPISODE)]
        av = AV[c["id"]]
        lib.append({"id": c["id"], "label": c["label"], "kind": c["kind"],
                    "index": NAMES[c["index"]],
                    "since": str(av[av].index[0].date()) if av.any() else None,
                    "active": bool(on.iloc[-1]),
                    "last": rows[-1]["date"] if rows else None,
                    "stats": _stats(rows)})

    # ---- precedents: past days with a similar set of signs ------------
    v = ON.iloc[-1].to_numpy(dtype=bool)
    precedents, prec_note = [], None
    if v.sum() >= 3:
        A = ON.to_numpy(dtype=bool)
        AVm = AV.to_numpy(dtype=bool)
        inter = (A & v).sum(axis=1)
        union = ((A | v) & AVm).sum(axis=1)
        sim = np.where(union > 0, inter / np.maximum(union, 1), 0.0)
        # a past day that could not even measure most of today's signs (the
        # Nasdaq 100 before 1985, VIX before 1990) is not a fair comparison
        sim[(AVm & v).sum(axis=1) < 0.75 * v.sum()] = 0
        sim[-21:] = 0                               # not today's own episode
        cand = pd.Series(sim, index=ON.index)
        hit = cand >= SIM_MIN
        pos = np.flatnonzero(hit.to_numpy())
        eps, cur = [], []
        for p in pos:
            if cur and p - cur[-1] > COND_EPISODE:
                eps.append(cur); cur = []
            cur.append(p)
        if cur:
            eps.append(cur)
        for e in eps:
            best = max(e, key=lambda q: (sim[q], -q))
            precedents.append(_row(ON.index[best], F, {
                "similarity": round(float(sim[best]) * 100),
                "shared": int(inter[best]), "of": int(v.sum())}))
        precedents.sort(key=lambda r: -r["similarity"])
        precedents = precedents[:15]
    else:
        prec_note = "fewer than three signs active today -- nothing to match"

    # ---- stage: where in the life of a low are we? ---------------------
    # 0 no 10% decline in the last 3 months   1 falling / at the low, no thrust yet
    # 2 first thrust off the low (< 5 sessions held)   3 low has held 5+ sessions
    # 4 confirmed: panic and recovery together (a setup)
    s_ = spx.reindex(ON.index)
    hi_ = s_.rolling(252, min_periods=60).max()
    lo63 = s_.rolling(63).min()
    since = _days_since_low(s_)
    decl = lo63 / hi_ - 1
    r1 = s_.pct_change(fill_method=None)
    comp = px.get("comp")
    comp = comp.reindex(ON.index) if comp is not None else None
    thrust = (r1 >= 0.02) | (r1 >= _kth_max(r1, 350, 2))
    if comp is not None:
        c1 = comp.pct_change(fill_method=None)
        thrust = thrust | (c1 >= 0.03) | (c1 >= _kth_max(c1, 350, 2))
    thrust = thrust.fillna(False)
    tcum = thrust.astype(int).cumsum()
    sv = since.to_numpy()
    # was there a thrust on or after the low? (cumsum today minus cumsum on the low day)
    pos = np.arange(len(sv))
    lowpos = np.where(np.isnan(sv), 0, pos - np.nan_to_num(sv).astype(int))
    tc = tcum.to_numpy()
    thr_since = (tc - tc[lowpos] + thrust.to_numpy()[lowpos].astype(int)) > 0
    stage = np.where(decl.to_numpy() > -0.10, 0,
             np.where(setup.to_numpy(), 4,
             np.where(np.nan_to_num(sv) >= 5, 3,
             np.where(thr_since, 2, 1))))
    stage = pd.Series(stage, index=ON.index).where(decl.notna() & since.notna())
    st_now = None if stage.iloc[-1] != stage.iloc[-1] else int(stage.iloc[-1])
    # every past "first thrust off a 10%+ low", and what followed
    first2 = (stage == 2) & (stage.shift(1) != 2)
    hist2 = [_row(ON.index[p], F, {"decline": _r(decl.iloc[p] * 100),
                                   "day": int(sv[p]) if sv[p] == sv[p] else None})
             for p in _dedupe(first2, EPISODE)]
    stage_info = {
        "now": st_now,
        "days_since_low": None if sv[-1] != sv[-1] else int(sv[-1]),
        "decline": _r(decl.iloc[-1] * 100),
        "low_date": None if sv[-1] != sv[-1] else str(ON.index[len(sv) - 1 - int(sv[-1])].date()),
        "first_thrusts": hist2, "first_thrust_stats": _stats(hist2),
    }

    def lst(kind):
        return [meta[k]["label"] for k in ON.columns
                if meta[k]["kind"] == kind and ON[k].iloc[-1]]

    nP = int(AV.iloc[-1][[k for k in ON.columns if meta[k]["kind"] == "panic"]].sum())
    nR = int(AV.iloc[-1][[k for k in ON.columns if meta[k]["kind"] == "recovery"]].sum())
    summary = {
        "as_of": str(today.date()), "since": str(spx.index[0].date()),
        "window": WIN, "setup_share": round(SETUP_SHARE * 100),
        "episode_gap": EPISODE, "sim_min": round(SIM_MIN * 100),
        "n_conditions": len(conds),
        "panic_now": lst("panic"), "recovery_now": lst("recovery"),
        "panic_of": nP, "recovery_of": nR,
        "panic_share": _r(p_share.iloc[-1] * 100, 0),
        "recovery_share": _r(r_share.iloc[-1] * 100, 0),
        "setup_now": bool(setup.iloc[-1]),
        "setups": setups, "setup_stats": _stats(setups),
        "uptrend_now": bool(up.iloc[-1]),
        "setup_stats_up": _stats([r for r in setups if r.get("uptrend")]),
        "setup_stats_down": _stats([r for r in setups if not r.get("uptrend")]),
        "precedents": precedents, "precedent_stats": _stats(precedents),
        "precedent_note": prec_note,
        "library": lib, "baseline": _baseline(F),
        "stage": stage_info,
    }
    chart = {
        "dates": [str(d.date()) for d in ON.index],
        "spx": [_r(x, 2) for x in spx.reindex(ON.index).to_numpy()],
        "panic": [None if x != x else round(float(x) * 100) for x in p_share.to_numpy()],
        "recovery": [None if x != x else round(float(x) * 100) for x in r_share.to_numpy()],
    }
    return summary, chart
