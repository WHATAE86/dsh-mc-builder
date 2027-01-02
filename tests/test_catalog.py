"""Tests for the pure-data component catalog and ZIP safety."""
import hashlib
import io
import json
import os
import struct
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills' / 'mc-structure-builder' / 'scripts'))
from mcgen import catalog


def component(cid='stairs.open', **overrides):
    data = {
        'id': cid,
        'name': '轻型梯',
        'version': '1.0.0',
        'category': 'stairs',
        'tags': ['木质', '室内'],
        'description': '四步轻型楼梯',
        'status': 'verified',
        'minDataVersion': 4189,
        'maxDataVersion': 5023,
        'recipe': {'kind': 'stairs', 'params': {'steps': 4}},
    }
    data.update(overrides)
    return data


def png_bytes():
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGBA', (8, 8), (120, 90, 60, 255)).save(buf, format='PNG')
    return buf.getvalue()


def make_zip(path, files, *, wrap=None):
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in files.items():
            zf.writestr(f'{wrap}/{name}' if wrap else name, data)
    return path


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        # The component author's validator may not be ready in isolation; pin a
        # minimal contract validator for storage-focused unit tests.
        self.author = types.SimpleNamespace(validate=lambda data: None)
        patcher = patch.dict(sys.modules, {'mcgen.components': self.author})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.patcher = patcher

    def make_library(self, name='meridian', lib_id='meridian'):
        root = self.base / name
        catalog.init(str(root), lib_id, '子午建筑库')
        return root

    def add(self, root, comp, png=None, *, status=None):
        data = catalog.put(root, comp, png=png)
        if status is not None and status != 'candidate':
            data = catalog.review(root, data['id'], status)
        return data

    def test_init_scan_put_dedup_and_review(self):
        root = self.make_library()
        self.assertEqual(catalog.scan(root), {'id': 'meridian', 'name': '子午建筑库', 'version': '1.0.0', 'items': []})
        with self.assertRaises(ValueError):
            catalog.init(root, 'other', '其他库')  # never overwrite

        png = png_bytes()
        data = self.add(root, component(), png=png)
        self.assertEqual(data['status'], 'candidate')
        index = json.loads((root / 'catalog.json').read_text(encoding='utf-8'))
        raw = (root / 'components' / 'stairs.open.json').read_bytes()
        self.assertEqual(index['items'][0]['sha256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual((root / 'previews' / 'stairs.open.png').read_bytes(), png)
        self.assertEqual(catalog.scan(root)['items'], [data])

        # Dedup: identical payload returns existing item without changing files.
        before = (root / 'catalog.json').read_bytes()
        self.assertEqual(catalog.put(root, component(status='verified'), png=png), data)
        self.assertEqual((root / 'catalog.json').read_bytes(), before)
        with self.assertRaises(ValueError):
            catalog.put(root, component(name='不同名称'))

        reviewed = catalog.review(root, 'stairs.open', 'featured')
        self.assertEqual(reviewed['status'], 'featured')
        self.assertEqual(catalog.scan(root)['items'], [reviewed])
        new_sha = json.loads((root / 'catalog.json').read_text(encoding='utf-8'))['items'][0]['sha256']
        self.assertEqual(new_sha, hashlib.sha256((root / 'components' / 'stairs.open.json').read_bytes()).hexdigest())
        self.assertEqual(catalog.review(root, 'stairs.open', 'retired')['status'], 'retired')
        with self.assertRaises(ValueError):
            catalog.review(root, 'missing.id', 'verified')
        with self.assertRaises(ValueError):
            catalog.review(root, 'stairs.open', 'published')

    def test_export_public_only_and_github_wrapper_import(self):
        root = self.make_library()
        self.add(root, component('stairs.open'), status='verified')
        self.add(root, component('roofs.flat', category='roofs'), status='featured', png=png_bytes())
        self.add(root, component('walls.brick', category='walls'), status='candidate')
        self.add(root, component('windows.old', category='windows'), status='retired')

        public_zip = self.base / 'public.zip'
        catalog.export_archive(root, public_zip)
        with zipfile.ZipFile(public_zip) as zf:
            names = set(zf.namelist())
            self.assertEqual(names, {
                'library.json', 'catalog.json',
                'components/stairs.open.json', 'components/roofs.flat.json',
                'previews/roofs.flat.png',
            })
            cat = json.loads(zf.read('catalog.json'))
            self.assertEqual({i['id'] for i in cat['items']}, {'stairs.open', 'roofs.flat'})

        full_zip = self.base / 'full.zip'
        catalog.export_archive(root, full_zip, public_only=False)
        with zipfile.ZipFile(full_zip) as zf:
            self.assertIn('components/walls.brick.json', zf.namelist())

        # GitHub archive has one extra leading directory.
        with zipfile.ZipFile(public_zip) as zf:
            files = {n: zf.read(n) for n in zf.namelist()}
        files.update({'README.md': b'about', 'LICENSE': b'license', '.gitattributes': b'*.json -text'})
        wrapped = make_zip(self.base / 'gh.zip', files, wrap='mc-building-library-main')
        dest = self.base / 'imported'
        self.assertEqual(catalog.import_archive(wrapped, dest), dest)
        self.assertFalse((dest / '.gitattributes').exists())
        self.assertEqual({i['id'] for i in catalog.scan(dest)['items']}, {'stairs.open', 'roofs.flat'})
        with self.assertRaises(ValueError):
            catalog.import_archive(wrapped, dest)  # no overwrite
        self.assertEqual({i['id'] for i in catalog.scan(dest)['items']}, {'stairs.open', 'roofs.flat'})

    def test_import_rejects_code_traversal_and_corruption(self):
        root = self.make_library()
        self.add(root, component(), status='verified')
        good = {
            'library.json': (root / 'library.json').read_bytes(),
            'catalog.json': (root / 'catalog.json').read_bytes(),
            'components/stairs.open.json': (root / 'components' / 'stairs.open.json').read_bytes(),
        }
        cases = [
            ('code file', {**good, 'run.py': b'raise SystemExit(1)'}),
            ('traversal', {**good, '../../evil.json': b'{}'}),
            ('backslash traversal', {**good, 'components/..\\evil.json': b'{}'}),
            ('absolute path', {**good, '/tmp/evil.json': b'{}'}),
            ('bad sha256', {**good, 'components/stairs.open.json': b'{"id":"stairs.open"}'}),
            ('orphan component', {**good, 'components/extra.item.json': good['components/stairs.open.json']}),
            ('missing catalog', {'library.json': good['library.json']}),
            ('bad component id', {**good, 'components/stairs.open.json': json.dumps(component(id='../evil')).encode('utf-8')}),
            ('oversized preview', {**good, 'previews/stairs.open.png': b'\x89PNG\r\n\x1a\n' + b'0' * (catalog.MAX_PNG_BYTES + 1)}),
            ('bad category', {**good, 'components/stairs.open.json': json.dumps(component(category='楼梯')).encode('utf-8')}),
            ('bad status', {**good, 'components/stairs.open.json': json.dumps(component(status='admin')).encode('utf-8')}),
            ('invalid versions', {**good, 'components/stairs.open.json': json.dumps(component(minDataVersion=6000)).encode('utf-8')}),
            ('unknown key', {**good, 'components/stairs.open.json': json.dumps(dict(component(), personal='x')).encode('utf-8')}),
            ('code recipe string', {**good, 'components/stairs.open.json': json.dumps(component(recipe={'kind': 'stairs', 'params': {'cmd': '__import__("os").system("id")'}})).encode('utf-8')}),
        ]
        for label, files in cases:
            with self.subTest(label=label):
                zp = make_zip(self.base / 'bad.zip', files)
                dest = self.base / f'bad_{abs(hash(label))}'
                with self.assertRaises(ValueError):
                    catalog.import_archive(zp, dest)
                self.assertFalse(dest.exists())

    def test_zip_hardening_symlink_encrypted_duplicate_and_bomb(self):
        root = self.make_library()
        self.add(root, component(), status='verified')
        good = {
            'library.json': (root / 'library.json').read_bytes(),
            'catalog.json': (root / 'catalog.json').read_bytes(),
            'components/stairs.open.json': (root / 'components' / 'stairs.open.json').read_bytes(),
        }
        zp = self.base / 'special.zip'
        # Symlink entry (mode 0120777 in high 16 bits).
        with zipfile.ZipFile(zp, 'w') as zf:
            info = zipfile.ZipInfo('escape.json')
            info.create_system = 3
            info.external_attr = (0o120777 << 16)
            zf.writestr(info, (root / 'library.json').read_bytes())
        with self.assertRaises(ValueError):
            catalog.import_archive(zp, self.base / 'sym_zip')

        # Encrypted flag.
        with zipfile.ZipFile(zp, 'w') as zf:
            info = zipfile.ZipInfo('library.json')
            info.flag_bits |= 0x1
            zf.writestr(info, good['library.json'])
        with self.assertRaises(ValueError):
            catalog.import_archive(zp, self.base / 'enc_zip')

        # Compression bomb (ratio > 120).
        with zipfile.ZipFile(zp, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('library.json', good['library.json'])
            zf.writestr('catalog.json', good['catalog.json'])
            zf.writestr('components/bomb.json', b'{"a":' + b'0' * 600000 + b'}')
        with self.assertRaises(ValueError):
            catalog.import_archive(zp, self.base / 'bomb_zip')

        # Duplicate entry names.
        with zipfile.ZipFile(zp, 'w') as zf:
            zf.writestr('library.json', good['library.json'])
            zf.writestr('library.json', good['library.json'])
        with self.assertRaises(ValueError):
            catalog.import_archive(zp, self.base / 'dup_zip')

    def test_disk_symlink_rejected(self):
        root = self.make_library()
        outside = self.base / 'outside.json'
        outside.write_bytes(json.dumps(component()).encode('utf-8'))
        link = root / 'components' / 'stairs.open.json'
        try:
            os.symlink(outside, link)
        except (OSError, NotImplementedError):
            # Windows without developer mode: try a directory junction instead.
            import subprocess
            junction = root / 'components' / 'linked_dir'
            proc = subprocess.run(
                ['cmd', '/c', 'mklink', '/J', str(junction), str(self.base)],
                capture_output=True, text=True,
            )
            if proc.returncode != 0:
                self.skipTest('symlinks/junctions unavailable in this environment')
            with self.assertRaises(ValueError):
                catalog.scan(root)
            return
        with self.assertRaises(ValueError):
            catalog.scan(root)

    def test_search_cross_library_filters_and_short_entries(self):
        a = self.make_library('lib_a', 'alpha')
        self.add(a, component('stairs.open', tags=['木质']), status='verified')
        self.add(a, component('stairs.hidden'), status='candidate')
        b = self.make_library('lib_b', 'beta')
        self.add(b, component('roofs.flat', category='roofs', minDataVersion=4300, maxDataVersion=4400,
                              name='平屋顶', description='平顶屋盖', tags=['石质']), status='featured')
        res = catalog.search([a, b], '楼梯')
        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]['library'], 'alpha')
        self.assertNotIn('recipe', res[0])
        self.assertEqual(catalog.search([a, b], category='roofs')[0]['library'], 'beta')
        self.assertEqual({r['id'] for r in catalog.search([a, b], data_version=4350)},
                         {'stairs.open', 'roofs.flat'})
        self.assertEqual([r['id'] for r in catalog.search([a, b], data_version=4450)], ['stairs.open'])
        self.assertEqual(catalog.search([a, b], data_version=4000), [])
        self.assertEqual(catalog.search([a, b], limit=1),
                         [r for r in catalog.search([a, b]) if r['library'] == 'alpha'])
        # Broken roots are tolerated so one bad mount never breaks cross-library search.
        self.assertEqual(catalog.search([self.base / 'missing', a, b], '平屋顶')[0]['id'], 'roofs.flat')

    def test_author_validator_called(self):
        root = self.make_library()
        def strict(data):
            if data['recipe']['params'].get('steps', 0) > 8:
                raise ValueError('too many steps')
        self.author.validate = strict
        with self.assertRaises(ValueError):
            catalog.put(root, component(recipe={'kind': 'stairs', 'params': {'steps': 99}}))
        self.assertEqual(catalog.scan(root)['items'], [])

    def test_sync_metadata_ignored_and_nested_import(self):
        root = self.make_library()
        self.add(root, component(), status='verified')
        (root / '.mc-sync.json').write_text('{"url":"https://github.com/example/repo.git"}', encoding='utf-8')
        self.assertEqual(catalog.scan(root)['id'], 'meridian')
        zp = self.base / 'clean.zip'
        catalog.export_archive(root, zp)
        with zipfile.ZipFile(zp) as zf:
            self.assertNotIn('.mc-sync.json', zf.namelist())
        nested = self.base / 'nested' / 'deep' / 'library'
        catalog.import_archive(zp, nested)
        self.assertEqual(len(catalog.scan(nested)['items']), 1)

    def test_real_author_validator_when_available(self):
        author_path = (
            Path(__file__).resolve().parents[1] / 'skills' / 'mc-structure-builder'
            / 'scripts' / 'mcgen' / 'components.py'
        )
        if not author_path.exists():
            self.skipTest('components.py not yet available')
        self.patcher.stop()
        try:
            sys.modules.pop('mcgen.components', None)
            root = self.make_library('real_author')
            self.add(root, component(), status='verified')
            with self.assertRaises(ValueError):
                catalog.put(root, component(id='bad.id', status='verified', category='未知'))
        finally:
            self.patcher.start()


if __name__ == '__main__':
    unittest.main()
