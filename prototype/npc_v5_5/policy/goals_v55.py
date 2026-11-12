"""Personal desired states formed from K before any action is selected."""
from copy import deepcopy
from math import log1p
import numpy as np
from .goals_v53 import measure as old_measure,OBJECTIVES as OLD
from .mind_v5 import TRAITS,VALUES

KINDS=OLD+('learning.skill','cooperation.produce','organization.belong','exploration.discover','agreement.resolve')
WIDTH=32


def net_assets(view):
    debt=sum(o.get('remaining',0) for o in view.get('interactions',{}).get('obligations',[])
             if o.get('debtor')==view['actor'] and o.get('status') not in ('settled','cancelled','failed','released')
             and (o.get('kind') in ('loan','borrow','debt') or o.get('kind')=='service' and o.get('completed_at') is not None))
    return view['self']['money']-debt


def amount(objective,view):
    society=view.get('society',{})
    if objective=='resources.money':return net_assets(view)
    if objective in OLD:return old_measure(objective,view)
    if objective=='learning.skill':return len(society.get('skills',[]))
    if objective=='cooperation.produce':
        inventory={r['id']:r['quantity'] for r in view['inventory']};delivered={}
        for agreement in society.get('agreements',[]):
            if agreement.get('kind')!='cooperation':continue
            for output in agreement.get('outputs',[]):
                if output.get('owner')==view['actor']:
                    delivered[output['lot']]=min(output['quantity'],inventory.get(output['lot'],0))
        return sum(delivered.values())
    if objective=='organization.belong':return sum(o.get('member',False) for o in society.get('organizations',[]))
    if objective=='exploration.discover':return len(society.get('known_places',society.get('places',[])))
    if objective=='agreement.resolve':
        return -sum(o.get('remaining',0) for o in view.get('interactions',{}).get('obligations',[])
                    if o.get('debtor')==view['actor'] and o.get('status') not in ('settled','cancelled','failed','released'))
    return 0.


def plans(objective,view):
    """K-only methods/dependencies; alternatives are offered, never executed here."""
    actor=view['actor'];society=view.get('society',{});skills=society.get('skills',view.get('supply',{}).get('recipes',[]))
    def plan(route,steps,dependencies=(),uncertain=False):
        return dict(route=route,steps=steps[:3],dependencies=list(dependencies),uncertain=uncertain)
    if objective=='resources.materials':
        return [plan('produce',['obtain_inputs','make'],['skill:proc.medium1'] if 'proc.medium1' not in skills else [],'proc.medium1' not in skills),
                plan('exchange',['inquire','buy_request'],['counterparty_consent'],True),
                plan('commission',['inquire','social_propose','await_actual_delivery'],['provider_consent','provider_work'],True)]
    if objective=='learning.skill':
        return [plan('learn',['inquire','society_propose','society_work'],['teacher_consent','shared_work_time'],True),
                plan('teach',['society_propose','society_work'],['student_consent','shared_work_time'],True)]
    if objective=='cooperation.produce':
        return [plan('cooperate',['inquire','society_propose','society_work'],['both_material_baskets','both_work_consents'],True)]
    if objective=='organization.belong':return [plan('participate',['travel','organization_join'],['public_membership_rule'])]
    if objective=='exploration.discover':return [plan('explore',['travel','observe'],['adjacent_path']),plan('investigate',['inquire','inform'],['message_delivery'],True)]
    if objective=='agreement.resolve':
        return [plan('fulfill',['repay'],[o['id'] for o in view.get('interactions',{}).get('obligations',[])
                 if o.get('debtor')==actor and o.get('remaining',0)>0]),
                plan('renegotiate',['social_propose','await_independent_response'],['creditor_consent'],True)]
    if objective.startswith('learning.'):return [plan('study',['obtain_access','perform_learning'],['known_learning_source'],True)]
    if objective=='growth.advance':return [plan('prepare',['obtain_materials','start_with_lots','await_actual_outcome'],['physical_readiness','held_inputs'])]
    if objective=='recovery.restore':return [plan('recover',['recover','wait'],['available_capacity'])]
    return [plan('arrange',['observe','choose_action'],[],True)]


