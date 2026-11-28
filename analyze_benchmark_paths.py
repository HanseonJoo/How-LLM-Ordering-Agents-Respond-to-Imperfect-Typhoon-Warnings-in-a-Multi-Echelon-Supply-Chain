"""Cost breakdown of the benchmark chains on single scenarios (Section V-B of the paper).

Mean over the 1,000 benchmark demand paths of holding and backlog (unit-days and cost) by echelon, for the
order-up-to chain without a reaction (k = 0) and with an importer-only or every-echelon buffer.

  python analyze_benchmark_paths.py   → results/benchmarks/path_breakdown.csv
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from sim.bench import make_policy
from sim.core import SupplyChainSim, build_scenarios, demand_path

ROOT = Path(__file__).parent
OUT = ROOT / "results" / "benchmarks"
ROLES = ["retailer", "wholesaler", "importer", "factory"]


def breakdown(cfg, targets, family, k, scope, scenario, seeds):
    sc = {s.name: s for s in build_scenarios(cfg)}[scenario]
    h, b = cfg["chain"]["holding_cost"], cfg["chain"]["backlog_cost"]
    inv = np.zeros(4); back = np.zeros(4); tot = 0.0
    for seed in seeds:
        dem = demand_path(seed, cfg["chain"]["horizon"], cfg["demand"]["low"], cfg["demand"]["high"])
        pol = make_policy(family, cfg, k=k, scope=scope, targets=targets if family == "base_stock" else None)
        sim = SupplyChainSim(cfg, sc, dem, record_log=False, seed=seed)
        sim.run(pol)
        inv += sim.A_inv.sum(axis=0); back += sim.A_back.sum(axis=0); tot += sim.A_cost.sum()
    n = len(seeds)
    row = {"family": family, "k": k, "scope": scope, "scenario": scenario, "cost_total": tot / n}
    for i, r in enumerate(ROLES):
        row[f"stock_{r}"] = inv[i] / n
        row[f"backlog_{r}"] = back[i] / n
        row[f"holding_cost_{r}"] = h * inv[i] / n
        row[f"backlog_cost_{r}"] = b * back[i] / n
    return row


def main():
    cfg = yaml.safe_load(open(ROOT / "config.yaml"))
    targets = json.load(open(OUT / "tuned_targets.json"))["targets"]
    seeds = list(range(cfg["benchmarks"]["seeds"]))
    rows = []
    for scen in ("NONE_SUSPEND", "NONE_OPEN", "WARN_TOWARD_SUSPEND", "WARN_TOWARD_OPEN"):
        for fam, k, scope in (("base_stock", 0.0, "port"), ("base_stock", 0.5, "port"), ("base_stock", 1.0, "port"),
                              ("base_stock", 1.0, "all")):
            rows.append(breakdown(cfg, targets, fam, k, scope, scen, seeds))
    pd.DataFrame(rows).to_csv(OUT / "path_breakdown.csv", index=False)
    print("→", OUT / "path_breakdown.csv")


if __name__ == "__main__":
    main()
