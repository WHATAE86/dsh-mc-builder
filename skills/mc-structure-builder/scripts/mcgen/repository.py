"""Safe GitHub synchronization for pure-data MC component libraries.

Public API (all return JSON-serializable dicts with ``message``; failures raise
ValueError or RuntimeError)::

    check(root, url)             inspect remote compatibility without touching root
    clone(url, dest)             clone whitelisted data into a fresh directory
    pull(root, url=None)         clean fast-forward of whitelisted data
    publish(root, url=None)      push validated verified/featured data, never force
    history(root)                list remote commits as [{"id", "title"}]
    restore(root, revision)      roll back whitelisted data to a remote commit

Safety model
------------
* Only ``https://github.com/owner/name.git`` is accepted; no credentials, SSH,
  local paths, query strings or fragments.
* Git runs non-interactively with system/global config ignored, workspace
  credential helpers reset, hooks disabled and no working-tree checkout. Trees
  are read with ``ls-tree``/``cat-file`` plumbing, so gitattributes filters,
  smudge commands and repository hooks are never executed.
* On Windows, the Git-for-Windows bundled Git Credential Manager is resolved
  from trusted Git installation directories and enabled explicitly with
  ``GCM_INTERACTIVE=never``; credentials are never read or queried by this
  module. On other platforms, use ``configure_credential_helper()`` to opt into
  a trusted system helper (``osxkeychain``/``libsecret`` or an absolute path).
* Only whitelisted pure-data files are transferred: ``library.json``,
  ``catalog.json``, ``components/<id>.json``, ``previews/<id>.png``.
  Everything else (candidates, preferences, ``.git``, ``.mc-sync.json``, code)
  is ignored and never uploaded or deleted.
* Remote trees are bounded by entry count and total byte caps, and links or
  submodules are rejected before any blob is read.
* Publishing forbids non-fast-forward pushes and requires the local library to
  be based on the remote HEAD recorded at clone/pull time.
* Pull/restore refuse to overwrite local whitelist changes and never delete
  local candidate files or other user data.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path
from typing import Any

_ID_RE = re.compile(r"^[a-z][a-z0-9._-]{0,63}$")
_URL_RE = re.compile(
    r"^https://github\.com/([A-Za-z0-9][A-Za-z0-9-]{0,38})/"
    r"([A-Za-z0-9][A-Za-z0-9._-]{0,99})\.git$"
)
_SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_HEX64_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_MAX_PREVIEW = 512 * 1024
_MAX_JSON = 2 * 1024 * 1024
_MAX_REMOTE_ENTRIES = 1000
_MAX_REMOTE_BYTES = 16 * 1024 * 1024
_MAX_TREE_BYTES = 2 * 1024 * 1024
_REPARSE_FLAG = 0x400
_TRUSTED_HELPER_NAMES = frozenset({"osxkeychain", "libsecret"})
_GCM_RELATIVE_PATHS = (
    "mingw64/libexec/git-core/git-credential-manager.exe",
    "mingw64/libexec/git-core/git-credential-manager-core.exe",
    "ucrt64/libexec/git-core/git-credential-manager.exe",
    "ucrt64/libexec/git-core/git-credential-manager-core.exe",
    "usr/libexec/git-core/git-credential-manager.exe",
    "usr/libexec/git-core/git-credential-manager-core.exe",
    "ucrt64/bin/git-credential-manager.exe",
    "mingw64/bin/git-credential-manager.exe",
    "cmd/git-credential-manager.exe",
    "bin/git-credential-manager.exe",
)
_EXPLICIT_HELPER: str | None = None
_PUBLIC_STATUS = frozenset({"verified", "featured"})
_SYNC_FILE = ".mc-sync.json"
_HISTORY_LIMIT = 50
_GIT_TIMEOUT = 180

__all__ = [
    "check", "clone", "pull", "publish", "history", "restore",
    "configure_credential_helper", "credential_helper_info",
]


# --------------------------------------------------------------------------- #
# Input validation and git execution
# --------------------------------------------------------------------------- #

def _path(value: Any, label: str = "path") -> Path:
    if isinstance(value, Path):
        return value
    if isinstance(value, str) and value.strip() and "\x00" not in value:
        return Path(value)
    raise ValueError(f"invalid {label}: expected a non-empty path")


def _validate_url(url: Any) -> str:
    if not isinstance(url, str):
        raise ValueError("invalid GitHub URL: expected https://github.com/owner/name.git")
    candidate = url.strip()
    if candidate != url or not _URL_RE.fullmatch(candidate):
        raise ValueError("only https://github.com/owner/name.git URLs are allowed")
    name = _URL_RE.fullmatch(candidate).group(2)
    if ".." in name or name.endswith("."):
        raise ValueError("invalid GitHub repository name")
    return candidate


def _is_link(p: Path) -> bool:
    try:
        st = os.lstat(p)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    return bool(getattr(st, "st_file_attributes", 0) & _REPARSE_FLAG)


def _check_no_link_parents(p: Path) -> None:
    for parent in [p, *p.parents]:
        if _is_link(parent):
            raise ValueError(f"symlink or reparse point not allowed: {parent}")


def _safe_helper_path(helper: str) -> str:
    """Validate and normalize an absolute helper executable path."""
    p = Path(helper)
    if not p.is_absolute() or _is_link(p) or not p.is_file() or not os.access(p, os.X_OK):
        raise ValueError("credential helper must be an existing executable absolute path")
    normalized = str(p.resolve()).replace("\\", "/")
    if any(c in normalized for c in '"\'`$;&|<>\n\r\x00'):
        raise ValueError("credential helper path contains unsafe characters")
    return normalized


def _git_exec_path() -> Path | None:
    env = _git_env()
    try:
        proc = subprocess.run(
            ["git", "--exec-path"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=env, timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    out = proc.stdout.decode("utf-8", "replace").strip()
    return Path(out).resolve() if proc.returncode == 0 and out else None


def _git_install_roots() -> list[Path]:
    roots: list[Path] = []

    def add(p: Path | None) -> None:
        if p is not None and p.is_dir() and p not in roots:
            roots.append(p)

    git_exe = shutil.which("git")
    if git_exe:
        resolved = Path(git_exe).resolve()
        for parent in (resolved.parent, resolved.parent.parent, resolved.parent.parent.parent):
            add(parent)
    exec_path = _git_exec_path()
    if exec_path:
        for parent in (exec_path, exec_path.parent, exec_path.parent.parent, exec_path.parent.parent.parent):
            add(parent)
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            add(Path(base) / "Git")
            add(Path(base) / "Programs" / "Git")
    return roots


def _resolve_windows_gcm() -> str | None:
    """Locate Git for Windows' bundled Git Credential Manager without PATH guesswork."""
    for root in _git_install_roots():
        resolved_root = root.resolve()
        for rel in _GCM_RELATIVE_PATHS:
            candidate = root / rel
            if not candidate.is_file() or _is_link(candidate):
                continue
            try:
                resolved = candidate.resolve()
                if resolved == resolved_root or resolved_root not in resolved.parents:
                    continue
            except OSError:
                continue
            if os.access(resolved, os.X_OK):
                return str(resolved).replace("\\", "/")
    return None


