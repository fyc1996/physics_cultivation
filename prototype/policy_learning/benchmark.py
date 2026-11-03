"""Inference-only process benchmark. All batch entries are different personal views.

No torch import. World reset/projection/candidate generation is outside timing;
encoding includes tensor allocation; inference includes ctypes and output allocation;
decode picks bound candidate; execution includes Python validation, native encounter
continuation and K feedback. This is not a 500-person shared world simulation.
"""
import json
import platform
import time

import numpy as np
import psutil

from policy import ROOT, Environment, scenario, candidates, encode
from runtime import NativeScorer


def stats(values):
    return {'p50_ms': float(np.percentile(values, 50)), 'p95_ms': float(np.percentile(values, 95)),
            'min_ms': float(min(values)), 'samples': len(values)}


def run():
    proc = psutil.Process()
    start_rss = proc.memory_info().rss
    report = {'host': platform.platform(), 'python': platform.python_version(), 'threads': 1,
              'rss_before_runtime_bytes': start_rss, 'batches': [],
              'timing_boundary': __doc__, 'warmup_calls': 20}
    with NativeScorer() as native:
        report['rss_after_runtime_bytes'] = proc.memory_info().rss
        for n in (1, 16, 64, 500):
            envs, vs, css = [], [], []
            for i in range(n):
                e = Environment(); envs.append(e)
                v = e.reset(scenario(500000+i)); vs.append(v); css.append(candidates(v))
            lengths = [len(cs) for cs in css]
            offsets = np.cumsum([0] + lengths)
            timing = {x: [] for x in ('encode', 'infer', 'decode', 'execute')}
            x = np.asarray([row for v, cs in zip(vs, css) for row in encode(v, cs)], dtype=np.float32)
            assert len({json.dumps(v, sort_keys=True) for v in vs}) == n
            for _ in range(20):
                native.score(x)
            report_rss_before = proc.memory_info().rss
            for _ in range(60):
                t0 = time.perf_counter_ns()
                x = np.asarray([row for v, cs in zip(vs, css) for row in encode(v, cs)], dtype=np.float32)
                t1 = time.perf_counter_ns()
                scores = native.score(x)
                t2 = time.perf_counter_ns()
                chosen = [cs[int(scores[a:b].argmax())] for cs, a, b in zip(css, offsets[:-1], offsets[1:])]
                t3 = time.perf_counter_ns()
                for key, a, b in [('encode', t0, t1), ('infer', t1, t2), ('decode', t2, t3)]:
                    timing[key].append((b-a)/1e6)
            for _ in range(8):
                for i, e in enumerate(envs):
                    e.reset(scenario(500000+i))
                t0 = time.perf_counter_ns()
                for e, action in zip(envs, chosen):
                    e.step(action)
                timing['execute'].append((time.perf_counter_ns()-t0)/1e6)
            mem = proc.memory_info()
            row = {'persons': n, 'candidate_rows': int(len(x)), 'unique_views': n,
                   **{k: stats(v) for k, v in timing.items()},
                   'rss_before_bytes': report_rss_before, 'rss_after_bytes': mem.rss,
                   'process_peak_working_set_bytes': getattr(mem, 'peak_wset', None),
                   'input_tensor_bytes': x.nbytes, 'output_tensor_bytes': len(x)*4}
            report['batches'].append(row)
            print(json.dumps(row), flush=True)
            for e in envs:
                e.close()
    report['rss_end_bytes'] = proc.memory_info().rss
    path = ROOT / 'artifacts/benchmark.json'
    path.write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    run()
