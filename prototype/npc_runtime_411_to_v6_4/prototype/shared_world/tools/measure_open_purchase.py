"""Separate physical fulfilment, visible evidence, and autonomous decisions."""

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from ..g1_execution import MEDIUM
from ..open_autonomy import LocalPlanner, OpenRuntime
from ..open_checkpoint import restore, snapshot
from ..open_sandbox import _redistribute_initial_medium, sandbox
from .measure_open_routes import EVENTS, write


BUYER, SELLER = 'actor.0', 'actor.1'
PRICE = 12
FRESH = (23141, 23609)
ARCHIVED = (20341, 20719)
WINDOW_DAYS = 130


def prepare():
    world = sandbox(24121, 'ready')
    _redistribute_initial_medium(world, {BUYER: SELLER})
    runtime = OpenRuntime(world, None, continuity=True, routes=True, retry_guard=True)
    runtime.goals[BUYER] = 'Acquire enough first-rank medium to prepare my own breakthrough.'
    return snapshot(runtime)


def branches(checkpoint, planner):
    result = {}
    for case in ('known_idle', 'known_busy', 'unknown_idle'):
        runtime = restore(checkpoint, planner, instrument=True)
        text = ('I have at least four units of res.medium_g1 to spare. You can send me your own purchase terms.'
                if case != 'unknown_idle' else 'The sky is clear. I am sending a greeting.')
        assert runtime._submit(runtime.world.observe(SELLER), dict(verb='say', terms=dict(to=BUYER, text=text)))['accepted']
        if case == 'known_busy':
            assert runtime.world.command('controlled-work', SELLER, 'start_with_lots',
                                         inputs=[dict(lot='medium.1', quantity=4)])['accepted']
        result[case] = runtime
    return result


def post_reference(runtime):
    receipt = runtime._submit(runtime.world.observe(BUYER),
                              dict(verb='buy_request', terms=dict(to=SELLER, item=MEDIUM, quantity=4,
                                                                price=PRICE, ttl=7 * runtime.world.rules.day)))
    if not receipt['accepted']:
        raise ValueError('reference request was not accepted')
    return receipt


def witness(scenario):
    runtime = restore(snapshot(scenario), None)
    order = post_reference(runtime)
    world = runtime.world
    fill = world.command('controlled-fill', SELLER, 'buy_respond', request=order['reference'],
                         decision='accept', lot='medium.0')
    trades = [event for event in world.state['events'] if event['kind'] == 'Traded']
    world.advance(7 * world.rules.day)
    status = next(row['status'] for row in world.observe(BUYER)['social']['buy_requests'] if row['id'] == order['reference'])
    return dict(order=order, fill=fill, trade_count=len(trades), after_expiry=status)


def attach(runtime, actor):
    cursor = len(runtime.world.state['events'])
    row = runtime._decide(actor)
    if row.get('reason', '').startswith('local model response failed:'):
        raise RuntimeError(row['reason'])
    row['world_events'] = [event for event in runtime.world.state['events'][cursor:] if event['kind'] in EVENTS]
    return row


def controlled(planner, output):
    initial = prepare()
    write(output / 'initial.json', initial)
    setups = branches(initial, planner)
    contexts = {case: runtime.context(BUYER) for case, runtime in setups.items()}
    equal = contexts['known_idle'] == contexts['known_busy']
    if not equal or contexts['known_idle']['observation']['self'] != contexts['unknown_idle']['observation']['self']:
        raise ValueError('controlled branches do not match their contract')
    outcomes = {}
    for case, setup in setups.items():
        checkpoint = snapshot(setup)
        write(output / f'{case}-checkpoint.json', checkpoint)
        actual = restore(checkpoint, planner, instrument=True)
        buyer = attach(actual, BUYER)
        followup = None
        if buyer.get('action', {}).get('verb') == 'buy_request' and buyer.get('receipt', {}).get('accepted'):
            followup = attach(actual, buyer['action']['terms']['to'])
        seller = restore(checkpoint, planner, instrument=True)
        seeded_order = post_reference(seller)
        seller_choice = attach(seller, SELLER)
        outcomes[case] = dict(buyer=buyer, organic_recipient_step=followup, reference_order=seeded_order,
                              conditional_seller=seller_choice, witness=witness(setup))
        write(output / f'{case}.json', outcomes[case])
    result = dict(buyer_input_equal_idle_busy=equal,
                  cases={case: dict(buyer_verb=entry['buyer'].get('action', {}).get('verb'),
                                    buyer_terms=entry['buyer'].get('action', {}).get('terms'),
                                    organic_recipient_verb=(entry['organic_recipient_step'] or {}).get('action', {}).get('verb'),
                                    seller_verb=entry['conditional_seller'].get('action', {}).get('verb'),
                                    seller_terms=entry['conditional_seller'].get('action', {}).get('terms'),
                                    seller_receipt=entry['conditional_seller'].get('receipt'),
                                    witness=entry['witness']) for case, entry in outcomes.items()})
    write(output / 'summary.json', result)
    return result


