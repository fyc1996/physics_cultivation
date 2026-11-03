"""Independent D6 corpus tensor audit and post-run information accounting.

Read-only over original datasets/runs; results are written as separate evidence.
"""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

import numpy as np

from prototype.npc_policy.g1_information_dataset import bindings, dump, load_checked, sha
from prototype.npc_policy.g1_information_policy import FEATURES, options, encode, targets
from prototype.shared_world.g1_execution import MEDIUM


def corpus(root):
    root = Path(root); manifest = json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    result = {}
    for split in ('train', 'validation'):
        data = load_checked(root, split); index = 0; initial = Counter(); groups = set()
        verbs = Counter(); multi = unknown = 0
        with gzip.open(root/f'{split}.jsonl.gz', 'rt', encoding='utf-8') as rows:
            for line in rows:
                row = json.loads(line)
                if row['op'] == 'initial':
                    groups.add(row['seed']); s = row['state']; now = s['now']
                    by_actor = Counter()
                    for lot in s['lots'].values():
                        if lot['item'] != MEDIUM or not lot['quantity']: continue
                        initial['medium_batches'] += 1; by_actor[lot['owner']] += 1
                        initial['unmarked'] += int(lot['label_made_at'] is None)
                        initial['ineffective'] += int(not lot['effective'])
                        initial['false_fresh_expired'] += int(lot['expires'] <= now and lot['label_made_at'] == now)
                    initial['mixed_batch_owners'] += sum(n > 1 for n in by_actor.values())
                    continue
                if row['op'] != 'decision': continue
                c = options(row['view'], row['preferences'], row['plan_before'])
                assert json.loads(json.dumps(c)) == row['candidates']
                x = encode(row['view'], row['preferences'], row['plan_before'], c)
                p, good = targets(row['view'], row['preferences'], row['plan_before'], c)
                n = len(c); padded = np.zeros((5, len(FEATURES)), np.float32); padded[:n] = x
                py = np.zeros(5, np.float32); py[:n] = p
                pg = np.zeros(5, bool); pg[:n] = good
                assert np.array_equal(data['x'][index], padded)
                assert np.array_equal(data['p'][index], py)
                assert np.array_equal(data['mask'][index], np.arange(5) < n)
                assert np.array_equal(data['acceptable'][index], pg)
                assert np.allclose(row['target'], p) and row['acceptable'] == good.tolist()
                # Raw record is before chosen command/result; no result-derived
                # field is passed to options/encode/targets.
                verbs.update(q['action'][0] for q in c if q['action'])
                multi += int(good.sum() > 1)
                unknown += sum(l['item'] == MEDIUM and bool(l['quantity']) and l['label_made_at'] is None
                               for l in row['view']['inventory'])
                index += 1
        assert index == len(data['x']) == manifest['coverage'][split]['decisions']
        assert groups == set(manifest['groups'][split])
        assert dict(verbs) == manifest['coverage'][split]['candidate_verbs']
        assert multi == manifest['coverage'][split]['multiple_acceptable']
        assert unknown == manifest['coverage'][split]['unknown_dates']
        assert all(initial[k] for k in ('unmarked', 'ineffective', 'false_fresh_expired', 'mixed_batch_owners'))
        result[split] = dict(decisions=index, initial=dict(initial), candidate_verbs=dict(verbs),
                             unknown_dates=unknown, multiple_acceptable=multi, groups=sorted(groups))
    return dict(status='PASS', schema='g1-information-input-audit/0.1',
                actual_K_no_input_erasure=True, tensors_candidates_labels_masks_recalculated=True,
                world_replay_during_build=manifest['world_K_and_policy_replay'],
                dataset_manifest_sha256=sha(root/'manifest.json'), sources=bindings(), splits=result,
                auditor_sha256=sha(__file__), human_gold=False, blind_49001_opened=False)


