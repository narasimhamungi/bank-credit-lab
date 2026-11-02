"""Synthetic snapshot in the FDIC /financials layout, for tests, CI and
offline runs. Fifteen invented banks over eight quarters; one regional bank
deteriorates (so the outlook logic has something to find) and one reports no
CET1 ratio (so missing-field handling is exercised). Amounts in $ thousands,
ratios in percent, income items year to date, as in the Call Report."""
from __future__ import annotations

import numpy as np

QUARTER_ENDS = ["20260630", "20260331", "20251231", "20250930", "20250630", "20250331", "20241231", "20240930"]
MEMO_BANK = "Synthetic Regional Bank"


def snapshot(seed: int = 5) -> dict:
    rng = np.random.default_rng(seed)
    banks = {}
    names = [f"Synthetic Bank {i:02d}" for i in range(1, 15)] + [MEMO_BANK]
    for i, name in enumerate(names):
        cert = 90000 + i
        assets0 = float(np.exp(rng.uniform(np.log(2e7), np.log(3.5e9))))
        eq_ratio = rng.uniform(0.08, 0.12)
        dep_ratio = rng.uniform(0.70, 0.86)
        loan_ratio = rng.uniform(0.40, 0.72)
        roa = rng.uniform(0.6, 1.6)
        nim = rng.uniform(2.3, 3.8)
        t1 = rng.uniform(6.5, 11.0)
        cet1 = rng.uniform(10.0, 14.5)
        eff = rng.uniform(50, 70)
        nca = rng.uniform(0.002, 0.012)
        pd30 = rng.uniform(0.001, 0.006)
        nco = rng.uniform(0.002, 0.012)
        uninsured = rng.uniform(0.20, 0.55)
        brokered = rng.uniform(0.0, 0.08)
        cash = rng.uniform(0.03, 0.14)
        constr = rng.uniform(0.005, 0.05)
        stress = name == MEMO_BANK
        quarters = []
        for k, rep in enumerate(QUARTER_ENDS):           # k = 0 is the latest quarter
            drift = (len(QUARTER_ENDS) - 1 - k) / (len(QUARTER_ENDS) - 1) if stress else 0.0
            assets = assets0 * (1 - 0.01 * k)
            loans = assets * loan_ratio
            month = int(rep[4:6])
            ytd = month / 12
            row = {
                "CERT": cert, "REPDTE": rep, "ASSET": round(assets), "DEP": round(assets * dep_ratio),
                "EQ": round(assets * eq_ratio), "LNLSNET": round(loans),
                "ROA": round(roa - 0.9 * drift + rng.normal(0, 0.05), 4), "ROE": round((roa - 0.9 * drift) / eq_ratio, 4),
                "NIMY": round(nim - 0.4 * drift + rng.normal(0, 0.03), 4),
                "RBC1AAJ": round(t1 - 1.5 * drift + rng.normal(0, 0.05), 4),
                "IDT1CER": None if i == 3 else round(cet1 - 1.5 * drift, 4),
                "EEFFR": round(eff + 8 * drift, 4),
                "NAASSET": round(assets * (nca + 0.012 * drift)), "P3ASSET": round(assets * (pd30 + 0.004 * drift)),
                "DRLNLS": round(loans * (nco + 0.01 * drift) * ytd / 0.85), "CRLNLS": round(loans * nco * ytd * 0.15 / 0.85),
                "LNATRES": round(loans * 0.014), "LNRECONS": round(assets * (constr + 0.03 * drift)),
                "BRO": round(assets * dep_ratio * (brokered + 0.06 * drift)),
                "DEPUNINS": round(assets * dep_ratio * (uninsured + 0.15 * drift)),
                "CHBAL": round(assets * cash),
            }
            if i == 3:
                row.pop("IDT1CER")
            quarters.append(row)
        banks[str(cert)] = {"name": name, "configured_name": name, "cert": cert, "city": "Synthetic", "state": "XX",
                            "quarters": quarters}
    return {"banks": banks, "manifest": {"as_of": "2026-10-29", "synthetic": True, "memo_bank": MEMO_BANK,
                                         "source": "synthetic", "fields": [], "missing_fields": [], "problems": []}}
