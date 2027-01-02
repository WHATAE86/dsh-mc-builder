"""Pure-data component library catalog and safe ZIP import/export.

No code from a library archive is ever executed or imported: every file is
treated as inert JSON or PNG bytes.  All functions accept ``str`` or ``Path``
for ``root``/``zip_path``/``dest`` and return JSON-serializable data (except
``import_archive``/``export_archive`` which return ``Path`` and ``init`` which
returns ``None``).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import struct
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Iterable

ID_RE = re.compile(r"^[a-z][a-z0-9._-]{0,63}$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
KIND_RE = re.compile(r"^[a-z][a-z0-9_-]{0,47}$")
CATEGORY_RE = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

STATUSES = frozenset({"candidate", "verified", "featured", "retired"})
PUBLIC_STATUSES = frozenset({"verified", "featured"})
COMPONENT_KEYS = frozenset({
    "id", "name", "version", "category", "tags", "description",
    "status", "minDataVersion", "maxDataVersion", "recipe",
})
CATEGORIES = frozenset({
    "stairs", "entrances", "roofs", "towers", "windows", "furniture",
    "lighting", "landscape", "buildings", "bridges", "walls", "decorations",
})

MAX_LIBRARY_BYTES = 64 * 1024
MAX_CATALOG_BYTES = 2 * 1024 * 1024
MAX_COMPONENT_BYTES = 256 * 1024
MAX_RECIPE_BYTES = 192 * 1024
MAX_PNG_BYTES = 512 * 1024
MAX_PNG_DIM = 4096
MAX_ITEMS = 2048
MAX_ZIP_BYTES = 32 * 1024 * 1024
MAX_ZIP_ENTRIES = 512
MAX_ZIP_UNCOMPRESSED = 64 * 1024 * 1024
MAX_ZIP_RATIO = 120

_REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def _path(value: Any) -> Path:
    if isinstance(value, Path):
        p = value
    elif isinstance(value, str):
        p = Path(value)
    else:
        raise ValueError("path must be str or Path")
    if "\x00" in str(p):
        raise ValueError("NUL byte in path")
    return p


def _is_link(p: Path) -> bool:
    try:
        st = os.lstat(p)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    return bool(getattr(st, "st_file_attributes", 0) & _REPARSE)


def _check_ancestors(p: Path) -> None:
    """Refuse to write through a symlinked parent directory."""
    p = p.absolute()
    for parent in [p, *p.parents]:
        if parent.exists() and _is_link(parent):
            raise ValueError(f"symlink in destination path: {parent}")


def _canonical_json(obj: Any) -> bytes:
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _loads_json(raw: bytes, label: str) -> Any:
    if len(raw) > MAX_CATALOG_BYTES:
        raise ValueError(f"{label} too large")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{label} is not UTF-8") from exc
    if text.startswith("\ufeff"):
        raise ValueError(f"{label} must not have a BOM")

    def _bad(token: str) -> Any:
        raise ValueError(f"{label} has non-finite number {token}")
    try:
        return json.loads(text, parse_constant=_bad)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"{label} invalid JSON: {exc}") from exc


def _text(value: Any, label: str, *, limit: int, pattern: re.Pattern[str] | None = None) -> str:
    if not isinstance(value, str) or not value or len(value) > limit:
        raise ValueError(f"invalid {label}")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError(f"control character in {label}")
    if pattern is not None and not pattern.fullmatch(value):
        raise ValueError(f"invalid {label}: {value!r}")
    return value


def _validate_png(data: bytes, label: str = "preview") -> None:
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ValueError(f"{label} must be bytes")
    data = bytes(data)
    if len(data) > MAX_PNG_BYTES or len(data) < 24 or not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"invalid or oversized PNG: {label}")
    if data[12:16] != b"IHDR":
        raise ValueError(f"PNG missing IHDR: {label}")
    width, height = struct.unpack(">II", data[16:24])
    if width == 0 or height == 0 or width > MAX_PNG_DIM or height > MAX_PNG_DIM:
        raise ValueError(f"PNG dimensions out of range: {label}")


def _validate_meta(lib: Any) -> None:
    if not isinstance(lib, dict):
        raise ValueError("library.json must be an object")
    if set(lib) - {"schema", "id", "name", "version"}:
        raise ValueError("unknown fields in library.json")
    if lib.get("schema") != 1 or isinstance(lib.get("schema"), bool):
        raise ValueError("library.json schema must be 1")
    _text(lib.get("id"), "library.id", limit=64, pattern=ID_RE)
    if ".." in lib["id"]:
        raise ValueError("library.id must not contain '..'")
    _text(lib.get("name"), "library.name", limit=120)
    _text(lib.get("version"), "library.version", limit=32, pattern=VERSION_RE)


def _validate_index(cat: Any) -> None:
    if not isinstance(cat, dict):
        raise ValueError("catalog.json must be an object")
    if set(cat) - {"schema", "items"}:
        raise ValueError("unknown fields in catalog.json")
    if cat.get("schema") != 1 or isinstance(cat.get("schema"), bool):
        raise ValueError("catalog.json schema must be 1")
    items = cat.get("items")
    if not isinstance(items, list) or len(items) > MAX_ITEMS:
        raise ValueError("catalog.json items must be a bounded list")
    seen: set[str] = set()
    for entry in items:
        if not isinstance(entry, dict) or set(entry) != {"id", "sha256"}:
            raise ValueError("invalid catalog index entry")
        cid = _text(entry["id"], "item.id", limit=64, pattern=ID_RE)
        if ".." in cid or cid in seen:
            raise ValueError(f"invalid or duplicate item id: {cid}")
        seen.add(cid)
        _text(entry["sha256"], "item.sha256", limit=64, pattern=SHA256_RE)


def _validate_component_inner(data: Any) -> None:
    """Validate the studio-contract component schema (pure data only)."""
    if not isinstance(data, dict) or set(data) != COMPONENT_KEYS:
        raise ValueError("component must contain exactly the contract fields")
    cid = _text(data["id"], "component.id", limit=64, pattern=ID_RE)
    if ".." in cid:
        raise ValueError("component.id must not contain '..'")
    _text(data["name"], "component.name", limit=120)
    _text(data["version"], "component.version", limit=32, pattern=VERSION_RE)
    category = _text(data["category"], "component.category", limit=32, pattern=CATEGORY_RE)
    if category not in CATEGORIES:
        raise ValueError(f"unsupported category: {category}")
    if data["status"] not in STATUSES:
        raise ValueError(f"unsupported status: {data['status']}")
    tags = data["tags"]
    if not isinstance(tags, list) or len(tags) > 12:
        raise ValueError("component.tags must be a list of at most 12 strings")
    for tag in tags:
        _text(tag, "tag", limit=32)
    description = data["description"]
    if not isinstance(description, str) or len(description) > 1000:
        raise ValueError("invalid component.description")
    if any(ord(ch) < 32 and ch not in "\n\r\t" for ch in description):
        raise ValueError("control character in description")
    lo, hi = data["minDataVersion"], data["maxDataVersion"]
    for value in (lo, hi):
        if isinstance(value, bool) or not isinstance(value, int) or not (1 <= value <= 99999):
            raise ValueError("invalid data version bound")
    if lo > hi:
        raise ValueError("minDataVersion exceeds maxDataVersion")
    recipe = data["recipe"]
    if not isinstance(recipe, dict) or set(recipe) - {"kind", "params"}:
        raise ValueError("component.recipe must only have kind and params")
    _text(recipe.get("kind"), "recipe.kind", limit=48, pattern=KIND_RE)
    if not isinstance(recipe.get("params"), dict):
        raise ValueError("recipe.params must be an object")
    try:
        raw = _canonical_json(recipe)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"recipe not JSON serializable: {exc}") from exc
    if len(raw) > MAX_RECIPE_BYTES:
        raise ValueError("recipe too large")


def _validate_component(data: Any) -> None:
    _validate_component_inner(data)
    # Cross-check with the component author's validator when available.
    try:
        from . import components
    except Exception:
        return
    validate = getattr(components, "validate", None)
    if callable(validate):
        validate(data)


def _check_tree_no_links(root: Path) -> None:
    if _is_link(root):
        raise ValueError("library root must not be a symlink")
    library_json = root / "library.json"
    catalog_json = root / "catalog.json"
    for f in (library_json, catalog_json):
        if _is_link(f):
            raise ValueError(f"symlink not allowed: {f.name}")
    for dirname in ("components", "previews"):
        d = root / dirname
        if d.exists():
            if not d.is_dir() or _is_link(d):
                raise ValueError(f"invalid {dirname} directory")
            with os.scandir(d) as it:
                for entry in it:
                    if _is_link(Path(entry.path)):
                        raise ValueError(f"symlink not allowed in {dirname}/")
    with os.scandir(root) as it:
        for entry in it:
            if entry.name.startswith("."):
                continue  # e.g. .git from a repository clone; files inside are not read
            if _is_link(Path(entry.path)):
                raise ValueError(f"symlink not allowed: {entry.name}")


def _read_limited(path: Path, limit: int, label: str) -> bytes:
    if _is_link(path) or not path.is_file():
        raise ValueError(f"missing or symlinked file: {label}")
    size = path.stat().st_size
    if size > limit:
        raise ValueError(f"file too large: {label}")
    data = path.read_bytes()
    if len(data) > limit:
        raise ValueError(f"file too large: {label}")
    return data


def _validate_library_files(files: dict[str, bytes]) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, bytes]]:
    """Validate a complete in-memory library; returns (meta, items_by_id, raw_component_bytes)."""
    if "library.json" not in files or "catalog.json" not in files:
        raise ValueError("archive must contain library.json and catalog.json")
    meta = _loads_json(files["library.json"], "library.json")
    _validate_meta(meta)
    cat = _loads_json(files["catalog.json"], "catalog.json")
    _validate_index(cat)

    component_files = {k[len("components/"):-len(".json")]: k for k in files if k.startswith("components/")}
    preview_files = {k[len("previews/"):-len(".png")]: k for k in files if k.startswith("previews/")}
    indexed = {entry["id"]: entry["sha256"] for entry in cat["items"]}
    if set(component_files) != set(indexed):
        raise ValueError("catalog.json index does not match components/ files")
    if not set(preview_files) <= set(indexed):
        raise ValueError("orphan preview file")

    items: dict[str, dict[str, Any]] = {}
    raws: dict[str, bytes] = {}
    for cid, expected_sha in indexed.items():
        raw = files[component_files[cid]]
        if len(raw) > MAX_COMPONENT_BYTES:
            raise ValueError(f"component too large: {cid}")
        if hashlib.sha256(raw).hexdigest() != expected_sha:
            raise ValueError(f"sha256 mismatch for {cid}")
        data = _loads_json(raw, f"components/{cid}.json")
        _validate_component(data)
        if data["id"] != cid:
            raise ValueError(f"component id mismatch: {cid}")
        items[cid] = data
        raws[cid] = raw
    for cid, name in preview_files.items():
        _validate_png(files[name], name)
    return meta, items, raws


def _load_library(root: Path) -> tuple[dict[str, Any], dict[str, str], dict[str, dict[str, Any]], dict[str, bytes]]:
    _check_tree_no_links(root)
    if not root.is_dir():
        raise ValueError(f"library root does not exist: {root}")
    files: dict[str, bytes] = {
        "library.json": _read_limited(root / "library.json", MAX_LIBRARY_BYTES, "library.json"),
        "catalog.json": _read_limited(root / "catalog.json", MAX_CATALOG_BYTES, "catalog.json"),
    }
    components_dir = root / "components"
    if components_dir.exists():
        for p in sorted(components_dir.iterdir()):
            if p.name.startswith("."):
                continue
            files[f"components/{p.name}"] = _read_limited(p, MAX_COMPONENT_BYTES, p.name)
    previews_dir = root / "previews"
    if previews_dir.exists():
        for p in sorted(previews_dir.iterdir()):
            if p.name.startswith("."):
                continue
            files[f"previews/{p.name}"] = _read_limited(p, MAX_PNG_BYTES, p.name)
    meta, items, raws = _validate_library_files(files)
    index = {entry["id"]: entry["sha256"] for entry in _loads_json(files["catalog.json"], "catalog.json")["items"]}
    return meta, index, items, raws


def _atomic_write(path: Path, data: bytes) -> None:
    _check_ancestors(path)
    if _is_link(path):
        raise ValueError(f"refusing to overwrite symlink: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".catalog-tmp-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _write_index(root: Path, index: dict[str, str]) -> None:
    entries = [{"id": cid, "sha256": index[cid]} for cid in sorted(index)]
    _atomic_write(root / "catalog.json", _canonical_json({"schema": 1, "items": entries}))


def scan(root: Any) -> dict[str, Any]:
    """Validate and return ``{id, name, version, items: [full component dict]}``."""
    p = _path(root)
    meta, _, items, _ = _load_library(p)
    return {
        "id": meta["id"],
        "name": meta["name"],
        "version": meta["version"],
        "items": [items[cid] for cid in sorted(items)],
    }


def init(root: Any, library_id: str, name: str) -> None:
    """Create an empty private candidate library; never overwrite user files."""
    p = _path(root)
    _validate_meta({"schema": 1, "id": library_id, "name": name, "version": "1.0.0"})
    if p.exists():
        if not p.is_dir() or _is_link(p):
            raise ValueError(f"cannot init over existing path: {p}")
        if any(p.iterdir()):
            raise ValueError(f"library directory is not empty: {p}")
    _check_ancestors(p)
    p.mkdir(parents=True, exist_ok=True)
    (p / "components").mkdir(exist_ok=True)
    (p / "previews").mkdir(exist_ok=True)
    _atomic_write(p / "library.json", _canonical_json({
        "schema": 1, "id": library_id, "name": name, "version": "1.0.0",
    }))
    _atomic_write(p / "catalog.json", _canonical_json({"schema": 1, "items": []}))


def _png_bytes(png: Any) -> bytes | None:
    if png is None:
        return None
    if isinstance(png, (str, Path)):
        p = _path(png)
        if _is_link(p) or not p.is_file():
            raise ValueError("preview path is missing or a symlink")
        data = p.read_bytes()
    elif isinstance(png, (bytes, bytearray, memoryview)):
        data = bytes(png)
    else:
        raise ValueError("png must be bytes or a path")
    _validate_png(data)
    return data


def put(root: Any, component: Any, png: Any = None) -> dict[str, Any]:
    """Add a new candidate (or deduplicate an identical one); never overwrite."""
    p = _path(root)
    _, index, items, _ = _load_library(p)
    try:
        data = json.loads(json.dumps(component, ensure_ascii=False, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"component is not pure JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("component must be an object")
    data["status"] = "candidate"
    _validate_component(data)
    cid = data["id"]
    raw = _canonical_json(data)
    sha = hashlib.sha256(raw).hexdigest()
    if cid in index:
        if index[cid] == sha:
            return dict(items[cid])
        raise ValueError(f"component already exists with different content: {cid}")
    png_data = _png_bytes(png)

    target = p / "components" / f"{cid}.json"
    if target.exists() or _is_link(target):
        raise ValueError(f"component file already exists: {cid}")
    preview_target = p / "previews" / f"{cid}.png"
    if png_data is not None and (preview_target.exists() or _is_link(preview_target)):
        raise ValueError(f"preview file already exists: {cid}")

    _atomic_write(target, raw)
    try:
        if png_data is not None:
            _atomic_write(preview_target, png_data)
        new_index = dict(index)
        new_index[cid] = sha
        _write_index(p, new_index)
    except BaseException:
        # Keep the library consistent: remove files added by this failed put.
        try:
            target.unlink()
        except OSError:
            pass
        if png_data is not None:
            try:
                preview_target.unlink()
            except OSError:
                pass
        raise
    return data


def review(root: Any, cid: str, status: str) -> dict[str, Any]:
    """Change a component's status and synchronize its sha256 in the index."""
    p = _path(root)
    if status not in STATUSES:
        raise ValueError(f"invalid status: {status!r}")
    _text(cid, "component.id", limit=64, pattern=ID_RE)
    _, index, items, originals = _load_library(p)
    if cid not in index:
        raise ValueError(f"unknown component: {cid}")
    updated = dict(items[cid])
    if updated["status"] == status:
        return updated
    updated["status"] = status
    _validate_component(updated)
    raw = _canonical_json(updated)
    sha = hashlib.sha256(raw).hexdigest()
    _atomic_write(p / "components" / f"{cid}.json", raw)
    new_index = dict(index)
    new_index[cid] = sha
    try:
        _write_index(p, new_index)
    except BaseException:
        _atomic_write(p / "components" / f"{cid}.json", originals[cid])
        raise
    return updated


