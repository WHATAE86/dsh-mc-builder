"""Exercise the real dispatcher with deterministic worker fixtures, not paid agents."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/mc-structure-builder/scripts'))
import studio_run as run
import studio_team as t
import studio_budget as b
import deliver
import example_house

TEAM = dict(zip(b.ROLE_KEYS, (2,2,6,3,3,2,2,2,2,1,2,1,1)))


class ProjectBatches(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out=Path(temp.name).resolve()

    def plan(self,**changes):
        opts=dict(maxAgents=8,projectLimit=30,customTeam=TEAM,autoBatch=True,tokenBudget=0,
                  roleModels={'roofers':dict(provider='test',model='roof-model')})
        opts.update(changes)
        plan=t.make_plan('测试住宅',self.out,mode='custom',settings=opts,size=[33,24,33],data_version=5023)
        t._store(self.out/'任务清单.json',plan)
        return plan

    def test_runtime_capacity_and_no_duplicate_reservations(self):
        self.plan()
        ask=lambda running:run.next_batch(self.out,limit=6,running=running)
        self.assertEqual(ask(6)['status'],'capacity')
        wave=ask(4)
        self.assertEqual(len(wave['calls']),2)
        self.assertEqual(ask(1)['status'],'waiting')
        self.assertEqual(ask(1)['reserved'],wave['reserved'])
        self.assertEqual(run.next_batch(self.out,limit=6,running=2,resume=True)['status'],'waiting')

    def test_no_batch_and_token_stops(self):
        with self.assertRaises(ValueError): self.plan(autoBatch=False)
        self.plan(tokenBudget=15999)
        self.assertEqual(run.next_batch(self.out,limit=8,running=1)['status'],'budget')

    def test_observed_usage_and_plan_change_stop(self):
        plan=self.plan(tokenBudget=20000)
        run.next_batch(self.out,limit=8,running=8,usage=35000)
        self.assertEqual(run.next_batch(self.out,limit=8,running=1,usage=55000)['status'],'budget')
        plan['roles'][0]['prompt']='other'
        t._store(self.out/'任务清单.json',plan)
        with self.assertRaises(ValueError):run.next_batch(self.out,limit=8,running=1)

    def test_complete_30_seat_job_with_real_build_and_review(self):
        plan=self.plan()
        self.assertEqual(b.summary(TEAM,plan['settings'])['tokenEstimate'],159500)
        source,meta=example_house.scene()
        blocks=[[int(x),int(y),int(z),source.get(x,y,z)] for y,x,z in zip(*source.blocks.nonzero())]
        patch={r['role']:blocks.pop() for r in plan['builders']}
        waves=[];names=set();evidence={}
        for iteration in range(15):
            result=run.next_batch(self.out,limit=8,running=1)
            status=result['status']
            if status=='dispatch':
                stage=result['stage'];waves.append((stage,result['count']))
                for call in result['calls']:
                    role=call['role'];args=call['args']
                    self.assertNotIn(args['name'],names);names.add(args['name'])
                    if call['job']=='roofers': self.assertEqual(args['model'],'roof-model')
                    else:self.assertNotIn('model',args)
                    if stage in ('prepare','design'):
                        path='proposals/'+role+'.json'
                        data=dict(schema=t.SCHEMA_PROPOSAL,role=role,kind='short' if stage=='prepare' else 'draft',
                                  size=plan['size'],data_version=5023,notes='fixture',files_written=[path])
                        if stage=='design':data.update(blocks=blocks,plan=meta)
                    elif stage=='integrate':
                        path='融合/'+role+'.json'
                        data=dict(schema=t.SCHEMA_INTEGRATOR,choice='whole',select='designers',files_written=[path])
                    elif stage=='build':
                        path='施工/'+role+'.json';data=dict(role=role,blocks=[patch[role]],notes='fixture')
                    else:
                        path='评审/'+role+'.json'
                        data=dict(schema=t.SCHEMA_OPINION,verdict='pass',issues=[],evidence=evidence,files_written=[path])
                    t._store(self.out/path,data)
            elif status=='preview':self.assertTrue((self.out/result['file']).is_file())
            elif status=='fuse':self.assertTrue(t.fuse(self.out)['ok'])
            elif status=='assemble':
                first=plan['builders'][0];file=self.out/first['owned_files'][0];original=t._load(file)
                t._store(file,dict(original,blocks=[[*blocks[0][:3],'minecraft:diamond_block']]))
                with self.assertRaises(ValueError):run.assemble(self.out)
                t._store(file,original)
                self.assertEqual(run.assemble(self.out)['workers'],11)
            elif status=='deliver':
                path=self.out/'装配方案.json';assembled=t._load(path);g,metadata=run.build_from(self.out)
                self.assertEqual(len(assembled['blocks']),source.stats()['non_air'])
                folder=self.out/'成品'
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertTrue(deliver.deliver(g,metadata,folder,'住宅',5023,auto_split=False,extract=False))
                evidence=dict(gate_ok=True,gate_sha256=t._sha256(folder/'交付审查报告.json'),
                              litematic_sha256=t._sha256(next(folder.glob('*.litematic'))),
                              fusion_sha256=t._sha256(self.out/'融合方案.json'),comparison_sha256=t._sha256(self.out/'方案对比.png'))
            elif status=='review':
                r=t.review(self.out);self.assertEqual(r['verdict'],'pass',r['issues']);break
            else:self.fail(status)
        else:self.fail('workflow did not finish')
        self.assertEqual(len(names),29)
        self.assertEqual(waves,[('prepare',4),('design',6),('integrate',3),('build',7),('build',4),('review',5)])
