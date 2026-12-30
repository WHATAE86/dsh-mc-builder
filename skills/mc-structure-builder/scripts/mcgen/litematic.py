"""Litematica .litematic (format v7.1) writer, reader and independent validator."""
from __future__ import annotations

import gzip
import hashlib
import os
import time

import numpy as np

from . import nbt
from .grid import canonical_state, parse_state


def _palette_entry_payload(state: str) -> bytes:
    base, props = parse_state(state)
    if props:
        fields = [nbt.tag_string("Name", base)]
        fields.append(nbt.tag_compound("Properties", [nbt.tag_string(k, v) for k, v in props.items()]))
        return b"".join(fields) + b"\x00"
    return nbt.tag_string("Name", base) + b"\x00"


def _int3(name: str, xyz) -> bytes:
    return nbt.tag_compound(
        name, [nbt.tag_int("x", xyz[0]), nbt.tag_int("y", xyz[1]), nbt.tag_int("z", xyz[2])]
    )


def write_litematic(
    path,
    blocks,
    palette,
    *,
    name: str = "Untitled",
    author: str = "",
    description: str = "",
    data_version: int,
    version: int = 7,
    sub_version: int = 1,
    region_name: str = "main",
    position=(0, 0, 0),
    time_created_ms: int | None = None,
    gzip_level: int = 6,
    progress=None,
) -> dict:
    """Write a single-region .litematic.

    blocks: 3-D integer array of palette indices, shape (Y, X, Z) — y=0 is the bottom.
    palette: list of block states; palette[0] must be minecraft:air.
    """
    blocks = np.asarray(blocks)
    if blocks.ndim != 3:
        raise ValueError("blocks must be 3-D with shape (Y, X, Z)")
    if blocks.dtype.kind not in "ui":
        raise ValueError("blocks must have an unsigned integer dtype")
    Y, X, Z = (int(v) for v in blocks.shape)
    if X <= 0 or Y <= 0 or Z <= 0:
        raise ValueError("grid dimensions must be positive")
    palette = [canonical_state(s) for s in palette]
    P = len(palette)
    if P < 1:
        raise ValueError("palette must not be empty")
    if parse_state(palette[0])[0] != "minecraft:air":
        raise ValueError("palette[0] must be minecraft:air")
    if len(set(palette)) != P:
        raise ValueError("palette contains duplicate block states")
    if int(blocks.min()) < 0 or int(blocks.max()) >= P:
        raise ValueError("blocks contain palette indices out of range")

    bits = max(2, (P - 1).bit_length())
    n = X * Y * Z
    words_total = (n * bits + 63) // 64
    non_air = int(np.count_nonzero(blocks))
    now_ms = int(time.time() * 1000) if time_created_ms is None else int(time_created_ms)

    header = bytearray()
    header += b"\x0a" + nbt.utf("")  # root compound, empty name
    header += nbt.tag_int("MinecraftDataVersion", data_version)
    header += nbt.tag_int("Version", version)
    header += nbt.tag_int("SubVersion", sub_version)
    header += nbt.tag_compound(
        "Metadata",
        [
            nbt.tag_string("Name", name),
            nbt.tag_string("Author", author),
            nbt.tag_string("Description", description),
            nbt.tag_int("RegionCount", 1),
            nbt.tag_int("TotalVolume", n),
            nbt.tag_int("TotalBlocks", non_air),
            nbt.tag_long("TimeCreated", now_ms),
            nbt.tag_long("TimeModified", now_ms),
            _int3("EnclosingSize", (X, Y, Z)),
        ],
    )
    header += b"\x0a" + nbt.utf("Regions")
    header += b"\x0a" + nbt.utf(region_name)
    header += nbt.tag_list("BlockStatePalette", nbt.TAG_COMPOUND, [_palette_entry_payload(s) for s in palette])
    header += nbt.tag_long_array_header("BlockStates", words_total)

    tail = bytearray()
    tail += nbt.tag_list("TileEntities", 0, [])
    tail += nbt.tag_list("Entities", 0, [])
    tail += _int3("Position", position)
    tail += _int3("Size", (X, Y, Z))
    tail += b"\x00"  # end region compound
    tail += b"\x00"  # end Regions compound
    tail += b"\x00"  # end root compound

    # Flatten in Litematica order: index = x + z*X + y*X*Z  (x fastest, then z, then y).
    flat = np.ascontiguousarray(blocks.transpose(0, 2, 1)).reshape(-1)
    del blocks
    chunk_values = 1 << 20  # multiple of 64
    written_words = 0
    with gzip.GzipFile(filename=str(path), mode="wb", compresslevel=gzip_level, mtime=0) as zf:
        zf.write(header)
        for start in range(0, n, chunk_values):
            chunk = flat[start:start + chunk_values].astype(np.uint64, copy=False)
            rem = chunk.size % 64
            if rem:
                chunk = np.concatenate([chunk, np.zeros(64 - rem, dtype=np.uint64)])
            ub = np.empty((chunk.size, bits), dtype=np.uint8)
            for b in range(bits):
                ub[:, b] = ((chunk >> np.uint64(b)) & np.uint64(1)).astype(np.uint8)
            packed = np.packbits(ub.reshape(-1, 64), axis=1, bitorder="little")
            need = min(packed.shape[0], words_total - written_words)
            if need > 0:
                zf.write(packed[:need, ::-1].tobytes())
                written_words += need
            if progress is not None:
                progress(min(start + chunk_values, n), n)
        assert written_words == words_total, (written_words, words_total)
        zf.write(tail)

    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return {
        "file": os.path.abspath(path),
        "size_bytes": os.path.getsize(path),
        "size": (X, Y, Z),
        "total_volume": n,
        "total_blocks": non_air,
        "palette_states": P,
        "bits_per_entry": bits,
        "longs": words_total,
        "sha256": h.hexdigest(),
    }


