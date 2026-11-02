"""Ratios from Call Report fields, per bank and quarter.

Income-statement items in the Call Report are year to date, so charge-offs
and recoveries are annualised by the quarter of the year (x4 in Q1, x2 in Q2,
x4/3 in Q3, x1 in Q4). FDIC's own ROA, NIM and efficiency ratio are already
annualised. Amounts are in $ thousands; every ratio is in percent.
"""
from __future__ import annotations

import pandas as pd


def _num(v):
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def _ratio(a, b, scale=100.0):
    return a / b * scale if a is not None and b not in (None, 0) else None


def quarter_metrics(row: dict, fields: dict[str, str]) -> dict:
    g = {k: _num(row.get(code)) for k, code in fields.items()}
    repdte = str(row.get("REPDTE"))
    month = int(repdte[4:6]) if len(repdte) >= 6 else 12
    annualise = 12 / month
    nco = None
    if g["charge_offs"] is not None and g["recoveries"] is not None:
        nco = _ratio((g["charge_offs"] - g["recoveries"]) * annualise, g["net_loans"])
    gross_loans = (g["net_loans"] or 0) + (g["allowance"] or 0) if g["net_loans"] is not None else None
    return {
        "repdte": f"{repdte[:4]}-{repdte[4:6]}-{repdte[6:8]}" if len(repdte) == 8 else repdte,
        "assets_musd": g["assets"] / 1000 if g["assets"] is not None else None,
        "equity_musd": g["equity"] / 1000 if g["equity"] is not None else None,
        "tier1_leverage": g["tier1_leverage"], "cet1_ratio": g["cet1_ratio"],
        "equity_to_assets": _ratio(g["equity"], g["assets"]),
        "noncurrent_assets": _ratio(g["noncurrent_assets"], g["assets"]),
        "past_due_30_89": _ratio(g["past_due_30_89"], g["assets"]),
        "net_charge_offs": nco,
        "construction_to_equity": _ratio(g["construction_loans"], g["equity"]),
        "allowance_to_loans": _ratio(g["allowance"], gross_loans),
        "roa": g["roa"], "roe": g["roe"], "nim": g["nim"], "efficiency": g["efficiency"],
        "loans_to_deposits": _ratio(g["net_loans"], g["deposits"]),
        "uninsured_deposits": _ratio(g["uninsured"], g["deposits"]),
        "brokered_deposits": _ratio(g["brokered"], g["deposits"]),
        "cash_to_assets": _ratio(g["cash"], g["assets"]),
    }


def panel(snap: dict, fields: dict[str, str]) -> pd.DataFrame:
    """One row per bank-quarter, newest first within each bank."""
    rows = []
    for cert, bank in snap["banks"].items():
        for q in bank["quarters"]:
            rows.append({"cert": int(cert), "bank": bank["name"], **quarter_metrics(q, fields)})
    df = pd.DataFrame(rows)
    return df.sort_values(["cert", "repdte"], ascending=[True, False]).reset_index(drop=True)
