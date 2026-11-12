import io
import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from prototype.shared_world.g1_execution import TARGET
from prototype.shared_world.open_autonomy import LocalPlanner, OpenRuntime, PlannerFailure, _action_schema
from prototype.shared_world.open_decision_memory import DecisionMemory
from prototype.shared_world.open_social import OpenWorld


SELLER, BUYER, OTHER = 'actor.0', 'actor.1', 'actor.2'


def world():
    return OpenWorld.fixture(count=4, seed=211, rooms=2, practice_source=True)


def lot_for(authority, actor=SELLER):
    return next(row['id'] for row in authority.observe(actor)['inventory'] if row['quantity'] > 0)


def propose(authority, lot):
    return authority.command('offer', SELLER, 'propose', to=BUYER, lot=lot,
                             quantity=1, price=1, ttl=120)


class OpenSocialTests(unittest.TestCase):
    def test_private_speech_has_no_trade_effect(self):
        authority = world()
        before = {actor: row['money'] for actor, row in authority.state['actors'].items()}
        result = authority.command('hello', SELLER, 'say', to=BUYER, text='I already paid.')
        self.assertTrue(result['accepted'])
        self.assertEqual('I already paid.', authority.observe(BUYER)['social']['events'][-1]['text'])
        self.assertEqual([], authority.observe(OTHER)['social']['events'])
        self.assertEqual(before, {actor: row['money'] for actor, row in authority.state['actors'].items()})

    def test_mutual_consent_counteroffer_and_idempotent_trade(self):
        authority = world()
        lot = lot_for(authority)
        balance = authority.observe(BUYER)['self']['money']
        initial = propose(authority, lot)['reference']
        self.assertIsNotNone(initial)
        opened = authority.observe(BUYER)['social']['proposals'][-1]
        self.assertEqual(authority.state['lots'][lot]['item'], opened['item'])
        self.assertNotIn('effective', opened)
        duplicate = authority.command('duplicate', SELLER, 'propose', to=BUYER, lot=lot,
                                      quantity=1, price=1, ttl=120)
        self.assertEqual('duplicate_open_proposal', duplicate['reason'])
        self.assertEqual(balance, authority.observe(BUYER)['self']['money'])
        self.assertFalse(authority.command('snoop', OTHER, 'respond', proposal=initial, decision='accept')['accepted'])
        counter = authority.command('counter', BUYER, 'respond', proposal=initial,
                                    decision='counter', price=2)['reference']
        self.assertNotEqual(initial, counter)
        self.assertFalse(authority.command('stale', BUYER, 'respond', proposal=initial, decision='accept')['accepted'])
        self.assertFalse(authority.command('self', BUYER, 'respond', proposal=counter, decision='accept')['accepted'])
        accepted = authority.command('accept', SELLER, 'respond', proposal=counter, decision='accept')
        self.assertTrue(accepted['accepted'], accepted)
        self.assertEqual(accepted, authority.command('accept', SELLER, 'respond', proposal=counter, decision='accept'))
        self.assertEqual(balance - 2, authority.observe(BUYER)['self']['money'])
        self.assertEqual([], authority.observe(OTHER)['social']['proposals'])
        self.assertEqual([], authority.observe(OTHER)['offers'])
        self.assertFalse(any(message['kind'] == 'sale_offer' for message in authority.observe(OTHER)['responsive']['messages']))
        restored = OpenWorld(authority.state.copy(), authority.native)
        restored.restore(authority.dump())
        self.assertEqual('accepted', restored.observe(SELLER)['social']['proposals'][-1]['status'])

    def test_decline_expiry_and_failed_settlement_do_not_transfer(self):
        authority = world()
        lot = lot_for(authority)
        initial = propose(authority, lot)['reference']
        self.assertTrue(authority.command('decline', BUYER, 'respond', proposal=initial, decision='decline')['accepted'])
        expiring = authority.command('expiring', SELLER, 'propose', to=BUYER, lot=lot,
                                     quantity=1, price=1, ttl=1)['reference']
        authority.advance(2)
        self.assertFalse(authority.command('too-late', BUYER, 'respond', proposal=expiring, decision='accept')['accepted'])
        expensive = authority.command('expensive', SELLER, 'propose', to=BUYER, lot=lot,
                                      quantity=1, price=10000, ttl=120)['reference']
        before = authority.observe(BUYER)
        result = authority.command('cant-pay', BUYER, 'respond', proposal=expensive, decision='accept')
        self.assertEqual('insufficient_money', result['reason'])
        after = authority.observe(BUYER)
        self.assertEqual(before['inventory'], after['inventory'])
        self.assertEqual(before['self']['money'], after['self']['money'])
        self.assertEqual([], after['offers'])
        self.assertEqual('open', after['social']['proposals'][-1]['status'])


