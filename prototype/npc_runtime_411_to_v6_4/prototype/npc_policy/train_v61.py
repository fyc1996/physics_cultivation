"""Train the v61 trainable heads on observed trajectories and controlled preferences."""
import argparse
from collections import defaultdict
import gzip
from itertools import combinations
import json
from pathlib import Path
import random
from time import perf_counter

import torch

from .checkpoint_v61 import file_hash, load, parameters, SCHEMA
from .experience_v57 import (_encode_trace, _pair_step, _reports_rows, _step_logits,
                             matched_preference, training_loss)


def read(paths, split):
    from prototype.shared_world.cultivation_runtime_v61 import binding
    from prototype.shared_world.tools.evaluate_cultivation_v57 import experience_source
    from prototype.shared_world.tools import collect_experience_v61
    reports, hashes, episodes, trajectories = [], {}, set(), set()
    for path in paths:
        path = Path(path)
        provenance = json.loads(path.with_name('report.json').read_text(encoding='utf-8'))
        meta = provenance.get('splits', {}).get(split, {})
        if (provenance.get('driver') != binding()
                or provenance.get('experience_source_sha256') != experience_source()
                or provenance.get('collector_sha256') != file_hash(collect_experience_v61.__file__)
                or meta.get('experience') != path.name
                or meta.get('experience_sha256') != file_hash(path)):
            raise ValueError('v61 experience provenance mismatch')
        with gzip.open(path, 'rt', encoding='utf-8') as stream:
            data = json.load(stream)
        if isinstance(data, dict) and 'groups' in data:
            data = [data]
        if not isinstance(data, list) or not data:
            raise ValueError('expected captured experience reports')
        for report in data:
            if report.get('split') != split or report.get('experience_source_sha256') != experience_source():
                raise ValueError('v61 trajectory source or split mismatch')
            if report['trajectory_id'] in trajectories or not report['groups']:
                raise ValueError('duplicate trajectory or empty capture')
            trajectories.add(report['trajectory_id'])
            episodes.add(report['episode_id'])
            reports.append(report)
        hashes[str(path)] = file_hash(path)
    return reports, hashes, episodes


def metrics(model, reports):
    with torch.no_grad():
        loss, evidence = training_loss(model, reports)
    if not torch.isfinite(loss).item() or not evidence['usable_rows']:
        raise ValueError('experience has no finite usable supervision')
    return dict(evidence, loss=float(loss.detach().cpu()))


@torch.no_grad()
def assess_pairs(model, reports):
    groups = defaultdict(list)
    for row in _reports_rows(reports):
        intervention = row.get('intervention') or {}
        if intervention.get('forced') and row.get('comparison'):
            groups[row['episode_id'], intervention.get('pair_id')].append(row)
    parameter = next(iter(parameters(model).values()))
    stats = defaultdict(lambda: dict(pairs=0, correct=0, ties=0))
    for rows in groups.values():
        for left, right in combinations(rows, 2):
            observed = matched_preference(left, right)
            if observed is None:
                continue
            first, second = [_encode_trace(row, parameter) for row in (left, right)]
            if first is None or second is None:
                continue
            decision = _pair_step(first[1], second[1])
            if decision is None:
                continue
            step, i, j = decision
            data = first[0]
            logits = _step_logits(model, model.condition(data), data, step)
            margin = float((logits[i]-logits[j]).detach().cpu())
            for key in ('all', left['trajectory_domain']):
                stats[key]['pairs'] += 1
                stats[key]['correct'] += int(margin*observed > 0)
                stats[key]['ties'] += int(margin == 0)
    return dict(stats)


