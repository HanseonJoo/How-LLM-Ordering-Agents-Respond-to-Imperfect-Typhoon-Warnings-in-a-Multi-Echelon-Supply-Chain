"""Further numbers for Sections VI-A–VI-D of the paper that analyze_llm.py does not write out.

  python analyze_llm_extra.py   → results/llm/extra_*.csv and results/llm/EXTRA.md

1. Table IV: cost in normal weather, value of the warning V, and the change in cost from the warning on the path with a
   toward update and a suspension and on the path with an away update after which the port stays open.
2. Share of each LLM chain's loss that comes from the runs in which the port stays open (false alarms).
3. Holding and backlog cost by echelon on the toward-update-and-suspension path, with and without the warning.
4. Timing: share of the extra orders of the warning window (days 11–15) placed on days 11 and 12, and orders on days
   16–19 compared with the same suspension without a warning (toward path, whole chain).
5. Order-up-to buffers with the same reaction index (RI) as each LLM chain, importer only or every echelon, matched by
   linear interpolation over the buffer size k (steps of 0.01) on the 10 LLM demand paths. The same interpolation is
   applied path by path, and the paired difference (LLM chain minus matched buffer) gets a bootstrap interval and a
   count of the paths on which the LLM chain does worse (extra_matched_paired.csv).
6. Mean bullwhip ratio by echelon on the toward-update-and-suspension path.
7. Share of the reasons written in the warning window that name the typhoon, the port, the suspension or a closure.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from sim.bench import make_policy
from sim.core import SupplyChainSim, build_scenarios, demand_path
from sim.metrics import boot_ci

ROOT = Path(__file__).parent
LLM = ROOT / "results" / "llm"
BEN = ROOT / "results" / "benchmarks"
CFG = yaml.safe_load(open(ROOT / "config.yaml"))
H, B = CFG["chain"]["holding_cost"], CFG["chain"]["backlog_cost"]
MODELS = ["gpt-terra", "gpt-sol", "opus", "sonnet"]
WARN = ["WARN_TOWARD_SUSPEND", "WARN_TOWARD_OPEN", "WARN_AWAY_SUSPEND", "WARN_AWAY_OPEN"]
REF = {"WARN_TOWARD_SUSPEND": "NONE_SUSPEND", "WARN_AWAY_SUSPEND": "NONE_SUSPEND",
       "WARN_TOWARD_OPEN": "NONE_OPEN", "WARN_AWAY_OPEN": "NONE_OPEN"}
REASON = r"typhoon|\bports?\b|suspen|closure"
K_GRID = {"port": np.round(np.arange(0, 4.001, 0.01), 2), "all": np.round(np.arange(0, 1.501, 0.01), 2)}


def bench_daily(name, family, k, scope, seeds, scs, targets):
    rows = []
    for seed in seeds:
        dem = demand_path(seed, CFG["chain"]["horizon"], CFG["demand"]["low"], CFG["demand"]["high"])
        for sc in scs:
            pol = make_policy(family, CFG, k=k, scope=scope, targets=targets if family == "base_stock" else None)
            sim = SupplyChainSim(CFG, sc, dem, record_log=False, seed=seed)
            sim.run(pol)
            for t in range(sim.T):
                for i in range(4):
                    rows.append((name, seed, sc.name, t, i, sim.A_order[t, i], sim.A_inv[t, i], sim.A_back[t, i],
                                 sim.A_cost[t, i], dem[t]))
    return pd.DataFrame(rows, columns=["model", "seed", "scenario", "day", "echelon", "order", "inventory", "backlog",
                                       "cost", "demand"])


def weights(scs):
    return {s.name: s.weight for s in scs}


def values(costs: pd.DataFrame, w):
    """costs: index seed, columns scenario → per-seed V, gain part (suspend runs), loss part (open runs)."""
    enone = 0.5 * costs["NONE_OPEN"] + 0.5 * costs["NONE_SUSPEND"]
    ew = sum(w[s] * costs[s] for s in WARN)
    gain = sum(w[s] * (costs[REF[s]] - costs[s]) for s in WARN if "SUSPEND" in s)
    loss = sum(w[s] * (costs[s] - costs[REF[s]]) for s in WARN if "OPEN" in s)
    return enone - ew, gain, loss


def excess(daily, model, scen, days=range(11, 16), ech=range(4)):
    a = daily[(daily.model == model) & daily.day.isin(days) & daily.echelon.isin(ech)]
    x = a[a.scenario == scen].groupby("seed").order.sum()
    y = a[a.scenario == "NONE_OPEN"].groupby("seed").order.sum()
    return x - y


def main():
    seeds = list(CFG["experiment"]["seeds"])
    scs = [s for s in build_scenarios(CFG) if s.system in ("NONE", "WARN")]
    w = weights(scs)
    targets = json.load(open(BEN / "tuned_targets.json"))["targets"]
    d = pd.read_csv(LLM / "daily_log.csv")
    d = d[d.model.isin(MODELS)]
    bench = pd.concat([bench_daily("bench_ev", "base_stock", 1.0, "port", seeds, scs, targets),
                       bench_daily("bench_best", "base_stock", 0.5, "port", seeds, scs, targets),
                       bench_daily("bench_human_ev", "sterman", 1.0, "port", seeds, scs, targets)])
    cols = ["model", "seed", "scenario", "day", "echelon", "order", "inventory", "backlog", "cost"]
    alld = pd.concat([d[cols], bench[cols]])
    alld["hold_cost"] = H * alld.inventory
    alld["back_cost"] = B * alld.backlog
    md = ["# Further LLM numbers (analyze_llm_extra.py)", ""]

    # 1–2. Table 4 and the false-alarm share
    run = alld.groupby(["model", "seed", "scenario"])[["cost", "hold_cost", "back_cost"]].sum().reset_index()
    t4 = []
    for m in MODELS + ["bench_ev", "bench_best", "bench_human_ev"]:
        c = run[run.model == m].pivot(index="seed", columns="scenario", values="cost")
        V, gain, loss = values(c, w)
        t4.append({"chain": m, "cost_normal": c.NONE_OPEN.mean(), "suspension_cost": (c.NONE_SUSPEND - c.NONE_OPEN).mean(),
                   "V": V.mean(), "gain_suspend": gain.mean(), "loss_open": loss.mean(),
                   "change_toward_suspend": (c.WARN_TOWARD_SUSPEND - c.NONE_SUSPEND).mean(),
                   "change_away_open": (c.WARN_AWAY_OPEN - c.NONE_OPEN).mean(),
                   "paths_cost_higher_with_warning": int((V < 0).sum()),
                   "paths_gain_when_suspending": int((gain > 0).sum()),
                   "false_alarm_share_of_loss": loss.mean() / -V.mean() if V.mean() < 0 else np.nan})
    t4 = pd.DataFrame(t4)
    t4.to_csv(LLM / "extra_table4.csv", index=False)
    md += ["## Table 4 and the parts of V", t4.round(2).to_markdown(index=False), ""]

    # 3. cost breakdown on the toward-update-and-suspension path
    br = run[run.scenario.isin(["NONE_SUSPEND", "WARN_TOWARD_SUSPEND"])].groupby(["model", "scenario"])[
        ["hold_cost", "back_cost"]].mean().unstack()
    br.columns = [f"{a}_{b}" for a, b in br.columns]
    ech = alld[alld.scenario.isin(["NONE_SUSPEND", "WARN_TOWARD_SUSPEND"])].groupby(
        ["model", "scenario", "echelon", "seed"])[["hold_cost", "back_cost"]].sum().groupby(
        ["model", "scenario", "echelon"]).mean().unstack("scenario")
    ech.columns = [f"{a}_{b}" for a, b in ech.columns]
    ech["d_hold"] = ech.hold_cost_WARN_TOWARD_SUSPEND - ech.hold_cost_NONE_SUSPEND
    ech["d_back"] = ech.back_cost_WARN_TOWARD_SUSPEND - ech.back_cost_NONE_SUSPEND
    ech.reset_index().to_csv(LLM / "extra_breakdown_toward_suspend.csv", index=False)
    md += ["## Change in holding and backlog cost by echelon, toward update and suspension",
           ech[["d_hold", "d_back"]].round(1).unstack("echelon").to_markdown(), ""]

    # 4. timing
    tim = []
    for m in MODELS + ["bench_ev"]:
        ex = excess(alld, m, "WARN_TOWARD_SUSPEND")
        ex12 = excess(alld, m, "WARN_TOWARD_SUSPEND", days=range(11, 13))
        a = alld[(alld.model == m) & alld.day.between(16, 19)]
        s16 = a[a.scenario == "WARN_TOWARD_SUSPEND"].groupby("seed").order.sum() - \
            a[a.scenario == "NONE_SUSPEND"].groupby("seed").order.sum()
        tim.append({"chain": m, "extra_days_11_15": ex.mean(), "share_on_days_11_12": ex12.mean() / ex.mean(),
                    "orders_days_16_19_vs_no_warning": s16.mean()})
    tim = pd.DataFrame(tim)
    tim.to_csv(LLM / "extra_timing.csv", index=False)
    md += ["## Timing of the extra orders, toward path, whole chain", tim.round(3).to_markdown(index=False), ""]

    # 5. order-up-to buffers with the same RI
    ev = excess(alld, "bench_ev", "WARN_TOWARD_SUSPEND")
    rows, vseed = [], []
    for scope in ("port", "all"):
        for k in K_GRID[scope]:
            bd = bench_daily("b", "base_stock", k, scope, seeds, scs, targets)
            c = bd.groupby(["seed", "scenario"]).cost.sum().unstack()
            V, _, _ = values(c, w)
            ri = (excess(bd, "b", "WARN_TOWARD_SUSPEND") / ev).mean()
            rows.append({"scope": scope, "k": k, "RI": ri, "V": V.mean()})
            vseed.append({"scope": scope, "RI": ri, **{s: V.loc[s] for s in seeds}})
    grid = pd.DataFrame(rows)
    vseed = pd.DataFrame(vseed)
    grid.to_csv(LLM / "extra_matched_grid.csv", index=False)
    mt = []
    for m in MODELS:
        ri = (excess(alld, m, "WARN_TOWARD_SUSPEND") / ev).mean()
        c = run[run.model == m].pivot(index="seed", columns="scenario", values="cost")
        V, _, _ = values(c, w)
        r = {"chain": m, "RI": ri, "V_llm": V.mean()}
        for scope in ("port", "all"):
            g = grid[grid.scope == scope].groupby("RI").V.mean().sort_index()
            r[f"V_matched_{scope}"] = float(np.interp(ri, g.index.values, g.values))
        mt.append(r)
    mt = pd.DataFrame(mt)
    mt.to_csv(LLM / "extra_matched.csv", index=False)
    md += ["## Order-up-to buffers with the same RI (toward path)", mt.round(2).to_markdown(index=False), ""]
    pr = []
    for m in MODELS:
        ri = (excess(alld, m, "WARN_TOWARD_SUSPEND") / ev).mean()
        c = run[run.model == m].pivot(index="seed", columns="scenario", values="cost")
        V, _, _ = values(c, w)
        for scope in ("port", "all"):
            g = vseed[vseed.scope == scope].groupby("RI")[seeds].mean().sort_index()
            vb = np.array([np.interp(ri, g.index.values, g[s].values) for s in seeds])
            diff = V.reindex(seeds).values - vb
            lo, hi = boot_ci(diff)
            pr.append({"chain": m, "scope": scope, "diff_mean": diff.mean(), "ci_lo": lo, "ci_hi": hi,
                       "paths_llm_worse": int((diff < 0).sum())})
    pr = pd.DataFrame(pr)
    pr.to_csv(LLM / "extra_matched_paired.csv", index=False)
    md += ["## LLM chain minus the buffer with the same RI, path by path (toward path RI)",
           pr.round(2).to_markdown(index=False), ""]

    # 6. bullwhip on the toward-update-and-suspension path
    a = alld[alld.scenario == "WARN_TOWARD_SUSPEND"]
    dem = bench[(bench.model == "bench_ev") & (bench.scenario == "WARN_TOWARD_SUSPEND") & (bench.echelon == 0)]
    dv = dem.groupby("seed").demand.var(ddof=1)
    ov = a.groupby(["model", "seed", "echelon"]).order.var(ddof=1).unstack("echelon")
    bw = ov.div(dv, axis=0, level="seed").groupby("model").mean()
    bw.to_csv(LLM / "extra_bullwhip_toward_suspend.csv")
    md += ["## Mean bullwhip ratio, toward update and suspension", bw.round(2).to_markdown(), ""]

    # 7. reasons
    win = d[d.scenario.str.startswith("WARN") & d.day.between(11, 15)]
    rs = (win.reason.fillna("").str.contains(REASON, case=False, regex=True)
          .groupby([win.model, win.echelon]).mean() * 100).unstack("echelon")
    rs.to_csv(LLM / "extra_reasons.csv")
    md += [f"## Share of reasons in the warning window that match /{REASON}/ (%)", rs.round(0).to_markdown(), ""]

    (LLM / "EXTRA.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
