import unittest

from prototype.shared_world.open_decision_memory import DecisionMemory


DAY = 86400
FIRST = ('use_access', {'access': 'standing', 'seconds': 7200})
SAME_COPY = ('accept_reading', {'offer': 'alternate', 'seconds': 3600})
OTHER_COPY = ('accept_reading', {'offer': 'different', 'seconds': 3600})


def view(at=100, messages=(), actor='npc'):
    return dict(actor=actor, at=at,
                practice=dict(access=[dict(id='standing', copy='copy.1')]),
                continuation=dict(offers=[dict(id='alternate', copy='copy.1'),
                                          dict(id='different', copy='copy.2')]),
                responsive=dict(messages=list(messages)))


def release(order, copy='copy.1', at=100):
    return dict(kind='copy_available', copy=copy, order=order, received_at=at)


def receipt(accepted=False, reason='copy_unavailable'):
    return dict(accepted=accepted, reason=reason, command_id='attempt', reference=None)


class OpenDecisionMemoryTests(unittest.TestCase):
    def test_proposal_failures_retain_lot_and_counterparty_without_gating_alternatives(self):
        memory = DecisionMemory('npc')
        action = ('propose', dict(to='other', lot='lot.1', quantity=1, price=0, ttl=90))
        memory.record(view(), action, receipt(reason='duplicate_open_proposal'))
        entry = memory.context(view())['recent'][0]
        self.assertEqual(('lot.1', 'other', 'duplicate_open_proposal'),
                         (entry['target'], entry['counterparty'], entry['reason']))
        self.assertIsNone(memory.deferred(view(), ('propose', dict(action[1], to='different'))))

    def test_response_remembers_only_the_visible_author(self):
        memory = DecisionMemory('npc')
        personal = dict(view(), social=dict(proposals=[dict(id='p.1', author='sender', to='npc')]))
        memory.record(personal, ('respond', dict(proposal='p.1', decision='accept')), receipt(reason='insufficient_money'))
        entry = memory.context(personal)['recent'][0]
        self.assertEqual(('p.1', 'sender'), (entry['target'], entry['counterparty']))

    def test_repeats_are_bound_to_the_copy_not_offer_or_duration(self):
        memory = DecisionMemory('npc')
        memory.record(view(), FIRST, receipt())
        blocked = memory.deferred(view(at=101), SAME_COPY)
        self.assertEqual(('copy.1', 'copy_unavailable', 100 + DAY),
                         (blocked['target'], blocked['reason'], blocked['retry_at']))
        self.assertIsNone(memory.deferred(view(at=101), OTHER_COPY))
        self.assertIsNone(memory.deferred(view(at=101), ('say', {'to': 'someone'})))
        self.assertIsNone(memory.deferred(view(at=100 + DAY), FIRST))

    def test_old_unreceived_and_unrelated_notices_do_not_grant_retries(self):
        memory = DecisionMemory('npc')
        old = release(2)
        memory.record(view(messages=[old]), FIRST, receipt())
        self.assertIsNotNone(memory.deferred(view(101, [old, release(5, 'copy.2'),
                                                       release(6, at=102), release(7, at=None)]), FIRST))
        fresh = release(4, at=102)
        self.assertIsNone(memory.deferred(view(102, [old, fresh]), FIRST))
        memory.record(view(102, [old, fresh]), FIRST, dict(receipt(), command_id='second'))
        self.assertIsNotNone(memory.deferred(view(103, [old, fresh]), FIRST))

    def test_receipts_are_actor_local_and_detached(self):
        memory = DecisionMemory('npc')
        own = view()
        result = receipt(False, 'insufficient_money')
        memory.record(own, FIRST, result)
        result['reason'] = 'changed'
        context = memory.context(own)
        self.assertEqual('insufficient_money', context['recent'][0]['reason'])
        context['recent'][0]['reason'] = 'changed again'
        self.assertEqual('insufficient_money', memory.context(own)['recent'][0]['reason'])
        self.assertEqual([], memory.context(own)['deferred'])
        with self.assertRaises(ValueError):
            memory.record(view(actor='other'), FIRST, receipt())
        with self.assertRaises(ValueError):
            memory.context(view(actor='other'))

    def test_accepted_retry_clears_the_deferral(self):
        memory = DecisionMemory('npc')
        memory.record(view(), FIRST, receipt())
        later = view(100 + DAY)
        memory.record(later, SAME_COPY, dict(receipt(True, ''), command_id='successful'))
        self.assertEqual([], memory.context(later)['deferred'])
        self.assertTrue(memory.context(later)['recent'][-1]['accepted'])

    def test_repeated_losses_wait_for_a_stagger_after_a_fresh_release(self):
        memory = DecisionMemory('npc')
        memory.record(view(), FIRST, receipt())
        first_release = release(1, at=200)
        memory.record(view(200, [first_release]), FIRST, dict(receipt(), command_id='second'))
        next_release = release(2, at=500)
        observed = view(500, [first_release, next_release])
        deferred = memory.deferred(observed, FIRST)
        self.assertGreater(deferred['retry_at'], 500)
        self.assertLessEqual(deferred['retry_at'], 620)
        self.assertIsNone(memory.deferred(view(deferred['retry_at'], [first_release, next_release]), FIRST))

    def test_old_release_cannot_fast_track_a_late_retry(self):
        memory = DecisionMemory('npc')
        memory.record(view(), FIRST, receipt())
        stale = view(3600, [release(5, at=200)])
        self.assertEqual(100 + DAY, memory.deferred(stale, FIRST)['retry_at'])
