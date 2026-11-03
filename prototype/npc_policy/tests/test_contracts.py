"""Real contract boundary tests; no world or model is mocked into existence."""
import copy
import json
import math
import unittest
from dataclasses import replace
from pathlib import Path

from prototype.npc_policy.contracts import (
    Candidate, DecisionRequest, DecisionResult, KnowledgeValue, PolicyManifest,
    read_legacy_qwen_input, validate_batch, validate_result, validate_experiment,
)


def manifest(**changes):
    return PolicyManifest(rule_binding='shared-world/0.2:audit',
                          content_binding='shared-autonomy-profile/0.1:audit', **changes)


def request(**changes):
    values = dict(request_id='world-a/request-1', actor_id=0, k_version=1, at=0,
                  view={'self.money': KnowledgeValue('known', 0, source='direct', observed_at=0)},
                  preferences={'growth': 80, 'wealth': 20}, goal=None, plan=None, memories=(),
                  candidates=(Candidate(0, 'wait', 'review_later',
                                        ({'verb': 'wait', 'quantity': 10800},),
                                        {'cash': 0, 'seconds': 172800}),))
    values.update(changes)
    return DecisionRequest(**values)


def result(req, **changes):
    values = dict(request_id=req.request_id, actor_id=req.actor_id,
                  k_version=req.k_version, choice=0, backend_kind='rule',
                  source='RULE_BASELINE', model_id='rule/baseline', elapsed_ms=0.0)
    values.update(changes)
    return DecisionResult(**values)


