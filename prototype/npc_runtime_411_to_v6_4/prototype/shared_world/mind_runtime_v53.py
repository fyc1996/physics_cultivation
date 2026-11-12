"""v5.2 personal transactions and outcome-aware decisions over the existing world."""

from copy import deepcopy
from time import perf_counter
import random

from prototype.npc_policy.mind_v5 import digest
from prototype.npc_policy.mind_v53 import Mind
from prototype.npc_policy.policy_v53 import choose,teacher
from .mind_runtime_v51 import MindRuntime as Previous
from .open_checkpoint import snapshot,restore
from .open_work import current_work


class Teacher:
    source='ENGINEERING_MIND_TEACHER_V53'
    def score(self,values):return teacher(values)


class MindRuntime(Previous):
    def __init__(self,world,scorer,*,optimized=True,batch=False,**kwargs):
        super().__init__(world,scorer,**kwargs);self.optimized=optimized;self.batch=batch;self._prepared={};self.batch_stats=dict(prepared=0,reused=0,stale=0)
        rng=random.Random(world.state['seed']+520005)
        self.minds={actor:Mind.create(actor,rng.randrange(2**31)) for actor in sorted(world.state['actors'])}
        self.scorer=scorer if scorer is not None else Teacher()

    def prepare_batch(self,actors):
        from prototype.npc_policy.policy_v53 import choose_batch
        from prototype.npc_policy.mind_v5 import digest
        requests=[];keys=[]
        for actor in actors:
            person=self.world.state['actors'][actor];knowledge=person['K']
            try:c=self.context(actor)
            finally:person['K']=knowledge
            m=Mind.load(self.minds[actor].dump());m.observe(c);c['mind']=m.dump()
            keys.append(digest(c));requests.append((c,m,dict(optimized=self.optimized)))
        outputs=choose_batch(requests,self.scorer)
        self._prepared.update({a:(key,out) for a,key,out in zip(actors,keys,outputs)})
        self.batch_stats['prepared']+=len(actors)

    def _decide(self,actor):
        started=perf_counter()
        if self.batch and actor not in self._prepared and not getattr(self,'collect',None):
            ready=sorted(a for a,t in self.reviews.items() if t<=self.world.state['now'])[:64]
            if ready:self.prepare_batch(ready)
        view=self.world.observe(actor);observed=perf_counter()
        if not view['self']['alive']:
            del self.reviews[actor];return dict(actor=actor,at=view['at'],status='inactive')
        now=view['at'];self.last_review[actor]=now;self.reviews[actor]=now+60
        context=self._context(view);mind=self.minds[actor];mind.observe(context);context['mind']=mind.dump()
        prepared=perf_counter();profile={}
        cached=self._prepared.pop(actor,None)
        if cached and cached[0]==digest(context):
            selected,trace=cached[1];profile.update(choice_ms=0.,inference_ms=0.,options_encoded=0,final_options=len(trace[-1]['options']));self.batch_stats['reused']+=1
        else:
            if cached:self.batch_stats['stale']+=1
            selected,trace=choose(context,mind,self.scorer,collect=getattr(self,'collect',None),profile=profile,optimized=self.optimized)
        action=selected['action'];self.goals[actor]=selected['goal']
        row=dict(actor=actor,at=now,source=self.scorer.source,context=context,goal=selected['goal'],objective=selected['objective'],
            action=deepcopy(action),model_ms=round(profile['choice_ms'],3),work_before=current_work(view),
            stimuli=self.pending_stimuli[actor],mind_decision=dict(schema='mind-decision/0.5.3',request=digest(context),
            selected=selected['key'],route=selected['route'],objective=selected['objective'],trace=trace,
            operation=selected.get('operation','continue'),model=getattr(self.scorer,'identity',None)))
        self.pending_stimuli[actor]=[];receipt=None;submitted=perf_counter()
        if action['verb']=='wait':self.reviews[actor]=now+action['terms']['seconds'];row['status']='waiting'
        else:
            receipt=self._submit(view,action);row.update(status='submitted',receipt=receipt)
            work=current_work(self.world.observe(actor))
            if receipt['accepted'] and work and work['due'] is not None and work['due']>now:self.reviews[actor]=work['due']
        executed=perf_counter();mind.record(context,selected,receipt);row['mind_after']=mind.dump();row=self._finish(view,row)
        profile.update(observe_ms=(observed-started)*1000,mind_context_ms=(prepared-observed)*1000,
                       submit_ms=(executed-submitted)*1000,finish_ms=(perf_counter()-executed)*1000,
                       decision_ms=(perf_counter()-started)*1000)
        row['profile_ms']={k:round(v,4) for k,v in profile.items()}
        return row

    def checkpoint(self):
        return dict(schema='mind-runtime/0.5.3',runtime=snapshot(self),model=getattr(self.scorer,'identity',None),optimized=self.optimized,
                    minds={actor:mind.dump() for actor,mind in self.minds.items()},batch=self.batch)

    @classmethod
    def restore(cls,saved,scorer):
        if saved.get('schema')!='mind-runtime/0.5.3' or saved.get('model')!=getattr(scorer,'identity',None):raise ValueError('mind53 checkpoint identity')
        base=restore(saved['runtime'],scorer,instrument=True);runtime=cls(base.world,scorer,player=base.player,optimized=saved['optimized'],batch=saved.get('batch',False))
        for key,value in vars(base).items():setattr(runtime,key,value)
        if set(saved['minds'])!=set(runtime.minds):raise ValueError('mind53 population')
        runtime.minds={actor:Mind.load(state) for actor,state in saved['minds'].items()}
        if any(actor!=mind.state['actor'] for actor,mind in runtime.minds.items()):raise ValueError('mind53 ownership')
        return runtime