def configure_credential_helper(helper: str | None = None) -> str | None:
    """Explicitly opt into a trusted credential helper (non-Windows or override).

    ``helper`` is either ``None`` (disable explicit helper), one of the trusted
    built-in system helper names ``osxkeychain`` / ``libsecret``, or an absolute
    path to an existing executable file (no links). Arbitrary command strings
    are rejected.
    """
    global _EXPLICIT_HELPER
    if helper is None:
        _EXPLICIT_HELPER = None
        return None
    if not isinstance(helper, str) or not helper.strip() or helper != helper.strip():
        raise ValueError("invalid credential helper")
    if helper in _TRUSTED_HELPER_NAMES:
        _EXPLICIT_HELPER = helper
        return helper
    _EXPLICIT_HELPER = _safe_helper_path(helper)
    return _EXPLICIT_HELPER


def credential_helper_info() -> dict[str, Any]:
    """Report the active credential helper source without reading credentials."""
    helper = _EXPLICIT_HELPER
    source = "explicit"
    if helper is None and os.name == "nt":
        helper = _resolve_windows_gcm()
        source = "windows-gcm" if helper else "none"
    elif helper is None:
        source = "none"
    return {
        "helper": helper,
        "source": source,
        "interactive": False,
        "gcm_interactive": "never",
    }


def _credential_args(url: str | None = None) -> list[str]:
    """Reset all configured helpers, then enable only one controlled helper."""
    args = [
        "-c", "credential.helper=",
        "-c", "credential.https://github.com.helper=",
    ]
    if url:
        args += ["-c", f"credential.{_validate_url(url)}.helper="]
    helper = _EXPLICIT_HELPER
    source = "explicit"
    if helper is None and os.name == "nt":
        helper = _resolve_windows_gcm()
        source = "windows-gcm"
    if helper:
        if helper in _TRUSTED_HELPER_NAMES:
            value = helper
        else:
            value = f'!"{_safe_helper_path(helper)}"'
        args += ["-c", "credential.helper=" + value]
    return args