def wait(goal='continue my own work'):
    return dict(goal=goal, action=dict(verb='wait', terms=dict(seconds=600)))


class OpenAutonomyTests(unittest.TestCase):
    def test_no_player_two_controllers_can_negotiate_and_record_real_receipts(self):
        authority = world()

        def planner(context):
            personal = context['observation']
            if context['actor'] == SELLER and not personal['social']['proposals']:
                return dict(goal='get paid for my goods', action=dict(verb='propose', terms=dict(
                    to=BUYER, lot=personal['inventory'][0]['id'], quantity=1, price=3, ttl=120)))
            incoming = next((row for row in personal['social']['proposals']
                             if row['to'] == context['actor'] and row['status'] == 'open'), None)
            if incoming:
                decision = dict(proposal=incoming['id'], decision='accept')
                if context['actor'] == BUYER and incoming['price'] > 2:
                    decision.update(decision='counter', price=2)
                return dict(goal='make a feasible deal', action=dict(verb='respond', terms=decision))
            return wait()

        runtime = OpenRuntime(authority, planner)
        rows = runtime.run(10, 30)
        self.assertTrue(any(row.get('receipt', {}).get('accepted') for row in rows if row.get('action', {}).get('verb') == 'propose'))
        self.assertEqual(['superseded', 'accepted'],
                         [row['status'] for row in authority.observe(BUYER)['social']['proposals']])
        self.assertEqual(1, sum(event['kind'] == 'Traded' for event in authority.state['events']))

    def test_private_facts_do_not_change_context_but_delivered_message_does(self):
        left, right = world(), world()
        other_lot = lot_for(right, BUYER)
        right.state['lots'][other_lot]['effective'] = not right.state['lots'][other_lot]['effective']
        left.observe(BUYER)

        def planner(context):
            messages = context['observation']['social']['events']
            if not messages:
                return wait()
            return dict(goal='verify what I heard', action=dict(verb='say', terms=dict(
                to=messages[-1]['actor'], text='Where did you hear that?')))

        left_runtime = OpenRuntime(left, planner, player=OTHER)
        right_runtime = OpenRuntime(right, planner, player=OTHER)
        self.assertEqual(left_runtime.context(SELLER), right_runtime.context(SELLER))
        sent = right_runtime.submit_player('say', to=SELLER, text='I have news.')
        self.assertTrue(sent['accepted'])
        self.assertNotEqual(left_runtime.context(SELLER), right_runtime.context(SELLER))
        self.assertEqual([], right_runtime.context(BUYER)['observation']['social']['events'])
        self.assertEqual('waiting', left_runtime.run(1, 10)[0]['status'])
        right_decision = right_runtime.run(1, 10)[0]
        self.assertEqual('say', right_decision['action']['verb'])
        self.assertTrue(right_decision['receipt']['accepted'])

    def test_invalid_reply_and_transport_error_are_not_silently_replaced(self):
        for planner in (lambda _: dict(goal='fake it', action=dict(verb='teleport', terms={})),
                        self._fail):
            with self.subTest(planner=planner):
                authority = world()
                rows = OpenRuntime(authority, planner).run(1, 10)
                self.assertEqual('planner_error', rows[0]['status'])
                self.assertFalse(authority.state['receipts'])

    def test_bad_or_unknown_arguments_cannot_be_used_as_probes(self):
        authority = world()
        def planner(_):
            return dict(goal='look into a pocket', action=dict(verb='read_label', terms=dict(lot=lot_for(authority, BUYER))))
        runtime = OpenRuntime(authority, planner)
        self.assertEqual('planner_error', runtime.run(1, 10)[0]['status'])
        self.assertFalse(authority.state['receipts'])

    def test_direct_inputs_prioritize_only_the_actors_own_incoming_proposals(self):
        authority = world()
        key = propose(authority, lot_for(authority))['reference']
        runtime = OpenRuntime(authority, lambda _: wait())
        buyer = runtime.context(BUYER)
        self.assertEqual(['actor', 'direct_inputs'], list(buyer)[:2])
        self.assertEqual([key], [row['id'] for row in buyer['direct_inputs']['open_proposals']])
        self.assertEqual([], runtime.context(SELLER)['direct_inputs']['open_proposals'])
        self.assertEqual([], runtime.context(OTHER)['direct_inputs']['open_proposals'])

    def test_decline_is_delivered_only_to_the_proposer_as_a_response(self):
        authority = world()
        proposal = propose(authority, lot_for(authority))['reference']

        def choose(context):
            if not context['direct_inputs']['recent_responses']:
                return wait()
            return dict(goal='look for a different partner', action=dict(verb='say', terms=dict(to=OTHER, text='Can we talk?')))

        runtime = OpenRuntime(authority, choose, player=BUYER)
        self.assertTrue(runtime.submit_player('respond', proposal=proposal, decision='decline')['accepted'])
        received = runtime.context(SELLER)['direct_inputs']['recent_responses']
        self.assertEqual([(proposal, 'decline')], [(event['proposal'], event['decision']) for event in received])
        self.assertFalse(runtime.context(BUYER)['direct_inputs']['recent_responses'])
        self.assertFalse(runtime.context(OTHER)['direct_inputs']['recent_responses'])
        next_row = runtime.run(1, 2)[0]
        self.assertEqual(SELLER, next_row['actor'])
        self.assertEqual(('say', OTHER), (next_row['action']['verb'], next_row['action']['terms']['to']))
        self.assertTrue(next_row['receipt']['accepted'])
        self.assertEqual('declined', authority.state['open_proposals'][proposal]['status'])

    def test_decision_facts_use_own_stock_verified_labels_and_unexpired_sent_proposals(self):
        authority = world()
        lot = lot_for(authority)
        expected_quantity = next(row['quantity'] for row in authority.observe(SELLER)['inventory'] if row['id'] == lot)
        key = propose(authority, lot)['reference']
        runtime = OpenRuntime(authority, lambda _: wait())
        seller = runtime.context(SELLER)
        self.assertEqual('decision_facts', list(seller)[2])
        facts = seller['decision_facts']
        self.assertNotIn(lot, facts['verified_labels'])
        self.assertEqual(expected_quantity, facts['owned_stock'][lot])
        self.assertEqual([dict(id=key, to=BUYER, lot=lot, quantity=1, price=1,
                               expires=seller['observation']['at'] + 120)], facts['sent_open_proposals'])
        for actor in (BUYER, OTHER):
            other_facts = runtime.context(actor)['decision_facts']
            self.assertNotIn(lot, other_facts['owned_stock'])
            self.assertEqual([], other_facts['sent_open_proposals'])
        receipt = authority.command('inspect-first', SELLER, 'read_label', lot=lot)
        self.assertTrue(receipt['accepted'], receipt)
        authority.advance(60)
        self.assertIn(lot, runtime.context(SELLER)['decision_facts']['verified_labels'])
        self.assertNotIn(lot, runtime.context(OTHER)['decision_facts']['verified_labels'])
        self.assertEqual(key, runtime.context(SELLER)['decision_facts']['sent_open_proposals'][0]['id'])
        authority.advance(60)
        self.assertEqual([], runtime.context(SELLER)['decision_facts']['sent_open_proposals'])

    def test_decision_facts_do_not_override_the_planners_own_choice(self):
        authority = world()
        lot = lot_for(authority)
        self.assertTrue(authority.command('inspect-first', SELLER, 'read_label', lot=lot)['accepted'])
        authority.advance(60)

        def planner(context):
            self.assertIn(lot, context['decision_facts']['verified_labels'])
            return dict(goal='double-check my own label', action=dict(verb='read_label', terms=dict(lot=lot)))

        result = OpenRuntime(authority, planner).run(1, 10)[0]
        self.assertEqual('read_label', result['action']['verb'])
        self.assertTrue(result['receipt']['accepted'])

    def test_live_contention_defers_a_repeat_and_keeps_successful_progress(self):
        authority = OpenWorld.fixture(count=4, seed=211, rooms=2, owner=SELLER, notice_delay=1)
        other_reader = OTHER
        for actor in (SELLER, BUYER, other_reader):
            authority.state['actors'][actor].update(
                stage=TARGET, control=0, chapter_learned=False, source_control=80, progress=0,
                mana_capacity=authority.rules.stages[TARGET]['mana_capacity'],
                life_limit_s=authority.rules.life['realm.foundation'])
        authority.validate()
        access = authority.command('license', SELLER, 'grant_access', copy='copy.foundation.1',
                                   price=0, expires=authority.state['now'] + 7200)['reference']
        self.assertIsNotNone(access)
        baseline = OpenWorld(deepcopy(authority.state), authority.native)

        def planner(context):
            if context['actor'] not in (BUYER, other_reader) or context['observation']['continuation']['theory_seconds']:
                return wait()
            return dict(goal='gain knowledge', action=dict(verb='use_access', terms=dict(access=access, seconds=600)))

        rows = OpenRuntime(authority, planner).run(60, 1400)
        attempts = [row for row in rows if row['actor'] == other_reader and row.get('action', {}).get('verb') == 'use_access']
        self.assertEqual(['submitted', 'deferred', 'submitted'], [row['status'] for row in attempts])
        self.assertEqual('copy_unavailable', attempts[0]['receipt']['reason'])
        self.assertTrue(attempts[-1]['receipt']['accepted'])
        self.assertEqual(600, authority.state['continuation']['theory'][BUYER])
        self.assertEqual(600, authority.state['continuation']['theory'][other_reader])
        comparison = OpenRuntime(baseline, planner)
        comparison.memory = {actor: UngatedMemory(actor) for actor in comparison.memory}
        without_gate = comparison.run(120, 1400)
        self.assertEqual(baseline.state['continuation']['theory'], authority.state['continuation']['theory'])
        self.assertLess(book_rejections(rows), book_rejections(without_gate))

    @staticmethod
    def _fail(_):
        raise PlannerFailure('local server unavailable')


