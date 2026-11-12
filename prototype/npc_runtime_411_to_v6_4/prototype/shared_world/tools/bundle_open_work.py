"""Build paired replays with common cutoffs, keeping terminal world events separate."""

import argparse
import json
from pathlib import Path

from ..open_social import SOCIAL_EVENTS
from .bundle_open_replanning import read_jsonl, trim
from .measure_open_work import COHORTS


def frames(rows, tail):
    seen = set()
    output = []
    for row in rows:
        frame = trim(row)
        observation = row.get('context', {}).get('observation', {})
        frame['context']['observation']['ongoing'] = observation.get('ongoing', [])
        for key in ('work_before', 'work_after', 'stimuli'):
            if key in row:
                frame[key] = row[key]
        if 'stimuli' not in frame:
            received = [event for event in observation.get('social', {}).get('events', [])
                        if event['kind'] in SOCIAL_EVENTS and event['other'] == row['actor'] and event['sequence'] not in seen]
            seen.update(event['sequence'] for event in received)
            frame['stimuli'] = received
        output.append(frame)
    for event in tail:
        if event.get('actor'):
            output.append(dict(actor=event['actor'], at=event['at'], status='world_event', world_events=[event]))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    pairs = {}
    for cohort, seeds in COHORTS.items():
        for seed in seeds:
            directory = args.root / str(seed)
            if not (directory / 'summary.jsonl').is_file():
                continue
            values = {row['arm']: row for row in read_jsonl(directory / 'summary.jsonl')}
            if set(values) != {'baseline', 'continuity'}:
                continue
            common = max((int(key) for key in values['baseline']['checkpoints'].keys() &
                          values['continuity']['checkpoints'].keys()), default=None)
            pair = dict(seed=seed, cohort=cohort, study='work')
            for arm, slot in (('baseline', 'baseline'), ('continuity', 'plan')):
                summary = values[arm]
                rows = read_jsonl(directory / f'{arm}.jsonl')
                if len(rows) != summary['counts']['decisions'] or summary['seed'] != seed or summary['cohort'] != cohort:
                    raise ValueError(f'{seed}/{arm}: record metadata does not match')
                summary['common_at'] = common
                summary['common'] = summary['checkpoints'].get(str(common))
                summary['busy_rechecks'] = len(summary['busy_inputs'])
                pair[slot] = dict(summary=summary, rows=frames(rows, summary['tail']))
            pairs[f'work-{seed}'] = pair
    args.output.write_text('const OBS_WORK_RUNS = ' + json.dumps(pairs, separators=(',', ':')) + ';\n', encoding='utf-8')
    print(f'Bundled {len(pairs)} real work pairs')


if __name__ == '__main__':
    main()
