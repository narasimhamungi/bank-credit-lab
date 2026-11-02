"""Rate every bank in a snapshot, write the ranking, and write the memo for
the chosen bank."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from bankcredit import charts, memo, metrics, rating


class RunError(RuntimeError):
    pass


def ranking_markdown(rated: pd.DataFrame, manifest: dict, sens: pd.DataFrame | None = None,
                     rank_corr: dict | None = None) -> str:
    lines = ["# Bank counterparty ranking", ""]
    if manifest.get("synthetic"):
        lines += ["**SYNTHETIC DATA: invented banks for testing.**", ""]
    lines += [f"Source: {manifest.get('source')}. Snapshot {manifest.get('as_of')}. Limits use illustrative tiers "
              "(config/rating.yml).", "",
              "| Bank | CERT | Quarter | Assets ($bn) | Grade | Composite | Outlook | C | A | E | L | Limit ($m) | Tenor (y) | Flag |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in rated.iterrows():
        def f(v, d=2):
            return "n.a." if v is None or v != v else f"{v:,.{d}f}"
        lines.append(f"| {r['bank']} | {r['cert']} | {r['repdte']} | {f(r['assets_musd'] / 1000, 1)} | {r['grade']} | "
                     f"{f(r['composite'])} | {r['outlook']} | {f(r['score_C'])} | {f(r['score_A'])} | "
                     f"{f(r['score_E'])} | {f(r['score_L'])} | {f(r['limit_musd'], 0)} | {r['tenor_years']:g} | {r.get('break_flag') or ''} |")
    if rated["break_flag"].astype(bool).any():
        lines += ["", "Flag: total assets moved by more than 10% in one quarter inside the outlook window, so the "
                  "four-quarter change compares two different balance sheets (an acquisition is the usual cause). "
                  "Read that bank's outlook with care."]
    if sens is not None and len(sens):
        cases = [c[0] for c in rating.SENSITIVITY_CASES]
        moved = sens[~sens["stable"]]
        same = ", ".join(f"{int((sens[c] == sens['grade']).sum())} under {c}" for c in cases)
        lines += ["", "## How much of the grading is the calibration", "",
                  f"Banks keeping their grade out of {len(sens)}: {same}; {int(sens['stable'].sum())} keep it in all four. "
                  "Thresholds move every metric together, grade bands move the composite cut-offs."]
        if rank_corr:
            lines += ["", "Rank correlation of the composite with the base case: " +
                      "; ".join(f"{k} {v:.2f}" for k, v in rank_corr.items()) + "."]
        if len(moved):
            lines += ["", "| Bank | Grade | Composite | " + " | ".join(cases) + " |",
                      "|---|---|---|" + "---|" * len(cases)]
            for _, r in moved.iterrows():
                lines.append(f"| {r['bank']} | {r['grade']} | {r['composite']:.2f} | " +
                             " | ".join(str(r[c]) for c in cases) + " |")
    problems = manifest.get("problems") or []
    if problems:
        lines += ["", "## Snapshot notes", ""] + [f"- {p}" for p in problems]
    return "\n".join(lines) + "\n"


def run(snap: dict, out_dir: Path, rating_cfg: dict, memo_bank: str) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    panel = metrics.panel(snap, rating_cfg["fields"])
    rated = rating.rate_panel(panel, rating_cfg)
    sens = rating.grade_sensitivity(panel, rating_cfg)
    rank_corr = rating.rank_stability(panel, rating_cfg)
    synthetic = bool(snap["manifest"].get("synthetic"))
    names = {c: b["name"] for c, b in snap["banks"].items()}
    configured = {b.get("configured_name", b["name"]).lower(): int(c) for c, b in snap["banks"].items()}
    cert = configured.get(memo_bank.lower())
    if cert is None:
        matches = [int(c) for c, n in names.items() if memo_bank.lower() in n.lower()]
        if not matches:
            raise RunError(f"memo bank '{memo_bank}' is not in the snapshot")
        cert = matches[0]
    row = rated[rated["cert"] == cert].iloc[0].to_dict()
    latest = panel[panel["cert"] == cert].sort_values("repdte", ascending=False).iloc[0].to_dict()
    scores = rating.score_quarter(latest, rating_cfg)["scores"]
    peers = rating.peer_medians(panel[panel["cert"] != cert], list(rating_cfg["metrics"]))
    chart = charts.trends(panel, cert, [("tier1_leverage", "Tier 1 leverage ratio (%)"),
                                        ("noncurrent_assets", "Noncurrent assets / assets (%)"),
                                        ("roa", "ROA (%)"), ("uninsured_deposits", "Uninsured deposits / deposits (%)")],
                          out / "memo_trends.png", synthetic)
    slug = "".join(ch if ch.isalnum() else "_" for ch in row["bank"].lower()).strip("_")
    memo_path = memo.build(out / f"credit_memo_{slug}.pdf", row, latest, scores, peers, chart, rating_cfg,
                           len(rated) - 1, synthetic)
    table = rated.drop(columns=["composite_history"])
    table.to_csv(out / "ranking.csv", index=False)
    (out / "ranking.md").write_text(ranking_markdown(rated, snap["manifest"], sens, rank_corr), encoding="utf-8")
    panel.to_csv(out / "metrics_panel.csv", index=False)
    sens.to_csv(out / "grade_sensitivity.csv", index=False)
    summary = {"memo_bank": row["bank"], "cert": cert, "grade": row["grade"], "outlook": row["outlook"],
               "composite": row["composite"], "limit_musd": row["limit_musd"], "tenor_years": row["tenor_years"],
               "banks": len(rated), "grades": rated["grade"].value_counts().to_dict(),
               "grade_stable_banks": int(sens["stable"].sum()), "synthetic": synthetic}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=float), encoding="utf-8")
    return {"rated": rated, "panel": panel, "memo": memo_path, "summary": summary,
            "files": [out / n for n in ("ranking.csv", "ranking.md", "metrics_panel.csv", "grade_sensitivity.csv", "summary.json")] +
            [chart, memo_path]}
