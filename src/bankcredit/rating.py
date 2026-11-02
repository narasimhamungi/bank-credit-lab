"""Scores, components, composite, grade, outlook and limit.

metric score: 1 (strong) .. 5 (weak) from four thresholds
component:    mean of its available metric scores (C, A, E, L)
composite:    weighted mean of available components, weights renormalised
grade:        first band in `grades` the composite is at or below
outlook:      composite now vs `quarters` earlier; a deterioration beyond the
              threshold is Negative, an improvement Positive
limit:        min(share of equity capital, cap) for the grade, one tier lower
              on a Negative outlook; the tiers are illustrative assumptions
"""
from __future__ import annotations

import copy
import math

import pandas as pd

COMPONENTS = {"C": "Capital", "A": "Asset quality", "E": "Earnings", "L": "Liquidity"}


def metric_score(value, direction: str, thresholds: list[float]) -> int | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    for score, t in enumerate(thresholds, start=1):
        if (direction == "higher" and value >= t) or (direction == "lower" and value <= t):
            return score
    return len(thresholds) + 1


def score_quarter(row: pd.Series | dict, cfg: dict) -> dict:
    scores, comps = {}, {}
    for name, m in cfg["metrics"].items():
        scores[name] = metric_score(row.get(name), m["direction"], m["thresholds"])
    for comp in COMPONENTS:
        vals = [s for n, s in scores.items() if s is not None and cfg["metrics"][n]["component"] == comp]
        comps[comp] = sum(vals) / len(vals) if vals else None
    w = {c: cfg["weights"][c] for c, v in comps.items() if v is not None}
    total = sum(w.values())
    composite = sum(comps[c] * w[c] for c in w) / total if total else None
    return {"scores": scores, "components": comps, "composite": composite,
            "coverage": sum(s is not None for s in scores.values()) / len(scores)}


def grade(composite: float | None, cfg: dict) -> str | None:
    if composite is None:
        return None
    for bound, letter in cfg["grades"]:
        if composite <= bound + 1e-12:
            return letter
    return cfg["grades"][-1][1]


def outlook(history: list[float | None], cfg: dict) -> str:
    """history: composite scores, newest first."""
    q, th = cfg["outlook"]["quarters"], cfg["outlook"]["threshold"]
    if len(history) <= q or history[0] is None or history[q] is None:
        return "Not assessed"
    change = history[0] - history[q]
    return "Negative" if change > th else ("Positive" if change < -th else "Stable")


def balance_sheet_break(g: pd.DataFrame, cfg: dict) -> str:
    """A jump in total assets inside the outlook window (an acquisition, say) makes the four-quarter comparison
    one between two different balance sheets. Reported as a flag, not corrected: the outlook is still computed."""
    q, th = cfg["outlook"]["quarters"], cfg["outlook"].get("break_asset_change", 0.10)
    w = g.sort_values("repdte", ascending=False).head(q + 1)
    a = pd.to_numeric(w["assets_musd"], errors="coerce").tolist()
    d = w["repdte"].tolist()
    for i in range(len(a) - 1):
        if a[i] and a[i + 1] and abs(a[i] / a[i + 1] - 1) > th:
            return f"assets {a[i] / a[i + 1] - 1:+.0%} in {d[i]}"
    return ""


def limit(letter: str | None, view: str, equity_musd: float | None, cfg: dict) -> dict:
    tiers = cfg["limits"]
    order = [g for _, g in cfg["grades"]]
    if letter is None or equity_musd is None:
        return {"tier": None, "limit_musd": 0.0, "tenor_years": 0, "basis": "not rated"}
    tier = letter
    if view == "Negative":
        idx = min(order.index(letter) + tiers.get("negative_outlook_notch", 1), len(order) - 1)
        tier = order[idx]
    t = tiers[tier]
    by_equity = t["pct_equity"] * equity_musd
    value = min(by_equity, t["cap_musd"])
    if value <= 0:
        basis = f"no new exposure at tier {tier}"
    elif by_equity <= t["cap_musd"]:
        basis = f"{t['pct_equity']:.1%} of equity capital (${by_equity:,.0f}m)"
    else:
        basis = f"tier cap ${t['cap_musd']:,.0f}m (below {t['pct_equity']:.1%} of equity, ${by_equity:,.0f}m)"
    return {"tier": tier, "limit_musd": value, "tenor_years": t["tenor_years"], "basis": basis}


