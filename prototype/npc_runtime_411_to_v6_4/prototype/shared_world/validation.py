"""Independent checks use exported W, not the native validator's result."""
import copy
import statistics
from collections import Counter

from decisions import candidates
from knowledge import observe, policy_input


def check_world(state):
    errors = []
    total = list(state['stock'])
    money = sum(a['money'] for a in state['actors'])
    for a in state['actors']:
        if a['money'] < 0 or any(q < 0 for q in a['inventory']):
            errors.append('negative_asset')
        total = [x + y for x, y in zip(total, a['inventory'])]
    for o in state['offers']:
        total = [x + y for x, y in zip(total, o['escrow'])]
        if o['kind'] == 'commission' and o['status'] in ('open', 'running'):
            money += o['price']
        if o['status'] in ('running', 'done') and o['taker'] < 0:
            errors.append('missing_counterparty_consent')
    occupied = []
    for j in state['jobs']:
        occupied.append(j['actor'])
        if j['kind'] == 'learn':
            occupied.append(j['owner'])
        if j['kind'] == 'gather':
            total[j['item']] += j['quantity']
    if len(set(occupied)) != len(occupied):
        errors.append('actor_double_booked')
    if sum(j['kind'] == 'process' for j in state['jobs']) > 1:
        errors.append('workstation_overbooked')
    if state['seats']['occupied'] > state['seats']['capacity']:
        errors.append('environment_overbooked')
    if money != state['money_initial']:
        errors.append('money_conservation')
    if any(total[i] + state['consumed'][i] != state['initial'][i] + state['produced'][i] for i in range(4)):
        errors.append('inventory_conservation')
    events = state['events']
    if state['schema'] in ('shared-world/0.2','shared-world/0.3'):
        batches = sum(e['kind'] == 'InputsCommitted' for e in events)
        products = sum(e['kind'] == 'ProcessProduced' for e in events)
        if state['consumed'] != [1000*batches, 100*batches, batches, 0] or state['produced'] != [0, 0, 0, 200*products]:
            errors.append('process_causality')
    if any(b['sequence'] <= a['sequence'] or b['at'] < a['at'] for a, b in zip(events, events[1:])):
        errors.append('event_order')
    return sorted(set(errors))


def information_counterfactual(state, preferences):
    # Same visible facts, only hidden other-person truth changes.
    actor = 0
    a = observe(state, actor)
    changed = copy.deepcopy(state)
    for p in changed['actors'][1:]:
        p['money'] += 12345
        p['inventory'][0] += 54321
        p['knows_ink'] = not p['knows_ink']
    b = observe(changed, actor)
    ca, cb = candidates(a, preferences), candidates(b, preferences)
    return policy_input(a, ca, preferences, None) == policy_input(b, cb, preferences, None)


def distribution(values):
    if not values:
        return {'count': 0}
    ordered = sorted(values)
    return {'count': len(values), 'total_ms': sum(values), 'p50_ms': statistics.median(values),
            'p95_ms': ordered[min(len(ordered) - 1, int(len(ordered) * .95))], 'max_ms': max(values)}


def evaluate(sim):
    state = sim.world.state()
    errors = check_world(state)
    info = information_counterfactual(state, sim.people[0]['preferences'])
    events = Counter(e['kind'] for e in state['events'])
    rejects = Counter(t['receipt']['reason'] for t in sim.traces if not t['receipt']['accepted'])
    decisions = sim.decision_log
    phases = {}
    for phase in ('cold', 'steady', 'reevaluation'):
        rows = [d for d in decisions if d['phase'] == phase]
        phases[phase] = {'decisions': len(rows), 'queue': distribution([d['queue_ms'] for d in rows]),
                         'backend': distribution([d['elapsed_ms'] for d in rows]),
                         'encoding': distribution([d['encoding_ms'] for d in rows if 'encoding_ms' in d]),
                         'decoding': distribution([d['decoding_ms'] for d in rows if 'decoding_ms' in d]),
                         'source': dict(Counter(d['source'] for d in rows))}
    return {**sim.report(), 'correctness_errors': errors, 'information_counterfactual_pass': info,
            'events': dict(events), 'rejected_reasons': dict(rejects), 'phases': phases,
            'timings': {k: distribution(v) for k, v in sim.timings.items()},
            'uncovered_model_npcs': [p['id'] for p in sim.people if not p['model_executed']],
            'unplanned_npcs': [p['id'] for p in sim.people if not p['decisions']],
            'goal_status': dict(Counter((p['goal'] or {}).get('status', 'none') for p in sim.people)),
            'live_jobs': len(state['jobs']), 'native_sequence': state['sequence'],
            'declared_limits': ['single_shared_location', 'finite_initial_stock_no_regeneration',
                                'ink_recipe_only', 'no_G1_combat_or_3D', 'performance_threshold_not_set']}
