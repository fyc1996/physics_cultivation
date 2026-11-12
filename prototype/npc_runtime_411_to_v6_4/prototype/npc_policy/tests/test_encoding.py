import copy
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'shared_world'))
from native import NativeWorld
from knowledge import observe
from prototype.npc_policy.contracts import KnowledgeValue, PolicyManifest
from prototype.npc_policy.encoding import encode_requests, encoding_manifest, project_request, feature_spec
from prototype.npc_policy.candidates import build_candidates


class EncodingTests(unittest.TestCase):
    def test_indexed_observation_matches_decisions_without_leaking_unread_closure(self):
        from knowledge import ObservationIndex
        ref=self.world.command('post',0,'teach',price=2)['reference']
        before=observe(self.world.state(),2)
        self.world.command('take',1,'accept',ref)
        state=self.world.state();idx=ObservationIndex(state)
        delayed=observe(state,2,before,index=idx,compact=True,read_notices=False)
        self.assertEqual(next(o for o in delayed['offers'] if o['id']==ref)['status'],'open')
        self.assertNotIn(str(ref),delayed['known_closed_offers'])
        # An unrelated completed offer can leave the active page; the person
        # retains explicit knowledge of its closure instead of seeing new W early.
        self.world.advance(8*3600);state=self.world.state();idx=ObservationIndex(state)
        full=observe(state,2,before)
        compact=observe(state,2,before,index=idx,compact=True)
        self.assertIn(str(ref),compact['known_closed_offers'])
        np.testing.assert_array_equal(encode_requests([self.req(full)],self.manifest).features,
                                      encode_requests([self.req(compact)],self.manifest).features)
        self.assertLess(len(compact['offers']),len(full['offers']))

    def test_shared_request_features_are_computed_once_and_match_reference(self):
        from prototype.npc_policy import encoding
        requests=[self.req(),self.req(observe(self.world.state(),2))]
        requests[1]=replace(requests[1],request_id='other')
        with patch.object(encoding,'_row',wraps=encoding._row) as row:
            actual=encoding.encode_requests(requests,self.manifest)
            self.assertLessEqual(row.call_count,len(requests))
        reference=encoding.encode_requests_reference(requests,self.manifest)
        np.testing.assert_array_equal(actual.features,reference.features)
        self.assertEqual(actual.bindings,reference.bindings)
        np.testing.assert_array_equal(actual.offsets,reference.offsets)
        unknown=dict(requests[0].view);unknown['stock.res.charcoal']=KnowledgeValue('unknown')
        reordered=replace(requests[0],view=unknown,candidates=tuple(replace(c,id=i) for i,c in enumerate(reversed(requests[0].candidates))))
        np.testing.assert_array_equal(encoding.encode_requests([reordered],self.manifest).features,
                                      encoding.encode_requests_reference([reordered],self.manifest).features)

    def setUp(self):
        self.world = NativeWorld(8, 7, 1)
        self.addCleanup(self.world.close)
        self.view = observe(self.world.state(), 0)
        self.prefs = {'growth': 80, 'wealth': 20, 'learning': 50, 'autonomy': 40, 'patience': 20}
        self.manifest = encoding_manifest(PolicyManifest('test-rule', 'test-content'))

    def req(self, view=None, **kw):
        return project_request(view or self.view, self.prefs, request_id='test/r-1', **kw)

    def test_unknown_is_not_known_zero(self):
        req = self.req()
        a = dict(req.view); a['stock.res.charcoal'] = KnowledgeValue('unknown')
        b = dict(req.view); b['stock.res.charcoal'] = KnowledgeValue('known', 0, source='inspection', observed_at=0)
        x = encode_requests([replace(req, view=a)], self.manifest)
        y = encode_requests([replace(req, view=b)], self.manifest)
        self.assertFalse(np.array_equal(x.features, y.features))

    def test_hidden_truth_does_not_change_features(self):
        state = self.world.state()
        before = self.req(observe(state, 0))
        state['actors'][1]['money'] = 99999
        state['actors'][1]['inventory'] = [9999, 9999, 9999, 9999]
        state['actors'][0]['remainder'] = [123, 997]
        state['seed'] = 999
        after = self.req(observe(state, 0))
        np.testing.assert_array_equal(encode_requests([before], self.manifest).features,
                                      encode_requests([after], self.manifest).features)
        self.assertEqual([c.to_dict() for c in before.candidates], [c.to_dict() for c in after.candidates])

    def test_personal_knowledge_itself_drops_hidden_self_execution_fields(self):
        state=self.world.state();before=observe(state,0)
        state['actors'][0]['remainder']=[123,997]
        state['actors'][0]['true_lifespan']=987654321
        self.assertEqual(before,observe(state,0))
        with self.assertRaises(ValueError):observe(state,1,before)

    def test_candidate_permutation_equivariant(self):
        req = self.req()
        reordered = replace(req, candidates=tuple(replace(c, id=i) for i,c in enumerate(reversed(req.candidates))))
        x = encode_requests([req], self.manifest)
        y = encode_requests([reordered], self.manifest)
        np.testing.assert_array_equal(x.features, y.features[::-1])

    def test_batch_has_no_cross_person_information(self):
        a = self.req()
        b = project_request(observe(self.world.state(), 1), {'wealth': 100}, request_id='test/r-2')
        x = encode_requests([a], self.manifest)
        both = encode_requests([a,b], self.manifest)
        np.testing.assert_array_equal(x.features, both.features[:both.offsets[1]])
        self.assertEqual(both.offsets.tolist(), [0,len(a.candidates),len(a.candidates)+len(b.candidates)])
        self.assertEqual(both.features.dtype, np.float32)
        self.assertTrue(both.mask.all())

    def test_entities_are_bindings_not_numeric_features(self):
        self.world.command('teach', 4, 'teach', price=2)
        v = observe(self.world.state(), 1)
        a = self.req(v)
        renamed = copy.deepcopy(v)
        renamed['actor'] = renamed['self']['id'] = 1001
        renamed['self']['entity_id'] = 'another-name'
        for offer in renamed['offers']:
            offer['maker'] += 1000
            offer['id'] += 1000
        b = self.req(renamed)
        np.testing.assert_array_equal(encode_requests([a], self.manifest).features,
                                      encode_requests([b], self.manifest).features)

    def test_projection_drops_scores_engine_remainders_and_unknown_fields(self):
        req = self.req()
        serialized = str(req.to_dict())
        self.assertNotIn('remainder', serialized)
        self.assertNotIn('scores', serialized)
        self.assertNotIn('true_lifespan', serialized)
        self.assertEqual(self.manifest.feature_count, len(feature_spec()['names']))
        with self.assertRaises(ValueError):
            encode_requests([req], replace(self.manifest, feature_count=1))

    def test_known_old_inspection_remains_stale(self):
        v = copy.deepcopy(self.view)
        old=v['at']
        v['at'] += 7200
        req = self.req(v)
        self.assertEqual(req.fact('stock.res.charcoal').state, 'stale')
        self.assertEqual(req.fact('stock.res.charcoal').observed_at, old)

    def test_offer_freshness_is_separate_from_stock_freshness(self):
        old=copy.deepcopy(self.view)
        old['at']+=3600
        old['observed_at']={k:old['at'] for k in old['observed_at']}
        fresh=copy.deepcopy(old)
        old['observed_at']['offers']-=3600
        x=encode_requests([self.req(old)],self.manifest).features
        y=encode_requests([self.req(fresh)],self.manifest).features
        self.assertFalse(np.array_equal(x,y))

    def test_preference_does_not_prune_candidates_and_terms_vary(self):
        a = project_request(self.view, {'growth': 100}, request_id='a')
        b = project_request(self.view, {'wealth': 100}, request_id='b')
        self.assertEqual([c.to_dict() for c in a.candidates], [c.to_dict() for c in b.candidates])
        prices = {s['price'] for c in a.candidates for s in c.steps if s['verb']=='sell' and s['item']==3}
        self.assertGreaterEqual(len(prices), 2)
        waits = {c.steps[0]['quantity'] for c in a.candidates if c.strategy=='wait'}
        self.assertGreaterEqual(len(waits), 2)

    def test_known_open_ink_sale_does_not_authorize_duplicate_sale_after_processing(self):
        v=copy.deepcopy(self.view)
        v['offers']=[{'id':3,'maker':0,'kind':'sell','item':3,'quantity':200,'price':5,
                      'status':'open','expires':v['at']+172800,'declined_by_me':False}]
        self.assertFalse(any(c.strategy=='make_and_sell' for c in build_candidates(v)))

    def test_unknown_cache_allows_uncertain_attempt_but_zero_is_known_impossible(self):
        v = observe(self.world.state(), 2)
        v['stock'] = [None,0,1,0]
        uncertain = build_candidates(v)
        v['stock'][0] = 0
        known = build_candidates(v)
        self.assertTrue(any(c.strategy=='gather_and_make' for c in uncertain))
        self.assertFalse(any(c.strategy=='gather_and_make' for c in known))

    def test_relevant_memory_is_not_limited_to_last_four_feedback(self):
        self.world.command('teach', 4, 'teach', price=2)
        v = observe(self.world.state(), 1)
        v['experiences'] = {'4': {'CancelledByPartner': 2}}
        v['feedback'] = []
        req = self.req(v)
        self.assertTrue(any(m['kind']=='CancelledByPartner' and m['count']==2 for m in req.memories))
        original = encode_requests([req], self.manifest).features
        changed = encode_requests([replace(req, memories=())], self.manifest).features
        self.assertFalse(np.array_equal(original, changed))

    def test_old_temporary_busy_receipt_does_not_permanently_block_partner(self):
        self.world.command('teach',4,'teach',price=2)
        v=observe(self.world.state(),1)
        when=v['at'];v['at']+=36*3600
        v['attempt_feedback']=[{'at':when,'reference':0,'maker':4,'reason':'teacher_busy','verb':'accept'}]
        old=self.req(v)
        v['attempt_feedback']=[]
        absent=self.req(v)
        np.testing.assert_array_equal(encode_requests([old],self.manifest).features,
                                      encode_requests([absent],self.manifest).features)


if __name__ == '__main__':
    unittest.main()
