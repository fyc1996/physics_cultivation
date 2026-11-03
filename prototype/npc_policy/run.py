"""No-player shared-world entry; default population500, CPU/GPU selectable."""
import argparse
import json
from pathlib import Path

from .dataset import dump
from .evaluate import evaluate_suite


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--model',help='defaults to checkpoint model on resume, otherwise sp1-v2')
    p.add_argument('--population',type=int,default=500)
    p.add_argument('--seed',type=int,default=17001)
    p.add_argument('--hours',type=int,default=24)
    p.add_argument('--scarcity',type=int,default=4)
    p.add_argument('--backend',choices=['cpu','gpu','auto'],default='auto')
    p.add_argument('--selection-mode',choices=['argmax-v1','exact-tie-v1'],help='experimental exact ties; omitted on resume inherits')
    p.add_argument('--policy-seed',type=int,help='independent personal policy counter stream seed')
    p.add_argument('--feedback-profile',choices=['legacy-v1','receipt-v1'],help='fresh529 models default to precise receipts; explicit legacy means unknown; resume inherits')
    p.add_argument('--generation-profile',choices=['legacy-v1','independent-t0-v1'],help='versioned legal T0; omitted on resume inherits')
    p.add_argument('--output',required=True)
    p.add_argument('--resume',help='episode directory containing checkpoint.latest.json')
    p.add_argument('--checkpoint-interval-hours',type=int,default=24)
    p.add_argument('--wall-limit-seconds',type=float,default=1800)
    p.add_argument('--stop-after-hours',type=int,help='controlled interruption for recovery verification')
    p.add_argument('--branch-on-change',action='store_true',help='record an explicit source/model branch under the same root history')
    a=p.parse_args()
    if a.hours<=0 or a.population<2:raise ValueError('positive hours and population>=2 required')
    resume_meta=None
    if a.resume:
        from .recovery import read_checkpoint
        resume_meta,_=read_checkpoint(a.resume)
    model=a.model or (resume_meta['configuration'].get('model_manifest_path') if resume_meta else None)
    if not model and resume_meta:raise ValueError('legacy checkpoint has no model reference; supply --model and use its original compatible build')
    model=model or 'prototype/npc_policy/checkpoints/sp1-v2/manifest.json'
    backend=a.backend
    if backend=='auto':
        deployment=Path(model).parent/'deployment.json'
        backend=json.loads(deployment.read_text(encoding='utf-8'))['preferred_backend'] if deployment.exists() else 'cpu'
        if resume_meta:backend=resume_meta['configuration'].get('backend',backend)
    cfg={'population':a.population,'seed':a.seed,'scarcity':a.scarcity,'rounds':a.hours,
         'group':f'play-{a.seed}','split':'deployment','backend':backend,'archive_source':True,
         'output':a.output,'rss_budget_mib':8192,'wall_limit_seconds':a.wall_limit_seconds,
         'checkpoint_interval_hours':a.checkpoint_interval_hours}
    if a.branch_on_change:cfg['allow_execution_branch']=True
    if a.selection_mode is not None:cfg['selection_mode']=a.selection_mode
    if a.policy_seed is not None:cfg['policy_seed']=a.policy_seed
    if a.feedback_profile is not None:cfg['feedback_profile']=a.feedback_profile
    if a.generation_profile is not None:cfg['generation_profile']=a.generation_profile
    if a.resume:
        from .recovery import read_checkpoint
        meta=resume_meta
        for key in ('population','seed','scarcity','group','split','preference_shift','message_delay'):
            if key in meta['configuration']:cfg[key]=meta['configuration'][key]
        cfg['resume_from']=str(Path(a.resume).resolve())
    if a.stop_after_hours is not None:cfg['stop_after_hours']=a.stop_after_hours
    result=evaluate_suite(model,[cfg])[0]
    dump(Path(a.output)/'result.json',result)
    print(json.dumps({'population':cfg['population'],'backend':backend,'status':result['episode']['status'],
                      'network_people':result['audit']['network_people'],'errors':result['audit']['errors']},ensure_ascii=False))
    if not result['audit']['stage_pass']:raise SystemExit(2)


if __name__=='__main__':main()
