"""Verify identities before publishing the compact v5.3 experiment record."""

import argparse
import json
from pathlib import Path
import re

from prototype.npc_policy.course_v53 import load
from prototype.npc_policy.model_v53 import Scorer,sha


def bundle(registration,behavior,audit,browser,controls,output):
    paths={key:Path(value) for key,value in locals().copy().items() if key!='output'}
    records={key:json.loads(path.read_text(encoding='utf8')) for key,path in paths.items()}
    training=records['registration'];scorer=Scorer(training['selected_manifest'])
    _,course=load(training['dataset'],'train');load(training['dataset'],'validation')
    for key in ('behavior','browser','controls'):
        if records[key]['model_manifest_sha256']!=scorer.identity:raise ValueError('mixed model evidence')
    if records['audit']['dataset_sha256']!=sha(Path(training['dataset'])/'manifest.json'):raise ValueError('mixed course evidence')
    if records['behavior']['evaluation_source_sha256']!=sha('prototype/shared_world/tools/evaluate_mind_v53.py'):raise ValueError('evaluation process used stale module')
    guard=records['behavior']['batch_runtime_guard']
    if guard['sha256']!=sha(guard['path']):raise ValueError('batch guard changed')
    guard_audit_path=Path('logs/mind-v53-batch-guard-audit.json')
    guard_audit=json.loads(guard_audit_path.read_text(encoding='utf8'))
    if guard_audit['model_manifest_sha256']!=scorer.identity:raise ValueError('mixed batch guard evidence')
    for path,expected in guard_audit['artifacts'].items():
        if sha(path)!=expected:raise ValueError('batch guard artifact changed')
    rerun_path=Path('logs/mind-v53-rerun-audit.json')
    rerun=json.loads(rerun_path.read_text(encoding='utf8'))
    for row in rerun['records']:
        for path,expected in zip(row['summary_paths'],row['summary_sha256']):
            if sha(path)!=expected:raise ValueError('frozen rerun summary changed')
        for name,expected in row['initial_final_state_sha256'].items():
            for root in ('logs/mind-v53-behavior-r2','logs/mind-v53-behavior-r3'):
                if sha(Path(root)/name)!=expected:raise ValueError('frozen rerun world changed')
    for name,expected in records['browser']['sources'].items():
        if sha(Path('prototype/shared_world/observer')/name)!=expected:raise ValueError('browser code changed')
    screenshot=Path(records['browser']['screenshot'])
    if sha(screenshot)!=records['browser']['screenshot_sha256']:raise ValueError('screenshot changed')
    tests={}
    for name in ('policy','world','js'):
        path=Path(f'logs/mind-v53-{name}-tests.log');body=path.read_text(encoding='utf8')
        if name=='js':
            count=re.search(r'tests (\d+)',body)
            if not re.search(r'fail 0\s',body):raise ValueError('frontend tests not passing')
        else:
            count=re.search(r'Ran (\d+) tests',body)
            if not body.rstrip().endswith('OK'):raise ValueError('python tests not passing')
        if not count:raise ValueError('missing test count')
        tests[name]=dict(count=int(count.group(1)),path=str(path),sha256=sha(path))
    splits={k:{key:value for key,value in v.items() if key!='rollouts'} for k,v in course['splits'].items()}
    result=dict(schema='mind-experiment-summary/0.5.3',date='2026-11-20',
        artifacts={k:dict(path=str(p),sha256=sha(p)) for k,p in paths.items()},
        selected_manifest=dict(path=training['selected_manifest'],sha256=scorer.identity),
        dataset=dict(path=training['dataset'],sha256=sha(Path(training['dataset'])/'manifest.json'),splits=splits),
        experiments=[{k:v for k,v in row.items() if k!='history'} for row in training['experiments']],
        audit=records['audit'],behavior=records['behavior'],browser=records['browser'],controls=records['controls'],tests=tests,
        development_source_sha256=sha('prototype/shared_world/tools/develop_mind_v53.py'),evaluation_source_sha256=sha('prototype/shared_world/tools/evaluate_mind_v53.py'),
        preregistration=dict(path='logs/mind-v53-training-preregistration-r5.json',sha256=sha('logs/mind-v53-training-preregistration-r5.json')),
        course_provenance={k:course.get(k) for k in ('generation_sources','source_adoption')},
        review=dict(path='logs/mind-v53-review.json',sha256=sha('logs/mind-v53-review.json')),
        batch_guard_audit=dict(path=str(guard_audit_path),sha256=sha(guard_audit_path)),
        frozen_rerun_audit=dict(path=str(rerun_path),sha256=sha(rerun_path)),
        runtime_entry_sources={p:sha(p) for p in ('prototype/shared_world/observer/play.py',guard['path'])},
        behavior_artifacts={str(p):dict(sha256=sha(p),bytes=p.stat().st_size) for p in sorted(paths['behavior'].parent.rglob('*')) if p.is_file()},
        default_replaced=False,full_product_acceptance=False)
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf8') as f:json.dump(result,f,indent=2,ensure_ascii=False);f.write('\n')
    print(json.dumps(dict(output=str(output),sha256=sha(output))),flush=True);return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('registration','behavior','audit','browser','controls','output'):parser.add_argument('--'+name,required=True)
    bundle(**vars(parser.parse_args()))
