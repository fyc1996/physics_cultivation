"""Label observed decision work, without skipping choices or estimating outcomes."""

from collections import Counter

from .open_work import WORK_EVENTS


def identity(action):
    if not action:
        return None
    terms = action.get('terms', {})
    return action['verb'], tuple(sorted((key, value) for key, value in terms.items()
                                       if not (action['verb'] == 'propose' and key == 'ttl')))


def workload(rows):
    previous, counts, costs = {}, Counter(), Counter()
    for row in rows:
        if row.get('source') == 'player' or 'model_ms' not in row:
            continue
        actor, action = row['actor'], row.get('action')
        signature = identity(action)
        if row.get('stimuli'):
            reason = 'new_input'
        elif any(event['actor'] == actor and event['at'] <= row['at'] and event['kind'] in WORK_EVENTS
                 and event['kind'].endswith('Ended') for event in row.get('world_events', [])):
            reason = 'work_ended'
        elif signature is not None and previous.get(actor) == signature:
            reason = 'repeated_choice'
        else:
            reason = 'other'
        counts[reason] += 1
        costs[reason] += row['model_ms']
        previous[actor] = signature
    return dict(counts=dict(counts), model_ms={key: round(value, 1) for key, value in costs.items()})
