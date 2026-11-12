"""Guard v5.3 speculative batches against shape-dependent numerical decisions.

The frozen policy and its training sources stay unchanged. Until inference is
shape invariant, each prefetched answer is checked using the original request
shape. This preserves exact serial behavior and deliberately pays extra work.
"""
from prototype.npc_policy.mind_v53 import Mind
from prototype.npc_policy.policy_v53 import choose
from .mind_runtime_v53 import MindRuntime as FrozenRuntime


class MindRuntime(FrozenRuntime):
    def prepare_batch(self,actors):
        actors=list(actors)
        super().prepare_batch(actors)
        for actor in actors:
            person=self.world.state['actors'][actor];knowledge=person['K']
            try:context=self.context(actor)
            finally:person['K']=knowledge
            mind=Mind.load(self.minds[actor].dump());mind.observe(context);context['mind']=mind.dump()
            key,prefetched=self._prepared[actor]
            reference=choose(context,mind,self.scorer,optimized=self.optimized)
            self.batch_stats['guard_verified']=self.batch_stats.get('guard_verified',0)+1
            if prefetched!=reference:
                self.batch_stats['guard_replaced']=self.batch_stats.get('guard_replaced',0)+1
            self._prepared[actor]=(key,reference)
