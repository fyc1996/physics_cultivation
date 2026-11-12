import json
import unittest

from prototype.shared_world.cultivation_runtime_v64 import load
from prototype.shared_world.cultivation_runtime_v64_aid import MindRuntime, SocialWorld as AidWorld
from prototype.shared_world.observer.play_v64_aid import Session, prepare_aid_demo
from prototype.shared_world.organization_aid_v64 import EVENT
from prototype.shared_world.tests import test_life_world_v60 as life
from prototype.shared_world.tools.evaluate_interactions_v63 import MODEL


A, B, C, D = life.A, life.B, life.C, life.D


class OrganizationAidTests(unittest.TestCase):
    command = life.LifeWorldTests.command
    ok = life.LifeWorldTests.ok
    reject = life.LifeWorldTests.reject
    guild = life.LifeWorldTests.guild
    travel = life.LifeWorldTests.travel
    join = life.LifeWorldTests.join
    contribute_duty = life.LifeWorldTests.contribute_duty
    clone = life.LifeWorldTests.clone

    def setUp(self):
        self.world = AidWorld.fixture(count=4, seed=60, plants=0)
        self.serial = 0
        self.guild(B, C, D)
        self.join(A, B, C)
        self.contribute_duty(A, B)
        self.ok(A, 'life_claim_office')

    def fund(self, amount=24):
        gift = self.ok(B, 'social_propose', to=A, kind='gift',
                       terms={'amount': amount}, ttl=600)
        self.reject(A, 'org_aid_fund', proposal=gift)
        self.ok(A, 'social_respond', proposal=gift, version=1, decision='accept')
        self.ok(A, 'org_aid_fund', proposal=gift)
        self.reject(A, 'org_aid_fund', proposal=gift)

    def layer(self, actor):
        return self.world.observe(actor)['organization_aid_v64']

    def test_paid_only_after_independent_acceptance_and_survives_reload(self):
        self.fund()
        self.reject(D, 'org_aid_request', amount=16, seconds=600)
        ref = self.ok(C, 'org_aid_request', amount=16, seconds=600)
        self.reject(B, 'org_aid_offer', request=ref, amount=12)
        self.assertEqual([], self.layer(D)['requests'])
        self.assertFalse(any(e['kind'] == EVENT for e in self.world.observe(D)['events']))
        proposal = self.ok(A, 'org_aid_offer', request=ref, amount=12)
        self.assertEqual(12, self.layer(A)['budget']['available'])
        before = self.world.state['actors'][C]['money']
        self.world = self.clone()
        self.world.validate()
        self.assertEqual(before, self.world.state['actors'][C]['money'])
        self.reject(C, 'social_respond', proposal=proposal, version=1,
                    decision='counter', terms={'amount': 30})
        receipt = self.command(C, 'social_respond', proposal=proposal, version=1, decision='accept')
        self.assertTrue(receipt['accepted'], receipt)
        self.assertEqual(receipt, self.world.command(f'test.{self.serial}', C, 'social_respond',
                         proposal=proposal, version=1, decision='accept'))
        self.assertEqual(before + 12, self.world.state['actors'][C]['money'])
        self.assertEqual('paid', self.layer(C)['requests'][0]['status'])
        self.assertEqual({'funded': 24, 'reserved': 0, 'paid': 12, 'available': 12},
                         self.layer(A)['budget'])
        self.world.validate()

    def test_expiry_decline_and_handover_end_old_authority(self):
        self.fund()
        ref = self.ok(C, 'org_aid_request', amount=20, seconds=200)
        proposal = self.ok(A, 'org_aid_offer', request=ref, amount=20)
        second = self.ok(B, 'org_aid_request', amount=20, seconds=600)
        self.reject(A, 'org_aid_offer', request=second, amount=20)
        self.ok(C, 'social_respond', proposal=proposal, version=1, decision='decline')
        proposal = self.ok(A, 'org_aid_offer', request=second, amount=20)
        self.world.advance(200)
        handover = self.ok(A, 'life_offer_handover', to=B, seconds=200)
        self.ok(B, 'life_accept_handover', handover=handover)
        self.reject(B, 'social_respond', proposal=proposal, version=1, decision='accept')
        self.assertIsNone(self.layer(A)['budget'])
        self.assertEqual('unavailable', self.layer(B)['requests'][0]['status'])
        self.assertEqual(0, self.layer(B)['budget']['available'])
        self.world.advance(400)
        self.assertEqual('expired', self.layer(B)['requests'][0]['status'])
        self.world.validate()

    def test_save_rejects_unbacked_funding_and_private_view_forgery(self):
        self.fund()
        self.ok(C, 'org_aid_request', amount=16, seconds=600)
        state = json.loads(self.world.dump())
        next(e for e in state['events'] if e['kind'] == EVENT)['amount'] += 1
        with self.assertRaises(ValueError):
            AidWorld(state, self.world.native).validate()
        self.layer(A)
        self.layer(D)
        state = json.loads(self.world.dump())
        state['actors'][D]['K']['organization_aid_v64'] = self.layer(A)
        with self.assertRaises(ValueError):
            AidWorld(state, self.world.native).validate()


class OrganizationAidObserverTests(unittest.TestCase):
    def test_local_menu_submits_actual_authority_command_and_restores(self):
        import torch

        torch.set_num_threads(1)
        world = AidWorld.fixture(count=4, seed=60, plants=0)
        prepare_aid_demo(world)
        scorer = load(MODEL)
        applicant = Session(MindRuntime(world, scorer, player=C), manifest=MODEL)
        state = applicant.view()
        request = next(c for c in state['player']['options'] if c['action'] ==
                       dict(verb='org_aid_request', terms={'amount': 12, 'seconds': 3600}))
        applicant.act(request['key'], state['revision'])
        state = applicant.view()
        layer = state['selected']['observation']['organization_aid_v64']
        self.assertEqual('requested', layer['requests'][0]['status'])
        self.assertEqual(C, state['player']['id'])
        applicant.load_checkpoint(applicant.checkpoint())
        self.assertEqual('requested', applicant.runtime.world.observe(C)[
            'organization_aid_v64']['requests'][0]['status'])
        saved_world = applicant.runtime.world
        steward_world = AidWorld(json.loads(saved_world.dump()), saved_world.native)
        steward = Session(MindRuntime(steward_world, scorer, player=A), manifest=MODEL)
        state = steward.view()
        offer = next(c for c in state['player']['options'] if c['action']['verb'] == 'org_aid_offer'
                     and c['action']['terms']['amount'] == 12)
        steward.act(offer['key'], state['revision'])
        self.assertEqual('offered', steward_world.observe(A)['organization_aid_v64']['requests'][0]['status'])
        receipt = saved_world.command('independent-steward', A, offer['action']['verb'], **offer['action']['terms'])
        self.assertTrue(receipt['accepted'], receipt)
        state = applicant.view()
        grant = layer['requests'][0]['id']
        grant_row = next(r for r in state['selected']['observation']['organization_aid_v64'][
            'requests'] if r['id'] == grant)
        accept = next(c for c in state['player']['options'] if c['action'] == dict(
            verb='social_respond', terms=dict(proposal=grant_row['proposal'], version=1, decision='accept')))
        applicant.act(accept['key'], state['revision'])
        self.assertEqual('paid', applicant.runtime.world.observe(C)['organization_aid_v64']['requests'][0]['status'])
