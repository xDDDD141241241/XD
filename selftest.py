"""
Offline validation. No network. Generates synthetic series for every input,
runs the whole pipeline, and checks the invariants that actually matter:
weight renormalisation on failed feeds, percentile orientation, and that a
manufactured crisis pushes the score up and the regime down.
"""
import numpy as np
import pandas as pd


def synth(n=1400, seed=3, crisis=False):
    idx = pd.bdate_range("2020-01-01", periods=n)
    rng = np.random.default_rng(seed)

    def walk(base, vol, floor=0.5):
        return pd.Series(np.maximum(base + np.cumsum(rng.normal(0, vol, n)), floor),
                         index=idx)

    m = {"vix": walk(18, 0.30), "vix9d": walk(17, 0.35), "vix3m": walk(20, 0.25),
         "vvix": walk(95, 1.1), "move": walk(100, 1.4)}
    spy = pd.Series(300 * np.exp(np.cumsum(rng.normal(0.0004, 0.010, n))), index=idx)
    m["spy"] = spy
    m["rsp"] = pd.Series(140 * np.exp(np.cumsum(rng.normal(0.0003, 0.010, n))), index=idx)
    m["tlt"] = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0000, 0.008, n))), index=idx)
    oas = walk(4.0, 0.04, floor=1.5)
    for tic, base, dr, vol in (("uup",28,0.0000,0.004),("fxy",62,-0.0001,0.005),
                               ("fxf",105,0.0001,0.005),("gld",180,0.0003,0.008),
                               ("iwv",280,0.0004,0.010)):
        m[tic] = pd.Series(base*np.exp(np.cumsum(rng.normal(dr,vol,n))), index=idx)
    m["xlu"] = pd.Series(70*np.exp(np.cumsum(rng.normal(0.0002,0.008,n))), index=idx)
    m["xlp"] = pd.Series(75*np.exp(np.cumsum(rng.normal(0.0002,0.007,n))), index=idx)
    fred = {"hy_oas": oas,
            "ccc_oas": walk(9.0, 0.09, floor=3.0),
            "bb_oas": walk(2.6, 0.03, floor=1.0),
            "nfci": walk(-0.4, 0.01, floor=-2.0),
            "fed_assets": walk(7.5e6, 4000.0, floor=1e6),
            "tga": walk(6.0e5, 8000.0, floor=1e4),
            "rrp": walk(4.0e5, 6000.0, floor=1.0)}

    br = {
        "ad_line": pd.Series(np.cumsum(rng.normal(2, 45, n)), index=idx),
        "pct_above_20": pd.Series(np.clip(rng.normal(58, 14, n), 0, 100), index=idx),
        "nh_nl": pd.Series(rng.normal(40, 45, n), index=idx),
        "adv_ratio": pd.Series(np.clip(rng.normal(0.53, 0.11, n), 0, 1), index=idx),
    }
    br["nhnl_line"] = br["nh_nl"].cumsum()
    _thrust_inputs(br, rng)

    if crisis:
        tail = slice(n - 30, n)
        m["vix"].iloc[tail] *= 2.6
        m["vix9d"].iloc[tail] *= 3.0
        m["vix3m"].iloc[tail] *= 1.7
        m["vvix"].iloc[tail] *= 1.6
        m["move"].iloc[tail] *= 1.5
        oas.iloc[tail] *= 2.2
        m["spy"].iloc[tail] *= np.linspace(1.0, 0.74, 30)
        # a real crisis hits credit quality, conditions and liquidity too --
        # leaving them calm made the synthetic crisis milder than any real one
        fred["ccc_oas"].iloc[tail] *= 2.6
        fred["nfci"].iloc[tail] += 1.8
        fred["fed_assets"].iloc[tail] *= 0.97
        m["xlu"].iloc[tail] *= 1.04
        m["xlp"].iloc[tail] *= 1.03

    if crisis:
        # Degrade only the tail. Percentiles rank the latest value against its
        # OWN history, so shifting a whole series does nothing -- a mistake
        # that made an earlier version of this test pass for the wrong reason.
        t = slice(n - 30, n)
        br["ad_line"].iloc[t] = br["ad_line"].iloc[n - 31] + np.cumsum(
            rng.normal(-260, 60, 30))
        br["pct_above_20"].iloc[t] = np.clip(rng.normal(11, 6, 30), 0, 100)
        br["nh_nl"].iloc[t] = rng.normal(-230, 50, 30)
        br["nhnl_line"] = br["nh_nl"].cumsum()
        for tic, mult in (("iwv",0.80),("gld",1.05),("uup",1.04),("fxy",1.06),("fxf",1.05)):
            m[tic].iloc[t] *= np.linspace(1.0, mult, 30)
        br["adv_ratio"].iloc[t] = np.clip(rng.normal(0.28, 0.08, 30), 0, 1)
        # the confirmation gap needs price to fall WITH breadth for the crisis
        # case; the synthetic A/D line is otherwise independent of price
        br["ad_line"].iloc[t] = br["ad_line"].iloc[n - 31] + np.cumsum(
            rng.normal(-400, 60, 30))
        _thrust_inputs(br, rng)

    return m, fred, br


