from copy import deepcopy
import json
import unittest

from prototype.shared_world.cultivation_runtime_v64 import SocialWorld as V64World
from prototype.shared_world.private_information_v64 import (
    EVENT, PrivateInformationWorldMixin, evidence_groups,
)
from prototype.shared_world.social_world_v59 import SocialWorld


class World(PrivateInformationWorldMixin, SocialWorld):
    pass


A, B, C, D, E = (f'actor.{i}' for i in range(5))


class PrivateInformationTests(unittest.TestCase):
    def setUp(self):
        self.world = World.fixture(count=5, seed=59)
        self.serial = 0

    def command(self, actor, verb, **terms):
        self.serial += 1
        return self.world.command(str(self.serial), actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        receipt = self.command(actor, verb, **terms)
        self.assertTrue(receipt['accepted'], receipt)
        return receipt['reference']

    def events(self, actor):
        return self.world.observe(actor)['private_information']['events']

    def claim(self, to=B):
        return self.ok(A, 'claim', to=to, topic='money', value=999)

    def test_two_routes_share_one_attributed_source(self):
        original = self.claim()
        first = self.ok(B, 'social_relay', to=C, evidence=original)
        second = self.ok(B, 'social_relay', to=D, evidence=original)
        self.ok(C, 'social_relay', to=E, evidence=first)
        self.ok(D, 'social_relay', to=E, evidence=second)

        view = self.world.observe(E)
        left, right = view['private_information']['events']
        self.assertEqual([A, B, C], [hop['speaker'] for hop in left['result']['attribution']])
        self.assertEqual([A, B, D], [hop['speaker'] for hop in right['result']['attribution']])
        self.assertEqual({original: [left['result']['id'], right['result']['id']]},
                         evidence_groups(view)['attributed'])
        self.assertEqual('speaker_claim', left['result']['evidence']['source'])
        self.assertEqual(999, left['result']['evidence']['value'])
        self.assertEqual([], view['interactions']['evidence'])
        self.assertEqual([], self.events(A))

    def test_native_and_relayed_copies_group_without_merging_independent_claims(self):
        original = self.claim()
        independent = self.ok(D, 'claim', to=B, topic='money', value=999)
        self.ok(B, 'social_relay', to=C, evidence=original)
        returned = self.ok(C, 'social_relay', to=B, evidence=self.events(C)[0]['result']['id'])
        groups = evidence_groups(self.world.observe(B))
        self.assertEqual({original: [original, returned], independent: [independent]},
                         groups['attributed'])

    def test_withheld_attribution_cannot_be_recovered_and_visibility_is_local(self):
        original = self.claim()
        before = deepcopy(self.world.observe(D))
        first = self.ok(B, 'social_relay', to=C, evidence=original, attribution='anonymous')
        denied = self.command(D, 'social_relay', to=E, evidence=first)
        self.assertFalse(denied['accepted'])
        self.ok(C, 'social_relay', to=E, evidence=first)
        after = self.world.observe(D)
        self.assertEqual(before['events'], after['events'])
        self.assertEqual(before['private_information'], after['private_information'])
        received, = self.events(E)
        self.assertEqual([], received['result']['attribution'])
        self.assertNotIn(original, json.dumps(received))
        self.assertNotIn(B, json.dumps(received))
        self.assertEqual({'attributed': {}, 'unknown': [received['result']['id']]},
                         evidence_groups(self.world.observe(E)))
        last = received['result']['id']
        self.assertEqual({last: (first,), first: (original,), original: ()},
                         self.world.private_information_provenance(last))

    def test_confidential_copy_requires_explicit_reporting(self):
        original = self.claim()
        secret = self.ok(B, 'social_relay', to=C, evidence=original, confidential=True)
        self.assertFalse(self.command(C, 'social_relay', to=D, evidence=secret)['accepted'])
        self.assertFalse(self.command(D, 'social_report', to=E, evidence=secret)['accepted'])
        terms = dict(to=D, evidence=secret, attribution='anonymous')
        report = self.world.command('report', C, 'social_report', **terms)
        self.assertTrue(report['accepted'], report)
        self.assertEqual(report, self.world.command('report', C, 'social_report', **terms))
        self.assertFalse(self.command(C, 'social_report', **terms)['accepted'])
        received, = self.events(D)
        self.assertEqual('social_report', received['operation'])
        self.assertTrue(received['result']['confidential'])
        self.assertNotIn(original, json.dumps(received))
        self.assertEqual([], self.events(E))

    def test_exposure_reuses_native_evidence_and_requires_a_comparable_conflict(self):
        claim = self.claim()
        original = self.ok(A, 'inform', to=C, topic='money')
        proof = self.ok(A, 'social_disclose', to=B, proof=original)
        self.assertFalse(self.command(C, 'social_expose', to=D, claim=claim, proof=original)['accepted'])
        relayed = self.ok(B, 'social_relay', to=C, evidence=proof)
        relayed_claim = self.ok(B, 'social_relay', to=C, evidence=claim)
        self.assertFalse(self.command(C, 'social_expose', to=D, claim=relayed_claim, proof=relayed)['accepted'])
        exposed = self.ok(B, 'social_expose', to=D, claim=claim, proof=proof)
        result = self.events(D)[0]['result']
        self.assertEqual(exposed, result['id'])
        self.assertEqual('differs_from_snapshot', result['outcome'])
        self.assertEqual(999, result['claim']['value'])
        self.assertEqual('consented_snapshot', result['proof']['source'])
        self.assertEqual({exposed: (claim, proof), claim: (), proof: (original,), original: ()},
                         self.world.private_information_provenance(exposed))
        self.assertNotIn(C, json.dumps(result))
        self.assertNotIn(original, json.dumps(result))
        self.world.advance(1)
        later = self.ok(A, 'inform', to=B, topic='money')
        self.assertFalse(self.command(B, 'social_expose', to=D, claim=claim, proof=later)['accepted'])
        matching = self.ok(A, 'claim', to=B, topic='money', value=result['proof']['value'])
        self.assertFalse(self.command(B, 'social_expose', to=D, claim=matching, proof=later)['accepted'])

    def test_restore_replays_private_events_and_rejects_tampering(self):
        original = self.claim()
        self.ok(B, 'social_relay', to=C, evidence=original)
        self.events(C)
        self.events(D)
        self.ok(C, 'social_relay', to=D, evidence=self.events(C)[0]['result']['id'])
        saved = self.world.dump()
        restored = World(json.loads(saved), self.world.native)
        self.assertEqual(saved, restored.dump())
        self.assertEqual(self.events(D), restored.observe(D)['private_information']['events'])

        invalid = json.loads(saved)
        event = next(event for event in invalid['events'] if event['kind'] == EVENT)
        event['audience'].append(E)
        with self.assertRaises(ValueError):
            restored.restore(json.dumps(invalid))
        invalid = json.loads(saved)
        invalid['actors'][E]['K'] = deepcopy(invalid['actors'][C]['K'])
        invalid['actors'][E]['K']['actor'] = E
        with self.assertRaises(ValueError):
            restored.restore(json.dumps(invalid))

    def test_legacy_save_and_ended_contact(self):
        legacy = SocialWorld.fixture(count=5, seed=59)
        legacy.observe(A)
        self.world = World(json.loads(legacy.dump()), legacy.native)
        self.assertEqual([], self.events(A))
        original = self.claim()
        self.ok(B, 'end_contact', to=C)
        self.assertFalse(self.command(B, 'social_relay', to=C, evidence=original)['accepted'])
        self.assertEqual([], self.events(C))

    def test_composes_with_v64_world_and_preserves_native_verification(self):
        class ComposedWorld(PrivateInformationWorldMixin, V64World):
            pass

        self.world = ComposedWorld.fixture(count=5, seed=59)
        claim = self.claim()
        proof = self.ok(A, 'inform', to=B, topic='money')
        relay = self.ok(B, 'social_relay', to=C, evidence=proof)
        claim_for_c = self.claim(to=C)
        self.assertFalse(self.command(C, 'social_verify', claim=claim_for_c, proof=relay)['accepted'])
        self.ok(B, 'social_verify', claim=claim, proof=proof)
        event, = self.events(C)
        self.assertNotIn('command_id', event)
        self.assertEqual([event], [e for e in self.world.observe(C)['events'] if e['kind'] == EVENT])
        saved = self.world.dump()
        self.assertEqual(saved, ComposedWorld(json.loads(saved), self.world.native).dump())