def _palette_from_nbt(pal):
    """Return (canonical_states, error_list)."""
    states = []
    errors = []
    for i, entry in enumerate(pal):
        if not isinstance(entry, dict) or "Name" not in entry:
            errors.append(f"palette[{i}] is not a compound with Name")
            states.append("minecraft:air" if i == 0 else f"<invalid:{i}>")
            continue
        extra = set(entry) - {"Name", "Properties"}
        if extra:
            errors.append(f"palette[{i}] has unexpected keys {sorted(extra)}")
        props = entry.get("Properties", {})
        if not isinstance(props, dict):
            errors.append(f"palette[{i}].Properties is not a compound")
            props = {}
        parts = []
        for k, v in props.items():
            if not isinstance(k, str) or not isinstance(v, str):
                errors.append(f"palette[{i}].Properties contains non-string entries")
                continue
            parts.append(f"{k}={v}")
        state = entry["Name"] + (f"[{','.join(parts)}]" if parts else "")
        states.append(canonical_state(state))
    return states, errors


def _decode_region(arr, n: int, P: int, bits: int, dtype):
    w = np.asarray(arr, dtype=">u8").astype(np.uint64)
    weights = (np.uint64(1) << np.arange(bits, dtype=np.uint64)).astype(dtype)
    out = np.empty(n, dtype=dtype)
    counts = np.zeros(P, dtype=np.int64)
    chunk_words = 64 * bits * 1024
    pos = 0
    for start in range(0, len(w), chunk_words):
        c = np.ascontiguousarray(w[start:start + chunk_words])
        bitarr = np.unpackbits(c.view(np.uint8).reshape(-1, 8), axis=1, bitorder="little").reshape(-1)
        m = bitarr.size // bits
        if m == 0:
            break
        groups = bitarr[: m * bits].reshape(m, bits).astype(dtype)
        vals = (groups * weights).sum(axis=1).astype(dtype)
        take = min(m, n - pos)
        if take <= 0:
            break
        vals = vals[:take]
        out[pos:pos + take] = vals
        counts += np.bincount(vals.astype(np.int64), minlength=P)
        pos += take
    if pos != n:
        raise ValueError(f"decoded {pos} values, expected {n}")
    return out, counts


