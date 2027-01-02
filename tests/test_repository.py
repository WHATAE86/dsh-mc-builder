"""Local-only tests for mcgen.repository.

Every Git operation is redirected to a temporary bare repository created in
``tempfile``; no real GitHub remote, user repository or Git config is touched.
"""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills' / 'mc-structure-builder' / 'scripts'))
from mcgen import catalog, repository

URL = "https://github.com/example/mc-library.git"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
META = {"schema": 1, "id": "meridian", "name": "子午建筑库", "version": "1.0.0"}


def _canonical(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _component(cid="stairs.open", status="verified", **overrides):
    obj = {
        "id": cid,
        "name": "轻型梯",
        "version": "1.0.0",
        "category": "stairs",
        "tags": ["木质"],
        "description": "纯数据楼梯配方",
        "status": status,
        "minDataVersion": 4189,
        "maxDataVersion": 5023,
        "recipe": {
            "kind": "snapshot",
            "params": {
                "size": [2, 2, 2],
                "palette": ["minecraft:oak_planks"],
                "blocks": [[0, 0, 0, 1]],
            },
        },
    }
    obj.update(overrides)
    return _canonical(obj)


def _library(components, previews=None, extras=None, meta=None):
    files = {"library.json": _canonical(meta or META)}
    items = []
    for cid, raw in components.items():
        files[f"components/{cid}.json"] = raw
        items.append({"id": cid, "sha256": hashlib.sha256(raw).hexdigest()})
    files["catalog.json"] = _canonical({"schema": 1, "items": items})
    for cid, png in (previews or {}).items():
        files[f"previews/{cid}.png"] = png
    files.update(extras or {})
    return files


def _text(proc):
    return proc.stdout.decode("utf-8", "replace").strip()


def _local_git(args, *, cwd=None, input=None, check=True, extra_env=None, url=None):
    """Test-only Git runner against a temporary local bare repository."""
    del url  # production-only URL-scoped credential reset
    with tempfile.TemporaryDirectory(prefix="mc-test-hooks-") as hooks:
        cmd = [
            "git",
            "-c", "core.hooksPath=" + hooks,
            "-c", "credential.helper=",
            "-c", "core.quotePath=false",
            "-c", "user.name=MC Test",
            "-c", "user.email=mc-test@localhost",
            *args,
        ]
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update({
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_LFS_SKIP_SMUDGE": "1",
        })
        if extra_env:
            env.update(extra_env)
        proc = subprocess.run(
            cmd, cwd=str(cwd) if cwd else None, input=input,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=180,
        )
    if check and proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace")[:600])
    return proc


def _seed_remote(tmp, commits):
    bare = tmp / "remote.git"
    _local_git(["init", "--bare", "-b", "main", str(bare)])
    work = tmp / "seed"
    _local_git(["init", "-b", "main", str(work)])
    shas = []
    for files, message in commits:
        for p in work.iterdir():
            if p.name == ".git":
                continue
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
        for rel, data in files.items():
            dest = work / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        _local_git(["add", "-A"], cwd=work)
        _local_git(["commit", "-q", "-m", message], cwd=work)
        shas.append(_text(_local_git(["rev-parse", "HEAD"], cwd=work)))
    _local_git(["push", "-q", str(bare), "HEAD:refs/heads/main"], cwd=work)
    return bare, shas


def _redirect(bare):
    """Patch repository._git so the validated URL maps to a temp bare repo."""
    def fake(args, **kwargs):
        rewritten = [str(bare) if arg == URL else arg for arg in args]
        return _local_git(rewritten, **kwargs)
    return mock.patch.object(repository, "_git", side_effect=fake)


def _add_local_component(dest, cid, raw, png=None):
    (dest / "components" / f"{cid}.json").write_bytes(raw)
    if png is not None:
        (dest / "previews" / f"{cid}.png").write_bytes(png)
    index = json.loads((dest / "catalog.json").read_text("utf-8"))
    entry = {"id": cid, "sha256": hashlib.sha256(raw).hexdigest()}
    if entry not in index["items"]:
        index["items"].append(entry)
    (dest / "catalog.json").write_bytes(_canonical(index))


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="mc-repo-test-")
        self.root = Path(self.tmp.name)
        self.verified = _component("stairs.open")
        self.featured = _component("roof.gable", status="featured", name="山墙屋顶", category="roofs")
        self.candidate = _component("tower.draft", status="candidate", name="草稿塔", category="towers")
        self.v1 = _library(
            {"stairs.open": self.verified},
            {"stairs.open": PNG},
            {"README.md": b"# public readme\n", "notes/private.json": b'{"favorite":true}'},
        )
        self.v2 = _library(
            {"stairs.open": self.verified, "roof.gable": self.featured},
            {"stairs.open": PNG, "roof.gable": PNG},
            {"scripts/hook.py": b"print('never run')\n", ".gitattributes": b"* filter=evil\n"},
        )

    def tearDown(self):
        self.tmp.cleanup()

    def _seed(self, commits):
        return _seed_remote(self.root, commits)

    def test_url_validation(self):
        good = [
            "https://github.com/WHATAE86/mc-building-library.git",
            URL,
        ]
        for url in good:
            self.assertEqual(repository._validate_url(url), url)
        bad = [
            "http://github.com/owner/name.git",
            "git@github.com:owner/name.git",
            "https://github.com/owner/name",
            "https://user:pass@github.com/owner/name.git",
            "https://github.com/owner/name.git?token=abc",
            "https://github.com/owner/name.git#frag",
            "https://github.com/owner/..name.git",
            "file:///tmp/remote.git",
            str(self.root / "remote.git"),
            "",
            None,
        ]
        for url in bad:
            with self.subTest(url=url), self.assertRaises(ValueError):
                repository._validate_url(url)

    def test_empty_remote_and_unsynced_root_are_rejected(self):
        bare = self.root / "empty.git"
        _local_git(["init", "--bare", "-b", "main", str(bare)])
        with _redirect(bare):
            with self.assertRaises(ValueError):
                repository.clone(URL, self.root / "empty-clone")
        seeded, _ = self._seed([(self.v1, "initial")])
        dest = self.root / "clone"
        with _redirect(seeded):
            repository.clone(URL, dest)
            (dest / ".mc-sync.json").unlink()
            with self.assertRaises(ValueError):
                repository.publish(dest)
            with self.assertRaises(ValueError):
                repository.history(dest)
            with self.assertRaises(ValueError):
                repository.restore(dest, "0" * 40)

    def test_git_invocation_is_noninteractive_and_hook_free(self):
        bare, _ = self._seed([(self.v1, "initial")])
        with _redirect(bare):
            result = repository.clone(URL, self.root / "clone")
        self.assertIn("cloned", result["message"])
        self.assertEqual(json.loads(json.dumps(result)), result)
        with mock.patch.object(repository.subprocess, "run", wraps=repository.subprocess.run) as run:
            repository._git(["--version"])
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[0], "git")
        self.assertTrue(any("core.hooksPath=" in a for a in cmd))
        self.assertIn("protocol.file.allow=never", cmd)
        self.assertIn("credential.helper=", cmd)
        self.assertIn("credential.https://github.com.helper=", cmd)
        env = run.call_args.kwargs["env"]
        self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
        self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)
        self.assertEqual(env["GCM_INTERACTIVE"], "never")
        helpers = [a.split("credential.helper=", 1)[1] for a in cmd if a.startswith("credential.helper=")]
        self.assertEqual(helpers[0], "")  # reset all config-file helpers
        if os.name == "nt":
            info = repository.credential_helper_info()
            if info["helper"]:
                self.assertEqual(info["source"], "windows-gcm")
                self.assertTrue(info["helper"].lower().endswith("git-credential-manager.exe"))
                self.assertEqual(helpers[1], '!"' + info["helper"] + '"')
                self.assertFalse(info["interactive"])

    def test_credential_helper_configuration_safety(self):
        try:
            for bad in ("!calc", "manager", "sh -c whoami", "C:/temp/helper.exe;evil", "", "  "):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    repository.configure_credential_helper(bad)
            self.assertEqual(repository.configure_credential_helper("osxkeychain"), "osxkeychain")
            self.assertIn("credential.helper=osxkeychain", repository._credential_args(URL))
            self.assertEqual(repository.configure_credential_helper("libsecret"), "libsecret")
            args = repository._credential_args(URL)
            self.assertIn("credential.helper=libsecret", args)
            self.assertIn(f"credential.{URL}.helper=", args)
            self.assertEqual(repository.configure_credential_helper(None), None)
            fake = self.root / "fake-helper.exe"
            fake.write_bytes(b"binary")
            self.assertEqual(repository.configure_credential_helper(str(fake)), str(fake.resolve()).replace("\\", "/"))
            self.assertIn('credential.helper=!"' + str(fake.resolve()).replace("\\", "/") + '"', repository._credential_args())
        finally:
            repository.configure_credential_helper(None)

    def test_clone_whitelist_only_and_catalog_compatible(self):
        bare, shas = self._seed([(self.v1, "initial")])
        dest = self.root / "clone"
        with _redirect(bare):
            result = repository.clone(URL, dest)
        self.assertEqual(result["head"], shas[0])
        self.assertEqual(result["library"]["id"], "meridian")
        files = {str(p.relative_to(dest)).replace("\\", "/") for p in dest.rglob("*") if p.is_file()}
        self.assertEqual(files, {
            "library.json", "catalog.json", "components/stairs.open.json",
            "previews/stairs.open.png", ".mc-sync.json",
        })
        self.assertEqual(json.loads((dest / ".mc-sync.json").read_text("utf-8"))["base"], shas[0])
        self.assertEqual(catalog.scan(dest)["items"][0]["id"], "stairs.open")
        with self.assertRaises(ValueError):
            repository.clone(URL, dest)  # non-empty destination

    def test_clone_rejects_invalid_data_repository(self):
        broken = dict(self.v1)
        broken["catalog.json"] = _canonical({"schema": 1, "items": [{"id": "stairs.open", "sha256": "0" * 64}]})
        bare, _ = self._seed([(broken, "broken")])
        with _redirect(bare), self.assertRaises(ValueError):
            repository.clone(URL, self.root / "broken")

    def test_check_and_history(self):
        bare, shas = self._seed([(self.v1, "first data"), (self.v2, "add gable roof")])
        dest = self.root / "clone"
        with _redirect(bare):
            repository.clone(URL, dest)
            checked = repository.check(dest, URL)
            hist = repository.history(dest)
        self.assertTrue(checked["ok"])
        self.assertEqual(checked["head"], shas[1])
        self.assertEqual(checked["items"], 2)
        self.assertTrue(checked["up_to_date"])
        self.assertEqual([r["id"] for r in hist["revisions"]], [shas[1], shas[0]])
        self.assertEqual([r["title"] for r in hist["revisions"]], ["add gable roof", "first data"])
        other = _library({"stairs.open": self.verified}, meta={**META, "id": "other"})
        with _redirect(bare), self.assertRaises(ValueError):
            repository.check(self.root / "other", URL)
        (self.root / "other").mkdir()
        (self.root / "other" / "library.json").write_bytes(_canonical({**META, "id": "other"}))
        (self.root / "other" / "catalog.json").write_bytes(_canonical({"schema": 1, "items": []}))
        with _redirect(bare), self.assertRaises(ValueError):
            repository.check(self.root / "other", URL)

    def test_publish_uploads_only_verified_whitelist_and_preserves_history(self):
        bare, shas = self._seed([(self.v1, "initial")])
        dest = self.root / "clone"
        with _redirect(bare):
            repository.clone(URL, dest)
            # Private preferences and candidates stay strictly local.
            (dest / ".mc-sync-prefs.json").write_text('{"favorite":true}', encoding="utf-8")
            _add_local_component(dest, "tower.draft", self.candidate, PNG)
            self.assertTrue(repository.check(dest, URL)['up_to_date'])  # private draft isn't published
            _add_local_component(dest, "roof.gable", self.featured, PNG)
            check = repository.check(dest, URL)
            self.assertFalse(check['up_to_date'])
            self.assertTrue(check['local_only_changes'])
            result = repository.publish(dest)
            hist = repository.history(dest)
        self.assertTrue(result["pushed"])
        self.assertEqual(result["parent"], shas[0])
        self.assertEqual(hist["revisions"][0]["id"], result["head"])
        self.assertEqual(len(hist["revisions"]), 2)
        before = _remote_tree(bare, shas[0])
        after = _remote_tree(bare, result["head"])
        changed = {p for p in set(before) | set(after) if before.get(p) != after.get(p)}
        self.assertEqual(changed, {
            "catalog.json", "components/roof.gable.json", "previews/roof.gable.png",
        })
        for path in changed:
            self.assertEqual(repository._is_whitelist_path(path), True)
        self.assertNotIn("components/tower.draft.json", after)
        self.assertNotIn(".mc-sync-prefs.json", after)
        self.assertTrue((dest / "components" / "tower.draft.json").is_file())
        self.assertEqual(json.loads((dest / ".mc-sync.json").read_text("utf-8"))["base"], result["head"])

    def test_publish_refuses_stale_base_and_no_force_push(self):
        bare, shas = self._seed([(self.v1, "initial")])
        dest = self.root / "clone"
        with _redirect(bare):
            repository.clone(URL, dest)
            # Simulate another author pushing a commit in the meantime.
            _, concurrent = _seed_remote(self.root / "other", [(self.v2, "concurrent")])
            other_bare = self.root / "other" / "remote.git"
            _local_git(["fetch", "-q", str(other_bare), "HEAD"], cwd=bare)
            _local_git(["update-ref", "refs/heads/main", "FETCH_HEAD"], cwd=bare)
            with self.assertRaises(ValueError):
                repository.publish(dest)
        self.assertEqual(_text(_local_git(["rev-parse", "refs/heads/main"], cwd=bare)), concurrent[0])

    def test_pull_fast_forward_preserves_local_work(self):
        bare, shas = self._seed([(self.v1, "initial"), (self.v2, "add roof")])
        dest = self.root / "clone"
        with _redirect(bare):
            # Simulate a local library still based on the first commit while
            # the remote has already advanced to the second commit.
            repository.clone(URL, dest)
            for rel, data in self.v2.items():
                if rel.startswith("components/") or rel.startswith("previews/"):
                    (dest / rel).unlink()
            for rel, data in self.v1.items():
                if rel.startswith("components/") or rel.startswith("previews/") or rel in ("library.json", "catalog.json"):
                    (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                    (dest / rel).write_bytes(data)
            (dest / ".mc-sync.json").write_bytes(_canonical({"url": URL, "base": shas[0]}))
            # extras from v1 are not part of the whitelist
            for rel, data in self.v1.items():
                if not (rel.startswith("components/") or rel.startswith("previews/") or rel in ("library.json", "catalog.json")):
                    (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                    (dest / rel).write_bytes(data)
            _add_local_component(dest, "tower.draft", self.candidate)
            (dest / "user-prefs.json").write_text('{"theme":"dark"}', encoding="utf-8")
            pulled = repository.pull(dest)
        self.assertEqual(pulled["head"], shas[1])
        self.assertTrue((dest / "components" / "roof.gable.json").is_file())
        self.assertEqual((dest / "components" / "tower.draft.json").read_bytes(), self.candidate)
        self.assertEqual((dest / "user-prefs.json").read_text(), '{"theme":"dark"}')
        self.assertEqual(catalog.scan(dest)["id"], "meridian")

    def test_pull_and_restore_refuse_to_overwrite_local_changes(self):
        bare, shas = self._seed([(self.v1, "initial"), (self.v2, "add roof")])
        dest = self.root / "clone"
        with _redirect(bare):
            repository.clone(URL, dest)
            edited = dict(json.loads((dest / "components" / "stairs.open.json").read_text("utf-8")))
            edited["name"] = "本地修改"
            (dest / "components" / "stairs.open.json").write_bytes(_canonical(edited))
            with self.assertRaises(ValueError):
                repository.pull(dest)
            with self.assertRaises(ValueError):
                repository.restore(dest, shas[0])
            self.assertEqual(json.loads((dest / "components" / "stairs.open.json").read_text("utf-8"))["name"], "本地修改")

    def test_restore_rolls_back_whitelist_without_deleting_user_data(self):
        bare, shas = self._seed([(self.v1, "initial"), (self.v2, "add roof")])
        dest = self.root / "clone"
        with _redirect(bare):
            repository.clone(URL, dest)
            _add_local_component(dest, "tower.draft", self.candidate)
            (dest / "user-prefs.json").write_text('{"favorite":true}', encoding="utf-8")
            result = repository.restore(dest, shas[0][:8])
            with self.assertRaises(ValueError):
                repository.restore(dest, "deadbeef")
        self.assertEqual(result["revision"], shas[0])
        self.assertEqual(result["title"], "initial")
        self.assertFalse((dest / "components" / "roof.gable.json").exists())
        self.assertFalse((dest / "previews" / "roof.gable.png").exists())
        self.assertTrue((dest / "components" / "stairs.open.json").is_file())
        self.assertEqual((dest / "components" / "tower.draft.json").read_bytes(), self.candidate)
        self.assertEqual((dest / "user-prefs.json").read_text(), '{"favorite":true}')
        scanned = catalog.scan(dest)
        self.assertIn("stairs.open", [i["id"] for i in scanned["items"]])
        self.assertIn("tower.draft", [i["id"] for i in scanned["items"]])

    def test_rejects_oversized_preview_and_non_data_files_ignored(self):
        huge = PNG + b"\0" * (512 * 1024)
        files = _library({"stairs.open": self.verified}, {"stairs.open": huge})
        bare, _ = self._seed([(files, "huge preview")])
        with _redirect(bare), self.assertRaises(ValueError):
            repository.clone(URL, self.root / "huge")

    def test_non_whitelist_git_files_never_executed(self):
        marker = self.root / "pwned.txt"
        hook = f"#!/bin/sh\necho pwned > \"{marker}\"\n".encode("utf-8")
        files = dict(self.v2)
        files["evil.sh"] = hook
        files[".gitattributes"] = b"*.json filter=evil\n"
        bare, _ = self._seed([(files, "with hook-like data")])
        with _redirect(bare):
            dest = self.root / "clone"
            repository.clone(URL, dest)
            _add_local_component(dest, "walls.brick", _component("walls.brick", category="walls"))
            repository.publish(dest)
            repository.restore(dest, repository.history(dest)["revisions"][-1]["id"])
        self.assertFalse(marker.exists())

    def test_noncanonical_initial_commit_is_not_dirty(self):
        pretty_library = (json.dumps(META, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        pretty_index = {
            "schema": 1,
            "items": [{"sha256": hashlib.sha256(self.verified).hexdigest(), "id": "stairs.open"}],
        }
        pretty_catalog = (json.dumps(pretty_index, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        files = {
            "library.json": pretty_library,
            "catalog.json": pretty_catalog,
            "components/stairs.open.json": self.verified,
            "previews/stairs.open.png": PNG,
            "README.md": b"# docs\n",
            "LICENSE": b"MIT\n",
            "docs/guide.md": b"# guide\n",
        }
        bare, shas = self._seed([(files, "initial pretty")])
        with _redirect(bare):
            dest = self.root / "clone"
            repository.clone(URL, dest)
            self.assertEqual(repository.pull(dest)["message"], "already up to date")
            self.assertEqual(repository.publish(dest)["message"], "already up to date")
            self.assertEqual(_text(_local_git(["rev-parse", "refs/heads/main"], cwd=bare)), shas[0])
            # Direct Git checkout with origin set to the validated GitHub URL.
            direct = self.root / "direct"
            _local_git(["clone", "--quiet", str(bare), str(direct)])
            _local_git(["remote", "set-url", "origin", URL], cwd=direct)
            before = {p.name: p.read_bytes() for p in direct.iterdir() if p.is_file()}
            self.assertEqual(repository.pull(direct)["message"], "already up to date")
            after = {p.name: p.read_bytes() for p in direct.iterdir() if p.is_file()}
            self.assertEqual(before, after)

    def test_remote_links_and_size_caps_rejected(self):
        bare, _ = self._seed([(self.v1, "initial")])
        seed = self.root / "seed"
        blob = _text(_local_git(["hash-object", "-w", "--stdin"], cwd=seed, input=b"library.json"))
        _local_git(["update-index", "--add", "--cacheinfo", f"120000,{blob},components/evil.json"], cwd=seed)
        _local_git(["commit", "-q", "-m", "add symlink"], cwd=seed)
        _local_git(["push", "-q", str(bare), "HEAD:refs/heads/main"], cwd=seed)
        with _redirect(bare), self.assertRaises(ValueError):
            repository.clone(URL, self.root / "link-clone")

        bare2, _ = self._seed([(self.v1, "initial")])
        for cap, value in (("_MAX_REMOTE_ENTRIES", 2), ("_MAX_REMOTE_BYTES", 10)):
            original = getattr(repository, cap)
            setattr(repository, cap, value)
            try:
                with _redirect(bare2), self.assertRaises(ValueError):
                    repository.clone(URL, self.root / ("cap-" + cap))
            finally:
                setattr(repository, cap, original)

    def test_docs_root_files_preserved_without_uploading_nonwhitelist(self):
        docs = {"README.md": b"# docs\n", "LICENSE": b"MIT\n", "docs/guide.md": b"# guide\n"}
        files = {**self.v1, **docs}
        bare, shas = self._seed([(files, "initial docs")])
        with _redirect(bare):
            dest = self.root / "clone"
            repository.clone(URL, dest)
            _add_local_component(dest, "walls.brick", _component("walls.brick", category="walls"))
            (dest / "user-prefs.json").write_text('{"favorite":true}', encoding="utf-8")
            result = repository.publish(dest)
        before = _remote_tree(bare, shas[0])
        after = _remote_tree(bare, result["head"])
        for path, data in docs.items():
            self.assertEqual(after[path], data)
            self.assertEqual(before[path], data)
        changed = {p for p in set(before) | set(after) if before.get(p) != after.get(p)}
        self.assertEqual(changed, {"catalog.json", "components/walls.brick.json"})
        self.assertTrue(all(repository._is_whitelist_path(p) for p in changed))
        self.assertNotIn("user-prefs.json", after)

    def test_zip_export_import_boundary_matches_sync_whitelist(self):
        import zipfile
        lib = self.root / "ziplib"
        catalog.init(lib, "meridian", "子午建筑库")
        catalog.put(lib, json.loads(self.verified.decode("utf-8")), png=PNG)
        catalog.review(lib, "stairs.open", "verified")
        catalog.put(lib, json.loads(self.candidate.decode("utf-8")))
        (lib / "user-prefs.json").write_text('{"favorite":true}', encoding="utf-8")
        archive = self.root / "public.zip"
        catalog.export_archive(lib, archive, public_only=True)
        with zipfile.ZipFile(archive) as zf:
            names = set(zf.namelist())
            zf.extractall(self.root / "imported")
        self.assertEqual(names, {
            "library.json", "catalog.json", "components/stairs.open.json", "previews/stairs.open.png",
        })
        _, public, meta = repository._local_snapshot(self.root / "imported")
        self.assertEqual(meta["id"], "meridian")
        self.assertEqual(set(public), names)
        self.assertEqual(catalog.scan(self.root / "imported")["items"][0]["id"], "stairs.open")


def _remote_tree(bare, rev):
    proc = _local_git(["ls-tree", "-r", "-z", rev], cwd=bare)
    result = {}
    for entry in proc.stdout.split(b"\0"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        oid = meta.decode().split()[2]
        result[path.decode()] = _local_git(["cat-file", "blob", oid], cwd=bare).stdout
    return result


if __name__ == "__main__":
    unittest.main()
