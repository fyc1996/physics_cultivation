"""Explicit adapter to the frozen D5 scheduling/audit engine, one information World."""
import argparse
import copy
import json
from pathlib import Path
import random
import numpy as np

from . import validate_g1_policy as engine
from prototype.npc_policy.g1_backend import Scorer as LegacyScorer
from prototype.npc_policy.g1_information_backend import Scorer
from prototype.npc_policy import g1_information_policy as policy
from prototype.npc_policy.g1_information_dataset import bindings,unknown_actors,sha
from prototype.shared_world.g1_information import World
from prototype.shared_world.g1_execution import MEDIUM

ORIGINAL_DECIDE=engine.decide
ORIGINAL_FACTORY=engine.make_world
ORIGINAL_SOURCES=engine.runtime_sources
SCENARIO='unknown'
RULE_MODE='legacy'


def sources():return {**ORIGINAL_SOURCES(),**bindings(),__file__:sha(__file__)}


def load_model(path):
    m=json.loads(Path(path).read_text(encoding='utf-8'))
    return Scorer(path) if m.get('schema')=='g1-information-checkpoint/0.1' else LegacyScorer(path)


def make_world(count,seed,scarcity):
    base,prefs=ORIGINAL_FACTORY(count,seed,scarcity);state=base.state;rng=random.Random(seed+400000)
    if SCENARIO=='mixed':
        for lot in state['lots'].values():
            if lot['item']!=MEDIUM:continue
            roll=rng.randrange(100)
            if roll<5:lot['effective']=False
            elif roll<10:lot['expires']=state['now']-1;lot['label_made_at']=state['now']
            elif roll<15:lot['label_made_at']=None
    state['information_scenario']=SCENARIO
    return World.from_initial_state(state,base.native,unknown_labels=unknown_actors(state)),prefs


def decide(view,pref,plan,backend):
    legacy=backend is not None and backend.metadata.get('schema')=='g1-checkpoint/0.1'
    if legacy or (backend is None and RULE_MODE=='legacy'):
        chosen,record=ORIGINAL_DECIDE(view,pref,plan,backend)
        record['controller']='legacy_D5_with_public_explicit_binding'
        if chosen['action'] and chosen['action'][0]=='start':
            entries=policy.select_inputs(view,True)
            if not entries:raise ValueError('legacy requested start without public material binding')
            chosen=copy.deepcopy(chosen);chosen['action']=('start',dict(inputs=entries,**chosen['action'][1]))
            record['explicit_binding']=entries
        return chosen,record
    candidates=policy.options(view,pref,plan)
    brief=[{k:c[k] for k in ('kind','action','review','status')} for c in candidates]
    if backend is None:
        p,_=policy.targets(view,pref,plan,candidates);selected=int(np.argmax(p));source='RULE_PROCUREMENT_BASELINE'
        record=dict(source=source,controller='information_K_rule',candidates=brief,selected=selected)
    elif len(candidates)==1:
        selected=0;record=dict(source='PROGRAM_TERMINAL',controller='information_policy',candidates=brief,selected=0,features=[],scores=[])
    else:
        x=policy.encode(view,pref,plan,candidates);scores=backend.score(x);selected=int(np.argmax(scores))
        record=dict(source='G1_NEURAL_POLICY',controller='information_policy',feature_schema=policy.SCHEMA,
            candidates=brief,selected=selected,features=x.tolist(),scores=scores.tolist())
    chosen=copy.deepcopy(candidates[selected])
    if chosen['action'] and chosen['action'][0]=='start_with_lots':
        chosen['action']=('start',chosen['action'][1]) # explicit alias for engine's consumed-lot instrumentation
        record['execution_alias']='start_with_lots->start(inputs), identical chosen material'
    return chosen,record


def configure():
    engine.World=World;engine.Scorer=load_model;engine.make_world=make_world;engine.decide=decide
    engine.runtime_sources=sources;engine.project=lambda view,erasure:view
    engine.SCHEMA=policy.SCHEMA+'/scenario='+SCENARIO+'/rule='+RULE_MODE


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--model')
    p.add_argument('--seed',type=int,default=54101);p.add_argument('--count',type=int,choices=(16,32,500),default=500)
    p.add_argument('--scarcity',type=int,choices=(1,2,4),default=1);p.add_argument('--days',type=int,default=400)
    p.add_argument('--scenario',choices=('unknown','mixed'),default='unknown');p.add_argument('--rule-mode',choices=('legacy','information'),default='legacy')
    p.add_argument('--resume');a=p.parse_args();a.erase_dates=False;SCENARIO=a.scenario;RULE_MODE=a.rule_mode
    configure();engine.run(a)
