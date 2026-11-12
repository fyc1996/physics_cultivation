"""Queue retry episodes for review; reviewed holdouts never become training examples."""

import argparse
import json
from collections import Counter
from pathlib import Path

from .bundle_open_replanning import read_jsonl
from .measure_open_retry import NEW, OLD, write


MIN_WORLDS = 2
MIN_EPISODES = 2


def distinct_verified_alternatives(entry):
    choices = set()
    for route in entry.get('alternatives', []):
        action = route.get('action')
        if (isinstance(action, dict) and action.get('verb') and isinstance(action.get('terms'), dict)
                and route.get('evidence') and route.get('result_ref')
                and route.get('advances_goal') is True):
            terms = {key: value for key, value in action['terms'].items() if not
                     (action['verb'] == 'propose' and key == 'ttl')}
            choices.add(json.dumps([action['verb'], terms], sort_keys=True))
    return len(choices)


def evaluate(entries):
    counts, seen = Counter(), set()
    for entry in entries:
        seed = entry.get('seed')
        key = (seed, entry.get('episode'))
        if (seed in NEW and entry.get('outcome') == 'miss' and key not in seen
                and all(entry.get(field) for field in ('episode', 'actor', 'reviewer', 'own_goal', 'visible_evidence',
                                                       'actual_result'))
                and distinct_verified_alternatives(entry) >= 2):
            seen.add(key)
            counts[seed] += 1
    return dict(misses=dict(counts), required_worlds=MIN_WORLDS, required_episodes_per_world=MIN_EPISODES,
                eligible_for_targeted_data=sum(count >= MIN_EPISODES for count in counts.values()) >= MIN_WORLDS,
                training_started=False)


def review_packets(root):
    packets = []
    for seed in OLD + NEW:
        trace = root / str(seed) / 'guard' / 'trace.jsonl'
        if not (trace.parent / 'summary.json').is_file():
            continue
        seen = set()
        for line, row in enumerate(read_jsonl(trace), 1):
            verb = row.get('action', {}).get('verb')
            if verb != 'wait' and row.get('receipt', {}).get('accepted') is not False and row.get('status') != 'deferred':
                continue
            key = (row['actor'], row.get('goal'), verb, row.get('feedback', {}).get('reason'))
            if key in seen:
                continue
            seen.add(key)
            packets.append(dict(seed=seed, split='evaluation_only' if seed in NEW else 'development_review',
                                actor=row['actor'], at=row['at'], own_goal=row.get('goal'),
                                source=str(trace.relative_to(root)), decision_line=line,
                                prior_input=row['context'], action=row.get('action'),
                                feedback=row.get('feedback'), receipt=row.get('receipt'),
                                status='unreviewed', alternatives=[]))
    return packets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--adjudications', type=Path)
    args = parser.parse_args()
    packets = review_packets(args.root)
    entries = read_jsonl(args.adjudications) if args.adjudications else []
    report = dict(evaluate(entries), review_candidates=len(packets))
    write(args.root / 'training-review-queue.json', packets)
    write(args.root / 'training-gate.json', report)
    print(json.dumps(report))


if __name__ == '__main__':
    main()
