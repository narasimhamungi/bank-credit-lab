import copy
import json

import pytest
from pypdf import PdfReader

from bankcredit import cli, fdic, metrics, rating, settings, snapshot, synthetic
from bankcredit import run as run_mod


@pytest.fixture(scope="module")
def cfg():
    return settings.load("rating.yml")


class Resp:
    def __init__(self, status, payload):
        self.status_code, self._p = status, payload

    def json(self):
        return self._p


class Session:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        return self.responses.pop(0)


def test_records_accepts_both_shapes():
    assert fdic.records({"data": [{"data": {"CERT": 1}}, {"CERT": 2}]}) == [{"CERT": 1}, {"CERT": 2}]
    assert fdic.records({}) == []


def test_client_retries_caches_and_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(fdic.time, "sleep", lambda s: None)
    s = Session([Resp(429, {}), Resp(200, {"data": [{"data": {"CERT": 628, "REPDTE": "20260630"}}]})])
    c = fdic.FdicClient(session=s, cache_dir=tmp_path, min_interval=0)
    rows = c.financials(628, ["ASSET"], 8)
    assert rows[0]["CERT"] == 628 and len(s.calls) == 2
    url, params = s.calls[-1]
    assert url.endswith("/financials") and params["format"] == "json" and params["filters"] == "CERT:628"
    assert params["fields"].startswith("CERT,REPDTE,ASSET")
    c2 = fdic.FdicClient(session=Session([]), cache_dir=tmp_path)
    assert c2.financials(628, ["ASSET"], 8)[0]["CERT"] == 628      # from the cache
    with pytest.raises(fdic.FdicError, match="404"):
        fdic.FdicClient(session=Session([Resp(404, {})]), min_interval=0).institution(1)


class FakeClient:
    def __init__(self, inst, fin):
        self.inst, self.fin = inst, fin

    def search_institutions(self, name, limit=25):
        return [i for i in self.inst if name.split()[0].lower() in i["NAME"].lower()]

    def institution(self, cert):
        return next((i for i in self.inst if int(i["CERT"]) == int(cert)), None)

    def financials(self, cert, fields, quarters):
        return self.fin.get(int(cert), [])


INST = [{"CERT": 628, "NAME": "JPMorgan Chase Bank, National Association", "ASSET": 3.5e9},
        {"CERT": 9999, "NAME": "JPMorgan Chase Bank Trust Co", "ASSET": 1e6},
        {"CERT": 57512, "NAME": "Western Alliance Bank", "ASSET": 8e7}]


def test_resolve(cfg):
    c = FakeClient(INST, {})
    with pytest.raises(snapshot.SnapshotError, match="2 matches.*set cert"):
        snapshot.resolve(c, "JPMorgan Chase Bank", None)      # ambiguous without a CERT: never guess the largest
    inst, notes = snapshot.resolve(c, "JPMorgan Chase Bank", 628)
    assert inst["CERT"] == 628 and not notes
    assert snapshot.resolve(c, "Western Alliance Bank", None)[0]["CERT"] == 57512
    inst, notes = snapshot.resolve(c, "Western Alliance Bank", 628)
    assert inst["CERT"] == 628 and any("configured CERT 628" in n for n in notes)
    with pytest.raises(snapshot.SnapshotError):
        snapshot.resolve(c, "Silicon Valley Bank", None)


def test_take_and_load(tmp_path, cfg):
    fin = {628: [{"CERT": 628, "REPDTE": "20260630", "ASSET": 100, "DEP": 80}],
           57512: [{"CERT": 57512, "REPDTE": "20260630", "ASSET": 50}]}
    banks = {"quarters": 8, "banks": [{"name": "JPMorgan Chase Bank", "cert": 628}, {"name": "Western Alliance Bank"},
                                       {"name": "Silicon Valley Bank"}]}
    snap = snapshot.take(tmp_path, banks, cfg, client=FakeClient(INST, fin))
    assert set(snap["banks"]) == {"628", "57512"}
    probs = snap["manifest"]["problems"]
    assert any(p.startswith("Silicon Valley Bank") for p in probs)
    assert "RBC1AAJ" in snap["manifest"]["missing_fields"]
    loaded = snapshot.load(tmp_path)
    assert loaded["banks"]["628"]["quarters"][0]["ASSET"] == 100
    (tmp_path / "banks.json").write_text(json.dumps({}), encoding="utf-8")
    with pytest.raises(snapshot.SnapshotError, match="hash"):
        snapshot.load(tmp_path)