def rate_panel(panel: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Latest-quarter rating per bank with outlook and limit."""
    out = []
    for cert, g in panel.groupby("cert", sort=False):
        g = g.sort_values("repdte", ascending=False)
        scored = [score_quarter(r, cfg) for _, r in g.iterrows()]
        latest = g.iloc[0]
        s = scored[0]
        letter = grade(s["composite"], cfg)
        view = outlook([x["composite"] for x in scored], cfg)
        lim = limit(letter, view, latest["equity_musd"], cfg)
        out.append({"cert": cert, "bank": latest["bank"], "repdte": latest["repdte"],
                    "assets_musd": latest["assets_musd"], "equity_musd": latest["equity_musd"],
                    "composite": s["composite"], "grade": letter, "outlook": view, "coverage": s["coverage"],
                    **{f"score_{c}": s["components"][c] for c in COMPONENTS},
                    "limit_tier": lim["tier"], "limit_musd": lim["limit_musd"], "tenor_years": lim["tenor_years"],
                    "limit_basis": lim["basis"], "break_flag": balance_sheet_break(g, cfg),
                    "composite_history": [x["composite"] for x in scored]})
    return pd.DataFrame(out).sort_values("composite").reset_index(drop=True)


def _shifted(cfg: dict, factor: float = 1.0, band: float = 0.0) -> dict:
    """A copy of the config with every metric threshold scaled (factor > 1 tightens: it asks more of a bank on
    every metric, whichever direction is good) and every grade bound moved by `band` composite points."""
    out = copy.deepcopy(cfg)
    for m in out["metrics"].values():
        f = factor if m["direction"] == "higher" else 1 / factor
        m["thresholds"] = [t * f for t in m["thresholds"]]
    out["grades"] = [[bound + band, g] for bound, g in out["grades"][:-1]] + [out["grades"][-1]]
    return out


SENSITIVITY_CASES = (("thresholds 10% tighter", 1.10, 0.0), ("thresholds 10% looser", 0.90, 0.0),
                     ("grade bands 0.10 tighter", 1.0, -0.10), ("grade bands 0.10 looser", 1.0, 0.10))


def grade_sensitivity(panel: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Each bank's grade under shifted thresholds and shifted grade bands: how much of the grading is the
    calibration. `stable` means the same grade in every case. Thresholds that are regulatory (prompt corrective
    action) are scaled too, so the table is a stress on the whole scorecard, not on the assumed cut-offs alone."""
    base = rate_panel(panel, cfg).set_index("cert")
    out = pd.DataFrame({"bank": base["bank"], "grade": base["grade"], "composite": base["composite"]})
    for label, factor, band in SENSITIVITY_CASES:
        out[label] = rate_panel(panel, _shifted(cfg, factor, band)).set_index("cert")["grade"]
    cases = [c[0] for c in SENSITIVITY_CASES]
    out["stable"] = out[cases].eq(out["grade"], axis=0).all(axis=1)
    return out.reset_index().sort_values("composite").reset_index(drop=True)


def rank_stability(panel: pd.DataFrame, cfg: dict) -> dict[str, float]:
    """Spearman correlation (Pearson on average ranks, so no scipy is needed) of the banks' composite scores under
    each shifted calibration with the base composites: whether the order survives when the letter grades do not."""
    base = rate_panel(panel, cfg).set_index("cert")["composite"].rank()
    return {label: float(base.corr(rate_panel(panel, _shifted(cfg, factor, band)).set_index("cert")["composite"].rank()))
            for label, factor, band in SENSITIVITY_CASES if factor != 1.0}


def peer_medians(panel: pd.DataFrame, metrics: list[str]) -> dict:
    latest = panel.sort_values("repdte", ascending=False).groupby("cert").head(1)
    return {m: float(pd.to_numeric(latest[m], errors="coerce").median()) for m in metrics
            if pd.to_numeric(latest[m], errors="coerce").notna().any()}
