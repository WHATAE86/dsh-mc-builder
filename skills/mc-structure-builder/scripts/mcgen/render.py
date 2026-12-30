"""Offline preview renderer (approximate sRGB colors, NOT an in-game screenshot)."""
from __future__ import annotations

import os

import numpy as np

from .grid import parse_state

try:  # Pillow is optional at import time; rendering needs it.
    from PIL import Image
except Exception:  # noqa: BLE001
    Image = None

# Approximate average sRGB colours for common blocks (base name without namespace).
HEX = {
    "white_concrete": "#ECEDEA", "calcite": "#D7DBD3", "smooth_quartz": "#F1E8DC",
    "white_wool": "#E7EBEB", "quartz_block": "#E8E3D9", "diorite": "#BFC0C1",
    "red_concrete": "#8E2121", "red_terracotta": "#9A4A36", "nether_wart_block": "#771017",
    "crimson_planks": "#713A4A", "mangrove_planks": "#7B4234", "brown_terracotta": "#6E4533",
    "gold_block": "#F9CF35", "raw_gold_block": "#D99B2F", "yellow_concrete": "#EFC63F",
    "yellow_terracotta": "#B98B49", "black_concrete": "#101216", "polished_blackstone": "#38313E",
    "deepslate_tiles": "#37373A", "dark_oak_planks": "#452C17", "spruce_planks": "#72512D",
    "oak_planks": "#B8935A", "oak_log": "#6B5332", "oak_leaves": "#4B7F2A",
    "glass": "#BFE1E8", "black_stained_glass": "#181A21", "brown_stained_glass": "#2B1C16",
    "shroomlight": "#F7A43A", "sea_lantern": "#A8DAD0", "glowstone": "#F5BC50",
    "stone_bricks": "#7B7B7B", "polished_andesite": "#858B8C", "stone": "#7E7E7E",
    "andesite": "#888888", "tuff": "#71736A", "granite": "#9D6B59", "red_sandstone": "#B56930",
    "terracotta": "#9C6348", "packed_mud": "#8F6E50", "moss_block": "#5D7F2D",
    "green_wool": "#4C7A1D", "cobbled_deepslate": "#4D4D50", "red_wool": "#A62B25",
    "yellow_wool": "#F3C441", "orange_wool": "#F17A21", "blue_wool": "#343B9B",
    "cyan_wool": "#159A9B", "purple_wool": "#7D2DA8", "lapis_block": "#1D4B9B",
    "cyan_concrete": "#158E99", "orange_terracotta": "#A45526", "bookshelf": "#8B6C49",
    "emerald_block": "#18D875", "diamond_block": "#5DE4E2", "water": "#2E80D0",
    "lava": "#E36B1F", "prismarine_bricks": "#5CA69C", "dark_prismarine": "#315C55",
    "light_blue_concrete": "#3EAADF", "white_terracotta": "#D4B8A9", "oxidized_copper": "#4DA491",
    "copper_block": "#C66A4A", "amethyst_block": "#8B63C8", "magenta_wool": "#C554BA",
    "pink_wool": "#F08CA8", "lime_wool": "#76C91A", "grass_block": "#6FA23E", "dirt": "#7C5B3E",
    "coarse_dirt": "#6E4F35", "gravel": "#8A8683", "cobblestone": "#7C7C7C", "sand": "#DFD3A2",
    "bricks": "#96503F", "deepslate_bricks": "#4A4A4D", "mud_bricks": "#8C6A52",
    "lantern": "#F7B45A", "cyan_terracotta": "#575B5B", "light_gray_concrete": "#ABADAC",
    "gray_concrete": "#36393D", "blue_concrete": "#2C3C8F", "green_concrete": "#4F6F2B",
    "brown_concrete": "#603C20", "pink_concrete": "#D5658E", "lime_concrete": "#5EA819",
    "magenta_concrete": "#A9309F", "purple_concrete": "#64209C", "orange_concrete": "#E06100",
    "yellow_concrete": "#EFC63F", "snow_block": "#F4F8FB", "ice": "#A5C9F0",
    "netherite_block": "#3D383B", "emerald_ore": "#7C8C7C", "deepslate": "#4B4B4F",
}
_DEFAULT_TOP = (0.80, 0.87, 0.96)
_DEFAULT_BOTTOM = (0.95, 0.94, 0.90)


