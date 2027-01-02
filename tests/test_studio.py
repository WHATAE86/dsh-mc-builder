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

    def test_collect_by_delivery_folder(self):
        with self.assertRaisesRegex(ValueError,'没有候选包'):self.call('collect',path=str(self.base))
        (self.base/'候选构件.zip').write_bytes(self.archive.read_bytes())
        self.assertEqual(self.call('collect',path=str(self.base))['count'],1)
        self.assertEqual(self.call('collect',path=str(self.base))['count'],0)
        (self.base/'候选构件_2.zip').write_bytes(self.archive.read_bytes())
        with self.assertRaisesRegex(ValueError,'多个候选包'): self.call('collect',path=str(self.base))

    def test_custom_settings_round_trip(self):
        team=dict(planners=0,designers=2,integrators=2,reviewers=1)
        opts=dict(mode='custom',customTeam=team,maxAgents=6)
        self.call('settings',settings=opts)
        self.assertEqual(self.call('defaults')['customTeam'],team)
        self.assertEqual(self.call('estimate',settings=opts)[0]['team'],team)
        with self.assertRaises(ValueError):self.call('settings',settings=dict(opts,maxAgents=5))
        self.assertEqual(self.call('defaults')['maxAgents'],6)
        basic=dict(opts,mode='ask',maxAgents=4)
        self.assertTrue(self.call('estimate',settings=basic)[-1]['overBudget'])
        self.assertEqual(self.call('estimate',settings=dict(opts,mode='energy'))[0]['headcount'],1)

    def test_create_local_copy_and_transfer(self):
        with patch('studio.repository.clone') as clone, patch('studio.repository.publish') as publish:
            uid = self.call('create', name='  我的东方建筑  ')['library']
            entry = next(x for x in self.call('state')['libraries'] if x['id']==uid)
            self.assertEqual(entry['name'], '我的东方建筑')
            self.assertEqual(Path(entry['root']).parent, self.home/'libraries')
            self.assertEqual(entry['count'], 0)
            self.assertFalse(entry['synced'])
            for bad in ('我的东方建筑', ' ', '../bad', 'd:/abc', 'x'*41, 1):
                with self.assertRaises(ValueError): self.call('create', name=bad)
            self.call('import', path='"'+str(self.lib)+'"')
            with self.assertRaises(ValueError): self.call('promote', library='sample', id='small', target=uid)
            self.call('review', library='sample', id='small', status='verified')
            self.call('promote', library='sample', id='small', target=uid)
            self.assertEqual(self.call('state',library=uid)['total'],1)
            self.assertEqual(self.call('state',library='sample')['total'],1)
            export=self.base/'my.zip'
            self.call('export',library=uid,path=str(export))
            new=Studio(self.base/'other', self.plugin)
            self.assertEqual(new.execute('import',{'path':str(export)})['library'],uid)
            self.assertEqual(new.discover().libs[uid]['items'][0]['status'],'verified')
            clone.assert_not_called()
            publish.assert_not_called()

    def test_estimate_matches_workflow_without_saving(self):
        estimates=self.call('estimate',settings=dict(mode='ask',maxAgents=6,variants=3,retries=2))
        self.assertEqual([x['headcount'] for x in estimates],[1,3,6,6,6])
        self.assertEqual([x['variants'] for x in estimates],[1,1,3,3,3])
        self.assertFalse(estimates[0]['independent_review'])
        self.assertTrue(estimates[2]['fuse_role'])
        self.assertFalse(self.home.exists())
        with self.assertRaises(ValueError):self.call('estimate',settings=dict(maxAgents=9))

    def test_candidates_and_backups_are_not_interchangeable(self):
        catalog.review(self.lib,'small','verified')
        export = catalog.export_archive(self.lib,self.base/'library.zip')
        with self.assertRaisesRegex(ValueError,'库管理'):
            self.call('collect',path=str(export))
        self.assertEqual(self.call('state')['total'],0)
        only = self.base/'only'
        catalog.init(only,'studio.candidates','项目候选构件')
        catalog.put(only,catalog.scan(self.lib)['items'][0])
        bundle=catalog.export_archive(only,self.base/'candidate.zip',public_only=False)
        with self.assertRaisesRegex(ValueError,'同步与备份'):
            self.call('import',path=str(bundle))
        self.call('collect',path=str(bundle))
        self.assertEqual(self.call('state',library='personal')['total'],1)
        self.call('import',path=str(export))
        with self.assertRaises(ValueError): self.call('remote',library='sample')
        self.assertEqual(self.call('state',library='sample')['total'],1)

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
