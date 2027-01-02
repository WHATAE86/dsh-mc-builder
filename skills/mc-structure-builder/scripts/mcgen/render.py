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


def _extend_hex() -> None:
    """Approximate colours for the wider block vocabulary (shapes, fluids, plants, lights)."""
    setdefault = HEX.setdefault
    HEX.update(allium="#b48ade", azure_bluet="#e4e8db", flowering_azalea_leaves="#748d46",azalea_leaves="#598341",
               honeycomb_block="#edac35", polished_diorite="#c4c5c4", potted_crimson_fungus="#a24249",
               potted_fern="#5b823e", white_candle="#fadf9e")
    # 16 dye colours shared by concrete / wool / terracotta / stained glass / carpet / glazed terracotta
    dye = {
        "white": "#E9ECEC", "orange": "#F07613", "magenta": "#BD44B3", "light_blue": "#3AAFD9",
        "yellow": "#F8C627", "lime": "#70B919", "pink": "#ED8DAC", "gray": "#3E4447",
        "light_gray": "#8E8E86", "cyan": "#158991", "purple": "#792AAC", "blue": "#35399D",
        "brown": "#724728", "green": "#546D1B", "red": "#A12722", "black": "#141519",
    }
    for name, hx in dye.items():
        setdefault(f"{name}_concrete", hx)
        setdefault(f"{name}_wool", hx)
        setdefault(f"{name}_stained_glass", hx)
        setdefault(f"{name}_carpet", hx)
        setdefault(f"{name}_terracotta", hx)
        setdefault(f"{name}_glazed_terracotta", hx)
        setdefault(f"{name}_bed", hx)
    # extra families not in the base table
    extra = {
        "terracotta": "#9C6348", "glass_pane": "#BFE1E8", "tinted_glass": "#2B2B2B",
        "iron_bars": "#8A8A8A", "chain": "#6B6E73", "lantern": "#F7B45A", "soul_lantern": "#7BD5D8",
        "campfire": "#E07B2A", "soul_campfire": "#57C9D0", "candle": "#E8D8A8", "torch": "#F7C644",
        "copper_bulb": "#F5B85B", "redstone_lamp": "#D89E4A", "glow_lichen": "#7DA98A",
        "moss_carpet": "#5D7F2D", "vine": "#3E6B24", "sugar_cane": "#7FB35C", "bamboo": "#86A83A",
        "cactus": "#4E7F2C", "short_grass": "#5D8F3A", "fern": "#5A8040",
        "poppy": "#D0382F", "oxeye_daisy": "#E8E5D8", "cornflower": "#4A6FD0", "lily_of_the_valley": "#E4EAE2",
        "pink_tulip": "#E78FB8", "white_tulip": "#E6E6E1", "red_tulip": "#C8372F", "orange_tulip": "#E27A2F",
        "sunflower": "#F1C531", "lilac": "#C38CC9", "rose_bush": "#B3303A", "peony": "#E7A3C4",
        "mud": "#4A3A2B", "mud_bricks": "#8C6A52", "clay": "#9EA4B0", "powder_snow": "#F4F8FB",
        "sculk": "#0D2B2B", "soul_sand": "#514135", "soul_soil": "#4C3B32", "magma_block": "#D4601E",
        "basalt": "#4C4C52", "smooth_basalt": "#48484E", "polished_basalt": "#585765", "blackstone": "#2C2830",
        "oxidized_cut_copper":"#489486", "exposed_cut_copper":"#A16A54", "cut_copper":"#B86D4D",
        "polished_blackstone": "#38313E", "polished_blackstone_bricks": "#33303A",
        "quartz": "#EBE6DE", "quartz_bricks": "#E9E3DA", "quartz_pillar": "#E8E1D7", "chiseled_quartz_block": "#E8E1D7",
        "purpur_block": "#A97BA9", "purpur_pillar": "#A97BA9", "end_stone": "#DDE1A2",
        "end_stone_bricks": "#DCE0A0", "nether_bricks": "#2F171A", "red_nether_bricks": "#480808",
        "prismarine": "#63A695", "dark_prismarine": "#315C55", "prismarine_bricks": "#5CA69C",
        "smooth_stone": "#9A9A9A", "cracked_stone_bricks": "#747474", "chiseled_stone_bricks": "#777777",
        "mossy_stone_bricks": "#6B7A5A", "mossy_cobblestone": "#6A7C5B", "polished_deepslate": "#45454A",
        "cracked_deepslate_bricks": "#48484B", "cracked_deepslate_tiles": "#3A3A3D",
        "chiseled_deepslate": "#3D3D40", "deepslate_tile": "#37373A",
        "smooth_sandstone": "#E3D6A8", "cut_sandstone": "#DCD0A3", "chiseled_sandstone": "#D5C999",
        "smooth_red_sandstone": "#A5582E", "cut_red_sandstone": "#A8572D", "chiseled_red_sandstone": "#9E522B",
        "exposed_copper": "#A26B52", "weathered_copper": "#6C9C82", "oxidized_copper": "#4DA491",
        "waxed_copper_block": "#C66A4A", "waxed_exposed_copper": "#A26B52", "waxed_weathered_copper": "#6C9C82",
        "waxed_oxidized_copper": "#4DA491", "raw_copper_block": "#9A6B4F", "raw_iron_block": "#A88E7C",
        "shroomlight": "#F7A43A", "glowstone": "#F5BC50", "sea_lantern": "#A8DAD0",
        "ochre_froglight": "#F7EBB2", "verdant_froglight": "#D5E8B4", "pearlescent_froglight": "#F0DDEB",
        "obsidian": "#14101E", "crying_obsidian": "#2A1555", "amethyst_block": "#8B63C8",
        "tuff": "#71736A", "polished_tuff": "#787A72", "tuff_bricks": "#6E7069", "chiseled_tuff": "#6B6D66",
        "dripstone_block": "#866B5C", "granite": "#9D6B59", "diorite": "#CBCBCB", "calcite": "#D7DBD3",
        "packed_mud": "#8F6E50", "coarse_dirt": "#6E4F35", "rooted_dirt": "#8C6B4D", "podzol": "#5D4319",
        "mycelium": "#6F6265", "gravel": "#8A8683", "clay_ball": "#9EA4B0", "snow": "#F2F6FA",
        "ice": "#A5C9F0", "packed_ice": "#A9C2ED", "blue_ice": "#74A4F0",
        "amethyst_cluster": "#A57BD8", "bookshelf": "#8B6C49", "chiseled_bookshelf": "#8B6C49",
        "crafting_table": "#7B5836", "furnace": "#6E6E6E", "chest": "#9C7A36", "barrel": "#8A6A3E",
        "item_frame": "#B08855", "glow_item_frame": "#D8C07A", "flower_pot": "#8A4B36", "decorated_pot": "#9C6C52",
        "red_banner": "#A12722", "white_banner": "#E9ECEC", "blue_banner": "#35399D", "gold_banner": "#F8C627",
        "rail": "#8C7A5B", "powered_rail": "#C9A03A", "detector_rail": "#8C7A5B", "activator_rail": "#8C7A5B",
        "redstone_wire": "#9C1B14", "lever": "#8A7B6A", "ladder": "#8B6B3F",
        "anvil": "#4A4A4E", "chipped_anvil": "#4A4A4E", "damaged_anvil": "#4A4A4E",
        "lightning_rod": "#C97B4A", "end_rod": "#E8D8C0", "bell": "#D9B45A",
        "brewing_stand": "#B58A4A", "cauldron": "#4A4A4E", "grindstone": "#8A8A8A",
        "stonecutter": "#9A9A9A", "smithing_table": "#4A3A32", "cartography_table": "#5A4630",
        "fletching_table": "#B99763", "loom": "#B99763", "composter": "#8B6B3F",
        "beehive": "#B58A4A", "bee_nest": "#C9A34A", "note_block": "#5B3E2B", "jukebox": "#5B3E2B",
        "lectern": "#9C7A46", "enchanting_table": "#3A2F4A", "respawn_anchor": "#5A3A8A",
        "beacon": "#7BD5E8", "conduit": "#8AD5D0", "target": "#E8D8C0", "daylight_detector": "#B99763",
        "dragon_egg": "#1A0F1E", "turtle_egg": "#D8E8C0", "sniffer_egg": "#C9A0A0",
        "player_head": "#B08855", "skeleton_skull": "#D8D8D0", "wither_skeleton_skull": "#3A3A3A",
        "zombie_head": "#5A8A4A", "creeper_head": "#5AA04A", "dragon_head": "#2A2A3A", "piglin_head": "#D8A090",
        "soul_torch": "#6BC9D0", "redstone_torch": "#D04A3A", "lantern_hanging": "#F7B45A",
    }
    for name, hx in extra.items():
        setdefault(name, hx)
    # wood families: planks / log / stripped log / leaves
    woods = {
        "oak": ("#B8935A", "#6B5332", "#4B7F2A"), "spruce": ("#72512D", "#3B2A1A", "#2E5B2E"),
        "birch": ("#D7C185", "#D7D2C4", "#5F8F3A"), "jungle": ("#A87F52", "#55411D", "#4C8A23"),
        "acacia": ("#AD5D32", "#6A3D21", "#6C8F2E"), "dark_oak": ("#452C17", "#311E10", "#2E6B2A"),
        "mangrove": ("#7B4234", "#5A3525", "#4E8C2D"), "cherry": ("#E5B7B7", "#3A2A2B", "#F1A7C4"),
        "pale_oak": ("#E4E0D8", "#6B6358", "#8FA37A"), "bamboo": ("#D9C46B", "#7E9C3D", "#6FA33A"),
        "crimson": ("#713A4A", "#5C2A3A", "#8A2F4E"), "warped": ("#2A6B66", "#1C4E4E", "#3A9C8C"),
    }
    for wood, (planks, log, leaves) in woods.items():
        setdefault(f"{wood}_planks", planks)
        setdefault(f"{wood}_log", log)
        setdefault(f"{wood}_wood", log)
        setdefault(f"stripped_{wood}_log", planks)
        setdefault(f"stripped_{wood}_wood", planks)
        setdefault(f"{wood}_leaves", leaves)
        setdefault(f"{wood}_mosaic", planks)
    # stone-family shapes resolve to their parent material via _lookup()
    for stem, base in {
        "stone": "stone", "cobblestone": "cobblestone", "mossy_cobblestone": "mossy_cobblestone",
        "stone_brick": "stone_bricks", "mossy_stone_brick": "mossy_stone_bricks",
        "granite": "granite", "polished_granite": "polished_granite", "diorite": "diorite",
        "polished_diorite": "polished_diorite", "andesite": "andesite", "polished_andesite": "polished_andesite",
        "cobbled_deepslate": "cobbled_deepslate", "polished_deepslate": "polished_deepslate",
        "deepslate_brick": "deepslate_bricks", "deepslate_tile": "deepslate_tiles",
        "tuff": "tuff", "polished_tuff": "polished_tuff", "tuff_brick": "tuff_bricks",
        "mud_brick": "mud_bricks", "brick": "bricks", "sandstone": "sandstone", "smooth_sandstone": "smooth_sandstone",
        "red_sandstone": "red_sandstone", "smooth_red_sandstone": "smooth_red_sandstone",
        "prismarine": "prismarine", "prismarine_brick": "prismarine_bricks", "dark_prismarine": "dark_prismarine",
        "nether_brick": "nether_bricks", "red_nether_brick": "red_nether_bricks", "end_stone_brick": "end_stone_bricks",
        "purpur": "purpur_block", "quartz": "quartz_block", "smooth_quartz": "smooth_quartz",
        "blackstone": "blackstone", "polished_blackstone": "polished_blackstone",
        "polished_blackstone_brick": "polished_blackstone_bricks", "cut_copper": "copper_block",
        "exposed_cut_copper": "exposed_copper", "weathered_cut_copper": "weathered_copper",
        "oxidized_cut_copper": "oxidized_copper", "waxed_copper": "copper_block",
        "waxed_exposed_copper": "exposed_copper", "waxed_weathered_copper": "weathered_copper",
        "waxed_oxidized_copper": "oxidized_copper", "resin_brick": "resin_block",
    }.items():
        for suffix in ("_stairs", "_slab", "_wall"):
            setdefault(stem + suffix, HEX.get(base, "#999999"))
        setdefault(stem + "_slab", HEX.get(base, "#999999"))
    # shape/utility blocks resolve to the material they are made of
    for wood in woods:
        planks = HEX[f"{wood}_planks"]
        for suffix in ("_stairs", "_fence", "_fence_gate", "_door", "_trapdoor", "_button",
                       "_pressure_plate", "_sign", "_wall_sign", "_hanging_sign", "_wall_hanging_sign"):
            setdefault(wood + suffix, planks)


