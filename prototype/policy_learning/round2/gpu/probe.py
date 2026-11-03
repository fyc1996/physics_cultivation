"""Verify real DirectML training against CPU with identical data and initialization.

Only writes the requested JSON file. Timing uses blocking CPU copies at boundaries,
not loss.item() per update. No CUDA or original v1 environment is involved.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import time
import warnings

import torch
from torch import nn
import torch_directml
from optimizer import TensorAdamW,freeze_unidentifiable_bias


def synchronize(model):
    # DirectML has no documented torch.cuda.synchronize equivalent. Copy every
    # parameter back, waiting for all preceding training writes to complete.
    return torch.cat([p.detach().reshape(-1).cpu() for p in model.parameters()])


def model_for(dim, widths):
    parts = []
    for width in widths:
        parts.extend((nn.Linear(dim, width), nn.Tanh()))
        dim = width
    parts.append(nn.Linear(dim, 1))
    return nn.Sequential(*parts)


def objective(model, data):
    x, target, mask = data
    scores = model(x).squeeze(-1).masked_fill(~mask, -1e4)
    return -(target * scores.log_softmax(-1)).sum(-1).mean()


def train(device, initial, cpu_data, dim, widths, steps, warmup):
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter('always')
        data = tuple(t.to(device) for t in cpu_data)

        def fresh():
            model = model_for(dim, widths)
            model.load_state_dict(copy.deepcopy(initial))
            model = freeze_unidentifiable_bias(model.to(device))
            return model, TensorAdamW(model.parameters(), lr=.002,weight_decay=.0001)

        def update(model, optimizer):
            optimizer.zero_grad(set_to_none=True)
            loss = objective(model, data)
            loss.backward()
            optimizer.step()
            return loss

        # Warm compilation, allocator and all optimizer operations separately so
        # measured runs start from the exact same CPU-generated initialization.
        warm_model, warm_optimizer = fresh()
        for _ in range(warmup):
            update(warm_model, warm_optimizer)
        synchronize(warm_model)
        del warm_model, warm_optimizer

        model, optimizer = fresh()
        with torch.no_grad():
            initial_loss = float(objective(model, data).cpu())
        synchronize(model)
        start = time.perf_counter()
        for _ in range(steps):
            update(model, optimizer)
        final_parameters = synchronize(model)
        seconds = time.perf_counter() - start
        gradients = torch.cat([p.grad.detach().reshape(-1).cpu()
                               for p in model.parameters() if p.grad is not None])
        with torch.no_grad():
            final_loss = float(objective(model, data).cpu())
        result = {
            'device': str(device), 'steps': steps,
            'seconds': seconds, 'milliseconds_per_step': seconds * 1000 / steps,
            'initial_loss': initial_loss, 'final_loss': final_loss,
            'loss_decreased': final_loss < initial_loss,
            'parameter_devices': sorted({str(p.device) for p in model.parameters()}),
            'gradient_devices': sorted({str(p.grad.device) for p in model.parameters() if p.grad is not None}),
            'input_devices': [str(t.device) for t in data],
            'optimizer_state_devices': sorted({str(value.device)
                for state in optimizer.state.values() for value in state.values()
                if isinstance(value, torch.Tensor)}),
            'warnings': list(dict.fromkeys(str(w.message) for w in seen)),
            'parameters_finite': bool(torch.isfinite(final_parameters).all()),
            'gradients_finite': bool(torch.isfinite(gradients).all()),
        }
        result['fallback_warnings'] = [w for w in result['warnings']
                                      if 'fall' in w.lower() or 'not currently supported' in w.lower()]
        return result, final_parameters, gradients


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--output', type=Path, default=Path(__file__).with_name('probe.json'))
    ap.add_argument('--steps', type=int, default=40)
    ap.add_argument('--warmup', type=int, default=5)
    ap.add_argument('--batch', type=int, default=128)
    ap.add_argument('--dim', type=int, default=220)
    ap.add_argument('--widths', type=int, nargs='+', default=[96, 48])
    ap.add_argument('--threads', type=int, default=4)
    args = ap.parse_args()
    torch.set_num_threads(args.threads)
    torch.manual_seed(20261030)
    cpu_model = model_for(args.dim, args.widths)
    initial = copy.deepcopy(cpu_model.state_dict())
    x = torch.randn(args.batch, 7, args.dim)
    mask = torch.ones(args.batch, 7, dtype=torch.bool)
    mask[::3, -1] = False
    teacher = torch.randn(args.dim)
    scores = (x @ teacher / args.dim ** .5).masked_fill(~mask, -1e4)
    target = scores.softmax(-1)
    data = (x, target, mask)
    devices = [{'index': i, 'name': torch_directml.device_name(i)}
               for i in range(torch_directml.device_count())]
    selected = next((d['index'] for d in devices if '6750' in d['name']), None)
    if selected is None:
        raise RuntimeError(f'Expected RX 6750 GPU was not enumerated: {devices}')
    gpu = torch_directml.device(selected)
    report = {
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'python_executable': sys.executable, 'python_version': platform.python_version(),
        'torch_version': torch.__version__,
        'torch_directml_version': importlib.metadata.version('torch-directml'),
        'numpy_version': importlib.metadata.version('numpy'),
        'directml_devices': devices, 'selected_index': selected,
        'configuration': vars(args) | {'output': str(args.output)},
        'parameter_count': sum(p.numel() for p in cpu_model.parameters()),
        'operator_scope': 'float32 Linear/Tanh + bool mask + masked_fill/log_softmax/'
                          'sum/mean backward + tensor-equivalent AdamW; final shared scalar bias fixed on both backends',
        'timing': 'separate warmup; identical fresh state; boundary blocking copies '
                  'of all parameters; no per-step item/logging; includes optimizer updates',
        'runs': {}, 'comparisons': {},
    }
    for n in (1, args.steps):
        cpu_result, cp, cg = train(torch.device('cpu'), initial, data, args.dim,
                                    args.widths, n, args.warmup)
        gpu_result, gp, gg = train(gpu, initial, data, args.dim, args.widths,
                                    n, args.warmup)
        report['runs'][str(n)] = {'cpu': cpu_result, 'gpu': gpu_result}
        report['comparisons'][str(n)] = {
            'parameters_max_abs_error': float((cp - gp).abs().max()),
            'gradients_max_abs_error': float((cg - gg).abs().max()),
            'final_loss_abs_error': abs(cpu_result['final_loss'] - gpu_result['final_loss']),
            'parameters_allclose_atol_2e-4_rtol_2e-3': bool(torch.allclose(cp, gp, atol=2e-4, rtol=2e-3)),
            'cpu_seconds_div_gpu_seconds': cpu_result['seconds'] / gpu_result['seconds'],
        }
        print(json.dumps({'steps': n, 'cpu': cpu_result, 'gpu': gpu_result,
                          'comparison': report['comparisons'][str(n)]}), flush=True)
    train_gpu = report['runs'][str(args.steps)]['gpu']
    report['gpu_training_verified'] = (
        all(device.startswith('privateuseone:') for device in train_gpu['parameter_devices'])
        and all(device.startswith('privateuseone:') for device in train_gpu['gradient_devices'])
        and train_gpu['loss_decreased'] and train_gpu['parameters_finite']
        and train_gpu['gradients_finite']
        and not any(run['gpu']['fallback_warnings'] for run in report['runs'].values())
        and all(c['parameters_allclose_atol_2e-4_rtol_2e-3'] for c in report['comparisons'].values()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"gpu_training_verified={report['gpu_training_verified']} output={args.output}", flush=True)
    return 0 if report['gpu_training_verified'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
