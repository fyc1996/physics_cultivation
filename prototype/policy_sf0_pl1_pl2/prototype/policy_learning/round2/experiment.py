"""PL2: K-only conflict fixtures, observed experience and frozen Core execution."""
import copy
import ctypes as ct
import json
import math
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
sys.path.insert(0,str(BASE))
import policy as v1
kv,value=v1.kv,v1.value
VERSION='SF0-PL2.0.0'
EXTRA=[('observed_late_count',4),('observed_on_time_count',4),('observed_payment_failure',4),
       ('known_other_claim_in',240),('known_other_claim_duration',120),('practice_deadline_in',240),('knowledge_age',240)]
FIELDS=v1.FIELDS+EXTRA
DIM=3+7*len(FIELDS)
FAMILIES=('balanced','urgent','income','promise','history','false_budget','uncertain','competition','boundary')


def make_scenario(seed,family=None):
    r=random.Random(seed)
    s=v1.scenario(seed)
    family=family or FAMILIES[seed%len(FAMILIES)]
    p=s['personal']
    s.update(family=family,other_claim_at=-1,other_claim_duration=60,prior_loans=0,
             practice_deadline=s['work_at']+45 if s['work_at']>=0 else 240)
    if family=='urgent':
        s.update(work_at=r.choice([5,10,20,30]),fee=r.choice([2,4,8]),deposit=r.choice([8,12,16]),duration=r.choice([60,120,180]))
        p.update(goal_practice=kv(r.randrange(80,101)),goal_income=kv(r.randrange(20,81)),goal_help=kv(r.randrange(31)))
    elif family=='income':
        s.update(work_at=r.choice([-1,240,360]),own_money=r.choice([0,2,5]),fee=r.choice([2,4,8]))
        p.update(goal_income=kv(r.randrange(80,101)),goal_practice=kv(r.randrange(31)),reserve_money=kv(30))
    elif family in ('promise','competition'):
        s.update(work_at=r.choice([-1,240,360]),other_claim_at=r.choice([30,50,80,120]),
                 other_claim_duration=r.choice([40,60,90]),fee=r.choice([2,4,8]),duration=r.choice([40,60,120,180]))
        p['integrity']=kv(r.randrange(70,101))
    elif family=='history':
        s.update(work_at=-1,prior_loans=r.choice([1,2]),borrower_money=100,
                 return_delay=r.choice([0,20,60]),hidden_crack=0)
        p['trust']=kv(state='unknown')
    elif family=='false_budget':
        s.update(borrower_money=r.choice([0,3,6]),fee=r.choice([2,4,8]),deposit=r.choice([8,12,16]))
        p['borrower_budget']=kv(r.choice([20,40]),'estimated')
    elif family=='uncertain':
        p['trust']=kv(r.choice([-60,0,60]),r.choice(v1.STATES),r.choice([True,False]))
        p['return_estimate']=kv(r.choice([0,20,60]),r.choice(['unknown','estimated','conflicted']))
    elif family=='boundary':
        s.update(work_at=r.choice([4,43,44,45,63,64,65,123,124,125]),
                 duration=r.choice([20,39,40,41,59,60,61,120]),deposit=r.choice([0,9,10,11,16]))
    s['practice_deadline']=s['work_at']+45 if s['work_at']>=0 else 240
    if s['other_claim_at']>=0:
        p['commitment_in']=kv(s['other_claim_at']-1)
    else:
        p['commitment_in']=kv(state='not_applicable')
    return s


def library():
    dll=ct.CDLL(str(ROOT/'build/policy_native.dll'))
    dll.pl_create.restype=ct.c_void_p
    dll.pl_destroy.argtypes=[ct.c_void_p]
    dll.pl_reset.argtypes=[ct.c_void_p,ct.c_int,ct.c_longlong,*([ct.c_int]*4),*([ct.c_longlong]*3)]
    for name in ('pl_observe','pl_debug'):
        getattr(dll,name).argtypes=[ct.c_void_p];getattr(dll,name).restype=ct.c_char_p
    dll.pl_step.argtypes=[ct.c_void_p,ct.c_int,*([ct.c_longlong]*3)]
    dll.pl_request.argtypes=[ct.c_void_p,*([ct.c_longlong]*3)]
    dll.pl_save.argtypes=[ct.c_void_p,ct.c_wchar_p]
    dll.pl_advance.argtypes=[ct.c_void_p,ct.c_longlong]
    dll.pl_claim.argtypes=[ct.c_void_p,ct.c_longlong,ct.c_longlong];dll.pl_claim.restype=ct.c_longlong
    return dll


