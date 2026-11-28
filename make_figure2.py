"""Figure 2 of the paper: day-by-day orders and importer net stock on the path with a toward update and a suspension.

  python make_figure2.py   (after run_llm.py) → figures/fig_daily_toward_suspend.png

Left: extra orders of the whole chain each day, compared with the same suspension without a warning.
Right: net stock of the importer (stock on hand minus backlog) under the warning.
Both are means over the 10 demand paths of the LLM experiment; the order-up-to chain (k = 1) is the benchmark.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import analyze_llm_extra as E
from sim.core import build_scenarios

ROOT = Path(__file__).parent
OUT = ROOT / "figures" / "fig_daily_toward_suspend.png"
SERIES = [("gpt-terra", "Terra", "#257de0"), ("gpt-sol", "Sol", "#f47230"), ("opus", "Opus", "#00b894"),
          ("sonnet", "Sonnet", "#f2a600"), ("bench_ev", "Order-up-to, k = 1", "#5f5e5a")]
INK, MUTED, GRID, BAND = "#1d1d1b", "#5f5e5a", "#e6e4de", "#f1efe9"


def main():
    seeds = list(E.CFG["experiment"]["seeds"])
    scs = [s for s in build_scenarios(E.CFG) if s.name in ("NONE_SUSPEND", "WARN_TOWARD_SUSPEND")]
    targets = json.load(open(E.BEN / "tuned_targets.json"))["targets"]
    d = pd.read_csv(E.LLM / "daily_log.csv")
    d = d[d.scenario.isin(["NONE_SUSPEND", "WARN_TOWARD_SUSPEND"])]
    b = E.bench_daily("bench_ev", "base_stock", 1.0, "port", seeds, scs, targets)
    cols = ["model", "seed", "scenario", "day", "echelon", "order", "inventory", "backlog"]
    a = pd.concat([d[cols], b[cols]])
    orders = a.groupby(["model", "scenario", "day", "seed"]).order.sum().groupby(["model", "scenario", "day"]).mean()
    imp = a[(a.echelon == 2) & (a.scenario == "WARN_TOWARD_SUSPEND")].copy()
    imp["net"] = imp.inventory - imp.backlog
    net = imp.groupby(["model", "day"]).net.mean()

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    days = range(5, 36)
    for ax in axes:
        ax.axvspan(10.5, 15.5, color=BAND, zorder=0)
        ax.axvspan(16.5, 19.5, color="#e3e0d8", zorder=0)
        ax.axhline(0, color="#b9b6ad", lw=1, zorder=1)
    for m, lab, col in SERIES:
        ls = "--" if m == "bench_ev" else "-"
        ex = orders.loc[(m, "WARN_TOWARD_SUSPEND")] - orders.loc[(m, "NONE_SUSPEND")]
        axes[0].plot(list(days), [ex.get(t, 0) for t in days], color=col, lw=2, ls=ls, label=lab, zorder=3)
        axes[1].plot(list(days), [net.loc[(m, t)] for t in days], color=col, lw=2, ls=ls, label=lab, zorder=3)
    axes[0].set_title("Extra orders of the whole chain (units per day)", loc="left", fontsize=10.5,
                      fontweight="bold", color=INK)
    axes[1].set_title("Net stock of the importer (units)", loc="left", fontsize=10.5, fontweight="bold", color=INK)
    for ax in axes:
        ax.set_xlim(5, 35)
        ax.set_xticks([5, 11, 15, 17, 20, 25, 30, 35])
        ax.grid(axis="y", color=GRID, lw=0.8)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.tick_params(axis="y", length=0, colors=MUTED)
        ax.tick_params(axis="x", colors=MUTED)
        ax.set_xlabel("Day", color=MUTED)
    y0 = axes[0].get_ylim()[1]
    axes[0].text(13, y0 * 0.97, "warning", ha="center", va="top", color=MUTED, fontsize=9)
    axes[0].text(18, y0 * 0.97, "suspension", ha="center", va="top", color=MUTED, fontsize=9)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.01))
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT, dpi=200)
    print("→", OUT)
    print(orders.unstack("day").round(1).iloc[:, 9:22].to_string())
    print(net.unstack("day").round(1).iloc[:, 9:30].to_string())


if __name__ == "__main__":
    main()
