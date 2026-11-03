"""No-player rule curriculum, native preparation operators, one shared World."""
import argparse
from collections import Counter
import gzip
import faulthandler
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
import time

from prototype.shared_world.g1_preparation import World
from prototype.shared_world.g1_execution import MEDIUM, FOCUS, GUARD
from prototype.shared_world.metrics import Sampler

ROOT = Path('prototype/npc_policy/runs/d2-g1-preparation-v1')
WORLD_DAYS = 240
CUT_DAY = 60
CONTROLLER_SOURCE = 'RULE_PREPARATION_BASELINE'
FILES = ['prototype/shared_world/'+p for p in ('g1_rules.py', 'g1_execution.py', 'g1_preparation.py',
    'preparation_rules.py', 'native_growth.py', 'tools/validate_preparation.py', 'cpp/growth_math.cpp',
    'build_g1math/growth_math.dll', 'build_g1math/manifest.json')]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def sources():
    return {p: sha(p) for p in FILES}


def choose(view, pref, plan, day):
    """All route/target choices use K; executor W is not an argument."""
    now, me, prep = view['at'], view['self'], view['preparation']
    later = now+7*day
    if not me['alive']:
        return None, now+400*day, 'dead'
    if prep['ongoing']:
        return None, prep['ongoing']['due'], 'doing_'+prep['ongoing']['verb']
    if prep['recovery_active']:
        return None, later, 'recovering'
    if view['attempt']:
        return None, view['attempt']['due'] or later, view['attempt']['phase']
    if view['backlash_present']:
        return ('recover', {}), later, 'repair_before_retry'
    if me['stage'] == 'realm.foundation.early':
        return None, now+400*day, 'stable_foundation'
    inventory = view['inventory']
    medium = sum(x['quantity'] for x in inventory if x['item'] == MEDIUM)
    if medium >= 8 and not plan.get('posted'):
        lot = next(x for x in inventory if x['item'] == MEDIUM and x['quantity'] >= 8)
        plan['posted'] = True
        return ('sell', dict(lot=lot['id'], quantity=4, price=4)), now+1, 'offer_surplus_for_other_person'
    if me['progress'] < 10000:
        return ('cultivate', dict(seconds=360*day)), now+1, 'reaccumulate_real_progress'
    if me['mana'] < (me['mana_capacity']*4+4)//5:
        return ('breathe', dict(seconds=100*3600)), now+1, 'restore_real_mana'
    if pref['preparation'] > 80 and not plan.get('trained') and me['control'] < 80:
        if prep['calibration_occupied'] < prep['calibration_capacity']:
            plan['trained'] = True
            return ('train_control', dict(seconds=24*3600)), now+1, 'improve_control_with_assessment'
    if medium < 4:
        offers = [o for o in view['offers'] if o['status'] == 'open' and o['maker'] != me['id']
                  and o['item'] == MEDIUM and o['quantity'] >= 4 and o['price'] <= me['money']]
        if offers:
            target = min(offers, key=lambda o: (o['price'], o['quantity']))
            return ('accept', dict(offer=target['id'])), now+1, 'buy_actual_preparation_material'
        return None, now+30*day, 'no_known_material_offer'
    if view['rooms']['occupied'] >= view['rooms']['capacity']:
        return None, later, 'wait_for_actual_room'
    wanted = FOCUS if pref['preparation'] >= 66 else GUARD if pref['preparation'] >= 33 else None
    choices = [x for x in inventory if x['item'] == wanted and x['quantity'] > 0]
    return ('start', {'assistance': choices[0]['id']} if choices else {}), now+1, 'attempt_known_G1_route'