def _thrust_inputs(br, rng):
    """Raw counts and volumes consistent with the synthetic advancing share."""
    ar = br["adv_ratio"]
    br["adv"] = (ar * 500).round()
    br["dec"] = 500 - br["adv"]
    tot = pd.Series(rng.uniform(2e9, 4e9, len(ar)), index=ar.index)
    share = np.clip(ar + rng.normal(0, 0.04, len(ar)), 0.01, 0.99)
    br["up_vol"], br["dn_vol"] = tot * share, tot * (1 - share)
    br["pct_hi20"] = pd.Series(np.clip(rng.normal(12, 7, len(ar)), 0, 100), index=ar.index)


def thrust_checks(R) -> bool:
    """
    Plant one textbook thrust in calm data: two weeks of heavy selling with a
    panic day, then a week of near-total buying. Every rule should find it at
    the planted spot, nothing should fire before the data says so, and cutting
    the data off must not change any event that happened before the cut.
    """
    import thrusts as T
    ok = True
    m, fr, br = synth(n=900, seed=5)
    idx = br["adv_ratio"].index
    a, b = 600, 610                          # selling, then buying
    br["adv_ratio"].iloc[a:b] = 0.22
    br["adv_ratio"].iloc[b:b + 8] = 0.86
    br["pct_hi20"].iloc[b + 6] = 70
    _thrust_inputs_keep = br["pct_hi20"].copy()
    rng = np.random.default_rng(1)
    _thrust_inputs(br, rng)
    br["pct_hi20"] = _thrust_inputs_keep
    br["up_vol"].iloc[a + 3], br["dn_vol"].iloc[a + 3] = 1e8, 3e9      # 90% down day
    br["up_vol"].iloc[b + 1], br["dn_vol"].iloc[b + 1] = 3e9, 1e8      # 90% up day
    rep = T.thrust_report(br, m["spy"])
    near = {it["id"]: [e["date"] for e in it["events"]
                       if b <= idx.get_loc(pd.Timestamp(e["date"])) <= b + 10]
            for it in rep["items"]}
    missing = [k for k, v in near.items() if not v]
    print(f"thrusts: planted at {idx[b].date()}, found by "
          f"{len(near) - len(missing)} of {len(near)} rules; "
          f"confluence events {len(rep['confluence']['events'])}")
    if missing:
        print("FAIL: planted thrust not found by:", ", ".join(missing)); ok = False
    if not any(b <= idx.get_loc(pd.Timestamp(e["date"])) <= b + 25
               for e in rep["confluence"]["events"]):
        print("FAIL: planted thrust did not register as a cluster"); ok = False
    early = [k for k, it in near.items() for e in it
             if idx.get_loc(pd.Timestamp(e)) < b]
    if early:
        print("FAIL: thrust fired before the buying began:", early); ok = False

    cut = idx[b + 4]
    trim = {k: v.loc[:cut] for k, v in br.items()}
    part = T.thrust_report(trim, m["spy"].loc[:cut])
    full_ev = {it["id"]: [e["date"] for e in it["events"] if pd.Timestamp(e["date"]) <= cut]
               for it in rep["items"]}
    part_ev = {it["id"]: [e["date"] for e in it["events"]] for it in part["items"]}
    if full_ev != part_ev:
        print("FAIL: thrust events change when later data is removed (lookahead)"); ok = False
    for it in part["items"]:
        for e in it["events"]:
            if pd.Timestamp(e["date"]) > cut - pd.Timedelta(days=3) and e.get("r21") is not None:
                print("FAIL: a forward return was filled in from data that does not exist")
                ok = False
    return ok


