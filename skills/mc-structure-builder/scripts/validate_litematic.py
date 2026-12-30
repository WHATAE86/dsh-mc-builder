#!/usr/bin/env python3
"""Independent .litematic format validator (re-parses the file bytes).

Usage:
    python validate_litematic.py out.litematic [--data-version 5023] [--size X,Y,Z] [--save format_report.json]
Exit code 0 = valid, 1 = invalid.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcgen import validate_litematic  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass


def parse_size(text: str):
    parts = text.lower().replace("x", ",").split(",")
    parts = [p.strip() for p in parts if p.strip()]
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("size must be X,Y,Z")
    try:
        return tuple(int(p) for p in parts)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("size must contain integers") from exc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Validate a Litematica .litematic file")
    ap.add_argument("file")
    ap.add_argument("--data-version", type=int, default=None, help="expected MinecraftDataVersion (e.g. 5023)")
    ap.add_argument("--size", type=parse_size, default=None, help="expected EnclosingSize X,Y,Z")
    ap.add_argument("--save", default=None, help="write the JSON report here")
    args = ap.parse_args(argv)

    report = validate_litematic(args.file, data_version=args.data_version, expected_size=args.size)
    if args.save:
        Path(args.save).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = report.get("summary")
    if report["ok"]:
        print(f"FORMAT VALIDATION OK: {summary['region_count']} region(s), "
              f"DataVersion={summary['data_version']}, Version={summary['version']}.{summary['sub_version']}, "
              f"size={report.get('enclosing_size')}, volume={summary['total_volume']}, "
              f"non-air={summary['total_blocks_decoded']}")
    else:
        print("FORMAT VALIDATION FAILED:")
        for err in report["errors"]:
            print(" -", err)
    for warn in report.get("warnings", []):
        print("WARN:", warn)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