def make_world(count):
    seed = 48000+count
    w = World.fixture(count, seed, max(2, count//8), f'prepared-world-{count}-{seed}')
    actors = sorted(w.state['actors'])
    rng_stock = random.Random(seed+101)
    shuffled = list(actors)
    rng_stock.shuffle(shuffled)
    owners = set(shuffled[:count//2])
    rng_person = random.Random(seed+202)
    rng_pref = random.Random(seed+303)
    preferences = {}
    for actor in actors:
        p = w.state['actors'][actor]
        p['control'] = rng_person.choice((40, 60, 80))
        p['progress'] = rng_person.choice((9990, 10000))
        p['mana'] = rng_person.choice((9, 46))
        preferences[actor] = dict(preparation=rng_pref.randrange(101))
        lot = next(x for x in w.state['lots'].values() if x['owner'] == actor and x['item'] == MEDIUM)
        lot['quantity'] = 8 if actor in owners else 0
    # Total declared initial medium stays4N. No minting at a later date.
    w.validate()
    return w, preferences


def worker(count, mode, timed_stacks=False):
    faulthandler.enable()
    if timed_stacks:
        faulthandler.dump_traceback_later(30, repeat=True)
    path = ROOT/str(count)/mode
    if path.exists():
        raise ValueError('preserve completed segment')
    path.mkdir(parents=True)
    protocol = json.loads((ROOT/'protocol.json').read_text(encoding='utf-8'))
    assert sources() == protocol['runtime_sources']
    sampler = Sampler()
    sampler.start()
    started = time.perf_counter()
    w, prefs = make_world(count)
    initial = w.dump()
    plans = {actor: dict(goal='prepare_G1_and_respond_to_actual_feedback', status='unstarted') for actor in prefs}
    reviews = dict.fromkeys(prefs, w.state['now'])
    counter = 0
    t0 = w.state['now']
    end = t0+(CUT_DAY if mode == 'cut' else WORLD_DAYS)*w.rules.day
    prefix = []
    if mode == 'resumed':
        old = json.loads((ROOT/str(count)/'cut/checkpoint.json').read_text(encoding='utf-8'))
        w.restore(old['world'])
        prefs, plans, reviews, counter = old['preferences'], old['plans'], old['reviews'], old['counter']
        with gzip.open(ROOT/str(count)/'cut/trace.jsonl.gz', 'rt', encoding='utf-8') as f:
            prefix = [json.loads(line) for line in f]
    dump(path/'initial.json', json.loads(initial))
    historical = counter
    with gzip.open(path/'trace.jsonl.gz', 'wt', encoding='utf-8') as trace:
        def emit(row):
            trace.write(json.dumps(row, ensure_ascii=False, separators=(',', ':'))+'\n')
        for row in prefix:
            emit(row)
        while w.state['now'] < end:
            if time.perf_counter()-started > 1200:
                raise TimeoutError('bounded preparation exercise exceeded wall budget')
            now = w.state['now']
            ready = [actor for actor in reviews if reviews[actor] <= now]
            ready.sort(key=lambda actor: hashlib.sha256(f'{w.state["seed"]}/{now}/{actor}'.encode()).digest())
            for actor in ready:
                view = w.observe(actor)
                emit(dict(op='observe', actor=actor, view=view))
                decision, review, status = choose(view, prefs[actor], plans[actor], w.rules.day)
                plans[actor]['status'] = status
                if decision:
                    verb, terms = decision
                    cid = 'prepared-command.'+str(counter)
                    counter += 1
                    result = w.command(cid, actor, verb, **terms)
                    plans[actor]['last_receipt'] = result
                    if not result['accepted']:
                        review = now+(30 if result['reason'] == 'missing_qualified_inputs' else 7)*w.rules.day
                    emit(dict(op='command', source=CONTROLLER_SOURCE, cid=cid,
                        actor=actor, verb=verb, terms=terms, receipt=result,
                        preferences=prefs[actor], goal=plans[actor]['goal']))
                    if counter % 32 == 0:
                        trace.flush()
                        print(json.dumps(dict(progress_commands=counter, population=count,
                            world_day=(now-t0)//w.rules.day, wall_seconds=time.perf_counter()-started)), flush=True)
                reviews[actor] = review
            next_at = min(end, min(reviews.values()))
            if next_at <= w.state['now']:
                raise ValueError('review scheduling did not progress')
            seconds = next_at-w.state['now']
            w.advance(seconds)
            emit(dict(op='advance', seconds=seconds))
    dump(path/'checkpoint.json', dict(world=w.dump(), preferences=prefs, plans=plans, reviews=reviews, counter=counter))
    dump(path/'final.json', w.state)
    faulthandler.cancel_dump_traceback_later()
    dump(path/'memory.json', sampler.stop())
    generation_seconds = time.perf_counter()-started
    # Independent full trace replay, including frozen K and actual native results.
    replay = World(json.loads(initial), w.native)
    rows = 0
    commands = Counter()
    reasons = Counter()
    with gzip.open(path/'trace.jsonl.gz', 'rt', encoding='utf-8') as f:
        for line in f:
            row = json.loads(line)
            if row['op'] == 'observe':
                assert replay.observe(row['actor']) == row['view']
            elif row['op'] == 'command':
                result = replay.command(row['cid'], row['actor'], row['verb'], **row['terms'])
                assert result == row['receipt']
                commands[row['verb']] += 1
                if not result['accepted']:
                    reasons[result['reason']] += 1
            else:
                replay.advance(row['seconds'])
            rows += 1
    assert replay.dump() == w.dump()
    w.validate()
    events = Counter(e['kind'] for e in w.state['events'])
    outcomes = Counter(a['outcome'] or a['phase'] for a in w.state['attempts'].values())
    summary = dict(status='PASS', population=count, mode=mode, days=(w.state['now']-t0)//w.rules.day,
        historical_commands=historical, new_commands=counter-historical, command_types=dict(commands),
        failure_reasons=dict(reasons), events=dict(events), outcomes=dict(outcomes),
        generation_wall_seconds=generation_seconds, full_replay_wall_seconds=time.perf_counter()-started-generation_seconds,
        trace_rows=rows, final_sha256=sha(path/'final.json'), trace_sha256=sha(path/'trace.jsonl.gz'),
        full_trace_replay=True, runtime_sources=sources(), actual_G1_network_choices=0,
        rule_curriculum=True, native_arithmetic=True, full_native_state=False, new_training=0)
    dump(path/'verification.json', summary)
    faulthandler.cancel_dump_traceback_later()
    print(json.dumps({k: summary[k] for k in ('status', 'population', 'mode', 'new_commands', 'outcomes', 'generation_wall_seconds')}), flush=True)


def main():
    global ROOT
    p = argparse.ArgumentParser()
    p.add_argument('--count', type=int)
    p.add_argument('--mode', choices=('full', 'cut', 'resumed'))
    p.add_argument('--root', default=str(ROOT))
    p.add_argument('--profile', choices=('prepare', 'supply'), default='prepare')
    p.add_argument('--timed-stacks', action='store_true', help='explicit diagnostic only; off for formal runs')
    args = p.parse_args()
    if args.profile == 'supply':
        from .validate_supply import configure
        configure(sys.modules[__name__])
    ROOT = Path(args.root)
    if args.count:
        worker(args.count, args.mode, args.timed_stacks)
        return
    if (ROOT/'protocol.json').exists():
        raise ValueError('preserve original frozen run')
    dump(ROOT/'protocol.json', dict(schema='g1-preparation-curriculum/0.1', runtime_sources=sources(),
        populations=[16, 32, 500], world_days=WORLD_DAYS, cut_day=CUT_DAY, seed_rule='profile-defined/pinned-source',
        preferences='independent domain streams for resources/person/prefs; legal declared T0',
        source=CONTROLLER_SOURCE+', not labels/human gold or neural policy',
        wall_budget_per_process_seconds=1200, model_G1_choices=0, new_training=0))
    for p in FILES:
        target = ROOT/'source_snapshot'/p
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(Path(p).read_bytes())
    segments = []
    for count in (16, 32, 500):
        for mode in ('full', 'cut', 'resumed'):
            with (ROOT/f'{count}-{mode}.log').open('w', encoding='utf-8') as out:
                result = subprocess.run([sys.executable, '-X', 'utf8', '-m',
                    'prototype.shared_world.tools.validate_preparation', '--count', str(count), '--mode', mode,
                    '--root', str(ROOT), '--profile', args.profile,
                    *(['--timed-stacks'] if args.timed_stacks else [])],
                    stdout=out, stderr=subprocess.STDOUT, timeout=2700)
            if result.returncode:
                raise RuntimeError(f'{count}/{mode}: inspect original log')
            segments.append(json.loads((ROOT/str(count)/mode/'verification.json').read_text(encoding='utf-8')))
        full = json.loads((ROOT/str(count)/'full/checkpoint.json').read_text(encoding='utf-8'))
        resumed = json.loads((ROOT/str(count)/'resumed/checkpoint.json').read_text(encoding='utf-8'))
        assert full == resumed, f'{count} recovery differs'
        print('PASS shared world and exact recovery', count, flush=True)
    dump(ROOT/'verification.json', dict(status='PASS', segments=segments,
        actual_OS_processes=9, independent_logical_worlds=3, same_500_world=True,
        goals_plans_K_scheduling_and_native_remainders_recovered=True,
        actual_G1_network_choices=0, full_native_state=False, new_gpu_training=0,
        annual_acceptance=False, whole_D_complete=False))


if __name__ == '__main__':
    main()
