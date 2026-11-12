"""Persistent goals and evidence semantics, versioned independently of frozen v5."""

from copy import deepcopy

from .mind_v5 import Mind as Previous, TRAITS, VALUES, digest, read_message
from prototype.shared_world.g1_execution import TARGET

SCHEMA = 'npc-mind/0.5.1'


class Mind(Previous):
    @classmethod
    def create(cls, actor, seed):
        state = Previous.create(actor, seed).dump()
        state.update(schema=SCHEMA, goal_events=[], goal_serial=0, feedback_cursor=0)
        return cls(state)

    @classmethod
    def load(cls, state):
        if not isinstance(state, dict) or state.get('schema') != SCHEMA:
            raise ValueError('mind51 schema')
        if set(state) != set(cls.create('validation',0).state):
            raise ValueError('mind51 fields')
        for group, keys in (('traits',TRAITS),('values',VALUES)):
            if set(state[group]) != set(keys) or any(type(v) is not int or not 0<=v<=100 for v in state[group].values()):
                raise ValueError('mind51 personality')
        goals=state['goals']
        if (len(goals)>12 or len({g['id'] for g in goals})!=len(goals)
                or any(g['status'] not in ('active','suspended','completed','abandoned') for g in goals)
                or sum(g['status']=='active' for g in goals)>1):
            raise ValueError('mind51 agenda')
        return cls(state)

    def evidence_for(self,speaker,topic,now):
        rows=[r for r in self.state['evidence'] if r['speaker']==speaker and r['topic']==topic and r['known_at']<=now]
        recent=[r for r in rows if now-r['known_at']<=86400]
        replaced={reference for r in recent for reference in r.get('supersedes',[])}
        recent=[r for r in recent if r['reference'] not in replaced]
        result=dict(state='unknown',value=None,age=None,references=[],verified=False)
        if not rows:return result
        result.update(age=now-max(r['known_at'] for r in rows),references=[r['reference'] for r in (recent or rows)[-8:]])
        if not recent:return dict(result,state='stale')
        values={r.get('value') for r in recent if type(r.get('value')) is int}
        if len(values)>1:return dict(result,state='conflict')
        if not values:return result
        value=next(iter(values))
        return dict(result,state='positive' if value>0 else 'negative',value=value)

    def goal(self,kind):
        return next((g for g in reversed(self.state['goals']) if g['kind']==kind and g['status'] not in ('completed','abandoned')),None)

    def _transition(self,goal,status,now,reason):
        if goal['status']==status:return
        self.state['goal_events']=(self.state['goal_events']+[dict(goal=goal['id'],kind=goal['kind'],
            before=goal['status'],after=status,at=now,reason=reason)])[-64:]
        goal.update(status=status,last_reason=reason)

    @staticmethod
    def progress(view,kind):
        if kind=='resources':
            if view['self']['stage']==TARGET:return 1.
            amount=sum(r['quantity'] for r in view['inventory'] if r['item']=='res.medium_g1')
            return min(1.,amount/max(1,view['routes']['material_count']))
        if kind=='learning':
            theory=min(1.,view['continuation']['theory_seconds']/max(1,view['continuation']['required_theory_seconds']))
            practice=view['practice']
            return .5*theory+.3*min(1.,practice['progress_seconds']/max(1,practice['required_practice_seconds']))+.2*min(1.,len(practice['evidence'])/3)
        if kind=='recovery':return min(1.,view['self']['mana']/max(1,view['self']['mana_capacity']))
        if kind=='growth':
            if view['self']['stage']==TARGET:return 1.
            attempt=view['routes'].get('attempt') or {}
            return {'settling':.15,'condensing':.45,'stabilizing':.75,'stable':1.}.get(attempt.get('phase'),0.)
        return 0.

    def observe(self,context):
        super().observe(context)
        state=self.state;view=context['observation'];now=view['at']
        for event in context.get('personal_view',view).get('social',{}).get('events',[]):
            if event['sequence']<=state['feedback_cursor']:continue
            state['feedback_cursor']=event['sequence']
            if event.get('other')!=state['actor']:continue
            relation=state['relations'].setdefault(event['actor'],dict(honesty=None,fulfillment=None,affinity=0,evidence=[]))
            if event['kind']=='OpenMessage':
                payload=read_message(event['text']) or {}
                if payload.get('kind')=='inform' and 'reply_to' in payload:
                    question=next((m for m in reversed(state['memories'])
                        if m.get('receipt_reference')=='event.'+str(payload['reply_to'])
                        and m.get('action',{}).get('terms',{}).get('to')==event['actor']),None)
                    asked=read_message(question['action']['terms'].get('text')) if question else None
                    if asked and asked['kind']=='ask' and asked['topic']==payload['topic']:
                        evidence=next(r for r in state['evidence'] if r['reference']==event['sequence'])
                        evidence['supersedes']=[r['reference'] for r in state['evidence']
                            if r['speaker']==event['actor'] and r['topic']==payload['topic'] and r['reference']<event['sequence']]
            if event['kind'] in ('OpenResponse','OpenBuyResponse') and event.get('decision')=='decline':
                relation['declines']=relation.get('declines',0)+1
                relation['evidence'].append(dict(kind='received_decline',reference=event['sequence'],at=now))
                relation['evidence']=relation['evidence'][-32:]
        for goal in state['goals']:
            if goal['status'] in ('completed','abandoned'):continue
            if goal['status']=='active':
                goal['money_spent']+=max(0,goal['last_money']-view['self']['money'])
                goal['last_money']=view['self']['money']
                goal['elapsed']+=max(0,now-goal['last_at']);goal['last_at']=now
            current=self.progress(view,goal['kind'])
            if current>goal['progress']:
                goal['last_progress']=now
            goal['progress']=max(goal['progress'],current)
            if current>=1 and goal['kind']!='relationships':
                self._transition(goal,'completed',now,'personally_observed_target')

    def repeated(self,action,now):
        same=[r for r in self.state['memories'] if r.get('action_digest')==digest(action)
              and now-r['at']<r.get('retry_seconds',86400)]
        if not same:return False
        target=action.get('terms',{}).get('to')
        if target:
            payload=read_message(action.get('terms',{}).get('text')) or {}
            topic=payload.get('topic','stock')
            evidence=self.evidence_for(target,topic,now)
            basis=dict(state=evidence['state'],value=evidence['value'])
            if basis!=same[-1].get('evidence_basis',basis):return False
        return True

    def record(self,context,selected,receipt):
        state=self.state;view=context['observation'];now=view['at'];kind=selected['goal']
        agenda=deepcopy(state['goals'])
        super().record(context,selected,receipt)
        state['goals']=agenda
        goal=self.goal(kind)
        if goal is None:
            state['goal_serial']+=1
            goal=dict(id=f"{state['actor']}.goal.{state['goal_serial']}",kind=kind,status='suspended',since=now,
                      last_progress=now,progress=self.progress(view,kind),decisions=0,failures=0,
                      money_spent=0,last_money=view['self']['money'],elapsed=0,last_at=now,last_reason='personally_proposed',
                      budget=dict(money=max(1,view['self']['money']*(.2+.6*state['traits']['assertiveness']/100)),
                                  seconds=86400*(1+6*state['traits']['patience']/100)),dependencies=[])
            state['goals'].append(goal)
        for other in state['goals']:
            if other['id']!=goal['id'] and other['status']=='active':
                self._transition(other,'suspended',now,'selected_alternative_goal')
        operation=selected.get('operation','continue')
        status={'defer':'suspended','abandon':'abandoned'}.get(operation,'active')
        self._transition(goal,status,now,'model_'+operation)
        goal['decisions']+=1
        goal['last_at']=now
        goal['dependencies']=deepcopy(selected.get('evidence_refs',[]))
        if receipt and not receipt['accepted']:goal['failures']+=1
        if receipt and receipt['accepted'] and selected['action']['verb'] in ('buy','buy_request','accept_reading'):
            # A request is not payment; funds are charged only when personally observed later.
            goal['last_reason']='submitted_not_yet_completed'
        goal['last_money']=view['self']['money']
        state['memories'][-1]['evidence_cursor']=max((r['reference'] for r in state['evidence']),default=0)
        state['memories'][-1]['receipt_reference']=receipt.get('reference') if receipt else None
        target=selected['action']['terms'].get('to')
        payload=read_message(selected['action']['terms'].get('text')) or {}
        if target:
            evidence=self.evidence_for(target,payload.get('topic','stock'),now)
            state['memories'][-1]['evidence_basis']=dict(state=evidence['state'],value=evidence['value'])
        # Money snapshot belongs in the execution memory, not an unaudited extra state field.
        state['memories'][-1]['money_before']=view['self']['money']
        state['goals']=state['goals'][-12:]
