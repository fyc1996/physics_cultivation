"""Run trained native ONNX policy against the frozen C++ executor."""
import argparse
import json
import numpy as np
from policy import ROOT, Environment, scenario, candidates, encode
from runtime import NativeScorer


def run(seed, turns, trace_path):
    trace = []
    with NativeScorer() as net, Environment() as env:
        view = env.reset(scenario(seed))
        for turn in range(turns):
            cs = candidates(view)
            scores = net.score(np.asarray(encode(view, cs), dtype='float32'))
            idx = int(scores.argmax())
            after = env.step(cs[idx])
            print(json.dumps(dict(turn=turn, source='trained_C++_ONNX', chosen=cs[idx],
                                  feedback=after['feedback'], own_money=after['knowledge']['own_money'],
                                  own_practice_sessions=after['knowledge']['sessions']), ensure_ascii=False))
            trace.append(dict(seed=seed, view=view, candidates=cs, scores=scores.tolist(), selected=idx,
                              observed_after=after, execution_debug=env.debug()))
            if after['feedback'] == 'no_delivery' or turn == turns-1:
                break
            view = env.request(2+turn, 8+2*turn, 40+20*turn)
    if trace_path:
        p = ROOT / trace_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--seed', type=int, default=300005)
    p.add_argument('--turns', type=int, default=3, choices=range(1, 11))
    p.add_argument('--trace', default='artifacts/play_trace.json')
    a = p.parse_args(); run(a.seed, a.turns, a.trace)
