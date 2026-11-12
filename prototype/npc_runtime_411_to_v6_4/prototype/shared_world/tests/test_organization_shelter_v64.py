import json
import unittest

from prototype.shared_world.cultivation_runtime_v64_aid import SocialWorld
from prototype.shared_world.observer.play_v64_aid import prepare_aid_demo
from prototype.shared_world.organization_shelter_v64 import ShelterWorldMixin


class ShelterWorld(ShelterWorldMixin, SocialWorld):
    pass


class ShelterTests(unittest.TestCase):
    def test_custody_consent_and_guard_departure(self):
        world = ShelterWorld.fixture(count=4, seed=60, plants=0)
        prepare_aid_demo(world)
        a, b, c = 'actor.0', 'actor.1', 'actor.2'

        def send(actor, verb, accepted=True, **terms):
            result = world.command(f'shelter-test.{len(world.state["receipts"])}', actor, verb, **terms)
            self.assertEqual(result['accepted'], accepted, result)
            return result['reference']

        request = send(c, 'org_shelter_request', seconds=1200)
        send(a, 'org_shelter_assign', accepted=False, request=request, guard=b)
        water = next(lot['id'] for lot in world.observe(b)['inventory'] if lot['item'] == 'res.clean_water')
        send(b, 'org_shelter_contribute', lot=water, quantity=1)
        send(a, 'org_shelter_assign', request=request, guard=b)
        send(c, 'org_shelter_reply', accepted=False, request=request, decision='accept')
        self.assertFalse(world.observe(c)['organization_shelter_v64']['protected'])
        send(b, 'org_shelter_reply', request=request, decision='accept')
        self.assertTrue(world.observe(c)['organization_shelter_v64']['protected'])
        self.assertEqual('org_shelter_duty', world.observe(b)['active_work']['verb'])
        send(a, 'life_invite_contest', accepted=False, to=c)
        self.assertEqual([], world.observe('actor.3')['organization_shelter_v64']['requests'])
        world = ShelterWorld(json.loads(world.dump()), world.native)
        world.validate()
        send(b, 'travel', accepted=False, place='valley')
        send(b, 'org_shelter_end', request=request)
        send(b, 'travel', place='valley')
        world.advance(300)
        self.assertFalse(world.observe(c)['organization_shelter_v64']['protected'])
        send(a, 'life_invite_contest', to=c)
        self.assertEqual(0, world.observe(a)['organization_shelter_v64']['budget']['available'])

    def test_lifespan_expiry_interrupts_duty_and_personal_estate_settles_once(self):
        world = ShelterWorld.fixture(count=4, seed=61, plants=0)
        prepare_aid_demo(world)
        a, b, c, d = (f'actor.{i}' for i in range(4))
        person = world.state['actors'][b]
        person['birth_at'] = world.state['now'] + 180 - person['life_limit_s']

        def send(actor, verb, **terms):
            receipt = world.command(f'shelter-life.{len(world.state["receipts"])}', actor, verb, **terms)
            self.assertTrue(receipt['accepted'], receipt)
            return receipt['reference']

        send(b, 'life_set_heir', to=c, lots=['focus.1'])
        water = next(lot['id'] for lot in world.observe(b)['inventory'] if lot['item'] == 'res.clean_water')
        send(b, 'org_shelter_contribute', lot=water, quantity=2)
        request = send(c, 'org_shelter_request', seconds=1200)
        send(a, 'org_shelter_assign', request=request, guard=b)
        send(b, 'org_shelter_reply', request=request, decision='accept')
        world.observe(b)
        restored = ShelterWorld(json.loads(world.dump()), world.native)
        world.advance(179)
        self.assertTrue(world.state['actors'][b]['alive'])
        world.advance(1)
        restored.advance(180)
        self.assertEqual(world.dump(), restored.dump())
        self.assertEqual(c, world.state['lots']['focus.1']['owner'])
        self.assertFalse(world.observe(d)['life_v60']['estates'])
        self.assertEqual('interrupted', world.observe(c)['organization_shelter_v64']['requests'][0]['status'])
        budget = world.observe(a)['organization_shelter_v64']['budget']
        self.assertEqual({'contributed': 2, 'spent': 1, 'reserved': 0, 'available': 1}, budget)
