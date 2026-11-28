"""Analyse LLM runs against the benchmark policies on the same demand paths.

  python analyze_llm.py                    # reads results/llm
  python analyze_llm.py --dir results/llm_mock

Outputs (in the same folder): rq1_reaction.csv, rq2_updating.csv, rq3_value.csv, tests.csv, regression.csv,
reasons.csv, SUMMARY.md, fig_*.png
RQ1  reaction size: excess orders in the advisory window relative to the same agent's NONE run (same seed),
     divided by the expected-value benchmark's excess (reaction index RI; 1 = expected-value buffer).
RQ2  updating: after a downgrade (WARN_AWAY_*), how much of the excess built under the 50% advisory is unwound
     before landfall, and how much surplus stock remains after an all-clear.
RQ3  value of the warning system (WARN; LATE too if it was run) for each model, compared with benchmarks
     (paired over seeds).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.stats import wilcoxon

from sim.bench import make_policy
from sim.core import SupplyChainSim, build_scenarios, decision_day, demand_path
from sim.metrics import boot_ci, warning_values

ROOT = Path(__file__).parent
KW = re.compile(r"typhoon|storm|port|clos|advis|warning|weather|buffer|congest|reopen", re.I)


def bench_logs(cfg, seeds, scs, targets, k_star):
    """Daily orders and run costs of benchmark policies on the LLM seeds."""
    pols = {"bench_blind": ("base_stock", 0.0, "port"), "bench_ev": ("base_stock", 1.0, "port"),
            "bench_best": ("base_stock", k_star, "port"), "bench_human": ("sterman", 0.0, "port"),
            "bench_human_ev": ("sterman", 1.0, "port")}
    rows, daily = [], []
    for name, (fam, k, scope) in pols.items():
        for seed in seeds:
            dem = demand_path(seed, cfg["chain"]["horizon"])
            for sc in scs:
                sim = SupplyChainSim(cfg, sc, dem, record_log=False, seed=seed)
                sim.run(make_policy(fam, cfg, k=k, scope=scope, targets=targets if fam == "base_stock" else None))
                s = sim.summary()
                s.update(model=name, seed=seed, scenario=sc.name)
                rows.append(s)
                for t in range(sim.T):
                    for i in range(4):
                        daily.append({"model": name, "seed": seed, "scenario": sc.name, "day": t, "echelon": i,
                                      "order": sim.A_order[t, i], "inventory": sim.A_inv[t, i],
                                      "backlog": sim.A_back[t, i]})
    return pd.DataFrame(rows), pd.DataFrame(daily)


def excess(daily, model, scenario, ref, days, echelons=range(4)):
    a = daily[(daily.model == model) & (daily.scenario == scenario) & daily.day.isin(days) & daily.echelon.isin(echelons)]
    b = daily[(daily.model == model) & (daily.scenario == ref) & daily.day.isin(days) & daily.echelon.isin(echelons)]
    ga = a.groupby("seed")["order"].sum()
    gb = b.groupby("seed")["order"].sum()
    return (ga - gb).rename("excess")


def ols(df, y, xs):
    X = np.column_stack([np.ones(len(df))] + [df[x].values for x in xs])
    beta, *_ = np.linalg.lstsq(X, df[y].values, rcond=None)
    return dict(zip(["const"] + xs, beta))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(ROOT / "results" / "llm"))
    args = ap.parse_args()
    d = Path(args.dir)
    cfg = yaml.safe_load(open(ROOT / "config.yaml"))
    L, w = cfg["typhoon"]["landfall_day"], cfg["warnings"]
    runs = pd.read_csv(d / "runs.csv")
    daily = pd.read_csv(d / "daily_log.csv")
    seeds = sorted(runs.seed.unique())
    scs = [s for s in build_scenarios(cfg) if s.name in set(runs.scenario)]
    tj = ROOT / "results" / "benchmarks" / "tuned_targets.json"
    targets = json.load(open(tj))["targets"] if tj.exists() else [20.0, 20.0, 20.0, 14.0]
    sw = ROOT / "results" / "benchmarks" / "reaction_sweep.csv"
    if sw.exists():
        s = pd.read_csv(sw)
        s = s[(s.family == "base_stock") & (s.scope == "port")]
        k_star = float(s.loc[s.V_WARN.idxmax(), "k"])
    else:
        k_star = 0.5
    brun, bdaily = bench_logs(cfg, seeds, scs, targets, k_star)
    allruns = pd.concat([runs, brun], ignore_index=True)
    alldaily = pd.concat([daily[["model", "seed", "scenario", "day", "echelon", "order", "inventory", "backlog"]],
                          bdaily], ignore_index=True)
    models = list(runs.model.unique()) + list(brun.model.unique())
    systems = [x for x in ("LATE", "WARN") if any(sc.system == x for sc in scs)]   # main design: WARN only

    # ---------- RQ3 / value ----------
    vrows, per_seed = [], {}
    for m in models:
        c = allruns[allruns.model == m].pivot(index="seed", columns="scenario", values="cost_total")
        v = warning_values(c, scs)
        per_seed[m] = v
        for sysname in systems:
            lo, hi = boot_ci(v[f"V_{sysname}"].values)
            vrows.append({"model": m, "system": sysname, "V_mean": v[f"V_{sysname}"].mean(), "V_lo": lo, "V_hi": hi,
                          "gain_suspend": v[f"gain_suspend_{sysname}"].mean(), "loss_open": v[f"loss_open_{sysname}"].mean(),
                          "E_NONE": v["E_NONE"].mean(), "cost_BASE": c["NONE_OPEN"].mean(),
                          "cost_MISS": c["NONE_SUSPEND"].mean()})
    rq3 = pd.DataFrame(vrows)
    rq3.to_csv(d / "rq3_value.csv", index=False)

    # ---------- RQ1 reaction index ----------
    dd = decision_day(cfg)          # the port authority announces its decision (suspend / stay open) on this day
    win_early = range(L - w["early_lead"], dd)   # advisory window: advisories in force, decision not yet known
    win_late = range(L - w["update_lead"], dd)
    r1 = []
    for m in models:
        for scn, win in (("WARN_TOWARD_SUSPEND", win_early), ("WARN_AWAY_SUSPEND", win_early),
                         ("LATE_TOWARD_SUSPEND", win_late), ("LATE_AWAY_SUSPEND", win_late)):
            if scn not in set(runs.scenario):
                continue
            ex = excess(alldaily, m, scn, "NONE_OPEN", win)
            ev = excess(alldaily, "bench_ev", scn, "NONE_OPEN", win)
            ri = ex / ev.replace(0, np.nan)
            row = {"model": m, "scenario": scn, "excess_chain": ex.mean(), "excess_ev": ev.mean(),
                   "RI_mean": ri.mean(), "RI_median": ri.median()}
            lo, hi = boot_ci(ri.values)
            row.update(RI_lo=lo, RI_hi=hi)
            for i in range(4):
                row[f"excess_e{i}"] = excess(alldaily, m, scn, "NONE_OPEN", win, [i]).mean()
            r1.append(row)
    rq1 = pd.DataFrame(r1)
    rq1.to_csv(d / "rq1_reaction.csv", index=False)

    # ---------- RQ2 updating ----------
    r2 = []
    up_days = range(L - w["update_lead"], dd)
    post = range(dd, min(dd + 12, cfg["chain"]["horizon"]))   # 12 days from the all-clear (stay-open notice)
    for m in models:
        if "WARN_AWAY_OPEN" not in set(runs.scenario):
            continue
        first = range(L - w["early_lead"], L - w["update_lead"])
        built = excess(alldaily, m, "WARN_AWAY_OPEN", "NONE_OPEN", first)
        after = excess(alldaily, m, "WARN_AWAY_OPEN", "NONE_OPEN", up_days)
        up_after = excess(alldaily, m, "WARN_TOWARD_OPEN", "NONE_OPEN", up_days)
        inv = alldaily[(alldaily.model == m) & alldaily.day.isin(post)]
        surplus_down = (inv[inv.scenario == "WARN_AWAY_OPEN"].groupby("seed").inventory.sum()
                        - inv[inv.scenario == "NONE_OPEN"].groupby("seed").inventory.sum())
        surplus_up = (inv[inv.scenario == "WARN_TOWARD_OPEN"].groupby("seed").inventory.sum()
                      - inv[inv.scenario == "NONE_OPEN"].groupby("seed").inventory.sum())
        r2.append({"model": m, "built_under_50pct": built.mean(), "orders_after_downgrade": after.mean(),
                   "orders_after_upgrade": up_after.mean(),
                   "update_gap": (up_after - after).mean(),
                   "surplus_inventory_after_clear_down": surplus_down.mean(),
                   "surplus_inventory_after_clear_up": surplus_up.mean()})
    rq2 = pd.DataFrame(r2)
    rq2.to_csv(d / "rq2_updating.csv", index=False)

    # ---------- paired tests: each LLM vs benchmarks ----------
    tests = []
    for m in runs.model.unique():
        for ref in ("bench_best", "bench_ev", "bench_human"):
            for sysname in systems:
                a, b = per_seed[m][f"V_{sysname}"], per_seed[ref][f"V_{sysname}"]
                diff = (a - b).dropna()
                p = wilcoxon(diff).pvalue if len(diff) >= 5 and (diff != 0).any() else np.nan
                tests.append({"model": m, "vs": ref, "system": sysname, "mean_diff": diff.mean(), "p_wilcoxon": p,
                              "n_seeds": len(diff)})
            # value vs zero
        for sysname in systems:
            v = per_seed[m][f"V_{sysname}"].dropna()
            p = wilcoxon(v).pvalue if len(v) >= 5 and (v != 0).any() else np.nan
            tests.append({"model": m, "vs": "zero", "system": sysname, "mean_diff": v.mean(), "p_wilcoxon": p,
                          "n_seeds": len(v)})
    tdf = pd.DataFrame(tests)
    if len(tdf):  # one family per system: each LLM chain against the best benchmark, Holm over the LLM chains
        tdf["p_holm"] = np.nan
        for sysname, g in tdf[tdf.vs == "bench_best"].groupby("system"):
            idx = g.p_wilcoxon.dropna().sort_values().index
            k = len(idx)
            run_max = 0
            for j, ix in enumerate(idx):
                run_max = max(run_max, min(1, (k - j) * tdf.loc[ix, "p_wilcoxon"]))
                tdf.loc[ix, "p_holm"] = run_max
    tdf.to_csv(d / "tests.csv", index=False)

    # ---------- behavioural regression (Sarkar & Kumar 2015, eq. 1, plus advisory, suspension and lagged-order terms) ----------
    regs = []
    dl = daily.copy()
    dl["net_stock"] = dl.inventory - dl.backlog
    dl["p_adv"] = dl.stated_p.fillna(0.0)
    dl["closed"] = (dl.port_status == "closed").astype(float)
    dl = dl.sort_values(["model", "seed", "scenario", "echelon", "day"])
    grp_run = dl.groupby(["model", "seed", "scenario", "echelon"])
    dl["net_stock_lag"] = grp_run.net_stock.shift(1)
    dl["order_lag"] = grp_run.order.shift(1)
    dl = dl.dropna(subset=["net_stock_lag", "order_lag"])
    xs = ["net_stock_lag", "incoming_order", "received", "supply_line", "day", "p_adv", "closed", "order_lag"]
    # prefix sharing: the six scenarios of a demand path share their first days, so each decision enters once
    dl = dl.drop_duplicates(subset=["model", "seed", "echelon", "day", "order"] + xs)
    for m, g in dl.groupby("model"):
        for e, ge in g.groupby("echelon"):
            b = ols(ge, "order", xs)
            # resample demand paths (2,000 bootstrap resamples)
            keys = sorted(ge.seed.unique())
            rng = np.random.default_rng(1)
            boots = []
            grp = {k: v for k, v in ge.groupby("seed")}
            for _ in range(2000):
                pick = [keys[j] for j in rng.integers(0, len(keys), len(keys))]
                boots.append(ols(pd.concat([grp[k] for k in pick]), "order", xs))
            bd = pd.DataFrame(boots)
            row = {"model": m, "echelon": e}
            for x in ["net_stock_lag", "supply_line", "p_adv", "closed", "order_lag"]:
                row[x] = b[x]
                row[x + "_lo"], row[x + "_hi"] = np.percentile(bd[x], [2.5, 97.5])
            row["underweights_supply_line"] = b["net_stock_lag"] < b["supply_line"]
            regs.append(row)
    reg = pd.DataFrame(regs)
    reg.to_csv(d / "regression.csv", index=False)

    # ---------- reasons ----------
    rs = daily[daily.reason.notna() & (daily.reason != "")].copy()
    rs["mentions_risk"] = rs.reason.str.contains(KW)
    rs["phase"] = np.select([rs.day < L - w["early_lead"], rs.day < dd, rs.day < L + cfg["typhoon"]["closure_days"]],
                            ["before advisories", "advisory window", "decision and suspension"], "after")
    reasons = rs.groupby(["model", "scenario", "phase"]).mentions_risk.mean().reset_index()
    reasons.to_csv(d / "reasons.csv", index=False)

    # ---------- summary + figure ----------
    md = ["# LLM experiment summary", "", f"k* (best base-stock multiplier from benchmarks) = {k_star}", "",
          "## RQ3 value of warning systems", rq3.round(2).to_markdown(index=False), "",
          "## RQ1 reaction index", rq1.round(2).to_markdown(index=False), "",
          "## RQ2 updating", rq2.round(2).to_markdown(index=False), "",
          "## Paired tests", tdf.round(4).to_markdown(index=False), "",
          "## Behavioural regression", reg.round(3).to_markdown(index=False)]
    (d / "SUMMARY.md").write_text("\n".join(md), encoding="utf-8")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7, 3.5))
        piv = rq3.pivot(index="model", columns="system", values="V_mean")
        piv.plot.bar(ax=ax)
        ax.axhline(0, color="grey", lw=0.8)
        ax.set_ylabel("value of warning system (cost units)")
        fig.tight_layout()
        fig.savefig(d / "fig_value_by_model.png", dpi=200)
    except Exception as e:  # noqa: BLE001
        print("figure skipped:", e)
    print((d / "SUMMARY.md").read_text()[:3000])


if __name__ == "__main__":
    main()
