"""Personal-K projection and versioned candidate rows; never accepts World."""
import hashlib
import json
import math
from dataclasses import dataclass, replace

import numpy as np

from .contracts import (Candidate, DecisionRequest, KnowledgeValue, FACT_FIELDS,
                        PREFERENCES, STRATEGIES, RESOURCES, FEATURE_SCHEMA, validate_batch)
from .candidates import build_candidates

STATES=('unknown','known','estimate','conflicted','stale','not_applicable')
SOURCES=('unknown','direct','inspection','public_notice','previous_public_notice','claim','inference','execution_feedback')
VERBS=('cultivate','process','gather','sell','teach','commission','accept','decline','wait','continue','cancel')
GOALS=tuple(sorted({s[1] for s in STRATEGIES.values()}))
MEMORY_KINDS=('Traded','CancelledByPartner','CancelledByMe','CommissionSettled','CommissionFailed',
              'LessonAccepted','Learned','Rejected','Declined','Completed','other')
REASONS=('offer_closed','seller_stock_changed','insufficient_money','workstation_full','environment_full',
         'teacher_busy','recipe_unknown','missing_inputs','stock_depleted','plan_cash_budget','plan_time_budget','other')
SCALES={name: (10000 if name=='self.progress' else 40 if name=='self.money' else
               210 if name.startswith('seats.') else 1000 if name.endswith('charcoal') else
               100 if name.endswith('binder') else 200 if name.endswith('ink') else 1)
        for name in FACT_FIELDS}


def _number(value, scale=1):
    v=float(value or 0)/scale
    return max(-16.,min(16.,math.copysign(math.log1p(abs(v))/math.log(2),v)))


def _time(value):
    return max(-365.,min(365.,float(value)/86400))


def project_request(view, preferences, request_id, options=None, goal=None, plan=None):
    if view.get('schema')!='personal-view/0.2':
        raise ValueError('unsupported personal projection source')
    me, at = view['self'],view['at']
    if me['id']!=view['actor']:
        raise ValueError('personal projection actor mismatch')
    facts={}

    def add(name,value,source,when):
        if value is None:
            facts[name]=KnowledgeValue('unknown')
        else:
            facts[name]=KnowledgeValue('stale' if when<at else 'known',value,source=source,observed_at=when)

    observed=view.get('observed_at',{})
    for key in ('money','progress','knows_ink','busy','alive'):
        add('self.'+key,me.get(key),'direct',observed.get('self',at))
    for i,resource in enumerate(RESOURCES):
        add('self.'+resource,me['inventory'][i],'direct',observed.get('self',at))
        add('stock.'+resource,view.get('stock',[None]*4)[i],'inspection',observed.get('stock',at))
    for key in ('capacity','occupied'):
        add('seats.'+key,view.get('seats',{}).get(key),'inspection',observed.get('seats',at))
    add('workstation.busy',view.get('workstation_busy'),'inspection',observed.get('workstation',at))
    # No arbitrary before snapshots, engine fractions or rule scores cross here.
    goal_snapshot=None
    if goal:
        goal_snapshot={'goal_id':goal.get('goal_id',f"goal:{me['id']}:{goal.get('decision',0)}"),
                       'kind':goal['kind'], 'status': {'awaiting_result':'active'}.get(goal['status'],goal['status']),
                       'parent_id':goal.get('parent_id'), 'known_since':goal.get('created_at',0),
                       'cause_refs':goal.get('cause_refs',[])}
    plan_snapshot=None
    if plan:
        plan_snapshot={
            'plan_id':f"plan:{me['id']}:{plan['decision']}",
            'goal_id':goal_snapshot['goal_id'] if goal_snapshot else f"goal:{me['id']}:{plan['decision']}",
            'source_request_id':plan.get('request_id',f"decision:{plan['decision']}"),
            'strategy':plan['strategy'],'steps':plan['steps'],'cursor':plan['cursor'],
            'status':plan['status'],
            'created_at':plan['created_at'],'budget':plan['budget'],'cash_spent':plan['cash_spent'],
            'blocked_reason':plan.get('blocked_reason'),'terms':None}
        if plan.get('terms'):
            from .candidates import TERMS
            plan_snapshot['terms']={k:plan['terms'][k] for k in TERMS}
    memories=[]
    # Relation summaries retain older relevant experience, not only recent feedback.
    for subject,counts in sorted(view.get('experiences',{}).items()):
        for kind,count in sorted(counts.items()):
            if count:
                memories.append({'subject_ref':f'npc-{subject}','kind':kind,
                                 'event_ref':f'experience:{subject}:{kind}', 'known_at':at,
                                 'count':count,'source':'execution_feedback'})
    for event in view.get('feedback',()):
        if event['kind']=='Rejected' and any(a['reference']==event['reference'] and a['at']==event['at']
                                             for a in view.get('attempt_feedback',())):
            continue  # exact same receipt is represented below, not double counted
        other=event['other'] if event['actor']==me['id'] else event['actor']
        if other>=0 and other!=me['id']:
            continue  # already included in the relation summary; do not count twice
        memories.append({'subject_ref':f"self-{me['id']}",'kind':event['kind'],
                         'event_ref':f"event:{event['sequence']}",'known_at':event['at'],
                         'count':1,'source':'execution_feedback'})
    for attempt in view.get('attempt_feedback',()):
        if at-attempt['at']>=86400:
            continue  # short-lived availability evidence, not permanent bad character
        memories.append({'subject_ref':f"npc-{attempt['maker']}",'kind':'Rejected',
                         'event_ref':f"receipt:{me['id']}:{attempt['reference']}:{attempt['at']}",
                         'known_at':attempt['at'],'count':1,'source':'execution_feedback'})
    options=build_candidates(view) if options is None else options
    clean=[]
    for i,c in enumerate(options):
        if isinstance(c,Candidate):
            clean.append(replace(c,id=i))
        else:
            from .candidates import TERMS
            terms={k:c['terms'][k] for k in TERMS} if c.get('terms') else None
            clean.append(Candidate(i,c['strategy'],c['goal'],c['steps'],c['budget'],terms))
    return DecisionRequest(request_id,me['id'],view['version'],at,facts,dict(preferences),
                           goal_snapshot,plan_snapshot,memories,clean,
                           view.get('ongoing',()),view.get('agreements',()),
                           notices_observed_at=observed.get('offers'))