def refresh(state,view):
    now=view['at'];goals=state['personal_goals'];existing={g['objective'] for g in goals}
    objectives=list(OLD)
    society=view.get('society',{})
    if society:objectives+=list(KINDS[len(OLD):-1])
    if any(o.get('debtor')==view['actor'] and o.get('remaining',0)>0 for o in view.get('interactions',{}).get('obligations',[])):
        objectives.append('agreement.resolve')
    for objective in objectives:
        if objective in existing:continue
        initial=amount(objective,view)
        if objective in OLD and objective!='resources.money':target=1.
        elif objective=='agreement.resolve':target=0.
        elif objective=='organization.belong':target=1.
        else:target=initial+(10 if objective=='resources.money' else 1)
        # A satisfied need stays dormant; it is not re-created after every receipt.
        goals.append(dict(id=state['actor']+'.purpose.'+objective,objective=objective,
            status='dormant',since=now,baseline=initial,progress=0.,decisions=0,
            desired_state=dict(predicate=objective,target=target),basis=dict(at=now,kind='personal_observation',value=initial),
            budget=dict(money=max(0,view['self']['money']//3),seconds=30*86400),dependencies=[],
            blocked_reason=None,retry_trigger=dict(kind='new_evidence_or_state'),completion_evidence=[]))
    for goal in goals:
        if goal['status']=='abandoned':continue
        goal['plans']=plans(goal['objective'],view)
        value=amount(goal['objective'],view);origin=goal['baseline'];target=goal['desired_state']['target']
        progress=max(0.,min(1.,(value-origin)/max(1e-6,target-origin))) if target>origin else float(value>=target)
        before=(goal['status'],goal['progress']);goal['progress']=progress
        if value>=target:
            goal['status']='completed'
            if not goal['completion_evidence']:
                goal['completion_evidence']=[dict(at=now,kind='personal_observation',value=value,predicate=goal['objective'])]
        elif goal['status']=='completed':
            # Maintenance predicates can become unsatisfied again, with actual evidence.
            goal['status']='dormant';goal['completion_evidence']=[]
        if before!=(goal['status'],progress):
            state['goal_history']=(state['goal_history']+[dict(at=now,goal=goal['id'],status=goal['status'],progress=progress,kind='observation')])[-256:]


def signals(goal,view,state):
    """Goal-relevant opportunities/deadlines from delivered personal K only."""
    objective=goal['objective'];actor=view['actor'];now=view['at'];society=view.get('society',{})
    kinds={'learning.skill':{'teaching'},'cooperation.produce':{'cooperation'},
           'resources.materials':{'service','help','barter'},'learning.theory':{'permission','resource_use'},
           'resources.money':{'gift','loan','borrow'},'agreement.resolve':{'extend','settlement','compensation'}}.get(objective,set())
    proposals=list(society.get('proposals',[]))+list(view.get('interactions',{}).get('proposals',[]))
    received=[p for p in proposals if p.get('kind') in kinds and p.get('status')=='open'
              and p.get('to')==actor and p.get('expires',now+1)>now]
    count=float(len(received));deadlines=[p['expires'] for p in received if p.get('expires') is not None]
    agreements=[g for g in society.get('agreements',[]) if g.get('kind') in kinds and g.get('status') in ('accepted','waiting','working')]
    count+=len(agreements)
    deadlines.extend(g['due'] for g in agreements if g.get('due') is not None)
    topic={'learning.skill':'skills','resources.materials':'inventory','cooperation.produce':'work','resources.money':'money'}.get(objective)
    evidence={}
    for e in state.get('social_evidence',[]):
        if e.get('topic')==topic and e.get('subject')!=actor and now-e.get('at',now)<=2*86400:
            evidence[e.get('subject')]=e
    if topic=='skills':
        own=set(society.get('skills',[]))
        count+=sum(bool(set(e.get('value',{}).get('recipes',[]))-own) for e in evidence.values() if isinstance(e.get('value'),dict))
    elif topic is not None:count+=len(evidence)
    if objective=='organization.belong':count+=sum(o.get('vacancies',0)>0 and not o.get('member') for o in society.get('organizations',[]))
    if objective=='exploration.discover':
        count+=sum(o.get('kind')=='travel' and o.get('place') not in state.get('visited_places',[]) for o in society.get('opportunities',[]))
    if objective=='agreement.resolve':
        owed=[o for o in view.get('interactions',{}).get('obligations',[]) if o.get('debtor')==actor and o.get('remaining',0)>0]
        count+=len(owed);deadlines.extend(o['due'] for o in owed if o.get('due') is not None)
    urgency=max((2. if due<=now else 1/(1+(due-now)/86400) for due in deadlines),default=0.)
    return min(2.,log1p(count)/log1p(8)),urgency


def features(goal,view,state):
    x=np.zeros(WIDTH,np.float32);objective=goal['objective']
    if objective in KINDS:x[KINDS.index(objective)]=1
    x[13]=goal['progress'];x[14]=float(goal['status']=='active')
    x[15],x[17]=signals(goal,view,state)
    x[16]=min(2,max(0,goal['desired_state']['target']-amount(objective,view))/10)
    x[18:32]=[state['traits'][k]/100 for k in TRAITS]+[state['values'][k]/100 for k in VALUES]
    return x


def for_row(row,goals):
    objective=row['objective'];domain=row.get('domain','legacy');verb=row['action']['verb']
    if objective in KINDS:preferred=objective
    elif domain=='information':
        preferred={'skills':'learning.skill','inventory':'resources.materials','money':'resources.money',
                   'work':'cooperation.produce'}.get(row['action']['terms'].get('topic'),'relationships.exchange')
    elif domain=='organization':preferred='organization.belong'
    elif domain=='cooperation':preferred='cooperation.produce'
    elif domain=='agreement' or verb in ('repay','remind'):preferred='agreement.resolve'
    elif domain=='relationship':preferred='relationships.exchange'
    elif domain=='facility':preferred='learning.theory'
    elif domain=='service':preferred='resources.materials'
    else:preferred='resources.money'
    return next((g for g in goals if g['objective']==preferred),goals[0])
