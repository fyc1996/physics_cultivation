import unittest
from types import SimpleNamespace
import torch
from prototype.npc_policy.policy_v64 import ProposalModel, action_fields, learned_scope, memory_tokens
from prototype.npc_policy.social_choice_v64 import assess, slot_paths
from prototype.shared_world.cultivation_world_v57 import SCROLL


class DecisionFeatures(unittest.TestCase):
    def test_fields_to_reserved_guild_requires_two_legal_legs(self):
        slot = dict(id='facility.5', facility=SCROLL, status='reserved', start=900, end=2100)
        view = dict(at=300, facility_reservations=[slot],
                    society=dict(location='fields', opportunities=[dict(kind='travel', place='valley')]))
        row, = slot_paths(view)
        self.assertEqual(row['action']['terms']['place'], 'valley')
        self.assertEqual(row['objective'], 'learning.skill')
        self.assertEqual(assess(view, SimpleNamespace(state={}), row)['deadline'], 1500)
        view['at'] = 901
        self.assertEqual(list(slot_paths(view)), [])

    def test_queue_requires_personal_capacity_failure(self):
        view = dict(actor='a', at=300, cultivation={'knowledge': []})
        queue = dict(action=dict(verb='facility_enqueue', terms=dict(facility=SCROLL, seconds=1200)),
                     evidence_refs=[SCROLL])
        mind = SimpleNamespace(state={'episodes': []})
        self.assertIsNone(assess(view, mind, queue))
        mind.state['episodes'].append(dict(action=dict(verb='facility_reserve', terms=queue['action']['terms']),
                                           accepted=False, at=299, reason='facility_capacity_or_time_conflict'))
        self.assertEqual(assess(view, mind, queue)['family'], 'facility')
        self.assertIsNone(assess(dict(view, at=1200), mind, queue))

    def test_attention_is_invariant_to_record_order_and_receives_gradients(self):
        torch.manual_seed(64)
        model = ProposalModel()
        torch.nn.init.normal_(model.readout.weight)
        context, fields = torch.randn(3, 96), torch.randn(3, 160)
        permuted = torch.cat((fields[:, :96], fields[:, 96:].reshape(3, 4, 16)[:, [2, 0, 3, 1]].reshape(3, 64)), -1)
        self.assertTrue(torch.allclose(model(context, fields), model(context, permuted), atol=1e-6))
        model(context, fields).sum().backward()
        self.assertGreater(model.memory.weight.grad.abs().sum().item(), 0)

    def test_memory_retrieval_is_private_and_object_specific(self):
        view = dict(actor='a', at=20, interactions=dict(evidence=[
            dict(id='proof.1', subject='b', to='a', topic='money', value=4, at=10),
            dict(id='proof.2', subject='c', to='c', topic='money', value=99, at=10)]))
        mind = SimpleNamespace(state=dict(episodes=[], traits={}, values={}))
        first = memory_tokens(view, mind, 'b', 'resources.money')
        view['interactions']['evidence'][1]['value'] = 10
        self.assertEqual(first, memory_tokens(view, mind, 'b', 'resources.money'))
        view['interactions']['evidence'][0]['value'] = 10
        self.assertNotEqual(first, memory_tokens(view, mind, 'b', 'resources.money'))

    def test_reference_ids_are_excluded_and_terms_are_retained(self):
        a = dict(verb='social_respond', terms=dict(proposal='proposal.1', decision='accept', amount=2))
        b = dict(verb='social_respond', terms=dict(proposal='proposal.9', decision='accept', amount=2))
        c = dict(verb='social_respond', terms=dict(proposal='proposal.1', decision='accept', amount=20))
        self.assertEqual(action_fields(a), action_fields(b))
        self.assertNotEqual(action_fields(a), action_fields(c))

    def test_generic_inquiries_do_not_get_a_specialized_learning_bonus(self):
        inquiry = dict(verb='inquire', terms=dict(to='actor.1', topic='money'))
        self.assertFalse(learned_scope(dict(action=inquiry, family='evidence', reason='response_pending')))
        self.assertTrue(learned_scope(dict(action=inquiry, family='evidence', reason='snapshot_conflict')))