def _git_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Build a hermetic, non-interactive environment for Git."""
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith("GIT_") and k not in ("SSH_ASKPASS", "GIT_ASKPASS")
    }
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_LFS_SKIP_SMUDGE"] = "1"
    env["GCM_INTERACTIVE"] = "never"
    if extra:
        env.update(extra)
    return env


def _git(
    args: list[str],
    *,
    cwd: Path | str | None = None,
    input: bytes | None = None,
    check: bool = True,
    extra_env: dict[str, str] | None = None,
    url: str | None = None,
) -> subprocess.CompletedProcess[bytes]:
    """Run Git with hooks, workspace helpers and user config disabled."""
    with tempfile.TemporaryDirectory(prefix="mc-git-hooks-") as hooks:
        cmd = [
            "git",
            "-c", "core.hooksPath=" + hooks,
            "-c", "protocol.file.allow=never",
            *(["-c", "http.sslBackend=schannel"] if os.name == 'nt' else []),
            "-c", "core.quotePath=false",
            "-c", "user.name=MC Studio",
            "-c", "user.email=mc-studio@localhost",
            *_credential_args(url),
            *args,
        ]
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd is not None else None,
            input=input,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=_git_env(extra_env),
            timeout=_GIT_TIMEOUT,
        )
    if check and proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip()[:600]
        raise RuntimeError(f"git {args[0] if args else ''} failed: {detail}")
    return proc


def _text(proc: subprocess.CompletedProcess[bytes]) -> str:
    return proc.stdout.decode("utf-8", "replace").strip()


class _TempClone:
    """Context manager for a --no-checkout temporary clone of a remote."""

    def __init__(self, url: str) -> None:
        self.url = url
        self.tmp: tempfile.TemporaryDirectory[str] | None = None
        self.work: Path | None = None

    def __enter__(self) -> Path:
        self.tmp = tempfile.TemporaryDirectory(prefix="mc-sync-")
        self.work = Path(self.tmp.name) / "remote"
        try:
            _git(["clone", "--no-checkout", "--quiet", self.url, str(self.work)], url=self.url)
        except Exception:
            self.tmp.cleanup()
            self.tmp = None
            raise
        return self.work

    def __exit__(self, *_exc: object) -> None:
        if self.tmp is not None:
            self.tmp.cleanup()


def _head(work: Path) -> str | None:
    proc = _git(["rev-parse", "--verify", "HEAD"], cwd=work, check=False)
    out = _text(proc)
    if proc.returncode != 0 or not _SHA_RE.fullmatch(out) or len(out) != 40:
        return None
    return out


def _branch(work: Path) -> str:
    name = _text(_git(["symbolic-ref", "--short", "HEAD"], cwd=work))
    if not name or ".." in name or name.startswith("-"):
        raise ValueError("remote has no usable default branch")
    return name


# --------------------------------------------------------------------------- #
# Whitelist validation
# --------------------------------------------------------------------------- #

def _is_whitelist_path(path: str) -> bool:
    if not path or "\\" in path or path.startswith("/") or "\x00" in path:
        return False
    parts = path.split("/")
    if any(not p or p.startswith(".") or p in (".", "..") for p in parts):
        return False
    if len(parts) == 1 and path in ("library.json", "catalog.json"):
        return True
    if len(parts) == 2:
        folder, filename = parts
        if folder == "components" and filename.endswith(".json"):
            return bool(_ID_RE.fullmatch(filename[:-5]))
        if folder == "previews" and filename.endswith(".png"):
            return bool(_ID_RE.fullmatch(filename[:-4]))
    return False


def _check_file(path: str, data: bytes) -> None:
    if not isinstance(data, bytes):
        raise ValueError(f"invalid file data: {path}")
    limit = _MAX_PREVIEW if path.startswith("previews/") else _MAX_JSON
    if len(data) > limit:
        raise ValueError(f"file too large: {path}")
    if path.startswith("previews/"):
        if not data.startswith(_PNG_MAGIC):
            raise ValueError(f"invalid PNG preview: {path}")
        return
    try:
        obj = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(obj, dict):
        raise ValueError(f"expected JSON object in {path}")


def _sha256(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()


def _canonical(obj: Any) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _canonical_snapshot(files: dict[str, bytes]) -> dict[str, bytes]:
    """Normalize JSON metadata so non-canonical initial commits are not 'dirty'."""
    out: dict[str, bytes] = {}
    for path, data in files.items():
        if path in ("library.json", "catalog.json"):
            try:
                obj = json.loads(data.decode("utf-8"))
                if isinstance(obj, dict):
                    out[path] = _canonical(obj)
                    continue
            except (UnicodeDecodeError, json.JSONDecodeError):
                pass
        out[path] = data
    return out


def _validate_components(files: dict[str, bytes]) -> None:
    """Use catalog/components validation when the sibling module is available."""
    with tempfile.TemporaryDirectory(prefix="mc-sync-check-") as tmp:
        root = Path(tmp)
        for rel, data in files.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        try:
            from . import catalog
        except ImportError:
            catalog = None
        if catalog is not None and hasattr(catalog, "scan"):
            try:
                catalog.scan(root)
            except Exception as exc:
                raise ValueError(f"catalog validation failed: {exc}") from exc


def _validate_snapshot(
    raw: dict[str, bytes], *, public_only: bool
) -> tuple[dict[str, bytes], dict[str, str]]:
    """Validate a complete whitelist snapshot and return (clean_files, meta)."""
    if "library.json" not in raw or "catalog.json" not in raw:
        raise ValueError("library requires library.json and catalog.json")
    for path, data in raw.items():
        if not _is_whitelist_path(path):
            raise ValueError(f"non-whitelist file in snapshot: {path}")
        _check_file(path, data)
    library = json.loads(raw["library.json"].decode("utf-8"))
    if library.get("schema") != 1:
        raise ValueError("unsupported library.json schema")
    lib_id = library.get("id")
    if not isinstance(lib_id, str) or not _ID_RE.fullmatch(lib_id):
        raise ValueError("invalid library.id")
    if not isinstance(library.get("name"), str) or not library["name"].strip():
        raise ValueError("invalid library.name")
    if not isinstance(library.get("version"), str) or not library["version"].strip():
        raise ValueError("invalid library.version")

    catalog_doc = json.loads(raw["catalog.json"].decode("utf-8"))
    if catalog_doc.get("schema") != 1 or not isinstance(catalog_doc.get("items"), list):
        raise ValueError("unsupported catalog.json schema")
    indexed: dict[str, dict[str, Any]] = {}
    for entry in catalog_doc["items"]:
        if not isinstance(entry, dict):
            raise ValueError("invalid catalog.json item")
        item_id = entry.get("id")
        digest = entry.get("sha256")
        if not isinstance(item_id, str) or not _ID_RE.fullmatch(item_id):
            raise ValueError("invalid catalog item id")
        if not isinstance(digest, str) or not _HEX64_RE.fullmatch(digest):
            raise ValueError(f"invalid sha256 for {item_id}")
        if item_id in indexed:
            raise ValueError(f"duplicate catalog item: {item_id}")
        indexed[item_id] = entry

    components: dict[str, dict[str, Any]] = {}
    for path, data in raw.items():
        if path.startswith("components/"):
            comp = json.loads(data.decode("utf-8"))
            item_id = path[len("components/"):-len(".json")]
            if comp.get("id") != item_id:
                raise ValueError(f"component id mismatch in {path}")
            components[item_id] = comp
        elif path.startswith("previews/"):
            item_id = path[len("previews/"):-len(".png")]
            if item_id not in indexed:
                raise ValueError(f"orphan preview: {path}")

    clean: dict[str, bytes] = {
        "library.json": _canonical({"schema": 1, "id": lib_id, "name": library["name"], "version": library["version"]}),
    }
    clean_items: list[dict[str, Any]] = []
    for item_id, entry in indexed.items():
        comp_path = f"components/{item_id}.json"
        if comp_path not in raw:
            raise ValueError(f"missing component file: {comp_path}")
        if _sha256(raw[comp_path]) != entry["sha256"]:
            raise ValueError(f"sha256 mismatch for {item_id}")
        comp = components[item_id]
        status = comp.get("status")
        if status not in ("candidate", "verified", "featured", "retired"):
            raise ValueError(f"invalid status for {item_id}")
        # catalog.json index is strictly {"id", "sha256"} per studio-contract.md.
        item_entry: dict[str, Any] = {"id": item_id, "sha256": entry["sha256"]}
        if public_only:
            if status not in _PUBLIC_STATUS:
                continue
            clean_items.append(item_entry)
        else:
            clean_items.append(item_entry)
    clean["catalog.json"] = _canonical({"schema": 1, "items": clean_items})
    for path, data in raw.items():
        if path.startswith("components/") or path.startswith("previews/"):
            clean[path] = data
    if public_only:
        public_ids = {e["id"] for e in clean_items}
        clean = {
            p: d for p, d in clean.items()
            if p in ("library.json", "catalog.json")
            or p.rsplit("/", 1)[-1].rsplit(".", 1)[0] in public_ids
        }
        # catalog.json must match the filtered component set
        clean["catalog.json"] = _canonical({
            "schema": 1,
            "items": [e for e in clean_items if e["id"] in public_ids],
        })
    _validate_components(clean)
    meta = {"id": lib_id, "name": library["name"], "version": library["version"]}
    return clean, meta


# --------------------------------------------------------------------------- #
# Local snapshot and sync metadata
# --------------------------------------------------------------------------- #

def _local_files(root: Path) -> dict[str, bytes]:
    if not root.is_dir():
        raise ValueError(f"library root not found: {root}")
    _check_no_link_parents(root)
    found: dict[str, bytes] = {}
    for name in ("library.json", "catalog.json"):
        p = root / name
        if _is_link(p):
            raise ValueError(f"symlink not allowed: {p}")
        if p.is_file():
            found[name] = _read_limited(p, _MAX_JSON, name)
    for folder, suffix in (("components", ".json"), ("previews", ".png")):
        directory = root / folder
        if not directory.exists():
            continue
        if not directory.is_dir() or _is_link(directory):
            raise ValueError(f"invalid library directory: {directory}")
        for p in directory.iterdir():
            if _is_link(p):
                raise ValueError(f"symlink not allowed: {p}")
            if not p.is_file() or not p.name.endswith(suffix):
                continue
            rel = f"{folder}/{p.name}"
            if _is_whitelist_path(rel):
                found[rel] = _read_limited(p, _MAX_PREVIEW if folder == "previews" else _MAX_JSON, rel)
    return found


def _read_limited(path: Path, limit: int, label: str) -> bytes:
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ValueError(f"cannot read {label}: {exc}") from exc
    if size > limit:
        raise ValueError(f"file too large: {label}")
    return path.read_bytes()


def _local_snapshot(root: Path) -> tuple[dict[str, bytes], dict[str, bytes], dict[str, str]]:
    raw = _local_files(root)
    _all, meta = _validate_snapshot(raw, public_only=False)
    public, _ = _validate_snapshot(raw, public_only=True)
    return raw, public, meta


def _sync_path(root: Path) -> Path:
    return root / _SYNC_FILE


def _read_sync(root: Path) -> dict[str, str] | None:
    meta_path = _sync_path(root)
    if meta_path.is_file():
        try:
            doc = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"invalid {_SYNC_FILE}: {exc}") from exc
        if not isinstance(doc, dict):
            raise ValueError(f"invalid {_SYNC_FILE}")
        url = _validate_url(doc.get("url"))
        base = doc.get("base")
        if not isinstance(base, str) or len(base) != 40 or not _SHA_RE.fullmatch(base):
            raise ValueError(f"invalid base commit in {_SYNC_FILE}")
        return {"url": url, "base": base.lower()}
    # Fallback for existing Git checkouts, without modifying them.
    if not (root / '.git').is_dir() or _is_link(root / '.git'):
        return None  # Never inherit the parent project’s origin or revision.
    proc = _git(["config", "--get", "remote.origin.url"], cwd=root, check=False)
    if proc.returncode != 0:
        return None
    try:
        url = _validate_url(_text(proc))
    except ValueError:
        return None
    base_proc = _git(["rev-parse", "--verify", "HEAD"], cwd=root, check=False)
    base = _text(base_proc) if base_proc.returncode == 0 else ""
    return {"url": url, "base": base.lower()} if len(base) == 40 else None


def _write_sync(root: Path, url: str, base: str) -> None:
    meta_path = _sync_path(root)
    _check_no_link_parents(meta_path)
    data = _canonical({"url": url, "base": base.lower()})
    fd, tmp_name = tempfile.mkstemp(prefix=".mc-sync-", dir=str(root))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp_name, meta_path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


# --------------------------------------------------------------------------- #
# Remote tree access (plumbing only, no checkout)
# --------------------------------------------------------------------------- #

def _remote_tree(work: Path, rev: str) -> dict[str, bytes]:
    if not _SHA_RE.fullmatch(rev) or len(rev) != 40:
        raise ValueError("invalid git revision")
    proc = _git(["ls-tree", "-r", "-z", rev], cwd=work)
    if len(proc.stdout) > _MAX_TREE_BYTES:
        raise ValueError("remote tree listing exceeds size cap")
    files: dict[str, bytes] = {}
    total = 0
    entries = 0
    for entry in proc.stdout.split(b"\0"):
        if not entry:
            continue
        entries += 1
        if entries > _MAX_REMOTE_ENTRIES:
            raise ValueError("remote tree exceeds entry cap")
        meta, raw_path = entry.split(b"\t", 1)
        fields = meta.decode("utf-8", "replace").split()
        if len(fields) < 3:
            raise ValueError("malformed remote tree entry")
        mode, kind, oid = fields[0], fields[1], fields[2]
        if mode in ("120000", "160000") or kind != "blob":
            raise ValueError("links and submodules are forbidden in remote repositories")
        if mode != "100644":
            raise ValueError(f"non-data file mode in remote tree: {mode}")
        path = raw_path.decode("utf-8")
        if not _is_whitelist_path(path):
            continue
        cap = _MAX_PREVIEW if path.startswith("previews/") else _MAX_JSON
        size_text = _text(_git(["cat-file", "-s", oid], cwd=work))
        try:
            size = int(size_text)
        except ValueError as exc:
            raise ValueError("invalid remote blob size") from exc
        if size > cap or total + size > _MAX_REMOTE_BYTES:
            raise ValueError(f"remote file exceeds size cap: {path}")
        blob = _git(["cat-file", "blob", fields[2]], cwd=work).stdout
        _check_file(path, blob)
        total += len(blob)
        files[path] = blob
    return files


def _remote_public(work: Path, rev: str) -> tuple[dict[str, bytes], dict[str, str]]:
    files = _remote_tree(work, rev)
    if not files:
        raise ValueError("remote commit contains no whitelisted library data")
    return _validate_snapshot(files, public_only=True)


def _commits(work: Path) -> list[str]:
    head = _head(work)
    if head is None:
        return []
    return [line for line in _text(_git(["log", "--format=%H", "HEAD"], cwd=work)).splitlines() if line]


def _resolve_commit(work: Path, revision: Any) -> str:
    if not isinstance(revision, str) or not _SHA_RE.fullmatch(revision.strip()):
        raise ValueError("revision must be a 7-40 character commit id from history()")
    prefix = revision.strip().lower()
    matches = [c for c in _commits(work) if c.startswith(prefix)]
    if not matches:
        raise ValueError(f"revision not found in remote history: {revision}")
    if len(matches) > 1:
        raise ValueError(f"ambiguous revision: {revision}")
    return matches[0]


def _ensure_clean_and_sync(root: Path, base_snapshot: dict[str, bytes], target: dict[str, bytes]) -> None:
    """Refuse to overwrite any local change to whitelisted data."""
    local, local_public, _ = _local_snapshot(root)
    base_norm = _canonical_snapshot(base_snapshot)
    target_norm = _canonical_snapshot(target)
    for path, data in local_public.items():
        expected = base_norm.get(path, target_norm.get(path))
        if data != expected:
            raise ValueError(f"local changes detected in {path}; refusing to overwrite user work")
    for path in target:
        if path not in base_snapshot and path in local and local[path] != target[path]:
            raise ValueError(f"local file conflicts with remote update: {path}")


def _replace_whitelist(root: Path, previous: dict[str, bytes], target: dict[str, bytes]) -> dict[str, Any]:
    """Replace only whitelisted files, keeping a temporary backup for rollback."""
    backup = Path(tempfile.mkdtemp(prefix="mc-sync-backup-"))
    touched = set(previous) | set(target)
    for path in touched:
        current = root / path
        if current.is_file():
            dest = backup / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(current.read_bytes())
    try:
        for path, data in target.items():
            dest = root / path
            _check_no_link_parents(dest)
            dest.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(prefix=".mc-sync-", dir=str(dest.parent))
            try:
                with os.fdopen(fd, "wb") as fh:
                    fh.write(data)
                os.replace(tmp_name, dest)
            finally:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
        removed = sorted(p for p in previous if p not in target)
        for path in removed:
            current = root / path
            if current.is_file():
                current.unlink()
    except Exception:
        for path in touched:
            src = backup / path
            dest = root / path
            if src.is_file():
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(src.read_bytes())
            elif path in previous and dest.is_file():
                dest.unlink()
        raise
    return {
        "restored": sorted(target),
        "removed": removed,
        "backup": str(backup),
    }


def _capture_local_candidates(root: Path, public_catalog: bytes) -> list[dict[str, str]]:
    """Remember local candidate index entries before catalog.json is replaced."""
    cat_path = root / "catalog.json"
    if not cat_path.is_file():
        return []
    try:
        doc = json.loads(cat_path.read_text(encoding="utf-8"))
        public_ids = {e["id"] for e in json.loads(public_catalog.decode("utf-8"))["items"]}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError):
        return []
    retained: list[dict[str, str]] = []
    for entry in doc.get("items", []):
        if not isinstance(entry, dict) or entry.get("id") in public_ids:
            continue
        cid = entry.get("id")
        if isinstance(cid, str) and (root / "components" / f"{cid}.json").is_file():
            retained.append({"id": cid, "sha256": entry["sha256"]})
    return retained


def _restore_local_candidates(root: Path, retained: list[dict[str, str]]) -> None:
    """Rebuild catalog.json from surviving files so catalog.scan(root) stays valid."""
    cat_path = root / "catalog.json"
    _check_no_link_parents(cat_path)
    doc = json.loads(cat_path.read_text(encoding="utf-8"))
    final: list[dict[str, str]] = []
    seen: set[str] = set()
    for entry in list(doc["items"]) + retained:
        cid = entry["id"]
        if cid in seen or not (root / "components" / f"{cid}.json").is_file():
            continue
        seen.add(cid)
        final.append({"id": cid, "sha256": entry["sha256"]})
    doc["items"] = final
    cat_path.write_bytes(_canonical(doc))


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #

def check(root: Any, url: Any) -> dict[str, Any]:
    """Inspect a GitHub remote and verify compatibility with a local library."""
    root = _path(root, "root")
    url = _validate_url(url)
    _, local_public, local_meta = _local_snapshot(root)
    with _TempClone(url) as work:
        head = _head(work)
        if head is None:
            raise ValueError("remote repository is empty")
        remote_public, meta = _remote_public(work, head)
    if meta["id"] != local_meta["id"]:
        raise ValueError(f"library id mismatch: local={local_meta['id']} remote={meta['id']}")
    sync = _read_sync(root)
    same_base = bool(sync and sync['url'] == url and sync['base'] == head)
    same_content = local_public == remote_public
    return {
        "message": f"remote library {meta['id']} is valid ({len(remote_public)} public files)",
        "ok": True,
        "url": url,
        "head": head,
        "library": meta,
        "items": sum(1 for p in remote_public if p.startswith("components/")),
        "local_base": sync["base"] if sync else None,
        "local_only_changes": same_base and not same_content,
        "up_to_date": same_base and same_content,
    }


def clone(url: Any, dest: Any) -> dict[str, Any]:
    """Clone whitelisted library data into a new or empty destination."""
    url = _validate_url(url)
    dest = _path(dest, "dest")
    if dest.exists():
        if not dest.is_dir() or any(dest.iterdir()):
            raise ValueError(f"destination must not exist or be empty: {dest}")
    with _TempClone(url) as work:
        head = _head(work)
        if head is None:
            raise ValueError("remote repository is empty")
        public, meta = _remote_public(work, head)
    dest.mkdir(parents=True, exist_ok=True)
    for path, data in sorted(public.items()):
        target = dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    _write_sync(dest, url, head)
    return {
        "message": f"cloned {meta['id']} ({sum(1 for p in public if p.startswith('components/'))} items)",
        "url": url,
        "dest": str(dest),
        "head": head,
        "library": meta,
        "items": sum(1 for p in public if p.startswith("components/")),
    }


def pull(root: Any, url: Any = None) -> dict[str, Any]:
    """Fast-forward a synced library to the remote HEAD, preserving local work."""
    root = _path(root, "root")
    sync = _read_sync(root)
    if sync is None:
        raise ValueError("library has no synchronized GitHub remote; clone first")
    target_url = _validate_url(url) if url is not None else sync["url"]
    if target_url != sync["url"]:
        raise ValueError("url differs from the configured remote for this library")
    with _TempClone(target_url) as work:
        head = _head(work)
        if head is None:
            raise ValueError("remote repository is empty")
        base = sync["base"]
        if base != head:
            if base not in _commits(work):
                raise ValueError("local base commit is not in remote history; clone again")
            base_proc = _git(["merge-base", "--is-ancestor", base, head], cwd=work, check=False)
            if base_proc.returncode != 0:
                raise ValueError("non-fast-forward remote history; refusing pull")
            base_files = _remote_tree(work, base)
        else:
            base_files = _remote_tree(work, head)
        target, meta = _remote_public(work, head)
        _ensure_clean_and_sync(root, base_files, target)
        if base == head and _local_snapshot(root)[1] == _canonical_snapshot(target):
            return {"message": "already up to date", "url": target_url, "head": head, "pushed": False}
        retained = _capture_local_candidates(root, base_files["catalog.json"])
        changes = _replace_whitelist(root, base_files, target)
        _restore_local_candidates(root, retained)
    _write_sync(root, target_url, head)
    return {
        "message": f"pulled {meta['id']} to {head[:8]}",
        "url": target_url,
        "head": head,
        "library": meta,
        **changes,
    }


def publish(root: Any, url: Any = None) -> dict[str, Any]:
    """Upload validated verified/featured whitelist files without force push."""
    root = _path(root, "root")
    sync = _read_sync(root)
    if sync is None:
        raise ValueError("library has no synchronized GitHub remote; clone first")
    target_url = _validate_url(url) if url is not None else sync["url"]
    if target_url != sync["url"]:
        raise ValueError("url differs from the configured remote for this library")
    local, public, meta = _local_snapshot(root)
    with _TempClone(target_url) as work:
        head = _head(work)
        if head is None:
            raise ValueError("remote repository is empty; initialize it before publishing")
        branch = _branch(work)
        if sync["base"] != head:
            raise ValueError("remote HEAD advanced since last sync; pull before publishing")
        remote_files = _remote_tree(work, head)
        _, remote_meta = _validate_snapshot(remote_files, public_only=True)
        if remote_meta["id"] != meta["id"]:
            raise ValueError("library id differs from remote")
        if public == _canonical_snapshot(remote_files):
            return {"message": "already up to date", "url": target_url, "head": head, "pushed": False}
        index = Path(tempfile.mkdtemp(prefix="mc-sync-index-")) / "index"
        env = {"GIT_INDEX_FILE": str(index)}
        try:
            _git(["read-tree", head], cwd=work, extra_env=env)
            for path, data in public.items():
                oid = _text(_git(["hash-object", "-w", "--stdin"], cwd=work, input=data))
                _git(["update-index", "--add", "--cacheinfo", f"100644,{oid},{path}"], cwd=work, extra_env=env)
            for path in remote_files:
                if path not in public:
                    _git(["update-index", "--force-remove", path], cwd=work, extra_env=env)
            tree = _text(_git(["write-tree"], cwd=work, extra_env=env))
            commit = _text(_git(["commit-tree", tree, "-p", head, "-m", "Update MC component library data"], cwd=work))
            _git(["push", "--porcelain", target_url, f"{commit}:refs/heads/{branch}"], cwd=work, url=target_url)
        finally:
            if index.exists():
                index.unlink()
            index.parent.rmdir()
    _write_sync(root, target_url, commit)
    return {
        "message": f"published {meta['id']} as {commit[:8]}",
        "url": target_url,
        "head": commit,
        "parent": head,
        "pushed": True,
        "files": sorted(public),
    }


def history(root: Any) -> dict[str, Any]:
    """List remote commits for a synchronized library."""
    root = _path(root, "root")
    sync = _read_sync(root)
    if sync is None:
        raise ValueError("library has no synchronized GitHub remote; clone first")
    with _TempClone(sync["url"]) as work:
        head = _head(work)
        revisions: list[dict[str, str]] = []
        if head is not None:
            proc = _git(["log", "--format=%H%x1f%s", "-n", str(_HISTORY_LIMIT), "HEAD"], cwd=work)
            for line in _text(proc).splitlines():
                if "\x1f" in line:
                    cid, title = line.split("\x1f", 1)
                    revisions.append({"id": cid, "title": title})
    return {
        "message": f"{len(revisions)} remote revisions available",
        "url": sync["url"],
        "head": head,
        "revisions": revisions,
    }


def restore(root: Any, revision: Any) -> dict[str, Any]:
    """Restore whitelisted data from a remote commit without losing local work."""
    root = _path(root, "root")
    sync = _read_sync(root)
    if sync is None:
        raise ValueError("library has no synchronized GitHub remote; clone first")
    with _TempClone(sync["url"]) as work:
        head = _head(work)
        if head is None:
            raise ValueError("remote repository is empty")
        commit = _resolve_commit(work, revision)
        prev, _ = _remote_public(work, head)
        target, meta = _remote_public(work, commit)
        _ensure_clean_and_sync(root, prev, target)
        title = ""
        proc = _git(["log", "-1", "--format=%s", commit], cwd=work)
        title = _text(proc)
        retained = _capture_local_candidates(root, prev["catalog.json"])
        changes = _replace_whitelist(root, prev, target)
        _restore_local_candidates(root, retained)
    _write_sync(root, sync["url"], commit)
    return {
        "message": f"restored {meta['id']} to {commit[:8]} ({title})",
        "url": sync["url"],
        "revision": commit,
        "title": title,
        "library": meta,
        **changes,
    }
