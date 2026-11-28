"""Fast benchmark runs (no LLM)."""
from __future__ import annotations

import copy

import numpy as np
import pandas as pd

from .core import SupplyChainSim, build_scenarios, demand_path
from .metrics import run_summary, warning_values
from .policies import BaseStock, Sterman, equilibrium_targets


def make_policy(family: str, cfg: dict, k: float = 0.0, scope: str = "port", targets=None, hold: str = "advisory"):
    D = cfg["typhoon"]["closure_days"]
    mu = (cfg["demand"]["low"] + cfg["demand"]["high"]) / 2
    if family == "base_stock":
        return BaseStock(targets or equilibrium_targets(cfg), k=k, scope=scope, D=D, mu=mu, hold=hold)
    if family == "sterman":
        return Sterman(k=k, scope=scope, D=D, mu=mu, hold=hold)
    raise ValueError(family)


def run_grid(cfg: dict, family: str, seeds, k: float = 0.0, scope: str = "port", targets=None,
             hold: str = "advisory") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run every scenario for every seed. Under NONE (no advisories) the warning reaction never triggers,
    so NONE costs are those of the same policy. Returns (per-run summaries, per-seed warning values)."""
    scs = build_scenarios(cfg)
    rows = []
    for seed in seeds:
        dem = demand_path(seed, cfg["chain"]["horizon"], cfg["demand"]["low"], cfg["demand"]["high"])
        for sc in scs:
            pol = make_policy(family, cfg, k=k, scope=scope, targets=targets, hold=hold)
            sim = SupplyChainSim(cfg, sc, dem, record_log=False, seed=seed)
            sim.run(pol)
            s = sim.summary()
            s.update(seed=seed, scenario=sc.name, system=sc.system, hit=sc.hit, family=family, k=k, scope=scope, hold=hold)
            rows.append(s)
    runs = pd.DataFrame(rows)
    costs = runs.pivot(index="seed", columns="scenario", values="cost_total")
    vals = warning_values(costs, scs)
    return runs, vals


def with_overrides(cfg: dict, **kw) -> dict:
    c = copy.deepcopy(cfg)
    for path, v in kw.items():
        sec, key = path.split("__")
        c[sec][key] = v
    return c


def tune_base_stock(cfg: dict, seeds, grid_down=range(16, 41, 2), grid_fac=range(12, 37, 2)) -> list[float]:
    """Common order-up-to level for the three downstream echelons and one for the factory, minimising mean chain
    cost in the no-typhoon scenario (coordinate grid search)."""
    from .core import Scenario
    base = Scenario("NONE_OPEN", "NONE", "NONE", False, 1.0)
    dems = [demand_path(s, cfg["chain"]["horizon"]) for s in seeds]

    def cost(td, tf):
        tot = 0.0
        for dem in dems:
            pol = BaseStock([td, td, td, tf])
            sim = SupplyChainSim(cfg, base, dem, record_log=False)
            sim.run(pol)
            tot += float(sim.A_cost.sum())
        return tot / len(dems)

    best = None
    for td in grid_down:
        for tf in grid_fac:
            c = cost(td, tf)
            if best is None or c < best[0]:
                best = (c, td, tf)
    return [float(best[1])] * 3 + [float(best[2])]
