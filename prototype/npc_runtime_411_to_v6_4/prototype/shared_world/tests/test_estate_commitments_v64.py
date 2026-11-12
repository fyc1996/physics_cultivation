import json
import unittest

from prototype.npc_policy.mind_v5 import TRAITS, VALUES
from prototype.npc_policy.policy_v64_estate import features
from prototype.shared_world.estate_commitments_v64 import EVENT, EstateCommitmentsWorldMixin, options
from prototype.shared_world.tools.train_estate_commitments_v64 import HEIR, WITNESS, fixture
from prototype.shared_world.world_v61 import SocialWorld as ParentWorld


class World(EstateCommitmentsWorldMixin, ParentWorld):
    pass


class EstateCommitmentsTests(unittest.TestCase):
    def test_unopened_loan_amount_does_not_affect_estate_features(self):
        person = dict(traits=dict.fromkeys(TRAITS, 50), values=dict.fromkeys(VALUES, 50))
        trials = [fixture(208701, amount=value) for value in (2, 3)]

        def read_options(world, actor):
            view = world.observe(actor)
            return [features(view, person, row) for row in options(view)]

        a, b = [read_options(world, HEIR) for world, _ in trials]
        self.assertEqual(len(a), 1)
        self.assertEqual(a, b)
        for world, will in trials:
            self.assertFalse(read_options(world, WITNESS))
            receipt = world.command('read', HEIR, 'estate_read_commitments', will=will)
            self.assertTrue(receipt['accepted'], receipt)
        a, b = [read_options(world, HEIR) for world, _ in trials]
        self.assertEqual(len(a), 2)
        self.assertNotEqual(a, b)

    def test_real_inheritance_and_private_acknowledgment(self):
        world = World.fixture(count=4, seed=60, plants=0)
        debtor, owner, heir, stranger = (f'actor.{i}' for i in range(4))

        def command(actor, verb, **terms):
            return world.command(f'test.{len(world.state["receipts"])}', actor, verb, **terms)

        def submit(actor, verb, **terms):
            receipt = command(actor, verb, **terms)
            self.assertTrue(receipt['accepted'], receipt)
            return receipt['reference']

        for actor in (debtor, owner):
            if world.observe(actor)['society']['location'] != 'guild':
                submit(actor, 'travel', place='guild')
        world.advance(300)
        proposal = submit(owner, 'social_propose', to=debtor, kind='loan', ttl=60,
                          terms=dict(amount=2, duration=3600))
        submit(debtor, 'social_respond', proposal=proposal, version=1, decision='accept')
        person = world.state['actors'][owner]
        person['birth_at'] = world.state['now'] + 60 - person['life_limit_s']
        will = submit(owner, 'life_set_heir', to=heir, lots=['focus.1'])
        self.assertFalse(options(world.observe(heir)))
        world.advance(60)
        self.assertEqual(heir, world.state['lots']['focus.1']['owner'])
        self.assertFalse(command(stranger, 'estate_read_commitments', will=will)['accepted'])
        layer = world.observe(heir)['estate_commitments_v64']
        self.assertEqual([will], layer['available'])
        self.assertFalse(layer['records'])
        balance = json.loads(json.dumps(world.state['social_v54']['obligations']))
        submit(heir, 'estate_read_commitments', will=will)
        record, = world.observe(heir)['estate_commitments_v64']['records']
        obligation, = record['commitments']
        self.assertEqual((owner, debtor, 2), (obligation['creditor'], obligation['debtor'], obligation['remaining']))
        restored = World(json.loads(world.dump()), world.native)
        restored.validate()
        for branch, answer in ((world, 'acknowledge'), (restored, 'decline')):
            receipt = branch.command('reply', heir, 'estate_reply_commitment', will=will,
                                     obligation=obligation['id'], decision=answer)
            self.assertTrue(receipt['accepted'], receipt)
            reply, = branch.observe(heir)['estate_commitments_v64']['replies']
            self.assertEqual(answer, reply['decision'])
            self.assertEqual(balance, branch.state['social_v54']['obligations'])
            for outsider in (stranger, debtor):
                view = branch.observe(outsider)
                self.assertFalse(view['estate_commitments_v64']['records'])
                self.assertFalse(any(e['kind'] == EVENT for e in view['events']))
            branch.validate()
            self.assertEqual(branch.dump(), World(json.loads(branch.dump()), branch.native).dump())
