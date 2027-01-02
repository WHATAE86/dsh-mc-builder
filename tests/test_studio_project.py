import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/mc-structure-builder/scripts'))
import deliver
import example_house
import studio_finish
import studio_project as project
import studio_run as run
import studio_team as t


class SiteToDelivery(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out=Path(temp.name).resolve()

    def test_full_scale_box_above_draft_limit_and_approval_bound_to_site(self):
        out=self.out
        size=[101,40,101]
        settings=dict(projectLimit=10,customTeam=dict(designers=1,builders=1))
        plan=t.make_plan('大型项目',out,mode='custom',settings=settings,size=size,data_version=5023)
        t._store(out/'任务清单.json',plan)
        site=dict(size=size,draftOnly=True,zones=[dict(id='A',name='主体',kind='building',rect=[0,100,0,100],max_y=39)],
                  assignments={'A':{'lead':'builders','builders':['builders']}})
        t._store(out/'总体规划.json',site)
        listing=t.roster(out,plan)
        self.assertEqual(listing['scopes']['builders'],['A'])
        t.roster(out,plan,listing['digest'])
        t._store(out/'融合方案.json',dict(schema=t.SCHEMA_FUSION,size=size,ok=True,data_version=5023,
                                         blocks=[[0,0,0,'gold_block']],plan={}))
        worker=plan['builders'][0];path=out/worker['owned_files'][0]
        data=dict(role=worker['role'],notes='连续基底',blocks=[],fills=[[0,100,0,30,0,100,'stone']])
        t._store(path,data)
        self.assertTrue(run._ready(out,worker,plan))
        self.assertEqual(run.assemble(out)['blocks'],316231)
        g,meta=run.build_from(out)
        self.assertEqual(g.count('stone'),316231)
        self.assertEqual(g.count('gold_block'),0)
        self.assertLess((out/'装配方案.json').stat().st_size,4096)
        for extra in ([0,0,0,0,0,0,'glass'],[0,0,-1,0,0,0,'stone'],[0,0,0,0,0,0,'air']):
            t._store(path,dict(data,fills=data['fills']+[extra]))
            with self.assertRaises(ValueError):run.assemble(out)
        t._store(path,data)
        t._store(out/'总体规划.json',dict(site,style='改换主题'))
        self.assertEqual(t.roster(out,plan)['status'],'confirmation_required')
        with self.assertRaises(ValueError):run.build_from(out)

    def test_site_tour_and_five_checks_on_real_projection(self):
        out=self.out; delivery=out/'成品'
        site=dict(size=[33,24,33],ground_y=3,zones=[
            dict(id='garden',name='庭院',kind='garden',rect=[0,32,0,32]),
            dict(id='home',name='阅览室',kind='building',rect=[6,32,8,24],max_y=23),
            dict(id='path',name='入口',kind='road',rect=[15,16,1,8])],
            interfaces=[dict([('from','path'),('to','home')],at=[16,5,8],axis='z',group='main')])
        t._store(out/'总体规划.json',site)
        self.assertTrue(project.collect(out)['ok'])
        g,meta=example_house.scene()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(deliver.deliver(g,meta,delivery,'书屋',5023,auto_split=False,extract=False))
        report=project.collect(out,delivery=delivery,stops=[dict(name='庭院入口',feet=[16,5,3],target=[16,7,12])])
        self.assertTrue(report['ok'],report)
        self.assertEqual(len(report['images']),2)
        first=studio_finish.finish(out,delivery)
        self.assertEqual(first['verdict'],'prepare',first)
        self.assertFalse(first['ok'])
        record=dict(sha256=first['sha256'],evidence=first['evidence'],reviewer='单人流程测试',
                    checks={k:dict(ok=True,detail='测试记录：'+k) for k in ('工程','结构','需求','艺术','玩家')})
        t._store(out/'复核输入.json',record)
        result=studio_finish.finish(out,delivery,out/'复核输入.json')
        self.assertTrue(result['ok'],result)
        self.assertFalse(result['independent_review'])
        self.assertTrue((out/'验收/版本/0001/巡检/巡检.png').is_file())