def read_litematic(path, decode: bool = True) -> dict:
    """Parse a .litematic; when decode=True also return each region's blocks (Y, X, Z)."""
    with gzip.open(path, "rb") as fh:
        raw = fh.read()
    reader = nbt.NBTReader(raw)
    root_name, root = reader.read_root()
    if reader.pos != len(raw):
        raise ValueError(f"trailing bytes after NBT root: {len(raw) - reader.pos}")
    if not isinstance(root, dict):
        raise ValueError("root is not a compound")
    for key in ("MinecraftDataVersion", "Version", "SubVersion", "Metadata", "Regions"):
        if key not in root:
            raise ValueError(f"root is missing {key}")
    meta = root["Metadata"]
    regions = {}
    for rname, reg in root["Regions"].items():
        if not isinstance(reg, dict):
            raise ValueError(f"region {rname!r} is not a compound")
        for key in ("BlockStatePalette", "BlockStates", "Position", "Size"):
            if key not in reg:
                raise ValueError(f"region {rname!r} is missing {key}")
        states, errs = _palette_from_nbt(reg["BlockStatePalette"])
        if errs:
            raise ValueError("; ".join(errs))
        pos = reg["Position"]
        size = reg["Size"]
        sx, sy, sz = int(size["x"]), int(size["y"]), int(size["z"])
        if sx <= 0 or sy <= 0 or sz <= 0:
            raise ValueError(f"region {rname!r} has non-positive size {(sx, sy, sz)}")
        arr = reg["BlockStates"]
        n = sx * sy * sz
        P = len(states)
        bits = max(2, (P - 1).bit_length())
        expected_words = (n * bits + 63) // 64
        if len(arr) != expected_words:
            raise ValueError(
                f"region {rname!r}: BlockStates has {len(arr)} longs, expected {expected_words} "
                f"(volume {n}, palette {P}, bits {bits})"
            )
        info = {
            "position": (int(pos["x"]), int(pos["y"]), int(pos["z"])),
            "size": (sx, sy, sz),
            "palette": states,
            "palette_entries": reg["BlockStatePalette"],
            "bits_per_entry": bits,
            "longs": int(len(arr)),
            "tile_entities": reg.get("TileEntities", []),
            "entities": reg.get("Entities", []),
        }
        if decode:
            dtype = np.uint16 if P <= 65536 else np.uint32
            vals, counts = _decode_region(arr, n, P, bits, dtype)
            if P > 0 and int(vals.max()) >= P:
                raise ValueError(f"region {rname!r}: decoded palette index {int(vals.max())} >= {P}")
            blocks3d = np.ascontiguousarray(vals.reshape(sy, sz, sx).transpose(0, 2, 1))
            info["blocks"] = blocks3d
            info["counts"] = counts
        regions[rname] = info
    return {
        "file": os.path.abspath(path),
        "root_name": root_name,
        "data_version": root["MinecraftDataVersion"],
        "version": root["Version"],
        "sub_version": root["SubVersion"],
        "metadata": meta,
        "regions": regions,
    }


def _enclosing_size(regions):
    minv = [None, None, None]
    maxv = [None, None, None]
    for info in regions.values():
        p = info["position"]
        s = info["size"]
        for i in range(3):
            lo = p[i]
            hi = p[i] + s[i]
            minv[i] = lo if minv[i] is None else min(minv[i], lo)
            maxv[i] = hi if maxv[i] is None else max(maxv[i], hi)
    if minv[0] is None:
        return (0, 0, 0)
    return tuple(maxv[i] - minv[i] for i in range(3))


