"""Geometry checks against generated recipes, without needing a sibling checkout."""
import sys
from pathlib import Path
import unittest
import tempfile
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import generate_library as series
from mcgen import Grid, audit, render, components as C, validate_litematic
from test_components import assert_grounded


class MeridianTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog={i['id']:i for i in series.all_items()}

    def test_detailed_and_classic_have_identical_extents(self):
        self.assertEqual(len(self.catalog),23)
        for cid,item in self.catalog.items():
            if item['recipe']['kind']=='snapshot':continue
            with self.subTest(cid=cid):
                classic=C.build(item,detailed=False)
                improved=C.build(item)
                self.assertEqual(classic.bbox(),improved.bbox())
                self.assertEqual(classic.blocks.shape,improved.blocks.shape)
                self.assertTrue(any(classic.get(x,y,z)!=improved.get(x,y,z) for y,x,z in np.ndindex(classic.blocks.shape)))

    def test_all_attachments_and_block_states(self):
        for cid,item in self.catalog.items():
            with self.subTest(cid=cid):
                g=C.build(item)
                assert_grounded(self,g,cid)
                self.assertFalse(render.missing_colors(g.palette),render.missing_colors(g.palette))
                self.assertEqual(audit.fluid_containment_audit(g)['leaks'],0)
                self.assertEqual(audit.orientation_audit(g)['problems'],0)
                self.assertTrue(audit.attachment_audit(g)['ok'])
                for y,x,z in zip(*np.nonzero(g.blocks)):
                    state=g.get(x,y,z)
                    if ':lantern' in state:
                        j=y+1 if 'hanging=true' in state else y-1
                        self.assertTrue(0<=j<g.Y and g.blocks[j,x,z],f'light {x},{y},{z}')
                    if ':ladder' in state:
                        self.assertIn('facing=east',state)
                        self.assertTrue(x and g.blocks[y,x-1,z])
                    self.assertFalse(any(k in state for k in ('bricks_slab','oxidized_copper_slab','planks_slab')))

    def test_walks_and_landings(self):
        for design in series.new_buildings():
            cid=design['id']
            with self.subTest(cid=cid):
                g=C.build(self.catalog[cid])
                targets=[design['target']]
                if cid=='buildings.observatory':targets.append((4,6,12))
                check=audit.walkability_audit(g,[design['entry']],targets)
                self.assertEqual(check['unreached'],0,check)
                stairs=audit.stair_audit(g)
                self.assertEqual(stairs['problems'],0,stairs['samples'][:3])
                self.assertGreaterEqual(check['reachable_nodes'],50)

    def test_six_snapshot_files_match_generated_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            for design in series.new_buildings():
                item=self.catalog[design['id']]
                with self.subTest(cid=item['id']):
                    g=C.build(item)
                    source=design['grid']
                    self.assertEqual(g.blocks.shape,source.blocks.shape)
                    path=Path(tmp)/(item['name']+'.litematic')
                    g.save(path,name=item['name'],data_version=5023)
                    self.assertTrue(validate_litematic(path, data_version=5023,expected_size=[g.X,g.Y,g.Z])['ok'])
                    read=Grid.from_litematic(path)
                    self.assertTrue(np.array_equal(np.asarray(read.palette)[read.blocks],np.asarray(source.palette)[source.blocks]))