_extend_hex()

_SHAPE_SUFFIXES = (
    "_stairs", "_wall", "_fence_gate", "_fence", "_gate", "_door", "_trapdoor", "_button",
    "_pressure_plate", "_wall_hanging_sign", "_hanging_sign", "_wall_sign", "_sign", "_pane",
    "_bars", "_slab", "_carpet", "_banner",
)


def _lookup_color(name: str, table: dict) -> str | None:
    """Find an approximate colour for `name`, falling back from shapes to base materials."""
    if name in table:
        return table[name]
    candidates = []
    for suffix in _SHAPE_SUFFIXES:
        if name.endswith(suffix):
            stem = name[: -len(suffix)]
            candidates.extend([stem, stem + "s", stem + "_planks", stem + "_block", stem + "s_planks"])
    if name.endswith("_bricks"):
        candidates.append(name[:-1])
    if name.endswith("_planks"):
        candidates.append(name[: -len("_planks")] + "_planks")
    if name.startswith("stripped_"):
        candidates.append(name[len("stripped_"):])
    for cand in candidates:
        if cand in table:
            return table[cand]
    return None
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
        h = (_lookup_color(name, table) or "#ff00ff").lstrip("#")
        out[i] = np.array([int(h[j:j + 2], 16) for j in (0, 2, 4)], dtype=np.float32) / 255.0
    return out


