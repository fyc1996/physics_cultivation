import json
import unittest

from prototype.shared_world.cultivation_runtime_v64_aid import SocialWorld as World
from prototype.shared_world.cultivation_world_v57 import SECT
from prototype.shared_world.observer.play_v64_aid import prepare_aid_demo
from prototype.shared_world.organization_membership_v64 import EVENT


class MembershipTests(unittest.TestCase):
    def setUp(self):
        self.world = World.fixture(count=4, seed=60, plants=0)
        prepare_aid_demo(self.world)
        self.serial = 0
        self.ok('actor.3', 'travel', place='guild')
        self.world.advance(300)

    def command(self, actor, verb, **terms):
        self.serial += 1
        return self.world.command(f'invitation-test.{self.serial}', actor, verb, **terms)

    def ok(self, actor, verb, **terms):
        receipt = self.command(actor, verb, **terms)
        self.assertTrue(receipt['accepted'], receipt)
        return receipt['reference']

    def test_invitation_private_acceptance_and_native_membership_survive_reload(self):
        steward, outsider, witness = 'actor.0', 'actor.3', 'actor.1'
        self.assertFalse(self.command(witness, 'org_membership_invite', to=outsider, seconds=600)['accepted'])
        invitation = self.ok(steward, 'org_membership_invite', to=outsider, seconds=600)
        self.assertFalse(self.command(witness, 'org_membership_reply',
                                      invitation=invitation, decision='accept')['accepted'])
        self.assertEqual([], self.world.observe(witness)['organization_membership_v64']['invitations'])
        checkpoint = json.loads(self.world.dump())
        self.world = World(checkpoint, self.world.native)
        self.world.validate()
        self.ok(outsider, 'org_membership_reply', invitation=invitation, decision='accept')
        self.assertIn(outsider, self.world.state['social_v55']['organizations'][SECT]['members'])
        self.assertEqual('accepted', self.world.observe(outsider)['organization_membership_v64']['invitations'][0]['status'])
        self.assertFalse(self.command(outsider, 'org_membership_reply',
                                      invitation=invitation, decision='accept')['accepted'])
        self.world.validate()

    def test_decline_expiry_and_independent_join_are_respected(self):
        steward, outsider = 'actor.0', 'actor.3'
        first = self.ok(steward, 'org_membership_invite', to=outsider, seconds=300)
        self.ok(outsider, 'org_membership_reply', invitation=first, decision='decline')
        self.assertNotIn(outsider, self.world.state['social_v55']['organizations'][SECT]['members'])
        second = self.ok(steward, 'org_membership_invite', to=outsider, seconds=300)
        self.world.advance(300)
        self.assertFalse(self.command(outsider, 'org_membership_reply', invitation=second, decision='accept')['accepted'])
        self.ok(outsider, 'organization_join', organization=SECT)
        self.assertFalse(self.command(steward, 'org_membership_invite', to=outsider, seconds=300)['accepted'])
        self.world.validate()

    def test_provenance_and_local_acceptance_are_enforced(self):
        steward, outsider, witness = 'actor.0', 'actor.3', 'actor.1'
        invitation = self.ok(steward, 'org_membership_invite', to=outsider, seconds=1800)
        self.ok(outsider, 'travel', place='valley')
        self.world.advance(300)
        rejected = self.command(outsider, 'org_membership_reply', invitation=invitation, decision='accept')
        self.assertEqual('membership_invitation_not_local', rejected['reason'])
        self.ok(outsider, 'org_membership_reply', invitation=invitation, decision='decline')
        saved = json.loads(self.world.dump())
        event = next(e for e in saved['events'] if e['kind'] == EVENT)
        event['audience'].append(witness)
        with self.assertRaises(ValueError):
            World(saved, self.world.native).validate()