def _row(req,c):
    d={}
    for name in FACT_FIELDS:
        f=req.fact(name)
        for state in STATES: d[f'{name}.state.{state}']=float(f.state==state)
        for source in SOURCES: d[f'{name}.source.{source}']=float(f.source==source)
        for key in ('value','lower','upper'):
            d[f'{name}.{key}']=_number(getattr(f,key),SCALES[name])
        d[f'{name}.age']=_time(req.at-f.observed_at) if f.observed_at is not None else 0.
        d[f'{name}.declared']=float(f.declared_by is not None)
        d[f'{name}.evidence_count']=_number(len(f.evidence_refs),4)
    for p in PREFERENCES:
        d[f'preference.{p}']=req.preferences.get(p,0)/100
        d[f'preference.{p}.present']=float(p in req.preferences)
    for s in STRATEGIES:
        d[f'candidate.strategy.{s}']=float(c.strategy==s)
        d[f'plan.strategy.{s}']=float(req.plan is not None and req.plan['strategy']==s)
    for kind in GOALS:
        d[f'goal.kind.{kind}']=float(req.goal is not None and req.goal['kind']==kind)
        d[f'candidate.goal.{kind}']=float(c.goal==kind)
    for status in ('dormant','active','blocked','suspended','completed','abandoned'):
        d['goal.status.'+status]=float(req.goal is not None and req.goal['status']==status)
    d['goal.present']=float(req.goal is not None)
    d['goal.parent_present']=float(req.goal is not None and req.goal['parent_id'] is not None)
    d['goal.age']=_time(req.at-req.goal['known_since']) if req.goal else 0.
    d['plan.present']=float(req.plan is not None)
    for status in ('active','blocked','submitted','completed','cancelled'):
        d['plan.status.'+status]=float(req.plan is not None and req.plan['status']==status)
    for reason in REASONS:
        actual=req.plan.get('blocked_reason') if req.plan else None
        d['plan.blocked.'+reason]=float(actual==reason or (reason=='other' and bool(actual) and actual not in REASONS))
    d['plan.elapsed']=_time(req.at-req.plan['created_at']) if req.plan else 0.
    d['plan.cash_remaining']=_number(req.plan['budget']['cash']-req.plan['cash_spent'],40) if req.plan else 0.
    d['plan.time_remaining']=_time(req.plan['budget']['seconds']-req.at+req.plan['created_at']) if req.plan else 0.
    d['plan.cursor']=req.plan['cursor']/len(req.plan['steps']) if req.plan else 0.
    d['candidate.budget.cash']=_number(c.budget['cash'],40)
    d['candidate.budget.seconds']=_time(c.budget['seconds'])
    for verb in VERBS:
        d['candidate.verb.'+verb]=sum(s['verb']==verb for s in c.steps)/6
        d['plan.remaining.'+verb]=sum(s['verb']==verb for s in req.plan['steps'][req.plan['cursor']:])/6 if req.plan else 0.
    for item,unit in enumerate((1000,100,1,200)):
        for verb in ('gather','sell'):
            d[f'candidate.{verb}.quantity.{item}']=_number(sum(s.get('quantity',0) for s in c.steps if s['verb']==verb and s.get('item')==item),unit)
        d[f'quote.item.{item}']=float(c.terms is not None and c.terms['item']==item)
    d['candidate.price']=_number(sum(s.get('price',0) for s in c.steps),40)
    d['candidate.wait']=_time(sum(s.get('quantity',0) for s in c.steps if s['verb']=='wait'))
    for kind in ('sell','commission','teach'):
        d['quote.kind.'+kind]=float(c.terms is not None and c.terms['kind']==kind)
    d['quote.present']=float(c.terms is not None)
    d['quote.price']=_number(c.terms['price'],40) if c.terms else 0.
    d['quote.quantity']=_number(c.terms['quantity'],(1000,100,1,200)[c.terms['item']]) if c.terms else 0.
    d['quote.remaining']=_time(c.terms['expires']-req.at) if c.terms else 0.
    d['notices.observation_present']=float(req.notices_observed_at is not None)
    d['notices.age']=_time(req.at-req.notices_observed_at) if req.notices_observed_at is not None else 0.
    # Candidate binding is only used to retrieve personally known relation summaries.
    subject=f"npc-{c.terms['maker']}" if c.terms else None
    for kind in MEMORY_KINDS:
        for scope in ('all','partner'):
            count=sum(m['count'] for m in req.memories if (scope=='all' or m['subject_ref']==subject) and
                      (m['kind']==kind or (kind=='other' and m['kind'] not in MEMORY_KINDS)))
            d[f'memory.{scope}.{kind}']=_number(count,4)
    for kind in ('cultivate','process','gather','learn','wait'):
        jobs=[j for j in req.ongoing if j['kind']==kind]
        d['ongoing.'+kind]=float(bool(jobs))
        d['ongoing.remaining.'+kind]=max((_time(j['due']-req.at) for j in jobs),default=0.)
    for role in ('pupil','teacher'):
        d['ongoing.role.'+role]=float(any(j.get('role')==role for j in req.ongoing))
    for kind in ('commission','teach'):
        for role in ('maker','taker'):
            agreements=[a for a in req.agreements if a['kind']==kind and a[role]==req.actor_id]
            d[f'agreement.{kind}.{role}.count']=_number(len(agreements),4)
            d[f'agreement.{kind}.{role}.price']=_number(sum(a['price'] for a in agreements),40)
    return d


