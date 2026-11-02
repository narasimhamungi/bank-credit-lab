"""Trend panels for the memo bank against the peer median (PNG)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402

SERIES = ["#2a78d6", "#eb6834"]
INK2, MUTED, GRID, SURFACE = "#52514e", "#8a8984", "#e6e6e3", "#ffffff"
FONT = "Arial" if any(f.name == "Arial" for f in font_manager.fontManager.ttflist) else "DejaVu Sans"
plt.rcParams.update({
    "font.family": FONT, "font.size": 8, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "grid.linestyle": "-",
    "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 170, "savefig.facecolor": SURFACE,
    "legend.frameon": False,
})


def trends(panel: pd.DataFrame, cert: int, metrics: list[tuple[str, str]], path: Path,
           synthetic: bool = False) -> Path:
    bank = panel[panel["cert"] == cert].sort_values("repdte")
    peers = panel.groupby("repdte")[[m for m, _ in metrics]].median().sort_index()
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 4.6))
    for ax, (m, label) in zip(axes.flat, metrics):
        ax.plot(pd.to_datetime(peers.index), peers[m], color=SERIES[1], linewidth=2, label="Peer median")
        ax.plot(pd.to_datetime(bank["repdte"]), bank[m], color=SERIES[0], linewidth=2, marker="o", markersize=4,
                markeredgecolor=SURFACE, label=bank["bank"].iloc[0])
        ax.set_title(label, fontsize=8.5, color=INK2, loc="left")
        ax.tick_params(axis="x", labelrotation=0)
        for lab in ax.get_xticklabels():
            lab.set_fontsize(7)
    axes.flat[0].legend(loc="best", fontsize=7)
    fig.autofmt_xdate()
    if synthetic:
        fig.text(0.99, 0.01, "SYNTHETIC DATA", ha="right", va="bottom", fontsize=7, color="#c00000",
                 fontweight="bold")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return Path(path)
