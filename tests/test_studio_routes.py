"""Offline policy and authorization tests; no DSH service or actual settings used."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/mc-structure-builder/scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import studio_routes as R
from studio_budget import ROLE_KEYS

A = dict(provider='mock', model='a')
B = dict(provider='mock', model='b')
TEAM = dict(designers=2, builders=1)
ROUTES = dict(roleModels={'designers': A}, seatModels={'designers': {'2': B}})
PROPOSAL = dict(**ROUTES, reason='参考相同地形的试建记录，第二席优先使用通过通行测试的方案。')


def grants(first='Alpha', second='Beta'):
    return dict(available=True, models=[dict(A, label=first), dict(B, label=second)])


class ModelRouting(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, value):
        path = self.root / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8-sig')
        return path

    def test_all_roles_and_canonical_seats(self):
        valid = {job: {'1': A, '127': B} for job in ROLE_KEYS}
        self.assertEqual(R.normalize_seats(valid), valid)
        for key in (True, 1, '0', '01', '-1', '128', '１', '1.0', '1 ', '+1', None):
            with self.subTest(key=key), self.assertRaises(ValueError):
                R.normalize_seats({'designers': {key: A}})
        for bad in ([], None, {'lead': {'1': A}}, {'designers': []}, {'designers': None}):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                R.normalize_seats(bad)

    def test_roles_and_seats_use_identical_strict_pairs(self):
        valid = dict(provider='P1', model='vendor/model-1.2+test@version_4')
        self.assertEqual(R.normalize_roles({'artistic': valid}), {'artistic': valid})
        for bad in (None, True, 'a', {}, {'provider': 'p'}, dict(A, apiKey='value'),
                    dict(A, provider='sk-demo'), dict(A, model=42), dict(A, model=''),
                    dict(A, model='A' * 129), dict(A, model='name\n'), dict(A, model='../x'),
                    dict(A, model='https://bad'), dict(A, provider='a;cmd'),
                    dict(A, model='v1/api_key'), dict(A, model='A..B')):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    R.normalize_roles({'builders': bad})
                with self.assertRaises(ValueError):
                    R.normalize_seats({'builders': {'1': bad}})

    def test_default_ignores_routes_legacy_and_manual_preserve_them(self):
        default = dict(ROUTES, modelPolicy='default')
        self.assertEqual(R.resolve(default, 'designers', 2), {})
        self.assertEqual(R.apply(default, TEAM)['modelRouting']['summary']['follow'], 3)
        for cfg in (ROUTES, dict(ROUTES, modelPolicy='manual')):
            self.assertEqual(R.resolve(cfg, 'designers', 1), A)
            self.assertEqual(R.resolve(cfg, 'designers', 2), B)
            self.assertEqual(R.resolve(cfg, 'builders', 1), {})
            project = R.apply(cfg, TEAM, grants())
            self.assertEqual(project.get('modelPolicy'), cfg.get('modelPolicy'))
            self.assertEqual(R.resolve(project, 'designers', 2), B)
        for index in (0, -1, 128, 1.0, True, '1'):
            with self.assertRaises(ValueError):
                R.resolve(default, 'designers', index)
        with self.assertRaises(ValueError):
            R.resolve(dict(modelPolicy='typo'), 'builders', 1)

    def test_file_handoff_fixed_roster_and_summary(self):
        models = self.write('models.json', grants())
        routing = self.write('routing.json', PROPOSAL)
        before = models.read_bytes(), routing.read_bytes()
        for policy in ('auto', 'speed', 'quality', 'economy'):
            cfg = dict(mode='premium', modelPolicy=policy, management={'mode': 'manual'},
                       team=TEAM, headcount=4, roleModels={}, seatModels={})
            original = deepcopy(cfg)
            project = R.apply(cfg, TEAM, models, str(routing))
            self.assertEqual(cfg, original)
            self.assertEqual(project['team'], original['team'])
            self.assertEqual(project['headcount'], 4)
            self.assertEqual(R.resolve(project, 'designers', 2), B)
            self.assertEqual(project['modelRouting'], dict(modelPolicy=policy, reason=PROPOSAL['reason'],
                summary=dict(total=3, explicit=2, follow=1, byModel=[dict(A, count=1), dict(B, count=1)])))
        self.assertEqual((models.read_bytes(), routing.read_bytes()), before)

    def test_reject_bad_proposal_and_authorization(self):
        cfg = dict(modelPolicy='quality')
        for invalid in (dict(PROPOSAL, team={'designers': 5}), dict(PROPOSAL, management={}),
                        dict(PROPOSAL, modelPolicy='auto'), dict(PROPOSAL, reason='  '), ROUTES,
                        dict(PROPOSAL, seatModels={'designers': {'3': A}}),
                        dict(PROPOSAL, roleModels={'reviewers': B}),
                        dict(PROPOSAL, roleModels={'designers': dict(A, provider='other')}),
                        dict(PROPOSAL, seatModels={'designers': {'2': dict(B, model='other')}})):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                R.recommend(cfg, TEAM, grants(), invalid)
        for invalid in (None, {}, dict(grants(), available=False), dict(grants(), available='false'),
                        dict(available=True, models=[A]), dict(available=True, models=[B])):
            with self.subTest(models=invalid):
                with self.assertRaises(ValueError):
                    R.apply(cfg, TEAM, invalid, PROPOSAL)
                with self.assertRaises(ValueError):
                    R.recommend(ROUTES, TEAM, invalid)

    def test_no_override_of_manual_policy_locks_or_explicit_seats(self):
        for cfg in (dict(modelPolicy='manual'), dict(modelPolicy='default'),
                    dict(modelPolicy='auto', management={'autoModels': False}),
                    dict(modelPolicy='auto', management={'modelLocks': ['designers']}),
                    dict(modelPolicy='auto', seatModels={'designers': {'2': A}})):
            with self.subTest(cfg=cfg), self.assertRaises(ValueError):
                R.apply(cfg, TEAM, grants(), PROPOSAL)
        cfg = dict(modelPolicy='auto', roleModels={'designers': A}, management={'modelLocks': ['designers']})
        with self.assertRaises(ValueError):
            R.apply(cfg, TEAM, grants(), PROPOSAL)  # role lock also covers new seats
        cfg = dict(modelPolicy='auto', seatModels={'designers': {'1': B}})
        project = R.apply(cfg, TEAM, grants(), PROPOSAL)
        self.assertEqual(project['seatModels']['designers'], {'1': B, '2': B})

    def test_economy_only_fills_unlocked_gaps_with_comparable_multiplier(self):
        cfg = dict(modelPolicy='economy', management={'modelLocks': ['builders']},
                   seatModels={'designers': {'1': A}})
        for labels in (('DeepSeek V4.1 Flash · x0.11', 'GLM-5 · x0.00'), ('Alpha (1x)', 'Beta [0.5x]')):
            project = R.apply(cfg, TEAM, grants(*labels))
            self.assertEqual(R.resolve(project, 'designers', 1), A)
            self.assertEqual(R.resolve(project, 'designers', 2), B)
            self.assertEqual(R.resolve(project, 'builders', 1), {})
            self.assertIn('倍率', project['modelRouting']['reason'])
        cfg['management']['autoModels'] = False
        self.assertEqual(R.recommend(cfg, TEAM, grants(*labels))['roleModels'], {})

    def test_no_guessing_on_names_ties_missing_rates_or_mixed_providers(self):
        mixed = grants('A · x0.1', 'B · x1')
        mixed['models'][0]['provider'] = 'other'
        for models in (None, mixed, grants('Turbo-4x', 'Premium-1x'), grants('A · x1', 'B · x1.00'),
                       grants('A · x1.0', 'B'), grants('A · x1.0', 'B · x-1')):
            for policy in ('auto', 'quality', 'speed', 'economy'):
                report = R.recommend(dict(modelPolicy=policy), TEAM, models)
                self.assertEqual(report['summary']['follow'], 3)
                self.assertIn('--routing', report['reason'])

    def test_validate_only_current_new_subagents(self):
        calls = [dict(tool='send_message', args={'agent': 'existing'}),
                 dict(tool='subagent', args={'prompt': 'default'})]
        R.validate_calls(calls, self.root / 'missing.json')
        calls.append(dict(tool='subagent', args=dict(B, prompt='new')))
        R.validate_calls(calls, self.write('authorized.json', grants()))
        with self.assertRaises(ValueError):
            R.validate_calls(calls)
        with self.assertRaises(ValueError):
            R.validate_calls(calls, dict(available=True, models=[A]))
        for args in (dict(provider='mock'), dict(model='b'), dict(provider=None, model=None)):
            with self.assertRaises(ValueError):
                R.validate_calls([dict(tool='subagent', args=args)], grants())


if __name__ == '__main__':
    unittest.main()