def feature_spec():
    # Generated once from the same versioned schema. No data-fitted statistics.
    from .contracts import PolicyManifest
    dummy=DecisionRequest('schema-only',0,1,0,{}, {},None,None,(),
        (Candidate(0,'wait','review_later',({'verb':'wait','quantity':3600},),{'cash':0,'seconds':172800}),))
    names=tuple(_row(dummy,dummy.candidates[0]))
    metadata={'schema':FEATURE_SCHEMA,'names':names,'fact_scales':SCALES,
              'numeric':'signed log2(1+abs(value/scale)) clipped [-16,16]',
              'time':'world seconds /86400 clipped [-365,365]',
              'fitted_statistics':'none; authored unit scales only','ids':'bindings only'}
    metadata['sha256']=hashlib.sha256(json.dumps(metadata,sort_keys=True).encode()).hexdigest()
    return metadata


SPEC=feature_spec()
FEATURE_NAMES=SPEC['names']


def encoding_manifest(base):
    return replace(base,feature_schema=FEATURE_SCHEMA,feature_count=len(FEATURE_NAMES))


@dataclass(frozen=True)
class EncodedBatch:
    features: np.ndarray
    offsets: np.ndarray
    mask: np.ndarray
    bindings: tuple


def encode_requests_reference(requests,manifest):
    validate_batch(requests,manifest)
    if manifest.feature_schema!=FEATURE_SCHEMA or manifest.feature_count!=len(FEATURE_NAMES):
        raise ValueError('feature layout mismatch')
    rows,offsets,bindings=[],[0],[]
    for req in requests:
        for c in req.candidates:
            values=_row(req,c)
            rows.append([values[n] for n in FEATURE_NAMES])
        offsets.append(len(rows))
        bindings.append((req.request_id,req.actor_id,req.k_version,tuple(c.id for c in req.candidates)))
    x=np.asarray(rows,dtype=np.float32).reshape((-1,len(FEATURE_NAMES)))
    return EncodedBatch(x,np.asarray(offsets,dtype=np.int64),np.ones(len(rows),dtype=bool),tuple(bindings))