def missing_colors(palette, extra: dict | None = None) -> list[str]:
    table = dict(HEX)
    if extra:
        table.update({k.split(":", 1)[-1]: v for k, v in extra.items()})
    return sorted({_base_name(s) for s in palette
                   if _base_name(s) != "air" and _lookup_color(_base_name(s), table) is None})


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


def contact_sheet(paths, out, *, width=960):
    """Fit ordered previews into two compact rows; never crop or enlarge a source."""
    if Image is None:
        raise RuntimeError("Pillow is required for rendering: pip install pillow")
    paths = list(paths)
    if not 4 <= len(paths) <= 8:
        raise ValueError("expected 4 to 8 previews")
    if os.path.exists(out) and any(os.path.samefile(p, out) for p in paths):
        raise ValueError("output must not overwrite a source preview")
    gap = max(1, width // 120)
    cols = (len(paths) + 1) // 2
    if width < cols + gap * (cols + 1):
        raise ValueError("width too small for previews")
    rows = []
    for group in (paths[:cols], paths[cols:]):
        cell = (width - gap * (len(group) + 1)) // len(group)
        tiles = []
        for path in group:
            with Image.open(path) as src:
                src.thumbnail((cell, cell), Image.LANCZOS)
                tiles.append(src.convert("RGBA"))
        h = max(tile.height for tile in tiles)
        row = Image.new("RGB", (width, h), "#202831")
        for i, tile in enumerate(tiles):
            x = gap + i * (cell + gap) + (cell - tile.width) // 2
            row.paste(tile, (x, (h - tile.height) // 2), tile)
        rows.append(row)
    sheet = Image.new("RGB", (width, sum(r.height for r in rows) + gap * 3), "#202831")
    sheet.paste(rows[0], (0, gap))
    sheet.paste(rows[1], (0, rows[0].height + 2 * gap))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    sheet.save(out, format="PNG")
    return out


def _boxes(state):
    """Local xyz bounds for non-cubes. A stair's facing points uphill."""
    base, props = parse_state(state)
    name = base.split(":", 1)[-1]
    compass = ("north", "east", "south", "west")
    facing = props.get("facing", "north")
    direction = compass.index(facing) if facing in compass else 0

    def side(d, thickness, low=0, high=1):
        lo, hi = [0, low, 0], [1, high, 1]
        axis = 0 if d % 2 else 2
        if d % 4 in (1, 2):
            lo[axis] = 1 - thickness
        else:
            hi[axis] = thickness
        return lo, hi

    if name.endswith("_stairs"):
        top = props.get("half") == "top"
        y = 0.5 if top else 0
        step = side(direction, 0.5, 0.5 - y, 1 - y)
        boxes = [([0, y, 0], [1, y + 0.5, 1]), step]
        shape = props.get("shape", "straight")
        if shape != "straight":
            turn = side(direction + (1 if shape.endswith("right") else -1), 0.5, 0.5 - y, 1 - y)
            if shape.startswith("inner"):
                boxes.append(turn)
            elif shape.startswith("outer"):
                boxes[-1] = np.maximum(step[0], turn[0]), np.minimum(step[1], turn[1])
        return boxes
    if name.endswith("_slab") and props.get("type") != "double":
        y = 0.5 if props.get("type") == "top" else 0
        return [([0, y, 0], [1, y + 0.5, 1])]
    if name.endswith(("_door", "_trapdoor")):
        opened = props.get("open") == "true"
        if name.endswith("_trapdoor") and not opened:
            y = 13/16 if props.get("half") == "top" else 0
            return [([0, y, 0], [1, y + 3/16, 1])]
        if opened and name.endswith("_door"):
            return [side(direction + (1 if props.get("hinge") == "right" else -1), 3/16)]
        return [side(direction + 2, 3/16)]
    if name.endswith(("_carpet", "_pressure_plate")):
        return [([0, 0, 0], [1, 1/16, 1])]
    if name in ("lantern", "soul_lantern"):
        y = 6/16 if props.get("hanging") == "true" else 0
        return [([5/16, y, 5/16], [11/16, y + 10/16, 11/16])]
    if name.endswith('_fence'):
        rails = [([.375,0,.375],[.625,1,.625])]
        for i,d in enumerate(compass):
            if props.get(d) == 'true':
                for y in (.375,.75):
                    lo,hi = side(i,.5,y,y+.1875)
                    lo[i%2*2],hi[i%2*2] = .4375,.5625
                    rails.append((lo,hi))
        return rails
    if name == 'candle' or name.endswith('_candle'):
        return [([.39,0,.39],[.61,.46,.61])]
    if name.startswith('potted_') or name == 'flower_pot':
        return [([.29,0,.29],[.71,.4,.71])]
    if name.endswith("_pane") or name == "iron_bars":
        lo, hi = [7/16, 0, 7/16], [9/16, 1, 9/16]
        links = [props.get(d) == "true" for d in compass]
        return [([0 if links[3] else lo[0], 0, lo[2]], [1 if links[1] else hi[0], 1, hi[2]]),
                ([lo[0], 0, 0 if links[0] else lo[2]], [hi[0], 1, 1 if links[2] else hi[2]])]
    return []  # fast path for full blocks


def _trace(blocks, rgb, opacity, shapes, eye, rays, max_dist, sky):
    """Clip rays to the grid, traverse cells by DDA, composite each hit once."""
    size = np.array((blocks.shape[1], blocks.shape[0], blocks.shape[2]))
    inv = 1.0 / np.where(rays == 0, 1e-30, rays)
    a, b = -eye * inv, (size - eye) * inv
    near = np.minimum(a, b)
    start = np.maximum(near.max(axis=1), 0.05)
    end = np.minimum(np.maximum(a, b).min(axis=1), max_dist)
    active = np.flatnonzero(start < end)
    face = near.argmax(axis=1)[active]
    cell = np.floor(eye + rays[active] * (start[active, None] + 1e-9)).astype(np.int32)
    cell = np.clip(cell, 0, size - 1)
    delta = np.where(inv > 0, 1, -1).astype(np.int32)
    remain = np.ones(len(rays))
    result = np.zeros_like(sky)
    # Recompute crossings from integer coordinates to avoid drift along parallel edges.
    while active.size:
        ids = blocks[cell[:, 1], cell[:, 0], cell[:, 2]]
        occupied = np.flatnonzero(ids)
        if occupied.size:
            partial = occupied[shapes[ids[occupied]].astype(bool)]
            for state in np.unique(ids[partial]):
                k = partial[ids[partial] == state]
                idx = active[k]
                origin = eye - cell[k]
                best = np.full(len(k), np.inf)
                for lo, hi in shapes[state]:
                    a, b = (lo - origin) * inv[idx], (hi - origin) * inv[idx]
                    entry = np.minimum(a, b)
                    t = np.maximum(entry.max(axis=1), 0.05)
                    hit = (t < best) & (t < end[idx]) & (t < np.maximum(a, b).min(axis=1))
                    best[hit] = t[hit]
                    face[k[hit]] = entry[hit].argmax(axis=1)
                ids[k[np.isinf(best)]] = 0
            k = occupied[ids[occupied] != 0]
            idx, material, axis = active[k], ids[k], face[k]
            shade = np.where(axis == 1, np.where(rays[idx, 1] < 0, 1.0, 0.62),
                             np.where(axis == 0, 0.78, 0.89))
            weight = remain[idx] * opacity[material]
            result[idx] += rgb[material] * (weight * shade)[:, None]
            remain[idx] -= weight
        sign = delta[active]
        cross = (cell + (sign > 0) - eye) * inv[active]
        exit_t = cross.min(axis=1)
        keep = np.flatnonzero((remain[active] > 0.02) & (exit_t < end[active]))
        face = cross[keep].argmin(axis=1)
        cell = cell[keep] + sign[keep] * (cross[keep] == exit_t[keep, None])
        active = active[keep]
    return result + sky * remain[:, None]


def render_perspective(grid, out, *, eye, target, fov: float = 70.0, width: int = 720,
                       height: int = 460, colors: dict | None = None, max_dist: float = 70.0,
                       step: float = 0.18) -> str:
    """First-person preview by exact voxel traversal (step retained for compatibility).

    eye / target are world coordinates in block units: block (x,y,z) spans
    [x,x+1) x [y,y+1) x [z,z+1); e.g. eye=(16.5, 6.5, 2.5) stands on the ground
    (feet at y=5) at x=16.5,z=2.5 looking at target=(16.5, 6.5, 16.5).
    Helps authors spot blocked staircases, awkward doors, dark corners and empty
    halls that flat elevations/sections cannot show. Glass/water are semi-transparent.
    This is an offline approximate render, NOT an in-game screenshot.
    """
    import math
    rgb = palette_colors(grid.palette, colors)
    blocks = grid.blocks
    if width <= 0 or height <= 0 or not 0 < fov < 180 or step <= 0:
        raise ValueError("positive dimensions and step, and 0 < fov < 180 required")
    eye = np.asarray(eye, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    fwd = target - eye
    n = np.linalg.norm(fwd)
    if n < 1e-9:
        raise ValueError("eye and target must differ")
    fwd = fwd / n
    up = np.array([0.0, 1.0, 0.0])
    right = np.cross(up, fwd)
    rn = np.linalg.norm(right)
    if rn < 1e-9:  # looking straight up/down
        right = np.array([1.0, 0.0, 0.0])
    else:
        right = right / rn
    up2 = np.cross(fwd, right)
    aspect = width / float(height)
    th = math.tan(math.radians(fov) / 2.0)
    # sky gradient background
    tgrad = np.linspace(0.0, 1.0, height, dtype=np.float64)[:, None]
    top = np.array([0.55, 0.72, 0.95])
    bottom = np.array([0.93, 0.94, 0.96])
    bg = top[None, :] * (1 - tgrad) + bottom[None, :] * tgrad
    # per-palette transparency
    shapes = np.empty(len(grid.palette), dtype=object)
    alpha_pal = np.ones(len(grid.palette), dtype=np.float64)
    for i, st in enumerate(grid.palette):
        shapes[i] = _boxes(st)
        nm = _base_name(st)
        if nm in ("air", "cave_air", "void_air"):
            alpha_pal[i] = 0.0
        elif nm in ("glass", "glass_pane") or nm.endswith("_stained_glass") or nm.endswith("_stained_glass_pane"):
            alpha_pal[i] = 0.45
        elif nm == "tinted_glass":
            alpha_pal[i] = 0.8
        elif nm in ("water", "bubble_column"):
            alpha_pal[i] = 0.5
        elif nm in ("ice", "packed_ice"):
            alpha_pal[i] = 0.65
        elif nm in ("lantern", "torch", "wall_torch", "sea_lantern", "glowstone", "shroomlight"):
            alpha_pal[i] = 0.9

    def sample(indices, dx=0, dy=0):
        row, col = np.divmod(indices, width)
        u = ((col + 0.5 + dx) * (2 / width) - 1) * aspect * th
        v = (1 - (row + 0.5 + dy) * (2 / height)) * th
        rays = fwd + right * u[:, None] + up2 * v[:, None]
        rays /= np.linalg.norm(rays, axis=1, keepdims=True)
        return _trace(blocks, rgb, alpha_pal, shapes, eye, rays, max_dist, bg[row])

    # Bound temporary ray storage, then supersample only visible discontinuities.
    batch = 32768
    img = np.empty((width * height, 3), dtype=np.float32)
    for i in range(0, len(img), batch):
        img[i:i + batch] = sample(np.arange(i, min(i + batch, len(img))))
    view = img.reshape(height, width, 3)
    edge = np.zeros((height, width), dtype=bool)
    for axis in (0, 1):
        jump = np.abs(np.diff(view, axis=axis)).max(axis=2) > 0.04
        edge.swapaxes(0, axis)[:-1] |= jump.swapaxes(0, axis)
        edge.swapaxes(0, axis)[1:] |= jump.swapaxes(0, axis)
    pixels = np.flatnonzero(edge)
    for i in range(0, len(pixels), batch):
        p = pixels[i:i + batch]
        img[p] = sum(sample(p, dx, dy) for dx in (-0.25, 0.25) for dy in (-0.25, 0.25)) / 4
    return _save(view, out, width, height)
