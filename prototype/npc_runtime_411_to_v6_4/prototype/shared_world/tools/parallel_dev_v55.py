"""Resumable independent v55 dev cases; never trains or expands into blind worlds."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import json
import multiprocessing as mp
import os
from pathlib import Path
from uuid import uuid4

from prototype.npc_policy.model_v55 import Scorer, resolve
from prototype.shared_world.tools import evaluate_mind_v55 as e

TOOL = 'prototype/shared_world/tools/parallel_dev_v55.py'
SEEDS = tuple(range(97000, 97004))


def _atomic(path, value):
    temporary = path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)


def _configuration(models, seeds, population, decisions, seconds, wall_seconds, jobs):
    e._bounds(decisions, seconds, wall_seconds)
    if (not 2 <= len(models) <= 8 or not seeds or len(set(seeds)) != len(seeds)
            or any(type(s) is not int or s not in SEEDS for s in seeds)
            or type(population) is not int or not 2 <= population <= 32
            or type(jobs) is not int or not 1 <= jobs <= 4):
        raise ValueError('2..8 models, unique dev seeds97000..97003, population2..32, jobs1..4 required')
    audit = e.source_audit()
    if TOOL in audit['model_sources']: raise ValueError('independent runner must be excluded from model sources')
    entries = []
    for path in models:
        path = resolve(path).resolve(); scorer = Scorer(path, device='cpu'); meta = scorer.metadata
        entries.append(dict(manifest=str(path), model=scorer.identity, width=meta['hidden_width'], seed=meta['seed'],
                            checkpoint=str(path.parent/meta['checkpoint']), checkpoint_sha256=meta['checkpoint_sha256']))
    if len({m['model'] for m in entries}) != len(entries): raise ValueError('distinct actual manifests required')
    return dict(schema='mind-parallel-dev/0.5.5', models=entries, seeds=list(seeds), population=population,
                decisions=decisions, seconds=seconds, wall_seconds=float(wall_seconds), jobs=jobs,
                forecast_limit=8, evaluation_binding=audit, runner_sha256=e.course.sha(__file__))


def _check(config, index):
    m = config['models'][index]
    if (e.source_audit() != config['evaluation_binding'] or e.course.sha(__file__) != config['runner_sha256']
            or e.course.sha(m['manifest']) != m['model']
            or e.course.sha(m['checkpoint']) != m['checkpoint_sha256']):
        raise ValueError('config/model/source/evaluator/runner changed during evaluation')


def _worker(config, index, seed, directory):
    from prototype.shared_world.social_v55 import SocialWorld
    import torch
    e._cpu(); directory = Path(directory)
    report = dict(config_sha256=e.course.digest(config), model=config['models'][index]['model'], seed=seed,
                  status='incomplete', pid=os.getpid(), start_method=mp.get_start_method(), torch_threads=torch.get_num_threads())
    _atomic(directory/'case-report.json', report)
    try:
        _check(config, index); scorer = Scorer(config['models'][index]['manifest'], device='cpu')
        world = SocialWorld.fixture(count=config['population'], seed=seed, rooms=max(2, config['population']//4),
                                    practice_source=True, notice_delay=300, redistribute=True)
        result, _, _, _ = e._save_run(directory, 'run', world, scorer,
            **{k: config[k] for k in ('decisions', 'seconds', 'wall_seconds', 'forecast_limit')})
        _check(config, index)
        report.update(status='complete', measurement=result)
        report['report_sha256'] = e.course.digest(report)
    except Exception as error:
        report.update(status='incomplete', error=f'{type(error).__name__}: {error}')
    _atomic(directory/'case-report.json', report)


def _validate(directory, config, index, seed):
    path = directory/'case-report.json'
    if not path.exists(): return None
    report = json.loads(path.read_text(encoding='utf-8'))
    if (report.get('config_sha256') != e.course.digest(config) or report.get('seed') != seed
            or report.get('model') != config['models'][index]['model']):
        raise ValueError(f'case config/model mismatch: {path}')
    if report.get('status') == 'incomplete': return None
    if (report.get('status') != 'complete' or report.get('report_sha256') !=
            e.course.digest({k: v for k, v in report.items() if k != 'report_sha256'})):
        raise ValueError(f'case report integrity: {path}')
    result = report['measurement']; files = result['artifacts']
    if set(files) != {'trace', 'initial', 'final'}: raise ValueError('case artifact set')
    for item in files.values():
        name = item['path']
        if Path(name).name != name or not (directory/name).is_file() or e.course.sha(directory/name) != item['sha256']:
            raise ValueError(f'case artifact integrity: {directory/name}')
    initial, final = [e.course.read_gzip(directory/files[k]['path']) for k in ('initial', 'final')]
    elapsed = final['runtime']['world']['now']-initial['runtime']['world']['now']
    if (any(s['model'] != report['model'] or e.course.digest(s) != result[k+'_checkpoint_sha256']
            for k, s in (('initial', initial), ('final', final)))
            or result['evaluation_binding'] != config['evaluation_binding'] or result['elapsed_seconds'] != elapsed
            or not 0 <= elapsed <= config['seconds'] or result['requested_seconds'] != config['seconds']
            or result['full_horizon'] != (elapsed == config['seconds'])):
        raise ValueError('case checkpoint/elapsed/source integrity')
    with gzip.open(directory/files['trace']['path'], 'rt', encoding='utf-8') as stream:
        rows = [json.loads(line) for line in stream]
    if len(rows) != result['decisions'] or any(r['model'] != report['model'] or
            r['evaluation_binding'] != e.course.digest(config['evaluation_binding']) for r in rows):
        raise ValueError('case trace count/model/source integrity')
    return report


def _attempt(root, config, index, seed):
    base = root/'cases'/f'{index:02d}-{seed}'; base.mkdir(parents=True, exist_ok=True)
    attempts = sorted(base.glob('retry-*'))
    if attempts:
        directory = attempts[-1]; report = _validate(directory, config, index, seed)
        if report is not None: return directory, report
        path = directory/'case-report.json'
        previous = json.loads(path.read_text(encoding='utf-8')) if path.exists() else dict(
            config_sha256=e.course.digest(config), model=config['models'][index]['model'], seed=seed)
        previous.update(status='incomplete', incomplete_reason='preserved before retry')
        _atomic(path, previous)
    directory = base/f'retry-{len(attempts):04d}'; directory.mkdir()
    return directory, None


def _selection(runs):
    eligible = [r for r in runs if r['eligible']]
    ordered = sorted(eligible, key=lambda r: (-r['full_horizon_totals']['utility'],
        -r['full_horizon_totals']['goal_progress'], r['width'], r['seed'], r['model']))
    return dict(eligible=[r['model'] for r in eligible], selected=ordered[0]['model'] if ordered else None,
        ranking=[dict(model=r['model'], **r['full_horizon_totals']) for r in ordered],
        criterion='eligible only after every requested world reaches full horizon; actual full-horizon utility then goal progress')


def _summarize(root, config, cases):
    complete = [c for c in cases if c['status'] == 'complete']
    common = {str(s): min((c['measurement']['elapsed_seconds'] for c in complete if c['seed'] == s), default=None)
              for s in config['seeds']}
    runs = []
    for index, model in enumerate(config['models']):
        scorer = Scorer(model['manifest'], device='cpu')
        worlds = [dict(c) for c in complete if c['model'] == model['model']]
        eligible = len(worlds) == len(config['seeds']) and all(c['measurement']['full_horizon'] for c in worlds)
        for case in worlds:
            directory = root/case['case_dir']; files = case['measurement']['artifacts']
            initial = e.course.read_gzip(directory/files['initial']['path']); trace = directory/files['trace']['path']
            elapsed = common[str(case['seed'])]
            case['same_horizon'] = e.matched_metrics(initial, trace, elapsed, scorer)
            case['full_horizon_metrics'] = (case['same_horizon'] if elapsed == config['seconds'] else
                e.matched_metrics(initial, trace, config['seconds'], scorer)) if eligible else None
        total = lambda key: {k: sum(c[key]['totals'][k] for c in worlds) for k in ('utility', 'goal_progress', 'net_assets')}
        runs.append(dict(model, worlds=worlds, eligible=eligible, same_horizon_totals=total('same_horizon'),
                         full_horizon_totals=total('full_horizon_metrics') if eligible else None))
        _check(config, index)
    return dict(config=config, complete=len(complete) == len(config['models'])*len(config['seeds']),
        cases=cases, runs=runs, common_elapsed_seconds=common, selection=_selection(runs),
        blind_seeds_used=False, default_replaced=False, acceptance_claim=False)


def develop(models, output, *, seeds=SEEDS, population=8, decisions=6000, seconds=e.DAY, wall_seconds=120., jobs=4):
    """Reuse validated finished cases; retry preserved incomplete attempts only."""
    e._cpu(); config = _configuration(models, seeds, population, decisions, seconds, wall_seconds, jobs)
    root = Path(output); path = root/'run-config.json'
    if path.exists():
        if json.loads(path.read_text(encoding='utf-8')) != config: raise ValueError('resume config mismatch; use a new output directory')
    else:
        if root.exists() and any(root.iterdir()): raise ValueError('nonempty output has no resume config')
        root.mkdir(parents=True, exist_ok=True); _atomic(path, config)
    cases, pending = [], []
    for index in range(len(models)):
        for seed in config['seeds']:
            directory, report = _attempt(root, config, index, seed)
            if report is None: pending.append((index, seed, directory))
            else: cases.append(dict(report, case_dir=str(directory.relative_to(root))))
    def progress():
        cases.sort(key=lambda c: (c['model'], c['seed']))
        _atomic(root/'progress.json', dict(complete=False, config_sha256=e.course.digest(config), cases=cases,
                                         requested_cases=len(models)*len(seeds)))
    progress()
    if pending:
        with ProcessPoolExecutor(max_workers=jobs, mp_context=mp.get_context('spawn')) as pool:
            futures = {pool.submit(_worker, config, i, s, str(d)): (i, s, d) for i, s, d in pending}
            for future in as_completed(futures):
                index, seed, directory = futures[future]
                try: future.result()
                except Exception as error:
                    if not (directory/'case-report.json').exists():
                        _atomic(directory/'case-report.json', dict(status='incomplete', seed=seed,
                            model=config['models'][index]['model'], config_sha256=e.course.digest(config), error=str(error)))
                report = _validate(directory, config, index, seed)
                if report is None: report = json.loads((directory/'case-report.json').read_text(encoding='utf-8'))
                cases.append(dict(report, case_dir=str(directory.relative_to(root)))); progress()
                print(json.dumps(dict(seed=seed, model=report['model'], status=report['status'], persisted_cases=len(cases))), flush=True)
    report = _summarize(root, config, cases)
    _atomic(root/'report.json', report); _atomic(root/'progress.json', report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models', nargs='+', required=True)
    parser.add_argument('--output', required=True, help='new or matching resumable output directory')
    parser.add_argument('--seeds', nargs='+', type=int, choices=SEEDS, default=SEEDS)
    for name, default in (('population', 8), ('decisions', 6000), ('seconds', e.DAY), ('jobs', 4)):
        parser.add_argument('--'+name, type=int, default=default)
    parser.add_argument('--wall-seconds', type=float, default=120.)
    report = develop(**vars(parser.parse_args(argv)))
    print(json.dumps(report['selection']), flush=True)
    return 0 if report['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