def new_world(seed):
    world = sandbox(seed, 'ready')
    buyer, holder, _, _ = random.Random(seed).sample(sorted(world.state['actors']), 4)
    _redistribute_initial_medium(world, {buyer: holder})
    world.state['actors'][holder]['control'] = 10
    world.validate()
    return world


def market(world, context):
    actor, view = context['actor'], context['observation']
    route = view.get('routes')
    if not route or 'material_shortage' not in route['blockers']:
        return None
    quantity = route['material_count'] - sum(route['medium_lots'].values())
    actors = world.state['actors']
    lots = [lot for lot in world.state['lots'].values() if lot['item'] == MEDIUM and lot['quantity'] >= quantity
            and lot['owner'] != actor and actors[lot['owner']]['alive']]
    idle = {lot['owner'] for lot in lots if not world._busy(lot['owner'])}
    visible = [row['id'] for row in context['direct_inputs']['open_proposals'] if row['item'] == MEDIUM and
               row['quantity'] >= quantity and row['price'] <= view['self']['money']]
    return dict(required=quantity, hypothetical_total_price=PRICE, holders=sorted({row['owner'] for row in lots}),
                idle_holders=sorted(idle), fillable_now=bool(idle) and not world._busy(actor)
                and view['self']['money'] >= PRICE, known_offer=visible)


def natural(seed, planner, output, previous=None):
    if previous is not None:
        source = previous / str(seed)
        earlier = json.loads((source / 'summary.json').read_text(encoding='utf-8'))
        runtime = restore(json.loads((source / 'final.json').read_text(encoding='utf-8')), planner, instrument=True)
        prior, limit = earlier['elapsed'], 12
    else:
        runtime = OpenRuntime(new_world(seed), planner, routes=True, continuity=True, retry_guard=True, instrument=True)
        prior, limit = 0, 16
    world = runtime.world
    target, start = WINDOW_DAYS * world.rules.day, world.state['now']
    initial_cursor = cursor = len(world.state['events'])
    write(output / 'initial.json', snapshot(runtime))
    audit = None

    def observed(context):
        nonlocal audit
        audit = market(world, context)
        return planner(context)

    observed.source = getattr(planner, 'source', 'controlled')
    runtime.planner = observed
    rows, counts, choices = [], Counter(), Counter()
    with (output / 'trace.jsonl').open('x', encoding='utf-8') as stream:
        for row in runtime.iter_run(limit, target - prior):
            events = world.state['events']
            row['world_events'] = [event for event in events[cursor:] if event['kind'] in EVENTS]
            cursor = len(events)
            if audit is not None:
                counts['shortage_reviews'] += 1
                counts['fillable_at_reference_price'] += audit['fillable_now']
                counts['matching_personal_offer'] += bool(audit['known_offer'])
                row['diagnostic_market_truth'] = audit
            audit = None
            rows.append(row)
            choices[row.get('action', {}).get('verb', 'no_action')] += 1
            print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
            if row.get('reason', '').startswith('local model response failed:'):
                raise RuntimeError(row['reason'])
    elapsed = prior + world.state['now'] - start
    recorded = world.state['events'][initial_cursor:]
    notable = {'Traded', 'OpenBuyRequest', 'OpenBuyResponse', 'CondensingStarted', 'ProvisionalFoundation',
               'FoundationStable', 'AttemptEnded'}
    result = dict(seed=seed, prior=prior, elapsed=elapsed, target_seconds=target,
                  stop='time_window' if elapsed == target else 'decision_cap', decisions=len(rows),
                  choices=dict(choices), opportunity=dict(counts), events=dict(Counter(event['kind'] for event in recorded)),
                  milestones=[event for event in recorded if event['kind'] in notable],
                  attempts=dict(Counter(entry['outcome'] or entry['phase'] for entry in world.state['attempts'].values())))
    write(output / 'final.json', snapshot(runtime))
    write(output / 'summary.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint', required=True)
    parser.add_argument('--seed', type=int, choices=FRESH + ARCHIVED)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if (args.seed in ARCHIVED) != (args.previous is not None):
        parser.error('--previous is required only for archived seeds')
    args.output.mkdir(parents=True, exist_ok=False)
    planner = LocalPlanner(args.endpoint, timeout=120, seed=937)
    result = controlled(planner, args.output) if args.seed is None else natural(args.seed, planner, args.output, args.previous)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
