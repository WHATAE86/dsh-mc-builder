#!/usr/bin/env python3
"""大型结构分区：把一个 .litematic 切成多个带编号/坐标标注的独立投影文件。

Usage:
    python split_litematic.py <结构文件.litematic> [--out 分区目录] [--tile-size 256]
        [--name "建筑名"] [--data-version 5023] [--no-trim] [--keep-empty]

输出：分区目录/天空之城_分区01_X1-Z1_x.._y.._z...litematic 等、分区清单.json、分区说明.md
每块都是独立可校验的 .litematic；offset 相对原结构原点(0,0,0)，按 offset 放置即可拼回。
Exit code 0 = success.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcgen.split import split_litematic  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass


def parse_tile_size(text: str):
    parts = [p.strip() for p in str(text).lower().replace("x", ",").split(",") if p.strip()]
    try:
        vals = [int(p) for p in parts]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("tile-size must be N or X,Y,Z integers") from exc
    if len(vals) == 1:
        return vals[0]
    if len(vals) == 3 and min(vals) > 0:
        return tuple(vals)
    raise argparse.ArgumentTypeError("tile-size must be N or X,Y,Z positive integers")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="把大型 .litematic 切成多个带分区编号与坐标标注的投影文件")
    ap.add_argument("litematic")
    ap.add_argument("--out", default=None, help="分区输出目录（默认 <结构名>_分区）")
    ap.add_argument("--tile-size", type=parse_tile_size, default=256,
                    help="单块最大尺寸：N（三轴相同，默认 256）或 X,Y,Z")
    ap.add_argument("--name", default=None, help="建筑名（用于分区文件命名与标题；默认取文件内 Name）")
    ap.add_argument("--data-version", type=int, default=None, help="目标 DataVersion（默认沿用源文件）")
    ap.add_argument("--no-trim", action="store_true", help="不裁剪每块的空白边（保留完整 tile 网格尺寸）")
    ap.add_argument("--keep-empty", action="store_true", help="同时保留完全为空的 tile")
    args = ap.parse_args(argv)
    try:
        m = split_litematic(
            args.litematic, args.out, tile_size=args.tile_size, name=args.name,
            data_version=args.data_version, trim=not args.no_trim, keep_empty=args.keep_empty,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"SPLIT FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(f"SPLIT OK: {m['title']} → {m['total_tiles']} 个分区，共 {m['total_non_air']:,} 个非空气方块")
    print(f"  完整未分区主文件（原样保留，必须与分区一起交付）: {m['full_file']['path']}")
    print(f"  完整版 sha256: {m['full_file']['sha256']}")
    print(f"  输出目录: {m['outdir']}")
    for t in m["tiles"]:
        print(f"  分区{t['index']:02d}  {t['file']}  offset={tuple(t['offset'])}  size={t['size']}  非空气={t['non_air']:,}")
    print(f"  分区清单: {m['manifest_path']}")
    print(f"  分区说明: {m['guide_path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
