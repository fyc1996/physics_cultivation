"""Run the preregistered open-NPC comparison and preserve raw observable evidence."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from .. import open_autonomy
from ..open_autonomy import LocalPlanner, OpenRuntime, OpenWorld


COHORTS = {'development': (1349, 2087, 3203), 'unseen': (4909, 6547)}
WINDOW, LIMIT = 7200, 48
TERMS = ('to', 'lot', 'quantity', 'price')
EFFECTS = {'LabelRead', 'OpenMessage', 'OpenProposal', 'OpenResponse', 'Traded', 'PracticeEnded', 'ReadingEnded'}


def bargain(terms):
    return tuple(terms.get(key) for key in TERMS)


def choice(action):
    if not action:
        return None
    verb, terms = action['verb'], action['terms']
    if verb == 'propose':
        return verb, bargain(terms)
    if verb == 'wait':
        return verb, ()
    return verb, tuple(sorted(terms.items()))


def metrics(rows):
    counts = Counter(dict.fromkeys(('decisions','planner_errors','world_rejections','waits','label_rechecks',
                                    'stock_overasks','open_duplicates','after_rejection_opportunities',
                                    'after_rejection_switches','decline_opportunities','decline_switches',
                                    'unusable_followups'), 0))
    previous, seen_responses = {}, set()
    for row in rows:
        counts['decisions'] += 1
        counts['planner_errors'] += row.get('status') == 'planner_error'
        receipt = row.get('receipt') or {}
        counts['world_rejections'] += receipt.get('accepted') is False
        action = row.get('action') or {}
        verb, terms = action.get('verb'), action.get('terms', {})
        counts['waits'] += verb == 'wait'
        context = row.get('context', {})
        facts = context.get('decision_facts', {})
        counts['label_rechecks'] += verb == 'read_label' and terms['lot'] in facts.get('verified_labels', ())
        if verb == 'propose':
            stock = facts.get('owned_stock', {}).get(terms['lot'])
            counts['stock_overasks'] += stock is not None and terms['quantity'] > stock
            counts['open_duplicates'] += any(bargain(terms) == bargain(entry) for entry in facts.get('sent_open_proposals', ()))
        before = previous.get(row['actor'])
        if before and (before.get('receipt') or {}).get('accepted') is False:
            counts['after_rejection_opportunities'] += 1
            counts['unusable_followups'] += not action
            counts['after_rejection_switches'] += bool(action) and choice(action) != choice(before.get('action'))
        for response in context.get('direct_inputs', {}).get('recent_responses', ()):
            key = (row['actor'], response['sequence'])
            if response['decision'] != 'decline' or key in seen_responses:
                continue
            seen_responses.add(key)
            declined = next((entry for entry in context['observation']['social']['proposals']
                             if entry['id'] == response['proposal']), None)
            counts['decline_opportunities'] += 1
            counts['unusable_followups'] += not action
            counts['decline_switches'] += bool(action) and declined is not None and not (
                verb == 'propose' and bargain(terms) == bargain(declined))
        previous[row['actor']] = row
    return dict(counts)


def fixture(seed):
    return OpenWorld.fixture(count=4, seed=seed, rooms=2, practice_source=True, notice_delay=300, redistribute=True)


def controller(world, planner, planning, **kwargs):
    return OpenRuntime(world, planner, **({'planning': True} if planning else {}), **kwargs)


def diagnostics(planner, planning):
    results = {}
    for case in ('hidden', 'delivered'):
        control, changed = (controller(fixture(2087), planner, planning, player='actor.3') for _ in range(2))
        if case == 'hidden':
            lot = next(entry for entry in changed.world.state['lots'].values() if entry['owner'] == 'actor.3')
            lot['effective'] = not lot['effective']
        else:
            receipt = changed.submit_player('say', to='actor.0', text='Do you want to talk about any supplies you need?')
            if not receipt['accepted']:
                raise ValueError('diagnostic speech failed')
        before, after = (runtime.run(1, 10)[0] for runtime in (control, changed))
        results[case] = dict(same_input=before['context'] == after['context'],
                             comparable=bool(before.get('action') and after.get('action')),
                             same_choice=choice(before.get('action')) == choice(after.get('action')),
                             before=before, after=after)
    return results


def progress(world):
    state = world.state
    return dict(known_labels=sum(entry['source'] == 'mark_read' for labels in state['information']['labels'].values()
                                 for entry in labels.values()),
                theory_seconds=sum(state['continuation']['theory'].values()),
                cultivation=sum(actor['progress'] for actor in state['actors'].values()),
                settlements=sum(row['status'] == 'accepted' for row in state['open_proposals'].values()))


def run(seed, planner, planning, path, limit=LIMIT):
    world = fixture(seed)
    start = world.state['now']
    initial = progress(world)
    runtime = controller(world, planner, planning)
    rows, cursor = [], len(world.state['events'])
    with path.open('x', encoding='utf-8') as stream:
        for row in runtime.iter_run(limit, WINDOW):
            events = world.state['events']
            row['world_events'] = [entry for entry in events[cursor:] if entry['kind'] in EFFECTS]
            cursor = len(events)
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), file=stream, flush=True)
            if row.get('reason', '').startswith('local model response failed:'):
                raise RuntimeError(row['reason'])
    elapsed = world.state['now'] - start
    final = progress(world)
    return dict(seed=seed, elapsed=elapsed,
                stop='time_window' if elapsed >= WINDOW else 'decision_cap',
                counts=metrics(rows), outcomes={key: final[key] - initial[key] for key in final},
                proposals=dict(Counter(entry['status'] if entry['status'] != 'open' or entry['expires'] > world.state['now']
                                       else 'expired' for entry in world.state['open_proposals'].values())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint', required=True)
    parser.add_argument('--arm', choices=('baseline', 'plan'), required=True)
    parser.add_argument('--cohort', choices=(*COHORTS, 'diagnostic'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--decisions', type=int, choices=range(1, LIMIT + 1), default=LIMIT, metavar='1..48')
    parser.add_argument('--seeds', nargs='+', type=int)
    args = parser.parse_args()
    registered = COHORTS.get(args.cohort, ())
    if args.seeds and (len(set(args.seeds)) != len(args.seeds) or not set(args.seeds) <= set(registered)):
        parser.error('use distinct preregistered seeds for this cohort')
    args.output.mkdir(parents=True, exist_ok=False)
    sources = ('open_autonomy.py', 'open_decision_memory.py', 'open_social.py', 'open_plan.py')
    directory = Path(open_autonomy.__file__).parent
    settings = dict(arm=args.arm, cohort=args.cohort, seeds=args.seeds or registered, window=WINDOW,
                    decision_cap=args.decisions,
                    signatures={name: sha256((directory / name).read_bytes()).hexdigest()
                                for name in sources if (directory / name).is_file()})
    (args.output / 'settings.json').write_text(json.dumps(settings, indent=2), encoding='utf-8')
    planner = LocalPlanner(args.endpoint)
    planning = args.arm == 'plan'
    if args.cohort == 'diagnostic':
        results = diagnostics(planner, planning)
        (args.output / 'diagnostic.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({key: {field: row[field] for field in ('same_input', 'same_choice', 'comparable')}
                          for key, row in results.items()}), flush=True)
    else:
        with (args.output / 'summary.jsonl').open('x', encoding='utf-8') as stream:
            for seed in args.seeds or registered:
                print(f'{args.arm}/{args.cohort}: seed {seed}', flush=True)
                row = run(seed, planner, planning, args.output / f'{seed}.jsonl', args.decisions)
                print(json.dumps(row), file=stream, flush=True)
                print(json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