class Environment(v1.Environment):
    def __init__(self):
        self.dll=library();self.handle=self.dll.pl_create();self.spec=None;self.start=0;self._allowed=None
        self.claim_delivered_at=None

    def reset(self,s):
        self.claim_delivered_at=None
        return super().reset(s)

    def observe(self):
        view=super().observe()
        raw=json.loads(self.dll.pl_observe(self.handle));k=view['knowledge']
        late,ontime=raw['late_count'],raw['on_time_count']
        k['observed_late_count']=kv(late);k['observed_on_time_count']=kv(ontime)
        k['observed_payment_failure']=kv(raw['payment_failures'])
        if late+ontime:
            k['return_estimate']=kv(raw['observed_lateness']/(late+ontime),'estimated')
            old=value(self.spec['personal']['trust'])
            k['trust']=kv(max(-100,min(100,old+5*ontime-25*late)),'estimated')
        fulfilled=self.claim_delivered_at is not None and self.claim_delivered_at>=0
        at=-1 if fulfilled else self.spec['other_claim_at']
        if fulfilled:
            k['commitment_in']=kv(state='not_applicable');k['obligation_count']=kv(0)
        k['known_other_claim_in']=kv(at-view['now']) if at>=0 else kv(state='not_applicable')
        k['known_other_claim_duration']=kv(self.spec['other_claim_duration']) if at>=0 else kv(state='not_applicable')
        k['practice_deadline_in']=kv(self.spec['practice_deadline']-view['now']) if self.spec['work_at']>=0 else kv(state='not_applicable')
        k['knowledge_age']=kv(view['now']-self.start)
        for name in [x[0] for x in EXTRA]+(['trust','return_estimate'] if late+ontime else []):
            k[name].update(observed_at=view['now'],evidence_refs=['own_completed_loan_observation' if name.startswith('observed_') or name in ('trust','return_estimate') else 'self_known_schedule'])
        view['version']=VERSION
        return view

    def candidates(self): return candidates(self.observe())

    def step(self,c):
        if self._allowed=='consumed' or c not in self.candidates():raise ValueError('stale/forged candidate')
        if not self.dll.pl_step(self.handle,('decline','accept','counter').index(c['kind']),c['fee'],c['deposit'],c['duration']):
            raise RuntimeError('native step failed')
        self._allowed='consumed'
        return self.observe()

    def advance(self,at):
        if not self.dll.pl_advance(self.handle,int(at)):raise RuntimeError('advance failed')
        return self.observe()

    def finish(self):
        if self.spec['other_claim_at']>=0 and self.claim_delivered_at is None:
            self.claim_delivered_at=int(self.dll.pl_claim(self.handle,self.spec['other_claim_at'],self.spec['other_claim_duration']))
        now=self.observe()['now']
        self.advance(max(now,self.spec['practice_deadline']))
        return self.outcome()

    def outcome(self):
        d=self.debug();deadline=self.spec['practice_deadline']
        uses=[a for a in d['commands'] if a['actor']=='lan' and a['kind']==6 and a['status']==1]
        starts=[a['start'] for a in d['commands'] if a['actor']=='lan' and a['kind']==3]
        return dict(practice_applicable=self.spec['work_at']>=0,
                    practice_by_deadline=any(a['end']<=deadline for a in uses),
                    own_work_delay=max(0,min(starts)-self.spec['work_at']) if starts and self.spec['work_at']>=0 else None,
                    claim_applicable=self.spec['other_claim_at']>=0,
                    claim_delivered=self.claim_delivered_at is not None and self.claim_delivered_at>=0,
                    claim_on_time=self.claim_delivered_at is not None and 0<=self.claim_delivered_at<=self.spec['other_claim_at']+3,
                    money_conserved=d['money_total']==d['initial_money_total'],
                    settled=sum(l['complete'] for l in d['loans']),loans=len(d['loans']),
                    tool_returned=d['tool_container']=='bag_lan')


def candidates(v): return v1.candidates(v)


def encode(v,cs):
    rows=v1.encode(v,cs)
    for row in rows:
        for name,scale in EXTRA:
            k=v['knowledge'][name]
            row.extend([max(-4,min(4,value(k)/scale)),*[float(k['state']==state) for state in v1.STATES],float(k.get('stale',False))])
    return rows


def teacher(v,cs):
    """PL2 rule teacher: K-only, soft priorities, urgency and observed history."""
    k=v['knowledge'];get=lambda n,default=0:value(k[n],default)
    caution,patience,integrity=[get(n)/100 for n in ('caution','patience','integrity')]
    income,practice,helping=[get('goal_'+n)/100 for n in ('income','practice','help')]
    trust=get('trust')/100*(.5 if k['trust'].get('stale') else 1)
    uncertainty={'known':0.,'estimated':.3,'unknown':.6,'conflicted':1.,'not_applicable':.5}[k['trust']['state']]
    scarcity=1+max(0,get('reserve_money')-get('own_money'))/30
    scores=[]
    for c in cs:
        if c['kind']=='decline': scores.append(0.);continue
        f=v1.features(v,c)
        # Borrower continuation has 30s process+10s practice. This is known slice mechanics.
        ready=max(40,c['duration'])+5+get('return_estimate')
        risk=(.5+2*caution)*value(f['uncovered_risk'])/10*(.7-.6*trust+.4*uncertainty)
        own_cost=0.
        if k['own_use_in']['state']=='known':
            own=get('own_use_in');delay=max(0,ready-own)
            urgency=1+4*max(0,min(1,(120-own)/120))
            own_cost=practice*urgency*delay/25
        promise_cost=0.
        if k['known_other_claim_in']['state']=='known':
            late=max(0,ready-get('known_other_claim_in'))
            promise_cost=integrity*(4*late/30+(2 if late>0 else 0))
        benefit=income*scarcity*c['fee']/2+helping*(.5+2*trust+get('reciprocity')/100)
        friction=(.3+.7*(1-patience))*(c['kind']=='counter')
        failure_penalty=caution*get('observed_payment_failure')*.4
        scores.append(value(f['acceptance_estimate'])*(benefit-risk-own_cost-promise_cost-failure_penalty)-friction-.2*caution*uncertainty)
    top=max(scores);mass=[math.exp(max(-60,(s-top)/.7)) for s in scores]
    return scores,[x/sum(mass) for x in mass]


def initialize(e,s):
    v=e.reset(s);history=[]
    for _ in range(s['prior_loans']):
        cs=candidates(v);a=next(c for c in cs if c['kind']=='accept')
        after=e.step(a)
        history.append(dict(view=v,candidates=cs,chosen=a,observed_after=after,source='scripted_prior_experience'))
        v=e.request(s['fee'],s['deposit'],s['duration'])
    return v,history
