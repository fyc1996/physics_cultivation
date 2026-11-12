import json
import unittest

from prototype.shared_world.cultivation_runtime_v64_evacuation import SocialWorld
from prototype.shared_world.evacuation_v64 import EVENT, options
from prototype.shared_world.tools.collect_evacuation_v64 import HELPER, REQUESTER, WITNESS, fixture
from prototype.shared_world.tools.collect_experience_v59 import Commands


class EvacuationTests(unittest.TestCase):
    def setUp(self):
        self.world = fixture()
        self.commands = Commands(self.world, 'evacuation.test')

    def request(self, *, helper=HELPER, water=0, seconds=1800):
        self.commands.submit(REQUESTER, 'evacuation_request', to=helper, destination='valley',
                             water=water, seconds=seconds)
        return self.world.observe(REQUESTER)['evacuation_v64']['cases'][-1]['id']

    def gift(self):
        lot = next(row for row in self.world.observe(HELPER)['inventory'] if row['item'] == 'res.clean_water')
        key = self.commands.submit(HELPER, 'social_propose', to=REQUESTER, kind='gift', ttl=60,
                                   terms=dict(lot=lot['id'], quantity=1))
        self.commands.submit(REQUESTER, 'social_respond', proposal=key, version=1, decision='accept')
        return next(row['sequence'] for row in self.world.state['events']
                    if row['kind'] == 'SocialTransfer' and row['reference'] == key)

    def test_native_meeting_arrivals_water_and_exact_recovery(self):
        key = self.request(water=1)
        self.assertFalse(self.commands.attempt(WITNESS, 'evacuation_reply', evacuation=key, decision='accept')['accepted'])
        self.commands.submit(HELPER, 'evacuation_reply', evacuation=key, decision='accept')
        self.assertFalse(self.commands.attempt(REQUESTER, 'evacuation_meet', evacuation=key)['accepted'])
        routes = [row['action'] for row in options(self.world.observe(HELPER)) if row['domain'] == 'evacuation']
        self.assertIn(dict(verb='travel', terms={'place': 'valley'}), routes)
        self.commands.move(HELPER, 'fields')
        early = self.gift()
        self.commands.submit(REQUESTER, 'evacuation_meet', evacuation=key)
        self.commands.submit(REQUESTER, 'travel', place='valley')
        self.commands.submit(HELPER, 'travel', place='valley')
        self.world.advance(150)
        self.assertFalse(self.commands.attempt(REQUESTER, 'evacuation_finish', evacuation=key, supply=early)['accepted'])
        self.world.validate()
        saved = self.world.dump()
        clone = SocialWorld(json.loads(saved), self.world.native)
        self.world.advance(150)
        clone.advance(100)
        clone.advance(50)
        self.assertEqual(self.world.dump(), clone.dump())
        self.assertFalse(self.commands.attempt(REQUESTER, 'evacuation_finish', evacuation=key, supply=early)['accepted'])
        supply = self.gift()
        self.commands.submit(REQUESTER, 'evacuation_finish', evacuation=key, supply=supply)
        receipt = self.world.observe(HELPER)['evacuation_v64']['cases'][0]['receipt']
        self.assertEqual({REQUESTER: 300, HELPER: 300}, receipt['travel_seconds'])
        self.assertEqual(supply, receipt['supply'])
        self.assertFalse(self.commands.attempt(HELPER, 'evacuation_finish', evacuation=key, supply=supply)['accepted'])
        witness = self.world.observe(WITNESS)
        self.assertFalse(witness['evacuation_v64']['events'])
        self.assertFalse(any(event['kind'] == EVENT for event in witness['events']))
        self.world.validate()

    def test_decline_triggers_new_request_and_exit_leaves_native_travel_in_flight(self):
        first = self.request()
        self.commands.submit(HELPER, 'evacuation_reply', evacuation=first, decision='decline')
        second = self.request(helper=WITNESS)
        self.commands.submit(WITNESS, 'evacuation_reply', evacuation=second, decision='accept')
        self.commands.move(WITNESS, 'fields')
        self.commands.submit(REQUESTER, 'evacuation_meet', evacuation=second)
        native = self.commands.submit(REQUESTER, 'travel', place='valley')
        self.commands.submit(WITNESS, 'evacuation_exit', evacuation=second)
        self.assertEqual(native, self.world.state['social_v55']['jobs'][REQUESTER]['id'])
        self.world.advance(300)
        self.assertEqual('valley', self.world.observe(REQUESTER)['society']['location'])
        statuses = [case['status'] for case in self.world.observe(REQUESTER)['evacuation_v64']['cases']]
        self.assertEqual(['declined', 'withdrawn'], statuses)
        self.world.validate()

    def test_expired_request_cannot_be_accepted_and_forged_audience_is_rejected(self):
        key = self.request(seconds=600)
        self.world.advance(600)
        self.assertFalse(self.commands.attempt(HELPER, 'evacuation_reply', evacuation=key, decision='accept')['accepted'])
        self.assertEqual('expired', self.world.observe(HELPER)['evacuation_v64']['cases'][0]['status'])
        save = json.loads(self.world.dump())
        row, = [event for event in save['events'] if event['kind'] == EVENT]
        row['audience'].append(WITNESS)
        with self.assertRaises(ValueError):
            forged = SocialWorld(save, self.world.native)
            forged.validate()

    def test_unobserved_death_does_not_update_requesters_case(self):
        key = self.request()
        self.commands.submit(HELPER, 'evacuation_reply', evacuation=key, decision='accept')
        ordinary = SocialWorld(json.loads(self.world.dump()), self.world.native)
        person = self.world.state['actors'][HELPER]
        person['birth_at'] = self.world.state['now'] + 60 - person['life_limit_s']
        self.world.advance(60)
        ordinary.advance(60)
        self.assertFalse(self.world.state['actors'][HELPER]['alive'])
        self.assertEqual(ordinary.observe(REQUESTER)['evacuation_v64']['cases'],
                         self.world.observe(REQUESTER)['evacuation_v64']['cases'])