class UngatedMemory(DecisionMemory):
    def deferred(self, view, action):
        return None


def book_rejections(rows):
    return sum(row.get('receipt', {}).get('reason') == 'copy_unavailable' for row in rows)


class LocalPlannerTests(unittest.TestCase):
    def test_only_counteroffers_advertise_price_or_quantity(self):
        authority = world()
        key = propose(authority, lot_for(authority))['reference']
        context = OpenRuntime(authority, lambda _: wait()).context(BUYER)
        options = _action_schema(context['observation'])['properties']['action']['oneOf']
        response = next(variant['properties']['terms'] for variant in options
                        if variant['properties']['verb']['const'] == 'respond')
        consent, counteroffer = response['oneOf']
        self.assertEqual({'proposal', 'decision'}, set(consent['properties']))
        self.assertFalse(consent['additionalProperties'])
        self.assertEqual({'accept', 'decline'}, set(consent['properties']['decision']['enum']))
        self.assertEqual([key], consent['properties']['proposal']['enum'])
        self.assertEqual('counter', counteroffer['properties']['decision']['const'])
        self.assertEqual({'proposal', 'decision', 'price', 'quantity'}, set(counteroffer['properties']))

    def test_transport_constrains_action_structure_not_specific_terms(self):
        planner = LocalPlanner('http://127.0.0.1:9090')
        response = dict(choices=[dict(message=dict(content=json.dumps(wait())))])
        planner.opener = Mock()
        planner.opener.open.return_value = io.BytesIO(json.dumps(response).encode())
        context = OpenRuntime(world(), planner).context(SELLER)
        self.assertEqual(wait(), planner(context))
        body = json.loads(planner.opener.open.call_args.args[0].data)
        self.assertIn('decision_facts', body['messages'][0]['content'])
        self.assertIn('decision_facts', json.loads(body['messages'][1]['content'].split('\n')[0]))
        schema = body['response_format']['json_schema']['schema']['properties']['action']
        options = {row['properties']['verb']['const']: row['properties']['terms'] for row in schema['oneOf']}
        self.assertEqual('integer', options['propose']['properties']['price']['type'])
        self.assertEqual('string', options['propose']['properties']['to']['type'])
        self.assertNotIn('const', options['propose']['properties']['price'])
        self.assertEqual(10000, context['observation']['self']['progress'])
        self.assertNotIn('cultivate', options)
        self.assertNotIn('respond', options)
        self.assertNotIn('self_study', options)
