"""Actual148-dimension policy scheduling; independent actors and durable round cursor."""
import copy,hashlib,json,random
from types import SimpleNamespace
from .personal_projection import World
from .continuation import DAY,TARGET
from .tools import validate_unified_policy_v3 as frozen
from prototype.npc_policy import foundation_policy as scheduler
from prototype.npc_policy import unified_policy_v4 as policy

from prototype.npc_policy.unified_backend_v4 import choose

SCHEMA='access-window-state/0.1'

def initial(count,seed,mode):
    if type(count) is not int or not 4<=count<=500 or type(seed) is not int or seed<0 or mode not in ('neural','rule'):raise ValueError('window configuration')
    w=frozen.make_world(SimpleNamespace(count=count,seed=seed,source='bound',delay=300))
    rng=random.Random(seed+77);prefs={a:dict(preparation=rng.randrange(101),standing_access=True) for a in w.state['actors']};t0=w.state['now']
    return dict(schema=SCHEMA,config=dict(count=count,seed=seed,mode=mode),world=w.dump(),t0=t0,
        preferences=prefs,plans={a:policy.initial_plan() for a in prefs},reviews=dict.fromkeys(prefs,t0),counter=0,
        stats=dict(sources={},phases={},people={},model_people={},target_neural_choices=0,commands=0,accepted=0,rejected=0),
        cursor=None,reevaluated=False,operations=0)

class Machine:
    def __init__(self,cp,backend=None,authority=World):
        cp=copy.deepcopy(cp)
        if cp.get('schema')!=SCHEMA:raise ValueError('window schema')
        self.config=cp['config'];self.t0=cp['t0'];self.backend=backend
        if self.config['mode']=='neural' and backend is None:raise ValueError('window requires actual neural backend')
        self.world=authority(json.loads(cp['world']))
        for key in ('preferences','plans','reviews','counter','stats','cursor','reevaluated','operations'):setattr(self,key,cp[key])
        people=set(self.world.state['actors'])
        if set(self.preferences)!=people or set(self.plans)!=people or set(self.reviews)!=people:raise ValueError('window individual controllers')
        if self.cursor is not None:
            c=self.cursor;order=self.order()
            if c.get('order')!=order or type(c.get('index')) is not int or not 0<=c['index']<=len(order):raise ValueError('window cursor')

    def order(self):
        now=self.world.state['now'];seed=self.config['seed']
        return sorted(self.reviews,key=lambda actor:hashlib.sha256(f'{seed}/{now}/{actor}'.encode()).digest())

    def checkpoint(self):
        return copy.deepcopy(dict(schema=SCHEMA,config=self.config,world=self.world.dump(),t0=self.t0,
            **{k:getattr(self,k) for k in ('preferences','plans','reviews','counter','stats','cursor','reevaluated','operations')}))

    def next(self,end):
        w=self.world;now=w.state['now']
        if now>=end and self.cursor is None:return None
        self.operations+=1
        if self.cursor is None:
            if now==self.t0+DAY and not self.reevaluated:
                self.reviews=dict.fromkeys(self.reviews,now);self.reevaluated=True
                return dict(op='reevaluation',at=now,scope='controller due-only; bodies/resources unchanged')
            wakes=scheduler.deliver_wakes(w,self.plans,self.reviews,True)
            self.cursor=dict(order=self.order(),index=0)
            return dict(op='deliveries',wakes=wakes)
        c=self.cursor
        while c['index']<len(c['order']):
            actor=c['order'][c['index']];c['index']+=1
            if self.reviews[actor]>now:continue
            phase='cold' if now==self.t0 else 'reassessment' if now==self.t0+DAY else 'steady'
            row,self.counter=step(w,actor,self.preferences[actor],copy.deepcopy(self.plans[actor]),self.backend,self.counter)
            self.plans[actor]=row['plan_after'];self.reviews[actor]=row['review'];row['phase']=phase
            source=row['policy']['source'];stats=self.stats;stats['sources'][source]=stats['sources'].get(source,0)+1
            stats['people'][actor]=stats['people'].get(actor,0)+1
            if source=='UNIFIED_NEURAL_POLICY_V4':stats['model_people'][actor]=stats['model_people'].get(actor,0)+1
            p=stats['phases'].setdefault(phase,dict(sources={},people={}))
            p['sources'][source]=p['sources'].get(source,0)+1;p['people'][actor]=p['people'].get(actor,0)+1
            stats['target_neural_choices']+=int(source=='UNIFIED_NEURAL_POLICY_V4' and row['policy']['new_goal_scope'])
            if row['receipt']:
                stats['commands']+=1;stats['accepted']+=int(row['receipt']['accepted']);stats['rejected']+=int(not row['receipt']['accepted'])
            return row
        at=min(end,min(self.reviews.values()));delivery=w.next_delivery()
        if delivery is not None:at=min(at,delivery)
        if not self.reevaluated and now<self.t0+DAY:at=min(at,self.t0+DAY)
        if any(m['received_at'] is not None and w.state['responsive']['notices'][m['notice']]['order']>self.plans[a].get('notice_cursor',0)
            for a,box in w.state['responsive']['inboxes'].items() for m in box):at=now
        w.advance(at-now);self.cursor=None
        return dict(op='advance',seconds=at-now)


def step(w,actor,pref,plans,backend,counter):
    v=w.observe(actor);chosen,record=choose(v,pref,plans,backend);action=chosen['action'];review=chosen['review'];receipt=cid=None
    p=copy.deepcopy(chosen['plan'])
    if action:
        cid=f'access-command.{counter}';counter+=1;receipt=w.command(cid,actor,action[0],**action[1]);p=policy.feedback(chosen,receipt)
        if not receipt['accepted']:review=v['at']+DAY
    p['watch_kinds']=scheduler.watch_kinds(v,action,receipt)
    record['new_goal_scope']=bool((v['self']['stage']==TARGET and not v['attempt']) or (action and action[0] in policy.NEW_VERBS))
    return dict(op='decision',actor=actor,view=v,preferences=pref,plan_before=plans,selected=chosen,policy=record,cid=cid,receipt=receipt,plan_after=p,review=review),counter
