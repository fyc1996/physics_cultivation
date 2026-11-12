"""Reproducible clean-world sampling after the v3 causal review fixes."""
import argparse
import hashlib
import json
from pathlib import Path

from .dataset import collect_episode,pack_episodes,source_hashes,dump
from .aggregate import MixtureBackend
from .contracts import PolicyManifest
from .encoding import encoding_manifest
from .teacher import CURRENT_RUBRIC


def generate_clean(config,current,historical,output):
    out=Path(output)
    if out.exists() and any(out.iterdir()):raise ValueError('clean dataset output exists')
    out.mkdir(parents=True,exist_ok=True)
    cfg=json.loads(Path(config).read_text(encoding='utf-8'));dump(out/'config.snapshot.json',cfg)
    episodes=[]
    for split in ('train','validation'):
        grid=cfg['generation_rules'][split]
        for i,(group,seed) in enumerate(zip(cfg['world_groups'][split],cfg['seed_pools'][split])):
            c={k:grid[k][i%len(grid[k])] for k in ('populations','scarcity','preference_shift','message_delay')}
            c['population']=c.pop('populations')
            c.update(group=group,seed=seed,split=split,rounds=24,output=str(out/'episodes'/group),archive_source=True)
            policy=MixtureBackend(current,historical,seed+901)
            try:r=collect_episode(c,policy)
            finally:policy.close()
            if r['status']!='complete' or r['correctness_errors']:raise ValueError('clean episode failed')
            episodes.append(r)
            print(json.dumps({'event':'clean_v3_episode','group':group,'decisions':r['decisions']}),flush=True)
    pins=source_hashes();binding='shared-world/0.3:'+hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest()
    base=PolicyManifest.from_dict(cfg['policy_manifest'])
    manifest=encoding_manifest(PolicyManifest(binding,base.content_binding))
    result=pack_episodes(episodes,out,manifest,relabel=True)
    dump(out/'generation.json',{'purpose':'clean v3 corpus after review fixes','root_history_isolation':True,
        'world_schema':'shared-world/0.3','blind_opened':False,'old_datasets_used':False,
        'behavior_current_model':str(current),'behavior_historical_model':str(historical),
        'actual_label_rubric':CURRENT_RUBRIC,'original_config_is_seed_pool_baseline':True})
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--config',required=True);p.add_argument('--current',required=True)
    p.add_argument('--historical',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();generate_clean(a.config,a.current,a.historical,a.output)