def test_quarter_metrics(cfg):
    row = {"REPDTE": "20260630", "ASSET": 1000, "DEP": 800, "EQ": 100, "LNLSNET": 600, "LNATRES": 12,
           "DRLNLS": 5, "CRLNLS": 1, "NAASSET": 6, "P3ASSET": 2, "LNRECONS": 30, "BRO": 40, "DEPUNINS": 240,
           "CHBAL": 70, "ROA": 1.1, "RBC1AAJ": 9.0}
    m = metrics.quarter_metrics(row, cfg["fields"])
    assert m["repdte"] == "2026-06-30"
    assert m["equity_to_assets"] == pytest.approx(10.0)
    assert m["net_charge_offs"] == pytest.approx((5 - 1) * 2 / 600 * 100)      # half-year YTD annualised
    assert m["allowance_to_loans"] == pytest.approx(12 / 612 * 100)
    assert m["loans_to_deposits"] == pytest.approx(75.0) and m["uninsured_deposits"] == pytest.approx(30.0)
    assert m["construction_to_equity"] == pytest.approx(30.0) and m["cet1_ratio"] is None


@pytest.mark.parametrize("value, direction, expected", [
    (10.0, "higher", 1), (9.99, "higher", 2), (4.9, "higher", 5), (0.3, "lower", 1), (0.31, "lower", 2),
    (2.5, "lower", 5), (None, "lower", None)])
def test_metric_score(value, direction, expected):
    th = [10.0, 8.0, 6.5, 5.0] if direction == "higher" else [0.3, 0.6, 1.0, 2.0]
    assert rating.metric_score(value, direction, th) == expected


def test_grade_outlook_and_limit(cfg):
    assert rating.grade(1.75, cfg) == "A" and rating.grade(1.76, cfg) == "B" and rating.grade(4.9, cfg) == "F"
    assert rating.outlook([3.0, 2.9, 2.8, 2.7, 2.6], cfg) == "Negative"
    assert rating.outlook([2.0, 2.1, 2.2, 2.3, 2.4], cfg) == "Positive"
    assert rating.outlook([2.0, 2.0], cfg) == "Not assessed"
    lim = rating.limit("B", "Stable", 1000.0, cfg)
    assert lim["limit_musd"] == pytest.approx(75.0) and lim["tenor_years"] == 3
    assert rating.limit("A", "Stable", 1e6, cfg)["limit_musd"] == 500                 # tier cap binds
    assert rating.limit("B", "Negative", 1000.0, cfg)["tier"] == "C"                  # one tier lower
    assert rating.limit("F", "Stable", 1000.0, cfg)["limit_musd"] == 0


def test_balance_sheet_break_is_flagged_not_corrected(cfg):
    import pandas as pd
    g = pd.DataFrame({"repdte": ["2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30"],
                      "assets_musd": [100.0, 102.0, 104.0, 145.0, 147.0]})
    assert rating.balance_sheet_break(g, cfg) == "assets +39% in 2026-03-31"
    assert rating.balance_sheet_break(g.assign(assets_musd=[100, 102, 104, 106, 108.0]), cfg) == ""
    # a jump older than the four-quarter window does not matter
    old = pd.DataFrame({"repdte": ["2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30"],
                        "assets_musd": [100.0, 145.0, 146.0, 147.0, 148.0, 149.0]})
    assert rating.balance_sheet_break(old, cfg) == ""


