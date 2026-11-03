"""Post-run evaluation/replay; recorded choices are not new autonomous decisions."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from native import NativeWorld, ROOT
from inference import parse_choice
from validation import check_world


def inspect(folder, replay=True, allow_native_revision=False):
    def read(name):
        return json.loads((folder / name).read_text(encoding='utf-8'))
    report, initial, final, people = (read(n) for n in
                                     ('report.json', 'initial.debug.json', 'final.debug.json', 'people.json'))
    rows = [json.loads(line) for line in (folder / 'execution.jsonl').read_text(encoding='utf-8').splitlines()]
    decisions = [json.loads(line) for line in (folder / 'decisions.jsonl').read_text(encoding='utf-8').splitlines()]
    model_actors, response_models = set(), set()
    for d in decisions:
        if d['source'] == 'MODEL_NEW':
            assert parse_choice(d['response']['content'], d['candidate_count']) == d['choice']
            body = d['request']['prompt'].split('<|im_start|>user\n', 1)[1].split('<|im_end|>', 1)[0]
            encoded = json.loads(body)
            identity = encoded.get('you', (encoded.get('self') or {}).get('entity_id'))
            assert identity == f'npc-{d["actor"]}' and encoded['K_version'] == d['K_version']
            model_actors.add(d['actor'])
            response_models.add(str(d['response'].get('model')))
    actions = defaultdict(list)
    for row in rows:
        actions[row['actor']].append(row)
    per_person = []
    for p, before, after in zip(people, initial['actors'], final['actors']):
        own = actions[p['id']]
        verbs = Counter(r['step']['verb'] for r in own if r['receipt']['accepted'])
        run = longest = 0
        for r in own:
            run = 0 if r['receipt']['accepted'] else run + 1
            longest = max(longest, run)
        per_person.append({'actor': p['id'], 'accepted': dict(verbs),
                           'rejected': sum(not r['receipt']['accepted'] for r in own),
                           'longest_rejection_run': longest,
                           'growth_progress_delta': after['progress'] - before['progress'],
                           'money_delta': after['money'] - before['money'],
                           'inventory_delta': [a-b for a,b in zip(after['inventory'], before['inventory'])],
                           'new_recipe': after['knows_ink'] and not before['knows_ink'],
                           'goal_status': (p['goal'] or {}).get('status'), 'model_executed': p['model_executed']})
    result = {'scope': 'post-run W evaluation and recorded-command replay, not extra autonomous/model coverage',
              'correctness_errors': check_world(final), 'per_person': per_person,
              'valid_model_decision_actor_count': len(model_actors),
              'accepted_model_step_actor_count': sum(p['model_executed'] for p in people),
              'response_models': sorted(response_models),
              'no_accepted_execution': [p['actor'] for p in per_person if not p['accepted']],
              'only_wait_or_continue': [p['actor'] for p in per_person if p['accepted'] and set(p['accepted']) <= {'wait','continue'}],
              'actual_growth_count': sum(p['growth_progress_delta'] > 0 for p in per_person),
              'new_recipe_count': sum(p['new_recipe'] for p in per_person),
              'completed_goals': sum(g['status'] == 'completed' for p in people for g in p['goals_history'] + ([p['goal']] if p['goal'] else [])),
              'replay_match': None}
    if replay:
        config = report['configuration']
        expected = next((v for k,v in report.get('source_hashes_at_start', {}).items()
                         if k.replace('\\', '/') == 'build/shared_world.dll'), None)
        actual_native = hashlib.sha256((ROOT / 'build/shared_world.dll').read_bytes()).hexdigest()
        result['replay_native_sha256'] = actual_native
        result['recorded_native_sha256'] = expected
        result['native_revision_changed'] = expected is not None and expected != actual_native
        if expected and actual_native != expected and not allow_native_revision:
            raise ValueError('native binary changed; do not replay a different executable')
        world = NativeWorld(config['count'], config['seed'], config['scarcity'])
        try:
            assert world.state() == initial, 'initial fixture mismatch'
            cursors = Counter()
            current_time = initial['now']
            for r in rows:
                person = people[r['actor']]
                history = person['history'][cursors[r['actor']]]
                cursors[r['actor']] += 1
                if r['at'] != current_time:
                    world.advance(r['at'] - current_time)
                    current_time = r['at']
                receipt = world.command(history['command'], r['actor'], **r['step'])
                assert receipt == r['receipt'], f'receipt mismatch {history["command"]}'
            world.advance(final['now'] - current_time)
            assert world.state() == final, 'final world mismatch'
            assert world.dump() == read('world.save.json')['native'], 'full native snapshot mismatch'
            result['replay_match'] = True
        finally:
            world.close()
    name = 'audit_patched.json' if allow_native_revision else 'audit.json'
    (folder / name).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return {k: v for k, v in result.items() if k != 'per_person'}


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('folder', type=Path)
    p.add_argument('--no-replay', action='store_true')
    p.add_argument('--allow-native-revision', action='store_true')
    a = p.parse_args()
    print(json.dumps(inspect(a.folder, not a.no_replay, a.allow_native_revision), ensure_ascii=False))