class ContractTests(unittest.TestCase):
    def test_roundtrip_preserves_unknown_and_known_zero(self):
        req = request(view={'self.money': KnowledgeValue('known', 0, source='direct', observed_at=0),
                            'stock.res.charcoal': KnowledgeValue('unknown')})
        restored = DecisionRequest.from_dict(json.loads(json.dumps(req.to_dict())))
        validate_batch([restored], manifest())
        self.assertEqual(restored.fact('self.money').value, 0)
        self.assertEqual(restored.fact('stock.res.charcoal').state, 'unknown')
        self.assertIsNone(restored.fact('stock.res.charcoal').value)
        self.assertEqual(restored.fact('stock.res.binder').state, 'unknown')

    def test_unsupported_version_rejected(self):
        for key in ('schema', 'knowledge_schema', 'action_schema'):
            payload = request().to_dict()
            payload[key] = 'unsupported/99'
            with self.subTest(key=key), self.assertRaises(ValueError):
                DecisionRequest.from_dict(payload)
        with self.assertRaises(ValueError):
            replace(manifest(), feature_schema='unrecognized/99', feature_count=10)
        with self.assertRaises(ValueError):
            replace(manifest(), schema='unsupported/99')

    def test_duplicate_request_id_rejected(self):
        a = request()
        with self.assertRaises(ValueError):
            validate_batch([a, replace(a, actor_id=1)], manifest())
        validate_batch([a, replace(a, actor_id=1, request_id='world-a/request-2')], manifest())

    def test_cross_actor_result_rejected(self):
        req = request()
        with self.assertRaises(ValueError):
            validate_result(req, result(req, actor_id=1), manifest())
        validate_result(req, result(req), manifest())

    def test_stale_or_other_request_result_rejected(self):
        req = request(k_version=2)
        for changes in ({'k_version': 1}, {'request_id': 'another-request'}, {'choice': 1},
                        {'choice': True}, {'elapsed_ms': -1}, {'elapsed_ms': math.nan}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_result(req, result(req, **changes), manifest())

    def test_unsupported_capability_rejected(self):
        req = request()
        with self.assertRaises(ValueError):
            replace(req.candidates[0], strategy='breakthrough')
        with self.assertRaises(ValueError):
            replace(manifest(), supported_capabilities=('combat',))
        with self.assertRaises(ValueError):
            validate_batch([req], replace(manifest(), supported_capabilities=('cultivation',)))

    def test_knowledge_states_require_evidence_and_do_not_invent_values(self):
        invalid = [dict(state='unknown', value=0), dict(state='known', value=0),
                   dict(state='estimate', lower=5, upper=2, source='inference', observed_at=0),
                   dict(state='known', value=3, source='claim', observed_at=0),
                   dict(state='conflicted', source='claim', observed_at=0, evidence_refs=('one',)),
                   dict(state='not_applicable', value=0), dict(state='unknown', source='world_truth')]
        for values in invalid:
            with self.subTest(values=values), self.assertRaises(ValueError):
                KnowledgeValue(**values)
        req = request(view={
            'stock.res.charcoal': KnowledgeValue('estimate', source='inference', observed_at=0,
                                                lower=1, upper=9, evidence_refs=('inspection-1',)),
            'stock.res.binder': KnowledgeValue('known', 0, source='claim', observed_at=0,
                                              declared_by='npc-9', evidence_refs=('notice-9',)),
            'stock.res.clean_water': KnowledgeValue('stale', 2, source='inspection', observed_at=0),
            'stock.res.ink': KnowledgeValue('not_applicable'),
        }, at=3600)
        again = DecisionRequest.from_dict(req.to_dict())
        self.assertEqual(again.fact('stock.res.charcoal').upper, 9)
        self.assertEqual(again.fact('stock.res.binder').declared_by, 'npc-9')
        self.assertEqual(again.fact('stock.res.clean_water').state, 'stale')

    def test_field_registry_rejects_hidden_or_unbounded_engine_fields(self):
        for name in ('seed', 'actors', 'self.remainder', 'self.true_lifespan', 'scores'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                request(view={name: KnowledgeValue('known', 1, source='direct', observed_at=0)})
        with self.assertRaises(ValueError):
            request(at=0, view={'self.money': KnowledgeValue('known', 3, source='direct', observed_at=1)})

    def test_strict_ranges_and_types(self):
        for changes in ({'actor_id': True}, {'actor_id': -1}, {'k_version': 0},
                        {'at': 2**63}, {'preferences': {'growth': 101}},
                        {'preferences': {'growth': 4.5}}, {'candidates': ()},
                        {'request_id': ''}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                request(**changes)
        with self.assertRaises(ValueError):
            request(view={'self.progress': KnowledgeValue('known', 10001, source='direct', observed_at=0)})
        with self.assertRaises(ValueError):
            request(view={'self.busy': KnowledgeValue('known', 1, source='direct', observed_at=0)})

    def test_request_is_detached_read_only_snapshot(self):
        prefs = {'growth': 80}
        steps = [{'verb': 'wait', 'quantity': 10800}]
        c = Candidate(0, 'wait', 'review_later', steps, {'cash': 0, 'seconds': 172800})
        req = request(preferences=prefs, candidates=[c])
        prefs['growth'] = 1
        steps[0]['quantity'] = 3600
        self.assertEqual(req.preferences['growth'], 80)
        self.assertEqual(req.candidates[0].steps[0]['quantity'], 10800)
        with self.assertRaises(TypeError):
            req.preferences['growth'] = 1
        wire = req.to_dict()
        wire['candidates'][0]['steps'][0]['quantity'] = 3600
        self.assertEqual(req.candidates[0].steps[0]['quantity'], 10800)

    def test_candidate_rejects_rule_scores_and_unknown_verbs(self):
        data = request().candidates[0].to_dict()
        data['scores'] = {'growth': 10}
        with self.assertRaises(ValueError):
            Candidate.from_dict(data)
        data.pop('scores')
        data['steps'] = [{'verb': 'teleport'}]
        with self.assertRaises(ValueError):
            Candidate.from_dict(data)
        with self.assertRaises(ValueError):
            replace(request().candidates[0], budget={'cash': 12, 'seconds': -1})

    def test_empty_manifest_cannot_be_deployed_as_a_network(self):
        with self.assertRaises(ValueError):
            manifest().require_deployable()
        req = request()
        with self.assertRaises(ValueError):
            validate_result(req, result(req, backend_kind='policy_network', source='NETWORK_NEW',
                                        model_id='not-trained', call_id='call-1'), manifest())

    def test_network_result_binds_model_digest_and_features(self):
        m = manifest(model_id='trial-1', model_sha256='a' * 64,
                     feature_schema='npc-policy-features/0.1', feature_count=20)
        req = request()
        good = result(req, backend_kind='policy_network', source='NETWORK_NEW',
                      model_id='trial-1', model_sha256='a' * 64,
                      feature_schema='npc-policy-features/0.1', call_id='batch-1/actor-0')
        validate_result(req, good, m)
        for changes in ({'model_id': 'other-model'}, {'model_sha256': 'b' * 64},
                        {'feature_schema': 'npc-policy-features/99'}, {'error': 'call failed'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_result(req, replace(good, **changes), m)

    def test_goal_plan_and_cumulative_budget_roundtrip(self):
        goal = {'goal_id': 'goal-7', 'kind': 'earn_from_crafting', 'status': 'active',
                'parent_id': 'life-project-1', 'known_since': 0, 'cause_refs': ['observed-need-1']}
        plan = {'plan_id': 'plan-8', 'goal_id': 'goal-7', 'source_request_id': 'earlier-request',
                'strategy': 'wait', 'steps': [{'verb': 'wait', 'quantity': 10800}],
                'cursor': 0, 'status': 'active', 'created_at': 0,
                'budget': {'cash': 12, 'seconds': 172800}, 'cash_spent': 10, 'blocked_reason': None}
        req = DecisionRequest.from_dict(request(goal=goal, plan=plan, at=3600).to_dict())
        self.assertEqual(req.goal['parent_id'], 'life-project-1')
        self.assertEqual(req.plan['cash_spent'], 10)
        for changes in ({'cash_spent': 13}, {'cursor': 1}, {'created_at': 3601}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                request(goal=goal, plan={**plan, **changes}, at=3600)
        with self.assertRaises(ValueError):
            request(goal={**goal, 'parent_id': 'goal-7'})

    def test_quoted_terms_bind_target_and_do_not_assert_completion(self):
        terms = {'id': 3, 'maker': 9, 'kind': 'sell', 'item': 0, 'quantity': 1000,
                 'price': 2, 'status': 'open', 'expires': 172800, 'declined_by_me': False}
        option = Candidate(0, 'buy_material', 'obtain_known_offer',
                           [{'verb': 'accept', 'target': 3}], {'cash': 12, 'seconds': 172800}, terms)
        req = request(candidates=[option])
        validate_batch([req], manifest())
        self.assertEqual(req.candidates[0].terms['status'], 'open')
        with self.assertRaises(ValueError):
            replace(option, steps=({'verb': 'accept', 'target': 4},))
        with self.assertRaises(ValueError):
            replace(option, terms={**terms, 'world_seller_money': 123})
        plan = {'plan_id': 'plan-3', 'goal_id': 'g-3', 'source_request_id': 'old-request',
                'strategy': 'buy_material', 'steps': [{'verb': 'accept', 'target': 3}],
                'cursor': 0, 'status': 'active', 'created_at': 0,
                'budget': {'cash': 12, 'seconds': 172800}, 'cash_spent': 10,
                'blocked_reason': None, 'terms': terms}
        restored = DecisionRequest.from_dict(request(plan=plan).to_dict())
        self.assertEqual(restored.plan['terms']['price'], 2)
        with self.assertRaises(ValueError):
            request(plan={**plan, 'steps': [{'verb': 'process'}]})

    def test_memories_and_wire_fields_cannot_carry_future_or_whole_world(self):
        memory = {'subject_ref': 'npc-9', 'kind': 'CancelledByPartner', 'event_ref': 'e-1',
                  'known_at': 3600, 'count': 1, 'source': 'execution_feedback'}
        req = request(at=3600, memories=[memory])
        self.assertEqual(DecisionRequest.from_dict(req.to_dict()).memories[0]['count'], 1)
        with self.assertRaises(ValueError):
            request(at=0, memories=[memory])
        with self.assertRaises(ValueError):
            DecisionRequest.from_dict({**req.to_dict(), 'world': {'actors': []}})

    def test_personal_work_and_agreements_retain_known_responsibility(self):
        work = {'kind': 'learn', 'actor': 0, 'owner': 9, 'reference': 3, 'due': 28800,
                'role': 'pupil', 'cancel_effect': 'paid tuition not refunded'}
        agreement = {'id': 3, 'kind': 'teach', 'maker': 9, 'taker': 0, 'price': 2,
                     'status': 'running', 'expires': 172800}
        req = request(ongoing=[work], agreements=[agreement])
        restored = DecisionRequest.from_dict(req.to_dict())
        self.assertEqual(restored.ongoing[0]['due'], 28800)
        self.assertEqual(restored.agreements[0]['price'], 2)
        with self.assertRaises(ValueError):
            request(ongoing=[{**work, 'actor': 1}])
        with self.assertRaises(ValueError):
            request(agreements=[{**agreement, 'taker': 1}])

    def test_composite_plan_requires_all_executable_capabilities(self):
        option = Candidate(0, 'gather_and_make', 'prepare_crafting_inputs',
                           [{'verb': 'gather', 'item': 0, 'quantity': 1000}, {'verb': 'process'},
                            {'verb': 'sell', 'item': 3, 'quantity': 200, 'price': 6}],
                           {'cash': 12, 'seconds': 172800})
        with self.assertRaises(ValueError):
            validate_batch([request(candidates=[option])],
                           manifest(supported_capabilities=('processing',)))

    def test_strategy_resource_semantics_match_actual_steps_and_quote(self):
        budget = {'cash': 12, 'seconds': 172800}
        bad = [
            ('sell_ink', 'earn_from_owned_ink', [{'verb': 'sell', 'item': 0, 'quantity': 1000, 'price': 2}]),
            ('sell_material', 'earn_from_owned_material', [{'verb': 'sell', 'item': 3, 'quantity': 200, 'price': 5}]),
            ('make_and_sell', 'earn_from_crafting', [{'verb': 'process'}, {'verb': 'sell', 'item': 0, 'quantity': 1000, 'price': 2}]),
            ('gather_and_make', 'prepare_crafting_inputs', [{'verb': 'gather', 'item': 0, 'quantity': 1000},
                {'verb': 'process'}, {'verb': 'sell', 'item': 1, 'quantity': 100, 'price': 2}]),
        ]
        for strategy, goal, steps in bad:
            with self.subTest(strategy=strategy), self.assertRaises(ValueError):
                Candidate(0, strategy, goal, steps, budget)
        terms = {'id': 3, 'maker': 9, 'kind': 'sell', 'item': 0, 'quantity': 1000,
                 'price': 2, 'status': 'open', 'expires': 172800, 'declined_by_me': False}
        for strategy, item in [('buy_ink', 0), ('buy_material', 3)]:
            with self.subTest(strategy=strategy), self.assertRaises(ValueError):
                Candidate(0, strategy, 'obtain_known_offer', [{'verb': 'accept', 'target': 3}],
                          budget, {**terms, 'item': item})
        # Executable quantity/price variants remain permitted; do not freeze the old template.
        valid = Candidate(0, 'sell_ink', 'earn_from_owned_ink',
                          [{'verb': 'sell', 'item': 3, 'quantity': 100, 'price': 4}], budget)
        validate_batch([request(candidates=[valid])], manifest())

    def test_candidate_and_previous_plan_cannot_accept_or_decline_own_quote(self):
        terms = {'id': 3, 'maker': 0, 'kind': 'sell', 'item': 3, 'quantity': 200,
                 'price': 2, 'status': 'open', 'expires': 172800, 'declined_by_me': False}
        for strategy, goal, verb in [('buy_ink', 'obtain_known_offer', 'accept'),
                                     ('decline', 'avoid_unwanted_commitment', 'decline')]:
            c = Candidate(0, strategy, goal, [{'verb': verb, 'target': 3}],
                          {'cash': 12, 'seconds': 172800}, terms)
            with self.subTest(strategy=strategy), self.assertRaises(ValueError):
                request(candidates=[c])
        plan = {'plan_id': 'p-3', 'goal_id': 'g-3', 'source_request_id': 'r-3', 'strategy': 'buy_ink',
                'steps': [{'verb': 'accept', 'target': 3}], 'cursor': 0, 'status': 'active',
                'created_at': 0, 'budget': {'cash': 12, 'seconds': 172800}, 'cash_spent': 0,
                'blocked_reason': None, 'terms': terms}
        with self.assertRaises(ValueError):
            request(plan=plan)
        external = Candidate(0, 'decline', 'avoid_unwanted_commitment',
                             [{'verb': 'decline', 'target': 3}], {'cash': 0, 'seconds': 172800},
                             {**terms, 'maker': 9})
        validate_batch([request(candidates=[external])], manifest())

    def test_string_is_not_a_sequence_of_evidence_or_memory_entries(self):
        with self.assertRaises(ValueError):
            KnowledgeValue('conflicted', source='inspection', observed_at=0, evidence_refs='notice-12')
        goal = {'goal_id': 'g-1', 'kind': 'advance_cultivation', 'status': 'active',
                'parent_id': None, 'known_since': 0, 'cause_refs': 'event-7'}
        with self.assertRaises(ValueError):
            request(goal=goal)

    def test_legacy_qwen_is_explicit_and_not_silently_a_new_request(self):
        old = {'schema': 'strategy-choice/0.1', 'at': 0, 'K_version': 1,
               'self': {'id': 0}, 'candidates': [{'id': 0, 'scores': {'growth': 10}}]}
        historical = read_legacy_qwen_input(old)
        historical['self']['id'] = 99
        self.assertEqual(old['self']['id'], 0)
        self.assertEqual(historical['schema'], 'strategy-choice/0.1')
        with self.assertRaises(ValueError):
            DecisionRequest.from_dict(old)
        for bad in ({}, {**old, 'schema': 'strategy-choice/99'}):
            with self.assertRaises(ValueError):
                read_legacy_qwen_input(bad)

    def test_config_has_disjoint_frozen_world_pools(self):
        path = Path(__file__).resolve().parents[1] / 'configs' / 'sp1.json'
        config = json.loads(path.read_text(encoding='utf-8'))
        validate_experiment(config)
        pools = config['world_groups']
        sets = [set(pools[name]) for name in ('train', 'validation', 'blind_test')]
        self.assertTrue(all(sets))
        self.assertFalse(sets[0] & sets[1] or sets[0] & sets[2] or sets[1] & sets[2])
        self.assertEqual(config['split_unit'], 'world_and_shared_history')
        # Validation must reject malformed external contracts, not merely config text.
        with self.assertRaises(ValueError):
            PolicyManifest.from_dict({**manifest().to_dict(), 'model_sha256': 'not-a-sha'})
        broken = copy.deepcopy(config)
        broken['seed_pools']['blind_test'][0] = broken['seed_pools']['train'][0]
        with self.assertRaises(ValueError):
            validate_experiment(broken)
        broken = copy.deepcopy(config)
        broken['world_groups']['validation'][0] = broken['world_groups']['train'][0]
        with self.assertRaises(ValueError):
            validate_experiment(broken)


if __name__ == '__main__':
    unittest.main()
