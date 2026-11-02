"""FDIC BankFind API client: institution search and quarterly financials.

Base URL https://api.fdic.gov/banks (the older banks.data.fdic.gov host
redirects there). No key is needed; FDIC_API_KEY is sent if set. Responses
are {"meta": {...}, "data": [...], "totals": {...}}; each record may be
wrapped as {"data": {...}}, and both shapes are accepted. Amounts are in
thousands of dollars; ratios are percentages.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import requests

BASE_URL = os.environ.get("FDIC_BASE_URL", "https://api.fdic.gov/banks")


class FdicError(RuntimeError):
    pass


def records(payload: dict) -> list[dict]:
    rows = payload.get("data") or []
    return [r["data"] if isinstance(r, dict) and isinstance(r.get("data"), dict) else r for r in rows]


class FdicClient:
    def __init__(self, base_url: str = BASE_URL, session: requests.Session | None = None,
                 cache_dir: Path | None = None, min_interval: float = 0.2, refresh: bool = False):
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.min_interval, self.refresh, self._last = min_interval, refresh, 0.0
        self.api_key = os.environ.get("FDIC_API_KEY", "")

    def get(self, endpoint: str, params: dict, cache_name: str | None = None) -> dict:
        if self.cache_dir and cache_name and not self.refresh:
            path = self.cache_dir / cache_name
            if path.exists():
                return json.loads(path.read_text(encoding="utf-8"))
        params = dict(params, format="json")
        if self.api_key:
            params["api_key"] = self.api_key
        for attempt in range(1, 6):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            resp = self.session.get(f"{self.base_url}/{endpoint}", params=params, timeout=60)
            if resp.status_code in (429, 500, 502, 503, 504):
                time.sleep(min(30, 2 ** attempt))
                continue
            if resp.status_code >= 400:
                raise FdicError(f"{endpoint} returned HTTP {resp.status_code}")
            payload = resp.json()
            if self.cache_dir and cache_name:
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                (self.cache_dir / cache_name).write_text(json.dumps(payload), encoding="utf-8")
            return payload
        raise FdicError(f"{endpoint}: FDIC kept refusing the request")

    def search_institutions(self, name: str, limit: int = 25) -> list[dict]:
        payload = self.get("institutions", {"search": f"NAME:{name}", "filters": "ACTIVE:1",
                                            "fields": "CERT,NAME,CITY,STALP,ASSET,ACTIVE,REPDTE",
                                            "sort_by": "ASSET", "sort_order": "DESC", "limit": limit})
        return records(payload)

    def institution(self, cert: int) -> dict | None:
        rows = records(self.get("institutions", {"filters": f"CERT:{int(cert)}",
                                                 "fields": "CERT,NAME,CITY,STALP,ASSET,ACTIVE", "limit": 1}))
        return rows[0] if rows else None

    def financials(self, cert: int, fields: list[str], quarters: int) -> list[dict]:
        cols = ",".join(dict.fromkeys(["CERT", "REPDTE"] + fields))
        payload = self.get("financials", {"filters": f"CERT:{int(cert)}", "fields": cols, "sort_by": "REPDTE",
                                          "sort_order": "DESC", "limit": quarters},
                           cache_name=f"financials_{int(cert)}_{quarters}.json")
        return records(payload)
