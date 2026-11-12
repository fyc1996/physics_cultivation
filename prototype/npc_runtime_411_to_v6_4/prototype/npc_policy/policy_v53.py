"""Multi-objective transactions with shared action facts and staged lookahead."""

from time import perf_counter

import numpy as np

from . import policy_v51 as previous
from . import policy_v5 as base
from .mind_v5 import digest,message,read_message
from .goals_v53 import OBJECTIVES
from .goals_v53 import measure,origin_for
from .policy_v52 import DecisionSpace as ParentSpace, encode as parent_encode, teacher as parent_teacher, FEATURES as PARENT_FEATURES

SCHEMA='mind-choice-features/0.5.3'
NEW=tuple('predicate_'+g for g in OBJECTIVES)+('v53_present','practice_action','theory_action','control_action','learning_left','practice_left','control_left','aligned_action','objective53_control')
FEATURES=PARENT_FEATURES+NEW
WIDTH=len(FEATURES);FEATURE_SHA=digest(FEATURES);MAX_FINAL=96


class DecisionSpace(ParentSpace):
    goal_for={'self_study':'learning.theory','use_access':'learning.theory','accept_reading':'learning.theory',
              'practice_foundation':'learning.practice','train_control':'learning.control'}
    def __init__(self,context,mind,optimized=True):
        super().__init__(context,mind,optimized)
        for option in self.legacy:
            if self.learning and option['action']['verb']=='train_control':option['goal']='learning'

    def targets(self,objective,route):
        rows=super().targets(objective,route)
        if route=='legacy' and objective.startswith('learning.'):
            rows=[t for t in rows if self.goal_for.get(self.legacy_by_key[t]['action']['verb'],objective)==objective]
        return rows

    def terms(self,objective,route,target):
        rows=super().terms(objective,route,target)
        if objective.startswith('learning.'):
            rows=[r for r in rows if self.goal_for.get(r.get('action',{}).get('verb'),objective)==objective]
        return rows


def encode(context,mind,options,optimized=True):
    parent=parent_encode(context,mind,options,optimized);view=context['observation'];p=view['practice']
    common={**{'predicate_'+g:measure(g,view,origin_for(g,view,mind.state)) for g in OBJECTIVES},'v53_present':1.,
            'learning_left':p['available_seconds']/28800,'practice_left':1-measure('learning.practice',view),
            'control_left':1-view['self']['control']/100}
    extra=np.zeros((len(options),len(NEW)),np.float32)
    for j,k in enumerate(NEW):extra[:,j]=common.get(k,0.)
    for i,o in enumerate(options):
        verb=(o.get('action') or {}).get('verb')
        practice=float(verb=='practice_foundation');theory=float(verb in ('self_study','use_access','accept_reading'));control=float(verb=='train_control')
        aligned=practice*(o['objective']=='learning.practice')+theory*(o['objective']=='learning.theory')+control*(o['objective']=='learning.control')
        for k,v in (('practice_action',practice),('theory_action',theory),('control_action',control),('aligned_action',aligned),('objective53_control',float(o['objective']=='learning.control'))):
            extra[i,NEW.index(k)]=v
    return np.concatenate((parent,extra),axis=1)


def teacher(values):
    x=np.asarray(values,np.float32);f={k:x[:,i] for i,k in enumerate(FEATURES)}
    score=parent_teacher(x[:,:len(PARENT_FEATURES)])
    idle=f['waiting']*(1-f['busy'])*(1-f['incoming'])*(1-f['pending'])
    score-=idle*(.65-.08*np.abs(np.log(np.maximum(.01,f['wait_days'])/7)))
    # Teach useful actions from known capabilities, never inject interactions.
    score+=3*f['aligned_action']*(f['theory_action']*(1-f['predicate_learning.theory'])+
              f['practice_action']*f['practice_left']+f['control_action']*f['control_left'])
    score-=f['waiting']*(1-f['busy'])*f['progress_possible']*.8
    return score.astype(np.float32)


