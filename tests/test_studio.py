"""Run independent RPC-shaped operations without writing the user's profile."""
from pathlib import Path
import sys
import tempfile
import unittest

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
