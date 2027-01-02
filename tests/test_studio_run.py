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
import studio_fusion as panel
import studio_policy as policy
import deliver
import example_house

TEAM = dict(zip(b.ROLE_KEYS, (2,2,6,3,3,2,2,2,2,1,2,1,1)))


class ProjectBatches(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out=Path(temp.name).resolve()

    def plan(self,*,approved=True,**changes):
        opts=dict(maxAgents=8,projectLimit=30,customTeam=TEAM,autoBatch=True,tokenBudget=0,
                  roleModels={'roofers':dict(provider='test',model='roof-model')})
        opts.update(changes)
        plan=t.make_plan('测试住宅',self.out,mode='custom',settings=opts,size=[33,24,33],data_version=5023)
        t._store(self.out/'任务清单.json',plan)
        if approved and plan['settings']['subagents']:
            t.roster(self.out,plan,t.roster(self.out,plan)['digest'])
        return plan

    def test_unconfirmed_team_cannot_start_or_reserve_work(self):
        for mode in ('auto','manual','assisted'):
            with self.subTest(mode=mode):
                plan=self.plan(approved=False,management=dict(mode=mode,showPlan=False))
                listing=run.next_batch(self.out,limit=8,running=1,resume=True)
                self.assertEqual(listing['status'],'confirmation_required')
                self.assertEqual(listing['calls'],[])
                self.assertEqual(listing['headcount'],30)
                self.assertEqual(len(listing['members']),29)
                self.assertEqual([(g['count'],g['model']) for g in listing['modelGroups']],
                                 [(27,'跟随 DSH 默认'),(2,{'provider':'test','model':'roof-model'})])
                self.assertEqual(len(listing['stageGroups']['build']),11)
                self.assertNotIn('prompt',str(listing))
                self.assertTrue(any(row['model']=={'provider':'test','model':'roof-model'} for row in listing['members']))
                self.assertFalse((self.out/'派发进度.json').exists())
        t.roster(self.out,plan,listing['digest'])
        changed=self.plan(approved=False,roleModels={},management=dict(mode='assisted'))
        with self.assertRaises(ValueError):t.roster(self.out,changed,listing['digest'])
        self.assertEqual(run.next_batch(self.out,limit=8,running=1)['status'],'confirmation_required')
        self.assertFalse((self.out/'派发进度.json').exists())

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

    def test_board_independent_fallback_does_not_dispatch(self):
        self.plan()
        result=run.next_batch(self.out,limit=None,running=None,delegation=False)
        self.assertEqual(result['choices'],['solo','pause'])
        self.assertEqual(result['calls'],[])
        self.assertFalse((self.out/'派发进度.json').exists())
        self.plan(customTeam=b.normalize_team({}))
        self.assertEqual(run.next_batch(self.out,limit=1,running=1,delegation=False)['status'],'solo')

    def test_complete_30_seat_job_with_real_build_and_review(self):
        self.exercise(False)

    def test_same_three_integrators_used_in_four_stages(self):
        self.exercise(True)

    def test_fixed_presets_reach_full_scale_build_and_review(self):
        for mode,workers in [('standard',4),('premium',9),('master',15)]:
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d:
                self.out=Path(d).resolve()
                self.exercise(False,mode,workers)

    def exercise(self,shared,mode=None,workers=None):
        if mode:
            plan=t.make_plan('住宅，精细内饰与完整园林',self.out,mode=mode,settings=dict(maxAgents=8,projectLimit=33),size=[33,24,33],data_version=5023)
            t._store(self.out/'任务清单.json',plan)
            listing=t.roster(self.out,plan)
            self.assertEqual(listing['construction'],workers)
            self.assertEqual(t.roster(self.out,plan,listing['digest'])['status'],'confirmed')
        else:
            plan=self.plan(**(dict(management=dict(fusionMode='always',fusionScopes=list(policy.SCOPES)),
                     roleModels={'roofers':dict(provider='test',model='roof-model'),
                                 'integrators':dict(provider='test',model='panel-model')}) if shared else {}))
            self.assertEqual(b.summary(TEAM,plan['settings'])['tokenEstimate'],159500)
        source,meta=example_house.scene()
        blocks=[[int(x),int(y),int(z),source.get(x,y,z)] for y,x,z in zip(*source.blocks.nonzero())]
        patch={r['role']:blocks.pop() for r in plan['builders']}
        waves=[];names=set();evidence={}
        reused=[]
        for iteration in range(22):
            result=run.next_batch(self.out,limit=8,running=1)
            status=result['status']
            if status=='dispatch':
                stage=result['stage'];waves.append((stage,result['count']))
                for call in result['calls']:
                    role=call['role'];args=call['args']
                    if call['tool']=='send_message':
                        self.assertIn(args['agent'],names);self.assertNotIn('model',args)
                        self.assertEqual(args['agent'],'mc-'+role);reused.append(args['agent'])
                    else:
                        self.assertNotIn(args['name'],names);names.add(args['name'])
                    if not mode and call['job']=='roofers': self.assertEqual(args['model'],'roof-model')
                    elif shared and call['job']=='integrators' and call['tool']=='subagent':
                        self.assertEqual(args['model'],'panel-model')
                    else:self.assertNotIn('model',args)
                    if stage.startswith('fusion-'):
                        phase=result['phase'];path=panel._report_rel(phase,role)
                        digest=panel._sources(self.out,plan,phase,set(panel.PHASE_SCOPES[phase]))
                        self.assertTrue(all(v in args.get('message',args.get('prompt','')) for v in digest.values()))
                        data=dict(schema=panel.SCHEMA_FUSION_REPORT,role=role,phase=phase,source_sha256=digest,
                                  sources=list(digest),decision='merge',rules=['保留东侧庭院'],issues=[],rework=[],files_written=[path])
                    elif stage in ('prepare','design'):
                        if shared and stage=='design':self.assertIn('保留东侧庭院',args['prompt'])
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
                self.assertEqual(run.assemble(self.out)['workers'],workers or 11)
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
        if mode:
            self.assertEqual(len(names),plan['settings']['subagents'])
            self.assertEqual(sum(n for stage,n in waves if stage=='build'),workers)
            self.assertLessEqual(max(n for stage,n in waves),7)
            self.assertEqual(len(waves),plan['settings']['batchCount'])
            return
        self.assertEqual(len(names),29)
        self.assertEqual([w for w in waves if not w[0].startswith('fusion-')],
                         [('prepare',4),('design',6),('integrate',3),('build',7),('build',4),('review',5)])
        if shared:
            self.assertEqual(len(waves),9)
            self.assertEqual(len(reused),9)
            self.assertEqual(len(set(reused)),3)
            self.assertEqual(set(t._load(self.out/'设计规范.json')['decisions']),set(policy.PHASES))
            self.assertEqual(t._load(self.out/'派发进度.json')['reserved'],195500)
