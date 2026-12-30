#!/usr/bin/env python3
"""可运行示例：生成示例小屋 → 独立格式校验 → 严格结构审计 → 离线预览 → 交付审查闸门。

Usage: python example_house.py [--out 示例输出]
输出全部使用中文文件名；应打印 DEMO OK 且审查闸门 PASS。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcgen import Grid, validate_litematic, audit, render  # noqa: E402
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
    # terrain: y=3 is the walkable ground surface
    g.fill(0, 32, 0, 1, 0, 32, "stone")
    g.fill(0, 32, 2, 2, 0, 32, "dirt")
    g.fill(0, 32, 3, 3, 0, 32, "grass_block")
    # house footprint x 7..25, z 9..23
    g.fill(7, 25, 3, 3, 9, 23, "stone_bricks")      # foundation (replaces grass)
    g.fill(7, 25, 4, 4, 9, 23, "oak_planks")        # floor
    for y in range(5, 11):                          # walls y=5..10
        g.fill(7, 25, y, y, 9, 9, "oak_planks")
        g.fill(7, 25, y, y, 23, 23, "oak_planks")
        g.fill(7, 7, y, y, 9, 23, "oak_planks")
        g.fill(25, 25, y, y, 9, 23, "oak_planks")
    for x, z in ((7, 9), (25, 9), (7, 23), (25, 23)):
        g.fill(x, x, 5, 10, z, z, "oak_log")        # corner posts
    g.fill(7, 25, 11, 11, 9, 23, "oak_planks")      # ceiling / roof support deck
    # windows
    for x in (10, 13, 19, 22):
        g.put(x, 7, 9, "glass")
        g.put(x, 7, 23, "glass")
    for z in (12, 16, 20):
        g.put(7, 7, z, "glass")
        g.put(25, 7, z, "glass")
    # door: 2-high opening through the front wall (z=9) at x=16
    g.clear(16, 16, 5, 6, 9, 9)
    # gable roof: ridge along x at z=16, every layer rests on the one below
    for k in range(7):
        half = 7 - k
        y = 12 + k
        mat = "dark_oak_planks" if k in (0, 6) else "oak_planks"
        g.fill(7, 25, y, y, 16 - half, 16 + half, mat)
    # chimney (2x2), standing on the ceiling through the roof
    g.fill(21, 22, 12, 19, 12, 13, "stone_bricks")
    # garden path (3 wide) from the door to the front edge, on top of the grass
    g.fill(15, 17, 4, 4, 1, 8, "gravel")
    # pond: stone rim + 3x3 water at y=4
    g.fill(4, 8, 4, 4, 4, 8, "stone_bricks")
    g.fill(5, 7, 4, 4, 5, 7, "water[level=0]")
    # small tree
    g.fill(28, 28, 4, 7, 6, 6, "oak_log")
    g.fill(27, 29, 8, 8, 5, 7, "oak_leaves")
    g.fill(26, 30, 9, 9, 4, 8, "oak_leaves")
    g.fill(27, 29, 10, 10, 5, 7, "oak_leaves")
    # interior: table, bookshelf, ceiling light
    g.fill(11, 13, 5, 5, 12, 13, "oak_planks")
    g.put(16, 10, 16, "shroomlight")
    g.put(23, 5, 21, "bookshelf")
    g.put(23, 6, 21, "bookshelf")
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

    house_mask = audit.box_mask(g, 7, 25, 4, 10, 9, 23) & (g.blocks != 0)
    fnd = audit.foundation_audit(g, house_mask)
    ar.check("基础落地（无悬空列）", fnd["unsupported"] == 0,
             f"{fnd['columns']} 列，悬空={fnd['unsupported']}，最大空隙={fnd['max_gap']}",
             data={"columns": fnd["columns"], "supported": fnd["supported"],
                   "unsupported": fnd["unsupported"], "max_gap": fnd["max_gap"], "samples": fnd["samples"]},
             check_id="B1")

    roof_states = audit.mask_for_states(g, ["oak_planks", "dark_oak_planks"])
    roof_mask = roof_states & audit.box_mask(g, 7, 25, 12, 18, 9, 23)
    sup = audit.support_audit(g, roof_mask)
    ar.check("屋顶支承（缺口为零）", sup["unsupported"] == 0,
             f"屋顶 {sup['cells']} 格，支承缺口={sup['unsupported']}", data=sup, check_id="B3")

    wat = audit.fluid_containment_audit(g)
    ar.check("水体围护（无泄漏）", wat["leaks"] == 0,
             f"流体格 {wat['fluid_cells']}，泄漏={wat['leaks']}", data=wat, check_id="D1")

    air = audit.mask_for_states(g, ["minecraft:air"])
    outside = [(16, 5, 8), (16, 6, 8)]  # air cells above the path in front of the door
    targets = audit.box_mask(g, 8, 24, 5, 6, 10, 22) & air
    reached = audit.flood_from_seeds(g, outside, passable=air)
    rs = audit.reach_summary(reached, targets)
    ar.check("门洞贯通、室内可达", rs["unreached"] == 0,
             f"从门前小路出发，可达 {rs['reached']}/{rs['targets']} 个室内通行格",
             data=rs, check_id="C3")

    bbox = g.bbox()
    in_bounds = bbox is not None and all(0 <= bbox["min"][i] and bbox["max"][i] < SIZE[i] for i in range(3))
    ar.check("无越界", in_bounds, f"bbox={bbox}", check_id="C4")

    orient = audit.orientation_audit(g)
    ar.check("朝向与配对一致性", orient["problems"] == 0,
             f"楼梯 {orient['stairs_checked']} 块（楼梯朝向校验）、门 {orient['doors_checked']} 扇、"
             f"床 {orient['beds_checked']} 张、高花 {orient['plants_checked']} 株；problems={orient['problems']}",
             data=orient, check_id="C5")

    cov = audit.coverage_audit(g, ground_y=3)
    cov_ok = cov["ground_coverage"] >= 0.90 and cov["blank_ground_columns"] == 0
    ar.check("场地饱满度（E7 指标记录）", cov_ok,
             f"示例小屋固定演示尺寸：ground_y=3 地面覆盖率={cov['ground_coverage']:.0%}，"
             f"地上列覆盖率={cov['above_ground_coverage']:.0%}，空白列={cov['blank_ground_columns']}。"
             "真实项目目标：地面层 ≥90%、地上列 ≥65%（推荐 ≥75%），不达标须补建配楼/院墙/园林/小品后重跑",
             data=cov, check_id="E7")

    families = audit.base_counts(g)
    ar.check("精美度自查（示例：灯、书柜、树、花与水景层次）", True,
             "示例内置起点：山墙坡顶+烟囱+门廊小径+水池+树+室内灯/书柜；真实项目须按 "
             "design-guide 第 9 节完成看预览→找粗糙处→改进→重跑至少一轮打磨，并在 detail 写明改了什么",
             data={"base_counts": families}, check_id="E5")
    ar.check("原创声明与参考来源", True,
             "原创示例小屋（mcgen 演示），未做网络调研、未参考任何现成作品；布局与配色由 build() 原创编写",
             check_id="E6")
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
                  description="原创示例小屋（mcgen 工具库演示）。X33 Y24 Z33，Minecraft 26.3 / Litematica v7.1。",
                  data_version=DATA_VERSION)
    print(f"已写出结构：{lite}（{save['size_bytes']:,} 字节，非空气 {stats['non_air']:,}，调色板 {stats['palette_states']}）")

    rep = validate_litematic(lite, data_version=DATA_VERSION, expected_size=SIZE)
    (outdir / "格式校验报告.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")

    ar = build_audit(g, lite, rep)
    renders = render.render_all(g, outdir / "预览", section_z=16)
    for name, p in renders.items():
        print("已生成预览：", name, "->", p)
    ar.check("预览自查", len(renders) >= 4 and all(Path(p).is_file() for p in renders.values()),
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
