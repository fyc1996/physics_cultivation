"""Same frozen K/candidates to existing local Qwen; direct and PS bridge timing."""
import argparse
import json
from pathlib import Path
import subprocess
import time
from urllib.request import Request, urlopen

import numpy as np

from policy import ROOT, Environment, candidates, encode, scenario, teacher, features
from runtime import NativeScorer
from evaluate import probe_specs, choose, dump


def make_body(v, cs):
    # Exactly tensor semantics, readable field names; no debug, outcomes, labels or IDs as properties.
    clean = lambda x: {k: v for k, v in x.items() if k in ('state', 'value', 'stale')}
    view = {name: clean(x) for name, x in v['knowledge'].items()}
    choices = []
    for i, c in enumerate(cs):
        f = features(v, c)
        choices.append(dict(candidate_id=i, kind=c['kind'], fee=c['fee'], deposit=c['deposit'], duration=c['duration'],
                            derived={name: clean(f[name]) for name in ('opportunity_delay', 'uncovered_risk', 'negotiation_cost', 'acceptance_estimate')}))
    prompt = ('Choose one executable response to a furnace borrowing request as its owner. '
              'All numerical scores are 0..100 unless stated; trust is -100..100; money is integer units; time is simulation seconds. '
              'Respect this person\'s goal_income, goal_practice, goal_help, caution, patience, integrity and reciprocity weights. '
              'Balance income/help against risk, own scheduled work and personal commitment. '
              'Unknown, estimated, conflicted, not_applicable and known zero differ. Estimates may be wrong; stale memory is uncertain. '
              'Counter terms require borrower consent. You cannot know their hidden funds or tool defects. '
              'Derived opportunity_delay is estimated interference with own work, uncovered_risk estimates uncollateralized property value; '
              'acceptance_estimate is an estimate from declared budget, not actual wallet. '
              'Select exactly one supplied candidate. Return only {"candidate_id":integer}. /no_think')
    return dict(model='local', messages=[{'role': 'system', 'content': prompt},
                                       {'role': 'user', 'content': json.dumps({'personal': view, 'candidates': choices}, separators=(',', ':'))}],
                temperature=0, seed=20261030, max_tokens=48, stream=False,
                chat_template_kwargs={'enable_thinking': False}, response_format={'type': 'json_object'})