def validate_litematic(path, *, data_version: int | None = None, expected_size=None) -> dict:
    """Independently re-read and validate a .litematic file. Returns a report dict."""
    errors: list[str] = []
    warnings: list[str] = []
    result = {"file": os.path.abspath(path), "ok": False, "errors": errors, "warnings": warnings}
    try:
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for blk in iter(lambda: fh.read(1 << 20), b""):
                h.update(blk)
        result["sha256"] = h.hexdigest()
        parsed = read_litematic(path, decode=True)
    except Exception as exc:  # noqa: BLE001 - report everything as a finding
        errors.append(f"parse failed: {type(exc).__name__}: {exc}")
        return result

    meta = parsed["metadata"]
    regions = parsed["regions"]
    if parsed["version"] != 7 or parsed["sub_version"] != 1:
        errors.append(f"expected Version=7 SubVersion=1, got {parsed['version']}.{parsed['sub_version']}")
    if data_version is not None and parsed["data_version"] != data_version:
        errors.append(f"MinecraftDataVersion {parsed['data_version']} != expected {data_version}")
    if not regions:
        errors.append("no regions")

    for key in ("Name", "Author", "Description", "RegionCount", "TotalVolume", "TotalBlocks",
                "TimeCreated", "TimeModified", "EnclosingSize"):
        if key not in meta:
            errors.append(f"Metadata missing {key}")
    size_meta = meta.get("EnclosingSize", {})
    if set(size_meta) != {"x", "y", "z"}:
        errors.append("Metadata.EnclosingSize must have x,y,z")
    else:
        enc = (size_meta["x"], size_meta["y"], size_meta["z"])
        calc = _enclosing_size(regions)
        if enc != calc:
            errors.append(f"EnclosingSize {enc} != computed {calc}")
        result["enclosing_size"] = enc
        if expected_size is not None and enc != tuple(expected_size):
            errors.append(f"EnclosingSize {enc} != expected {tuple(expected_size)}")
    if meta.get("RegionCount") != len(regions):
        errors.append(f"RegionCount {meta.get('RegionCount')} != {len(regions)}")
    total_volume = sum(int(np.prod(r["size"])) for r in regions.values())
    if meta.get("TotalVolume") != total_volume:
        errors.append(f"TotalVolume {meta.get('TotalVolume')} != {total_volume}")
    decoded_non_air = sum(int(r["counts"][1:].sum()) for r in regions.values())
    if meta.get("TotalBlocks") != decoded_non_air:
        errors.append(f"TotalBlocks {meta.get('TotalBlocks')} != decoded non-air {decoded_non_air}")

    for rname, r in regions.items():
        pal = r["palette"]
        if parse_state(pal[0])[0] != "minecraft:air":
            warnings.append(f"region {rname!r}: palette[0] is {pal[0]!r}, convention is minecraft:air")
        if len(set(pal)) != len(pal):
            errors.append(f"region {rname!r}: duplicate block states in palette")
        if r["counts"].sum() != int(np.prod(r["size"])):
            errors.append(f"region {rname!r}: decoded count sum != volume")

    result["summary"] = {
        "data_version": parsed["data_version"],
        "version": parsed["version"],
        "sub_version": parsed["sub_version"],
        "region_count": len(regions),
        "total_volume": total_volume,
        "total_blocks_metadata": meta.get("TotalBlocks"),
        "total_blocks_decoded": decoded_non_air,
        "metadata": {k: meta.get(k) for k in ("Name", "Author", "Description", "TimeCreated", "TimeModified")},
        "regions": {
            rname: {
                "position": r["position"],
                "size": r["size"],
                "palette_states": len(r["palette"]),
                "bits_per_entry": r["bits_per_entry"],
                "longs": r["longs"],
                "non_air": int(r["counts"][1:].sum()),
                "counts_by_state": {pal: int(c) for pal, c in zip(r["palette"], r["counts"]) if c},
            }
            for rname, r in regions.items()
        },
    }
    result["ok"] = not errors
    return result
