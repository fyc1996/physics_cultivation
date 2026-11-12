"""Paired tests of the v59 personal representation and frozen inference."""
from copy import deepcopy
import unittest

import numpy as np

from prototype.npc_policy import brain_v57, brain_v59, goals_v55, plans_v56
from prototype.npc_policy.experience_v57 import _encode_trace, _step_logits
from prototype.npc_policy.policy_v55 import Teacher
from prototype.npc_policy.policy_v56 import _features
from prototype.shared_world.cultivation_runtime_v57 import MindRuntime, SocialWorld


A, B, C = 'actor.0', 'actor.1', 'actor.2'
MANIFEST = 'prototype/npc_policy/checkpoints/mind-v55-20261122-r1/width64-seed619/model.manifest.json'


class RepresentationTests(unittest.TestCase):
    def setUp(self):
        self.world = SocialWorld.fixture(count=4, seed=135)
        self.runtime = MindRuntime(self.world, Teacher())
        self.mind = self.runtime.minds[A]
        self.view = self.observe()
        goals_v55.refresh(self.mind.state, self.view)
        self.goals = self.mind.state['personal_goals']
        self.brain = plans_v56.create()

    def inputs(self, view):
        return brain_v59.inputs(view, self.mind, self.brain, self.goals)

    def observe(self):
        return self.runtime._context(self.world.observe(A))['observation']

    def _herbs(self):
        self.view['inventory'] = [
            dict(id=lot, item='res.dew_herb', quantity=10, potency=100)
            for lot in ('lot.1', 'lot.2')
        ]
        self.view['cultivation']['assays'] = {
            'lot.1': dict(at=self.view['at'], potency=85, freshness=76, qualified=True),
            'lot.2': dict(at=self.view['at'], potency=45, freshness=16, qualified=False),
        }

    def test_assay_is_joined_to_exact_lot_and_unknown_is_explicit(self):
        self._herbs()
        known = brain_v59.entity(self.view, self.mind, 'lot.1')
        weak = brain_v59.entity(self.view, self.mind, 'lot.2')
        np.testing.assert_allclose(known[[11, 19, 22, 23]], [.76, .85, 1, 1])
        np.testing.assert_allclose(weak[[11, 19, 22, 23]], [.16, .45, 1, 0])
        changed = deepcopy(self.view)
        changed['cultivation']['assays']['lot.1'], changed['cultivation']['assays']['lot.2'] = (
            changed['cultivation']['assays']['lot.2'], changed['cultivation']['assays']['lot.1'])
        np.testing.assert_array_equal(brain_v59.entity(changed, self.mind, 'lot.1'), weak)
        del changed['cultivation']['assays']['lot.1']
        unknown = brain_v59.entity(changed, self.mind, 'lot.1')
        np.testing.assert_array_equal(unknown[[11, 19, 22, 23]], [0, 0, 0, 0])
        self.assertFalse(np.array_equal(weak, unknown))

        # Holding inventory and marginal assay values fixed, the context
        # distinguishes what quantity is available at each quality.
        self.view['inventory'][0]['quantity'] = 9
        changed['inventory'][0]['quantity'] = 9
        changed['cultivation']['assays']['lot.1'] = self.view['cultivation']['assays']['lot.2']
        self.assertFalse(np.array_equal(self.inputs(self.view)['entities'], self.inputs(changed)['entities']))

    def test_bindings_survive_id_permutation_and_context_caps(self):
        self._herbs()
        self.view['social']['contacts'] = [B, C]
        self.view['interactions']['evidence'] = [self.report(B, 'proc.binder')]
        self.mind.state['relations'][B] = dict(affinity=20)
        self.view['inventory'].extend(
            dict(id=f'other.{i}', item='res.dew_herb', quantity=10) for i in range(40))
        renamed = {B: 'person.y', C: 'person.x', 'lot.1': 'lot.z', 'lot.2': 'lot.a',
                   **{f'other.{i}': f'renamed.{40 - i}' for i in range(40)}}
        changed = deepcopy(self.view)
        changed['social']['contacts'] = ['person.x', 'person.y']
        changed['interactions']['evidence'][0]['subject'] = 'person.y'
        changed['inventory'].reverse()
        for row in changed['inventory']:
            row['id'] = renamed[row['id']]
        changed['cultivation']['assays'] = {
            renamed[k]: v for k, v in changed['cultivation']['assays'].items()}
        first = self.inputs(self.view)
        options = [brain_v59.entity(self.view, self.mind, key) for key in (B, C, 'lot.1', 'lot.2')]
        self.mind.state['relations']['person.y'] = self.mind.state['relations'].pop(B)
        second = self.inputs(changed)
        for key in first:
            np.testing.assert_array_equal(first[key], second[key], err_msg=key)
        for key, option in zip((B, C, 'lot.1', 'lot.2'), options):
            np.testing.assert_array_equal(option, brain_v59.entity(changed, self.mind, renamed[key]))
        self.assertLess(len(first['entities']), len(changed['inventory']))
        np.testing.assert_array_equal(second['entities'][:, [22, 23]].max(axis=0), [1, 1])

    def report(self, peer, recipe, source='verified_personal_snapshot', recipient=A):
        return dict(subject=peer, to=recipient, topic='skills', at=self.view['at'],
                    source=source, value=dict(recipes=[recipe]))

    def test_skill_report_provenance_and_exact_recipe_follow_the_person(self):
        self.view['social']['contacts'] = [B, C]
        self.view['interactions']['evidence'] = [
            self.report(B, 'proc.binder'),
            self.report(C, 'proc.medium1', 'speaker_claim'),
            self.report(C, 'proc.binder', recipient=B),
        ]
        self.view['interactions']['evidence'].append(
            dict(subject=B, to=A, topic='money', at=self.view['at'],
                 value=42, source='verified_personal_snapshot'))
        verified = brain_v59.entity(self.view, self.mind, B, recipe='proc.binder')
        claimed = brain_v59.entity(self.view, self.mind, C, recipe='proc.binder')
        np.testing.assert_array_equal(verified[[11, 17, 18, 22, 23]], [1, 1, 1, 0, 1])
        np.testing.assert_array_equal(claimed[[11, 17, 18, 22, 23]], [0, 0, 1, 1, 0])
        swapped = deepcopy(self.view)
        swapped['interactions']['evidence'][0]['subject'] = C
        swapped['interactions']['evidence'][1]['subject'] = B
        np.testing.assert_array_equal(brain_v59.entity(swapped, self.mind, B, recipe='proc.binder'), claimed)
        self.view['interactions']['evidence'] = [self.report(B, 'proc.binder', recipient=C)]
        unknown = brain_v59.entity(self.view, self.mind, B, recipe='proc.binder')
        np.testing.assert_array_equal(unknown[[11, 17, 18, 22, 23]], [0, 0, 0, 0, 0])

    def test_same_personal_view_ignores_hidden_skills(self):
        first = self.inputs(self.view)
        first_peer = brain_v59.entity(self.view, self.mind, B)
        self.world.state['actors'][B]['supply_recipes'] = ['proc.binder', 'proc.medium1']
        second_view = self.observe()
        self.assertEqual(self.view, second_view)
        for key, value in self.inputs(second_view).items():
            np.testing.assert_array_equal(first[key], value)
        np.testing.assert_array_equal(first_peer, brain_v59.entity(second_view, self.mind, B))

    def test_consented_skill_snapshot_has_its_own_provenance(self):
        self.view['social']['contacts'] = [B, C]
        proof = self.report(B, 'proc.medium1', 'consented_snapshot')
        self.view['social_rules'] = {'disclosures': [proof, self.report(C, 'proc.binder', recipient=B)]}
        shared = brain_v59.entity(self.view, self.mind, B)
        np.testing.assert_array_equal(shared[[14, 17, 18, 22, 23]], [1, 1, 1, 1, 0])
        unseen = brain_v59.entity(self.view, self.mind, C)
        np.testing.assert_array_equal(unseen[[14, 17, 18, 22, 23]], [0, 0, 0, 0, 0])

    def test_inventory_claim_without_lot_id_cannot_supply_lot_features(self):
        self.view['interactions']['evidence'] = [
            dict(subject=B, to=A, topic='inventory', at=self.view['at'], source='speaker_claim',
                 value=[dict(item='res.dew_herb', quantity=30)]),
            dict(subject=C, to=A, topic='inventory', at=self.view['at'], source='verified_personal_snapshot',
                 value=[dict(id='observed.lot', item='res.dew_herb', quantity=6)]),
        ]
        unseen = brain_v59.entity(self.view, self.mind, 'unseen.lot')
        observed = brain_v59.entity(self.view, self.mind, 'observed.lot')
        np.testing.assert_array_equal(unseen[[1, 10, 13, 17, 18]], [0, 0, 0, 0, 0])
        np.testing.assert_array_equal(observed[[1, 13, 17, 18, 22]], [1, 1, 1, 1, 0])
        self.assertGreater(observed[10], 0)

    def test_organization_representation_tracks_local_duty_and_access(self):
        org = self.view['cultivation']['sect']['id']
        self.view['society']['organizations'] = [
            dict(id=org, place=self.view['society']['location'], member=True, vacancies=8),
            dict(id='another-org', place=self.view['society']['location'], member=True, vacancies=8),
        ]
        self.view['cultivation']['sect'].update(member=True, contributed_grams=4, required_grams=10,
                                              authorized=False)
        owing = brain_v59.entity(self.view, self.mind, org)
        other = brain_v59.entity(self.view, self.mind, 'another-org')
        self.view['social_rules'] = {'duty': dict(organization=org, local=True, member=True,
                                                 required_grams=10, contributed_grams=10, authorized=True),
                                     'cases': [dict(id='case.8', organization=org)]}
        fulfilled = brain_v59.entity(self.view, self.mind, org)
        self.assertGreater(owing[10], fulfilled[10])
        np.testing.assert_allclose(owing[[12, 14, 15, 17, 18, 22, 23]], [.4, 0, 0, 0, 1, 1, 1])
        np.testing.assert_array_equal(fulfilled[[12, 14, 15, 17, 18, 22, 23]], [1, 1, 1, 0, 1, 1, 1])
        np.testing.assert_array_equal(fulfilled, brain_v59.entity(self.view, self.mind, 'case.8'))
        np.testing.assert_array_equal(other, brain_v59.entity(self.view, self.mind, 'another-org'))

    def test_equal_count_routes_expose_time_cost_risk_progress_and_commitment(self):
        def row(seconds, **facts):
            return dict(action=dict(verb='work', terms=dict(seconds=seconds)), facts54=facts)

        fast = row(60, cost=.05, uncertainty=.2, progress=.3, commitment=.1)
        slow = row(7200, cost=.8, risk=.7, progress=.8, commitment=.9)
        left, right = [
            brain_v59.route_values(self.view, self.mind, self.goals[0], 'work', [r], [], 'replan')
            for r in (fast, slow)]
        self.assertEqual(left[:4], right[:4])
        self.assertEqual(8, len(left))
        self.assertTrue(all(0 <= a < b <= 1 for a, b in zip(left[4:], right[4:])))
        self.assertEqual(.1, brain_v59.option_values(self.view, self.mind, row=fast)[4])
        self.assertEqual(.9, brain_v59.option_values(self.view, self.mind, row=slow)[4])
        spec = dict(kind='teaching', peer=B, fixed=dict(teacher=B, recipe='proc.binder'),
                    axes=dict(seconds=(1800, 3600), fee=(2, 8)))
        values = brain_v59.route_values(self.view, self.mind, self.goals[0], 'propose/teaching',
                                       [], [spec], 'replan')
        self.assertEqual(values[2], 1)
        self.assertTrue(all(0 < v <= 1 for v in values[4:]))

    def test_capture_replays_unchanged_model_and_legacy_logits_under_ablation(self):
        import torch

        self._herbs()
        ablated = brain_v57.inputs(self.view, self.mind, self.brain, self.goals)
        data = self.inputs(self.view)
        self.assertFalse(np.array_equal(ablated['entities'], data['entities']))
        for key in ('self_state', 'recurrent', 'goals', 'plans'):
            np.testing.assert_array_equal(ablated[key], data[key])
        goal = self.goals[0]
        alternatives = [_features(goal, 'cultivation_identify', 'replan',
                                  brain_v59.entity(self.view, self.mind, target))
                        for target in ('lot.1', 'lot.2')]
        self.assertFalse(np.array_equal(*alternatives))

        scorer = brain_v59.Scorer(MANIFEST)
        old = brain_v57.Scorer(MANIFEST)
        self.assertIsInstance(scorer, brain_v57.Scorer)
        self.assertNotEqual(scorer.identity, old.identity)
        self.assertNotEqual(scorer.source, old.source)
        self.assertEqual(old.metadata['parameters_sha256'], scorer.metadata['parameters_sha256'])
        self.assertTrue(all(not p.requires_grad for p in scorer.model.inherited.parameters()))
        features = np.stack((np.zeros(504, np.float32), np.ones(504, np.float32)))
        np.testing.assert_array_equal(old.legacy(features), scorer.legacy(features))
        old_latent, old_hidden, old_scores = old.context(self.view, self.mind, self.brain, self.goals)
        ablated_latent, ablated_hidden, ablated_scores = brain_v57.Scorer.context(
            scorer, self.view, self.mind, self.brain, self.goals)
        self.assertTrue(torch.equal(old_latent, ablated_latent))
        self.assertEqual(old_hidden, ablated_hidden)
        np.testing.assert_array_equal(old_scores, ablated_scores)
        np.testing.assert_array_equal(old.stage('target', old_latent, alternatives),
                                      scorer.stage('target', ablated_latent, alternatives))
        latent, _, scores = scorer.context(self.view, self.mind, self.brain, self.goals)
        stages = [
            dict(stage='personal_goal', selected=0, features={k: v.tolist() for k, v in data.items()}),
            dict(stage='target', selected=0, features=[v.tolist() for v in alternatives]),
        ]
        encoded, steps = _encode_trace({'trace': stages}, next(scorer.model.parameters()))
        with torch.no_grad():
            captured = scorer.model.condition(encoded)
            np.testing.assert_array_equal(scores, _step_logits(scorer.model, captured, encoded, steps[0]).numpy())
            np.testing.assert_array_equal(scorer.stage('target', latent, alternatives),
                                          _step_logits(scorer.model, captured, encoded, steps[1]).numpy())
