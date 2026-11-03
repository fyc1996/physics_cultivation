"""Bounded16/32-person domain exercise and real OS recovery; no NN claims."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys

from prototype.shared_world.g1_execution import World, FOCUS, GUARD

ROOT = Path('prototype/npc_policy/runs/d1-g1-domain-v2')
FILES = ['prototype/shared_world/g1_execution.py', 'prototype/shared_world/g1_rules.py',
         'prototype/shared_world/tools/validate_g1.py']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def sources():
    return {p: sha(p) for p in FILES}


def preference_policy(view, preferences, plan):
    """Receives personal K only. Explicit rule comparator, not a neural policy."""
    if not view['self']['alive']:
        plan['status'] = 'dead'
        return None
    if view['attempt']:
        plan['status'] = view['attempt']['phase']
        return None
    if view['backlash_present']:
        plan['status'] = 'recover_then_reaccumulate'
        return ('recover', {}) if plan.get('last_verb') != 'recover' else None
    if view['self']['progress'] < 10000:
        plan['status'] = 'ordinary_reaccumulation_not_yet_bound'
        return None
    if view['self']['stage'] != 'realm.qi.layer_13':
        plan['status'] = 'stable_foundation'
        return None
    if view['at'] < plan.get('retry_at', 0):
        return None
    if view['rooms']['occupied'] >= view['rooms']['capacity']:
        plan['status'] = 'waiting_for_observed_room'
        return None
    selected = FOCUS if preferences['risk_preparation'] >= 66 else GUARD if preferences['risk_preparation'] >= 33 else None
    lots = [v for v in view['inventory'] if v['item'] == selected and v['quantity'] > 0]
    plan['status'] = 'prepare_and_attempt'
    return 'start', ({'assistance': lots[0]['id']} if lots else {})


def worker(count, mode):
    path = ROOT/str(count)/mode
    if path.exists():
        raise ValueError('preserve original exercise: '+str(path))
    path.mkdir(parents=True)
    protocol = json.loads((ROOT/'protocol.json').read_text(encoding='utf-8'))
    assert sources() == protocol['runtime_sources']
    seed = 47000+count
    world_id = f'g1-domain-{count}-{seed}'
    prefs_rng = random.Random(seed)
    preferences = {f'actor.{i}': dict(risk_preparation=prefs_rng.randrange(101)) for i in range(count)}
    plans = {actor: dict(goal='attempt_G1_with_real_costs', status='unstarted') for actor in preferences}
    w = World.fixture(count, seed, max(2, count//8), world_id)
    for p in w.state['actors'].values():
        p['control'] = prefs_rng.choice((40, 60, 80))
    w.validate()
    initial = w.dump()
    first_day, limit, counter = 0, (60 if mode == 'cut' else 240), 0
    prefix = []
    if mode == 'resumed':
        checkpoint = json.loads((ROOT/str(count)/'cut/checkpoint.json').read_text(encoding='utf-8'))
        w.restore(checkpoint['world'])
        first_day, counter = checkpoint['day'], checkpoint['command_counter']
        preferences, plans = checkpoint['preferences'], checkpoint['plans']
        with gzip.open(ROOT/str(count)/'cut/trace.jsonl.gz', 'rt', encoding='utf-8') as f:
            prefix = [json.loads(line) for line in f]
    dump(path/'initial.json', json.loads(initial))
    with gzip.open(path/'trace.jsonl.gz', 'wt', encoding='utf-8') as trace:
        def emit(value):
            trace.write(json.dumps(value, ensure_ascii=False, separators=(',', ':'))+'\n')
        for row in prefix:
            emit(row)
        def command(actor, verb, terms, source):
            nonlocal counter
            cid = f'g1-command.{counter}'
            counter += 1
            receipt = w.command(cid, actor, verb, **terms)
            emit(dict(op='command', cid=cid, actor=actor, verb=verb, terms=terms,
                      source=source, receipt=receipt, at=w.state['now']))
            return receipt
        if mode != 'resumed':
            # Explicit protocol transactions exercise both authorizations. They
            # are not preference-policy/model decisions or training examples.
            actors = list(preferences)
            prefs_rng.shuffle(actors)
            for seller, buyer in zip(actors[::2], actors[1::2]):
                lot = next(v['id'] for v in w.state['lots'].values() if v['owner'] == seller and v['item'] == FOCUS)
                posted = command(seller, 'sell', dict(lot=lot, quantity=1, price=7), 'SCRIPTED_DOMAIN_SETUP')
                assert posted['accepted']
                assert command(buyer, 'accept', dict(offer=posted['reference']), 'SCRIPTED_DOMAIN_SETUP')['accepted']
        for day in range(first_day, limit):
            order = sorted(preferences, key=lambda actor: hashlib.sha256(f'{seed}/schedule/{day}/{actor}'.encode()).digest())
            for actor in order:
                view = w.observe(actor)
                emit(dict(op='observe', actor=actor, view=view))
                choice = preference_policy(view, preferences[actor], plans[actor])
                if choice:
                    verb, terms = choice
                    receipt = command(actor, verb, terms, 'RULE_DOMAIN_BASELINE')
                    plans[actor]['last_verb'] = verb if receipt['accepted'] else None
                    plans[actor]['last_receipt'] = receipt
                    plans[actor]['retry_at'] = view['at']+(1 if receipt['accepted'] else 7)*w.rules.day
            w.advance(w.rules.day)
            emit(dict(op='advance', seconds=w.rules.day))
    dump(path/'checkpoint.json', dict(world=w.dump(), day=limit, command_counter=counter,
                                     preferences=preferences, plans=plans))
    dump(path/'final.json', w.state)
    replay = World(json.loads(initial))
    rows = 0
    with gzip.open(path/'trace.jsonl.gz', 'rt', encoding='utf-8') as f:
        for line in f:
            row = json.loads(line)
            if row['op'] == 'command':
                assert replay.command(row['cid'], row['actor'], row['verb'], **row['terms']) == row['receipt']
            elif row['op'] == 'observe':
                assert replay.observe(row['actor']) == row['view']
                assert not {'probability', 'draw', 'seed', 'meridians'} & set(row['view']['self'])
            else:
                replay.advance(row['seconds'])
            rows += 1
    assert replay.dump() == w.dump()
    kinds = Counter(e['kind'] for e in w.state['events'])
    outcomes = Counter(a['outcome'] or a['phase'] for a in w.state['attempts'].values())
    summary = dict(status='PASS', people=count, mode=mode, days=limit,
        independent_world=True, runtime_sources=sources(), full_trace_replay=True,
        command_rows=counter, historical_command_prefix=len([r for r in prefix if r['op'] == 'command']),
        events=dict(kinds), outcomes=dict(outcomes), draws=w.state['draw_cursor'], consumed=w.state['consumed'],
        final_sha256=sha(path/'final.json'), trace_sha256=sha(path/'trace.jsonl.gz'),
        rule_domain_only=True, actual_model_G1_choices=0, new_training=0,
        snapshot_and_all_personal_knowledge_equal=True, trace_rows=rows)
    dump(path/'verification.json', summary)
    print(json.dumps({k: summary[k] for k in ('status', 'people', 'mode', 'outcomes', 'draws')}), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--count', type=int)
    p.add_argument('--mode', choices=('full', 'cut', 'resumed'))
    args = p.parse_args()
    if args.count:
        worker(args.count, args.mode)
        return
    if (ROOT/'protocol.json').exists():
        raise ValueError('preserve frozen protocol')
    dump(ROOT/'protocol.json', dict(schema='g1-domain-exercise/0.1', runtime_sources=sources(),
        populations=[16, 32], seed_rule='47000+population', days=240, cut_day=60,
        provenance='adoptedG1, explicit qualified finite T0, no new named world/story',
        controller='RULE_DOMAIN_BASELINE using personal K; SCRIPTED_DOMAIN_SETUP sale/accept separately marked',
        intended='domain causality only; not native500 integration/NN-G1/training/whole annual acceptance'))
    results = []
    for count in (16, 32):
        for mode in ('full', 'cut', 'resumed'):
            log = ROOT/f'{count}-{mode}.log'
            with log.open('w', encoding='utf-8') as out:
                result = subprocess.run([sys.executable, '-X', 'utf8', '-m',
                    'prototype.shared_world.tools.validate_g1', '--count', str(count), '--mode', mode],
                    stdout=out, stderr=subprocess.STDOUT, timeout=600)
            if result.returncode:
                raise RuntimeError(str(log))
            results.append(json.loads((ROOT/str(count)/mode/'verification.json').read_text(encoding='utf-8')))
        full = json.loads((ROOT/str(count)/'full/checkpoint.json').read_text(encoding='utf-8'))
        resumed = json.loads((ROOT/str(count)/'resumed/checkpoint.json').read_text(encoding='utf-8'))
        assert full == resumed, f'{count} recovery differs'
    dump(ROOT/'verification.json', dict(status='PASS', segments=results, real_os_processes=6,
        independent_logical_worlds=2, recovery_paths_are_not_independent_worlds=True,
        full_equals_resumed_including_personal_K_goals_plans=True, actual_model_G1_choices=0,
        native500_G1_integrated=False, new_training=0))
    print('PASS:16/32 shared causal exercise, six OS processes, exact recovery; zero modelG1 claims', flush=True)


if __name__ == '__main__':
    main()
