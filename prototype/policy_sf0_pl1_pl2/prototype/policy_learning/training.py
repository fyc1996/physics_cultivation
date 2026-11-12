"""Reproducible data/CPU learning/export pipeline; run --help from any cwd."""
import argparse
import ctypes as ct
import gzip
import hashlib
import json
import os
from pathlib import Path
import random
import time

import numpy as np
import torch
from torch import nn

from policy import ROOT, VERSION, DIM, FIELDS, STATES, Environment, scenario, candidates, encode, teacher, library

ART = ROOT / 'artifacts'
DATA = ROOT / 'data'


def dump(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def read_rows(path):
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        return [json.loads(line) for line in f]


def split_seeds(train=8192, validation=512, test=768):
    if max(train, validation, test) > 90000:
        raise ValueError('split range exceeded')
    return {name: list(range(base, base + n)) for name, base, n in
            [('train', 100000, train), ('validation', 200000, validation), ('test', 300000, test)]}


def arrays(rows):
    n = max(len(row['candidates']) for row in rows)
    x = np.zeros((len(rows), n, DIM), dtype=np.float32)
    p = np.zeros((len(rows), n), dtype=np.float32)
    u = np.full((len(rows), n), -1e4, dtype=np.float32)
    mask = np.zeros((len(rows), n), dtype=bool)
    for i, row in enumerate(rows):
        m = len(row['candidates'])
        # Only these three explicit input keys are used; result/truth never enter encoder.
        x[i, :m] = encode(row['view'], row['candidates'])
        p[i, :m] = row['soft_labels']
        u[i, :m] = row['teacher_utilities']
        mask[i, :m] = True
    return [torch.from_numpy(a) for a in (x, p, u, mask)]


def generate():
    DATA.mkdir(exist_ok=True)
    splits = split_seeds()
    dump(DATA / 'splits.json', {'version': VERSION, 'group': 'complete generated world seed; one initial encounter per world',
                               'seeds': splits, 'teacher': 'rule_utility_v1', 'soft_temperature': .7})
    coverage = {}
    for name, seeds in splits.items():
        kinds = {}
        states = {}
        rows = []
        (DATA / 'execution_debug').mkdir(exist_ok=True)
        with Environment() as e, gzip.open(DATA / f'{name}.jsonl.gz', 'wt', encoding='utf-8') as f, \
                gzip.open(DATA / 'execution_debug' / f'{name}.jsonl.gz', 'wt', encoding='utf-8') as out:
            for seed in seeds:
                s = scenario(seed)
                v = e.reset(s)
                cs = candidates(v)
                utilities, p = teacher(v, cs)
                chosen = random.Random(seed + 17).choices(range(len(cs)), weights=p)[0]
                after = e.step(cs[chosen])
                # Diagnostic W is in a distinct file not opened by train().
                debug = e.debug()
                result_ref = f'execution_debug/{name}.jsonl.gz#{seed}'
                row = dict(version=VERSION, seed=seed, trajectory_id=f'{name}-{seed}', view=v, candidates=cs,
                           annotation_source='rule_utility_v1; not human or Qwen', teacher_utilities=utilities,
                           soft_labels=p, selected=chosen, observed_after=after, result_ref=result_ref)
                f.write(json.dumps(row, separators=(',', ':')) + '\n')
                out.write(json.dumps(dict(seed=seed, scenario=s, result=debug), separators=(',', ':')) + '\n')
                rows.append(row)
                k = cs[int(np.argmax(utilities))]['kind']
                kinds[k] = kinds.get(k, 0) + 1
                st = v['knowledge']['trust']['state']
                states[st] = states.get(st, 0) + 1
        tensors = arrays(rows)
        np.savez_compressed(DATA / f'{name}.npz', **{k: v.numpy() for k, v in zip(('x', 'p', 'u', 'mask'), tensors)})
        coverage[name] = {'worlds': len(rows), 'teacher_best_kind': kinds, 'trust_states': states,
                          'sha256_samples': hashlib.sha256((DATA / f'{name}.jsonl.gz').read_bytes()).hexdigest()}
        print(name, coverage[name], flush=True)
    dump(DATA / 'coverage.json', coverage)


class Scorer(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(DIM, 96), nn.Tanh(), nn.Linear(96, 48), nn.Tanh(), nn.Linear(48, 1))

    def forward(self, x):
        return self.net(x).squeeze(-1)


def export_model(model, path):
    # Pinned torch 2.5.1 legacy exporter is explicit; dynamic rows flatten all candidates.
    torch.onnx.export(model.eval(), torch.zeros(7, DIM), str(path), input_names=['features'], output_names=['scores'],
                      dynamic_axes={'features': {0: 'candidate_rows'}, 'scores': {0: 'candidate_rows'}},
                      opset_version=17, dynamo=False)


from runtime import NativeScorer


def load_arrays(split):
    with np.load(DATA / f'{split}.npz') as f:
        return [torch.from_numpy(f[k]) for k in ('x', 'p', 'u', 'mask')]


@torch.no_grad()
def metrics(model, data):
    x, p, u, mask = data
    scores = model(x).masked_fill(~mask, -1e4)
    logp = scores.log_softmax(-1)
    kl = (p * (p.clamp(min=1e-12).log() - logp)).sum(-1)
    idx = scores.argmax(-1)
    chosen = u.gather(1, idx[:, None]).squeeze(1)
    best = u.max(-1).values
    return dict(kl=float(kl.mean()), top1=float((idx == u.argmax(-1)).float().mean()),
                reasonable_025=float((best - chosen <= .25).float().mean()), regret=float((best - chosen).mean()))


def train():
    ART.mkdir(exist_ok=True)
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    train_data, val = load_arrays('train'), load_arrays('validation')
    logs = []
    curves = []
    selected = None
    for size in (512, 2048, 8192):
        torch.manual_seed(20261030)
        model = Scorer()
        opt = torch.optim.AdamW(model.parameters(), lr=.002, weight_decay=.0001)
        initial = metrics(model, val)
        best_kl, best_state, best_epoch, stale = float('inf'), None, 0, 0
        t0 = time.perf_counter()
        for epoch in range(1, 121):
            model.train()
            order = torch.randperm(size)
            loss_sum = 0.
            for ids in order.split(128):
                x, p, _, mask = [a[ids] for a in train_data]
                # Candidate order is permuted within each batch; all rows share weights.
                perm = torch.randperm(x.shape[1])
                scores = model(x[:, perm]).masked_fill(~mask[:, perm], -1e4)
                loss = -(p[:, perm] * scores.log_softmax(-1)).sum(-1).mean()
                opt.zero_grad(); loss.backward(); opt.step()
                loss_sum += float(loss.detach()) * len(ids)
            model.eval()
            m = metrics(model, val)
            logs.append(dict(size=size, epoch=epoch, train_cross_entropy=loss_sum / size, validation=m))
            if m['kl'] < best_kl - 1e-5:
                best_kl, best_epoch, stale = m['kl'], epoch, 0
                best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
            else:
                stale += 1
            if epoch % 20 == 0:
                print('train', size, epoch, m, flush=True)
            if stale >= 16:
                break
        model.load_state_dict(best_state)
        m = metrics(model, val)
        curve = dict(train_worlds=size, best_epoch=best_epoch, seconds=time.perf_counter() - t0,
                     untrained_validation=initial, validation=m)
        curves.append(curve)
        print('learning_curve', curve, flush=True)
        if selected is None or m['kl'] < selected[0]:
            selected = (m['kl'], best_state, size, best_epoch)
    _, state, size, epoch = selected
    model = Scorer().eval(); model.load_state_dict(state)
    torch.save({'state_dict': state, 'version': VERSION, 'seed': 20261030, 'train_worlds': size, 'epoch': epoch}, ART / 'scorer.pt')
    export_model(model, ART / 'scorer.onnx')
    dump(ART / 'training_log.json', logs)
    dump(ART / 'learning_curve.json', curves)
    dump(ART / 'config.json', dict(version=VERSION, encoder='knowledge31x7+kind3-v1', input_dim=DIM,
                                 training_tensor_sha256={k: hashlib.sha256(t.numpy().tobytes()).hexdigest()
                                                        for k, t in zip(('x','p','u','mask'), train_data)},
                                 architecture=[DIM, 96, 48, 1], activation='tanh',
                                 parameters=sum(p.numel() for p in model.parameters()), train_worlds=size, epoch=epoch,
                                 seed=20261030, threads=4, optimizer='AdamW', lr=.002, batch=128,
                                 loss='soft-label listwise cross entropy', soft_temperature=.7,
                                 selection='validation KL only, early stop patience16, max120 epochs',
                                 exporter='torch.onnx.export(dynamo=False), opset17, dynamic candidate rows',
                                 torch=torch.__version__))
    dump(ART / 'encoding.json', dict(version='knowledge31x7+kind3-v1', dim=DIM,
                                    prefix=['kind_decline', 'kind_accept', 'kind_counter'],
                                    fields=[{'name': name, 'scale': scale} for name, scale in FIELDS],
                                    per_field=['clamp(value/scale,-4,4)', *STATES, 'stale'],
                                    nonvalued_states_zero_payload=True, entities='addressing only; excluded'))
    # Test is first opened here after model selection has finished.
    report = {'validation': metrics(model, val), 'test': metrics(model, load_arrays('test'))}
    with NativeScorer() as native:
        rows = read_rows(DATA / 'test.jsonl.gz')
        max_error, agree, count = 0., 0, 0
        with torch.no_grad():
            for row in rows:
                x = np.asarray(encode(row['view'], row['candidates']), dtype=np.float32)
                a = model(torch.from_numpy(x)).numpy()
                b = native.score(x)
                max_error = max(max_error, float(np.max(np.abs(a-b))))
                agree += int(a.argmax() == b.argmax()); count += 1
        report['export'] = dict(max_abs_error=max_error, identical_action_count=agree, worlds=count,
                                native_runtime='C++ ONNX Runtime CPU, intra/inter=1')
    dump(ART / 'metrics.json', report)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['generate', 'train'])
    args = parser.parse_args()
    {'generate': generate, 'train': train}[args.command]()
