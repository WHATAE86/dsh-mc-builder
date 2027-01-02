"""End-to-end launch arguments and live scheduling, without calling model providers."""
from pathlib import Path
import contextlib
import io
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/mc-structure-builder/scripts'))
import studio_team as t
import studio_run as run
import studio_manager as manager
import studio as studio

A=dict(provider='fixture',model='alpha')
B=dict(provider='fixture',model='beta')
CAT=dict(available=True,models=[A,B])


class Handoffs(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.out=self.root/'project'
        self.opts=dict(mode='master',maxAgents=8,projectLimit=30,parallelMode='host',draftQuality='quick',
                       modelPolicy='manual',roleModels={'designers':A},seatModels={'designers':{'2':B}},
                       scheduling='dependencies')
        t._store(self.root/'catalog.json',CAT)

    def plan(self,**changes):
        opts=dict(self.opts,**changes)
        t._store(self.root/'config.json',opts)
        args=['plan','--out',str(self.out),'--brief','精细内饰与完整园林','--size','420,240,420',
              '--data-version','5023','--settings-file',str(self.root/'config.json'),'--models',str(self.root/'catalog.json')]
        with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(t.main(args),0)
        p=t._load(self.out/'任务清单.json')
        r=t.roster(self.out,p);self.assertEqual(t.roster(self.out,p,r['digest'])['status'],'confirmed')
        return p

    def test_real_cli_and_revocation_before_first_routed_launch(self):
        plan=self.plan()
        first=run.next_batch(self.out,limit=36,running=1,models=CAT)
        self.assertEqual(first['stage'],'prepare')
        for c in first['calls']:
            r=c['role'];t._store(self.out/f'proposals/{r}.json',dict(schema=t.SCHEMA_PROPOSAL,kind='short',
                                  role=r,size=plan['size'],data_version=5023))
        path=self.out/'派发进度.json';before=path.read_bytes()
        with self.assertRaises(ValueError):run.next_batch(self.out,limit=36,running=1,models=dict(available=True,models=[A]))
        self.assertEqual(before,path.read_bytes())
        batch=run.next_batch(self.out,limit=36,running=1,models=CAT)
        self.assertEqual([c['args']['model'] for c in batch['calls']],['alpha','beta','alpha','alpha'])
        self.assertTrue(all('15000' in c['args']['prompt'] for c in batch['calls']))
        self.assertEqual(batch['timing']['completed'],3)
        self.assertIsNone(batch['timing']['etaSeconds'])

    def setup_build(self,mode='host'):
        plan=self.plan(parallelMode=mode,modelPolicy='default')
        for member in plan['roles']+plan['integrators']:
            data=dict(role=member['role'],kind=member['kind'],size=plan['size'],data_version=5023,
                      schema=t.SCHEMA_PROPOSAL,blocks=[[0,0,0,'stone']])
            if member['kind']=='integrate':data.update(schema=t.SCHEMA_INTEGRATOR,files_written=[member['opinion_file']])
            t._store(self.out/member['owned_files'][0],data)
        t._store(self.out/'融合方案.json',dict(ok=True,choice='whole',sources=['designers']))
        t._store(self.out/'派发进度.json',dict(plan=t._sha256(self.out/'任务清单.json'),pending=[],drafts=run._digest(self.out,plan['roles']),
                              reserved=6000,spent=0,waves=3,issued=[],startedStages=['prepare','design','integrate']))
        return plan

    def test_fifteen_workers_one_wave_with_no_dependencies(self):
        self.setup_build()
        result=run.next_batch(self.out,limit=36,running=1,compact=True)
        self.assertEqual((result['stage'],result['count']),('build',15))
        self.assertEqual(len(list((self.out/'派发简报').glob('*.md'))),15)
        self.assertTrue(all('派发简报' in c['args']['prompt'] for c in result['calls']))
        self.assertEqual(result['reserved'],96000)
        self.assertTrue(all('provider' not in c['args'] for c in result['calls']))

    def test_one_laggard_does_not_block_other_ready_workers(self):
        self.setup_build('fast')
        a=run.next_batch(self.out,limit=5,running=1)
        self.assertEqual(a['count'],4)
        for c in a['calls'][1:]:
            r=c['role'];t._store(self.out/f'施工/{r}.json',dict(role=r,blocks=[[1,2,3,'stone']],notes='测试'))
        b=run.next_batch(self.out,limit=5,running=2)
        self.assertEqual(b['count'],3)
        self.assertEqual(len({c['role'] for c in a['calls']+b['calls']}),7)
        self.assertEqual(b['reserved'],48000)
        self.assertEqual(b['timing']['inFlight'],4)
        self.assertEqual(run.next_batch(self.out,limit=5,running=5)['calls'],[])

    def test_policy_preset_roundtrip_and_checked_manager_proposal(self):
        app=studio.Studio(self.root/'home')
        app.execute('savePreset',dict(name='模型',settings=self.opts))
        saved=app.execute('state',{})['presets'][0]['settings']
        self.assertEqual(saved['draftQuality'],'auto')
        self.assertEqual(saved['modelPolicy'],'default')
        self.assertEqual(saved['seatModels'],{})
        for k in ('parallelMode','scheduling'):
            self.assertEqual(saved[k],self.opts[k])
        settings=dict(self.opts,mode='smart',modelPolicy='quality')
        t._store(self.root/'cfg',settings)
        t._store(self.root/'proposal',dict(team=dict(designers=2,builders=1),reason='依据主楼与配楼的两份设计安排分工，保留用户明确指定的设计模型，按真实施工难度仅需一名建筑师。'))
        t._store(self.root/'routes',dict(roleModels={'builders':B},reason='本项目用户指定的施工偏好'))
        args=['propose','--out',str(self.out),'--brief','书屋','--size','33,24,33','--data-version','5023',
              '--settings-file',str(self.root/'cfg'),'--models',str(self.root/'catalog.json'),
              '--proposal',str(self.root/'proposal'),'--routing',str(self.root/'routes')]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(manager.main(args),0)
            t._store(self.root/'routes',dict(roleModels={'builders':A},reason='新提案'))
            with contextlib.redirect_stderr(io.StringIO()):self.assertEqual(manager.main(args+['--confirmed']),1)
        self.assertFalse((self.out/'任务清单.json').exists())