def request(context,mind,scorer,beam=2,collect=None,profile=None,optimized=True):
    if hasattr(scorer,'begin'):scorer.begin(context,mind)
    started=perf_counter();space=DecisionSpace(context,mind,optimized);groups=[];inference=0.;encoded=0
    def evaluate(options):
        nonlocal inference,encoded
        values=encode(context,mind,options,optimized);encoded+=len(options);at=perf_counter()
        scores,predictions=yield values
        inference+=perf_counter()-at;scores=np.asarray(scores,np.float32)
        if scores.shape!=(len(options),) or not np.isfinite(scores).all():raise ValueError('mind52 invalid prediction')
        return scores,predictions
    for objective in OBJECTIVES:
        for route in space.routes(objective):
            options=[space.option(objective,route,t,dict(key=t),'object') for t in space.targets(objective,route)]
            if options:groups.append((objective,route,options))
    object_scores,_=yield from evaluate([o for _,_,options in groups for o in options]);offset=0;trace=[];full=[];term_groups=[]
    for objective,route,options in groups:
        scores=object_scores[offset:offset+len(options)];offset+=len(options)
        retained=sorted(range(len(options)),key=lambda i:(-float(scores[i]),options[i]['key']))[:beam]
        trace.append(dict(stage='object',prefix=[objective,route],options=options,scores=scores.tolist(),retained=retained,truncated=len(options)-len(retained)))
        if collect:collect(context,mind,options,stage='object',prefix=[objective,route])
        for i in retained:
            target=options[i]['target'];terms=[space.option(objective,route,target,row,'final') for row in space.terms(objective,route,target)]
            if terms:term_groups.append((objective,route,target,len(full),len(full)+len(terms)));full.extend(terms)
    scores,predictions=yield from evaluate(full)
    for objective,route,target,a,b in term_groups:
        if collect:collect(context,mind,full[a:b],stage='terms',prefix=[objective,route,target])
    order=sorted(range(len(full)),key=lambda i:(-float(scores[i]),full[i]['key'],full[i]['objective']))
    families={}
    for i in order:families.setdefault((full[i]['objective'],full[i]['route']),i)
    kept=list(families.values());kept += [i for i in order if i not in kept][:MAX_FINAL-len(kept)]
    kept=sorted(kept,key=lambda i:(full[i]['objective'],full[i]['route'],full[i]['target'],full[i]['key']))
    final=[full[i] for i in kept];final_scores=scores[kept]
    selected=min(range(len(final)),key=lambda i:(-float(final_scores[i]),final[i]['key'],final[i]['objective']))
    trace.append(dict(stage='final',options=final,scores=final_scores.tolist(),selected=selected,
        route_coverage=sorted({o['route'] for o in final}),objective_scores={g:max((float(scores[i]) for i in kept if full[i]['objective']==g),default=None) for g in OBJECTIVES},
        forecast=predictions[kept[selected]].tolist() if predictions is not None else None))
    if collect:collect(context,mind,final,stage='final',prefix=[],selected=selected)
    if profile is not None:profile.update(choice_ms=(perf_counter()-started)*1000,inference_ms=inference*1000,
                                         options_encoded=encoded,final_options=len(final))
    return final[selected],trace


def choose_batch(requests,scorer):
    """Batch independent requests. Caller must revalidate before world mutation."""
    generators=[request(c,m,scorer,**kw) for c,m,kw in requests];pending={};results=[None]*len(generators)
    for i,g in enumerate(generators):
        try:pending[i]=next(g)
        except StopIteration as done:results[i]=done.value
    while pending:
        ids=list(pending);sizes=[len(pending[i]) for i in ids];x=np.concatenate([pending[i] for i in ids])
        if hasattr(scorer,'evaluate'):scores,pred=scorer.evaluate(x)
        else:scores,pred=scorer.score(x),None
        at=0;following={}
        for i,n in zip(ids,sizes):
            try:following[i]=generators[i].send((scores[at:at+n],None if pred is None else pred[at:at+n]))
            except StopIteration as done:results[i]=done.value
            at+=n
        pending=following
    return results


def choose(context,mind,scorer,**kwargs):return choose_batch([(context,mind,kwargs)],scorer)[0]
