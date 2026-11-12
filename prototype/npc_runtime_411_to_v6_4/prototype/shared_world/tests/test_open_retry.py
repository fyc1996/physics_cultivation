import unittest

from prototype.shared_world.open_autonomy import OpenRuntime, _action_schema
from prototype.shared_world.open_checkpoint import restore, snapshot
from prototype.shared_world.open_retry import rules
from prototype.shared_world.open_sandbox import sandbox


def answer(verb, **terms):
    return dict(goal='my choice', action=dict(verb=verb, terms=terms))


class OpenRetryTests(unittest.TestCase):
    def test_same_label_does_not_restart_and_other_lots_stay_available(self):
        world = sandbox(8171, 'mixed')
        runtime = OpenRuntime(world, lambda _: answer('read_label', lot='focus.0'), retry_guard=True)
        first, = runtime.run(1, 100)
        self.assertTrue(first['receipt']['accepted'])
        world.advance(60)
        frame = runtime.context('actor.0')['observation']
        options = next(item['properties']['terms']['properties']['lot']['enum']
                       for item in _action_schema(frame)['properties']['action']['oneOf']
                       if item['properties']['verb']['const'] == 'read_label')
        self.assertNotIn('focus.0', options)
        self.assertIn('medium.0', options)
        repeat = runtime._decide('actor.0')
        self.assertEqual('known_label_no_new_evidence', repeat['feedback']['reason'])
        self.assertNotIn('receipt', repeat)
        self.assertEqual(1, sum(event['kind'] == 'ReadLabelStarted' for event in world.state['events']))

    def test_proposal_expiry_and_changed_price_are_not_duplicates(self):
        world = sandbox(8171, 'mixed')
        terms = dict(to='actor.1', lot='focus.0', quantity=1, price=0, ttl=60)
        runtime = OpenRuntime(world, lambda _: answer('propose', **terms), retry_guard=True)
        first = runtime._decide('actor.0')
        self.assertTrue(first['receipt']['accepted'])
        terms['ttl'] = 120
        repeat = runtime._decide('actor.0')
        self.assertEqual('duplicate_open_proposal', repeat['feedback']['reason'])
        self.assertEqual(first['receipt']['reference'], repeat['feedback']['proposal'])
        self.assertNotIn('receipt', repeat)
        schema = next(item['properties']['terms'] for item in
                      _action_schema(runtime.context('actor.0')['observation'])['properties']['action']['oneOf']
                      if item['properties']['verb']['const'] == 'propose')

        def contains(values):
            return any(all((value in spec['enum'] if 'enum' in spec else
                            spec.get('minimum', value) <= value <= spec.get('maximum', value))
                           for key, value in values.items() if (spec := candidate['properties'][key]))
                       for candidate in schema['oneOf'])

        self.assertFalse(contains(terms))
        self.assertTrue(contains(dict(terms, price=1)))
        self.assertTrue(contains(dict(terms, quantity=2)))
        self.assertTrue(contains(dict(terms, to='actor.2')))
        terms['price'] = 1
        self.assertTrue(runtime._decide('actor.0')['receipt']['accepted'])
        world.advance(60)
        terms['price'] = 0
        reopened = runtime.context('actor.0')['observation']['retry_rules']['released_proposals']
        self.assertTrue(any(row['id'] == first['receipt']['reference'] for row in reopened))
        self.assertTrue(runtime._decide('actor.0')['receipt']['accepted'])

    def test_only_a_new_conflicting_personal_statement_reopens_known_mark(self):
        world = sandbox(8171, 'mixed')
        self.assertTrue(world.command('first-look', 'actor.0', 'read_label', lot='focus.0')['accepted'])
        world.advance(60)
        view = world.observe('actor.0')
        original = view['information']['labels']['focus.0']
        view['information']['statements']['focus.0'] = [dict(original, source='seller_statement', event=original['event'] + 1)]
        self.assertIn('focus.0', rules(view)['blocked_labels'])
        view['information']['statements']['focus.0'][0]['value'] += 1
        self.assertIn('focus.0', rules(view)['reopened_labels'])

    def test_declined_proposal_reopens_without_changing_other_participants(self):
        world = sandbox(8171, 'mixed')
        runtime = OpenRuntime(world, None, player='actor.3', retry_guard=True)
        request = dict(to='actor.1', lot='focus.0', quantity=1, price=0, ttl=600)
        first = world.command('first-proposal', 'actor.0', 'propose', **request)
        other = runtime.context('actor.2')['observation']['retry_rules']
        self.assertFalse(other['pending_proposals'])
        self.assertNotIn('retry_rules', runtime.context('actor.3')['observation'])
        self.assertTrue(world.command('reply', 'actor.1', 'respond',
                                      proposal=first['reference'], decision='decline')['accepted'])
        current = restore(snapshot(runtime), None)
        visible = current.context('actor.0')['observation']['retry_rules']
        self.assertFalse(visible['pending_proposals'])
        self.assertEqual('declined', visible['released_proposals'][0]['status'])
        self.assertTrue(current.world.command('new-proposal', 'actor.0', 'propose', **request)['accepted'])
