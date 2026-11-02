"""Pull and save the data: resolve each configured bank to its CERT, then
fetch the latest quarters of Call Report fields. Saved as JSON with a
manifest (as-of date, problems, SHA-256), so the analysis re-runs offline."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from pathlib import Path

from bankcredit.fdic import FdicClient

STOP = {"national", "association", "na", "n.a.", "bank", "the", "inc", "co", "company", "of", "and", "trust"}


class SnapshotError(RuntimeError):
    pass


def _tokens(name: str) -> set[str]:
    return {w for w in re.sub(r"[^a-z0-9 ]", " ", name.lower()).split() if w not in STOP}


def resolve(client: FdicClient, name: str, cert: int | None) -> tuple[dict, list[str]]:
    """The active institution matching the configured name: every name token
    must appear in the FDIC name. A configured CERT is used when it matches,
    and a mismatch is reported. A name with several matches and no CERT is an
    error: the largest match is often a different bank ("Citizens Bank" alone
    matches First-Citizens), so the CERT has to be pinned in config/banks.yml."""
    notes = []
    want = _tokens(name)
    hits = [h for h in client.search_institutions(name) if want <= _tokens(h.get("NAME", ""))]
    hits.sort(key=lambda h: float(h.get("ASSET") or 0), reverse=True)
    if cert is not None:
        inst = client.institution(cert)
        if inst is None:
            raise SnapshotError(f"{name}: CERT {cert} not found")
        if not want <= _tokens(inst.get("NAME", "")):
            notes.append(f"{name}: configured CERT {cert} is '{inst.get('NAME')}'")
        if hits and int(hits[0]["CERT"]) != int(cert):
            notes.append(f"{name}: name search's largest match is CERT {hits[0]['CERT']} ({hits[0].get('NAME')}); "
                         f"configured CERT {cert} kept")
        return inst, notes
    if not hits:
        raise SnapshotError(f"{name}: no active institution matches")
    if len(hits) > 1:
        shown = "; ".join(f"{h['CERT']} {h.get('NAME')}" for h in hits[:5])
        raise SnapshotError(f"{name}: {len(hits)} matches ({shown}); set cert in config/banks.yml")
    return hits[0], notes


def take(out_dir: Path, banks_cfg: dict, rating_cfg: dict, client: FdicClient | None = None) -> dict:
    client = client or FdicClient(cache_dir=Path(out_dir) / ".cache")
    fields = list(rating_cfg["fields"].values())
    banks, problems = {}, []
    for b in banks_cfg["banks"]:
        try:
            inst, notes = resolve(client, b["name"], b.get("cert"))
            problems += notes
            cert = int(inst["CERT"])
            rows = client.financials(cert, fields, int(banks_cfg.get("quarters", 8)))
            if not rows:
                raise SnapshotError("no financials returned")
            banks[str(cert)] = {"name": inst.get("NAME", b["name"]), "configured_name": b["name"], "cert": cert,
                                "city": inst.get("CITY"), "state": inst.get("STALP"), "quarters": rows}
        except Exception as exc:  # noqa: BLE001  (one bank failing does not stop the rest)
            problems.append(f"{b['name']}: {exc}")
    missing = sorted({f for f in fields if not any(f in q for bank in banks.values() for q in bank["quarters"])})
    if missing:
        problems.append(f"fields never returned by the API (check the codes in config/rating.yml): {missing}")
    snap = {"banks": banks, "manifest": {"as_of": dt.date.today().isoformat(), "synthetic": False,
                                         "source": "FDIC BankFind API (api.fdic.gov/banks): /institutions, /financials",
                                         "fields": fields, "missing_fields": missing, "problems": problems}}
    save(snap, out_dir)
    return snap


def save(snap: dict, out_dir: Path) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    text = json.dumps(snap["banks"], indent=1, sort_keys=True)
    (out_dir / "banks.json").write_text(text, encoding="utf-8")
    manifest = dict(snap["manifest"], sha256=hashlib.sha256(text.encode("utf-8")).hexdigest())
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")


def load(snap_dir: Path) -> dict:
    snap_dir = Path(snap_dir)
    if not (snap_dir / "manifest.json").exists():
        raise SnapshotError(f"no snapshot in {snap_dir}: run `bankcredit snapshot` (or use --synthetic)")
    manifest = json.loads((snap_dir / "manifest.json").read_text(encoding="utf-8"))
    text = (snap_dir / "banks.json").read_text(encoding="utf-8")
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != manifest["sha256"]:
        raise SnapshotError("banks.json does not match the manifest hash; re-run `bankcredit snapshot`")
    return {"banks": json.loads(text), "manifest": manifest}
