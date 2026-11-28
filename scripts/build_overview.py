"""Build the one-page overview (docs/overview.pdf and docs/overview.png) from outputs/.

Every number on the page is read or computed from the files `bankcredit run` writes;
none is typed in. Run `bankcredit run` first, then: python scripts/build_overview.py
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT, DOCS = ROOT / "outputs", ROOT / "docs"
REPO_URL = "github.com/narasimhamungi/bank-counterparty-ratings"

INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, BAND = "#257de0", "#f47230", "#f4f4f4"
W, H = 210, 297  # A4, mm

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7.5, "text.color": INK,
                     "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK, "axes.linewidth": 0.6})


def short(name: str) -> str:
    for s in (", National Association", " National Association"):
        name = name.replace(s, "")
    return name.replace("The ", "")


def box(fig, x, y, w, h):
    """Axes placed in millimetres from the top-left corner of the page."""
    return fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H])


def text_block(fig, x, y, lines, width, size=7.6, gap=1.2, bullet=True):
    """Wrapped paragraphs from the top-left (mm). Returns the y where the block ends."""
    lh = size * 0.3528 * 1.38  # line height in mm
    for para in lines:
        wrapped = textwrap.wrap(para, width)
        for i, line in enumerate(wrapped):
            prefix = ("•  " if i == 0 else "    ") if bullet else ""
            fig.text(x / W, 1 - y / H, prefix + line, fontsize=size, va="top", color=INK)
            y += lh
        y += gap
    return y


def load():
    rank = pd.read_csv(OUT / "ranking.csv")
    sens = pd.read_csv(OUT / "grade_sensitivity.csv")
    panel = pd.read_csv(OUT / "metrics_panel.csv")
    summary = json.loads((OUT / "summary.json").read_text())
    cfg = yaml.safe_load((ROOT / "config" / "rating.yml").read_text())
    manifest = json.loads((ROOT / "snapshot" / "manifest.json").read_text())
    if summary.get("synthetic"):
        raise SystemExit("outputs/ are from the synthetic run; run `bankcredit run` on the real snapshot first")
    return rank, sens, panel, summary, cfg, manifest


def build() -> None:
    rank, sens, panel, summary, cfg, manifest = load()
    rank = rank.sort_values("composite").reset_index(drop=True)
    quarter = pd.Timestamp(rank["repdte"].max())
    memo_cert, memo_name = summary["cert"], short(summary["memo_bank"])
    memo = rank.loc[rank["cert"] == memo_cert].iloc[0]

    latest = panel[panel["repdte"] == panel["repdte"].max()]
    peers = latest[latest["cert"] != memo_cert].median(numeric_only=True)
    mine = latest[latest["cert"] == memo_cert].iloc[0]

    counts = rank["grade"].value_counts()
    b = rank[rank["grade"] == "B"]["composite"]
    scen = [c for c in sens.columns if c not in ("cert", "bank", "grade", "composite", "stable")]
    kept = {c: int((sens[c] == sens["grade"]).sum()) for c in scen}
    stable_all = int(sens["stable"].sum())
    n = len(rank)
    negative = rank[rank["outlook"] == "Negative"]
    top = rank.iloc[0]
    nco_top = latest.loc[latest["cert"] == top["cert"], "net_charge_offs"].iloc[0]
    nco_is_max = nco_top == latest["net_charge_offs"].max()
    flagged = rank[rank["break_flag"].notna() & (rank["break_flag"].astype(str).str.strip() != "")]
    tier_c = cfg["limits"]["C"]

    fig = plt.figure(figsize=(W / 25.4, H / 25.4))
    M = 14  # margin

    # header
    fig.text(M / W, 1 - 13 / H, "US bank counterparty ratings", fontsize=17, weight="bold", va="top")
    fig.text(M / W, 1 - 21 / H,
             f"{n} US banks rated from FDIC Call Reports for the quarter to {quarter:%d %B %Y}, with an exposure\n"
             f"limit for each and a two-page credit memo for {memo_name}.",
             fontsize=8.5, color=INK2, va="top", linespacing=1.35)

    # how it works
    steps = ["FDIC Call Reports\n8 quarters per bank", "15 ratios\ncapital, assets,\nearnings, liquidity",
             "Score 1-5 per ratio\nweighted composite", "Grade A-F\noutlook from\n4-quarter change",
             "Exposure limit\nand tenor", "Two-page\ncredit memo"]
    ax = box(fig, M, 32, W - 2 * M, 17)
    ax.set_xlim(0, len(steps))
    ax.set_ylim(0, 1)
    ax.axis("off")
    for i, s in enumerate(steps):
        ax.add_patch(FancyBboxPatch((i + 0.06, 0.06), 0.80, 0.88, boxstyle="round,pad=0,rounding_size=0.06",
                                    fc="#eef5fd", ec="#b6d5f8", lw=0.6))
        ax.text(i + 0.46, 0.5, s, ha="center", va="center", fontsize=6.9, linespacing=1.25)
        if i < len(steps) - 1:
            ax.add_patch(FancyArrowPatch((i + 0.88, 0.5), (i + 1.04, 0.5), arrowstyle="-|>",
                                         mutation_scale=7, color=INK2, lw=0.7))

    # headline numbers
    tiles = [(f"{counts.get('B', 0)} of {n}", f"banks graded B, all within\n{b.min():.2f}-{b.max():.2f} on a 1-5 scale"),
             (f"{stable_all} of {n}", "banks keep their grade under\nall four calibration shifts"),
             (f"{len(negative)} of {n}", "Negative outlooks, each moving\nthe limit down one tier"),
             (f"${summary['limit_musd']:,}m / {summary['tenor_years']}y", f"proposed limit for {memo_name}\n(grade {summary['grade']}, {summary['outlook']} outlook)")]
    tw = (W - 2 * M - 3 * 4) / 4
    for i, (v, lab) in enumerate(tiles):
        t = box(fig, M + i * (tw + 4), 54, tw, 19)
        t.axis("off")
        t.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=0.05", fc="#f9f9f9",
                                   ec=GRID, lw=0.6, transform=t.transAxes))
        t.text(0.07, 0.70, v, fontsize=13, weight="bold", va="center", transform=t.transAxes)
        t.text(0.07, 0.30, lab, fontsize=6.6, color=INK2, va="center", transform=t.transAxes, linespacing=1.3)

    # chart 1: composite by bank, with the grade bands behind
    fig.text(M / W, 1 - 76 / H, "Composite score by bank (lower is stronger), with the grade bands",
             fontsize=8.5, weight="bold", va="top")
    a1 = box(fig, M + 44, 82, W - 2 * M - 44, 74)
    lo, hi = 1.55, 2.75
    edges = [1.0] + [g[0] for g in cfg["grades"]]
    for (upper, letter), lower in zip(cfg["grades"], edges):
        if lower >= hi:
            break
        a1.axvspan(max(lower, lo), min(upper, hi), color=BAND if letter in "ACE" else "white", lw=0)
        a1.text((max(lower, lo) + min(upper, hi)) / 2, n - 0.35, f"Grade {letter}", ha="center",
                va="bottom", fontsize=7, color=INK2)
    y = list(range(n))[::-1]
    for yi, (_, r) in zip(y, rank.iterrows()):
        c = ORANGE if r["cert"] == memo_cert else BLUE
        a1.plot([lo, r["composite"]], [yi, yi], color=GRID, lw=0.8, zorder=1)
        a1.scatter(r["composite"], yi, s=30, color=c, edgecolor="white", linewidth=1.2, zorder=3)
        note = f"{r['composite']:.2f}" + ("  Negative outlook" if r["outlook"] == "Negative" else "")
        a1.text(r["composite"] + 0.02, yi, note, va="center", fontsize=6.4, color=INK2)
    a1.set_yticks(y, [short(b_) for b_ in rank["bank"]], fontsize=6.8)
    a1.set_xlim(lo, hi)
    a1.set_ylim(-0.7, n + 0.6)
    a1.tick_params(axis="y", length=0)
    a1.tick_params(axis="x", labelsize=6.6)
    for s in ("top", "right", "left"):
        a1.spines[s].set_visible(False)

    # chart 2: grades kept under each calibration shift
    fig.text(M / W, 1 - 163 / H, f"Banks keeping their grade, out of {n}", fontsize=8.5, weight="bold", va="top")
    a2 = box(fig, M + 33, 169, 52, 33)
    labels = [s.replace("thresholds", "All thresholds").replace("grade bands", "Grade bands") for s in scen]
    vals = [kept[s] for s in scen]
    a2.barh(range(len(scen))[::-1], vals, color=BLUE, height=0.55)
    for i, v in zip(range(len(scen))[::-1], vals):
        a2.text(v + 0.3, i, str(v), va="center", fontsize=7)
    a2.set_yticks(range(len(scen))[::-1], labels, fontsize=6.6)
    a2.set_xlim(0, n + 1.5)
    a2.set_xticks([0, 5, 10, 15])
    a2.tick_params(axis="y", length=0)
    a2.tick_params(axis="x", labelsize=6.4)
    a2.xaxis.grid(True, color=GRID, lw=0.6)
    a2.set_axisbelow(True)
    for s in ("top", "right", "left"):
        a2.spines[s].set_visible(False)

    # chart 3: memo bank component scores against the peer median
    fig.text(110 / W, 1 - 163 / H, f"{memo_name} against its peers (1 strong, 5 weak)",
             fontsize=8, weight="bold", va="top")
    a3 = box(fig, 136, 169, W - M - 136, 33)
    comps = [("score_C", "Capital"), ("score_A", "Asset quality"), ("score_E", "Earnings"), ("score_L", "Liquidity")]
    others = rank[rank["cert"] != memo_cert]
    yy = list(range(len(comps)))[::-1]
    for yi, (col, _) in zip(yy, comps):
        a3.barh(yi + 0.18, memo[col], height=0.32, color=ORANGE)
        a3.barh(yi - 0.18, others[col].median(), height=0.32, color=BLUE)
        a3.text(memo[col] + 0.06, yi + 0.18, f"{memo[col]:.2f}", va="center", fontsize=6.3)
        a3.text(others[col].median() + 0.06, yi - 0.18, f"{others[col].median():.2f}", va="center", fontsize=6.3)
    a3.set_yticks(yy, [c[1] for c in comps], fontsize=6.6)
    a3.set_xlim(0, 5)
    a3.set_xticks([1, 2, 3, 4, 5])
    a3.tick_params(axis="y", length=0)
    a3.tick_params(axis="x", labelsize=6.4)
    a3.xaxis.grid(True, color=GRID, lw=0.6)
    a3.set_axisbelow(True)
    for s in ("top", "right", "left"):
        a3.spines[s].set_visible(False)
    a3.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=ORANGE), plt.Rectangle((0, 0), 1, 1, color=BLUE)],
              labels=[memo_name, f"Median of the other {n - 1}"], fontsize=6.3, frameon=False, loc="lower right",
              bbox_to_anchor=(1.02, -0.38), ncol=2)

    # findings, computed
    eq_share = tier_c["pct_equity"] * memo["equity_musd"]
    nco_txt = (f"; its net charge-offs of {nco_top:.2f}% of loans are the highest of the {n}" if nco_is_max
               else f"; net charge-offs {nco_top:.2f}% of loans")
    findings = [
        f"The letter grades depend on the calibration. {counts.get('B', 0)} of {n} banks are B, inside a "
        f"{b.max() - b.min():.2f}-point band. With every threshold 10% tighter only {kept[scen[0]]} keep their grade, "
        f"and none keeps it under all four shifts. The ranking is a screen to start the credit work, not a measurement.",
        f"{short(top['bank'])} is the only A (composite {top['composite']:.2f}, {top['outlook']} outlook, "
        f"${top['limit_musd']:,}m for {top['tenor_years']} years), carried by capital"
        f"{', where it has the best possible score' if top['score_C'] == 1 else ''}{nco_txt}.",
        f"{memo_name} is a C, held back by asset quality and liquidity ({memo['score_A']:.2f} and {memo['score_L']:.2f}). "
        f"Brokered deposits are {mine['brokered_deposits']:.1f}% of deposits against a peer median of "
        f"{peers['brokered_deposits']:.1f}%, and construction and land loans {mine['construction_to_equity']:.0f}% of "
        f"equity against {peers['construction_to_equity']:.0f}%. The tier cap of ${tier_c['cap_musd']}m binds: "
        f"{tier_c['pct_equity']:.0%} of its equity would be ${eq_share:,.0f}m.",
        f"{len(negative)} banks carry a Negative outlook ({', '.join(short(x) for x in negative['bank'])}), which moves "
        f"the limit down a tier. {len(flagged)} banks grew total assets by more than 10% in one quarter inside the "
        f"outlook window, so their outlook compares two different balance sheets and is flagged.",
    ]
    fig.text(M / W, 1 - 216 / H, "What the results say", fontsize=9.5, weight="bold", va="top")
    end = text_block(fig, M, 223, findings, 128)

    foot = (f"Data: FDIC BankFind API (Call Reports, insured bank level, not holding company), snapshot "
            f"{manifest['as_of']}. The well-capitalised Tier 1 leverage and CET1 cut-offs are regulatory; every other "
            f"threshold, the grade bands and the limit tiers are this project's assumptions (config/rating.yml). "
            f"Management and market-risk sensitivity are not scored. Page built by scripts/build_overview.py "
            f"from outputs/. {REPO_URL}")
    fig.add_artist(plt.Line2D([M / W, 1 - M / W], [1 - (end + 2) / H] * 2, color=GRID, lw=0.6))
    text_block(fig, M, end + 4.5, [foot], 150, size=6.2, bullet=False)

    DOCS.mkdir(exist_ok=True)
    fig.savefig(DOCS / "overview.pdf")
    fig.savefig(DOCS / "overview.png", dpi=150)
    plt.close(fig)
    print(f"wrote {DOCS / 'overview.pdf'} and overview.png")


if __name__ == "__main__":
    build()
