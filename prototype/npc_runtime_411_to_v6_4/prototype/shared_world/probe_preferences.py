"""Analysis only: same K/candidates, change preferences; never executes world actions."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from decisions import candidates
from inference import LocalModelBackend
from knowledge import observe
from native import NativeWorld


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--endpoint', default='http://127.0.0.1:8187')
    a = p.parse_args()
    world = NativeWorld(8, 7, 1)
    try:
        state = world.state()
        requests = []
        for actor in (0, 1, 2, 4):
            view = observe(state, actor)
            options = candidates(view, {})
            for focus in ('growth', 'wealth', 'learning'):
                prefs = {k: 100 if k == focus else 0 for k in
                         ('growth', 'wealth', 'learning', 'autonomy', 'patience')}
                requests.append((actor, focus, view, options, prefs))
        backend = LocalModelBackend(a.endpoint)
        def choose(row):
            actor, focus, view, options, prefs = row
            result = backend.choose(view, options, prefs, None)
            return {'actor': actor, 'focus': focus, 'selected_strategy': options[result['choice']]['strategy'],
                    **result}
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(choose, requests))
        assert world.state() == state
        result = {'scope': '12 diagnostic requests only; no execution; excluded from500-person world coverage/load counts',
                  'changed_actors': [actor for actor in (0, 1, 2, 4) if len({r['selected_strategy'] for r in rows if r['actor'] == actor}) > 1],
                  'rows': rows}
        a.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({'event': 'preference_probes', 'changed_actors': result['changed_actors']}), flush=True)
    finally:
        world.close()


if __name__ == '__main__':
    main()