def _base_name(state: str) -> str:
    return parse_state(state)[0].split(":", 1)[1]


def palette_colors(palette, extra: dict | None = None) -> np.ndarray:
    """(P, 3) float RGB table for a palette; unknown blocks render magenta."""
    table = dict(HEX)
    if extra:
        table.update({k.split(":", 1)[-1]: v for k, v in extra.items()})
    out = np.zeros((len(palette), 3), dtype=np.float32)
    for i, state in enumerate(palette):
        name = _base_name(state)
        if name == "air":
            continue
        h = table.get(name, "#ff00ff").lstrip("#")
        out[i] = np.array([int(h[j:j + 2], 16) for j in (0, 2, 4)], dtype=np.float32) / 255.0
    return out


def missing_colors(palette, extra: dict | None = None) -> list[str]:
    table = set(HEX) | ({k.split(":", 1)[-1] for k in extra} if extra else set())
    return sorted({_base_name(s) for s in palette if _base_name(s) != "air" and _base_name(s) not in table})


def _save(arr: np.ndarray, out, width: int | None, max_height: int) -> str:
    if Image is None:
        raise RuntimeError("Pillow is required for rendering: pip install pillow")
    img = (np.clip(arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    pil = Image.fromarray(img, mode="RGB")
    W, H = pil.size
    target_w = width if width else min(1800, max(480, W * 2))
    ratio = min(target_w / W, max_height / H) if max_height else target_w / W
    if ratio <= 0:
        ratio = 1.0
    pil = pil.resize((max(1, int(round(W * ratio))), max(1, int(round(H * ratio)))), Image.NEAREST)
    parent = os.path.dirname(os.path.abspath(out))
    if parent:
        os.makedirs(parent, exist_ok=True)
    pil.save(out)
    return out


def _compose(colors: np.ndarray, alpha: np.ndarray, bg_h: int, bg_w: int):
    t = np.linspace(0.0, 1.0, bg_h, dtype=np.float32)[:, None, None]
    top = np.array(_DEFAULT_TOP, dtype=np.float32)[None, None, :]
    bottom = np.array(_DEFAULT_BOTTOM, dtype=np.float32)[None, None, :]
    bg = top * (1.0 - t) + bottom * t
    bg = np.repeat(bg, bg_w, axis=1)
    a = alpha[:, :, None].astype(np.float32)
    return colors * a + bg * (1.0 - a)


def _shade(rgb: np.ndarray, depth_norm: np.ndarray, amount: float) -> np.ndarray:
    factor = 1.0 - amount * np.clip(depth_norm, 0.0, 1.0)
    return rgb * factor[:, :, None]


def render_elevation(grid, view: str, out, *, colors: dict | None = None, width: int | None = None,
                     max_height: int = 1600, depth_shade: float = 0.35) -> str:
    """view in {'front','back','left','right'}; returns the saved path."""
    rgb = palette_colors(grid.palette, colors)
    blocks = grid.blocks
    occ = blocks != 0
    if view == "front":
        idx = np.argmax(occ, axis=2)
        surf = rgb[blocks[np.arange(grid.Y)[:, None], np.arange(grid.X)[None, :], idx]]
        depth = idx / max(1, grid.Z - 1)
        img_rgb = _shade(surf, depth, depth_shade)
        alpha = occ.any(axis=2)[::-1, :]
        img_rgb = img_rgb[::-1, :, :]
    elif view == "back":
        rev = occ[:, :, ::-1]
        idx = grid.Z - 1 - np.argmax(rev, axis=2)
        surf = rgb[blocks[np.arange(grid.Y)[:, None], np.arange(grid.X)[None, :], idx]]
        depth = (grid.Z - 1 - idx) / max(1, grid.Z - 1)
        img_rgb = _shade(surf, depth, depth_shade)[::-1, ::-1, :]
        alpha = occ.any(axis=2)[::-1, ::-1]
    elif view in ("left", "right"):
        occ_x = occ.transpose(0, 2, 1)  # (Y, Z, X)
        if view == "left":
            idx = np.argmax(occ_x, axis=2)  # nearest x
            depth = idx / max(1, grid.X - 1)
            cols = np.arange(grid.Z)[None, :]
        else:
            idx = grid.X - 1 - np.argmax(occ_x[:, :, ::-1], axis=2)
            depth = (grid.X - 1 - idx) / max(1, grid.X - 1)
            cols = np.arange(grid.Z)[None, :]
        rows = np.arange(grid.Y)[:, None]
        surf = rgb[blocks[rows, idx, cols]]
        img_rgb = _shade(surf, depth, depth_shade)[::-1, :, :]
        alpha = occ_x.any(axis=2)[::-1, :]
        if view == "right":
            img_rgb = img_rgb[:, ::-1, :]
            alpha = alpha[:, ::-1]
    else:
        raise ValueError("view must be front/back/left/right")
    return _save(_compose(img_rgb, alpha, img_rgb.shape[0], img_rgb.shape[1]), out, width, max_height)


def render_top(grid, out, *, colors: dict | None = None, width: int | None = None,
               max_height: int = 1600, depth_shade: float = 0.35) -> str:
    rgb = palette_colors(grid.palette, colors)
    blocks = grid.blocks
    occ = blocks != 0
    occ_rev = occ[::-1]
    yidx = grid.Y - 1 - np.argmax(occ_rev, axis=0)  # (X, Z)
    xs = np.arange(grid.X)[:, None]
    zs = np.arange(grid.Z)[None, :]
    surf = rgb[blocks[yidx, xs, zs]]  # (X, Z)
    depth = (grid.Y - 1 - yidx) / max(1, grid.Y - 1)
    img_rgb = np.transpose(_shade(surf, depth, depth_shade), (1, 0, 2))
    alpha = np.transpose(occ.any(axis=0), (1, 0))
    return _save(_compose(img_rgb, alpha, img_rgb.shape[0], img_rgb.shape[1]), out, width, max_height)


def render_section(grid, out, *, axis: str = "z", index: int | None = None,
                   colors: dict | None = None, width: int | None = None,
                   max_height: int = 1600) -> str:
    """Vertical slice at z=index (axis 'z', looking along z) or x=index (axis 'x')."""
    rgb = palette_colors(grid.palette, colors)
    blocks = grid.blocks
    if axis == "z":
        zc = grid.Z // 2 if index is None else int(index)
        if not 0 <= zc < grid.Z:
            raise IndexError("section index out of range")
        sl = blocks[:, :, zc]  # (Y, X)
        alpha = sl != 0
        img_rgb = rgb[sl][::-1, :, :]
        alpha = alpha[::-1, :]
    elif axis == "x":
        xc = grid.X // 2 if index is None else int(index)
        if not 0 <= xc < grid.X:
            raise IndexError("section index out of range")
        sl = blocks[:, xc, :]  # (Y, Z)
        alpha = sl != 0
        img_rgb = rgb[sl][::-1, :, :]
        alpha = alpha[::-1, :]
    else:
        raise ValueError("axis must be 'z' or 'x'")
    return _save(_compose(img_rgb, alpha, img_rgb.shape[0], img_rgb.shape[1]), out, width, max_height)


def render_all(grid, outdir: str, prefix: str = "", *, colors: dict | None = None,
               section_z: int | None = None) -> dict:
    """Render front/right/top and a mid-z section into `outdir` with Chinese file names."""
    os.makedirs(outdir, exist_ok=True)
    zc = section_z if section_z is not None else grid.Z // 2
    p = lambda name: os.path.join(outdir, f"{prefix}{name}.png")
    out = {
        "front": render_elevation(grid, "front", p("正面立面"), colors=colors),
        "right": render_elevation(grid, "right", p("右侧立面"), colors=colors),
        "top": render_top(grid, p("俯视平面"), colors=colors),
        "section_z": render_section(grid, p(f"剖面_z{zc}"), axis="z", index=zc, colors=colors),
    }
    return out
