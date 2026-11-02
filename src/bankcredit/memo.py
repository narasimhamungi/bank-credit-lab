"""Two-page counterparty credit memo (A4 portrait) for one bank: rating,
outlook and proposed limit first, then the metrics against peers, trends,
strengths and weaknesses, limit conditions and the caveats."""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (Image, KeepInFrame, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from bankcredit.rating import COMPONENTS

INK, INK2, RULE, NAVY, RED = (colors.HexColor(c) for c in ("#0b0b0b", "#52514e", "#bfbfbf", "#1F3864", "#c00000"))
S = {
    "title": ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=NAVY),
    "sub": ParagraphStyle("s", fontName="Helvetica", fontSize=8.5, leading=11, textColor=INK2),
    "h": ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=10, leading=13, spaceBefore=6, spaceAfter=3),
    "body": ParagraphStyle("b", fontName="Helvetica", fontSize=9, leading=12),
    "bullet": ParagraphStyle("bl", fontName="Helvetica", fontSize=9, leading=12, leftIndent=10, spaceAfter=2),
    "small": ParagraphStyle("sm", fontName="Helvetica", fontSize=7.5, leading=9.5, textColor=INK2),
    "box": ParagraphStyle("bx", fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=INK),
}


def _fmt(v, d=2):
    return "n.a." if v is None or v != v else f"{v:,.{d}f}"


def _table(rows, widths, bold_rows=()):
    t = Table(rows, colWidths=widths, hAlign="LEFT")
    st = [("FONT", (0, 0), (-1, -1), "Helvetica", 8.5), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5),
          ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK), ("LINEBELOW", (0, -1), (-1, -1), 0.5, RULE),
          ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("TOPPADDING", (0, 0), (-1, -1), 1.8),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8)]
    for r in bold_rows:
        st.append(("FONT", (0, r), (-1, r), "Helvetica-Bold", 8.5))
    t.setStyle(TableStyle(st))
    return t


def strengths_weaknesses(latest: dict, scores: dict, peers: dict, cfg: dict) -> tuple[list[str], list[str]]:
    items, better = [], {}
    for name, s in scores.items():
        if s is None:
            continue
        m = cfg["metrics"][name]
        v, med = latest.get(name), peers.get(name)
        # a strength must be strong on the thresholds and better than the peer median in the metric's direction
        better[name] = (v is not None and med is not None and v == v and
                        (v > med if m["direction"] == "higher" else v < med))
        items.append((s, name, f"{m['label']}: {_fmt(v)} against a peer median of "
                               f"{_fmt(med)} (score {s} of 5)"))
    strong = [t for s, n, t in sorted(items) if s <= 2 and better[n]][:4]
    weak = [t for s, _, t in sorted(items, reverse=True) if s >= 4][:4]
    if not weak:
        weak = [t for s, _, t in sorted(items, reverse=True)[:2]]
    return strong, weak


def conditions(rated: dict, latest: dict, cfg: dict) -> list[str]:
    out = []
    if rated["outlook"] == "Negative":
        out.append("Outlook negative: the limit is set one tier below the grade; reassess on the next Call Report.")
    if (rated.get("score_L") or 0) >= 3.5:
        out.append(f"Liquidity is the weakest area (uninsured deposits {_fmt(latest.get('uninsured_deposits'), 1)}% of "
                   "deposits): keep exposure short-dated and review quarterly.")
    if (rated.get("score_A") or 0) >= 3.5:
        out.append("Asset quality is weak: prefer secured or short-dated exposure and track noncurrent assets "
                   "and construction lending each quarter.")
    m = cfg["metrics"]
    out.append(f"Early-warning triggers (score-4 boundaries): tier 1 leverage below {m['tier1_leverage']['thresholds'][2]}%, "
               f"noncurrent assets above {m['noncurrent_assets']['thresholds'][2]}% of assets, uninsured deposits above "
               f"{m['uninsured_deposits']['thresholds'][2]}% of deposits.")
    if rated["coverage"] < 1:
        missing = [n for n in cfg["metrics"] if latest.get(n) is None or latest.get(n) != latest.get(n)]
        out.append(f"Not scored for lack of data: {', '.join(missing)}; the component averages use what is "
                   "available.")
    return out


