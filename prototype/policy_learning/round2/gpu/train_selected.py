"""Train the validation-selected PL2 architecture on DirectML, isolated outputs.

The benchmark compares CPU and DirectML inside this same torch installation.
The held-out test split is loaded only after GPU checkpoint selection is complete.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
import warnings

# Importing experiment also imports v1 policy; do not create caches there.
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROUND2 = HERE.parent
sys.path.insert(0, str(ROUND2))

import torch
import torch_directml
from learning import Scorer, load_arrays, metrics, dump, VERSION, DIM
from probe import synchronize
from optimizer import TensorAdamW,freeze_unidentifiable_bias


def loss_for(model, batch):
    x, target, mask = batch
    scores = model(x).masked_fill(~mask, -1e4)
    return -(target * scores.log_softmax(-1)).sum(-1).mean()


def update(model, optimizer, batch):
    optimizer.zero_grad(set_to_none=True)
    loss = loss_for(model, batch)
    loss.backward()
    optimizer.step()
    return loss


def fresh(hidden, initial, device):
    model = Scorer(hidden)
    model.load_state_dict(copy.deepcopy(initial))
    model = freeze_unidentifiable_bias(model.to(device))
    optimizer = TensorAdamW(model.parameters(), lr=.002,weight_decay=.0001)
    return model, optimizer


def warning_strings(seen):
    return list(dict.fromkeys(str(item.message) for item in seen))


def fallback_warnings(messages):
    return [message for message in messages
            if 'fall' in message.lower() or 'not currently supported' in message.lower()]


def cpu_state(model):
    return {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}


def fixed_batches(data, size, count, seed):
    generator = torch.Generator(device='cpu').manual_seed(seed)
    batches = []
    for _ in range(count):
        ids = torch.randperm(size, generator=generator)[:128]
        perm = torch.randperm(data[0].shape[1], generator=generator)
        batches.append((data[0][ids][:, perm].contiguous(),
                        data[1][ids][:, perm].contiguous(),
                        data[3][ids][:, perm].contiguous()))
    return batches


def benchmark_device(device, hidden, initial, batches, steps, warmup):
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter('always')
        # Every batch is resident before warmup or timing; input transfer excluded.
        resident = [tuple(t.to(device) for t in batch) for batch in batches]
        warm_model, warm_optimizer = fresh(hidden, initial, device)
        for step in range(warmup):
            update(warm_model, warm_optimizer, resident[step % len(resident)])
        synchronize(warm_model)
        del warm_model, warm_optimizer
        model, optimizer = fresh(hidden, initial, device)
        synchronize(model)
        with torch.no_grad():
            initial_loss = float(loss_for(model, resident[0]).cpu())
        start = time.perf_counter()
        for step in range(steps):
            update(model, optimizer, resident[step % len(resident)])
        parameters = synchronize(model)
        seconds = time.perf_counter() - start
        with torch.no_grad():
            final_loss = float(loss_for(model, resident[0]).cpu())
        result = dict(device=str(device), steps=steps, warmup=warmup,
                      seconds=seconds, milliseconds_per_update=seconds * 1000 / steps,
                      initial_loss=initial_loss, final_loss=final_loss,
                      parameter_devices=sorted({str(p.device) for p in model.parameters()}),
                      gradient_devices=sorted({str(p.grad.device) for p in model.parameters() if p.grad is not None}),
                      warnings=warning_strings(seen))
        result['fallback_warnings'] = fallback_warnings(result['warnings'])
        return result, parameters


def benchmark(hidden, initial, data, size, gpu, args):
    batches = fixed_batches(data, size, 16, args.seed + 77)
    cpu, cpu_parameters = benchmark_device(torch.device('cpu'), hidden, initial,
                                           batches, args.benchmark_steps, 20)
    directml, gpu_parameters = benchmark_device(gpu, hidden, initial, batches,
                                               args.benchmark_steps, 20)
    result = dict(
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        python=sys.executable, torch=torch.__version__, threads=args.threads,
        hidden=hidden, input_dim=DIM, batch=128, fixed_batches=16,
        initialization='identical CPU state_dict for both timed models',
        data='identical pre-generated CPU batches; copied to each device before timing; '
             '16 resident batches reused in fixed cycle; input transfers excluded',
        timing='separate disposable warmup models, no per-update item/logging; '
               'blocking copies of all parameters at boundaries; final copy included',
        optimizer='tensor-equivalent AdamW lr=.002 weight_decay=.0001 float32; redundant shared output bias fixed',
        cpu=cpu, gpu=directml,
        speedup_cpu_div_gpu=cpu['seconds'] / directml['seconds'],
        final_parameters_max_abs_error=float((cpu_parameters - gpu_parameters).abs().max()),
        final_loss_abs_error=abs(cpu['final_loss'] - directml['final_loss']),
        same_torch_build_for_cpu_and_gpu=True,
    )
    dump(HERE / 'benchmark.json', result)
    print('benchmark', json.dumps(result), flush=True)
    return result


def train_selected(hidden, size, initial, data, val, gpu, args):
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter('always')
        model, optimizer = fresh(hidden, initial, gpu)
        evaluator = Scorer(hidden).eval()
        generator = torch.Generator(device='cpu').manual_seed(args.seed + 1)
        best_kl, best_state, best_step = float('inf'), None, 0
        order, cursor, logs = torch.randperm(size, generator=generator), 0, []
        parameter_devices, gradient_devices = [], []
        synchronize(model)
        start = time.perf_counter()
        for step in range(1, args.updates + 1):
            if cursor + 128 > size:
                order, cursor = torch.randperm(size, generator=generator), 0
            ids = order[cursor:cursor + 128]
            cursor += 128
            perm = torch.randperm(data[0].shape[1], generator=generator)
            # CPU sampling/permutation and per-batch host-to-device transfer are
            # deliberately included in this complete training's elapsed time.
            cpu_batch = (data[0][ids][:, perm].contiguous(),
                         data[1][ids][:, perm].contiguous(),
                         data[3][ids][:, perm].contiguous())
            batch = tuple(t.to(gpu) for t in cpu_batch)
            loss = update(model, optimizer, batch)
            if step == 1:
                parameter_devices = sorted({str(p.device) for p in model.parameters()})
                gradient_devices = sorted({str(p.grad.device) for p in model.parameters() if p.grad is not None})
            if step % 100 == 0 or step == args.updates:
                state = cpu_state(model)  # Explicitly waits for completed updates.
                evaluator.load_state_dict(state)
                validation = metrics(evaluator, val)
                cross_entropy = float(loss.detach().cpu())
                row = dict(step=step, train_cross_entropy=cross_entropy, validation=validation)
                logs.append(row)
                if validation['kl'] < best_kl:
                    best_kl, best_state, best_step = validation['kl'], state, step
                print('gpu_train', json.dumps(row), flush=True)
        synchronize(model)
        seconds = time.perf_counter() - start
        if best_state is None:
            raise RuntimeError('No validation-selected state was recorded')
        checkpoint = dict(version=VERSION, hidden=hidden, state_dict=best_state,
                          seed=args.seed, worlds=size, best_step=best_step,
                          backend='directml', updates=args.updates)
        torch.save(checkpoint, HERE / 'selected.pt')
        # Test is first opened after validation selection and checkpoint saving.
        evaluator.load_state_dict(best_state)
        test_metrics = metrics(evaluator, load_arrays('test'))
        validation_metrics = metrics(evaluator, val)
        result = dict(
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            python=sys.executable, torch=torch.__version__, version=VERSION,
            hidden=hidden, worlds=size, seed=args.seed, updates=args.updates,
            batch=128, sample_exposures=args.updates * 128,
            parameters=sum(p.numel() for p in model.parameters()),
            device=str(gpu), parameter_devices=parameter_devices,
            gradient_devices=gradient_devices,
            best_step=best_step, validation=validation_metrics, test=test_metrics,
            training_seconds=seconds,
            training_timing='includes CPU sampling/permutation, per-batch host-to-device '
                            'transfers, GPU updates, CPU validation every100 and boundary sync; '
                            'excludes loading datasets, final test and checkpoint writing',
            optimizer='tensor-equivalent AdamW lr=.002 weight_decay=.0001 float32; redundant shared output bias fixed',
            checkpoint=str(HERE / 'selected.pt'), checkpoint_tensor_device='cpu',
            selection='architecture/worlds from prior CPU validation experiment; '
                      'GPU checkpoint selected by validation KL every100; test only after selection',
            log=logs, warnings=warning_strings(seen),
        )
        result['fallback_warnings'] = fallback_warnings(result['warnings'])
        dump(HERE / 'training.json', result)
        print('gpu_complete', json.dumps({k: v for k, v in result.items() if k != 'log'}), flush=True)
        return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--selection', type=Path, default=ROUND2 / 'artifacts/experiments.json')
    ap.add_argument('--updates', type=int, default=2400)
    ap.add_argument('--benchmark-steps', type=int, default=512)
    ap.add_argument('--seed', type=int, default=20261030)
    ap.add_argument('--threads', type=int, default=4)
    ap.add_argument('--skip-benchmark', action='store_true')
    ap.add_argument('--benchmark-only', action='store_true')
    args = ap.parse_args()
    torch.set_num_threads(args.threads)
    selection = json.loads(args.selection.read_text(encoding='utf-8'))
    selected = selection['selected']
    hidden, size = selected['hidden'], selected['worlds']
    device_names = [torch_directml.device_name(i) for i in range(torch_directml.device_count())]
    index = next((i for i, name in enumerate(device_names) if '6750' in name), None)
    if index is None:
        raise RuntimeError(f'Expected RX6750 physical device unavailable: {device_names}')
    gpu = torch_directml.device(index)
    print('gpu_device', json.dumps(dict(index=index, name=device_names[index], device=str(gpu))), flush=True)
    data, val = load_arrays('train'), load_arrays('validation')
    torch.manual_seed(args.seed)
    initial = cpu_state(Scorer(hidden))
    results = {}
    if not args.skip_benchmark:
        results['benchmark'] = benchmark(hidden, initial, data, size, gpu, args)
    if not args.benchmark_only:
        results['training'] = train_selected(hidden, size, initial, data, val, gpu, args)
    messages = []
    if 'benchmark' in results:
        messages.extend(results['benchmark']['gpu']['fallback_warnings'])
    if 'training' in results:
        messages.extend(results['training']['fallback_warnings'])
    if messages:
        print('GPU FALLBACK WARNINGS:', json.dumps(messages), flush=True)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
