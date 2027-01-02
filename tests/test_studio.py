"""Run independent RPC-shaped operations without writing the user's profile."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills' / 'mc-structure-builder' / 'scripts'))
from mcgen import Grid, catalog, components
from studio import Studio, Library


class StudioFlow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.home = self.base / 'private'
        self.plugin = self.base / 'plugin'
        self.lib = self.base / 'example'
        catalog.init(self.lib, 'sample', '样例库')
        g = Grid(3, 3, 3)
        g.put(1, 1, 1, 'stone')
        item = components.extract(g, [1,1,1,1,1,1], id='small', name='石座', category='decorations', data_version=5023)
        catalog.put(self.lib, item, components.preview(item))
        self.archive = self.base / 'draft.zip'
        catalog.export_archive(self.lib, self.archive, public_only=False)

    def studio(self):
        return Studio(self.home, self.plugin)

    def call(self, action, **payload):
        return self.studio().execute(action, payload)

    def test_recycle_and_restore_is_local_and_exact(self):
        self.call('import', path=str(self.lib))
        key = dict(library='sample',id='small')
        self.call('review', **key, status='featured')
        self.call('use', **key)
        self.call('favorite', **key)
        item = self.call('detail', **key)
        files = [self.lib/'components/small.json', self.lib/'previews/small.png']
        original = [p.read_bytes() for p in files]
        with patch('studio.repository.publish') as publish:
            self.call('delete', **key, confirmed=True, revision=item['revision'])
            self.assertTrue(all(not p.exists() for p in files))
            self.assertEqual(catalog.scan(self.lib)['items'], [])
            self.assertEqual(self.call('search'), [])
            state = self.call('state')
            self.assertEqual(state['total'], 0)
            self.assertEqual(state['settings']['selected'], [])
            self.assertEqual(self.studio().data['favorites'], [])
            self.assertNotIn('sample:small', self.call('defaults')['selected'])
            token = state['trash'][0]['token']
            self.assertFalse((self.lib/'trash').exists())
            with self.assertRaises(ValueError): self.call('undelete', **key, token=token)
            self.call('undelete', **key, token=token, confirmed=True)
            publish.assert_not_called()
        self.assertEqual([p.read_bytes() for p in files], original)
        self.assertEqual(self.call('state')['trash'], [])
        restored = self.call('detail', **key)
        self.assertTrue(restored['favorite'])
        self.assertFalse(restored['selected'])
        self.assertEqual(restored['status'], 'featured')
        self.assertEqual(len(self.call('search')), 1)

    def test_recycle_confirmation_staleness_and_rollback(self):
        self.call('import', path=str(self.lib))
        key = dict(library='sample',id='small')
        rev = self.call('detail', **key)['revision']
        with self.assertRaises(ValueError): self.call('delete', **key, revision=rev)
        self.call('review', **key, status='verified')
        with self.assertRaises(ValueError): self.call('delete', **key, revision=rev, confirmed=True)
        rev = self.call('detail', **key)['revision']
        before = catalog.scan(self.lib)
        for obj, method in ((catalog, '_write_index'), (Studio, 'save')):
            with patch.object(obj, method, side_effect=OSError('disk full')), self.assertRaises(OSError):
                self.call('delete', **key, revision=rev, confirmed=True)
            self.assertEqual(catalog.scan(self.lib),before)
            self.assertEqual(self.call('state')['trash'],[])
            self.assertTrue((self.lib/'previews/small.png').is_file())
        with patch('studio.os.access',return_value=False), self.assertRaises(ValueError):
            self.call('delete', **key, revision=rev, confirmed=True)

    def test_trash_is_bound_to_the_original_directory(self):
        self.call('import', path=str(self.lib))
        key = dict(library='sample',id='small',confirmed=True)
        self.call('delete', **key, revision=self.call('detail', **key)['revision'])
        self.call('remove',library='sample')
        other = self.base/'other'
        catalog.init(other,'sample','同名库')
        self.call('import',path=str(other))
        entry = self.call('state')['trash'][0]
        self.assertFalse(entry['connected'])
        self.assertEqual(entry['root'],str(self.lib))
        self.assertEqual(entry['status'],'candidate')
        with self.assertRaises(ValueError): self.call('undelete', **key,token=entry['token'])
        self.call('remove',library='sample')
        self.call('import',path=str(self.lib))
        self.call('undelete', **key,token=entry['token'])
        self.assertEqual(len(catalog.scan(self.lib)['items']),1)
        self.assertEqual(catalog.scan(other)['items'],[])

    def test_restore_rejects_replaced_target_corruption_and_overwrite(self):
        self.call('collect', path=str(self.archive))
        key = dict(library='personal',id='small',confirmed=True)
        rev = self.call('detail', **key)['revision']
        self.call('delete', **key, revision=rev)
        token = self.call('state')['trash'][0]['token']
        with self.assertRaises(ValueError): self.call('undelete', **key, token='../studio')
        with patch.object(Studio, 'save', side_effect=OSError('disk full')), self.assertRaises(OSError):
            self.call('undelete', **key, token=token)
        self.assertEqual(self.call('state')['total'], 0)
        self.call('collect', path=str(self.archive))
        with self.assertRaisesRegex(ValueError, '编号'): self.call('undelete', **key, token=token)
        (self.home/'trash'/(token+'.json')).write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, '损坏'): self.call('undelete', **key, token=token)
        self.assertEqual(self.call('state')['total'],1)

    def test_collection_review_promote_and_export(self):
        self.assertNotIn('github', self.call('defaults'))
        self.assertFalse(self.home.exists())
        self.call('collect', path=str(self.archive))
        self.call('collect', path=str(self.archive))
        self.assertEqual(self.call('state')['counts']['candidate'], 1)
        self.assertEqual(self.call('search'), [])
        key = dict(library='personal', id='small')
        for action in ['use', 'info', 'publish', 'remove']:
            with self.assertRaises(ValueError): self.call(action, **key)
        self.call('review', **key, status='verified')
        self.call('favorite', **key)
        self.call('use', **key)
        self.assertEqual(self.call('defaults')['selected'], ['personal:small'])
        self.assertTrue(self.call('state', favorite=True)['items'][0]['preview'].startswith('data:image/png;'))
        self.assertEqual(self.call('search', data_version=4189), [])
        self.assertEqual(self.call('search', query='石座')[0]['id'], 'small')
        target = self.base / 'target'
        catalog.init(target, 'share', '共享库')
        self.call('import', path=str(target))
        self.call('promote', **key, target='share')
        self.assertEqual(catalog.scan(target)['items'][0]['status'], 'verified')
        self.call('review', **key, status='retired')
        self.assertEqual(self.call('defaults')['selected'], [])
        export = self.base / 'public.zip'
        self.call('export', library='share', path=str(export))
        self.call('remove', library='share')
        self.assertTrue(target.exists())
        self.call('import', path=str(export))
        self.assertEqual(self.call('state', library='share')['total'], 1)

    def test_settings_and_placement(self):
        self.call('import', path=str(self.lib))
        params = dict(library='sample', id='small')
        self.call('review', status='featured', **params)
        self.call('use', **params)
        self.call('settings', settings={'mode':'energy', 'reuse':'specified', 'split':False, 'selected':[]})
        self.assertFalse(self.call('defaults')['split'])
        self.assertEqual(self.call('defaults')['selected'], ['sample:small'])
        library = Library(5023, studio=self.studio())
        grid = Grid(2,2,2)
        library.place(grid, 'sample:small', (0,0,0))
        self.assertEqual(grid.get(0,0,0), 'minecraft:stone')
        self.assertEqual(len(library.used), 1)
        for ver, opts in [(4189, {}), (5023, {'reuse':'original'}), (5023, {'selected':[]})]:
            with self.assertRaises(ValueError):
                Library(ver, studio=self.studio(), **opts).place(grid, 'sample:small', (0,0,0))
        for invalid in [{'maxAgents':9}, {'memory':1}, {'github':'file:///tmp'}]:
            with self.assertRaises(ValueError): self.call('settings', settings=invalid)