_VARIABLE_NAMES=tuple(n for n in FEATURE_NAMES if n.startswith(('candidate.','quote.','memory.partner.')))
_VARIABLE_COLUMNS=np.asarray([FEATURE_NAMES.index(n) for n in _VARIABLE_NAMES])


def _candidate_features(c,partners,at):
    d={}
    for s in STRATEGIES:d['candidate.strategy.'+s]=float(c.strategy==s)
    for g in GOALS:d['candidate.goal.'+g]=float(c.goal==g)
    d['candidate.budget.cash']=_number(c.budget['cash'],40)
    d['candidate.budget.seconds']=_time(c.budget['seconds'])
    for v in VERBS:d['candidate.verb.'+v]=sum(s['verb']==v for s in c.steps)/6
    for i,unit in enumerate((1000,100,1,200)):
        for v in ('gather','sell'):
            d[f'candidate.{v}.quantity.{i}']=_number(sum(s.get('quantity',0) for s in c.steps if s['verb']==v and s.get('item')==i),unit)
        d[f'quote.item.{i}']=float(c.terms is not None and c.terms['item']==i)
    d['candidate.price']=_number(sum(s.get('price',0) for s in c.steps),40)
    d['candidate.wait']=_time(sum(s.get('quantity',0) for s in c.steps if s['verb']=='wait'))
    for k in ('sell','commission','teach'):d['quote.kind.'+k]=float(c.terms is not None and c.terms['kind']==k)
    d['quote.present']=float(c.terms is not None)
    d['quote.price']=_number(c.terms['price'],40) if c.terms else 0.
    d['quote.quantity']=_number(c.terms['quantity'],(1000,100,1,200)[c.terms['item']]) if c.terms else 0.
    d['quote.remaining']=_time(c.terms['expires']-at) if c.terms else 0.
    known=partners.get(f"npc-{c.terms['maker']}",{}) if c.terms else {}
    for k in MEMORY_KINDS:d['memory.partner.'+k]=_number(known.get(k,0),4)
    return d


def encode_requests(requests,manifest):
    validate_batch(requests,manifest)
    if manifest.feature_schema!=FEATURE_SCHEMA or manifest.feature_count!=len(FEATURE_NAMES):
        raise ValueError('feature layout mismatch')
    total=sum(len(r.candidates) for r in requests)
    x=np.empty((total,len(FEATURE_NAMES)),np.float32);offsets=[0];bindings=[]
    for req in requests:
        lo=offsets[-1];hi=lo+len(req.candidates)
        common=_row(req,req.candidates[0])
        x[lo:hi]=np.asarray([common[n] for n in FEATURE_NAMES],np.float32)
        partners={}
        for memory in req.memories:
            counts=partners.setdefault(memory['subject_ref'],{})
            kind=memory['kind'] if memory['kind'] in MEMORY_KINDS else 'other'
            counts[kind]=counts.get(kind,0)+memory['count']
        for i,c in enumerate(req.candidates):
            varying=_candidate_features(c,partners,req.at)
            x[lo+i,_VARIABLE_COLUMNS]=[varying[n] for n in _VARIABLE_NAMES]
        offsets.append(hi)
        bindings.append((req.request_id,req.actor_id,req.k_version,tuple(c.id for c in req.candidates)))
    return EncodedBatch(x,np.asarray(offsets,np.int64),np.ones(total,dtype=bool),tuple(bindings))