def run(root):
    root = Path(root)
    initial = json.loads((root/'initial.json').read_text(encoding='utf-8'))
    final = json.loads((root/'final.json').read_text(encoding='utf-8'))
    verified = json.loads((root/'verification.json').read_text(encoding='utf-8'))
    assert verified['status'] == 'PASS' and verified['actual_fallback'] == 0
    # Full World validation enforces command-bound read and material provenance.
    from prototype.shared_world.g1_information import World
    w = World(final); w.validate()
    info = final['information']; initial_info = initial['information']
    unknown = {a for a in initial['actors'] if any(l['owner'] == a and l['item'] == MEDIUM and l['quantity']
                 and l['id'] not in initial_info['labels'][a] for l in initial['lots'].values())}
    attempts = list(final['attempts'].values()); attempted = {a['actor'] for a in attempts}
    costs = Counter(); bad = []; commits = info['input_commits']
    ended = {e['attempt']:e['at'] for e in final['events'] if e['kind']=='AttemptEnded'}
    for attempt in attempts:
        commit = commits[attempt['id']]
        if attempt['outcome'] != 'material_preparation_failed': continue
        bad.append(attempt['id']); costs['medium_portions'] += sum(q['quantity'] for q in commit['inputs'])
        costs['preparation_world_seconds'] += ended[attempt['id']] - attempt['started']
    read_outcomes = Counter(j['outcome'] for j in info['history'].values())
    sources = Counter(); verbs = Counter(); selected = Counter(); blank_reads = Counter(); cold = set()
    failures = Counter(); total_selected = 0
    with gzip.open(root/'trace.jsonl.gz', 'rt', encoding='utf-8') as rows:
        for line in rows:
            row = json.loads(line)
            if row['op'] != 'decision': continue
            record = row['policy']; sources[record['source']] += 1
            candidates = record['candidates']; choice = candidates[record['selected']]
            if row['phase'] == 'cold': cold.add(row['actor'])
            if choice['action']:
                verb, terms = choice['action']; selected[verb] += 1
                if row['receipt'] and not row['receipt']['accepted']: failures[row['receipt']['reason']] += 1
                if verb == 'read_label': blank_reads[(row['actor'], terms['lot'])] += 1
            for c in candidates:
                if c['action']: verbs[c['action'][0]] += 1
            if row['consumed_medium']:
                assert sum(q['quantity'] for q in row['consumed_medium']) == 4
                commit = commits[row['receipt']['reference']]
                assert {q['lot']:q['quantity'] for q in row['consumed_medium']} == {q['lot']:q['quantity'] for q in commit['inputs']}
                total_selected += 4
    assert cold == set(initial['actors']) and total_selected == 4*len(attempts)
    if verified['stats']['model_choices']: assert verified['model_coverage_people'] == len(initial['actors'])
    def distribution(field):
        values = np.array([p[field] for p in final['actors'].values()], dtype=np.float64)
        return dict(min=float(values.min()), median=float(np.median(values)), max=float(values.max()))
    return dict(status='PASS', schema='g1-information-run-audit/0.1',
                full_world_information_provenance_valid=True, exact_selected_physical_consumption=True,
                initial_unknown_people=len(unknown), unknown_attempted=len(unknown & attempted),
                unknown_unattempted=sorted(unknown-attempted), attempts=len(attempts),
                material_preparation_failures=len(bad), material_failure_attempts=bad, material_failure_costs=dict(costs),
                read_outcomes=dict(read_outcomes), selected_actions=dict(selected), candidate_actions=dict(verbs),
                final_personal_distributions={field:distribution(field) for field in ('progress','meridians','life_debt_s')},
                repeated_read_pairs=sum(n>1 for n in blank_reads.values()), command_rejections=dict(failures),
                decision_sources=dict(sources), all_people_cold_reviewed=len(cold),
                trace_sha256=sha(root/'trace.jsonl.gz'), final_sha256=sha(root/'final.json'),
                auditor_sha256=sha(__file__), full_product_acceptance=False)


if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('mode', choices=('corpus','run'))
    p.add_argument('--root', required=True); p.add_argument('--output', required=True)
    a=p.parse_args(); result=corpus(a.root) if a.mode=='corpus' else run(a.root)
    if Path(a.output).exists(): raise ValueError('preserve original audit')
    dump(a.output, result); print(json.dumps(result, ensure_ascii=False))
