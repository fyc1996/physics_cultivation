"""Bundle checksummed v5.1 training, actual behavior and browser evidence."""

import argparse
import json
from pathlib import Path

from prototype.npc_policy.course_v51 import load
from prototype.npc_policy.model_v51 import Scorer,sha


def bundle(registration,behavior,audit,browser,controls,output):
    paths={key:Path(value) for key,value in locals().copy().items() if key!='output'}
    artifacts={key:json.loads(path.read_text(encoding='utf-8')) for key,path in paths.items()}
    training=artifacts['registration'];scorer=Scorer(training['selected_manifest'])
    _,course=load(training['dataset'],'train');load(training['dataset'],'validation')
    for key in ('behavior','browser','controls'):
        if artifacts[key]['model_manifest_sha256']!=scorer.identity:raise ValueError('mixed experiment evidence')
    if artifacts['audit']['dataset_sha256']!=sha(Path(training['dataset'])/'manifest.json'):raise ValueError('audit course mismatch')
    for name,expected in artifacts['browser']['sources'].items():
        if sha(Path('prototype/shared_world/observer')/name)!=expected:raise ValueError('browser sources changed')
    screenshot=Path(artifacts['browser']['screenshot'])
    if sha(screenshot)!=artifacts['browser']['screenshot_sha256']:raise ValueError('browser screenshot changed')
    splits={}
    for split,summary in course['splits'].items():
        splits[split]={k:v for k,v in summary.items() if k!='rollouts'}
        splits[split]['learning_completed_branches']=sum(row['theory_seconds']>0 for row in summary['rollouts'])
    result=dict(schema='mind-experiment-summary/0.5.1',date='2026-11-20',
        artifacts={k:dict(path=str(path),sha256=sha(path)) for k,path in paths.items()},
        selected_manifest=dict(path=training['selected_manifest'],sha256=scorer.identity),
        dataset=dict(path=training['dataset'],sha256=sha(Path(training['dataset'])/'manifest.json'),splits=splits),
        experiments=[{k:v for k,v in e.items() if k!='history'} for e in training['experiments']],
        audit=artifacts['audit'],behavior=artifacts['behavior'],browser=artifacts['browser'],controls=artifacts['controls'],
        default_replaced=False,full_product_acceptance=False)
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8') as stream:json.dump(result,stream,indent=2,ensure_ascii=False);stream.write('\n')
    print(json.dumps(dict(output=str(output),sha256=sha(output))),flush=True)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ('registration','behavior','audit','browser','controls','output'):parser.add_argument('--'+field,required=True)
    bundle(**vars(parser.parse_args()))
