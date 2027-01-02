import contextlib
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

S = Path(__file__).resolve().parents[1]/'skills'/'mc-structure-builder'/'scripts'
sys.path.insert(0,str(S))
from mcgen import Grid, atelier, audit, curves, quality, shapes
import deliver
import example_house
from review_gate import run_gate


class DeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out = Path(tmp.name)
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            cls.passed = deliver.deliver(*example_house.scene(),cls.out,'示例',5023)
        cls.log = buf.getvalue()
        cls.lite = next(cls.out.glob('*.litematic'))
        cls.report = json.loads((cls.out/'审计报告.json').read_text(encoding='utf8'))

    def gate(self, report):
        path = self.out/'test.json'
        quality.store(path,report)
        return run_gate(self.lite,audit_path=path,out=self.out/'gate.json',quiet=True)['ok']

    def test_compact_success(self):
        self.assertTrue(self.passed,self.log)
        self.assertTrue(self.gate(self.report))
        self.assertLess(len(self.log),500)
        self.assertNotIn('scores',str(self.report))

    def test_pass_flags_do_not_override_geometry(self):
        for key,field,value in [('E9','buildings',[]),('C7','stairs_checked',0),
                                 ('E10','built_ratio',1),('C6','targets',0),('B5','components',23)]:
            bad = copy.deepcopy(self.report)
            next(c for c in bad['checks'] if c['id']==key)['data'][field]=value
            self.assertFalse(self.gate(bad),key)
        for key in ('schema','plan','previews'):
            bad = copy.deepcopy(self.report); del bad[key]
            self.assertFalse(self.gate(bad))

    def test_baseline_rejects_edited_coverage_and_missing_source(self):
        path = self.out/'bad.json'
        bad = copy.deepcopy(self.report)
        next(c for c in bad['checks'] if c['id']=='E10')['data']['built_ratio'] = .01
        quality.store(path,bad)
        with self.assertRaisesRegex(ValueError,'复算'):
            deliver._load_baseline(path,bad['plan']['brief_id'])
        bad['file'] = 'gone.litematic'
        quality.store(path,bad)
        with self.assertRaisesRegex(ValueError,'缺失'):
            deliver._load_baseline(path,bad['plan']['brief_id'])

    def test_reject_changed_preview(self):
        bad = copy.deepcopy(self.report)
        bad['previews']['总览.png'] = 'wrong'
        self.assertFalse(self.gate(bad))

    def test_same_prompt_and_regression(self):
        base=quality.baseline_from(self.report)
        plan=dict(self.report['plan'],baseline=base)
        g=Grid.from_litematic(self.lite)
        self.assertTrue(quality.inspect_model(g,plan)[-1]['ok'])
        plan['targets']=plan['targets'][:-1]
        self.assertFalse(quality.inspect_model(g,plan)[-1]['ok'])
        for key in ('new task', 'new size', 'new version'):
            plan['brief_id']=quality.brief_id(key,[33,24,33],5023,True)
            with self.assertRaisesRegex(ValueError,'不匹配'):
                quality.inspect_model(g,plan)
        self.assertNotEqual(quality.brief_id('a',[1,1,1],20,True),quality.brief_id('a',[1,1,1],21,True))

    def test_support_not_just_connectivity(self):
        g, plan = example_house.scene()
        g.put(10,6,18,'oak_slab[type=bottom,waterlogged=false]')
        g.put(10,7,18,'blue_carpet')
        self.assertGreater(quality._decorations(g)[0],0)
        g.put(10,6,18,'oak_slab[type=top,waterlogged=false]')
        self.assertEqual(quality._decorations(g)[0],0)

    def test_actual_feet_and_head_clearance(self):
        g=Grid(5,6,1).fill(0,4,0,0,0,0,'stone')
        def missed():
            return audit.walkability_audit(g,[[0,1,0]],[[4,1,0]])['unreached']
        self.assertFalse(missed())
        for state in ('lantern','iron_door[open=false]','oak_trapdoor[open=false]'):
            g.put(2,2,0,state)
            self.assertTrue(missed())
        g.put(2,2,0,'air').put(4,1,0,'stone')
        self.assertTrue(missed())  # target cannot shift up onto an obstruction
        g.put(4,1,0,'air').put(3,1,0,'stone').put(2,3,0,'stone')
        self.assertTrue(missed())  # both standing locations clear, jump arc blocked

    def test_empty_and_duplicate_registry(self):
        g,plan=atelier.academy()
        with self.assertRaises(ValueError):
            quality.inspect_model(g,dict(plan,targets=[]))
        with self.assertRaises(ValueError):
            quality.inspect_model(g,dict(plan,buildings=plan['buildings']*2))
        b=plan['buildings'][0]
        self.assertEqual(audit.building_density_audit(g,[b,b])['building_count'],1)
        mask=np.zeros((g.X,g.Z),bool); mask[0,0]=True
        self.assertEqual(audit.building_density_audit(g,[b],allowed_mask=mask)['building_count'],0)

    def test_blocked_open_arch(self):
        g,plan=atelier.academy()
        g.put(35,3,26,'stone')
        self.assertFalse(next(c for c in quality.inspect_model(g,plan) if c['id']=='C1')['ok'])

    def test_shape_and_density(self):
        g=Grid(90,30,90).fill(0,89,0,1,0,89,'stone')
        g.fill(8,38,2,12,8,33,'white_concrete')
        for x in (8,38):
            for z in (8,33): curves.cylinder(g,x,z,4,2,18,'stone')
        boxes={'矩形加塔':[4,42,2,18,4,37]}
        self.assertTrue(audit.building_audit(g,boxes)['buildings'][0]['core_boxy'])
        self.assertFalse(audit.building_density_audit(g,boxes)['ok'])
        g.fill(6,72,3,7,52,71,'stone')
        self.assertTrue(audit.building_audit(g,{'墙':[6,72,3,7,52,71]})['buildings'][0]['flat_wall'])

    def test_scaffold_requires_version_and_parses(self):
        cmd=[sys.executable,'-B',str(S/'scaffold.py'),str(self.out/'new'),'--size','71,50,71']
        self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
        subprocess.run(cmd+['--data-version','4189'],check=True,capture_output=True)
        source = (self.out/'new'/'build.py').read_text(encoding='utf-8')
        compile(source,'build.py','exec')
        self.assertIn('4189',source)
        self.assertNotIn('ar.check(',source)
