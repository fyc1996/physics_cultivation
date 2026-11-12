"""Deliver boundary events before advancing further, reusing frozen v54 decisions.

This execution driver changes neither features nor weights. Its identity is
separate from the trained model and is bound into new runtime checkpoints.
"""
import hashlib
from pathlib import Path
import numpy as np
from prototype.shared_world.mind_runtime_v54 import MindRuntime as FrozenRuntime
from prototype.shared_world.g1_execution import integer


def binding():
    return dict(schema='npc-event-driver/1',sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


def iter_events(runtime,turns,seconds):
    if not integer(turns,1,1000) or not integer(seconds,1,365*86400):raise ValueError('bounded event run')
    if not isinstance(runtime,FrozenRuntime):
        yield from runtime.iter_run(turns,seconds)
        return
    end=runtime.world.state['now']+seconds;count=0
    while count<turns and runtime.world.state['now']<end:
        before=runtime.world.state['now'];prior=count
        boundary=min([end]+[at for at in runtime.world._extra_boundaries() if before<at<=end])
        # Every decision can create a nearer deadline. Recompute before asking
        # the frozen scheduler to advance again.
        for row in FrozenRuntime.iter_run(runtime,1,boundary-before):
            count+=1;yield row
        if count==prior and runtime.world.state['now']==before:raise RuntimeError('event driver made no progress')


class EventRuntime(FrozenRuntime):
    def iter_run(self,turns,seconds):return iter_events(self,turns,seconds)
    def checkpoint(self):return dict(super().checkpoint(),execution_driver=binding())
    @classmethod
    def restore(cls,saved,scorer,*,allow_legacy=False):
        if saved.get('execution_driver')!=binding() and not (allow_legacy and 'execution_driver' not in saved):
            raise ValueError('event driver source mismatch')
        return super().restore(saved,scorer)


def upgrade(runtime):
    return EventRuntime.restore(runtime.checkpoint(),runtime.scorer,allow_legacy=True)


def replay(trajectory):
    """Same strict course checks, with the explicitly recorded execution driver."""
    from prototype.npc_policy import course_v54 as c
    from prototype.npc_policy.mind_v5 import digest
    groups=trajectory['groups']
    class Recorded:
        source=trajectory['behavior']['source'];identity=trajectory['behavior']['identity'];cursor=0
        def score(self,x):
            if self.cursor<len(groups):
                group=groups[self.cursor];np.testing.assert_array_equal(x,np.asarray(group['x'],np.float32))
            else:
                group=trajectory['tail'][self.cursor-len(groups)]
                if hashlib.sha256(np.asarray(x,np.float32).tobytes()).hexdigest()!=group['encoded_sha256']:
                    raise ValueError('event continuation feature replay')
            self.cursor+=1;return np.asarray(group['scores'],np.float32)
    scorer=Recorded();runtime=EventRuntime.restore(trajectory['initial'],scorer);index=0
    for row in runtime.iter_run(trajectory['turns'],trajectory['seconds']):
        if 'action' not in row:continue
        group=groups[index]
        if digest(c._strip_timing(row))!=digest(group['execution']):raise ValueError('event execution replay')
        if digest(runtime.context(row['actor']))!=digest(group['post']):raise ValueError('event observation replay')
        index+=1
    if trajectory.get('tail_turns') and trajectory.get('tail_seconds'):
        continuation=0
        for row in runtime.iter_run(trajectory['tail_turns'],trajectory['tail_seconds']):
            if 'action' not in row:continue
            entry=trajectory['tail'][continuation]
            if digest(c._strip_timing(row))!=entry['execution_sha256'] or c.label_context(row['context'])!=entry['context']:
                raise ValueError('event continuation replay')
            continuation+=1
        if continuation!=len(trajectory['tail']):raise ValueError('event tail extent')
    final_contexts={a:runtime.context(a) for a in sorted(runtime.minds)}
    if index!=len(groups) or scorer.cursor!=index+len(trajectory.get('tail',[])) or digest(final_contexts)!=digest(trajectory['final_contexts']) or digest(runtime.checkpoint())!=digest(trajectory['final']):
        raise ValueError('event replay final')
    runtime.world.validate()
    return dict(decisions=index,final_sha256=digest(trajectory['final']))
