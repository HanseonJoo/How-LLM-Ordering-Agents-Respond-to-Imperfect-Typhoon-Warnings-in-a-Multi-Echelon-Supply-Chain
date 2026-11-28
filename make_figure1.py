"""Figure 1 of the paper: value of the warning system against the reaction multiplier k.

  python make_figure1.py   (after run_benchmarks.py) → figures/fig_value_vs_reaction.png
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).parent
SW = ROOT / "results" / "benchmarks" / "reaction_sweep.csv"
OUT = ROOT / "figures" / "fig_value_vs_reaction.png"
BLUE, GREY, INK, MUTED = "#2a78d6", "#b9b6ad", "#1d1d1b", "#5f5e5a"
FS = 11  # every text at least the 11 pt body text of the paper; the figure is drawn at its printed width (6 in)


def fmt(v):
    s = f"{abs(v):.1f}"
    return ("−" if round(v, 1) < 0 else "+" if round(v, 1) > 0 else "") + s


def main():
    sw = pd.read_csv(SW)
    sw = sw[sw.k <= 2]
    plt.rcParams.update({"font.family": ["Carlito", "DejaVu Sans"], "font.size": FS})
    fig, axes = plt.subplots(1, 2, figsize=(6.0, 3.6))
    for ax, scope, title in ((axes[0], "port", "Buffer at the importer only"), (axes[1], "all", "Buffer at every echelon")):
        for fam, col, ls, lab in (("sterman", GREY, "--", "Human-like heuristic"), ("base_stock", BLUE, "-", "Order-up-to")):
            g = sw[(sw.family == fam) & (sw.scope == scope)].sort_values("k")
            ax.errorbar(g.k, g.V_WARN, yerr=[g.V_WARN - g.V_WARN_lo, g.V_WARN_hi - g.V_WARN], color=col, ls=ls,
                        marker="o", ms=3 if fam == "sterman" else 3.5, lw=1.6 if fam == "base_stock" else 1.2,
                        elinewidth=1, capsize=0, label=lab, zorder=3 if fam == "base_stock" else 2)
        ax.axhline(0, color=GREY, lw=1, zorder=1)
        ax.axvline(1, color=MUTED, lw=1, ls=(0, (3, 3)), zorder=1)
        bs = sw[(sw.family == "base_stock") & (sw.scope == scope)].set_index("k").V_WARN
        best_k = bs.idxmax()
        ax.text(0.02, 0.03, f"best {fmt(bs.max())}\n(k = {best_k:g})", transform=ax.transAxes, color=BLUE, va="bottom",
                fontsize=FS, fontweight="bold")
        lab1 = f"{fmt(bs.loc[1.0])} at k = 1"
        ax.text(1.05, 1.0, ("expected-value\nbuffer (k = 1)\n" if scope == "port" else "") + lab1,
                transform=ax.get_xaxis_transform(), va="top", color=INK, fontsize=FS)
        ax.set_title(title, loc="left", fontsize=FS, fontweight="bold", color=INK)
        ax.set_xticks([0, 0.5, 1, 1.5, 2], ["0", "0.5", "1", "1.5", "2"])
        ax.set_ylim(*((-40, 34) if scope == "port" else (-420, 120)))
        ax.set_xlim(-0.05, 2.05)
        ax.grid(axis="y", color="#e6e4de", lw=0.8)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.tick_params(axis="y", length=0, colors=MUTED)
        ax.tick_params(axis="x", colors=MUTED)
    axes[0].set_ylabel("Value of the warning system (cost units)", color=MUTED, fontsize=FS)
    fig.supxlabel("Reaction multiplier k: buffer as a multiple of the expected-value size p·D·μ", color=MUTED,
                  fontsize=FS)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h[::-1], l[::-1], loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=2, frameon=False, fontsize=FS,
               handlelength=1.8, columnspacing=1.2)
    fig.tight_layout(rect=(0, 0, 1, 0.9), w_pad=1.0)
    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT, dpi=300)
    print("→", OUT)


if __name__ == "__main__":
    main()
