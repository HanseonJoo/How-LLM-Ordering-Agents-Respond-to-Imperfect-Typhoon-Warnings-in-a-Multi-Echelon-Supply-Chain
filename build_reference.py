"""Reference data for the simulator's port-suspension parameters (Section III-B of the paper; full method in docs/port_reference_data.md).

  python build_reference.py          # → results/port_reference_data/*.csv and a printed summary

Inputs (data/):
  global_pairs.csv         IBTrACS v04r01 tropical cyclones (>= 34 kt), Feb 2019 - Sep 2026, paired with every IMF
                           PortWatch port within 400 km of the track (closest approach, 34-kt wind radius)
  global_portcalls.csv     IMF PortWatch daily port calls (satellite AIS) for those ports

Output: results/port_reference_data/ (pair metrics, port null distributions, reference_parameters.json) and
data/global_closure_cases.csv, the 683 disruptions the simulator draws from.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
DATA = ROOT / "data"
OUT = ROOT / "results" / "port_reference_data"


def logit_fit(x: np.ndarray, y: np.ndarray):
    """Logistic regression y ~ b0 + b1 x by Newton-Raphson; returns coefficients, s.e., log-likelihood."""
    X = np.c_[np.ones(len(x)), x]
    b = np.zeros(2)
    for _ in range(100):
        p = 1 / (1 + np.exp(-X @ b))
        H = X.T @ (X * (p * (1 - p))[:, None])
        b = b + np.linalg.solve(H, X.T @ (y - p))
    p = 1 / (1 + np.exp(-X @ b))
    cov = np.linalg.inv(X.T @ (X * (p * (1 - p))[:, None]))
    ll = float((y * np.log(p) + (1 - y) * np.log(1 - p)).sum())
    return b, np.sqrt(np.diag(cov)), ll


def port_null(s: pd.Series, storm_days: list, pre=(35, 8), core=2, excl=14):
    """Rolling disruption statistics for every day of one port's series, and their storm-free null distribution.
    ratio(t) = calls(t) / median(calls[t-35 .. t-8]); minr(t) = min ratio over t-2 .. t+2;
    lost(t) = sum over t-3 .. t+4 of max(0, 1 - ratio). Null = days at least 14 days from any storm in the pair list."""
    s = s.asfreq("D", fill_value=0).astype(float)
    base = s.shift(pre[1]).rolling(pre[0] - pre[1] + 1, min_periods=20).median()
    ratio = (s / base).clip(upper=3.0)
    minr = ratio.rolling(2 * core + 1, center=True).min()
    lost = (1 - ratio).clip(lower=0).shift(-4).rolling(8).sum()          # t-3 .. t+4
    near = pd.Series(False, index=s.index)
    for t in storm_days:
        near.loc[t - pd.Timedelta(days=excl): t + pd.Timedelta(days=excl)] = True
    ok = (~near) & (base >= 3) & minr.notna()
    return s, base, ratio, minr, lost, ok


def global_ports(seed: int = 1, B: int = 500, low: float = 0.5) -> dict | None:
    fp, fs = DATA / "global_pairs.csv", DATA / "global_portcalls.csv"
    if not (fp.exists() and fs.exists()):
        return None
    pairs = pd.read_csv(fp, keep_default_na=False, na_values=[""])   # basin "NA" = North Atlantic, not missing
    ser = pd.read_csv(fs, parse_dates=["date"])
    pairs["t0"] = pd.to_datetime(pairs["t_ms"], unit="ms").dt.normalize()
    rows, nulls = [], []
    for port, g in ser.groupby("port"):
        s = g.set_index("date")["portcalls"].sort_index()
        pp = pairs[pairs.port == port]
        if pp.empty:
            continue
        s, base, ratio, minr, lost, ok = port_null(s, list(pp.t0))
        q05 = float(minr[ok].quantile(0.05)) if ok.sum() > 200 else np.nan
        nulls.append(dict(port=port, n_null=int(ok.sum()), q05_minr=q05,
                          fp_major=float(((minr[ok] < q05) & (minr[ok] <= low)).mean()) if ok.sum() > 200 else np.nan,
                          fp_half=float((minr[ok] <= low).mean()) if ok.sum() > 200 else np.nan))
        for x in pp.itertuples():
            t0 = x.t0
            if t0 not in base.index or not (base.loc[t0] >= 3) or np.isnan(q05):
                continue
            mr = float(minr.loc[t0])
            dis = int((mr < q05) and (mr <= low))            # below the port's storm-free 5th percentile and half traffic
            rec = dict(baseline=float(base.loc[t0]), min_ratio=mr, q05_port=q05, lost_days=float(lost.loc[t0]),
                       disrupted=dis, start_offset=np.nan, duration_days=np.nan, recovery_days=np.nan)
            if dis:
                win = ratio.loc[t0 - pd.Timedelta(days=2): t0 + pd.Timedelta(days=2)]
                dmin = win.idxmin()
                thr = max(low, q05)
                s0 = dmin
                while ratio.get(s0 - pd.Timedelta(days=1), 9) <= thr:
                    s0 -= pd.Timedelta(days=1)
                s1 = dmin
                while ratio.get(s1 + pd.Timedelta(days=1), 9) <= thr:
                    s1 += pd.Timedelta(days=1)
                rec["start_offset"] = (s0 - t0).days
                rec["duration_days"] = (s1 - s0).days + 1
                after = s.loc[s1 + pd.Timedelta(days=1): s1 + pd.Timedelta(days=35)].rolling(7, min_periods=7).mean()
                okd = after[after >= 0.9 * base.loc[t0]]
                rec["recovery_days"] = ((okd.index[0] - pd.Timedelta(days=6)) - s1).days if len(okd) else np.nan
                # catch-up: days after the disruption until extra calls have made up half of the calls lost
                Bt = float(base.loc[t0])
                deficit = float((Bt - s.loc[s0:s1]).clip(lower=0).sum())
                rec["deficit_calls"] = deficit
                rec["deficit_days"] = deficit / Bt
                surplus = (s.loc[s1 + pd.Timedelta(days=1): s1 + pd.Timedelta(days=28)] - Bt).cumsum()
                hit = surplus[surplus >= 0.5 * deficit]
                rec["catchup50_days"] = (hit.index[0] - s1).days if (len(hit) and deficit > 0) else np.nan
                rec["made_up_28d"] = float(surplus.iloc[-1] / deficit) if (len(surplus) and deficit > 0) else np.nan
            rows.append({**{k: getattr(x, k) for k in ("sid", "name", "basin", "port", "pname", "cty", "vc", "d_km",
                                                       "w", "wmax", "r34_km", "margin34_km", "in34_h")},
                         "t0": t0.date(), **rec})
    g = pd.DataFrame(rows)
    nl = pd.DataFrame(nulls)
    good = set(nl[(nl.q05_minr > 0) & (nl.fp_major <= 0.06)].port)   # zero-heavy ports cannot show a closure
    g["port_ok"] = g.port.isin(good)
    g_all = g
    g = g[g.port_ok].copy()
    OUT.mkdir(parents=True, exist_ok=True)
    g_all.to_csv(OUT / "global_pair_metrics.csv", index=False)
    nl.to_csv(OUT / "global_port_null.csv", index=False)
    res = {"n_pairs": len(g), "n_ports": g.port.nunique(), "n_storms": g.sid.nunique(),
           "false_positive_rate": float(nl[nl.port.isin(good)].fp_major.mean()),
           "ports_dropped_noisy": int(nl.port.nunique() - len(good))}
    rng = np.random.default_rng(seed)
    # share of pairs disrupted, 95% interval over 2,000 bootstrap samples of storms (ports hit by one storm together)
    by_storm = g.groupby("sid").disrupted.agg(["sum", "size"])
    rng_share = np.random.default_rng(seed + 100)
    boot = []
    for _ in range(2000):
        bs = by_storm.iloc[rng_share.integers(0, len(by_storm), len(by_storm))]
        boot.append(bs["sum"].sum() / bs["size"].sum())
    res["disrupted_share"] = dict(p=float(g.disrupted.mean()), lo=float(np.percentile(boot, 2.5)),
                                  hi=float(np.percentile(boot, 97.5)), boot_min=float(np.min(boot)),
                                  k=int(g.disrupted.sum()), n=len(g), n_countries=int(g.cty.nunique()))
    for name, col in (("distance", "d_km"), ("margin", "margin34_km")):
        d = g[g[col].notna()]
        x, y = d[col].values / 100.0, d.disrupted.values
        b, se, ll = logit_fit(x, y)
        p0 = y.mean()
        ll0 = float((y * np.log(p0) + (1 - y) * np.log(1 - p0)).sum())
        sids = d.sid.unique()
        by = {s_: d[d.sid == s_] for s_ in sids}
        x50 = []
        for _ in range(B):                      # cluster bootstrap over storms
            dd = pd.concat([by[s_] for s_ in rng.choice(sids, len(sids))])
            try:
                bb, _, _ = logit_fit(dd[col].values / 100.0, dd.disrupted.values)
                if bb[1] < 0:
                    x50.append(-bb[0] / bb[1] * 100)
            except np.linalg.LinAlgError:
                pass
        res[f"logit_{name}"] = dict(n=len(d), b0=b[0], b1_per_100km=b[1], se1=se[1], x50_km=-b[0] / b[1] * 100,
                                    x50_lo=np.percentile(x50, 2.5), x50_hi=np.percentile(x50, 97.5),
                                    mcfadden_r2=1 - ll / ll0)
    res["by_distance"] = g.groupby(pd.cut(g.d_km, [0, 50, 100, 150, 200, 300, 400]), observed=True).agg(
        n=("disrupted", "size"), disrupted=("disrupted", "mean"), lost_days=("lost_days", "mean"))
    res["by_basin"] = g.groupby("basin").agg(n=("disrupted", "size"), disrupted=("disrupted", "mean"))
    dis = g[g.disrupted == 1]
    res["by_exposure"] = g.assign(inside34=g.in34_h > 0).groupby("inside34").agg(n=("disrupted", "size"),
                                                                              disrupted=("disrupted", "mean"))
    res["by_margin"] = g.groupby(pd.cut(g.margin34_km, [-1000, -300, -200, -100, 0, 100, 200, 400]), observed=True).agg(
        n=("disrupted", "size"), disrupted=("disrupted", "mean"))
    res["disrupted_stats"] = dis[["start_offset", "duration_days", "deficit_days", "catchup50_days", "made_up_28d",
                                  "recovery_days", "lost_days"]].describe(
        percentiles=[0.1, 0.25, 0.5, 0.75, 0.9])
    rm = (dis.catchup50_days / dis.duration_days).replace([np.inf, -np.inf], np.nan)
    res["recovery_multiple"] = rm.describe(percentiles=[0.1, 0.25, 0.5, 0.75, 0.9])
    res["start_offset_dist"] = dis.start_offset.value_counts(normalize=True).sort_index()
    res["dis"] = dis
    return res


DECILES = np.arange(0.05, 1.0, 0.10)          # 10 equal-probability points: 5th, 15th, ..., 95th percentile


def reference_parameters(gl: dict) -> dict:
    """Translate the statistics into the simulator's draw lists (config.yaml, typhoon block).

    - global_closure_cases.csv: each detected disruption gives one (lead, length) pair, drawn jointly by the simulator.
      The first day of low calls, counted from the day of closest approach, becomes the lead in hours, with the
      suspension starting at 00:00 of that day (24 h per day before); leads are kept within 0-48 h so that the
      authority's decision two days before landfall precedes every suspension (10% start earlier, 3% later).
      The length is the lost traffic in days of normal traffic, times 24 h.
    - recovery_multiple_cases: in the simulator a queue of D days of traffic clears in m*D days at a constant extra
      rate, so half of it clears in m*D/2 days; hence m = 2 * (days to make up half of the lost calls) / (days of
      disruption). Ten equal-probability points (deciles) of the events that made up half within 28 days.
    """
    dis = gl["dis"]
    cases = pd.DataFrame({"lead_h": (-dis.start_offset * 24).clip(0, 48) + 0.0,
                          "duration_h": (dis.deficit_days * 24).round(2),
                          "storm": dis.name, "port": dis.port, "date": dis.t0})
    cases.to_csv(DATA / "global_closure_cases.csv", index=False)
    m = (2 * dis.catchup50_days / dis.duration_days).replace([np.inf, -np.inf], np.nan).dropna()
    out = {"global_cases_n": int(len(cases)),
           "closure_days": round(float(dis.deficit_days.median()), 2),
           "closure_lead_hours": float(cases.lead_h.mode().iloc[0]),
           "global_lead_share": {f"{int(k)} h": round(float(v), 3) for k, v in
                                 cases.lead_h.value_counts(normalize=True).sort_index().items()},
           "global_duration_median_h": round(float(cases.duration_h.median()), 1),
           "global_duration_hours_deciles": [round(float(v) * 24, 1) for v in dis.deficit_days.quantile(DECILES)],
           "recovery_multiple_cases": [round(float(v), 2) for v in m.quantile(DECILES)],
           "recovery_n": int(len(m)),
           "recovery_share_made_up_half": float(dis.catchup50_days.notna().mean())}
    import json
    (OUT / "reference_parameters.json").write_text(json.dumps(out, indent=1))
    return out


def main():
    gl = global_ports()
    if gl is None:
        print("global PortWatch files not found (data/global_pairs.csv, data/global_portcalls.csv)")
        return
    ds = gl["disrupted_share"]
    print(f"GLOBAL: {gl['n_pairs']} storm-port pairs, {gl['n_ports']} ports in {ds['n_countries']} countries, "
          f"{gl['n_storms']} storms; storm-free false-alarm rate {gl['false_positive_rate']:.3f}")
    print(f"disrupted: {ds['k']}/{ds['n']} = {ds['p']:.3f} [{ds['lo']:.3f}, {ds['hi']:.3f}] "
          f"(storm bootstrap; lowest {ds['boot_min']:.3f})")
    for k in ("logit_distance", "logit_margin"):
        v = gl[k]
        print(f"{k}: n={v['n']}  50% point {v['x50_km']:.0f} km [{v['x50_lo']:.0f}, {v['x50_hi']:.0f}]  "
              f"slope {v['b1_per_100km']:.2f}/100 km  McFadden R2 {v['mcfadden_r2']:.2f}")
    print(f"noisy ports dropped: {gl['ports_dropped_noisy']}")
    for k in ("by_distance", "by_margin", "by_exposure", "by_basin", "disrupted_stats", "recovery_multiple",
              "start_offset_dist"):
        print(k); print(gl[k].round(3))
    ref = reference_parameters(gl)
    print("\nsimulator draw lists →", OUT / "reference_parameters.json", "and", DATA / "global_closure_cases.csv")
    for k_, v_ in ref.items():
        print(f"  {k_}: {v_}")


if __name__ == "__main__":
    main()