def run_selftest() -> int:
    import risk_monitor as R
    ok = True

    calm_m, calm_oas, calm_br = synth(crisis=False)
    crisis_m, crisis_oas, crisis_br = synth(crisis=True)

    calm = R.assemble(calm_m, calm_oas, calm_br, [])
    crisis = R.assemble(crisis_m, crisis_oas, crisis_br, [])

    print(f"calm    score {calm['score']:>5}  band {calm['band']:<9} "
          f"regime {calm['regime']['name']}")
    print(f"crisis  score {crisis['score']:>5}  band {crisis['band']:<9} "
          f"regime {crisis['regime']['name']}")
    print(f"\nindicators built: {len(calm['indicators'])}")
    for i in sorted(crisis["indicators"], key=lambda x: -x["percentile"])[:6]:
        print(f"  {i['id']:<16} {i['display']:>9}  pctl {i['percentile']:>5}  w{i['weight']}")

    print("\nsignals fired in crisis:")
    for s in crisis["signals"]:
        print(f"  {'FIRED ' if s['fired'] else '      '} {s['id']}")

    # invariant 1: crisis must score materially higher
    if not crisis["score"] > calm["score"] + 15:
        print("FAIL: crisis did not raise the score"); ok = False

    # invariant 2: dropping feeds must renormalise, not deflate
    partial = R.assemble({k: v for k, v in crisis_m.items() if k in ("vix", "spy")},
                         None, {}, ["simulated outage"])
    print(f"\ndegraded run: {len(partial['indicators'])} indicators, "
          f"score {partial['score']} (weights renormalised)")
    if partial["score"] != partial["score"] or partial["score"] < 20:
        print("FAIL: degraded run collapsed"); ok = False

    # invariant 3: inverted percentiles point the right way
    b = [i for i in crisis["indicators"] if i["id"] == "pct_above_20"]
    if b and b[0]["percentile"] < 50:
        print("FAIL: low breadth should read as HIGH danger"); ok = False

    # invariant 4: score is bounded
    for p in (calm, crisis, partial):
        if not 0 <= p["score"] <= 100:
            print("FAIL: score out of bounds"); ok = False

    # invariant 5: no lookahead in the gauge history. Rebuild every gauge on
    # data cut off at a past date; its reading ON that date must match the
    # reading the full-history run stored for it. If any gauge peeks at later
    # data, the what-happened-next tables would be flattering fiction.
    m, fr, br = synth(crisis=False)
    cut = m["spy"].index[900]
    trim = lambda d: {k: (v.loc[:cut] if hasattr(v, "loc") else v) for k, v in d.items()}
    full = R.gauge_readings(R.indicator_specs(m, fr, br))
    part = R.gauge_readings(R.indicator_specs(trim(m), trim(fr), trim(br)))
    leaks = [k for k in full if k in part and cut in part[k].index
             and abs(float(full[k].get(cut, np.nan)) - float(part[k].loc[cut])) > 1e-6]
    print(f"\nlookahead check at {cut.date()}: {len(part)} gauges compared, "
          f"{len(leaks)} disagree")
    if leaks:
        print("FAIL: gauge readings use future data:", ", ".join(leaks)); ok = False

    # invariant 6: the price state names a stalled market near its high
    spy = m["spy"].copy()
    top = float(spy.iloc[:-40].max()) * 1.01
    spy.iloc[-41] = top                                    # a genuine new high...
    spy.iloc[-40:] = top * np.linspace(0.985, 0.975, 40)   # ...then 40 flat sessions just under it
    st = R.price_state_now(spy)
    print(f"price state on a stalled tape: {st.get('label')} "
          f"({st.get('days_since_high')} sessions since high)")
    if st.get("state") != "range_high":
        print("FAIL: a stall just under the high was not read as range-bound"); ok = False

    ok = membership_checks(R) and ok
    ok = thrust_checks(R) and ok
    ok = lows_checks() and ok
    print("\nSELFTEST", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(run_selftest())


def membership_checks(R) -> bool:
    """
    The survivorship fix and the sector split. A stock that soars before it
    joins the index must not lift breadth before it joins; a stock that is
    removed must stop counting; renames must carry a company's record across;
    and the sector table must point at the group that is actually weak.
    """
    ok = True
    idx = pd.bdate_range("2021-01-01", periods=400)
    rng = np.random.default_rng(11)
    cols = [f"S{i:03d}" for i in range(150)] + ["RISER", "FALLER"]
    px = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (400, 152)), 0)),
                      index=idx, columns=cols)
    px["RISER"] = 50 * np.exp(np.arange(400) * 0.004)       # up every day
    px["FALLER"] = 80 * np.exp(-np.arange(400) * 0.004)     # down every day
    join, leave = idx[300], idx[200]
    rows = pd.DataFrame(
        [[c, "2000-01-01", ""] for c in cols[:150]]
        + [["RISER", str(join.date()), ""],
           ["FALLER", "2000-01-01", str(leave.date())]],
        columns=["ticker", "start_date", "end_date"])
    iv = R.resolve_membership(rows, None)
    mask = R.membership_mask(iv, idx, px.columns)
    if mask.loc[idx[299], "RISER"] or not mask.loc[idx[300], "RISER"]:
        print("FAIL: membership start date not respected"); ok = False
    if not mask.loc[idx[199], "FALLER"] or mask.loc[idx[200], "FALLER"]:
        print("FAIL: membership end date not respected"); ok = False

    fixed = R.compute_breadth(px, mask)
    naive = R.compute_breadth(px)               # old behaviour: everyone, always
    # Before RISER joins and after FALLER leaves, the fixed line must ignore
    # both; the naive one counts RISER's run-up and FALLER's slide.
    early = slice(idx[30], idx[190])            # FALLER a member, RISER not
    gap = (naive["ad_line"].diff()[early] - fixed["ad_line"].diff()[early])
    if not np.allclose(gap, 1):                 # naive wrongly adds RISER's +1
        print("FAIL: a stock was counted before it joined the index"); ok = False
    late = slice(idx[210], idx[290])            # neither a member
    gap = (naive["ad_line"].diff()[late] - fixed["ad_line"].diff()[late])
    if not np.allclose(gap, 0):                 # +1 RISER, -1 FALLER cancel
        print("FAIL: removed/not-yet-added stocks leaked into the count"); ok = False

    # renames: FB -> META must become one continuous META record
    rn = pd.DataFrame([["FB", "2013-12-23", "2022-06-09"],
                       ["META", "2022-06-09", ""],
                       ["XYZ", "2015-01-01", "2022-06-09"]],
                      columns=["ticker", "start_date", "end_date"])
    iv = R.resolve_membership(rn, None)
    if sorted(iv.loc[iv.symbol == "META", "start"].dt.year) != [2013, 2022]:
        print("FAIL: rename did not carry FB's membership to META"); ok = False
    if "XYZ" not in set(iv.symbol):
        print("FAIL: an unrelated removal was treated as a rename"); ok = False

    # sector split: make one sector clearly weak and check it lands on top
    sec = {c: ("Weak" if i < 40 else "Strong") for i, c in enumerate(cols)}
    px2 = px.copy()
    px2.iloc[-25:, :40] *= np.linspace(1, 0.85, 25)[:, None]
    px2.iloc[-25:, 40:150] *= np.linspace(1, 1.05, 25)[:, None]
    spy = px2.iloc[:, :150].mean(axis=1)
    out = R.sector_breadth(px2, mask, sec, None, spy)
    s = {x["name"]: x for x in out["sectors"]}
    if out["sectors"][0]["name"] != "Weak" or s["Weak"]["above20"] > 20 \
            or s["Weak"]["share_of_weak"] < 50:
        print("FAIL: sector table did not identify the weak sector"); ok = False
    if out["total"]["n"] != 151:                # 150 + RISER (joined); FALLER gone
        print("FAIL: sector table counted non-members"); ok = False
    cov = R.universe_coverage(px.drop(columns=["FALLER"]), mask)
    if not (cov["worst"] < 100 and cov["today"] == 100):
        print("FAIL: coverage did not notice a member with no prices"); ok = False

    print(f"membership: weak sector {s['Weak']['above20']}% above 20-day, "
          f"{s['Weak']['share_of_weak']}% of the weak names; "
          f"coverage worst {cov['worst']}%")
    return ok


