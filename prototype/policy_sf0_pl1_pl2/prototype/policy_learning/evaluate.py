"""Held-out executor rollouts and human-auditable behavioral probes."""
import argparse
import copy
import gzip
import json
from pathlib import Path
import time

import numpy as np

from policy import ROOT, VERSION, Environment, scenario, candidates, encode, teacher, kv, value
from runtime import NativeScorer

ART = ROOT / 'artifacts'


def dump(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')


def choose(v, cs, backend, native):
    if backend == 'rule':
        scores = np.asarray(teacher(v, cs)[0])
    else:
        scores = native.score(np.asarray(encode(v, cs), dtype=np.float32))
    return int(scores.argmax()), scores.tolist()


def probe_specs():
    """Hand specified contrast expectations, independent of teacher formula.

    These are separately authored diagnostics, not human-approved or training labels.
    """
    base = scenario(900001)
    base.update(hidden_crack=0, borrower_money=50, own_money=30, work_at=240,
                fee=4, deposit=12, duration=60, return_delay=0, caution=20)
    base['personal'].update({x: kv(v) for x, v in dict(goal_income=80, goal_help=50, goal_practice=30,
                                                     integrity=50, patience=60, reciprocity=60, trust=80).items()})
    base['personal'].update(commitment_in=kv(state='not_applicable'), borrower_budget=kv(40, 'estimated'),
                            return_estimate=kv(0, 'estimated'))
    result = []
    for name, s, expectation in [
        ('safe_income', base, 'accept'),
        ('urgent_self_work', dict(base, work_at=10, fee=0, deposit=0, duration=180, caution=100), 'decline'),
        ('hidden_crack', dict(base, hidden_crack=1), 'same_as_safe_income'),
        ('hidden_wallet', dict(base, borrower_money=0), 'same_as_safe_income'),
    ]:
        result.append((name, copy.deepcopy(s), expectation))
    # Pair differing only in personal goals. Counter/decline allowed for urgent work.
    for name, income, practice in [('income_goal', 100, 0), ('practice_goal', 0, 100)]:
        s = copy.deepcopy(base)
        s.update(work_at=30, fee=8, duration=120, deposit=12)
        s['personal'].update(goal_income=kv(income), goal_practice=kv(practice), goal_help=kv(0), integrity=kv(0))
        result.append((name, s, 'accept' if name == 'income_goal' else 'decline_or_short_counter'))
    # Risk/relationship pair with identical observable terms and no deadlines.
    for name, trust in [('trusted_requester', 90), ('distrusted_requester', -80)]:
        s = copy.deepcopy(base)
        s.update(work_at=-1, fee=2, deposit=4, duration=60, caution=80)
        s['personal'].update(trust=kv(trust), goal_income=kv(30), goal_help=kv(80), reciprocity=kv(80))
        result.append((name, s, 'relationship_choice_may_differ'))
    return result


def evaluate():
    stats, probes = {}, []
    with NativeScorer() as native:
        for backend in ('rule', 'network'):
            counts = dict(worlds=128, decisions=0, owner_goal_completed=0, delivered=0, settled=0,
                          conservation_errors=0, custody_errors=0, failed_deliveries=0,
                          observed_overdue=0, own_schedule_delays=0, driver_stopped_after_no_delivery=0,
                          deterministic_repeat_flips=0, agreement_with_teacher=0)
            selected_kinds = {}
            with gzip.open(ART / f'trajectories_{backend}.jsonl.gz', 'wt', encoding='utf-8') as f:
                for seed in range(400000, 400128):
                    s = scenario(seed)
                    with Environment() as e:
                        v = e.reset(s)
                        for turn in range(3):
                            cs = candidates(v)
                            idx, scores = choose(v, cs, backend, native)
                            again, _ = choose(v, cs, backend, native)
                            counts['deterministic_repeat_flips'] += int(idx != again)
                            counts['agreement_with_teacher'] += int(idx == int(np.argmax(teacher(v, cs)[0])))
                            action = cs[idx]
                            selected_kinds[action['kind']] = selected_kinds.get(action['kind'], 0) + 1
                            counts['decisions'] += 1
                            after = e.step(action)
                            d = e.debug()
                            counts['conservation_errors'] += int(d['money_total'] != d['initial_money_total'])
                            counts['custody_errors'] += int(d['tool_container'] != 'bag_lan')
                            block = after['feedback'] == 'no_delivery'
                            # Same request after no delivery is deliberately not retried: change terms or end.
                            counts['failed_deliveries'] += int(action['kind'] != 'decline' and block)
                            f.write(json.dumps(dict(seed=seed, turn=turn, decision_source=backend,
                                                   view=v, candidates=cs, scores=scores, selected=idx,
                                                   observed_after=after, execution_debug=d)) + '\n')
                            if turn < 2:
                                if block:
                                    counts['driver_stopped_after_no_delivery'] += 1
                                    break
                                v = e.request(fee=2+turn, deposit=8+turn*2, duration=40+turn*20)
                        d = e.debug()
                        counts['owner_goal_completed'] += int(d['owner_sessions'] >= 1)
                        counts['delivered'] += len(d['loans'])
                        counts['settled'] += sum(l['complete'] for l in d['loans'])
                        counts['observed_overdue'] += sum(l['overdue'] for l in d['loans'])
                        starts = [a['start'] for a in d['commands'] if a['actor'] == 'lan' and a['kind'] == 3]
                        if s['work_at'] >= 0 and starts:
                            counts['own_schedule_delays'] += int(min(starts) > s['work_at'])
            counts['selected_kinds'] = selected_kinds
            stats[backend] = counts
        for name, s, expectation in probe_specs():
            with Environment() as e:
                v = e.reset(s)
                cs = candidates(v)
                idx, scores = choose(v, cs, 'network', native)
                ri, _ = choose(v, cs, 'rule', native)
                action = cs[idx]
                after = e.step(action)
                passed = (action['kind'] == expectation if expectation in ('accept', 'decline') else
                          action['kind'] == 'decline' or (action['kind'] == 'counter' and action['duration'] <= 30)
                          if expectation == 'decline_or_short_counter' else None)
                probes.append(dict(name=name, expectation=expectation, passed=passed,
                                   view=v, candidates=cs, network_selected=idx, scores=scores,
                                   rule_selected=ri, observed_after=after, execution_debug=e.debug()))
        for row in probes:
            if row['expectation'] == 'same_as_safe_income':
                row['passed'] = row['scores'] == probes[0]['scores'] and row['network_selected'] == probes[0]['network_selected']
        # A readable, complete sequence for manual inspection, with core snapshot.
        safe = probe_specs()[0][1]
        trace = []
        with Environment() as e:
            v = e.reset(safe)
            for turn in range(3):
                cs = candidates(v)
                idx, scores = choose(v, cs, 'network', native)
                after = e.step(cs[idx])
                trace.append(dict(version=VERSION, seed=safe['seed'], turn=turn, view=v, candidates=cs, scores=scores, selected=idx,
                                  observed_after=after, execution_debug=e.debug()))
                if turn < 2:
                    v = e.request(4, 12, 60)
            e.save(ART / 'continuous_core.save')
        dump(ART / 'continuous_core.meta.json', dict(version=VERSION, initialization=safe,
                                                    source='trained native ONNX replies; scripted continuation',
                                                    replay='continuous_trace.json; reinitialize from this scenario and submit recorded choices',
                                                    note='Core save contains W only; K sidecar is retained in trace/meta, no standalone full-agent restore API'))
        dump(ART / 'continuous_trace.json', trace)
    dump(ART / 'behavior_probes.json', probes)
    dump(ART / 'rollout_metrics.json', stats)
    print(json.dumps(stats, indent=2))
    print('Probes:', [(p['name'], p['candidates'][p['network_selected']]['kind'], p['passed']) for p in probes])


if __name__ == '__main__':
    evaluate()
