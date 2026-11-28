"""Sensitivity of the benchmark results to the main settings (no LLM). Results → results/benchmarks/sensitivity_main.csv

For each setting, the order-up-to chain is re-run on the same 1,000 demand paths with the warning buffer at the importer
only (k = 0.25 … 4) and at every echelon (k = 0.5, 1). Settings that change costs or delays re-tune the order-up-to
levels on the no-typhoon scenario first, as in the base case.

  python run_sensitivity.py
"""
from __future__ import annotations

import json
from multiprocessing import Pool
from pathlib import Path

import pandas as pd
import yaml

from sim.bench import run_grid, tune_base_stock, with_overrides
from sim.metrics import boot_ci

ROOT = Path(__file__).parent
OUT = ROOT / "results" / "benchmarks"
CFG = yaml.safe_load(open(ROOT / "config.yaml"))
BASE_TARGETS = json.load(open(OUT / "tuned_targets.json"))["targets"]

# (name, overrides, re-tune the order-up-to levels?)
VARIANTS = [
    ("base", {}, False),
    ("faster recovery (m = 2)", {"typhoon__congestion_cap": 6.0}, False),
    ("slower recovery (m = 8)", {"typhoon__congestion_cap": 4.5}, False),
    ("two-day suspension", {"typhoon__closure_days": 2}, False),
    ("typhoons drawn from the 683 disruptions", {"typhoon__closure_mode": "empirical"}, False),
    ("update 80% / 20%", {"warnings__p_high": 0.8, "warnings__p_low": 0.2}, False),
    ("update 90% / 10%", {"warnings__p_high": 0.9, "warnings__p_low": 0.1}, False),
    ("backlog cost 2.0 (b/h = 4)", {"chain__backlog_cost": 2.0}, True),
    ("shipping delay 3 days", {"chain__ship_delay": 3}, True),
]
POLICIES = [("port", k) for k in (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0)] + [("all", 0.5), ("all", 1.0)]


def targets_for(name, ov, retune):
    if not retune:
        return BASE_TARGETS
    c = with_overrides(CFG, **ov)
    return tune_base_stock(c, range(5000, 5400))


def cell(args):
    name, ov, targets, scope, k = args
    c = with_overrides(CFG, **ov)
    seeds = list(range(CFG["benchmarks"]["seeds"]))
    _, vals = run_grid(c, "base_stock", seeds, k=k, scope=scope, targets=targets)
    v = vals["V_WARN"]
    lo, hi = boot_ci(v.values, B=2000)
    return {"setting": name, "scope": scope, "k": k, "targets": json.dumps(targets), "V": v.mean(), "V_lo": lo,
            "V_hi": hi, "gain_suspend": vals["gain_suspend_WARN"].mean(), "loss_open": vals["loss_open_WARN"].mean(),
            "E_NONE": vals["E_NONE"].mean()}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with Pool(2) as pool:
        tg = pool.starmap(targets_for, VARIANTS)
    jobs = [(name, ov, t, scope, k) for (name, ov, _), t in zip(VARIANTS, tg) for scope, k in POLICIES]
    with Pool(2) as pool:
        rows = pool.map(cell, jobs)
    pd.DataFrame(rows).to_csv(OUT / "sensitivity_main.csv", index=False)
    print("→", OUT / "sensitivity_main.csv")


if __name__ == "__main__":
    main()
