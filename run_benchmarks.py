"""Benchmark experiments that need no LLM. Results → results/benchmarks/, figures → figures/.

  python run_benchmarks.py            # full (1000 seeds per cell, ~10 min on 2 cores)
  python run_benchmarks.py --quick    # 150 seeds, for a fast check
"""
from __future__ import annotations

import argparse
import itertools
import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from sim.bench import run_grid, tune_base_stock, with_overrides
from sim.core import SupplyChainSim, build_scenarios, demand_path
from sim.metrics import boot_ci
from sim.policies import BaseStock, Sterman

ROOT = Path(__file__).parent
OUT = ROOT / "results" / "benchmarks"
FIG = ROOT / "figures"


def cell(args):
    cfg, family, k, scope, targets, seeds, tag = args
    runs, vals = run_grid(cfg, family, seeds, k=k, scope=scope, targets=targets)
    row = {"tag": tag, "family": family, "k": k, "scope": scope}
    for sys in [x for x in ("LATE", "WARN") if f"V_{x}" in vals]:
        v = vals[f"V_{sys}"]
        lo, hi = boot_ci(v.values, B=5000 if tag == "llmpaths" else 2000)  # 10 LLM paths: as for the LLM runs
        row.update({f"V_{sys}": v.mean(), f"V_{sys}_lo": lo, f"V_{sys}_hi": hi,
                    f"V_{sys}_pct": 100 * v.mean() / vals["E_NONE"].mean(),
                    f"gain_suspend_{sys}": vals[f"gain_suspend_{sys}"].mean(),
                    f"loss_open_{sys}": vals[f"loss_open_{sys}"].mean()})
    cs = runs.groupby("scenario")["cost_total"].mean().to_dict()
    row.update({f"C_{s}": c for s, c in cs.items()})
    row["E_NONE"] = vals["E_NONE"].mean()
    bw = runs[runs.scenario == "WARN_TOWARD_SUSPEND"][[f"bullwhip_e{i}" for i in range(4)]].mean()
    row.update({f"bw_WARN_TOWARD_SUSPEND_e{i}": bw[f"bullwhip_e{i}"] for i in range(4)})
    return row


