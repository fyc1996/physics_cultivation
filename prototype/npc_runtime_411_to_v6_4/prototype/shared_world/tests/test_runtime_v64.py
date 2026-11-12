"""v6.4 personal-state isolation and exact continuation."""
import unittest
from copy import deepcopy
import torch

from prototype.shared_world import cultivation_runtime_v64 as runtime
from prototype.shared_world.tools.evaluate_interactions_v63 import MODEL, v62
from prototype.shared_world.tools.collect_experience_v59 import Commands
from prototype.shared_world.cultivation_world_v57 import SCROLL, options as cultivation_options
from prototype.npc_policy.decoder_v64 import ParameterDecoder, build_sources


class PersonalState(unittest.TestCase):
    def test_decoder_generates_native_commission_with_time_to_respond(self):
        world = v62.fixture(runtime.SocialWorld, 4, 197207, 'herb_valley')
        Commands(world, 'decoder').submit('actor.0', 'inform', to='actor.1', topic='inventory')
        sources = [s for s in build_sources(world.observe('actor.1')) if s.verb == 'commission_offer']
        with torch.inference_mode():
            decoded = ParameterDecoder()(torch.zeros(96), torch.zeros(96), sources)
        self.assertTrue(decoded.rows)
        self.assertTrue(all(row['action']['terms']['seconds'] >= 600 for row in decoded.rows))
        selected = decoded.rows[int(decoded.logits.argmax())]['action']
        self.assertTrue(world.command('decoder-offer', 'actor.1', selected['verb'],
                                      **selected['terms'])['accepted'])

    def test_facility_slot_admits_actual_study_and_notifies_watcher(self):
        world = v62.fixture(runtime.SocialWorld, 4, 197153, 'market')
        commands = Commands(world, 'facility')
        a, b = 'actor.0', 'actor.1'
        commands.move(a, 'guild')
        commands.move(b, 'guild')
        commands.submit(b, 'facility_watch', facility=SCROLL)
        commands.submit(a, 'facility_reserve', facility=SCROLL, seconds=1200)
        self.assertEqual(world.observe(b)['facility_reservations'], [])
        action = next(r['action'] for r in cultivation_options(world.observe(a))
                      if r['action']['verb'] == 'cultivation_study')
        commands.submit(a, **action['terms'], verb=action['verb'])
        view = world.observe(a)
        self.assertEqual(view['facility_reservations'][0]['effect'], 'native_work')
        world.advance(view['cultivation']['jobs'][0]['due'] - view['at'])
        self.assertTrue(world.observe(b)['facility_notifications'])
        self.assertIn(SCROLL, world.observe(a)['cultivation']['knowledge'])
        world.validate()

    def test_relationship_requires_recipient_and_projects_private_history(self):
        world = v62.fixture(runtime.SocialWorld, 4, 197153, 'market')
        a, b, c = 'actor.0', 'actor.1', 'actor.2'
        commands = Commands(world, 'relationship')
        request = commands.submit(a, 'relationship_invite', to=b, kind='friendship', seconds=900)
        self.assertFalse(world.command('wrong-role', a, 'relationship_reply', request=request,
                                       version=1, decision='accept')['accepted'])
        commands.submit(b, 'relationship_reply', request=request, version=1, decision='accept')
        self.assertEqual(world.observe(a)['relationships_v64']['peers'][b]['relationship'], 'friendship')
        self.assertFalse(world.observe(c)['relationships_v64']['requests'])
        world.validate()
        torch.set_num_threads(1)
        scorer = runtime.load(MODEL)
        before = runtime.MindRuntime(world, scorer).checkpoint()
        self.assertEqual(runtime.MindRuntime.restore(before, scorer).checkpoint(), before)

    def test_private_claim_and_restore(self):
        torch.set_num_threads(1)
        scorer = runtime.load(MODEL)
        world = v62.fixture(runtime.SocialWorld, 4, 197153, 'market')
        left = runtime.MindRuntime(world, scorer)
        right = runtime.MindRuntime(runtime.SocialWorld(deepcopy(world.state), world.native), scorer)
        Commands(right.world, 'hidden').submit('actor.1', 'claim', to='actor.2', topic='money', value=44)
        a, b = (r._decide('actor.0') for r in (left, right))
        self.assertEqual(a['action'], b['action'])
        self.assertEqual(a['mind_decision']['plans_compared'], b['mind_decision']['plans_compared'])
        restored = runtime.MindRuntime.restore(left.checkpoint(), scorer)
        self.assertEqual(left.checkpoint(), restored.checkpoint())
        self.assertEqual(left._decide('actor.1')['action'], restored._decide('actor.1')['action'])
        self.assertEqual(left.checkpoint(), restored.checkpoint())


if __name__ == '__main__':
    unittest.main()
