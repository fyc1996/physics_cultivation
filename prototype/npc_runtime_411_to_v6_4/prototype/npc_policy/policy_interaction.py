"""Candidate protocol for conditional consent, using the frozen v55 feature encoding."""
from collections import defaultdict
from copy import deepcopy
from time import perf_counter

import numpy as np

from . import goals_v55 as goals
from . import policy_v54 as old
from .mind_v5 import digest
from .policy_v55 import encode, goal_features


def options(context,mind,*,new_interactions=True,selected_goal=None):
    if selected_goal is None:
        rows,audit=old.options(context,mind,new_interactions=new_interactions)
    else:
        rows=[];objective=selected_goal['objective'];truncated=0
        if objective in goals.OLD:
            space=old.ParentSpace(context,mind)
            for route in space.routes(objective):
                for target in space.targets(objective,route):
                    terms=space.terms(objective,route,target)
                    if len(terms)>12:
                        truncated+=len(terms)-12;terms=[terms[i] for i in np.linspace(0,len(terms)-1,12,dtype=int)]
                    for term in terms:
                        row=space.option(objective,route,target,term,'final');row['domain']='legacy';rows.append(row)
        if new_interactions:
            from .social_choices_v54 import social_options
            rows.extend(social_options(context,mind))
        audit=dict(goal_first=True,terms_truncated=truncated,goal_conditioned_primitives=True)
    rows=deepcopy(rows)
    if new_interactions and context['observation'].get('society'):
        from .choices_interaction import options as social_options
        rows.extend(social_options(context,mind))
    purposes=mind.state['personal_goals']
    if not purposes:raise ValueError('observe before generating actions')
    seen=set();result=[]
    for row in rows:
        goal=selected_goal if selected_goal is not None else goals.for_row(row,purposes)
        row['goal_id']=goal['id']
        action=row['action'];terms=action['terms']
        key=digest(dict(action=action,goal=goal['id']))
        if key in seen:continue
        seen.add(key);row['key']=key;result.append(row)
    for goal in purposes:
        if selected_goal is not None and goal['id']!=selected_goal['id']:continue
        if goal['status'] in ('abandoned','completed'):continue
        for operation in ('defer','abandon'):
            action=dict(verb='wait',terms=dict(seconds=3600))
            result.append(dict(key=digest((goal['id'],operation)),goal='relationships',objective=goal['objective'],
                goal_id=goal['id'],domain='self',route=operation,target='self',operation=operation,action=action,
                facts54=dict(exit=1.,wait=1.,time=1/24),dependencies=[]))
    if selected_goal is not None:
        result=[r for r in result if r['goal_id']==selected_goal['id']]
        if not any(r['action']['verb']=='wait' and not r.get('operation') for r in result):
            result.append(dict(key=digest((selected_goal['id'],'continue_wait')),goal='relationships',
                objective=selected_goal['objective'],goal_id=selected_goal['id'],domain='self',route='wait',target='self',
                action=dict(verb='wait',terms=dict(seconds=86400)),facts54=dict(wait=1.,time=1.),dependencies=[]))
    # Limit redundant complete branches per semantic route/object, retaining
    # distinct verbs/response choices and all independent goals.
    buckets=defaultdict(list)
    for row in result:
        a=row['action'];buckets[(row['goal_id'],row['route'],row.get('target'),a['verb'],a['terms'].get('decision'))].append(row)
    result=[r for values in buckets.values() for r in values[:8]]
    return result,dict(parent=audit,generated=len(rows),unique=len(seen),encoded=len(result))


def choose(context,mind,scorer,*,collect=None,new_interactions=True):
    started=perf_counter()
    purposes=[g for g in mind.state['personal_goals'] if g['status'] not in ('abandoned','completed')]
    if not purposes:purposes=list(mind.state['personal_goals'])
    gx=goal_features(context,mind,purposes);gs=np.asarray(scorer.score_goals(gx),np.float32)
    if gs.shape!=(len(purposes),) or not np.isfinite(gs).all():raise ValueError('mind55 goal scores')
    chosen_goal=purposes[int(np.argmax(gs))]
    goal_done=perf_counter()
    rows,audit=options(context,mind,new_interactions=new_interactions,selected_goal=chosen_goal)
    if not rows:raise ValueError('empty personal decision space')
    # Waiting remains an available plan for every chosen goal, even if its
    # currently known physical routes are blocked.
    candidates=[r for r in rows if r['goal_id']==chosen_goal['id']]
    wait=next((r for r in rows if r['action']['verb']=='wait'),None)
    if wait and not any(r['action']['verb']=='wait' for r in candidates):
        wait=deepcopy(wait);wait['goal_id']=chosen_goal['id'];wait['key']=digest(dict(wait=chosen_goal['id'],action=wait['action']));candidates.append(wait)
    encoded=perf_counter();x=encode(context,mind,candidates);scoring=perf_counter()
    scores=np.asarray(scorer.score(x),np.float32)
    if scores.shape!=(len(candidates),) or not np.isfinite(scores).all():raise ValueError('mind55 plan scores')
    index=int(np.argmax(scores));selected=candidates[index]
    trace=[dict(stage='personal_goal',selected_goal=chosen_goal['id'],options=deepcopy(purposes),scores=gs.tolist()),
        dict(stage='final',selected=index,scores=scores.tolist(),options=candidates,audit=audit,
             timing_ms=dict(goal_network=(goal_done-started)*1000,options=(encoded-goal_done)*1000,
                            encoding=(scoring-encoded)*1000,network=(perf_counter()-scoring)*1000))]
    if collect:collect(context,mind,candidates,x,scores,index)
    return selected,trace
