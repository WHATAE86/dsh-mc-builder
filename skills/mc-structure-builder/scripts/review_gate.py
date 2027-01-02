#!/usr/bin/env python3
"""交付审查闸门：对最终结构文件和审计证据做一次独立的闭环检查。

Usage:
    python review_gate.py <结构文件.litematic> [--data-version 5023] [--size X,Y,Z]
        [--audit 审计报告.json] [--preview 预览] [--out 交付审查报告.json]
        [--require C1,C2] [--no-interior]

Exit code 0 = PASS (允许交付), 1 = FAIL (禁止交付).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcgen import validate_litematic, audit, quality  # noqa: E402

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

DEFAULT_REQUIRED = ("A1", "B1", "B3", "B5", "C5", "C6", "C7", "C8", "E5", "E6", "E7", "E8", "E9", "E10")
# format, support, roof support, no floating decorations, orientation, walkability, stair realism, entrances,
# polish, originality, site coverage, aesthetic rubric, deterministic massing/shape audit, building density/count


def parse_size(text: str):
    parts = [p.strip() for p in text.lower().replace("x", ",").split(",") if p.strip()]
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("size must be X,Y,Z")
    try:
        return tuple(int(p) for p in parts)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("size must contain integers") from exc


def run_gate(litematic, *, data_version=None, expected_size=None, audit_path=None,
             preview_dir=None, require=(), no_interior=False, out=None, quiet=False, legacy=False):
    """Run the delivery gate. Returns the report dict; report['ok'] is the verdict."""
    lite = Path(litematic).resolve()
    audit_p = Path(audit_path).resolve() if audit_path else lite.parent / "审计报告.json"
    preview_p = Path(preview_dir).resolve() if preview_dir else lite.parent / "预览"
    out_p = Path(out).resolve() if out else lite.parent / "交付审查报告.json"

    gate_checks = []
    failures = []

    def gate(name, ok, detail):
        ok = bool(ok)
        gate_checks.append({"name": name, "ok": ok, "detail": detail})
        if not quiet:
            print(("[PASS] " if ok else "[FAIL] ") + name + " — " + detail)
        if not ok:
            failures.append(f"{name}: {detail}")
        return ok

    # G1 format validation
    if lite.is_file():
        fmt = validate_litematic(str(lite), data_version=data_version, expected_size=expected_size)
    else:
        fmt = {"ok": False, "errors": [f"file not found: {lite}"], "warnings": []}
    sha = fmt.get("sha256")
    gate("G1_format_valid", fmt.get("ok") is True,
         "format ok" if fmt.get("ok") else "; ".join(fmt.get("errors", ["invalid"])))

    # G2/G3/G4 audit report, all pass, sha matches the final file
    audit_rep = None
    if audit_p.is_file():
        try:
            audit_rep = json.loads(audit_p.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            audit_rep = None
            gate("G2_audit_report_present", False, f"{audit_p.name} unreadable: {exc}")
        else:
            gate("G2_audit_report_present", True, str(audit_p))
    else:
        gate("G2_audit_report_present", False, f"missing {audit_p}")
    checks_list = audit_rep.get("checks", []) if isinstance(audit_rep, dict) else []
    if not isinstance(checks_list, list):
        checks_list = []
    passed_checks = [c for c in checks_list if isinstance(c, dict) and c.get("ok") is True]
    all_ok = bool(checks_list) and bool(isinstance(audit_rep, dict) and audit_rep.get("ok") is True) \
        and len(passed_checks) == len(checks_list)
    gate("G3_audit_all_pass", all_ok,
         f"{len(passed_checks)}/{len(checks_list)} checks passed"
         + ("" if isinstance(audit_rep, dict) else " (no audit report)"))
    audit_sha = audit_rep.get("sha256") if isinstance(audit_rep, dict) else None
    gate("G4_audit_matches_final_file", bool(sha) and audit_sha == sha,
         "audit sha256 matches final file" if audit_sha == sha and sha
         else f"audit sha256={audit_sha!r} final={sha!r}")

    # G5 required check ids
    passed_ids = {str(c.get("id")) for c in passed_checks if c.get("id") is not None}
    required = set(DEFAULT_REQUIRED) | {str(x) for x in (require or ()) if str(x)}
    modern = isinstance(audit_rep,dict) and audit_rep.get('schema') == 'mcgen/2'
    if modern:
        required.add('E3')
        if no_interior:
            required.discard('C6')
        else:
            required.add('C1')
    water_present = False
    fluid_present = False
    if fmt.get("ok"):
        for region in fmt["summary"]["regions"].values():
            for state, count in region.get("counts_by_state", {}).items():
                if count and (state == "minecraft:water" or state.startswith("minecraft:water[")):
                    water_present = True
                if count and (state.split("[", 1)[0] in ("minecraft:water", "minecraft:lava")):
                    fluid_present = True
    if fluid_present:
        required.add("D1")
    if not no_interior:
        required.add("C3")
    missing = sorted(required - passed_ids)
    gate("G5_required_checks_passed", not missing,
         f"required={sorted(required)}" + (f"; missing={missing}" if missing else ""))

    # G6 previews exist
    previews = []
    if preview_p.is_dir():
        previews = sorted(str(p) for p in preview_p.glob("*.png"))
    gate("G6_previews_present", len(previews) >= 2,
         f"{len(previews)} PNG in {preview_p}" if preview_p.is_dir() else f"missing preview dir {preview_p}")

    if modern:
        # Never trust summaries, a copied PASS, or the preview count alone.
        try:
            plan = audit_rep['plan']
            if plan['interior'] is not (not no_interior):
                raise ValueError('内饰设置与审计不一致')
            hashes = audit_rep['previews']
            if not {'总览.png','俯视平面.png','正面立面.png','右侧立面.png','透视_入口.png','透视_内部.png','透视_整体.png'} <= hashes.keys() or len(hashes)<8:
                raise ValueError('预览证据不足')
            for name, expected in hashes.items():
                if Path(name).name != name or not name.endswith('.png') or quality.digest(preview_p/name) != expected:
                    raise ValueError('预览已变化: '+name)
            keyed = {c['id']:c for c in checks_list if isinstance(c,dict)}
            if len(keyed)!=len(checks_list):
                raise ValueError('重复检查编号')
            if ('baseline' in plan) != ('REF' in keyed):
                raise ValueError('同题对照登记与结果不一致')
            actual = quality.replay(lite,fmt,plan,not no_interior)
            actual = json.loads(json.dumps(actual,allow_nan=False))
            for check in actual:
                if not check['ok'] or keyed.get(check['id']) != check:
                    raise ValueError(check['id']+' 与成品复算结果不符或未通过')
            if any(not str(keyed[i]['detail']).strip() for i in ('E5','E6')):
                raise ValueError('缺设计改动或来源说明')
        except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError) as exc:
            gate('G7_replay',False,str(exc)[:240])
        else:
            gate('G7_replay',True,'基于主文件及登记范围复算通行、支承、入口和设计指标，预览哈希匹配')
        result = dict(title='交付审查报告',file=str(lite),sha256=sha,ok=not failures,checks=gate_checks,
                      failures=failures,required_check_ids=sorted(required),interior_required=not no_interior,
                      preview_files=previews,audit_report=str(audit_p),format_validation=fmt,
                      water_present=water_present,fluid_present=fluid_present,mode='mcgen/2')
        out_p.parent.mkdir(parents=True, exist_ok=True)
        quality.store(out_p,result)
        if not quiet:
            print('REVIEW GATE PASS' if result['ok'] else 'REVIEW GATE FAIL')
        return result

    # Pre-0.8 reports are not replayable; only explicitly requested archival checks use them.
    if not legacy:
        gate('G7_schema',False,'缺少 mcgen/2 计划，不能从成品复算。旧版报告仅供 --legacy 归档核对。')
        result = dict(ok=False,checks=gate_checks,failures=failures,mode='missing-plan',file=str(lite))
        out_p.parent.mkdir(parents=True, exist_ok=True)
        quality.store(out_p,result)
        return result
    if isinstance(audit_rep,dict) and ('schema' in audit_rep or 'plan' in audit_rep or 'previews' in audit_rep):
        gate('G7_schema',False,'无效的报告版本；请重新生成')
    # Legacy scorecard only: this is not an independent geometry check.
    rubric_fail = []
    e8_entry = next((c for c in checks_list if isinstance(c, dict) and str(c.get("id")) == "E8"), None)
    e8_data = e8_entry.get("data") if isinstance(e8_entry, dict) else None
    if not isinstance(e8_data, dict):
        rubric_fail.append("E8 data missing")
    else:
        sc = e8_data.get("scores") if isinstance(e8_data.get("scores"), dict) else {}
        ev = e8_data.get("evidence") if isinstance(e8_data.get("evidence"), dict) else {}
        for dim in audit.AESTHETIC_DIMENSIONS:
            if dim not in sc:
                rubric_fail.append(f"missing score {dim}")
            elif not isinstance(sc[dim], int) or not 1 <= sc[dim] <= 5:
                rubric_fail.append(f"score {dim} not int 1..5")
            if not str(ev.get(dim, "")).strip():
                rubric_fail.append(f"missing evidence {dim}")
        vals = [sc[d] for d in audit.AESTHETIC_DIMENSIONS if isinstance(sc.get(d), int) and 1 <= sc[d] <= 5]
        if vals:
            avg = sum(vals) / len(vals)
            if min(vals) < 3:
                rubric_fail.append(f"min score {min(vals)} < 3")
            if avg < 4.0:
                rubric_fail.append(f"average {avg:.2f} < 4.0")
        obj = e8_data.get("objective") if isinstance(e8_data.get("objective"), dict) else None
        if not isinstance(obj, dict) or obj.get("missing"):
            rubric_fail.append("E8 objective missing (必须传入 building_report 做客观交叉核对)")
        else:
            if not obj.get("ok"):
                rubric_fail.append("E8 objective.ok is not true")
            if int(obj.get("main_buildings", 0)) < 1:
                rubric_fail.append("E8 objective.main_buildings < 1")
            if int(obj.get("boxy_buildings", 0)) != 0:
                rubric_fail.append(f"E8 objective boxy_buildings={obj.get('boxy_buildings')} != 0")
            if int(obj.get("flat_facade_buildings", 0)) != 0:
                rubric_fail.append(f"E8 objective flat_facade_buildings={obj.get('flat_facade_buildings')} != 0")
            if int(obj.get("repetitive_pairs", 0)) != 0:
                rubric_fail.append(f"E8 objective repetitive_pairs={obj.get('repetitive_pairs')} != 0")
        if e8_data.get("objective_ok") is not True:
            rubric_fail.append("E8 objective_ok is not true")
        inc = e8_data.get("inconsistencies")
        if isinstance(inc, list) and inc:
            rubric_fail.append("E8 inconsistent: " + "; ".join(str(x) for x in inc[:3]))
    gate("G7_aesthetic_rubric", not rubric_fail,
         "E8: 10 dimensions scored with evidence, min>=3, average>=4.0; objective cross-check passed" if not rubric_fail
         else "; ".join(rubric_fail[:8]))

    # G8 deterministic massing/shape audit (E9): must be present with real non-boxy metrics
    geo_fail = []
    e9_entry = next((c for c in checks_list if isinstance(c, dict) and str(c.get("id")) == "E9"), None)
    e9_data = e9_entry.get("data") if isinstance(e9_entry, dict) else None
    if not isinstance(e9_data, dict):
        geo_fail.append("E9 data missing")
    else:
        if e9_data.get("ok") is not True or int(e9_data.get("problems", 1)) != 0:
            geo_fail.append(f"E9 problems={e9_data.get('problems')} (must be 0)")
        if int(e9_data.get("main_buildings", 0)) < 1:
            geo_fail.append("E9 main_buildings < 1 (no buildings registered)")
        if int(e9_data.get("boxy_buildings", 0)) != 0:
            geo_fail.append(f"E9 boxy_buildings={e9_data.get('boxy_buildings')} != 0")
        if int(e9_data.get("flat_facade_buildings", 0)) != 0:
            geo_fail.append(f"E9 flat_facade_buildings={e9_data.get('flat_facade_buildings')} != 0")
        if int(e9_data.get("repetitive_pairs", 0)) != 0:
            geo_fail.append(f"E9 repetitive_pairs={e9_data.get('repetitive_pairs')} != 0")
        if not isinstance(e9_data.get("buildings"), list) or not e9_data.get("buildings"):
            geo_fail.append("E9 buildings list missing")
    gate("G8_geometry_audit", not geo_fail,
         "E9: registered main buildings are non-boxy, facades have >=2 depth, no clone shapes" if not geo_fail
         else "; ".join(geo_fail[:8]))

    # G9 building density/count audit (E10): enough buildings within the allowed buildable area
    dens_fail = []
    e10_entry = next((c for c in checks_list if isinstance(c, dict) and str(c.get("id")) == "E10"), None)
    e10_data = e10_entry.get("data") if isinstance(e10_entry, dict) else None
    if not isinstance(e10_data, dict):
        dens_fail.append("E10 data missing")
    else:
        if e10_data.get("ok") is not True or int(e10_data.get("problems", 1)) != 0:
            dens_fail.append(f"E10 problems={e10_data.get('problems')} (must be 0)")
        if int(e10_data.get("land_area", 0)) <= 0 or int(e10_data.get("built_area", 0)) <= 0:
            dens_fail.append("E10 land_area/built_area missing or zero")
        tr = float(e10_data.get("target_built_ratio", 0.30) or 0.30)
        br = float(e10_data.get("built_ratio", 0.0) or 0.0)
        if br < tr:
            dens_fail.append(f"E10 built_ratio={br:.3f} < {tr:.2f}")
        if int(e10_data.get("building_count", 0)) < int(e10_data.get("min_buildings", 1)):
            dens_fail.append(f"E10 building_count={e10_data.get('building_count')} < min_buildings={e10_data.get('min_buildings')}")
    gate("G9_building_density", not dens_fail,
         "E10: building footprint ratio and building count meet density targets within allowed land" if not dens_fail
         else "; ".join(dens_fail[:8]))

    report = {
        "mode": "legacy-report-only",
        "title": "交付审查报告",
        "file": str(lite),
        "sha256": sha,
        "ok": not failures,
        "failures": failures,
        "checks": gate_checks,
        "required_check_ids": sorted(required),
        "water_present": water_present,
        "fluid_present": fluid_present,
        "aesthetic_rubric_ok": not rubric_fail,
        "geometry_audit_ok": not geo_fail,
        "building_density_ok": not dens_fail,
        "interior_required": not no_interior,
        "preview_files": previews,
        "audit_report": str(audit_p),
        "format_validation": fmt,
    }
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if not quiet:
        print(("LEGACY REPORT PASS" if report["ok"] else "REVIEW GATE FAIL") + f" -> {out_p}")
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="交付审查闸门：格式 + 审计证据 + 必备检查 + 预览")
    ap.add_argument("litematic")
    ap.add_argument('--legacy', action='store_true', help='仅检查旧报告，不能替代新版交付验收')
    ap.add_argument("--data-version", type=int, default=None, help="expected MinecraftDataVersion, e.g. 5023")
    ap.add_argument("--size", type=parse_size, default=None, help="expected EnclosingSize X,Y,Z")
    ap.add_argument("--audit", default=None, help="审计报告.json (default: alongside the litematic)")
    ap.add_argument("--preview", default=None, help="预览 directory (default: alongside the litematic)")
    ap.add_argument("--out", default=None, help="交付审查报告.json output path")
    ap.add_argument("--require", action="append", default=[],
                    help="extra required check ids, comma separated (e.g. --require C1,C2)")
    ap.add_argument("--no-interior", action="store_true", help="structure has no interior: C3 not required")
    args = ap.parse_args(argv)
    require = []
    for item in args.require:
        require.extend(part.strip() for part in item.split(",") if part.strip())
    report = run_gate(
        args.litematic, data_version=args.data_version, expected_size=args.size,
        audit_path=args.audit, preview_dir=args.preview, require=require,
        no_interior=args.no_interior, out=args.out, legacy=args.legacy,
    )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