def test_strengths_must_beat_the_peer_median(cfg):
    from bankcredit import memo
    latest = {"nim": 3.6, "loans_to_deposits": 79.0, "cet1_ratio": 11.6, "brokered_deposits": 18.0}
    peers = {"nim": 3.1, "loans_to_deposits": 74.0, "cet1_ratio": 12.2, "brokered_deposits": 3.7}
    scores = {"nim": 1, "loans_to_deposits": 2, "cet1_ratio": 2, "brokered_deposits": 5}
    strong, weak = memo.strengths_weaknesses(latest, scores, peers, cfg)
    assert len(strong) == 1 and strong[0].startswith("Net interest margin")   # 79 vs 74 and 11.6 vs 12.2 are worse than peers
    assert len(weak) == 1 and weak[0].startswith("Brokered")


def test_grade_sensitivity_direction(cfg):
    import pandas as pd
    tight = rating._shifted(cfg, 1.10, -0.10)
    assert tight["metrics"]["tier1_leverage"]["thresholds"][0] > cfg["metrics"]["tier1_leverage"]["thresholds"][0]   # higher is good: asks more
    assert tight["metrics"]["noncurrent_assets"]["thresholds"][0] < cfg["metrics"]["noncurrent_assets"]["thresholds"][0]  # lower is good
    assert tight["grades"][0][0] == pytest.approx(cfg["grades"][0][0] - 0.10) and tight["grades"][-1] == cfg["grades"][-1]
    snap = synthetic.snapshot()
    panel = metrics.panel(snap, cfg["fields"])
    sens = rating.grade_sensitivity(panel, cfg)
    assert len(sens) == 15 and set(sens["stable"]) <= {True, False}
    order = [g for _, g in cfg["grades"]]
    i = lambda g: order.index(g)
    assert (sens["grade"].map(i) >= 0).all()
    # tighter standards never improve a grade, looser never worsen it
    rc = rating.rank_stability(panel, cfg)
    assert set(rc) == {"thresholds 10% tighter", "thresholds 10% looser"} and all(-1 <= v <= 1 for v in rc.values())
    assert all(i(r["thresholds 10% tighter"]) >= i(r["grade"]) and i(r["thresholds 10% looser"]) <= i(r["grade"])
               for _, r in sens.iterrows())


def test_missing_metrics_renormalise(cfg):
    row = {"tier1_leverage": 9.0, "roa": 1.2}
    s = rating.score_quarter(row, cfg)
    assert s["components"]["A"] is None and s["components"]["L"] is None
    assert s["composite"] == pytest.approx((2 * 0.3 + 2 * 0.2) / 0.5)
    assert s["coverage"] == pytest.approx(2 / len(cfg["metrics"]))


def test_synthetic_run(tmp_path, cfg):
    snap = synthetic.snapshot()
    res = run_mod.run(snap, tmp_path, cfg, synthetic.MEMO_BANK)
    rated = res["rated"].set_index("bank")
    assert rated.loc[synthetic.MEMO_BANK, "outlook"] == "Negative"
    assert rated.loc[synthetic.MEMO_BANK, "composite"] == rated["composite"].max()
    assert rated.loc["Synthetic Bank 04", "coverage"] < 1                              # no CET1 reported
    pdf = PdfReader(str(res["memo"]))
    assert len(pdf.pages) == 2 and "SYNTHETIC" in pdf.pages[0].extract_text()
    md = (tmp_path / "ranking.md").read_text(encoding="utf-8")
    assert md.split("## How much of the grading")[0].count("| Synthetic") == 15
    sens = res["rated"].shape[0], (tmp_path / "grade_sensitivity.csv").exists()
    assert sens == (15, True) and "Banks keeping their grade" in md
    bad = copy.deepcopy(snap)
    with pytest.raises(run_mod.RunError):
        run_mod.run(bad, tmp_path, cfg, "No Such Bank")


def test_cli(tmp_path, capsys):
    assert cli.main(["run", "--synthetic", "--out", str(tmp_path)]) == 0
    assert "15 banks rated" in capsys.readouterr().out
    assert cli.main(["run", "--snapshot", str(tmp_path / "none")]) == 2
    assert "bankcredit snapshot" in capsys.readouterr().err
