import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/mc-structure-builder/scripts'))
import studio
import studio_team as t
import studio_run as run
import studio_tiers as tiers


class FixedTeams(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.out=Path(tmp.name).resolve()

    def test_exact_templates_and_current_limits(self):
        for mode,total,construction,designers in [('standard',7,4,1),('premium',20,9,3),('master',33,15,5)]:
            opts=dict(mode=mode,projectLimit=33,maxAgents=8,variants=1,customTeam={'builders':0},
                      management={'mode':'assisted','countLocks':['builders']})
            row=studio.Studio(self.out).execute('estimate',{'settings':opts})[0]
            plan=t.make_plan('学院',self.out,settings=opts,size=[420,240,420],data_version=5023)
            self.assertEqual((row['headcount'],row['construction'],row['variants']),(total,construction,designers))
            self.assertEqual(row['team'],plan['settings']['team'])
            self.assertEqual(row['tokenEstimate'],plan['settings']['tokenEstimate'])
            self.assertEqual(len(plan['builders']),construction)
            for limit in (4,7,16,30,33):
                for cap in (2,4,8):
                    for batch in (True,False):
                        cfg=t.settings_for_mode(mode,maxAgents=cap,projectLimit=limit,autoBatch=batch,tokenBudget=110000)
                        self.assertLessEqual(cfg['headcount'],limit)
                        self.assertLessEqual(cfg['peak'],cap)
                        self.assertLessEqual(cfg['tokenEstimate'],110000)
                        self.assertGreaterEqual(cfg['team']['builders'],1)
                        self.assertGreaterEqual(cfg['team']['reviewers'],1)
                        if not batch:self.assertLess(max(cfg['stageSizes'].values()),cap)

    def test_budget_too_low_does_not_silently_become_solo(self):
        instance=studio.Studio(self.out)
        for action in ('settings','savePreset'):
            with self.assertRaisesRegex(ValueError,'预算不足'):
                instance.execute(action,dict(name='不应保存',settings=dict(mode='premium',tokenBudget=1)))
        self.assertFalse(instance.file.exists())
        for options in (dict(maxAgents=1),dict(projectLimit=3),dict(tokenBudget=23499)):
            with self.assertRaises(ValueError):t.settings_for_mode('master',**options)
        cfg=t.settings_for_mode('premium',research=False,independentReview=False)
        self.assertEqual(cfg['team']['researchers'],0)
        self.assertEqual(cfg['stageSizes']['review'],0)
        self.assertFalse(cfg['independent_review'])
        self.assertEqual(cfg['construction'],9)
        with self.assertRaisesRegex(ValueError,'propose'):t.settings_for_mode('smart')

    def test_explicit_missing_workers_pause_even_after_ordinary_confirmation(self):
        opts=dict(projectLimit=12,customTeam={'designers':3,'reviewers':1},management=dict(mode='manual'))
        plan=t.make_plan('大型建筑群，需要精细内饰、完整园林',self.out,mode='custom',settings=opts,
                         size=[420,240,420],data_version=5023)
        t._store(self.out/'任务清单.json',plan)
        listing=t.roster(self.out,plan)
        self.assertEqual(listing['status'],'staffing_required')
        self.assertEqual(len(listing['choices']),4)
        self.assertEqual(len(listing['shortages']),4)
        self.assertEqual(t.roster(self.out,plan,listing['digest'])['status'],'staffing_required')
        self.assertFalse((self.out/'分工确认.json').exists())
        self.assertEqual(run.next_batch(self.out,limit=8,running=1,resume=True)['calls'],[])
        self.assertFalse((self.out/'派发进度.json').exists())
        self.assertEqual(t.roster(self.out,plan,listing['digest'],accept_lead=True)['status'],'confirmed')
        self.assertEqual(run.next_batch(self.out,limit=8,running=1)['status'],'dispatch')
        self.assertEqual(plan['settings']['team']['builders'],0)
        changed=dict(plan,brief='另一栋楼')
        self.assertEqual(t.roster(self.out,changed)['status'],'staffing_required')

    def test_small_exterior_and_specialist_shortage(self):
        cfg=dict(customTeam=dict(designers=1,builders=1),projectLimit=10)
        p=t.make_plan('只要外观，不做内饰，无需园林',self.out,mode='custom',settings=cfg,size=[33,24,33],data_version=5023)
        self.assertEqual(tiers.shortages(p),[])
        self.assertEqual(len(tiers.shortages(dict(p,brief='精细内饰和完整园林'))),2)
        self.assertEqual(tiers.crew(t.settings_for_mode('custom')['team']),1)
