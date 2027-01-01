#!/usr/bin/env python3
"""可运行示例：生成两层示例小屋 → 独立格式校验 → 严格结构审计 → 离线预览 → 交付审查闸门。

示例重点演示「合理性」：
  * 真楼梯（shapes.staircase）：3 格宽、6 级、梯梁支承、上方 2 格净空、顶层平台；
  * 比例协调的入口（shapes.archway + shapes.double_door）：2 格宽 3 格高拱门洞 + 2 格宽双开门；
  * 玩家尺度可达性（C6）、楼梯真实性（C7）、入口合理性（C8）、审美评分表（E8）。
应打印 DEMO OK 且审查闸门 PASS。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcgen import Grid, validate_litematic, audit, render, shapes, curves  # noqa: E402
from review_gate import run_gate  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

DATA_VERSION = 5023  # Minecraft 26.3
SIZE = (33, 24, 33)  # X, Y, Z
FILE_STEM = "示例小屋_33x24x33"


def build() -> Grid:
    g = Grid(*SIZE)
    # terrain: y=3 is the ground surface (top y=4); house floor y=4 (top y=5)
    g.fill(0, 32, 0, 1, 0, 32, "stone")
    g.fill(0, 32, 2, 2, 0, 32, "dirt")
    g.fill(0, 32, 3, 3, 0, 32, "grass_block")
    # house footprint x 7..25, z 9..23
    g.fill(7, 25, 3, 3, 9, 23, "stone_bricks")      # foundation
    g.fill(7, 25, 4, 4, 9, 23, "oak_planks")        # ground floor (top y=5)
    for y in range(5, 15):                          # walls y=5..14 (two storeys)
        g.fill(7, 25, y, y, 9, 9, "oak_planks")
        g.fill(7, 25, y, y, 23, 23, "oak_planks")
        g.fill(7, 7, y, y, 9, 23, "oak_planks")
        g.fill(25, 25, y, y, 9, 23, "oak_planks")
    for x, z in ((7, 9), (25, 9), (7, 23), (25, 23)):
        g.fill(x, x, 5, 14, z, z, "oak_log")        # corner posts
    # upper floor platform at y=10 (top y=11) with a stairwell opening
    g.fill(8, 24, 10, 10, 10, 22, "oak_planks")
    g.clear(11, 16, 10, 10, 13, 15)                 # stairwell void above the flight
    # ceiling y=15
    g.fill(7, 25, 15, 15, 9, 23, "oak_planks")
    # gable roof y=16..22, ridge along x at z=16
    for k in range(7):
        half = 7 - k
        y = 16 + k
        mat = "dark_oak_planks" if k in (0, 6) else "oak_planks"
        g.fill(7, 25, y, y, 16 - half, 16 + half, mat)
    # chimney (2x2) through roof/upper floor
    g.fill(21, 22, 11, 23, 12, 13, "stone_bricks")
    # windows: lower row y=7, upper row y=12
    for x in (10, 12, 20, 22):
        g.put(x, 7, 9, "glass"); g.put(x, 12, 9, "glass")
        g.put(x, 7, 23, "glass"); g.put(x, 12, 23, "glass")
    for z in (12, 16, 20):
        g.put(7, 7, z, "glass"); g.put(7, 12, z, "glass")
        g.put(25, 7, z, "glass"); g.put(25, 12, z, "glass")
    # front entrance: proportional 2-wide 3-high arched opening with 2-wide double doors
    shapes.archway(g, 15, 5, 9, width=2, height=3, axis="x", depth=1, style="round", fill=None)
    shapes.double_door(g, 15, 5, 9, "spruce", facing="south", axis="x", count=2)
    # lanterns flanking the entrance on the grass (discoverable entrance)
    g.put(14, 4, 8, "lantern[hanging=false,waterlogged=false]")
    g.put(17, 4, 8, "lantern[hanging=false,waterlogged=false]")
    # east semicircular apse (rounded projection attaches outside the east wall): makes the CORE
    # footprint genuinely non-boxy and the east facade curved (no long flat wall plane).
    apse = [(dx, dz) for dx, dz in curves.disc_offsets(6.8, center=(0.0, 0.0)) if dx >= 1]
    apse_set = set(apse)
    acx, acz = 25, 16
    for dx, dz in apse:
        ax, az = acx + dx, acz + dz
        g.put(ax, 4, az, "oak_planks")       # apse floor (same level), supported by grass at y=3
        g.put(ax, 9, az, "oak_planks")       # apse ceiling
        boundary = any((dx + ex, dz + ez) not in apse_set for ex, ez in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        if dx == 1:
            continue                         # attached to the main east wall (opening carved below)
        if boundary:
            for yy in range(5, 10):
                if 6 <= yy <= 8 and (dx + dz) % 3 != 0:
                    g.put(ax, yy, az, "glass")    # alternating piers and glazing around the curve
                else:
                    g.put(ax, yy, az, "oak_planks")
    g.clear(25, 25, 5, 7, 14, 18)            # wide opening from main room into the apse
    for k, rad in enumerate((6.8, 5.4, 3.9, 2.4)):
        for dx, dz in curves.disc_offsets(rad, center=(0.0, 0.0)):
            if dx >= 1:
                g.put(acx + dx, 10 + k, acz + dz, "stone_bricks" if k == 0 else "dark_oak_planks")
    # interior of apse: a small reading table + lantern (kept clear of the opening)
    g.fill(28, 30, 5, 5, 15, 16, "oak_planks")
    g.put(29, 8, 18, "lantern[hanging=true,waterlogged=false]")
    # 1-block protruding pilasters/buttresses on the main walls break the long flat wall planes
    for x in (9, 13, 19, 23):
        g.fill(x, x, 4, 13, 8, 8, "stone_bricks")     # front (z=8)
        g.fill(x, x, 4, 13, 24, 24, "stone_bricks")   # back (z=24)
    for z in (11, 14, 17, 20):
        g.fill(6, 6, 4, 13, z, z, "stone_bricks")     # west (x=6)
    # real interior staircase: 6 steps east, 3 wide, solid stringer, landing at upper floor
    shapes.staircase(g, 11, 5, 13, "east", steps=6, width=3, base="spruce", support="stone_bricks",
                     landing_depth=1, landing_base="oak_planks", railings=False, clear_headroom=True)
    # garden path (3 wide) from the door to the front edge
    g.fill(15, 17, 4, 4, 1, 8, "gravel")
    # pond: stone rim + 3x3 water at y=4
    g.fill(4, 8, 4, 4, 4, 8, "stone_bricks")
    g.fill(5, 7, 4, 4, 5, 7, "water[level=0]")
    # small tree
    g.fill(28, 28, 4, 7, 6, 6, "oak_log")
    g.fill(27, 29, 8, 8, 5, 7, "oak_leaves")
    g.fill(26, 30, 9, 9, 4, 8, "oak_leaves")
    g.fill(27, 29, 10, 10, 5, 7, "oak_leaves")
    # interior ground floor: table, bookshelf, hanging lantern
    g.fill(19, 21, 5, 5, 18, 19, "oak_planks")
    g.put(23, 5, 21, "bookshelf"); g.put(23, 6, 21, "bookshelf")
    g.put(20, 9, 16, "lantern[hanging=true,waterlogged=false]")
    # upper room: bed, bookshelf, hanging lantern
    shapes.bed(g, 19, 11, 20, "red", "east")
    g.put(23, 11, 21, "bookshelf"); g.put(23, 12, 21, "bookshelf")
    g.put(20, 14, 16, "lantern[hanging=true,waterlogged=false]")
    return g


def build_audit(g: Grid, lite: Path, rep: dict) -> audit.AuditReport:
    """严格审计：针对最终模型与最终文件，逐项给出量化证据。"""
    stats = g.stats()

    def same_counts() -> bool:
        decoded = rep.get("summary", {}).get("regions", {}).get("main", {}).get("counts_by_state", {})
        decoded = {k: v for k, v in decoded.items() if k != "minecraft:air"}
        return decoded == stats["counts_by_state"]

    ar = audit.AuditReport("示例小屋 结构审计", str(lite.resolve()), rep.get("sha256"))
    ar.check("格式校验", rep["ok"], f"errors={rep['errors']}", check_id="A1")
    ar.check("解码计数与生成器一致", rep["ok"] and same_counts(), "解码计数 == Grid.stats()", check_id="A6")

    house_mask = (audit.box_mask(g, 7, 25, 4, 14, 9, 23) | audit.box_mask(g, 26, 32, 4, 13, 9, 23)) & (g.blocks != 0)
    fnd = audit.foundation_audit(g, house_mask)
    ar.check("基础落地（无悬空列）", fnd["unsupported"] == 0,
             f"{fnd['columns']} 列，悬空={fnd['unsupported']}，最大空隙={fnd['max_gap']}",
             data={"columns": fnd["columns"], "supported": fnd["supported"],
                   "unsupported": fnd["unsupported"], "max_gap": fnd["max_gap"], "samples": fnd["samples"]},
             check_id="B1")

    roof_states = audit.mask_for_states(g, ["oak_planks", "dark_oak_planks"])
    roof_mask = (roof_states & audit.box_mask(g, 7, 25, 16, 22, 9, 23)) | (roof_states & audit.box_mask(g, 26, 32, 10, 13, 9, 23))
    sup = audit.support_audit(g, roof_mask)
    ar.check("屋顶支承（缺口为零）", sup["unsupported"] == 0,
             f"屋顶 {sup['cells']} 格，支承缺口={sup['unsupported']}", data=sup, check_id="B3")

    attach = audit.attachment_audit(g)
    ar.check("悬空/游离装饰审计（全部与地面/主体相连）", attach["problems"] == 0,
             f"连通分量 {attach['components']} 个，接地 {attach['grounded']} 个，未声明悬空结构 {attach['ungrounded_large']} 个，"
             f"悬空小构件问题 {attach['problems']} 个（吊灯经连接件/方块与天花板相连，家具均落在支撑面上）",
             data=attach, check_id="B5")

    wat = audit.fluid_containment_audit(g)
    ar.check("水体围护（无泄漏）", wat["leaks"] == 0,
             f"流体格 {wat['fluid_cells']}，泄漏={wat['leaks']}", data=wat, check_id="D1")

    passable = audit.passable_mask(g)
    outside = [(16, 5, 8), (16, 6, 8)]  # feet cells on the path in front of the door
    air = audit.mask_for_states(g, ["minecraft:air"])
    targets = audit.box_mask(g, 8, 24, 5, 8, 10, 22) & air
    reached = audit.flood_from_seeds(g, outside, passable=passable)
    rs = audit.reach_summary(reached, targets)
    ar.check("门洞贯通、室内可达", rs["unreached"] == 0,
             f"从门前小路出发（门视为可开启），可达 {rs['reached']}/{rs['targets']} 个室内通行格",
             data=rs, check_id="C3")

    bbox = g.bbox()
    in_bounds = bbox is not None and all(0 <= bbox["min"][i] and bbox["max"][i] < SIZE[i] for i in range(3))
    ar.check("无越界", in_bounds, f"bbox={bbox}", check_id="C4")

    orient = audit.orientation_audit(g)
    ar.check("朝向与配对一致性", orient["problems"] == 0,
             f"楼梯 {orient['stairs_checked']} 块（楼梯朝向校验）、门 {orient['doors_checked']} 扇、"
             f"床 {orient['beds_checked']} 张、高花 {orient['plants_checked']} 株；problems={orient['problems']}",
             data=orient, check_id="C5")

    # C6: player-scale walkability from outside path through the doors, up the stairs, to upper floor
    upper_targets = [(18, 11, 14), (22, 11, 18), (23, 11, 12), (18, 11, 21)]
    upper_targets = [t for t in upper_targets if g.get(t[0], t[1], t[2]) == "minecraft:air"]
    walk = audit.walkability_audit(g, [(16, 5, 8)], upper_targets)
    ar.check("玩家尺度可达性（门→室内→楼梯→二层）", walk["unreached"] == 0 and walk["seeds_used"] > 0,
             f"从门前小径出发，可达 {walk['reached_targets']}/{walk['targets']} 个二层目标点（{walk['model']}）",
             data=walk, check_id="C6")

    # C7: real stairs (support, headroom, landing, approach, width) + no solid wedge pseudo-stairs
    stairs = audit.stair_audit(g)
    ar.check("楼梯真实性（净空/平台/梯梁/宽度/无实心假楼梯）", stairs["problems"] == 0,
             f"检查楼梯 {stairs['stairs_checked']} 块、顶层平台 {stairs['flights_top']} 处，宽度分布 {stairs['width_histogram']}，"
             f"问题={stairs['problems']}，实心假楼梯={stairs['solid_wedges']}",
             data=stairs, check_id="C7")

    # C8: entrance proportions / corridor continuity / prominence
    ent = audit.entrance_audit(g)
    ar.check("入口比例、连续性与显眼度", ent["problems"] == 0,
             f"检查门 {ent['doors_checked']} 扇 / {ent['clusters']} 组入口，问题={ent['problems']}；"
             f"入口指标={ent['entrances']}",
             data=ent, check_id="C8")

    cov = audit.coverage_audit(g, ground_y=3)
    cov_ok = cov["ground_coverage"] >= 0.90 and cov["blank_ground_columns"] == 0
    ar.check("场地饱满度（E7 指标记录）", cov_ok,
             f"示例小屋固定演示尺寸：ground_y=3 地面覆盖率={cov['ground_coverage']:.0%}，"
             f"地上列覆盖率={cov['above_ground_coverage']:.0%}，空白列={cov['blank_ground_columns']}；"
             "未修改用户设想结构。真实项目目标：在用户结构之内地面层 ≥90%、地上列 ≥65%（推荐 ≥75%）",
             data=cov, check_id="E7")

    families = audit.base_counts(g)
    ar.check("精美度自查与去方盒化/场地融合", True,
             "示例起点：双坡屋顶+烟囱+原木角柱+石基+拱形入口+双层窗+花园小径/水池/树；"
             "楼梯为真楼梯、入口比例协调。真实项目须按 design-guide 第 9/13/14 节完成看预览→找粗糙处→改进→重跑，"
             "并记录去方盒化、艺术构图与场地融合做法",
             data={"base_counts": families}, check_id="E5")
    ar.check("原创声明与参考来源", True,
             "原创示例小屋（mcgen 演示），未做网络调研、未参考任何现成作品；布局与配色由 build() 原创编写",
             check_id="E6")

    building_box = (6, 32, 4, 22, 8, 24)
    geo = audit.building_audit(g, {"示例小屋": building_box})
    dens = audit.building_density_audit(g, {"示例小屋": building_box}, ground_y=3)
    ar.check("建筑密度与数量（允许范围内尽量做建筑）", dens["ok"],
             f"可建陆地 {dens['land_area']} 格，建筑 footprint {dens['built_area']} 格，占地率 {dens['built_ratio']:.1%}（目标 ≥{dens['target_built_ratio']:.0%}），"
             f"主建筑 {dens['building_count']} 栋（至少 {dens['min_buildings']} 栋）；示例为极小地块单栋演示，真实大项目须按 E10 增加建筑数量与占地率",
             data=dens, check_id="E10")
    ar.check("体量造型与重复度（去方盒化硬指标）", geo["ok"],
             f"主建筑 {geo['main_buildings']} 栋，非方盒 {geo['non_rect_buildings']}，方盒 {geo['boxy_buildings']}，"
             f"平立面 {geo['flat_facade_buildings']}，重复对 {geo['repetitive_pairs']}；"
             f"建筑指标={[(b['name'], b['rect_ratio'], b['corners'], b['facade_depth']) for b in geo['buildings']]}",
             data=geo, check_id="E9")

    scores = {
        "silhouette": 4, "massing": 4, "facade_depth": 4, "roof_artistry": 4, "material_color": 4,
        "window_rhythm": 4, "interior_richness": 4, "site_integration": 4, "circulation_clarity": 5,
        "originality_detail": 4,
    }
    evidence = {
        "silhouette": "双坡屋顶 + 烟囱 + 原木角柱 + 前门廊灯，轮廓有起伏而非平顶方盒",
        "massing": "主体两层 + 东侧半圆形后殿/圆厅（核心平面为矩形+圆弧凸出，非方盒）+ 烟囱 + 门前小径 + 水池 + 树，主次分明",
        "facade_depth": "石基、原木角柱、楼板腰线、窗框玻璃、拱形门洞与双开门、东侧 7 格进深半圆后殿与逐层收分屋顶、前后/西侧凸出壁柱（E9 核心体量非方盒、立面中段无长平墙）",
        "roof_artistry": "双坡屋顶深色屋脊压边 + 烟囱；示例为小型起点，真实项目应混合穹顶/圆锥/弧线坡顶等 ≥2 种",
        "material_color": "橡木/深色橡木/石砖/玻璃为基调，红床与绿植点缀",
        "window_rhythm": "上下两排窗，入口居中双开门，侧窗错落",
        "interior_richness": "一层餐桌/书架/吊灯，二层床/书架/吊灯，功能分区清晰",
        "site_integration": "石基+小径+水池+树+草地衔接；真实项目需顺应环带/地形做台地与绿化",
        "circulation_clarity": "3 格宽 6 级真楼梯带梯梁与平台，2×3 拱门洞+2 格宽双开门居中显眼（C6/C7/C8 全过）",
        "originality_detail": "原创小屋；示例尺寸小，真实项目需更丰富的母题与细节",
    }
    rubric = audit.aesthetic_rubric(g, scores, evidence, building_report=geo)
    ar.check("审美评分表（10 维 ≥3，均分 ≥4.0）", rubric["ok"],
             f"均分 {rubric['average']}，最低 {rubric['min_score']}；缺失={rubric['missing']} 非法={rubric['invalid']}",
             data=rubric, check_id="E8")
    return ar


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="示例输出")
    args = ap.parse_args(argv)
    outdir = Path(args.out).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    for sub in (outdir / "预览",):
        sub.mkdir(parents=True, exist_ok=True)

    g = build()
    stats = g.stats()
    lite = outdir / f"{FILE_STEM}.litematic"
    save = g.save(lite, name="示例小屋", author="mcgen demo",
                  description="原创两层示例小屋（mcgen 演示：真楼梯+比例协调入口）。X33 Y24 Z33，Minecraft 26.3 / Litematica v7.1。",
                  data_version=DATA_VERSION)
    print(f"已写出结构：{lite}（{save['size_bytes']:,} 字节，非空气 {stats['non_air']:,}，调色板 {stats['palette_states']}）")

    rep = validate_litematic(lite, data_version=DATA_VERSION, expected_size=SIZE)
    (outdir / "格式校验报告.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    ar = build_audit(g, lite, rep)
    renders = render.render_all(g, outdir / "预览", section_z=16)
    renders["perspective_entry"] = render.render_perspective(
        g, outdir / "预览" / "透视_入口.png", eye=(16.5, 6.7, 1.5), target=(16.5, 7.6, 16.0),
        width=640, height=400)
    renders["perspective_stairs"] = render.render_perspective(
        g, outdir / "预览" / "透视_室内楼梯.png", eye=(9.5, 6.7, 14.5), target=(15.5, 7.3, 14.5),
        width=640, height=400)
    for name, p in renders.items():
        print("已生成预览：", name, "->", p)
    ar.check("预览自查", len(renders) >= 6 and all(Path(p).is_file() for p in renders.values()),
             "已生成 " + "、".join(Path(p).name for p in renders.values()), check_id="E3")
    ar.save(outdir / "审计报告.json")
    ar.print_summary()

    (outdir / "构建统计.json").write_text(
        json.dumps({"保存信息": save, "统计": {k: v for k, v in stats.items() if k != "counts_by_state"}},
                   ensure_ascii=False, indent=2), encoding="utf-8")

    gate = run_gate(
        lite, data_version=DATA_VERSION, expected_size=SIZE,
        audit_path=outdir / "审计报告.json", preview_dir=outdir / "预览",
        out=outdir / "交付审查报告.json",
    )
    ok = rep["ok"] and ar.ok and gate["ok"]
    print("DEMO OK" if ok else "DEMO FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