def build(path: Path, rated: dict, latest: dict, scores: dict, peers: dict, chart: Path, cfg: dict,
          n_peers: int, synthetic: bool = False) -> Path:
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm,
                            bottomMargin=14 * mm, title=f"Credit memo: {rated['bank']}", author="bank-credit-lab")
    width = A4[0] - 32 * mm
    lim = rated
    story = []
    if synthetic:
        story.append(Paragraph("SYNTHETIC DATA: an invented bank; not an assessment of any real institution.",
                               ParagraphStyle("w", parent=S["small"], textColor=RED, fontName="Helvetica-Bold")))
    story += [Paragraph(f"Counterparty credit memo: {rated['bank']}", S["title"]),
              Paragraph(f"FDIC certificate {rated['cert']} | Call Report as of {rated['repdte']} | total assets "
                        f"${_fmt(rated['assets_musd'] / 1000, 1)}bn | equity capital ${_fmt(rated['equity_musd'], 0)}m",
                        S["sub"]), Spacer(1, 6)]
    tenor = lim["tenor_years"]
    tenor_txt = "no new exposure" if not tenor else (f"{tenor:g} years" if tenor >= 1 else f"{tenor * 12:.0f} months")
    if lim["limit_musd"] > 0:
        limit_txt = (f"Proposed limit ${_fmt(lim['limit_musd'], 0)}m, maximum tenor {tenor_txt}. Basis: "
                     f"{lim['limit_basis']}, tier {lim['limit_tier']}.")
    else:
        limit_txt = f"Proposed limit: none ({lim['limit_basis']})."
    box = Table([[Paragraph(f"Rating {rated['grade']} (composite {_fmt(rated['composite'])} on a 1-5 scale), outlook "
                            f"{rated['outlook']}.<br/>{limit_txt}", S["box"])]], colWidths=[width])
    box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, NAVY), ("BACKGROUND", (0, 0), (-1, -1),
                                                                   colors.HexColor("#eef3fb")),
                             ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    comps = {c: rated.get(f"score_{c}") for c in COMPONENTS if rated.get(f"score_{c}") is not None}
    worst = sorted(comps, key=comps.get, reverse=True)[:2]
    best = min(comps, key=comps.get) if comps else None
    hist = [h for h in rated.get("composite_history", []) if h is not None]
    trend = ""
    if len(hist) > cfg["outlook"]["quarters"]:
        trend = (f" Four quarters earlier the composite was {_fmt(hist[cfg['outlook']['quarters']])}, so the outlook "
                 f"is {rated['outlook'].lower()}.")
    rationale = (f"The grade is driven by {COMPONENTS[worst[0]].lower()} ({_fmt(comps[worst[0]])})"
                 + (f" and {COMPONENTS[worst[1]].lower()} ({_fmt(comps[worst[1]])})" if len(worst) > 1 else "")
                 + (f"; {COMPONENTS[best].lower()} is the strongest area ({_fmt(comps[best])})." if best else ".")
                 + trend)
    story += [box, Spacer(1, 6), Paragraph("Basis for the rating", S["h"]), Paragraph(rationale, S["body"]),
              Paragraph("Component scores (1 strong, 5 weak)", S["h"])]
    comp_rows = [["Component", "Score", "Weight"]] + [
        [COMPONENTS[c], _fmt(rated.get(f"score_{c}")), f"{cfg['weights'][c]:.0%}"] for c in COMPONENTS]
    comp_rows.append(["Composite", _fmt(rated["composite"]), ""])
    comp_rows += [["Management", "not scored", ""], ["Sensitivity to market risk", "not scored", ""]]
    story.append(_table(comp_rows, [70 * mm, 25 * mm, 20 * mm], bold_rows=(5,)))
    story.append(Paragraph(f"Metrics against {n_peers} peers (latest quarter)", S["h"]))
    rows = [["Metric", "Bank", "Peer median", "Score"]]
    for comp in COMPONENTS:
        for name, m in cfg["metrics"].items():
            if m["component"] != comp:
                continue
            rows.append([f"{comp}  {m['label']}", _fmt(latest.get(name)), _fmt(peers.get(name)),
                         "n.a." if scores.get(name) is None else str(scores[name])])
    story.append(_table(rows, [92 * mm, 25 * mm, 25 * mm, 18 * mm]))
    notes = [f"{m['label']}: {m['note']}" for m in cfg["metrics"].values() if m.get("note")]
    story.append(Paragraph("Regulatory reference points: " + "; ".join(notes) + ". All other thresholds are "
                           "this project's assumptions (config/rating.yml).", S["small"]))
    story.append(KeepInFrame(width, 1, [], mode="shrink"))
    story.append(PageBreak())
    story += [Paragraph("Trends against the peer median", S["h"]), Image(str(chart), width=width, height=width * 0.64)]
    strong, weak = strengths_weaknesses(latest, scores, peers, cfg)
    story.append(Paragraph("Strengths", S["h"]))
    story += [Paragraph(t, S["bullet"], bulletText="-") for t in (strong or ["No metric scores 1 or 2."])]
    story.append(Paragraph("Weaknesses", S["h"]))
    story += [Paragraph(t, S["bullet"], bulletText="-") for t in weak]
    story.append(Paragraph("Limit conditions", S["h"]))
    story += [Paragraph(t, S["bullet"], bulletText="-") for t in conditions(rated, latest, cfg)]
    story.append(Paragraph("Caveats", S["h"]))
    story.append(Paragraph(
        "The limit tiers are illustrative assumptions, not any institution's policy. The data covers US "
        "banks only, from FDIC Call Reports for the insured bank rather than its holding company, on US regulatory "
        "and accounting definitions; a global counterparty book spans regimes and disclosures this "
        "data does not cover. Management and sensitivity to market risk, two of the six CAMELS components, need "
        "supervisory information and are not scored. This is an analytical exercise on public data, not a "
        "supervisory rating or an investment recommendation.", S["body"]))
    doc.build(story)
    return Path(path)
