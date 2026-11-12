"""Verify identities before publishing the compact v5.2 experiment record."""

import argparse
import json
from pathlib import Path
import re

from prototype.npc_policy.course_v52 import load
from prototype.npc_policy.model_v52 import Scorer,sha


def bundle(registration,behavior,audit,browser,controls,output):
    paths={key:Path(value) for key,value in locals().copy().items() if key!='output'}
    records={key:json.loads(path.read_text(encoding='utf8')) for key,path in paths.items()}
    training=records['registration'];scorer=Scorer(training['selected_manifest'])
    _,course=load(training['dataset'],'train');load(training['dataset'],'validation')
    for key in ('behavior','browser','controls'):
        if records[key]['model_manifest_sha256']!=scorer.identity:raise ValueError('mixed model evidence')
    if records['audit']['dataset_sha256']!=sha(Path(training['dataset'])/'manifest.json'):raise ValueError('mixed course evidence')
    for name,expected in records['browser']['sources'].items():
        if sha(Path('prototype/shared_world/observer')/name)!=expected:raise ValueError('browser code changed')
    screenshot=Path(records['browser']['screenshot'])
    if sha(screenshot)!=records['browser']['screenshot_sha256']:raise ValueError('screenshot changed')
    tests={}
    for name in ('policy','world','js'):
        path=Path(f'logs/mind-v52-{name}-tests.txt');body=path.read_text(encoding='utf8')
        if name=='js':
            count=re.search(r'tests (\d+)',body)
            if not re.search(r'fail 0\s',body):raise ValueError('frontend tests not passing')
        else:
            count=re.search(r'Ran (\d+) tests',body)
            if not body.rstrip().endswith('OK'):raise ValueError('python tests not passing')
        if not count:raise ValueError('missing test count')
        tests[name]=dict(count=int(count.group(1)),path=str(path),sha256=sha(path))
    splits={k:{key:value for key,value in v.items() if key!='rollouts'} for k,v in course['splits'].items()}
    result=dict(schema='mind-experiment-summary/0.5.2',date='2026-11-20',
        artifacts={k:dict(path=str(p),sha256=sha(p)) for k,p in paths.items()},
        selected_manifest=dict(path=training['selected_manifest'],sha256=scorer.identity),
        dataset=dict(path=training['dataset'],sha256=sha(Path(training['dataset'])/'manifest.json'),splits=splits),
        experiments=[{k:v for k,v in row.items() if k!='history'} for row in training['experiments']],
        audit=records['audit'],behavior=records['behavior'],browser=records['browser'],controls=records['controls'],tests=tests,
        default_replaced=False,full_product_acceptance=False)
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf8') as f:json.dump(result,f,indent=2,ensure_ascii=False);f.write('\n')
    print(json.dumps(dict(output=str(output),sha256=sha(output))),flush=True);return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('registration','behavior','audit','browser','controls','output'):parser.add_argument('--'+name,required=True)
    bundle(**vars(parser.parse_args()))
