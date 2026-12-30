#!/usr/bin/env python3
"""轻量风格记忆：记录用户建过的风格关键词，保持多样性、避免重复。

请把记忆当作**背景参考**而不是默认推荐：每次开场仍应给出均衡覆盖多种风格的选项，
不要一推荐就是用户上次提过的风格。最多保存 24 条，每条只有几个短字段。

Usage:
    python style_memory.py list [--limit 8]
    python style_memory.py remember --name "哥特式小教堂" [--kind 教堂] [--tags "尖拱,玫瑰窗"]
        [--palette "白石,铜绿,金"] [--notes "一句话特征"] [--size "120x140x180"]
    python style_memory.py forget [--name "哥特式小教堂"] [--all]
    python style_memory.py path
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

MAX_ENTRIES = 24
REL = Path(".dsh") / "mc-builder" / "style-memory.json"


def _home_store() -> Path:
    dsh_home = os.environ.get("DSH_HOME") or str(Path.home() / ".dsh")
    return Path(dsh_home) / "mc-builder" / "style-memory.json"


def _workspace_store() -> Path:
    return Path.cwd() / REL


def _env_store() -> Path | None:
    p = os.environ.get("MC_STYLE_MEMORY")
    return Path(p) if p else None


def read_paths() -> list[Path]:
    env = _env_store()
    if env:
        return [env]
    paths: list[Path] = []
    for p in (_workspace_store(), _home_store()):
        if p not in paths:
            paths.append(p)
    return paths


def all_existing_or_candidate_paths() -> list[Path]:
    env = _env_store()
    if env:
        return [env]
    paths: list[Path] = []
    for p in (_workspace_store(), _home_store()):
        if p not in paths:
            paths.append(p)
    return paths


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            return {"version": 1, "entries": [e for e in data["entries"] if isinstance(e, dict)]}
    except FileNotFoundError:
        pass
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] 忽略无法读取的记忆文件 {path}: {exc}", file=sys.stderr)
    return {"version": 1, "entries": []}


def _write_target() -> Path:
    """Prefer the user-level store (survives across projects); fall back to the workspace."""
    env = _env_store()
    if env:
        return env
    return _home_store()


def _save(store_path: Path, data: dict) -> Path:
    """Write `data` to store_path; if denied, fall back to the workspace store."""
    candidates = [store_path]
    ws = _workspace_store()
    if ws not in candidates:
        candidates.append(ws)
    last_exc: Exception | None = None
    for path in candidates:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, path)
            return path
        except OSError as exc:  # sandbox denied, read-only, ...
            last_exc = exc
            continue
    raise SystemExit(f"无法写入风格记忆（{store_path} 与工作区均不可写）：{last_exc}")


def _split(text: str | None) -> list[str]:
    if not text:
        return []
    return [part.strip() for part in text.replace("，", ",").split(",") if part.strip()]


def load_entries() -> list[dict]:
    merged: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for path in read_paths():
        for e in _load(path)["entries"]:
            key = (str(e.get("name", "")), str(e.get("kind", "")))
            if not key[0] or key in seen:
                continue
            seen.add(key)
            merged.append(e)
    return merged


def cmd_list(args) -> int:
    entries = load_entries()
    if not entries:
        print("（暂无风格记忆）")
        return 0
    entries = sorted(entries, key=lambda e: e.get("built_at", ""), reverse=True)[: args.limit]
    print(f"风格记忆（最近 {len(entries)} 条，最多保存 {MAX_ENTRIES} 条；仅作背景参考，不要当默认推荐）：")
    for e in entries:
        parts = [e.get("name", "?")]
        if e.get("kind"):
            parts.append(f"类型={e['kind']}")
        if e.get("tags"):
            parts.append("关键词=" + "、".join(e["tags"]))
        if e.get("palette"):
            parts.append("配色=" + "、".join(e["palette"]))
        if e.get("size"):
            parts.append(f"尺寸={e['size']}")
        if e.get("notes"):
            parts.append("备注=" + e["notes"])
        if e.get("built_at"):
            parts.append("时间=" + str(e["built_at"])[:10])
        print("- " + " | ".join(parts))
    print("提示：开场请给出覆盖多种风格的均衡选项；不要把历史风格放在第一位或设为推荐，除非用户明确要求“按以前偏好”。")
    return 0


def cmd_remember(args) -> int:
    name = (args.name or "").strip()
    if not name:
        print("--name 不能为空", file=sys.stderr)
        return 2
    entry = {
        "name": name[:60],
        "kind": (args.kind or "").strip()[:40],
        "tags": _split(args.tags)[:6],
        "palette": _split(args.palette)[:6],
        "notes": (args.notes or "").strip()[:160],
        "size": (args.size or "").strip()[:32],
        "built_at": _dt.datetime.now().isoformat(timespec="seconds"),
    }
    target = _write_target()
    # merge with what already lives in the write target (or any readable store if target is new)
    data = {"version": 1, "entries": []}
    if target.exists():
        data = _load(target)
    else:
        data["entries"] = load_entries()
    entries = [e for e in data["entries"] if not (e.get("name") == entry["name"] and e.get("kind", "") == entry["kind"])]
    entries.append(entry)
    # keep the most recent MAX_ENTRIES
    entries = sorted(entries, key=lambda e: e.get("built_at", ""))[-MAX_ENTRIES:]
    data["entries"] = entries
    saved = _save(target, data)
    print(f"已记住：{entry['name']}（共 {len(entries)} 条，保存在 {saved}）")
    return 0


def cmd_forget(args) -> int:
    removed = 0
    for path in all_existing_or_candidate_paths():
        if not path.exists():
            continue
        data = _load(path)
        before = len(data["entries"])
        if args.all:
            data["entries"] = []
        else:
            if not args.name:
                print("请指定 --name 或 --all", file=sys.stderr)
                return 2
            data["entries"] = [e for e in data["entries"] if e.get("name") != args.name]
        removed += before - len(data["entries"])
        if before != len(data["entries"]):
            try:
                _save(path, data)
            except SystemExit as exc:
                print(str(exc), file=sys.stderr)
                return 1
    print(f"已删除 {removed} 条风格记忆" + ("（全部）" if args.all else ""))
    return 0


def cmd_path(_args) -> int:
    for p in all_existing_or_candidate_paths():
        print(f"{p}{'' if p.exists() else '  (不存在)'}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="轻量风格记忆（背景参考，不做推荐偏向）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="列出最近的风格记忆")
    p_list.add_argument("--limit", type=int, default=8)
    p_list.set_defaults(func=cmd_list)

    p_rem = sub.add_parser("remember", help="追加/更新一条风格记忆")
    p_rem.add_argument("--name", required=True)
    p_rem.add_argument("--kind", default="")
    p_rem.add_argument("--tags", default="")
    p_rem.add_argument("--palette", default="")
    p_rem.add_argument("--notes", default="")
    p_rem.add_argument("--size", default="")
    p_rem.set_defaults(func=cmd_remember)

    p_forget = sub.add_parser("forget", help="删除风格记忆")
    p_forget.add_argument("--name", default="")
    p_forget.add_argument("--all", action="store_true")
    p_forget.set_defaults(func=cmd_forget)

    p_path = sub.add_parser("path", help="显示记忆文件路径")
    p_path.set_defaults(func=cmd_path)

    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