def run(args):
    from prototype.shared_world.cultivation_runtime_v61 import binding
    import math

    torch.set_num_threads(1)
    splits = {name: read(getattr(args, name), name) for name in ('train', 'dev', 'holdout')}
    if any(splits[a][2] & splits[b][2] for a, b in (('train', 'dev'), ('train', 'holdout'), ('dev', 'holdout'))):
        raise ValueError('independent episodes overlap across the training split')
    scorer = load(args.model, width=args.width, seed=args.seed, device=args.device,
                  warm_start=args.warm_start)
    model = scorer.model
    trainable = parameters(model)
    frozen = {name: value.detach().cpu().clone() for name, value in model.named_parameters()
              if not value.requires_grad}
    optimizer = torch.optim.AdamW(trainable.values(), lr=args.learning_rate)
    baseline = {name: dict(metrics(model, reports), rankings=assess_pairs(model, reports))
                for name, (reports, _, _) in splits.items()}
    print(json.dumps(dict(baseline=baseline)), flush=True)
    source = binding()['sha256']
    versions = []
    seen_update = 0
    best = None
    grouped = {}
    for report in splits['train'][0]:
        grouped.setdefault(report['episode_id'], []).append(report)
    ids = list(grouped)
    rng = random.Random(args.seed)
    started = perf_counter()
    for epoch in range(1, args.epochs+1):
        rng.shuffle(ids)
        model.train()
        for i in range(0, len(ids), args.batch_episodes):
            batch = [report for key in ids[i:i+args.batch_episodes] for report in grouped[key]]
            optimizer.zero_grad(set_to_none=True)
            loss, evidence = training_loss(model, batch)
            if not evidence['usable_rows']:
                continue
            if not torch.isfinite(loss).item():
                raise ValueError('nonfinite loss')
            loss.backward()
            norm = torch.nn.utils.clip_grad_norm_(trainable.values(), 1., error_if_nonfinite=True)
            if float(norm) > 0:
                optimizer.step()
                seen_update += 1
        model.eval()
        dev = metrics(model, splits['dev'][0])
        versions.append(dict(epoch=epoch, updates=seen_update, dev=dev))
        print(json.dumps(versions[-1]), flush=True)
        if seen_update and (best is None or dev['loss'] < best[0]['dev']['loss']):
            best = (versions[-1], {key: value.detach().cpu().clone() for key, value in trainable.items()})
    if best is None or not math.isfinite(best[0]['dev']['loss']) or source != binding()['sha256']:
        raise ValueError('training did not produce a finite, source-bound candidate')
    with torch.no_grad():
        for key, tensor in best[1].items():
            trainable[key].copy_(tensor)
    if any(not torch.equal(frozen[key], value.detach().cpu())
           for key, value in model.named_parameters() if key in frozen):
        raise ValueError('inherited weights changed')
    selected = {name: dict(metrics(model, reports), rankings=assess_pairs(model, reports))
                for name, (reports, _, _) in splits.items()}
    args.output.mkdir(parents=True, exist_ok=False)
    tensor_path = args.output/'heads.pt'
    torch.save(best[1], tensor_path)
    metadata = dict(schema=SCHEMA, driver=source, parent=scorer.identity, width=args.width, seed=args.seed,
                    updates=best[0]['updates'], epoch=best[0]['epoch'], weights=tensor_path.name,
                    weights_sha256=file_hash(tensor_path), device=args.device,
                    warm_start=str(args.warm_start) if args.warm_start else None,
                    trainer_sha256=file_hash(__file__),
                    dataset={name: hashes for name, (_, hashes, _) in splits.items()})
    with (args.output/'manifest.json').open('x', encoding='utf-8') as stream:
        json.dump(metadata, stream, indent=2)
    checked = load(args.model, args.output/'manifest.json')
    report = dict(baseline=baseline, selected=selected, epochs=versions, total_updates=seen_update,
                  selected_updates=best[0]['updates'], inherited_equal=True, identity=checked.identity,
                  wall_seconds=perf_counter()-started)
    with (args.output/'report.json').open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
    print(json.dumps(report), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--warm-start', type=Path)
    for split in ('train', 'dev', 'holdout'):
        parser.add_argument('--'+split, nargs='+', type=Path, required=True)
    parser.add_argument('--device', default='cpu')
    parser.add_argument('--width', type=int, default=96)
    parser.add_argument('--seed', type=int, default=56006)
    parser.add_argument('--epochs', type=int, default=6)
    parser.add_argument('--batch-episodes', type=int, default=4)
    parser.add_argument('--learning-rate', type=float, default=.001)
    args = parser.parse_args(argv)
    if not 1 <= args.epochs <= 100 or not 1 <= args.batch_episodes <= 64 or not 0 < args.learning_rate <= .02:
        parser.error('invalid optimization bounds')
    if args.output.exists():
        parser.error('output already exists')
    run(args)


if __name__ == '__main__':
    main()
