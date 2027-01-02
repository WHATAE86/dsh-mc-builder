"""Deterministic generator for the original meridian component library.

Run with Python 3.10+ and numpy/Pillow on sys.path (mcgen importable).
All paths are resolved under the workspace root (no paths outside it).
Writes only inert JSON data and PNG previews into mc-building-library/;
the contact sheet is written to mc-builder/tools/. Never touches Git.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "mc-building-library"
TOOLS = Path(__file__).resolve().parent
SCRIPTS = TOOLS.parent / "skills" / "mc-structure-builder" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from mcgen import Grid, components as C  # noqa: E402

LIBRARY = {"schema": 1, "id": "meridian", "name": "子午建筑库", "version": "1.0.0"}
MIN_V, MAX_V = 4189, 5023


def item(uid, name, category, kind, params, *, status="verified", tags=(),
         description=""):
    comp = {
        "id": uid, "name": name, "version": "1.0.0", "category": category,
        "tags": list(tags), "description": description, "status": status,
        "minDataVersion": MIN_V, "maxDataVersion": MAX_V,
        "recipe": {"kind": kind, "params": dict(params)},
    }
    C.validate(comp)
    return comp


def snapshot_demo():
    """Original mini courtyard scene -> extracted pure-data snapshot component."""
    g = Grid(9, 5, 9)
    g.fill(0, 8, 0, 1, 0, 8, "minecraft:calcite")
    g.fill(1, 7, 1, 1, 1, 7, "minecraft:water[level=0]")
    for x, z in ((0, 0), (0, 8), (8, 0), (8, 8), (0, 4), (8, 4)):
        g.fill(x, x, 1, 3, z, z, "minecraft:stone_bricks")
        g.put(x, 4, z, "minecraft:oxidized_copper")
    g.fill(0, 8, 1, 1, 0, 0, "minecraft:smooth_quartz")
    g.fill(0, 8, 1, 1, 8, 8, "minecraft:smooth_quartz")
    for x, z in ((0, 0), (0, 8), (8, 0), (8, 8)):
        g.fill(x, x, 4, 4, z, z, "minecraft:oxidized_copper")
    # raised stone crossing with copper balusters and a central lantern
    g.fill(0, 8, 2, 2, 4, 4, "minecraft:calcite")
    g.fill(0, 8, 1, 1, 4, 4, "minecraft:stone_bricks")
    for x in (0, 3, 6, 8):
        g.put(x, 3, 4, "minecraft:oxidized_copper")
    g.put(4, 3, 4, "minecraft:lantern[hanging=false,waterlogged=false]")
    comp = C.extract(g, (0, 8, 0, 4, 0, 8), id="snapshot.courtyard",
                     name="庭院水景快照", category="buildings",
                     data_version=MAX_V, tags=("快照", "水景", "庭院"))
    comp["status"] = "verified"
    return comp


def all_items():
    return [
        # Clear open-stringer stair parameters: steps=8 one-block walkable risers,
        # width=3 clear corridor, tread=2 depth, ground-connected rails/landing.
        item("stairs.open", "云梯开放式踏步", "stairs", "stairs",
             {"steps": 8, "width": 3, "tread": 2,
              "material": "spruce_planks", "rail_material": "oxidized_copper",
              "rail": True, "landing": True, "stringer": True},
             tags=("木质", "通透梯梁", "扶手"),
             description="8 级单块可通行踏步，斜向氧化铜梯梁与落地栏杆，梯下完全通透。"),
        item("stairs.hall", "大厅双阶宽梯", "stairs", "stairs",
             {"steps": 10, "width": 6, "tread": 2,
              "material": "smooth_quartz", "rail_material": "stone_bricks",
              "rail": True, "landing": True, "stringer": True}, status="featured",
             tags=("石质", "宽梯", "通透梯梁"),
             description="六格净宽石英踏步配石砌斜梁与落地栏杆，无实心梯肚。"),
        item("entrances.arch", "楔石拱门", "entrances", "arch_gate",
             {"width": 5, "height": 7, "depth": 2, "frame": "stone_bricks",
              "accent": "smooth_quartz", "open": True, "keystone": True},
             tags=("拱券", "开放", "石砌"), description="带石英拱券与拱心石的通行门洞，净空充足。"),
        item("entrances.portal", "闭合铜饰门廊", "entrances", "arch_gate",
             {"width": 6, "height": 8, "depth": 3, "frame": "deepslate_bricks",
              "accent": "oxidized_copper", "open": False, "keystone": True},
             tags=("铜饰", "闭合门", "深板岩"), description="深板岩厚墙与氧化铜门楣，内嵌双开木门。"),
        item("roofs.gable", "双坡铜脊屋顶", "roofs", "gable_roof",
             {"width": 11, "depth": 9, "pitch": 2, "eave": 1,
              "material": "deepslate_bricks", "trim": "oxidized_copper",
              "dormer": True},
             tags=("双坡", "老虎窗", "铜脊"), description="层叠深板岩瓦面，铜质封檐板与正面老虎窗。"),
        item("towers.watch", "瞭望角塔", "towers", "watch_tower",
             {"size": 6, "height": 14, "material": "stone_bricks",
              "roof_material": "oxidized_copper", "balcony": True,
              "windows": True, "battlement": True}, status="featured",
             tags=("塔楼", "雉堞", "阳台"), description="收分扶壁石塔，箭窗、悬挑木阳台与铜顶女儿墙。"),
        item("towers.belfry", "尖顶钟楼", "towers", "watch_tower",
             {"size": 5, "height": 16, "material": "calcite",
              "roof_material": "deepslate_bricks", "balcony": False,
              "windows": True, "battlement": False},
             tags=("尖顶", "方石", "高塔"), description="方石塔身配阶梯攒尖顶，适合天际线节点。"),
        item("windows.bay", "凸窗", "windows", "bay_window",
             {"width": 5, "height": 5, "projection": 2,
              "frame": "dark_oak_planks", "glass": "cyan_stained_glass",
              "mullions": True, "sill": True},
             tags=("凸窗", "窗棂", "彩玻"), description="深色橡木外挑窗，青色玻璃与十字窗棂。"),
        item("furniture.desk", "书房写字台", "furniture", "study_desk",
             {"width": 5, "depth": 3, "height": 3, "wood": "spruce_planks",
              "accent": "oxidized_copper", "drawers": 2, "lamp": True},
             tags=("书桌", "落地抽屉", "铜灯"), description="落地抽屉柜、上墙书架格与铜制阅读灯。"),
        item("lighting.post", "双臂铜灯柱", "lighting", "lantern_post",
             {"height": 6, "arm": 2, "post_material": "oxidized_copper",
              "lamp_material": "lantern", "double": True, "base": True},
             tags=("路灯", "双臂", "铜绿"), description="氧化铜立柱对称挑臂，悬挂两盏提灯。"),
        item("landscape.tree", "花院樱树", "landscape", "courtyard_tree",
             {"height": 8, "spread": 4, "trunk": "oak_planks",
              "leaves": "cherry_leaves", "fruit": True, "planter": True},
             tags=("樱花", "树池", "庭院"), description="石砌树池中的层叠樱冠，树干植于泥土。"),
        item("buildings.pavilion", "观景八柱亭", "buildings", "pavilion",
             {"width": 9, "depth": 9, "height": 6, "material": "calcite",
              "roof_material": "oxidized_copper", "columns": 8, "open": True},
             tags=("亭阁", "八柱", "攒尖"), description="方石台基与八根石柱，铜绿起翘攒尖顶。"),
        item("bridges.foot", "月拱步桥", "bridges", "footbridge",
             {"span": 9, "width": 4, "rise": 2, "material": "stone_bricks",
              "rail_material": "oxidized_copper", "posts": True},
             tags=("拱桥", "石桥", "栏杆"), description="抛物线石拱桥面配落底座石、铜栏板与节奏望柱。"),
        item("walls.buttress", "扶壁城墙", "walls", "buttress_wall",
             {"length": 10, "height": 6, "thickness": 2,
              "material": "stone_bricks", "trim": "smooth_quartz",
              "buttresses": 3, "crenellation": True},
             tags=("城墙", "扶壁", "雉堞"), description="三道收分扶壁与箭孔、石英压顶及垛口。"),
        item("decorations.screen", "菱格金饰屏风", "decorations", "altar_screen",
             {"width": 7, "height": 6, "depth": 1,
              "material": "dark_oak_planks", "inlay": "gold_block",
              "pattern": "lattice"},
             tags=("屏风", "菱格", "金饰"), description="深橡木框内嵌与边框相连的菱格金线花格。"),
        item("decorations.sunburst", "日轮影壁", "decorations", "altar_screen",
             {"width": 9, "height": 7, "depth": 2,
              "material": "oak_planks", "inlay": "blue_concrete",
              "pattern": "sunburst"}, status="featured",
             tags=("影壁", "日轮", "青蓝"), description="同心日轮纹样影壁，青蓝嵌饰配橡木基座。"),
        snapshot_demo(),
    ]


def write_contact_sheet(ids):
    from PIL import Image, ImageDraw
    cols, cw, ch = 4, 320, 270
    rows = (len(ids) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cw, rows * ch), "#f5f5f0")
    draw = ImageDraw.Draw(sheet)
    for i, cid in enumerate(sorted(ids)):
        with Image.open(LIB / "previews" / f"{cid}.png") as src:
            im = src.convert("RGB")
        x, y = (i % cols) * cw, (i // cols) * ch
        sheet.paste(im, (x, y))
        draw.text((x + 6, y + 242), cid, fill="#222222")
    TOOLS.mkdir(parents=True, exist_ok=True)
    sheet.save(TOOLS / "library_contact_sheet.png")


def main():
    comps = all_items()
    (LIB / "components").mkdir(parents=True, exist_ok=True)
    (LIB / "previews").mkdir(parents=True, exist_ok=True)
    (LIB / "library.json").write_text(
        json.dumps(LIBRARY, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline='\n')
    index = []
    for comp in comps:
        raw = C.dumps(comp)
        cid = comp["id"]
        (LIB / "components" / f"{cid}.json").write_bytes(raw)
        png = C.preview(comp)
        assert len(png) <= 512 * 1024, cid
        (LIB / "previews" / f"{cid}.png").write_bytes(png)
        index.append({"id": cid, "sha256": hashlib.sha256(raw).hexdigest()})
        print(f"{cid:24s} {comp['category']:12s} {comp['status']:8s} {len(png):6d} B")
    (LIB / "catalog.json").write_text(
        json.dumps({"schema": 1, "items": index}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline='\n')
    write_contact_sheet([c["id"] for c in comps])
    print("items:", len(index), "categories:", len({c["category"] for c in comps}))


if __name__ == "__main__":
    main()
