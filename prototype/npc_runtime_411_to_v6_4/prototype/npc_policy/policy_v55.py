"""Goal-first neural choice over typed, personally known plans and terms."""
from collections import defaultdict
from copy import deepcopy
from math import log1p
from time import perf_counter
import numpy as np
from . import policy_v54 as old
from . import goals_v55 as goals
from .mind_v5 import digest

WIDTH=504
FEATURE_SHA=digest(dict(parent=old.FEATURE_SHA,width=WIDTH,goals=goals.KINDS,version='mind55/4-goal-conditioned-primitives'))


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
        from .choices_v55 import options as social_options
        rows.extend(social_options(context,mind))
    purposes=mind.state['personal_goals']
    if not purposes:raise ValueError('observe before generating actions')
    seen=set();result=[]
    for row in rows:
        goal=selected_goal if selected_goal is not None else goals.for_row(row,purposes)
        row['goal_id']=goal['id']
        action=row['action'];terms=action['terms']
        # Typed quantities derive from the person's own budget; counterpart
        # willingness and hidden funds are never used to construct the request.
        if action['verb']=='social_propose' and terms['kind'] in ('borrow','loan'):
            ceiling=max(1,min(10000,goal['budget']['money']))
            t=terms['terms'];t['amount']=max(1,min(ceiling,t['amount']+ceiling//4))
            t['duration']=min(360*86400,max(86400,goal['budget']['seconds']//4))
            row.setdefault('facts54',{})['income']=0. # Liability offsets principal.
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


def memory_features(mind,row,view):
    x=np.zeros(32,np.float32);events=mind.recall(row['goal_id'],row.get('target'))
    for i,event in enumerate(events[-4:]):
        offset=i*6;x[offset]=1.;x[offset+1]=float(event['accepted'] is True)
        x[offset+2]=float(event['accepted'] is False);x[offset+3]=min(1,(view['at']-event['at'])/86400)
        x[offset+4]=float(event['route']==row['route']);x[offset+5]=float(event.get('target')==row.get('target'))
    relation=mind.state['relation_facets'].get(row.get('target'),{})
    x[24:27]=[relation.get(k,0.) for k in ('reliability','competence','benevolence')]
    x[27]=min(1,len(relation.get('evidence',[]))/16)
    x[28]=float(mind.repeated(row['action'],view['at']))
    x[29]=min(1,len(mind.state['responsibilities'])/8)
    x[30]=float(any(e.get('reason') for e in events));x[31]=min(1,len(events)/8)
    return x


def object_features(context,mind,row):
    view=context['observation'];terms=row['action']['terms'];t=terms.get('terms',terms);facts=row.get('facts',row.get('facts54',{}))
    society=view.get('society',{});contract=None
    if 'proposal' in terms:
        contract=next((p for p in society.get('proposals',[]) if p['id']==terms['proposal']),None)
    if 'agreement' in terms:
        contract=next((g for g in society.get('agreements',[]) if g['id']==terms['agreement']),None)
    if contract:t=terms.get('terms',contract['terms'])
    debt=next((o for o in view.get('interactions',{}).get('obligations',[]) if o['id']==terms.get('obligation')),None)
    x=np.zeros(32,np.float32)
    for i,key in enumerate(('amount','fee','price','quantity','duration','seconds','share','contribution')):
        value=t.get(key,0);x[i]=min(2,log1p(max(0,value))/12) if isinstance(value,(int,float)) else 0
    if 'initiator_units' in t:
        initiator=(contract or {}).get('roles',{}).get('initiator',view['actor'])
        x[6]=(t['initiator_units'] if initiator==view['actor'] else 4-t['initiator_units'])/4
    x[8]=(1. if t.get('teacher')==view['actor'] else -1.) if t.get('teacher') else float(row.get('target') not in (None,'self',view['actor']))
    for i,key in enumerate(('progress','information','income','cost','risk','help','commitment','fulfillment','prerequisite','own_need','time','uncertainty')):
        x[9+i]=float(facts.get(key,0))
    x[21]={'proc.binder':-1.,'proc.medium1':1.,'compost':2.}.get(t.get('recipe'),0.)
    due=(debt or contract or {}).get('due')
    x[22]=max(-2,min(2,(due-view['at'])/86400)) if due is not None else 0.
    x[23]=float(bool(view.get('active_work')))
    x[24]=min(2,(debt.get('remaining',0)/40 if debt else view['self']['money']/100))
    x[25]=float(terms.get('decision')=='decline');x[26]=float(terms.get('decision')=='counter')
    x[27]=float(row['action']['verb']=='wait');x[28]=float(row['action']['verb'].endswith('work'))
    x[29]=float(row.get('operation')=='abandon');x[30]=float(t.get('recipe') in society.get('skills',[]));x[31]=float(row.get('operation')=='defer')
    return x


def encode(context,mind,rows):
    x=np.zeros((len(rows),WIDTH),np.float32)
    if not rows:return x
    # Keep the frozen parent's exact representation. New verbs/domains use
    # ordinary generic action facts, never integer encodings of entity IDs.
    parent_rows=deepcopy(rows)
    for r in parent_rows:
        if r.get('domain') not in old.DOMAINS:r['domain']='self'
    x[:,:408]=old.encode(context,mind,parent_rows)
    by_id={g['id']:g for g in mind.state['personal_goals']};view=context['observation']
    for i,row in enumerate(rows):
        x[i,408:440]=goals.features(by_id[row['goal_id']],view,mind.state)
        x[i,440:472]=memory_features(mind,row,view)
        x[i,472:]=object_features(context,mind,row)
    return x


def goal_features(context,mind,goals_list=None):
    return np.asarray([goals.features(g,context['observation'],mind.state)
                       for g in (goals_list if goals_list is not None else mind.state['personal_goals'])],np.float32)


class Teacher:
    source='BOOTSTRAP_GOAL_PREFERENCE_V55'
    identity=None
    def score_goals(self,g):
        g=np.asarray(g);wealth,cultivation,integrity,reciprocity,autonomy,reputation,survival,affiliation=g[:,24:32].T
        preferences=np.stack((cultivation,cultivation,cultivation,(wealth+cultivation)/2,wealth,
            affiliation,survival,cultivation,cultivation,reciprocity,affiliation,autonomy,integrity),axis=1)
        preference=(g[:,:13]*preferences).sum(1)
        return (1-g[:,13])*(.5+preference)+1.5*g[:,15]+(.3+integrity)*g[:,17]+.2*g[:,14]
    def score(self,x):
        x=np.asarray(x);base=old.bootstrap_scores(x[:,:408]);o=x[:,472:]
        return base+2*o[:,9]+.4*o[:,10]-2*x[:,468]-.1*o[:,19]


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