def sensitivity_jobs(cfg, targets, seeds):
    """One-at-a-time changes to the base case, importer-only buffer, k in benchmarks.sensitivity.multipliers."""
    sens = cfg["benchmarks"]["sensitivity"]
    fx = {"typhoon__closure_mode": "fixed"}
    variants = ([("congestion_cap", {**fx, "typhoon__congestion_cap": c}) for c in (4.5, 6)] +
                [("global_draws", {"typhoon__closure_mode": "empirical"})] +
                [("probabilities", {"warnings__p_high": a, "warnings__p_low": b}) for a, b in sens["probabilities"]] +
                [("early_lead", {"warnings__early_lead": e}) for e in sens["early_lead"]])
    jobs = []
    for (name, ov), fam, k in itertools.product(variants, ["base_stock", "sterman"],
                                                sens.get("multipliers", [0.5, 1.0])):
        c = with_overrides(cfg, **ov)
        tag = f"sens:{name}=" + ",".join(f"{kk.split('__')[1]}={vv}" for kk, vv in ov.items()
                                         if kk != "typhoon__closure_mode")
        jobs.append((c, fam, k, "port", targets if fam == "base_stock" else None, seeds, tag))
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--sens-only", action="store_true", help="rerun only the one-at-a-time sensitivity table")
    args = ap.parse_args()
    cfg = yaml.safe_load(open(ROOT / "config.yaml"))
    bc = cfg["benchmarks"]
    n = 150 if args.quick else bc["seeds"]
    seeds = list(range(n))
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(exist_ok=True)

    # 0) tuned base-stock levels (no-typhoon scenario, separate tuning seeds)
    if args.sens_only:
        targets = json.load(open(OUT / "tuned_targets.json"))["targets"]
        sens_jobs = sensitivity_jobs(cfg, targets, seeds)
        with Pool(2) as pool:
            rows = pool.map(cell, sens_jobs)
        pd.DataFrame(rows).to_csv(OUT / "sensitivity.csv", index=False)
        print("sensitivity →", OUT / "sensitivity.csv")
        return
    targets = tune_base_stock(cfg, range(5000, 5000 + min(n, 400)))
    json.dump({"targets": targets}, open(OUT / "tuned_targets.json", "w"))
    print("tuned order-up-to levels:", targets)

    # 1) reaction sweep
    jobs = []
    for fam, scope, k in itertools.product(["base_stock", "sterman"], ["port", "all"], bc["fine_multipliers"]):
        jobs.append((cfg, fam, k, scope, targets if fam == "base_stock" else None, seeds, "sweep"))
    # 1b) the same sweep on the LLM experiment's demand paths (paired benchmark for the LLM runs)
    llm_seeds = list(cfg["experiment"]["seeds"])
    for fam, scope, k in itertools.product(["base_stock", "sterman"], ["port", "all"], bc["fine_multipliers"]):
        jobs.append((cfg, fam, k, scope, targets if fam == "base_stock" else None, llm_seeds, "llmpaths"))
    # 2) one-at-a-time sensitivity, port scope
    jobs += sensitivity_jobs(cfg, targets, seeds)
    with Pool(2) as pool:
        rows = pool.map(cell, jobs)
    df = pd.DataFrame(rows)
    df[df.tag == "sweep"].to_csv(OUT / "reaction_sweep.csv", index=False)
    df[df.tag == "llmpaths"].to_csv(OUT / "reaction_sweep_llmpaths.csv", index=False)
    df = df[df.tag != "llmpaths"]
    df[df.tag != "sweep"].to_csv(OUT / "sensitivity.csv", index=False)

    # 3) validation: bullwhip under the human-like heuristic with no typhoon (cf. Croson & Donohue 2006)
    base = [s for s in build_scenarios(cfg) if s.name == "NONE_OPEN"][0]
    val = []
    for seed in seeds:
        dem = demand_path(seed, cfg["chain"]["horizon"])
        for fam, pol in (("sterman", Sterman()), ("base_stock", BaseStock(targets))):
            sim = SupplyChainSim(cfg, base, dem, record_log=False)
            sim.run(pol)
            s = sim.summary()
            val.append({"family": fam, "seed": seed, **{f"bw_e{i}": s[f"bullwhip_e{i}"] for i in range(4)},
                        "amplifies": sum(s[f"order_var_e{i+1}"] > s[f"order_var_e{i}"] for i in range(3)) / 3})
    vdf = pd.DataFrame(val)
    vdf.groupby("family").mean(numeric_only=True).drop(columns="seed").to_csv(OUT / "validation_bullwhip.csv")

    # 4) figures
    figures(df[df.tag == "sweep"], cfg, targets)
    summary_md(df, vdf, targets, n)
    print("done →", OUT)


def figures(sw: pd.DataFrame, cfg: dict, targets):
    """Figure 1 of the paper (drawn from results/benchmarks/reaction_sweep.csv)."""
    import make_figure1
    make_figure1.main()


def summary_md(df, vdf, targets, n):
    sw = df[df.tag == "sweep"]
    lines = [f"# Benchmark summary ({n} demand paths per cell)", "", f"Tuned order-up-to levels: {targets}", ""]
    for fam in ("base_stock", "sterman"):
        for scope in ("port", "all"):
            g = sw[(sw.family == fam) & (sw.scope == scope)].sort_values("k")
            lines.append(f"## {fam}, scope={scope}")
            cols = [c for c in ["k", "V_WARN", "V_WARN_lo", "V_WARN_hi", "V_WARN_pct", "V_LATE", "V_LATE_lo", "V_LATE_hi",
                                "gain_suspend_WARN", "loss_open_WARN"] if c in g]
            lines.append(g[cols].round(2).to_markdown(index=False))
            lines.append("")
    lines.append("## Validation (no typhoon): bullwhip ratios")
    lines.append(vdf.groupby("family").mean(numeric_only=True).drop(columns="seed").round(2).to_markdown())
    lines.append("")
    lines.append("## Sensitivity")
    cols = [c for c in ["tag", "family", "k", "V_WARN", "V_WARN_lo", "V_WARN_hi", "V_LATE", "C_NONE_OPEN", "C_NONE_SUSPEND"]
            if c in df]
    lines.append(df[df.tag != "sweep"][cols].round(2).to_markdown(index=False))
    (OUT / "SUMMARY.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
