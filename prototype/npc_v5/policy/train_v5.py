"""Independent DirectML fine-tuning, capacity comparison and old-ability regression."""

import argparse
import json
from pathlib import Path
import time
import warnings

import numpy as np
import torch

from .dataset_v5 import load, dump
from .model_v5 import inherit, sha, bindings, PARENT
from .policy_v5 import WIDTH, FEATURE_SHA, SCHEMA
from .model import policy_loss
from .train import metrics, cpu_state
from .unified_backend_v4 import Scorer as ParentScorer
from prototype.policy_learning.round2.gpu.optimizer import TensorAdamW


def run(dataset, output):
    import torch_directml

    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    sources = bindings()
    training, course = load(dataset, 'train')
    validation, _ = load(dataset, 'validation')
    course_sha = sha(Path(dataset) / 'manifest.json')
    old_count = course['splits']['validation']['inherited']
    baseline = ParentScorer(PARENT)
    old_hits = []
    for offset in range(0, old_count, 128):
        end = min(old_count, offset + 128)
        features = validation['x'][offset:end, :, :148]
        scores = baseline.score(features.reshape(-1, 148)).reshape(end - offset, 24)
        picked = np.where(validation['mask'][offset:end], scores, -1e4).argmax(-1)
        old_hits.extend(validation['acceptable'][np.arange(offset, end), picked].tolist())
    old_rate = float(np.mean(old_hits))
    experiments = []
    device = torch_directml.device(0)
    for hidden in ((64, 32), (128, 64)):
        name = 'x'.join(map(str, hidden)) + '-seed611'
        model, parent = inherit(list(hidden), 611)
        probe = validation['x'][:32].copy()
        probe[:, :, 148:] = 0
        with torch.no_grad():
            old = baseline.model(torch.from_numpy(probe[:, :, :148]))
            migrated = model(torch.from_numpy(probe))
            torch.testing.assert_close(old, migrated, atol=1e-6, rtol=1e-5)
        model.to(device)
        optimizer = TensorAdamW(model.parameters(), lr=.001, weight_decay=.0001)
        rng = np.random.default_rng(1073)
        started = time.perf_counter()
        history = []
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter('always')
            for update in range(2000):
                ids = rng.integers(0, len(training['x']), size=128)
                features, probability, mask = (torch.from_numpy(training[key][ids]).to(device)
                                               for key in ('x', 'p', 'mask'))
                optimizer.zero_grad(set_to_none=True)
                loss = policy_loss(model(features), probability, mask)
                loss.backward()
                optimizer.step()
                if (update + 1) % 250 == 0:
                    measured = float(loss.detach().cpu())
                    history.append(dict(update=update + 1, loss=measured))
                    print(f'{name}: {update + 1}/2000 loss={measured:.5f}', flush=True)
        fallback = [str(item.message) for item in captured if 'fall' in str(item.message).lower()
                    or 'not currently supported' in str(item.message).lower()]
        if fallback:
            raise RuntimeError('unsupported GPU operation: ' + '; '.join(fallback))
        parameters = sorted({str(parameter.device) for parameter in model.parameters()})
        gradients = sorted({str(parameter.grad.device) for parameter in model.parameters() if parameter.grad is not None})
        optimizer_devices = sorted({str(value.device) for state in optimizer.state.values()
                                    for value in state.values() if isinstance(value, torch.Tensor)})
        if parameters != [str(device)] or gradients != [str(device)] or optimizer_devices != [str(device)]:
            raise RuntimeError('training tensors not resident on requested GPU')
        gpu_scores = model(torch.from_numpy(validation['x'][:8]).to(device)).detach().cpu().numpy()
        model.cpu().eval()
        with torch.no_grad():
            cpu_scores = model(torch.from_numpy(validation['x'][:8])).numpy()
        if not np.allclose(gpu_scores, cpu_scores, atol=2e-4, rtol=2e-4):
            raise RuntimeError('GPU CPU inference parity failed')
        inherited = {key: value[:old_count] for key, value in validation.items()}
        new = {key: value[old_count:] for key, value in validation.items()}
        old_metrics, new_metrics = metrics(model, inherited, 'cpu'), metrics(model, new, 'cpu')
        weights = output / f'{name}.pt'
        torch.save(dict(schema='mind-checkpoint/0.5', state_dict=cpu_state(model),
                        feature_sha256=FEATURE_SHA, dataset_sha256=course_sha), weights)
        metadata = dict(schema='mind-checkpoint/0.5', feature_schema=SCHEMA,
                        feature_sha256=FEATURE_SHA, width=WIDTH, hidden=list(hidden),
                        checkpoint=weights.name, checkpoint_sha256=sha(weights), dataset_sha256=course_sha,
                        sources=sources, **parent, actual_device=str(device),
                        device_name=torch_directml.device_name(0).rstrip('\x00'),
                        parameter_devices=parameters, gradient_devices=gradients, optimizer_devices=optimizer_devices,
                        initialization_seed=611, updates=2000, minibatch_seed=1073,
                        parent_metrics=old_metrics, new_metrics=new_metrics,
                        old_baseline_hit=old_rate, history=history,
                        wall_seconds=time.perf_counter() - started,
                        max_inference_parity_error=float(np.abs(gpu_scores - cpu_scores).max()),
                        parameters=sum(parameter.numel() for parameter in model.parameters()))
        metadata['offline_gate_pass'] = new_metrics['acceptable_hit'] >= .90 and old_metrics['acceptable_hit'] >= old_rate - .03
        manifest = output / f'{name}.manifest.json'
        dump(manifest, metadata)
        experiments.append(dict(manifest=str(manifest), **metadata))
    if bindings() != sources or sha(Path(dataset) / 'manifest.json') != course_sha:
        raise ValueError('training sources or course changed during optimization')
    admitted = [row for row in experiments if row['offline_gate_pass']]
    selected = max(admitted, key=lambda row: (row['new_metrics']['acceptable_hit'], -row['parameters'])) if admitted else None
    registration = dict(schema='mind-training/0.5', status='PASS' if admitted else 'OFFLINE_GATE_FAILED',
                         dataset=str(dataset), dataset_sha256=course_sha, sources=sources,
                         selected_manifest=selected['manifest'] if selected else None,
                         selection='development new multi-solution accuracy subject to old regression <=3pp; smaller on ties',
                         experiments=experiments, default_replaced=False, blind_worlds_used_for_selection=False)
    dump(output / 'registration.json', registration)
    print(json.dumps(dict(status=registration['status'], selected=registration['selected_manifest'])), flush=True)
    return registration


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    run(args.dataset, args.output)
