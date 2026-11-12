"""Exercise the interaction layer through authoritative world commands."""
import json
import unittest

from prototype.shared_world import interaction_world_v60 as interaction
from prototype.shared_world.social_world_v59 import SocialWorld as V59


A, B, C, D, E = (f'actor.{i}' for i in range(5))
SPRING, SLOPE = 'dew.spring_bank', 'dew.dry_slope'


class InteractionWorldTests(unittest.TestCase):
    def setUp(self):
        self.world = interaction.InteractionWorld.fixture(count=5, seed=60, variant='workshops')
        self.counter = 0

    def cmd(self, actor, verb, **terms):
        self.counter += 1
        return self.world.command(str(self.counter), actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        receipt = self.cmd(actor, verb, **terms)
        self.assertTrue(receipt['accepted'], receipt)
        return receipt['reference']

    def personal(self, actor):
        return self.world.observe(actor)['interaction_v60']

    def case(self, actor):
        row, = self.personal(actor)['agreements']
        return row

    def actions(self, actor, verb):
        return [row['action']['terms'] for row in interaction.options(self.world.observe(actor))
                if row['action']['verb'] == verb]

    def propose(self, quantity=10, ttl=3600):
        return self.ok(A, 'journey_propose', to=B, quantity=quantity, ttl=ttl)

    def respond(self, actor, key, decision='accept', version=1, **terms):
        return self.cmd(actor, 'journey_respond', proposal=key, version=version,
                        decision=decision, **terms)

    def arrive(self, *actors):
        for actor in actors:
            self.ok(actor, 'travel', place='fields')
        self.world.advance(300)

    def check_in(self, actor, key):
        return self.ok(actor, 'journey_check_in', agreement=key)

    def gather(self, actor, source=SPRING, quantity=10):
        job = self.ok(actor, 'gather', source=source, quantity=quantity)
        self.world.advance(300)
        return job

    def test_journey_requires_independent_revision_arrival_and_finite_work(self):
        self.ok(A, 'inquire', to=B, topic='skills')
        self.assertEqual([dict(to=B, quantity=10, ttl=3600)], self.actions(A, 'journey_propose'))
        key = self.propose()
        self.assertEqual([], self.personal(C)['agreements'])
        self.assertFalse(self.respond(A, key)['accepted'])
        self.assertFalse(self.respond(B, key, 'counter', quantity=10)['accepted'])
        counter, = [t for t in self.actions(B, 'journey_respond') if t['decision'] == 'counter']
        self.assertEqual(9, counter['quantity'])
        revision = self.ok(B, 'journey_respond', **counter)
        self.assertEqual(revision, self.case(A)['event_id'])
        self.assertFalse(self.respond(A, key, 'counter', version=2, quantity=10)['accepted'])
        self.assertFalse(self.respond(A, key)['accepted'])
        self.assertTrue(self.respond(A, key, version=2)['accepted'])
        choice, = [r for r in self.personal(A)['opportunities'] if r['action']['verb'] == 'travel']
        self.assertEqual((key, 'accepted', 'rendezvous', [A, B], self.case(A)['due']),
                         tuple(choice[k] for k in ('agreement', 'status', 'stage', 'parties', 'due')))
        self.arrive(A)
        self.assertFalse(self.cmd(B, 'journey_check_in', agreement=key)['accepted'])
        self.check_in(A, key)
        early = self.gather(A, quantity=9)
        self.arrive(B)
        self.check_in(B, key)
        self.assertFalse(self.cmd(A, 'journey_contribute', agreement=key, work=early)['accepted'])
        self.assertEqual('survey', self.case(A)['stage'])
        ja = self.ok(A, 'gather', source=SPRING, quantity=9)
        jb = self.ok(B, 'gather', source=SLOPE, quantity=9)
        self.assertFalse(self.cmd(A, 'journey_contribute', agreement=key, work=ja)['accepted'])
        self.world.advance(300)
        self.assertFalse(self.cmd(A, 'journey_contribute', agreement=key, work=jb)['accepted'])
        first = self.ok(A, 'journey_contribute', agreement=key, work=ja)
        self.assertEqual([A], list(self.case(B)['contributions']))
        self.assertEqual(ja, self.case(B)['contributions'][A]['work'])
        self.assertEqual(first, self.case(B)['event_id'])
        self.ok(B, 'journey_contribute', agreement=key, work=jb)
        self.assertEqual('completed', self.case(A)['status'])
        self.assertEqual({A, B}, set(self.case(B)['contributions']))
        self.assertEqual(32, self.world.state['social_v55']['sources'][SPRING]['stock'])
        self.assertEqual(51, self.world.state['social_v55']['sources'][SLOPE]['stock'])
        self.assertFalse(any(e.get('case') == key for e in self.world.observe(C)['events']))
        saved = self.world.dump()
        restored = interaction.InteractionWorld(json.loads(saved), self.world.native)
        self.assertEqual(saved, restored.dump())
        forged = json.loads(saved)
        forged['events'][-1]['result']['proof']['quantity'] = 10
        with self.assertRaises(ValueError):
            restored.restore(json.dumps(forged))
        self.assertEqual(saved, restored.dump())

    def test_exit_after_pause_keeps_earned_contribution_and_native_material(self):
        key = self.propose()
        self.assertTrue(self.respond(B, key)['accepted'])
        self.arrive(A, B)
        self.check_in(A, key)
        self.check_in(B, key)
        self.ok(B, 'journey_pause', agreement=key)
        self.assertEqual('paused', self.case(A)['status'])
        self.assertEqual([], self.actions(A, 'gather'))
        self.assertEqual([], self.actions(A, 'journey_resume'))
        self.assertEqual([], self.actions(B, 'journey_resume'))
        blocked = self.cmd(B, 'journey_resume', agreement=key)
        self.assertEqual('journey_pause_in_progress', blocked['reason'])
        self.world.advance(interaction.PAUSE_SECONDS - 1)
        self.assertEqual('paused', self.case(B)['status'])
        self.assertEqual([], self.actions(B, 'journey_resume'))
        self.world.advance(1)
        self.assertEqual([dict(agreement=key)], self.actions(B, 'journey_resume'))
        self.assertEqual([], self.actions(A, 'journey_resume'))
        self.ok(B, 'journey_resume', agreement=key)
        self.check_in(B, key)
        job = self.gather(A)
        self.ok(A, 'journey_contribute', agreement=key, work=job)
        inventory = self.world.observe(A)['inventory']
        self.ok(B, 'journey_exit', agreement=key)
        self.assertEqual('cancelled', self.case(B)['status'])
        self.assertEqual([A], list(self.case(A)['contributions']))
        self.assertEqual(inventory, self.world.observe(A)['inventory'])

    def test_decline_withdraw_expiry_and_stale_options(self):
        for status in ('declined', 'withdrawn', 'expired'):
            key = self.propose(ttl=5)
            if status == 'declined':
                self.assertTrue(self.respond(B, key, 'decline')['accepted'])
            elif status == 'withdrawn':
                self.assertFalse(self.cmd(B, 'journey_withdraw', proposal=key, version=1)['accepted'])
                self.ok(A, 'journey_withdraw', proposal=key, version=1)
            else:
                self.world.advance(5)
            self.assertFalse(self.respond(B, key)['accepted'])
            self.assertEqual(status, self.personal(B)['agreements'][-1]['status'])
            self.assertFalse(any(t['proposal'] == key for t in self.actions(B, 'journey_respond')))

    def test_news_answers_use_own_observation_and_scope_across_repeated_harvests(self):
        self.arrive(A, C)
        elsewhere = self.gather(C)
        first = self.gather(A)
        inquiry = self.ok(B, 'news_ask', to=A, place='fields')
        self.assertEqual([], self.actions(D, 'news_answer'))
        self.assertFalse(self.cmd(A, 'news_answer', inquiry=inquiry, proof=elsewhere)['accepted'])
        terms, = self.actions(A, 'news_answer')
        self.assertEqual(dict(inquiry=inquiry, proof=first), terms)
        answer = self.ok(A, 'news_answer', **terms)
        row, = self.personal(B)['news']
        self.assertEqual((answer, inquiry, 'fields', SPRING, 'res.dew_herb', [B, A]),
                         tuple(row[k] for k in ('id', 'inquiry', 'place', 'source', 'item', 'parties')))
        self.assertLess(row['observed_at'], self.world.state['now'] + 1)
        self.assertEqual([], self.personal(C)['news'])
        self.assertNotIn(elsewhere, json.dumps(self.personal(B)))
        repeat = self.gather(A, quantity=1)
        again = self.ok(B, 'news_ask', to=A, place='fields')
        self.assertEqual([], self.actions(A, 'news_answer'))
        self.assertFalse(self.cmd(A, 'news_answer', inquiry=again, proof=repeat)['accepted'])
        different = self.gather(A, SLOPE)
        self.assertEqual([dict(inquiry=again, proof=different)], self.actions(A, 'news_answer'))
        self.ok(A, 'news_answer', inquiry=again, proof=different)
        for actor in (C, D):
            ask = self.ok(actor, 'news_ask', to=A, place='fields')
            self.ok(A, 'news_answer', inquiry=ask, proof=repeat)
        ask = self.ok(E, 'news_ask', to=A, place='fields')
        self.assertFalse(self.cmd(A, 'news_answer', inquiry=ask, proof=first)['accepted'])
        self.ok(A, 'news_decline', inquiry=ask)
        self.assertEqual('declined', self.personal(E)['inquiries'][0]['status'])
        save = self.world.dump()
        forged = json.loads(save)
        forged['events'][-1]['audience'].append(C)
        with self.assertRaises(ValueError):
            self.world.restore(json.dumps(forged))
        self.assertEqual(save, self.world.dump())

    def test_v59_disclosure_reissued_snapshot_does_not_restore_novelty(self):
        proof = self.ok(A, 'inform', to=B, topic='money')
        self.ok(A, 'inquire', to=C, topic='skills')
        self.ok(A, 'social_disclose', to=C, proof=proof)
        self.world.advance(1)
        same = self.ok(A, 'inform', to=B, topic='money')
        self.assertNotIn(dict(to=C, proof=same), self.actions(A, 'social_disclose'))
        self.assertFalse(self.cmd(A, 'social_disclose', to=C, proof=same)['accepted'])
        self.assertEqual(same, self.world.observe(B)['interactions']['evidence'][-1]['id'])
        old = V59.fixture(count=5, variant='workshops')
        self.world.restore(old.dump())
        self.assertEqual([], self.personal(A)['agreements'])


if __name__ == '__main__':
    unittest.main()
