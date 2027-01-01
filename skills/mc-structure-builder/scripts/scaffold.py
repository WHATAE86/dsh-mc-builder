#!/usr/bin/env python3
"""Create a new project skeleton for the mc-structure-builder workflow.

Usage:
    python scaffold.py <project_dir> --name "雪山城堡" --size 200,120,300 [--data-version 5023] [--no-interior]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from string import Template

SKILL_SCRIPTS = str(Path(__file__).resolve().parent)

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

BUILD_TEMPLATE = Template('''#!/usr/bin/env python3
"""Generator for "$name" (X=$sx, Y=$sy, Z=$sz) — original design.

Edit build() to design the structure from the ground up, then write the
project audits (mcgen.audit primitives, check ids per quality-checklist.md)
and run the delivery gate. Full working example: scripts/example_house.py.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SKILL_SCRIPTS = r"$skill_scripts"
if SKILL_SCRIPTS not in sys.path:
    sys.path.insert(0, SKILL_SCRIPTS)

from mcgen import Grid, validate_litematic, audit, render, shapes, curves  # noqa: E402
from review_gate import run_gate  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

NAME = "$name"
SIZE = ($sx, $sy, $sz)  # X width, Y height, Z length; y=0 is the bottom layer
FILE_STEM = "$filestem"
DATA_VERSION = $data_version  # 5023 = Minecraft 26.3; re-check for the version the user chose this task (always ask!)
HAS_INTERIOR = $has_interior  # set False when the user wants no interior (skips the C3 requirement)
OUT = Path(__file__).resolve().parent / "out"


