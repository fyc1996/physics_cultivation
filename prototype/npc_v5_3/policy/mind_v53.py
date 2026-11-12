"""Stable goal identities with personally observed trajectories."""
from copy import deepcopy
from .mind_v52 import Mind as Previous
from .mind_v5 import Mind as Base,read_message
from . import goals_v53 as goals

SCHEMA='npc-mind/0.5.3'


class Mind(Previous):
    @classmethod
    def create(cls,actor,seed):
        state=Previous.create(actor,seed).dump();state.update(schema=SCHEMA,trajectory=[])
        return cls(state)

    @classmethod
    def load(cls,state):
        if state.get('schema')!=SCHEMA or set(state)!=set(cls.create('validation',0).state):raise ValueError('mind53 schema')
        old=deepcopy(state);old.pop('trajectory');old['schema']='npc-mind/0.5.2'
        for g in old['goals']:
            if g['objective']=='learning.control':g['objective']='learning.practice'
        Previous.load(old)
        if any(g['objective'] not in goals.OBJECTIVES for g in state['goals']):raise ValueError('mind53 predicate')
        if len(state['trajectory'])>256 or any(g.get('predicate_schema')!=goals.SCHEMA for g in state['goals']):raise ValueError('mind53 trajectory')
        return cls(state)

    def measure(self,goal,view):
        origin=goal.get('predicate_baseline',dict(cash=goal['baseline_cash'],resolved=goal.get('baseline_personal_resolved',goals.resolved(view))))
        return goals.measure(goal['objective'],view,origin)

    def _history(self,goal,now,kind,**extra):
        event=dict(goal=goal['id'],objective=goal['objective'],at=now,kind=kind,status=goal['status'],
                   progress=goal['progress'],predicate_schema=goals.SCHEMA,**extra)
        self.state['trajectory']=(self.state['trajectory']+[event])[-256:]

    def _transition(self,goal,status,now,reason):
        if status=='completed' and goal['status']!='completed':goal['completion_earned']=goal.get('proposal_progress',1.)<1.
        super()._transition(goal,status,now,reason)

    def observe(self,context):
        before={g['id']:(g['progress'],g['status']) for g in self.state['goals']}
        super().observe(context)
        for g in self.state['goals']:
            if g['status'] in ('active','suspended'):g['progress']=self.measure(g,context['observation'])
            if before.get(g['id'])!=(g['progress'],g['status']):
                self._history(g,context['observation']['at'],'observed_progress',reason=g['last_reason'])

    def record(self,context,selected,receipt):
        state=self.state;agenda=state['goals'];view=context['observation'];now=view['at']
        kind=selected['goal'];objective=selected['objective'];before={g['id']:g['status'] for g in agenda}
        Base.record(self,context,selected,receipt);state['goals']=agenda
        goal=self.goal(kind,objective);value=goals.measure(objective,view,goals.origin_for(objective,view,state))
        # Re-selecting an attained predicate references its existing terminal ID.
        # It neither invents advancement nor repeatedly earns completion credit.
        if goal is None and value>=1:
            goal=next((g for g in reversed(agenda) if g['objective']==objective and g['status']=='completed'),None)
        if goal is None:
            state['goal_serial']+=1
            goal=dict(id=f"{state['actor']}.goal.{state['goal_serial']}",kind=kind,objective=objective,
                status='completed' if value>=1 else 'suspended',since=now,last_progress=now,progress=value,
                proposal_progress=value,completion_earned=False,decisions=0,failures=0,money_spent=0,last_money=view['self']['money'],
                elapsed=0,last_at=now,last_reason='already_satisfied' if value>=1 else 'personally_proposed',dependencies=[],
                baseline_cash=view['self']['money'],baseline_resolved=state['resolved'],
                predicate_schema=goals.SCHEMA,predicate_baseline=goals.baseline(view),
                budget=dict(money=max(1,view['self']['money']*(.2+.6*state['traits']['assertiveness']/100)),
                            seconds=86400*(1+6*state['traits']['patience']/100)))
            agenda.append(goal);self._history(goal,now,'proposed',reason=goal['last_reason'])
        for other in agenda:
            if other is not goal and other['status']=='active':self._transition(other,'suspended',now,'selected_alternative_objective')
        operation=selected.get('operation','continue')
        if goal['status']!='completed':self._transition(goal,{'defer':'suspended','abandon':'abandoned'}.get(operation,'active'),now,'model_'+operation)
        goal['decisions']+=1;goal['last_at']=now;goal['dependencies']=list(selected.get('evidence_refs',[]))
        if receipt and not receipt['accepted']:goal['failures']+=1
        for g in agenda:
            if before.get(g['id'])!=g['status']:self._history(g,now,'transition',reason=g['last_reason'])
        action=selected['action'];payload=read_message(action['terms'].get('text')) or {};entry=state['memories'][-1]
        entry.update(semantic=self.semantic(action),receipt_reference=receipt.get('reference') if receipt else None,
                     money_before=view['self']['money'],goal_id=goal['id'])
        peer=action['terms'].get('to');asset=action['terms'].get('lot')
        if action['verb']=='respond':
            proposal=next((p for p in view['social']['proposals'] if p['id']==action['terms']['proposal']),None)
            if proposal:peer=proposal['author'];asset=proposal['lot']
        if action['verb'] in ('use_access','accept_reading'):
            sources=view['practice']['access'] if action['verb']=='use_access' else view['continuation']['offers']
            key=action['terms'].get('access',action['terms'].get('offer'));source=next((s for s in sources if s['id']==key),None)
            if source:peer=source['owner'];asset=source['copy']
        entry.update(peer=peer,asset=asset)
        if peer:
            evidence=self.evidence_for(peer,payload.get('topic','stock'),now)
            entry['basis']=dict(state=evidence['state'],value=evidence['value'],until=self.availability(peer,now)['until'])
        if receipt and receipt['accepted']:
            if action['verb'] in ('respond','buy_respond') or payload.get('reply_to') is not None:state['resolved']+=1
            reference=receipt.get('reference')
            if reference in state['threads'] and goal['id'] not in state['threads'][reference]['goal_ids']:state['threads'][reference]['goal_ids'].append(goal['id'])
        self._history(goal,now,'choice',action=deepcopy(action),reason='waiting' if action['verb']=='wait' else 'accepted' if receipt and receipt['accepted'] else 'rejected',
                      reference=receipt.get('reference') if receipt else None,dependencies=list(selected.get('evidence_refs',[])))
        state['goals']=agenda[-12:]