def _is_safe_entry_name(name: str) -> bool:
    if not name or "\x00" in name or "\\" in name:
        return False
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        return False
    parts = name.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return False
    return True


def _allowed_relative(name: str) -> bool:
    if name in ("library.json", "catalog.json"):
        return True
    if name.startswith("components/"):
        rest = name[len("components/"):]
        return rest.endswith(".json") and bool(ID_RE.fullmatch(rest[:-5])) and ".." not in rest
    if name.startswith("previews/"):
        rest = name[len("previews/"):]
        return rest.endswith(".png") and bool(ID_RE.fullmatch(rest[:-4])) and ".." not in rest
    return False


def _read_zip_files(zip_path: Path) -> dict[str, bytes]:
    if _is_link(zip_path) or not zip_path.is_file():
        raise ValueError(f"archive not found: {zip_path}")
    if zip_path.stat().st_size > MAX_ZIP_BYTES:
        raise ValueError("archive too large")
    entries: dict[str, bytes] = {}
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise ValueError("too many archive entries")
            total = 0
            for info in infos:
                if info.flag_bits & 0x1:
                    raise ValueError("encrypted archive entry is not allowed")
                if not _is_safe_entry_name(info.filename.rstrip("/")):
                    raise ValueError(f"unsafe archive path: {info.filename}")
                if info.create_system == 3:  # Unix-created entry: check mode file type
                    mode = info.external_attr >> 16
                    file_type = stat.S_IFMT(mode)
                    if file_type and file_type not in (stat.S_IFREG, stat.S_IFDIR):
                        raise ValueError(f"non-regular or symlink archive entry: {info.filename}")
                if info.filename.endswith("/"):
                    continue
                name = info.filename
                if name in entries:
                    raise ValueError(f"duplicate archive entry: {name}")
                if info.file_size > MAX_CATALOG_BYTES or info.file_size > MAX_ZIP_UNCOMPRESSED - total:
                    raise ValueError("archive entry too large")
                if info.compress_size and info.file_size > 4096 and info.file_size // info.compress_size > MAX_ZIP_RATIO:
                    raise ValueError("suspicious compression ratio")
                expected_limit = (
                    MAX_PNG_BYTES if name.endswith(".png") else
                    MAX_COMPONENT_BYTES if "/components/" in name else MAX_CATALOG_BYTES
                )
                if info.file_size > expected_limit:
                    raise ValueError(f"archive entry too large: {name}")
                with zf.open(info, "r") as fh:
                    data = fh.read(expected_limit + 1)
                if len(data) != info.file_size or len(data) > expected_limit:
                    raise ValueError(f"corrupt or oversized archive entry: {name}")
                total += len(data)
                if total > MAX_ZIP_UNCOMPRESSED:
                    raise ValueError("archive uncompressed size too large")
                entries[name] = data
    except zipfile.BadZipFile as exc:
        raise ValueError(f"invalid ZIP archive: {exc}") from exc

    # GitHub archives wrap the library in one extra top-level directory.
    top = {name.split("/")[0] for name in entries}
    if "library.json" in top:
        prefix = ""
    elif len(top) == 1 and all(len(name.split("/")) >= 2 for name in entries):
        prefix = next(iter(top)) + "/"
    else:
        raise ValueError("archive has no library root or ambiguous top-level folders")
    files: dict[str, bytes] = {}
    for name, data in entries.items():
        if prefix and not name.startswith(prefix):
            raise ValueError("ambiguous archive root")
        rel = name[len(prefix):]
        if rel in ("README.md", "LICENSE", ".gitattributes"):
            continue  # Repository metadata is never installed into a data library.
        if not _allowed_relative(rel):
            raise ValueError(f"disallowed archive file: {rel}")
        files[rel] = data
    return files