def build() -> Grid:
    g = Grid(*SIZE)
    # TODO: design from the ground up: terrain -> foundation -> walls -> floors ->
    # roof/eaves with support -> decoration -> lighting -> landscape.
    # Use the full block vocabulary freely: full blocks, stairs, slabs, walls, fences,
    # doors, trapdoors, panes, carpets, lanterns, plants, anvils, lightning rods, end rods,
    # bells, brewing stands, cauldrons, and fluid sources (water[level=0] / lava[level=0],
    # always contained). See references/block-palette.md.
    # Orientation-sensitive blocks MUST use the shapes helpers (shapes.stairs / stair_flight /
    # door / trapdoor / bed / tall_plant / pillar / axis_fill) instead of hand-written states.
    # De-box: round towers, domes, cone roofs and arched windows via curves.cylinder / cone_roof /
    # dome / layered_dome / arch_offsets; avoid clone houses, copy-pasted windows and checkerboard plazas.
    # Fill the site densely: secondary buildings, walls, towers, courtyards, gardens, plazas
    # (design-guide.md sections 9 & 11), not a lonely box on an empty plot.
    # RATIONALITY (B5/C6/C7/C8): no floating decorations (furniture/items must sit on a support or
    # connect via chain/wall/bracket); use shapes.staircase for REAL walkable stairs (>=3 wide,
    # headroom, landing, stringer; NEVER a solid wedge of full blocks pretending to be stairs);
    # use shapes.grand_entrance(center=..., width=..., height=..., gate="open"|"bars"|"doors")
    # for centered, proportional entrances; doors are OPTIONAL (wide grand portals default to open
    # archway; do not line up 5+ single doors); keep main corridors >=3 wide and entrances prominent.
    # MASSING (E9): every MAIN building must be registered with audit.building_audit(g, {"name":
    # (x0,x1,y0,y1,z0,z1), ...}); no rectangular boxy footprints OR boxy cores (a rectangular
    # body with corner towers/bays is still FAIL), no middle-segment flat walls (longest equal
    # outer-coordinate run >=50% on any side is FAIL), facade depth >=2, no clone shapes.
    # DENSITY (E10): build as much as possible within the allowed area — building footprints
    # >=30% (recommend >=40%) of buildable land, building_count >= min_buildings via
    # audit.building_density_audit(g, buildings, allowed_mask=None); do not just fill with lawns.
    # Build non-rectangular plans with curves.l_shape_offsets / u_shape_offsets / t_shape_offsets /
    # cross_offsets / octagon_offsets + shapes.footprint_floor / footprint_walls; roofs via
    # shapes.gable_roof / hip_roof / curves.cylinder / cone_roof / dome; bay windows via
    # shapes.bay_window; stepped terraces via shapes.stepped_terrace.
    # AESTHETICS (E8): score 10 dimensions 1..5 with concrete evidence, min>=3 avg>=4.0 AND pass
    # building_report=geo from E9 for objective cross-check; run two rounds (fix B5/C6/C7/C8/E9
    # first, then improve the 2 lowest E8 dimensions) and render at least 3
    # render.render_perspective views (entrance/stairs/hall) to inspect like a player.
    return g


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "预览").mkdir(parents=True, exist_ok=True)
    g = build()
    stats = g.stats()
    lite = OUT / (FILE_STEM + ".litematic")
    save = g.save(lite, name=NAME, author="", description="原创设计。X%d Y%d Z%d。" % SIZE,
                  data_version=DATA_VERSION)
    print("已写出结构：", lite, save["size_bytes"], "字节")

    rep = validate_litematic(lite, data_version=DATA_VERSION, expected_size=SIZE)
    (OUT / "格式校验报告.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    if not rep["ok"]:
        print("格式校验失败：")
        for err in rep["errors"]:
            print(" -", err)
        return 1
    print("格式校验通过：非空气", rep["summary"]["total_blocks_decoded"], "格")

    # TODO: 严格结构审计——参考 example_house.py 的 build_audit() 与 quality-checklist.md。
    # 用 mcgen.audit 原语与 audit.AuditReport 写出真实检查；必带编号：
    #   A1 格式、B1 基础落地、B3 屋顶/主要水平体量支承；
    #   有室内 → C3 可达；有门 → C1 贯通；有楼梯 → C2 净空；有水 → D1 围护；预览 → E3。
    #   B5 悬空/游离装饰与连通性（audit.attachment_audit）、C5 朝向与配对一致性（audit.orientation_audit）、C6 玩家尺度可达（audit.walkability_audit）、
    #   C7 楼梯真实性（audit.stair_audit）、C8 入口比例/显眼度（audit.entrance_audit）、
    #   E5 精美度打磨、E6 原创声明与参考来源、E7 场地饱满度（audit.coverage_audit）、
    #   E8 审美评分表（audit.aesthetic_rubric(g, scores, evidence, building_report=geo)，10 维
    #      1-5 分 + 证据，单项>=3 均分>=4.0，且必须传 E9 的 geo 做 objective 交叉核对）、
    #   E9 体量造型与核心方盒/长平墙（audit.building_audit(g, buildings)，非方盒/核心非方盒/无长平墙/进深>=2/无克隆）、
    #   E10 建筑密度与数量（audit.building_density_audit(g, buildings, allowed_mask=...)，占地率>=0.30、栋数>=min_buildings）
    #   ——均为闸门默认必备项；水池/岩浆池 → D1 用 audit.fluid_containment_audit(g)。
    # 每个 FAIL 都要修复并重跑整条链；不得只放 A1 就交付。
    ar = audit.AuditReport(NAME + " 结构审计", str(lite.resolve()), rep["sha256"])
    ar.check("格式校验", rep["ok"], "validate_litematic ok", check_id="A1")
    # TODO: ar.check(..., check_id="B1") / B3 / B5 / C1 / C2 / C3 / D1 / C5 / C6 / C7 / C8 / E5 / E6 / E7 / E9 / E10 / E8 ...

    renders = render.render_all(g, OUT / "预览")
    # TODO: 追加至少 3 张玩家视角近似透视图（入口/楼梯/大厅）：
    # renders["p_entry"] = render.render_perspective(g, OUT / "预览" / "透视_入口.png",
    #     eye=(x, y_eye, z), target=(x, y, z), width=640, height=400)
    print("已生成预览：", ", ".join(renders.values()))
    # TODO: 亲自用 read_image 查看预览（含透视）后，再追加 E3 检查：
    # ar.check("预览自查", True, "已查看立面/剖面/俯视/透视，无假楼梯/小门大拱/暗角入口/比例失衡", check_id="E3")

    reports = ar.save(OUT / "审计报告.json")
    ar.print_summary()

    gate = run_gate(lite, data_version=DATA_VERSION, expected_size=SIZE,
                    audit_path=OUT / "审计报告.json", preview_dir=OUT / "预览",
                    no_interior=not HAS_INTERIOR, out=OUT / "交付审查报告.json")
    ok = rep["ok"] and reports["ok"] and gate["ok"]
    print("GATE OK" if ok else "GATE FAILED — fix and rerun")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
''')

README_TEMPLATE = Template('''# $name — Minecraft 结构生成项目

由 `mc-structure-builder` 技能（mcgen 工具库）生成的项目骨架。

- 目标：Minecraft $data_version（DataVersion；5023 = 26.3），Litematica `.litematic` v7.1
- 尺寸：X=$sx，Y=$sy，Z=$sz（y=0 为底层）
- 产物（默认中文文件名）：
  - `out/$filestem.litematic` 结构文件
  - `out/预览/正面立面.png`、`右侧立面.png`、`俯视平面.png`、`剖面_z{n}.png`、`透视_*.png`（玩家视角近似透视，入口/楼梯/大厅）
  - `out/格式校验报告.json`、`out/审计报告.json`、`out/交付审查报告.json`
- 生成器：`build.py`（通过技能目录的 `mcgen` 库；不要修改技能目录）

## 工作流

1. 先和用户确认需求：**每次必问目标 Minecraft 版本**，再问风格、X/Y/Z 尺寸、原创或复刻、内饰/园林、文件名；把设计确认单给用户确认。
2. 编辑 `build.py` 的 `build()`：先体量表、落地与支承，再去方盒化/艺术发挥与场地融合（顺应环形/弧线/地形，用 `mcgen.curves` 圆塔/穹顶/锥顶/拱窗/弧带掩码，禁止孤立方盒摆在草坪上、棋盘格与克隆建筑），最后立面装饰与园林。
3. 运行 `python build.py`：格式校验 → 结构审计 → 预览 → 交付审查闸门。
4. 补齐 `quality-checklist.md` 要求的审计项（A1/B1/B3/B5/C5/C6/C7/C8/E5/E6/E7/E8/E9/E10 必带；有室内加 C3；有门/楼梯加 C1/C2；有流体加 D1；E3 预览含透视）并再次运行；朝向敏感方块用 `mcgen.shapes` 助手（真楼梯用 `shapes.staircase`，居中大门用 `shapes.grand_entrance`，不要悬空装饰），在允许范围内尽量做建筑（`audit.building_density_audit` 的 E10 硬审计，配合 `allowed_mask` 限定允许区域，且不改用户结构设想），审美按 E8 十维评分表两轮迭代并传入 E9 的 building_report 交叉核对；门可选，宽大拱门默认不放门（详见 `references/architecture-rationality.md`）。
5. 用 read_image 亲自查看 `out/预览/*.png`；把 E3 检查写进审计。
6. 闸门 PASS 才交付；如实说明尚未在游戏客户端实测。
7. 大型结构（任一边 > 512 格或非空气 > 约 150 万，或用户要求）在主文件过闸门后用 `scripts/split_litematic.py` 切成多个带编号/坐标标注的投影文件，交付 `分区/`（含 `分区清单.json`、`分区说明.md`）与主文件。

原创设计；除用户提供可信底稿外，不得声称写实复刻。
''')


def parse_size(text: str):
    parts = [p.strip() for p in text.lower().replace("x", ",").split(",") if p.strip()]
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("size must be X,Y,Z")
    try:
        vals = tuple(int(p) for p in parts)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("size must contain integers") from exc
    if min(vals) <= 0:
        raise argparse.ArgumentTypeError("size values must be positive")
    return vals


def safe_file_stem(name: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", name.strip()).strip("._")
    return cleaned or "我的建筑"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Create an mc-structure-builder project skeleton")
    ap.add_argument("project_dir")
    ap.add_argument("--name", default="我的建筑")
    ap.add_argument("--size", type=parse_size, required=True, help="X,Y,Z (y=0 bottom)")
    ap.add_argument("--data-version", type=int, default=5023)
    ap.add_argument("--no-interior", action="store_true", help="the building will have no interior")
    ap.add_argument("--force", action="store_true", help="overwrite existing build.py")
    args = ap.parse_args(argv)

    dest = Path(args.project_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    build_py = dest / "build.py"
    if build_py.exists() and not args.force:
        print(f"refusing to overwrite {build_py} (use --force)")
        return 1
    sx, sy, sz = args.size
    filestem = f"{safe_file_stem(args.name)}_{sx}x{sy}x{sz}"
    build_py.write_text(BUILD_TEMPLATE.safe_substitute(
        name=args.name, sx=sx, sy=sy, sz=sz, filestem=filestem,
        skill_scripts=SKILL_SCRIPTS, data_version=args.data_version,
        has_interior=("False" if args.no_interior else "True"),
    ), encoding="utf-8")
    readme = dest / "README.md"
    if not readme.exists():
        readme.write_text(README_TEMPLATE.safe_substitute(
            name=args.name, sx=sx, sy=sy, sz=sz, data_version=args.data_version, filestem=filestem,
        ), encoding="utf-8")
    print(f"created project at {dest}")
    print(f"  {build_py}")
    print(f"  {readme}")
    print(f"next: edit build() in build.py (output: out/{filestem}.litematic), then run: python build.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
