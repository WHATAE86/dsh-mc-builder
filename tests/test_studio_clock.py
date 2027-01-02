"""Exercise only local temporary projects and a controlled wall clock."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/mc-structure-builder/scripts'))
import studio_clock as clock


class ClockTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        timer = patch.object(clock, 'time')
        self.time = timer.start().time
        self.time.return_value = 0
        self.addCleanup(timer.stop)
        self.plan = dict(size=[32, 20, 32], data_version=5023,
                         roles=[dict(role=r, stage='design', owned_files=[r + '.json']) for r in 'ab'],
                         builders=[dict(role='c', stage='build')],
                         settings=dict(selection='manual', tokenBudget=50000))
        self.project('current')

    def project(self, name):
        self.out = self.root / name
        self.out.mkdir()
        raw = json.dumps(self.plan).encode()
        (self.out / clock.PLAN).write_bytes(raw)
        self.state = dict(plan=hashlib.sha256(raw).hexdigest(), spent=120, reserved=6000, waves=0, pending=[])
        self.save()
        return self.out

    def save(self):
        (self.out / clock.STATE).write_text(json.dumps(self.state, allow_nan=False), encoding='utf8')

    def tick(self, now, status, stage=None, *, calls='', done='', pending='', running=1):
        self.time.return_value = now
        self.state.update(pending=list(pending), waves=self.state['waves'] + int(bool(calls)))
        result = dict(status=status, stage=stage, calls=[dict(role=r) for r in calls], _completed=set(done))
        summary = clock.record(self.out, self.plan, self.state, result, running, 4)
        self.assertNotIn('_completed', result)
        json.dumps(summary, allow_nan=False)
        self.save()
        return summary

    def test_overlapping_waves_count_only_verified_work(self):
        first = self.tick(10, 'dispatch', 'design', calls='ab', pending='ab')
        self.assertEqual((first['completed'], first['inFlight'], first['queued']), (0, 2, 1))
        self.assertEqual((first['running'], first['limit'], first['observed'], first['reserved'], first['budget']),
                         (1, 4, 120, 6000, 50000))
        one = self.tick(14, 'waiting', done='a', pending='ab', running=3)
        self.assertEqual((one['completed'], one['inFlight'], one['queued']), (1, 1, 1))
        self.tick(15, 'waiting', done='a', pending='b')
        self.assertEqual(len(self.state['timing']['points']), 2)
        last = self.tick(19, 'preview', done='ab')
        self.assertEqual(self.state['timing']['batches'][0]['end'], 19)
        self.assertIsNone(last['etaSeconds'])
        self.assertFalse(last['awaitingSelection'])
        self.tick(29, 'fuse', done='ab')
        self.tick(33, 'fuse', done='ab')
        self.time.return_value = 40
        self.assertEqual(clock.status(self.out)['selectionSeconds'], 11)
        clock.selected(self.state)
        self.time.return_value = 42
        clock.selected(self.state)
        build = self.tick(48, 'dispatch', 'build', calls='c', done='ab', pending='c')
        self.assertEqual((build['wallSeconds'], build['selectionSeconds']), (38, 11))
        self.assertFalse(build['awaitingSelection'])

    def test_early_wait_keeps_previous_verified_roles_unless_missing_or_redone(self):
        self.tick(10, 'dispatch', 'design', calls='ab', pending='ab')
        (self.out / 'a.json').touch()
        (self.out / 'b.json').touch()
        self.tick(12, 'dispatch', 'build', calls='c', done='ab', pending='c')
        self.assertEqual(self.tick(13, 'waiting', pending='c')['completed'], 2)
        (self.out / 'a.json').unlink()
        self.assertEqual(self.tick(15, 'waiting', pending='c')['completed'], 1)
        self.state['designRound'] = dict(number=2, targets=['b'])
        self.save()
        self.assertEqual(clock.status(self.out)['completed'], 0)

    def test_fusion_reuse_and_resume_do_not_invent_completion(self):
        self.plan['integrators'] = [dict(role='i', stage='integrate')]
        self.plan['settings']['fusionPhases'] = ['build']
        self.state['fusion'] = {'build': dict(status='dispatch', dispatched=True, pending=['i'], inFlight=['i'])}
        panel = self.tick(10, 'dispatch', 'fusion-build', calls='i', done='abc')
        self.assertEqual((panel['total'], panel['completed'], panel['inFlight']), (4, 3, 1))
        self.tick(15, 'dispatch', 'fusion-build', calls='i', done='abc')
        self.assertTrue(self.state['timing']['batches'][0]['interrupted'])
        self.state['fusion']['build'].update(status='fused', decision={'votes': {'i': {}}})
        end = self.tick(20, 'review', done='abc')
        self.assertEqual((end['completed'], end['inFlight']), (4, 0))
        self.assertEqual(self.state['timing']['batches'][1]['end'], 20)

    def test_legacy_and_backwards_clock(self):
        self.state.update(waves=2, pending=['b'])
        self.save()
        before = (self.out / clock.STATE).read_bytes()
        old = clock.status(self.out)
        self.assertIsNone(old['wallSeconds'])
        self.assertEqual(old['inFlight'], 1)
        self.assertIsNone(clock.finish(self.out, dict(verdict='pass', ok=True, evidence='x')))
        self.assertEqual((self.out / clock.STATE).read_bytes(), before)
        self.assertTrue(self.tick(100, 'waiting', pending='b', done='a')['partial'])
        self.assertEqual(self.tick(110, 'waiting', pending='b', done='a')['wallSeconds'], 10)
        self.assertEqual(self.tick(98, 'waiting', pending='b', done='a')['wallSeconds'], 10)

    def test_finish_freezes_only_on_pass_and_never_touches_audit_or_other_lock(self):
        self.tick(10, 'dispatch', 'design', calls='ab', pending='ab')
        self.tick(19, 'review', done='abc')
        self.time.return_value = 20
        clock.finish(self.out, dict(verdict='rework', ok=False, evidence='r'))
        self.time.return_value = 25
        self.assertEqual(clock.status(self.out)['wallSeconds'], 15)
        audit = self.out / '验收/验收.json'
        audit.parent.mkdir()
        info = dict(verdict='pass', ok=True, evidence='accepted')
        raw = json.dumps(info).encode()
        audit.write_bytes(raw)
        lock = self.out / '.studio-dispatch.lock'
        lock.touch()
        self.assertIsNone(clock.finish(self.out, info))
        self.assertTrue(lock.exists())
        lock.unlink()
        self.assertEqual(clock.finish(self.out, info)['wallSeconds'], 15)
        self.time.return_value = 2000
        self.assertEqual(clock.finish(self.out, info)['wallSeconds'], 15)
        self.assertEqual(clock.status(self.out)['wallSeconds'], 15)
        self.assertEqual(audit.read_bytes(), raw)
        self.assertEqual(info, json.loads(raw))

    def accepted(self, name, end):
        out = self.project(name)
        self.tick(100, 'dispatch', 'design', calls='ab', pending='ab')
        self.tick(110, 'fuse', done='ab')
        self.tick(150, 'dispatch', 'build', calls='c', done='ab', pending='c')
        self.tick(160, 'review', done='abc')
        info = dict(verdict='pass', ok=True, evidence=name)
        (out / '验收').mkdir()
        (out / '验收/验收.json').write_text(json.dumps(info), encoding='utf8')
        self.time.return_value = end
        self.assertIsNotNone(clock.finish(out, info))
        return out

    def test_history_requires_consent_three_distinct_matching_audits_and_no_persistence(self):
        current = self.out
        self.tick(500, 'dispatch', 'design', calls='ab', pending='ab')
        before = (current / clock.STATE).read_bytes()
        with patch.object(clock, '_load', side_effect=AssertionError('no read before consent')):
            with self.assertRaises(ValueError):
                clock.status(current, history=[self.root / 'private'])
        a, b, c = [self.accepted(name, end) for name, end in [('a', 170), ('b', 180), ('c', 190)]]
        self.plan['settings']['selection'] = 'auto'
        other = self.accepted('different', 1000)
        self.time.return_value = 505
        history = [current, a, a, b, other, self.root / 'missing']
        summary = clock.status(current, history=history, allow_history=True)
        self.assertEqual(summary['samples'], 2)
        self.assertIsNone(summary['etaSeconds'])
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            clock.main(['status', '--out', str(current), '--allow-history', '--history', *map(str, [a, b, c])])
        estimate = json.loads(stdout.getvalue())
        self.assertEqual((estimate['samples'], estimate['etaSeconds']), (3, 45))  # 90 - 40 choice - 5 elapsed
        self.assertIsNone(clock.status(current)['etaSeconds'])
        self.assertEqual((current / clock.STATE).read_bytes(), before)
        (c / '验收/验收.json').write_text('{}', encoding='utf8')
        self.assertIsNone(clock.status(current, history=[a, b, c], allow_history=True)['etaSeconds'])


if __name__ == '__main__':
    unittest.main()
