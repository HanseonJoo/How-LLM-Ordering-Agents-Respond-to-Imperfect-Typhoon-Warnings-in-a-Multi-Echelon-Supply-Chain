"""Outcome metrics shared by benchmark and LLM analyses."""
from __future__ import annotations

import numpy as np
import pandas as pd


def run_summary(log: list[dict], cfg: dict) -> dict:
    df = pd.DataFrame(log)
    L = cfg["typhoon"]["landfall_day"]
    w = cfg["warnings"]
    win0 = L - w["early_lead"]
    out = {"cost_total": df["cost"].sum()}
    for i, g in df.groupby("echelon"):
        out[f"cost_e{i}"] = g["cost"].sum()
        out[f"orders_warnwin_e{i}"] = g[(g.day >= win0) & (g.day < L)]["order"].sum()
        out[f"order_var_e{i}"] = g["order"].var(ddof=1)
        out[f"backlog_peak_e{i}"] = g["backlog"].max()
        out[f"inv_end_e{i}"] = g["inventory"].iloc[-1]
    dem = df[df.echelon == 0]["demand"].var(ddof=1)
    for i in range(4):
        out[f"bullwhip_e{i}"] = out[f"order_var_e{i}"] / dem if dem > 0 else np.nan
    out["orders_warnwin_chain"] = sum(out[f"orders_warnwin_e{i}"] for i in range(4))
    r = df[(df.echelon == 0) & (df.day >= L)]
    zero = (r["backlog"] <= 1e-9).values
    rec = None
    for k in range(len(zero) - 1):
        if zero[k] and zero[k + 1]:
            rec = int(r["day"].iloc[k]) - L
            break
    out["recovery_days"] = rec
    return out


def warning_values(costs: pd.DataFrame, scenarios) -> pd.DataFrame:
    """costs: index = seed, columns = scenario names (chain cost). Returns per-seed expected costs and values.

    V_system = E[cost | no warning system] − E[cost | system], expectations weighted by the scenario probabilities.
    Decomposition (systems with advisories): benefit on hit paths and loss on clear paths, each probability-weighted.
    """
    from .core import impact_of
    wt = {s.name: s.weight for s in scenarios}
    nones = [s for s in scenarios if s.system == "NONE"]
    e_none = sum(costs[s.name] * s.weight for s in nones)
    base_of = {impact_of(s): s.name for s in nones}     # same physical outcome without warnings
    out = pd.DataFrame({"E_NONE": e_none})
    for sys in [x for x in ("LATE", "WARN") if any(s.system == x for s in scenarios)]:
        names = [s.name for s in scenarios if s.system == sys]
        e_sys = sum(costs[n] * wt[n] for n in names)
        out[f"E_{sys}"] = e_sys
        out[f"V_{sys}"] = e_none - e_sys
        hit = [s for s in scenarios if s.system == sys and s.hit]
        clr = [s for s in scenarios if s.system == sys and not s.hit]
        out[f"gain_suspend_{sys}"] = sum((costs["NONE_SUSPEND"] - costs[s.name]) * s.weight for s in hit)
        out[f"loss_open_{sys}"] = sum((costs[s.name] - costs[base_of[impact_of(s)]]) * s.weight for s in clr)
    return out


def boot_ci(x, B=5000, seed=42, stat=np.mean):
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    bs = [stat(x[rng.integers(0, len(x), len(x))]) for _ in range(B)]
    return (float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)))
