"""Multi-domain inherited neural runtime with personal-only context and exact saves."""
from copy import deepcopy
from collections import deque
from time import perf_counter
import random
from .mind_runtime_v53 import MindRuntime as Previous
from .open_checkpoint import snapshot,SCHEMA as WORLD_SCHEMA,SCHEDULER
from .open_work import current_work
from prototype.npc_policy.mind_v54 import Mind
from prototype.npc_policy.policy_v54 import choose,Teacher
from prototype.npc_policy.mind_v5 import digest


class MindRuntime(Previous):
    def __init__(self,world,scorer,*,new_interactions=True,native_cache=False,**kwargs):
        kwargs.pop('batch',None)
        super().__init__(world,scorer,**kwargs)
        from .mind_performance_v54 import CachedNative
        if native_cache and not isinstance(world.native,CachedNative):world.native=CachedNative(world.native)
        rng=random.Random(world.state['seed']+540005)
        self.minds={a:Mind.create(a,rng.randrange(2**31)) for a in sorted(world.state['actors'])}
        self.scorer=scorer if scorer is not None else Teacher();self.planner=self.scorer
        self.new_interactions=new_interactions

    def _context(self,view):
        context=super()._context(view)
        context['observation']['interactions']=deepcopy(view.get('interactions',{}))
        return context

    def _wake_events(self,events,*,advance=False):
        super()._wake_events(events,advance=advance)
        for event in events:
            if event['kind'].startswith(('Social','Interaction','Agreement','Obligation','Service')):
                for actor in (event.get('actor'),event.get('other')):
                    # Private social events are delivered to participants only.
                    if actor:self._wake(actor,deepcopy(event))

    def submit_player(self,verb,**terms):
        if self.player is None or verb=='wait':raise ValueError('player action unavailable')
        from prototype.npc_policy.policy_v54 import options
        context=self.context(self.player);mind=Mind.load(self.minds[self.player].dump());mind.observe(context)
        rows,_=options(context,mind)
        action=dict(verb=verb,terms=terms)
        if not any(r['action']==action for r in rows):raise ValueError('action is not in personal decision space')
        return self._submit(context['observation'],action)

    def _decide(self,actor):
        started=perf_counter();view=self.world.observe(actor);observed=perf_counter()
        if not view['self']['alive']:
            self.reviews.pop(actor,None);return dict(actor=actor,at=view['at'],status='inactive')
        now=view['at'];self.last_review[actor]=now;self.reviews[actor]=now+60
        context=self._context(view);mind=self.minds[actor];mind.observe(context);context['mind']=mind.dump();prepared=perf_counter()
        selected,trace=choose(context,mind,self.scorer,collect=getattr(self,'collect',None),new_interactions=self.new_interactions)
        chosen=perf_counter();action=selected['action'];self.goals[actor]=selected['goal'];work=current_work(view)
        row=dict(actor=actor,at=now,source=self.scorer.source,context=context,goal=selected['goal'],objective=selected['objective'],
            domain=selected.get('domain','legacy'),action=deepcopy(action),work_before=work,stimuli=self.pending_stimuli[actor],
            mind_decision=dict(schema='mind-decision/0.5.4',request=digest(context),selected=selected['key'],route=selected['route'],
                objective=selected['objective'],trace=trace,operation=selected.get('operation','continue'),model=getattr(self.scorer,'identity',None)))
        self.pending_stimuli[actor]=[];event_start=len(self.world.state['events']);receipt=None
        if action['verb']=='wait':self.reviews[actor]=now+action['terms']['seconds'];row['status']='waiting'
        else:
            receipt=self._submit(view,action);row.update(status='submitted',receipt=receipt)
            if receipt['accepted']:
                after=self.world.observe(actor);work=current_work(after)
                if work and work['due'] is not None and work['due']>now:self.reviews[actor]=work['due']
        executed=perf_counter();mind.record(context,selected,receipt);row['mind_after']=mind.dump()
        row=self._finish(view,row);row['world_events']=deepcopy(self.world.state['events'][event_start:])
        row['profile_ms']=dict(observe=(observed-started)*1000,context=(prepared-observed)*1000,
            choice=(chosen-prepared)*1000,submit=(executed-chosen)*1000,total=(perf_counter()-started)*1000)
        row['model_ms']=row['profile_ms']['choice']
        return row

    def checkpoint(self):
        saved=snapshot(self)
        # Older dump() sorts dictionary keys. Proposal.10 then precedes
        # proposal.2 after restore, changing later personal observation lists.
        # Preserve authority insertion order as well as values in this version.
        saved['world']=deepcopy(self.world.state)
        return dict(schema='mind-runtime/0.5.4',runtime=saved,model=getattr(self.scorer,'identity',None),
            minds={a:m.dump() for a,m in self.minds.items()},new_interactions=self.new_interactions)

    @classmethod
    def restore(cls,saved,scorer):
        from .social_v54 import SocialWorld
        if saved.get('schema')!='mind-runtime/0.5.4' or saved.get('model')!=getattr(scorer,'identity',None):raise ValueError('mind54 identity')
        data=deepcopy(saved['runtime'])
        if data.get('schema')!=WORLD_SCHEMA:raise ValueError('mind54 world schema')
        # Private permissions have participant-only notices. The old authority's
        # public-notice validator cannot restore this newer world's contract.
        authority=SocialWorld(data['world'])
        result=cls(authority,scorer,player=data['player'],planning=bool(data['pursuits']),
                   situational=data['situational'],continuity=data['continuity'],instrument=True,
                   retry_guard=data.get('retry_guard',False),routes=data.get('routes',False),
                   new_interactions=saved['new_interactions'])
        scheduler=data['scheduler']
        if (set(scheduler)!=set(SCHEDULER) or not set(scheduler['reviews'])<=set(result.reviews)
            or any(set(scheduler[key])!=set(getattr(result,key)) for key in
                   ('goals','last_review','notice_order','pending_stimuli','preferences'))
            or set(data['memory'])!=set(result.memory) or set(data['pursuits'])!=set(result.pursuits)
            or type(scheduler['counter']) is not int or scheduler['counter']<result.counter
            or any(type(at) is not int for at in scheduler['reviews'].values())):
            raise ValueError('mind54 scheduler')
        for key in SCHEDULER:setattr(result,key,scheduler[key])
        for actor,memory in result.memory.items():
            record=data['memory'][actor];memory._recent=deque(record['recent'],maxlen=12);memory._busy=record['blocked']
        for actor,plan in result.pursuits.items():
            record=data['pursuits'][actor];plan.previous=record['previous'];plan._event_cursor=record['event_cursor']
            plan._notice_cursor=record['notice_cursor'];plan._stock=record['stock']
        if set(saved['minds'])!=set(result.minds):raise ValueError('mind54 population')
        result.minds={a:Mind.load(s) for a,s in saved['minds'].items()}
        if any(a!=m.state['actor'] for a,m in result.minds.items()):raise ValueError('mind54 ownership')
        return result
