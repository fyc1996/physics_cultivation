"""Independent goals, retrieved episodes and evidence-specific relationships."""
from copy import deepcopy
from .mind_v54 import Mind as Previous
from .mind_v5 import digest
from . import goals_v55 as goals

SCHEMA='npc-mind/0.5.5'
EXTRA=('personal_goals','episodes','goal_history','relation_facets','goal_cursor','visited_places')


class Mind(Previous):
    @classmethod
    def create(cls,actor,seed):
        state=Previous.create(actor,seed).dump()
        state.update(schema=SCHEMA,personal_goals=[],episodes=[],goal_history=[],relation_facets={},goal_cursor=0,visited_places=[])
        return cls(state)

    @classmethod
    def load(cls,state):
        if not isinstance(state,dict) or state.get('schema')!=SCHEMA or set(state)!=set(cls.create('validation',0).state):
            raise ValueError('mind55 schema')
        parent=deepcopy(state)
        for key in EXTRA:parent.pop(key)
        parent['schema']='npc-mind/0.5.4';Previous.load(parent)
        for key,limit in (('personal_goals',32),('episodes',256),('goal_history',256)):
            if not isinstance(state[key],list) or len(state[key])>limit:raise ValueError('mind55 '+key)
        for g in state['personal_goals']:
            if (not isinstance(g,dict) or g.get('objective') not in goals.KINDS
                or not isinstance(g.get('desired_state'),dict) or not 0<=g.get('progress',-1)<=1
                or g.get('id')!=state['actor']+'.purpose.'+g['objective']
                or g.get('status') not in ('dormant','active','suspended','completed','abandoned')
                or not isinstance(g.get('dependencies'),list) or not isinstance(g.get('completion_evidence'),list)
                or not isinstance(g.get('budget'),dict) or set(g['budget'])!={'money','seconds'}
                or any(type(v) is not int or v<0 for v in g['budget'].values())):
                raise ValueError('mind55 goal')
        if len({g['id'] for g in state['personal_goals']})!=len(state['personal_goals']):raise ValueError('mind55 duplicate goal')
        for episode in state['episodes']:
            if not isinstance(episode,dict) or not {'at','goal_id','target','action','accepted','reason','route'}<=set(episode):
                raise ValueError('mind55 episode')
        if not isinstance(state['relation_facets'],dict) or type(state['goal_cursor']) is not int:raise ValueError('mind55 state')
        if not isinstance(state['visited_places'],list) or any(not isinstance(p,str) for p in state['visited_places']):raise ValueError('mind55 places')
        return cls(deepcopy(state))

    def observe(self,context):
        # Parent retains actual evidence and obligations; new goals are formed here,
        # before choose(), not fabricated in record().
        super().observe(context)
        self.state['known_self']['stock']=[list(r) for r in self.state['known_self'].get('stock',[])]
        view=context['observation'];society=view.get('society',{})
        if society.get('location') is not None:
            self.state['visited_places']=sorted(set(self.state['visited_places'])|{society['location']})
            society['known_places']=list(self.state['visited_places'])
            context.get('personal_view',view).setdefault('society',{})['known_places']=list(self.state['visited_places'])
        goals.refresh(self.state,view)
        cursor=self.state['goal_cursor']
        for event in view.get('interactions',{}).get('events',[])+view.get('society',{}).get('events',[]):
            sequence=event.get('sequence',0)
            if sequence<=cursor:continue
            if view['actor'] not in (event.get('actor'),event.get('other')):continue
            peer=event.get('actor') if event.get('other')==view['actor'] else event.get('other')
            if not peer:continue
            relation=self.state['relation_facets'].setdefault(peer,dict(reliability=0.,competence=0.,benevolence=0.,evidence=[]))
            kind=event.get('kind','');reference=str(sequence)
            if reference in relation['evidence']:continue
            success=any(k in kind for k in ('Completed','Repaid','Taught','Delivered','SkillLearned')) or kind=='SocietyWorkEnded' and event.get('outcome')=='completed'
            failure=any(k in kind for k in ('Failed','Overdue'))
            if not success and not failure and kind!='SocialTransfer':continue
            # Diminishing evidence weight; repetition cannot produce infinite affinity.
            weight=1/(1+len(relation['evidence']))
            relation['reliability']=max(-1.,min(1.,relation['reliability']+weight*(float(success)-float(failure))))
            if any(k in kind for k in ('Taught','Completed','SkillLearned')) or kind=='SocietyWorkEnded' and event.get('outcome')=='completed':
                relation['competence']=min(1.,relation['competence']+weight)
            if kind=='SocialTransfer' and event.get('actor')==peer:
                relation['benevolence']=min(1.,relation['benevolence']+weight)
            relation['evidence']=(relation['evidence']+[reference])[-64:]
        events=view.get('interactions',{}).get('events',[])+view.get('society',{}).get('events',[])
        self.state['goal_cursor']=max([cursor]+[e.get('sequence',0) for e in events])

    def recall(self,goal_id=None,target=None,limit=8):
        episodes=self.state['episodes']
        relevant=[e for e in episodes if e.get('goal_id')==goal_id or target is not None and e.get('target')==target]
        return deepcopy(relevant[-limit:])

    def record(self,context,selected,receipt):
        goal=next((g for g in self.state['personal_goals'] if g['id']==selected.get('goal_id')),None)
        if goal is None:raise ValueError('action without existing personal goal')
        # Keep legacy memories/receipt semantics without using post-hoc social
        # subgoals as the upper objective.
        super().record(context,selected,receipt)
        now=context['observation']['at'];action=selected['action'];accepted=(receipt or {}).get('accepted')
        for other in self.state['personal_goals']:
            if other['status']=='active':other['status']='suspended'
        if goal['status']!='completed':goal['status']={'abandon':'abandoned','defer':'suspended'}.get(selected.get('operation'),'active')
        goal['decisions']+=1
        if accepted is False:
            goal['blocked_reason']=(receipt or {}).get('reason');goal['retry_trigger']=dict(kind='changed_evidence',action=self.semantic(action))
        elif accepted:goal['blocked_reason']=None
        if receipt and receipt.get('reference'):
            goal['dependencies']=(goal['dependencies']+[receipt['reference']])[-8:]
        self.state['episodes']=(self.state['episodes']+[dict(at=now,goal_id=goal['id'],target=selected.get('target'),
            route=selected['route'],action=deepcopy(action),accepted=accepted,reason=(receipt or {}).get('reason'),
            reference=(receipt or {}).get('reference'),basis=digest(context['observation']))])[-256:]
        self.state['goal_history']=(self.state['goal_history']+[dict(at=now,goal=goal['id'],kind='choice',
            route=selected['route'],status=goal['status'],progress=goal['progress'])])[-256:]