def run(port, count):
    logdir = ROOT / 'artifacts/qwen_requests'
    logdir.mkdir(parents=True, exist_ok=True)
    records = []
    url = f'http://127.0.0.1:{port}/v1/chat/completions'

    def ask(v, cs, label, bridge=False):
        body = make_body(v, cs)
        name = f'{len(records):03}-{label}'
        request_path, raw_path = logdir / f'{name}.prompt.json', logdir / f'{name}.raw.json'
        dump(request_path, body)
        t0 = time.perf_counter()
        error, idx, raw = None, None, {}
        try:
            if bridge:
                subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                                '-File', str(ROOT/'http_bridge.ps1'), '-RequestPath', str(request_path),
                                '-ResponsePath', str(raw_path), '-Port', str(port)], check=True, timeout=40,
                               capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
                raw = json.loads(raw_path.read_text(encoding='utf-8-sig'))
            else:
                req = Request(url, data=json.dumps(body).encode('utf-8'), headers={'Content-Type': 'application/json'})
                with urlopen(req, timeout=30) as res:
                    raw = json.load(res)
                dump(raw_path, raw)
            if raw['choices'][0]['finish_reason'] != 'stop':
                raise ValueError('incomplete response')
            selected = json.loads(raw['choices'][0]['message']['content'])
            idx = selected['candidate_id']
            if set(selected) != {'candidate_id'} or type(idx) is not int or not 0 <= idx < len(cs):
                raise ValueError('invalid action')
        except Exception as ex:
            error, idx = str(ex), None
        elapsed = (time.perf_counter()-t0)*1000
        timing = raw.get('timings', {})
        records.append(dict(name=name, bridge=bridge, client_ms=elapsed, server_timings=timing,
                            usage=raw.get('usage'), selected=idx, error=error))
        print(name, idx, round(elapsed, 2), error, flush=True)
        return idx

    comparisons = []
    continuous = []
    with NativeScorer() as native:
        cases = [(str(seed), scenario(seed)) for seed in range(300000, 300000+count)]
        cases += [(name, s) for name, s, _ in probe_specs()]
        for number, (label, s) in enumerate(cases):
            with Environment() as e:
                v = e.reset(s); cs = candidates(v)
                qi = ask(v, cs, label)
                if number < 8:
                    bi = ask(v, cs, label+'-ps', True)
                else:
                    bi = None
                ni, _ = choose(v, cs, 'network', native)
                ri, utility = choose(v, cs, 'rule', native)
                results = {}
                for backend, idx in [('rule', ri), ('network', ni), ('qwen', qi)]:
                    if idx is None:
                        results[backend] = {'technical_error': True}
                        continue
                    e.reset(s)
                    after = e.step(cs[idx]); d = e.debug()
                    results[backend] = dict(selected=idx, kind=cs[idx]['kind'], observed_after=after,
                                            execution_debug=d, regret=max(utility)-utility[idx])
                comparisons.append(dict(label=label, view=v, candidates=cs, results=results,
                                        bridge_selected=bi, teacher_selected=ri))
        # Same eight independent seed worlds for every backend; max three encounters with stop on blockage.
        for backend in ('rule', 'network', 'qwen'):
            for seed in range(400000, 400008):
                with Environment() as e:
                    v = e.reset(scenario(seed))
                    for turn in range(3):
                        cs = candidates(v)
                        idx = ask(v, cs, f'continuous-{seed}-{turn}') if backend == 'qwen' else choose(v, cs, backend, native)[0]
                        if idx is None:
                            continuous.append(dict(backend=backend, seed=seed, turn=turn, technical_error=True))
                            break
                        after = e.step(cs[idx]); d = e.debug()
                        continuous.append(dict(backend=backend, seed=seed, turn=turn, view=v, candidates=cs,
                                               selected=idx, observed_after=after, execution_debug=d))
                        if turn == 2 or after['feedback'] == 'no_delivery':
                            break
                        v = e.request(2+turn, 8+turn*2, 40+turn*20)
    summary = {}
    for backend in ('rule', 'network', 'qwen'):
        # Initial count scenarios only. Manual probes are separate, never mixed into accuracy.
        rows = [row['results'][backend] for row in comparisons[:count]]
        ok = [row for row in rows if not row.get('technical_error')]
        summary[backend] = dict(worlds=count, valid=len(ok), teacher_top1=sum(row['regret'] < 1e-8 for row in ok),
                                reasonable_025=sum(row['regret'] <= .25 for row in ok),
                                mean_regret=float(np.mean([r['regret'] for r in ok])) if ok else None,
                                own_goal_complete=sum(r['execution_debug']['owner_sessions'] >= 1 for r in ok),
                                settled=sum(sum(l['complete'] for l in r['execution_debug']['loans']) for r in ok),
                                conservation_errors=sum(r['execution_debug']['money_total'] != r['execution_debug']['initial_money_total'] for r in ok))
    latencies = {}
    for mode in (False, True):
        rows = [r for r in records if r['bridge'] == mode]
        latencies['powershell_bridge' if mode else 'direct_http'] = dict(
            requests=len(rows), errors=sum(r['error'] is not None for r in rows),
            client_p50_ms=float(np.median([r['client_ms'] for r in rows])),
            client_p95_ms=float(np.percentile([r['client_ms'] for r in rows],95)),
            client_minus_server_compute_median_ms=float(np.median([
                r['client_ms']-r['server_timings'].get('prompt_ms',0)-r['server_timings'].get('predicted_ms',0)
                for r in rows if 'prompt_ms' in r['server_timings']])) if any('prompt_ms' in r['server_timings'] for r in rows) else None,
            cached_tokens_median=float(np.median([r['server_timings'].get('cache_n',0) for r in rows])),
            server_prompt_median_ms=float(np.median([r['server_timings']['prompt_ms'] for r in rows if 'prompt_ms' in r['server_timings']])) if any('prompt_ms' in r['server_timings'] for r in rows) else None,
            server_generation_median_ms=float(np.median([r['server_timings']['predicted_ms'] for r in rows if 'predicted_ms' in r['server_timings']])) if any('predicted_ms' in r['server_timings'] for r in rows) else None)
    dump(ROOT/'artifacts/qwen_comparison.json', dict(summary=summary, latency=latencies, records=records,
                                                   cases=comparisons, continuous=continuous,
                                                   limitation='PS bridge uses identical new payload, no original UI startup. Sequential reruns may benefit from prompt caching; server timings are reported separately.'))
    print(json.dumps(dict(summary=summary, latency=latencies), indent=2))


def refresh_execution():
    """Re-execute recorded Qwen decisions offline, preserving all original model timings."""
    path = ROOT/'artifacts/qwen_comparison.json'
    obj = json.loads(path.read_text(encoding='utf-8'))
    for row in obj['cases']:
        label = row['label']
        s = scenario(int(label)) if label.isdecimal() else next(s for name, s, _ in probe_specs() if name == label)
        for result in row['results'].values():
            if result.get('technical_error'):
                continue
            with Environment() as e:
                assert e.reset(s) == row['view']
                assert e.step(row['candidates'][result['selected']]) == result['observed_after']
                result['execution_debug'] = e.debug()
    for backend in ('rule','network','qwen'):
        for seed in range(400000,400008):
            rows = [r for r in obj['continuous'] if r['backend']==backend and r['seed']==seed]
            with Environment() as e:
                v=e.reset(scenario(seed))
                for row in rows:
                    if row.get('technical_error'):
                        break
                    assert v == row['view']
                    assert e.step(row['candidates'][row['selected']]) == row['observed_after']
                    row['execution_debug']=e.debug()
                    if row is not rows[-1]:
                        turn=row['turn']; v=e.request(2+turn,8+turn*2,40+turn*20)
    for name, mode in [('direct_http',False),('powershell_bridge',True)]:
        rows=[r for r in obj['records'] if r['bridge']==mode and 'prompt_ms' in r['server_timings']]
        obj['latency'][name]['client_minus_server_compute_median_ms']=float(np.median([
            r['client_ms']-r['server_timings']['prompt_ms']-r['server_timings']['predicted_ms'] for r in rows]))
        obj['latency'][name]['cached_tokens_median']=float(np.median([r['server_timings'].get('cache_n',0) for r in rows]))
    obj['execution_refresh']='Recorded choices replayed offline after diagnostic ledger enhancement; identical K feedback asserted. Original model responses/timings preserved.'
    dump(path,obj)
    print('Refreshed executor ledgers; original model calls preserved')


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--port', type=int, default=18083); p.add_argument('--count', type=int, default=32)
    p.add_argument('--replay',action='store_true')
    a = p.parse_args()
    if a.replay: refresh_execution()
    else: run(a.port, a.count)