def lows_checks() -> bool:
    """
    Plant a crash and a recovery in 40 years of calm synthetic prices. The
    low-finding setup must appear after the low (never before it), the
    precedent finder must recognise an earlier planted copy, and cutting the
    data off must not change anything that happened before the cut.
    """
    import lows as Lw
    ok = True
    n = 10000
    idx = pd.bdate_range("1985-01-01", periods=n)
    rng = np.random.default_rng(9)

    def series(beta, base, vol):
        r = rng.normal(0.0003, vol, n)
        return r

    base_r = rng.normal(0.0003, 0.009, n)
    def plant(r, at):
        r[at:at + 12] = -0.022                          # three weeks of selling
        r[at + 5] = -0.055                              # one crash day
        r[at + 12:at + 20] = 0.0                        # the low holds...
        r[at + 20:at + 26] = 0.018                      # ...then a hard rally
    for at in (5000, 9000):
        plant(base_r, at)
    mk = lambda beta, b: pd.Series(b * np.exp(np.cumsum(base_r * beta + rng.normal(0, .002, n))), index=idx)
    px = {"spx": mk(1.0, 100), "comp": mk(1.3, 200), "ndx": mk(1.4, 150),
          "sox": mk(2.0, 50), "rut": mk(1.2, 80)}
    vix = pd.Series(np.clip(16 + rng.normal(0, 1, n), 9, None), index=idx)
    for at in (5000, 9000):
        vix.iloc[at + 3:at + 16] = 45
    px["vix"] = vix
    vol = {"spx": pd.Series(rng.uniform(1e9, 1.2e9, n), index=idx)}
    for at in (5000, 9000):
        vol["spx"].iloc[at:at + 14] *= 2

    S, C = Lw.report(px, vol)
    found = [e["date"] for e in S["setups"]
             if 9000 + 10 <= idx.get_loc(pd.Timestamp(e["date"])) <= 9000 + 40]
    early = [e["date"] for e in S["setups"]
             if 9000 - 30 <= idx.get_loc(pd.Timestamp(e["date"])) < 9000 + 12]
    print(f"lows: {S['n_conditions']} conditions, {len(S['setups'])} setups in "
          f"{n} sessions; planted low found: {bool(found)}")
    if not found:
        print("FAIL: planted crash-and-recovery did not produce a setup"); ok = False
    if early:
        print("FAIL: setup fired before the low was in:", early); ok = False

    cut = idx[9000 + 30]
    tp = {k: v.loc[:cut] for k, v in px.items()}
    tv = {k: v.loc[:cut] for k, v in vol.items()}
    S2, _ = Lw.report(tp, tv)
    a = [e["date"] for e in S["setups"] if pd.Timestamp(e["date"]) <= cut]
    b = [e["date"] for e in S2["setups"]]
    if a != b:
        print("FAIL: low setups change when later data is removed (lookahead)"); ok = False
    if S2["precedents"] and not any(4990 <= idx.get_loc(pd.Timestamp(p["date"])) <= 5060
                                    for p in S2["precedents"]):
        print("FAIL: precedent finder missed the identical earlier episode"); ok = False
    if not S2["precedents"]:
        print("FAIL: no precedents found at the planted low"); ok = False
    return ok