def import_archive(zip_path: Any, dest: Any) -> Path:
    """Validate a ZIP (including GitHub one-level wrappers) and install it atomically."""
    z = _path(zip_path)
    d = _path(dest)
    files = _read_zip_files(z)
    _validate_library_files(files)  # full validation before touching the filesystem
    _check_ancestors(d)
    if d.exists():
        if not d.is_dir() or _is_link(d) or any(d.iterdir()):
            raise ValueError(f"destination exists and is not empty: {d}")
    d.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".catalog-import-", dir=str(d.parent)))
    try:
        for rel, data in sorted(files.items()):
            target = stage / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            _atomic_write(target, data)
        if d.exists():
            d.rmdir()
        os.replace(stage, d)
    except BaseException:
        if stage.exists():
            for child in sorted(stage.rglob("*"), key=lambda p: len(p.parts), reverse=True):
                if child.is_file():
                    child.unlink()
                elif child.is_dir():
                    child.rmdir()
            stage.rmdir()
        raise
    return d


def export_archive(root: Any, zip_path: Any, *, public_only: bool = True) -> Path:
    """Export whitelisted library files only (by default verified/featured)."""
    p = _path(root)
    out = _path(zip_path)
    meta, index, items, raws = _load_library(p)
    statuses = PUBLIC_STATUSES if public_only else STATUSES
    selected = [cid for cid in sorted(items) if items[cid]["status"] in statuses]
    files: dict[str, bytes] = {
        "library.json": _canonical_json(meta),
        "catalog.json": _canonical_json({
            "schema": 1,
            "items": [{"id": cid, "sha256": index[cid]} for cid in selected],
        }),
    }
    for cid in selected:
        files[f"components/{cid}.json"] = raws[cid]
        preview = p / "previews" / f"{cid}.png"
        if preview.is_file() and not _is_link(preview):
            files[f"previews/{cid}.png"] = _read_limited(preview, MAX_PNG_BYTES, preview.name)
    _check_ancestors(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".catalog-export-", suffix=".zip", dir=str(out.parent))
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp_name, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel, data in sorted(files.items()):
                zf.writestr(rel, data)
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, out)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return out


