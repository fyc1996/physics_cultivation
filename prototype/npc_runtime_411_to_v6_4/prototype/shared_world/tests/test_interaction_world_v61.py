"""v61 authority contracts, exercised only through commands and serialized saves."""
import json
import unittest

from prototype.shared_world import interaction_world_v60 as legacy
from prototype.shared_world import interaction_world_v61 as interaction

A, B, C = 'actor.0', 'actor.1', 'actor.2'
SPRING, SLOPE, RICE = 'dew.spring_bank', 'dew.dry_slope', 'rice_fields'


class JourneyAuthorityTests(unittest.TestCase):
    def test_traveller_cannot_refresh_departed_source_stock(self):
        self.world = interaction.InteractionWorld.fixture(count=5, seed=61, variant='workshops')
        self.counter = 0
        for person in (A, B):
            self.ok(person, 'travel', place='fields')
        self.world.advance(300)
        self.ok(A, 'travel', place='valley')
        self.ok(B, 'gather', source=SPRING, quantity=3)
        projection = self.world.observe(A)['interaction_v60']
        source = next(s for s in projection['known_sources'] if s['id'] == SPRING)
        self.assertFalse(source['local'])
        self.assertIsNone(source['stock'])

    def setUp(self):
        self.world = interaction.InteractionWorld.fixture(count=5, seed=61, variant='workshops')
        self.counter = 0

    def cmd(self, actor, verb, **terms):
        self.counter += 1
        return self.world.command('v61.' + str(self.counter), actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        result = self.cmd(actor, verb, **terms)
        self.assertTrue(result['accepted'], result)
        return result['reference']

    def layer(self, actor=A):
        return self.world.observe(actor)['interaction_v60']

    def case(self, key, actor=A):
        return next(c for c in self.layer(actor)['agreements'] if c['id'] == key)

    def arrive(self, *actors):
        for actor in actors:
            self.ok(actor, 'travel', place='fields')
        self.world.advance(300)

    def propose(self, **terms):
        return self.ok(A, 'journey_propose', **{**dict(to=B, destination='fields', source=SPRING,
                                                  quantity=3, ttl=3600), **terms})

    def accept(self, key, actor=B, version=1):
        return self.ok(actor, 'journey_respond', proposal=key, version=version, decision='accept')

    def ready(self, key):
        self.ok(A, 'journey_check_in', agreement=key)
        self.ok(B, 'journey_check_in', agreement=key)

    def restored(self):
        saved = self.world.dump()
        world = interaction.InteractionWorld(json.loads(saved), self.world.native)
        self.assertEqual(saved, world.dump())
        self.world = world

    def test_known_native_sources_and_parameterized_candidates(self):
        self.assertFalse(self.cmd(A, 'journey_propose', to=B, destination='fields', source=SPRING,
                                  quantity=3, ttl=3600)['accepted'])
        self.arrive(A)
        self.ok(A, 'inquire', to=B, topic='skills')
        view = self.world.observe(A)
        self.assertEqual('interaction-world/0.6.1', view['interaction_v60']['schema'])
        offers = [r for r in interaction.options(view) if r['action']['verb'] == 'journey_propose']
        self.assertEqual({SPRING, SLOPE, RICE}, {r['action']['terms']['source'] for r in offers if 'source' in r['action']['terms']})
        self.assertTrue(all(r['action']['terms'].get('destination', 'fields') == 'fields' for r in offers))
        self.assertTrue(all('source' in r.get('evidence', {}) for r in offers))
        self.assertFalse(self.cmd(A, 'journey_propose', to=B, destination='guild', source=SPRING,
                                  quantity=3, ttl=3600)['accepted'])
        key = self.propose()
        case = self.case(key)
        self.assertEqual((SPRING, 'fields', 3, 3600),
                         tuple(case[k] for k in ('source', 'destination', 'quantity', 'ttl')))
        self.assertEqual({A: 1}, case['consent_versions'])
        self.assertEqual([], self.layer(C)['agreements'])

    def test_revisions_reset_consent_and_can_change_source_quantity_and_deadline(self):
        self.arrive(A, B)
        key = self.propose()
        self.ok(B, 'journey_respond', proposal=key, version=1, decision='counter',
                destination='fields', source=RICE, quantity=4, ttl=900)
        case = self.case(key)
        self.assertEqual((2, RICE, 4, self.world.state['now'] + 900),
                         tuple(case[k] for k in ('version', 'source', 'quantity', 'due')))
        self.assertEqual({B: 2}, case['consent_versions'])
        self.assertFalse(self.cmd(A, 'journey_respond', proposal=key, version=1, decision='accept')['accepted'])
        self.accept(key, A, 2)
        self.assertEqual({A: 2, B: 2}, self.case(key)['consent_versions'])
        self.assertEqual('accepted', self.case(key)['status'])
        self.restored()

    def test_only_matched_real_gather_after_both_arrivals_counts(self):
        self.arrive(A)
        key = self.propose()
        self.accept(key)
        self.ok(A, 'journey_check_in', agreement=key)
        early = self.ok(A, 'gather', source=SPRING, quantity=3)
        self.world.advance(300)
        self.assertFalse(self.cmd(B, 'journey_check_in', agreement=key)['accepted'])
        self.arrive(B)
        self.ok(B, 'journey_check_in', agreement=key)
        self.assertFalse(self.cmd(A, 'journey_contribute', agreement=key, work=early)['accepted'])
        wrong = self.ok(A, 'gather', source=SLOPE, quantity=3)
        self.world.advance(300)
        self.assertFalse(self.cmd(A, 'journey_contribute', agreement=key, work=wrong)['accepted'])
        small = self.ok(A, 'gather', source=SPRING, quantity=2)
        self.world.advance(300)
        self.assertFalse(self.cmd(A, 'journey_contribute', agreement=key, work=small)['accepted'])
        ja = self.ok(A, 'gather', source=SPRING, quantity=3)
        jb = self.ok(B, 'gather', source=SPRING, quantity=3)
        self.assertFalse(self.cmd(A, 'journey_contribute', agreement=key, work=ja)['accepted'])
        self.world.advance(100)
        self.restored()
        self.world.advance(200)
        self.assertFalse(self.cmd(A, 'journey_contribute', agreement=key, work=jb)['accepted'])
        self.ok(A, 'journey_contribute', agreement=key, work=ja)
        self.assertEqual('accepted', self.case(key)['status'])
        self.ok(B, 'journey_contribute', agreement=key, work=jb)
        self.assertEqual('completed', self.case(key)['status'])
        self.assertEqual(39, self.world.state['social_v55']['sources'][SPRING]['stock'])
        self.assertFalse(any(e.get('case') == key for e in self.world.observe(C)['events']))
        self.restored()

    def test_native_rice_source_completion_pause_resume_and_exit(self):
        self.arrive(A, B)
        key = self.ok(A, 'journey_propose', to=B, source=RICE, destination='fields', quantity=4, ttl=3600)
        self.accept(key)
        self.ready(key)
        self.ok(B, 'journey_pause', agreement=key)
        self.assertFalse(self.cmd(B, 'journey_resume', agreement=key)['accepted'])
        work = self.ok(A, 'gather', source=RICE, quantity=4)
        self.world.advance(300)
        self.ok(B, 'journey_resume', agreement=key)
        self.ok(B, 'journey_check_in', agreement=key)
        self.assertFalse(self.cmd(A, 'journey_contribute', agreement=key, work=work)['accepted'])
        ja = self.ok(A, 'gather', source=RICE, quantity=4)
        jb = self.ok(B, 'gather', source=RICE, quantity=4)
        self.world.advance(300)
        self.ok(A, 'journey_contribute', agreement=key, work=ja)
        inventory = self.world.observe(A)['inventory']
        self.ok(B, 'journey_exit', agreement=key)
        self.assertEqual('cancelled', self.case(key)['status'])
        self.assertEqual(inventory, self.world.observe(A)['inventory'])
        self.assertFalse(self.cmd(B, 'journey_contribute', agreement=key, work=jb)['accepted'])
        self.assertEqual(8, self.world.state['social_v55']['sources'][RICE]['stock'])
        self.restored()

    def test_legacy_save_replay_and_missing_terms_defaults(self):
        self.world = legacy.InteractionWorld.fixture(count=5, seed=60, variant='workshops')
        key = self.ok(A, 'journey_propose', to=B, quantity=3, ttl=3600)
        self.accept(key)
        self.arrive(A, B)
        self.ready(key)
        ja = self.ok(A, 'gather', source=SPRING, quantity=3)
        jb = self.ok(B, 'gather', source=SLOPE, quantity=3)
        self.world.advance(100)
        self.restored()
        self.world.advance(200)
        self.ok(A, 'journey_contribute', agreement=key, work=ja)
        self.ok(B, 'journey_contribute', agreement=key, work=jb)
        self.assertEqual('completed', self.case(key)['status'])
        self.restored()
        next_key = self.ok(A, 'journey_propose', to=B, quantity=2, ttl=600)
        self.assertEqual('fields', self.case(next_key)['destination'])
        self.accept(next_key)
        self.ready(next_key)
        ja = self.ok(A, 'gather', source=SPRING, quantity=2)
        jb = self.ok(B, 'gather', source=SLOPE, quantity=2)
        self.world.advance(300)
        self.ok(A, 'journey_contribute', agreement=next_key, work=ja)
        self.ok(B, 'journey_contribute', agreement=next_key, work=jb)
        self.restored()

    def test_tampered_event_and_cross_actor_projection_are_rejected_atomically(self):
        self.arrive(A, B)
        key = self.propose()
        self.accept(key)
        self.ready(key)
        self.layer(C)
        private = self.layer(A)['agreements']
        saved = self.world.dump()
        for mutate in ('source', 'audience', 'projection'):
            bad = json.loads(saved)
            if mutate == 'source':
                next(e for e in bad['events'] if e.get('case') == key)['result']['source'] = RICE
            elif mutate == 'audience':
                bad['events'][-1]['audience'].append(C)
            else:
                bad['actors'][C]['K']['interaction_v60']['agreements'] = private
            with self.assertRaises(ValueError):
                self.world.restore(json.dumps(bad))
            self.assertEqual(saved, self.world.dump())


    def test_offer_terms_head_has_bounded_quantities_ttls_and_exact_legacy_basket(self):
        self.arrive(A)
        self.ok(A, 'inquire', to=B, topic='skills')
        offers = [r for r in interaction.options(self.world.observe(A))
                  if r['action']['verb'] == 'journey_propose']
        legacy_terms = dict(to=B, quantity=10, ttl=3600)
        self.assertIn(legacy_terms, [r['action']['terms'] for r in offers])
        explicit = [r for r in offers if r['action']['terms'].get('source') == RICE]
        self.assertEqual({(q, ttl) for q in (1, 5, 10) for ttl in (1800, 3600)},
                         {(r['action']['terms']['quantity'], r['action']['terms']['ttl']) for r in explicit})
        self.assertEqual({'propose'}, {r['route'] for r in explicit})
        # One actor's real reservation lowers the remaining shared stock.
        self.ok(A, 'gather', source=RICE, quantity=10)
        self.world.advance(300)
        self.ok(A, 'gather', source=RICE, quantity=9)
        self.world.advance(300)
        offers = [r['action']['terms'] for r in interaction.options(self.world.observe(A))
                  if r['action']['verb'] == 'journey_propose']
        self.assertFalse(any(t.get('source') == RICE for t in offers))
        self.assertFalse(self.cmd(A, 'gather', source=RICE, quantity=2)['accepted'])

    def test_counter_deadline_expiry_withdraw_decline_and_no_teleport(self):
        self.arrive(A, B)
        key = self.propose(ttl=1000)
        before = dict(self.world.state['social_v55']['locations'])
        self.world.advance(10)
        self.ok(B, 'journey_respond', proposal=key, version=1, decision='counter', ttl=600)
        self.assertEqual(before, self.world.state['social_v55']['locations'])
        self.assertFalse(self.cmd(A, 'journey_respond', proposal=key, version=2,
                                  decision='counter', ttl=1000)['accepted'])
        self.accept(key, A, 2)
        self.world.advance(599)
        self.assertEqual('accepted', self.case(key)['status'])
        self.restored()
        self.world.advance(1)
        self.assertEqual('expired', self.case(key)['status'])
        self.assertFalse(self.cmd(A, 'journey_check_in', agreement=key)['accepted'])
        key = self.propose()
        self.ok(A, 'journey_withdraw', proposal=key, version=1)
        self.assertEqual('withdrawn', self.case(key)['status'])
        key = self.propose()
        self.ok(B, 'journey_respond', proposal=key, version=1, decision='decline')
        self.assertEqual('declined', self.case(key)['status'])
        self.restored()

    def test_known_source_memory_news_and_remote_stock_privacy(self):
        self.arrive(A)
        work = self.ok(A, 'gather', source=RICE, quantity=1)
        self.world.advance(300)
        inquiry = self.ok(B, 'news_ask', to=A, place='fields')
        self.ok(A, 'news_answer', inquiry=inquiry, proof=work)
        known = self.layer(B)['known_sources']
        self.assertEqual([RICE], [r['id'] for r in known])
        self.assertIsNone(known[0]['stock'])
        self.assertEqual('news', known[0]['evidence']['origin'])
        self.assertEqual([], self.layer(C)['known_sources'])
        self.ok(A, 'travel', place='valley')
        self.world.advance(300)
        self.assertTrue(all(r['stock'] is None for r in self.layer(A)['known_sources']))
        self.restored()
        key = self.ok(B, 'journey_propose', to=C, destination='fields', source=RICE, quantity=1, ttl=1800)
        self.assertEqual(RICE, self.case(key, C)['source'])

    def test_replay_legacy_completed_counter_news_expiry_and_forgery(self):
        self.world = legacy.InteractionWorld.fixture(count=5, seed=60, variant='workshops')
        key = self.ok(A, 'journey_propose', to=B, quantity=4, ttl=3600)
        self.ok(B, 'journey_respond', proposal=key, version=1, decision='counter', quantity=3)
        self.accept(key, A, 2)
        self.arrive(A, B)
        self.ready(key)
        ja = self.ok(A, 'gather', source=SPRING, quantity=3)
        jb = self.ok(B, 'gather', source=SLOPE, quantity=3)
        self.world.advance(300)
        self.ok(A, 'journey_contribute', agreement=key, work=ja)
        self.ok(B, 'journey_contribute', agreement=key, work=jb)
        ask = self.ok(C, 'news_ask', to=A, place='fields')
        self.ok(A, 'news_answer', inquiry=ask, proof=ja)
        self.ok(A, 'journey_propose', to=B, quantity=1, ttl=1)
        self.world.advance(1)
        self.layer(A)
        self.restored()
        self.assertEqual('completed', self.case(key)['status'])
        self.assertEqual({A: 2, B: 2}, self.case(key)['consent_versions'])
        saved = self.world.dump()
        bad = json.loads(saved)
        next(e for e in bad['events'] if e['kind'] == legacy.EVENTS['journey_contribute'])['result']['proof']['quantity'] = 9
        with self.assertRaises(ValueError):
            self.world.restore(json.dumps(bad))
        self.assertEqual(saved, self.world.dump())

    def test_cross_actor_source_knowledge_cannot_be_injected_in_save(self):
        self.arrive(A)
        sources = self.layer(A)['known_sources']
        self.layer(C)
        saved = self.world.dump()
        bad = json.loads(saved)
        bad['actors'][C]['K']['interaction_v60']['known_sources'] = sources
        with self.assertRaises(ValueError):
            self.world.restore(json.dumps(bad))
        self.assertEqual(saved, self.world.dump())


if __name__ == '__main__':
    unittest.main()
