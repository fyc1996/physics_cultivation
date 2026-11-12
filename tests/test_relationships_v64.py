"""Relationship commands exercise the real composed authority, without models."""
from copy import deepcopy
import json
import unittest

from prototype.shared_world.commission_v64 import SocialWorld
from prototype.shared_world.relationships_v64 import RelationshipWorldMixin, options, EVENT


class World(RelationshipWorldMixin, SocialWorld):
    pass


A, B, C = 'actor.0', 'actor.1', 'actor.2'


class RelationshipTests(unittest.TestCase):
    def setUp(self):
        self.world = World.fixture(count=4, seed=64, plants=0)
        self.serial = 0

    def cmd(self, actor, verb, **terms):
        self.serial += 1
        return self.world.command(f'rel-test.{self.serial}', actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        receipt = self.cmd(actor, verb, **terms)
        self.assertTrue(receipt['accepted'], receipt)
        return receipt['reference']

    def layer(self, actor):
        return self.world.observe(actor)['relationships_v64']

    def invite(self):
        return self.ok(A, 'relationship_invite', to=B, kind='friendship', seconds=60)

    def reply(self, request, decision='accept', actor=B, version=1):
        return self.cmd(actor, 'relationship_reply', request=request,
                        version=version, decision=decision)

    def test_invitation_requires_independent_consent_and_is_private(self):
        outsider = self.layer(C)
        request = self.invite()
        self.assertEqual(self.layer(A)['peers'][B]['relationship'], 'none')
        self.assertFalse(self.reply(request, actor=A)['accepted'])
        self.assertFalse(self.reply(request, actor=C)['accepted'])
        self.assertTrue(self.reply(request)['accepted'])
        for actor, peer in ((A, B), (B, A)):
            relation = self.layer(actor)['peers'][peer]
            self.assertEqual(relation['relationship'], 'friendship')
            self.assertGreater(relation['closeness'], 0)
            self.assertEqual(len(relation['history']), 2)
        after = self.layer(C)
        self.assertEqual(outsider['peers'], after['peers'])
        self.assertEqual(after['requests'], [])
        self.assertFalse(any(e['kind'] == EVENT for e in self.world.observe(C)['events']))
        self.assertFalse(any(n['payload'].get('kind') == 'relationship'
                             for n in self.world.observe(C)['responsive']['messages']))

    def test_apology_accept_decline_and_silence_have_different_private_effects(self):
        initial = json.loads(self.world.dump())
        results = {}
        for decision in ('accept', 'decline', None):
            self.world = World(deepcopy(initial), self.world.native)
            request = self.ok(A, 'relationship_apology', to=B, seconds=60)
            if decision:
                self.assertTrue(self.reply(request, decision)['accepted'])
            results[decision] = self.layer(B)['peers'][A]
        self.assertGreater(results['accept']['trust'], results['decline']['trust'])
        self.assertEqual(results[None]['trust'], 0)
        self.assertEqual(results[None]['relationship'], 'none')

    def test_support_is_an_actual_optional_emotional_exchange(self):
        before = {a: p['money'] for a, p in self.world.state['actors'].items()}
        request = self.ok(A, 'relationship_support', to=B, seconds=60)
        self.assertEqual(self.layer(A)['peers'][B]['trust'], 0)
        self.assertTrue(self.reply(request)['accepted'])
        self.assertGreater(self.layer(A)['peers'][B]['trust'], 0)
        self.assertEqual(self.layer(A)['requests'][0]['status'], 'accepted')
        self.assertEqual(self.layer(A)['peers'][B]['history'][-1]['decision'], 'accept')
        self.assertEqual(before, {a: p['money'] for a, p in self.world.state['actors'].items()})

    def test_native_receipt_idempotence_and_atomic_rejection(self):
        request = self.invite()
        terms = dict(request=request, version=1, decision='accept')
        first = self.world.command('reply-once', B, 'relationship_reply', **terms)
        snapshot = self.world.dump()
        self.assertEqual(first, self.world.command('reply-once', B, 'relationship_reply', **terms))
        self.assertEqual(snapshot, self.world.dump())
        with self.assertRaises(ValueError):
            self.world.command('reply-once', B, 'relationship_reply', **dict(terms, decision='decline'))
        before = deepcopy(self.world.state)
        result = self.reply(request)
        self.assertFalse(result['accepted'])
        del self.world.state['receipts'][result['command_id']]
        self.assertEqual(before, self.world.state)
        event = next(e for e in self.world.state['events'] if e['kind'] == EVENT)
        self.assertIn(event['command_id'], self.world.state['receipts'])
        self.assertEqual(event['audience'], [A, B])

    def test_invalid_terms_stale_versions_duplicate_pending_and_expiry(self):
        for terms in (dict(to=A, kind='friendship', seconds=60),
                      dict(to='unknown', kind='friendship', seconds=60),
                      dict(to=B, kind='secret', seconds=60),
                      dict(to=B, kind='friendship', seconds=True),
                      dict(to=B, kind='friendship', seconds=0),
                      dict(to=B, kind='friendship', seconds=60, hidden=True)):
            self.assertFalse(self.cmd(A, 'relationship_invite', **terms)['accepted'])
        request = self.invite()
        self.assertFalse(self.cmd(A, 'relationship_invite', to=B, kind='friendship', seconds=60)['accepted'])
        self.assertFalse(self.reply(request, version=True)['accepted'])
        self.assertFalse(self.reply(request, version=2)['accepted'])
        self.assertFalse(self.reply(request, decision='counter')['accepted'])
        self.world.advance(60)
        self.assertEqual(self.layer(B)['requests'][0]['status'], 'expired')
        self.assertFalse(self.reply(request)['accepted'])
        self.assertFalse(any(r['action']['verb'] == 'relationship_reply'
                             for r in options(self.world.observe(B))))

    def test_options_are_detached_known_only_and_include_both_responses(self):
        request = self.invite()
        view = self.world.observe(B)
        before = deepcopy(view)
        rows = list(options(view))
        responses = [r for r in rows if r['action']['verb'] == 'relationship_reply']
        self.assertEqual({r['action']['terms']['decision'] for r in responses}, {'accept', 'decline'})
        self.assertTrue(all(r['action']['terms']['request'] == request for r in responses))
        for row in rows:
            self.assertTrue({'key', 'action', 'target', 'objective', 'domain', 'route', 'evidence_refs'} <= row.keys())
        limited = deepcopy(view)
        limited['social']['contacts'] = []
        limited['relationships_v64']['peers'] = {}
        limited['relationships_v64']['requests'] = []
        self.assertEqual(list(options(limited)), [])
        rows[0]['action']['terms']['intrusion'] = True
        self.assertEqual(view, before)
        self.assertEqual(self.world.state['actors'][B]['K'], view)

    def test_event_replay_old_saves_and_continuation(self):
        old = SocialWorld.fixture(count=4, seed=64, plants=0)
        self.world = World(deepcopy(old.state), old.native)
        self.assertEqual(self.layer(A)['peers'], {})
        request = self.invite()
        saved_view = self.world.observe(B)
        clone = World(json.loads(self.world.dump()), self.world.native)
        self.assertEqual(clone.state['actors'][B]['K'], saved_view)
        self.assertTrue(clone.command('resume', B, 'relationship_reply', request=request,
                                      version=1, decision='decline')['accepted'])
        self.assertTrue(self.world.command('resume', B, 'relationship_reply', request=request,
                                           version=1, decision='decline')['accepted'])
        self.assertEqual(clone.dump(), self.world.dump())
        clone.restore(self.world.dump())
        self.assertEqual(clone.dump(), self.world.dump())

    def test_private_snapshot_tampering_and_event_forgery_are_rejected(self):
        self.invite()
        self.world.observe(B)
        original = json.loads(self.world.dump())
        mutations = []
        state = deepcopy(original)
        state['actors'][B]['K']['relationships_v64']['peers'][A]['trust'] = 99
        mutations.append(state)
        state = deepcopy(original)
        next(e for e in state['events'] if e['kind'] == EVENT)['audience'].append(C)
        mutations.append(state)
        state = deepcopy(original)
        next(e for e in state['events'] if e['kind'] == EVENT)['request']['kind'] = 'affection'
        mutations.append(state)
        state = deepcopy(original)
        del state['receipts'][next(e for e in state['events'] if e['kind'] == EVENT)['command_id']]
        mutations.append(state)
        state = deepcopy(original)
        state['actors'][C]['K'] = deepcopy(state['actors'][B]['K'])
        mutations.append(state)
        for state in mutations:
            with self.subTest(state=mutations.index(state)):
                with self.assertRaises(ValueError):
                    World(state, self.world.native)

    def test_legacy_validation_and_end_contact_are_preserved(self):
        self.ok(A, 'end_contact', to=B)
        self.assertFalse(self.cmd(A, 'relationship_apology', to=B, seconds=60)['accepted'])
        state = deepcopy(self.world.state)
        state['actors'][A]['money'] += 1
        with self.assertRaises(ValueError):
            World(state, self.world.native)


if __name__ == '__main__':
    unittest.main()