def search(
    roots: Iterable[Any],
    query: str = "",
    *,
    data_version: int | None = None,
    limit: int = 8,
    category: str | None = None,
) -> list[dict[str, Any]]:
    """Cross-library short summaries of verified/featured components (no recipe)."""
    if isinstance(roots, (str, Path)):
        roots = [roots]
    if isinstance(data_version, bool) or (data_version is not None and not isinstance(data_version, int)):
        raise ValueError("data_version must be int or None")
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("limit must be an int")
    if limit <= 0:
        return []
    tokens = (query or "").lower().split()
    results: list[dict[str, Any]] = []
    for root in roots:
        try:
            lib = scan(root)
        except (ValueError, OSError):
            continue
        for item in lib["items"]:
            if item["status"] not in PUBLIC_STATUSES:
                continue
            if category is not None and item["category"] != category:
                continue
            if data_version is not None and not (item["minDataVersion"] <= data_version <= item["maxDataVersion"]):
                continue
            haystack = " ".join([
                lib["id"], lib["name"], item["id"], item["name"],
                item["category"], item["description"], " ".join(item["tags"]),
            ]).lower()
            if not all(token in haystack for token in tokens):
                continue
            results.append({
                "library": lib["id"],
                "id": item["id"],
                "name": item["name"],
                "version": item["version"],
                "category": item["category"],
                "status": item["status"],
                "tags": list(item["tags"]),
                "description": item["description"],
                "minDataVersion": item["minDataVersion"],
                "maxDataVersion": item["maxDataVersion"],
            })
    results.sort(key=lambda d: (d["library"], d["id"]))
    return results[:limit]
