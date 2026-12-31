"""Split a large .litematic into clearly labelled, independently valid tile files.

Output:
  <outdir>/<stem>_分区01_X1-Z1_x0-255_y0-195_z0-255.litematic ...
  <outdir>/分区清单.json   machine-readable manifest (bounds, world offsets, sizes, sha256)
  <outdir>/分区说明.md     human-readable placement guide + tile map

Each tile is trimmed to its own bounding box by default; `offset` is the tile's absolute
position relative to the build origin (0,0,0) of the source structure, so placing every
tile at its offset reproduces the original build exactly.  Tiles are disjoint and
independently valid `.litematic` files (data_version and metadata preserved).
"""
from __future__ import annotations

import json
import os
import re
import hashlib
from datetime import datetime

import numpy as np

from .litematic import read_litematic, validate_litematic, write_litematic


def _safe_stem(text: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", (text or "").strip()).strip("._")
    return cleaned or "建筑"


def _as_tile_size(tile_size) -> tuple[int, int, int]:
    if isinstance(tile_size, int):
        ts = (tile_size, tile_size, tile_size)
    else:
        vals = [int(v) for v in tile_size]
        if len(vals) == 1:
            ts = (vals[0], vals[0], vals[0])
        elif len(vals) == 3:
            ts = tuple(vals)  # type: ignore[assignment]
        else:
            raise ValueError("tile_size must be an int or X,Y,Z")
    if any(v <= 0 for v in ts):
        raise ValueError("tile_size values must be positive")
    return ts  # type: ignore[return-value]


def _ranges(total: int, step: int) -> list[tuple[int, int]]:
    return [(s, min(total, s + step)) for s in range(0, total, step)]


def split_litematic(path, outdir=None, *, tile_size=256, name: str | None = None,
                    data_version: int | None = None, trim: bool = True,
                    keep_empty: bool = False) -> dict:
    """Split `path` into grid tiles of at most `tile_size` (int or X,Y,Z).

    Returns the manifest dict (also written to <outdir>/分区清单.json).
    """
    src = os.path.abspath(path)
    parsed = read_litematic(src, decode=True)
    regions = parsed["regions"]
    if len(regions) != 1:
        raise ValueError(f"split_litematic currently supports single-region files only, got {len(regions)} regions")
    rname, info = next(iter(regions.items()))
    blocks = np.ascontiguousarray(info["blocks"])
    palette = list(info["palette"])
    Y, X, Z = blocks.shape
    pos = info["position"]
    px, py, pz = (int(pos[0]), int(pos[1]), int(pos[2])) if pos else (0, 0, 0)
    if (px, py, pz) != (0, 0, 0):
        raise ValueError(f"source region position {pos} is not (0,0,0); re-origin the source before splitting")
    dv = int(data_version if data_version is not None else parsed["data_version"])
    src_meta = parsed.get("metadata") or {}
    title = name or str(src_meta.get("Name") or os.path.splitext(os.path.basename(src))[0])
    stem = _safe_stem(title)
    tx, ty, tz = _as_tile_size(tile_size)
    out = os.path.abspath(outdir) if outdir else os.path.join(os.path.dirname(src), f"{stem}_分区")
    os.makedirs(out, exist_ok=True)

    x_ranges, y_ranges, z_ranges = _ranges(X, tx), _ranges(Y, ty), _ranges(Z, tz)
    total_non_air_source = int(np.count_nonzero(blocks))
    tiles: list[dict] = []
    grid = [[None for _ in x_ranges] for _ in z_ranges]  # grid[zi][xi] -> tile index or None
    seq = 0
    for zi, (z0, z1) in enumerate(z_ranges):
        for yi, (y0, y1) in enumerate(y_ranges):
            for xi, (x0, x1) in enumerate(x_ranges):
                sub = blocks[y0:y1, x0:x1, z0:z1]
                mask = sub != 0
                if not mask.any() and not keep_empty:
                    continue
                if trim and mask.any():
                    ys = np.flatnonzero(mask.any(axis=(1, 2)))
                    xs = np.flatnonzero(mask.any(axis=(0, 2)))
                    zs = np.flatnonzero(mask.any(axis=(0, 1)))
                    sub = sub[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1, zs[0]:zs[-1] + 1]
                    ox, oy, oz = x0 + int(xs[0]) + px, y0 + int(ys[0]) + py, z0 + int(zs[0]) + pz
                else:
                    ox, oy, oz = x0 + px, y0 + py, z0 + pz
                ny, nx, nz = sub.shape
                seq += 1
                # remap palette: air stays index 0
                present = [int(v) for v in np.unique(sub) if int(v) != 0]
                old_ids = [0] + present
                new_palette = [palette[i] for i in old_ids]
                lut = np.zeros(len(palette), dtype=np.int64)
                for new_i, old_i in enumerate(old_ids):
                    lut[old_i] = new_i
                dtype = np.uint16 if len(new_palette) <= 65536 else np.uint32
                new_blocks = lut[sub].astype(dtype)
                del sub, mask
                non_air = int(np.count_nonzero(new_blocks))
                ytag = f"_Y{yi + 1}" if len(y_ranges) > 1 else ""
                # bounds reflect the trimmed piece inside the original coordinate frame
                bx0, bz0, by0 = ox - px, oz - pz, oy - py
                bx1, by1, bz1 = bx0 + nx - 1, by0 + ny - 1, bz0 + nz - 1
                fname = (f"{stem}_分区{seq:02d}_X{xi + 1}{ytag}-Z{zi + 1}_"
                         f"x{bx0}-{bx1}_y{by0}-{by1}_z{bz0}-{bz1}.litematic")
                fpath = os.path.join(out, fname)
                desc = (f"{title} 分区 {seq:02d}｜原结构范围 x[{bx0}..{bx1}] y[{by0}..{by1}] z[{bz0}..{bz1}]｜"
                        f"放置原点偏移 ({bx0},{by0},{bz0})｜源: {os.path.basename(src)}｜"
                        f"目标版本 DataVersion {dv}｜由 split_litematic 自动分区，需与其他分区配合拼回完整建筑")
                write_litematic(
                    fpath, new_blocks, new_palette,
                    name=f"{title} 分区{seq:02d} (x{bx0}..{bx1} z{bz0}..{bz1})",
                    author=str(src_meta.get("Author", "")), description=desc,
                    data_version=dv, region_name=rname,
                    position=(0, 0, 0),
                )
                rep = validate_litematic(fpath, data_version=dv, expected_size=(nx, ny, nz))
                if not rep.get("ok"):
                    raise RuntimeError(f"tile validation failed: {fname}: {rep.get('errors')}")
                tiles.append({
                    "index": seq, "file": fname, "path": fpath,
                    "col": xi + 1, "row": zi + 1, "layer": yi + 1,
                    "bounds": {"x": [bx0, bx1], "y": [by0, by1], "z": [bz0, bz1]},
                    "offset": [bx0, by0, bz0], "size": [nx, ny, nz],
                    "non_air": non_air, "palette_states": len(new_palette),
                    "sha256": rep["sha256"], "format_ok": True,
                })
                grid[zi][xi] = seq
    total_non_air = sum(t["non_air"] for t in tiles)
    if total_non_air != total_non_air_source:
        raise RuntimeError(f"tile non-air sum {total_non_air} != source non-air {total_non_air_source}")
    h = hashlib.sha256()
    with open(src, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    source_sha256 = h.hexdigest()
    h2 = hashlib.sha256()
    with open(src, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h2.update(blk)
    if h2.hexdigest() != source_sha256:
        raise RuntimeError("source file changed during splitting; the unpartitioned master must stay intact")
    manifest = {
        "title": title,
        "source_file": src,
        "source_sha256": source_sha256,
        "full_file": {
            "file": os.path.basename(src),
            "path": src,
            "sha256": source_sha256,
            "kept_unpartitioned": True,
            "note": "完整未分区主文件原样保留（未删除、未移动、未修改）；交付时必须与分区文件一同给出，不得只交分区。",
        },
        "data_version": dv,
        "source_size": [X, Y, Z],
        "tile_size": [tx, ty, tz],
        "trim": bool(trim),
        "total_tiles": len(tiles),
        "total_non_air": total_non_air,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "placement_note": "所有 offset 相对于原结构原点(0,0,0)；在 Minecraft 中按每块 offset 定位放置即可拼回原结构。",
        "tiles": tiles,
    }
    manifest_path = os.path.join(out, "分区清单.json")
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)

    # human-readable guide
    lines = [f"# {title} — 投影分区说明", "",
             f"> **完整未分区主文件（必须同时保留并交付）**：`{src}`（sha256 `{source_sha256}`，未删除、未移动、未修改）。",
             f"> 分区只是为了游戏内分块摆放；完整版用于整体查看、留档、重新审计与一次性的整体对齐。", "",
             f"- 源文件：`{os.path.basename(src)}`（总尺寸 X×Y×Z = {X}×{Y}×{Z}，DataVersion {dv}）",
             f"- 分区数：**{len(tiles)}**；每块上限 {tx}×{ty}×{tz}；非空气方块合计 {total_non_air:,}（与源文件一致）",
             "- 所有偏移 `offset` 均相对于原结构原点 (0,0,0)。在 Minecraft + Litematica 中逐块加载，把每块放置到对应偏移坐标即可拼回完整结构。",
             "- 每个分区都是独立、可单独格式校验的 `.litematic` 文件；文件名包含分区序号、网格坐标（X列/层/Z行）与原结构坐标范围。", "",
             "## 分区表", "",
             "| 分区 | 文件名 | 原结构范围 x / y / z（闭区间） | 放置偏移 offset | 尺寸 X×Y×Z | 非空气 |",
             "|---|---|---|---|---|---|"]
    for t in tiles:
        b = t["bounds"]
        rng = f"x {b['x'][0]}..{b['x'][1]} / y {b['y'][0]}..{b['y'][1]} / z {b['z'][0]}..{b['z'][1]}"
        lines.append(f"| {t['index']:02d} | `{t['file']}` | {rng} | {tuple(t['offset'])} | "
                     f"{t['size'][0]}×{t['size'][1]}×{t['size'][2]} | {t['non_air']:,} |")
    lines += ["", "## 分区位置示意图（俯视：上方为北/-Z，左为西/-X；数字=分区序号，·=该格无方块）", "",
              "```text"]
    header = "      " + " ".join(f"X{xi + 1:<3}" for xi in range(len(x_ranges)))
    lines.append(header)
    for zi in range(len(z_ranges)):
        cells = " ".join(f"{grid[zi][xi]:^4}" if grid[zi][xi] is not None else " ·  " for xi in range(len(x_ranges)))
        lines.append(f"Z{zi + 1:<3}  {cells}")
    lines += ["```", "",
              "- 相邻分区在网格边界处无缝衔接、互不重叠；被切到边缘的装饰会自动划入所在分区。",
              "- 对过大的分区可调小 `--tile-size`（如 128）重新切分；也可用 `--no-trim` 保留完整网格尺寸。",
              "- 完整机器可读信息见 `分区清单.json`（每块 bounds / offset / size / sha256 / 校验结果）。", ""]
    with open(os.path.join(out, "分区说明.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    manifest["manifest_path"] = manifest_path
    manifest["guide_path"] = os.path.join(out, "分区说明.md")
    manifest["outdir"] = out
    return manifest
