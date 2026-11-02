"""Command line: bankcredit <command>.

  check-fields   request every configured field for one bank and report any
                 the API does not return
  snapshot       resolve the banks and pull their Call Report quarters
  run            rate the banks, write the ranking and the credit memo
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from bankcredit import settings
from bankcredit import snapshot as snap_mod


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bankcredit", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check-fields")
    p.add_argument("--cert", type=int, default=628, help="bank to test with (default 628)")
    p = sub.add_parser("snapshot")
    p.add_argument("--out", default=str(settings.SNAPSHOT_DIR))
    p = sub.add_parser("run")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--snapshot", default=str(settings.SNAPSHOT_DIR))
    src.add_argument("--synthetic", action="store_true")
    p.add_argument("--out")
    p.add_argument("--bank", help="memo bank (default: memo_bank in config/banks.yml)")
    args = parser.parse_args(argv)
    try:
        rating_cfg = settings.load("rating.yml")
        banks_cfg = settings.load("banks.yml")
        if args.cmd == "check-fields":
            from bankcredit.fdic import FdicClient
            fields = list(rating_cfg["fields"].values())
            rows = FdicClient().financials(args.cert, fields, 1)
            got = set(rows[0]) if rows else set()
            missing = [f for f in fields if f not in got]
            print(f"CERT {args.cert}: {len(fields) - len(missing)} of {len(fields)} fields returned")
            for f in missing:
                print(f"  missing: {f}")
            return 1 if missing else 0
        if args.cmd == "snapshot":
            snap = snap_mod.take(Path(args.out), banks_cfg, rating_cfg)
            print(f"{len(snap['banks'])} banks -> {args.out}")
            for pr in snap["manifest"]["problems"]:
                print(f"  note: {pr}")
            return 0
        from bankcredit import run as run_mod
        if args.synthetic:
            from bankcredit import synthetic
            snap = synthetic.snapshot()
            out = Path(args.out) if args.out else settings.OUTPUT_DIR / "synthetic"
            bank = args.bank or snap["manifest"]["memo_bank"]
        else:
            snap = snap_mod.load(Path(args.snapshot))
            out = Path(args.out) if args.out else settings.OUTPUT_DIR
            bank = args.bank or banks_cfg["memo_bank"]
        res = run_mod.run(snap, out, rating_cfg, bank)
        s = res["summary"]
        print(f"{s['banks']} banks rated; memo: {s['memo_bank']} grade {s['grade']}, outlook {s['outlook']}, "
              f"limit ${s['limit_musd']:,.0f}m -> {res['memo']}")
        return 0
    except Exception as exc:  # noqa: BLE001
        if os.environ.get("BANKCREDIT_DEBUG"):
            raise
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
