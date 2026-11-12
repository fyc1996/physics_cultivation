"""Personal transaction history and independently persistent goal predicates."""

from copy import deepcopy

from .mind_v5 import Mind as Base,TRAITS,VALUES,digest,read_message
from .mind_v51 import Mind as Previous
from .outcomes_v52 import resolution

SCHEMA='npc-mind/0.5.2'
OBJECTIVES=('growth.advance','learning.theory','learning.practice','resources.materials',
            'resources.money','relationships.exchange','recovery.restore')


class Mind(Previous):
    @classmethod
    def create(cls,actor,seed):
        state=Previous.create(actor,seed).dump()
        state.update(schema=SCHEMA,threads={},thread_events=[],thread_totals={},availability_claims={},resolved=0,
                     thread_highwater=dict(request=0,proposal=0))
        return cls(state)

    @classmethod
    def load(cls,state):
        if not isinstance(state,dict) or state.get('schema')!=SCHEMA or set(state)!=set(cls.create('validation',0).state):
            raise ValueError('mind52 schema')
        for group,keys in (('traits',TRAITS),('values',VALUES)):
            if set(state[group])!=set(keys) or any(type(v) is not int or not 0<=v<=100 for v in state[group].values()):raise ValueError('mind52 personality')
        if len(state['goals'])>12 or sum(g['status']=='active' for g in state['goals'])>1:raise ValueError('mind52 agenda')
        if any(g['objective'] not in OBJECTIVES for g in state['goals']):raise ValueError('mind52 objective')
        return cls(state)

    def goal(self,kind,objective=None):
        rows=[g for g in self.state['goals'] if g['kind']==kind and g['status'] not in ('completed','abandoned')
              and (objective is None or g['objective']==objective)]
        return next((g for g in rows if g['status']=='active'),rows[-1] if rows else None)

    def availability(self,peer,now):
        claim=self.state['availability_claims'].get(peer)
        if not claim or now-claim['known_at']>2*86400:return dict(known=False,until=None,verified=False)
        return dict(known=True,until=claim['until'],verified=False,reference=claim['reference'])

    def peer_stats(self,peer):
        return self.state['thread_totals'].get(peer,dict(attempts=0,expired=0,declined=0,settled=0))

    def measure(self,goal,view):
        objective=goal['objective']
        if objective=='resources.money':return max(0.,min(1.,(view['self']['money']-goal['baseline_cash'])/10))
        if objective=='learning.theory':return min(1.,view['continuation']['theory_seconds']/max(1,view['continuation']['required_theory_seconds']))
        if objective=='learning.practice':
            p=view['practice'];return .6*min(1.,p['progress_seconds']/max(1,p['required_practice_seconds']))+.4*min(1.,len(p['evidence'])/3)
        if objective=='relationships.exchange':return min(1.,max(0,self.state['resolved']-goal['baseline_resolved']))
        return Previous.progress(view,goal['kind'])

    def observe(self,context):
        state=self.state;agenda=state['goals'];cursor=state['feedback_cursor'];state['goals']=[]
        super().observe(context);state['goals']=agenda
        view=context['observation'];now=view['at'];social=view['social']
        proposals={p['id']:p for p in social['proposals']};children={p['parent']:p for p in social['proposals'] if p.get('parent')}
        linked={r['proposal']:r['id'] for r in social['buy_requests'] if r.get('proposal')}
        for event in context.get('personal_view',view).get('social',{}).get('events',[]):
            if event['sequence']<=cursor or event.get('other')!=state['actor'] or event['kind']!='OpenMessage':continue
            payload=read_message(event['text']) or {};until=payload.get('busy_until')
            if payload.get('kind')=='inform' and type(until) is int and until>=0:
                state['availability_claims'][event['actor']]=dict(until=until,known_at=now,reference=event['sequence'],status='claimed')
        for kind,rows in (('request',social['buy_requests']),('proposal',social['proposals'])):
            for row in rows:
                key=row['id'];result=resolution(row,social,(proposals,children));status=result['status'];previous=state['threads'].get(key)
                root=key
                if kind=='proposal':
                    ancestor=row
                    while ancestor.get('parent') in proposals:ancestor=proposals[ancestor['parent']]
                    root=linked.get(ancestor['id'],ancestor['id'])
                number=int(key.rsplit('.',1)[-1]);seen=number<=state['thread_highwater'][kind]
                if previous is None and seen and status!='open':continue
                state['thread_highwater'][kind]=max(number,state['thread_highwater'][kind])
                peer=(row['to'] if row['buyer']==state['actor'] else row['buyer']) if kind=='request' else (row['to'] if row['author']==state['actor'] else row['author'])
                role='outgoing' if (row['buyer'] if kind=='request' else row['author'])==state['actor'] else 'incoming'
                stats=state['thread_totals'].setdefault(peer,dict(attempts=0,expired=0,declined=0,settled=0))
                if previous is None and not seen and role=='outgoing' and root==key:stats['attempts']+=1
                if previous is None or previous['status']!=status:
                    state['thread_events']=(state['thread_events']+[dict(id=key,peer=peer,before=previous['status'] if previous else None,
                        after=status,at=now,kind=kind)])[-128:]
                    if role=='outgoing' and root==key:
                        if status=='expired':stats['expired']+=1
                        elif status=='declined':stats['declined']+=1
                        elif status=='accepted':stats['settled']+=1
                goal_ids=list(dict.fromkeys((previous.get('goal_ids',[]) if previous else [])+
                    [m['goal_id'] for m in state['memories'] if m.get('receipt_reference') in (key,root) and m.get('goal_id')]))
                state['threads'][key]=dict(id=key,root=root,kind=kind,peer=peer,role=role,status=status,source_status=row['status'],expires=row.get('expires'),
                    price=row.get('price'),quantity=row.get('quantity'),item=row.get('item'),at=now,
                    parent=row.get('parent'),lot=row.get('lot'),goal_ids=goal_ids)
        if len(state['threads'])>128:
            # Keep ongoing transactions first; bounded terminal history is supplemented by peer totals.
            ordered=sorted(state['threads'].values(),key=lambda t:(t['status']=='open',t['at']))[-128:]
            state['threads']={t['id']:t for t in ordered}
        for goal in agenda:
            if goal['status'] in ('completed','abandoned'):continue
            if goal['status']=='active':
                goal['elapsed']+=max(0,now-goal['last_at']);goal['last_at']=now
                goal['money_spent']+=max(0,goal['last_money']-view['self']['money']);goal['last_money']=view['self']['money']
            value=self.measure(goal,view)
            if value>goal['progress']:goal['last_progress']=now
            goal['progress']=max(goal['progress'],value)
            if value>=1:self._transition(goal,'completed',now,'personally_observed_predicate')

    def semantic(self,action):
        terms={k:v for k,v in action.get('terms',{}).items() if k not in ('ttl',)}
        if action['verb']=='respond' and terms.get('decision')=='counter':
            thread=self.state['threads'].get(terms['proposal'])
            while thread and thread.get('parent') in self.state['threads']:thread=self.state['threads'][thread['parent']]
            if thread:terms['proposal']=thread['id']
        return digest(dict(verb=action['verb'],terms=terms))

    def feedback(self,peer,asset,now):
        return next((r for r in reversed(self.state['memories']) if asset and r.get('peer')==peer and r.get('asset')==asset
                     and r.get('accepted') is False and now-r['at']<172800),None)

    def repeated(self,action,now):
        if action['verb']=='wait':return False
        key=self.semantic(action)
        memories=[r for r in self.state['memories'] if r.get('semantic')==key and now-r['at']<r.get('retry_seconds',86400)]
        if not memories:return False
        peer=action.get('terms',{}).get('to')
        if peer:
            payload=read_message(action['terms'].get('text')) or {};e=self.evidence_for(peer,payload.get('topic','stock'),now)
            basis=dict(state=e['state'],value=e['value'],until=self.availability(peer,now)['until'])
            if basis!=memories[-1].get('basis'):return False
        return True

    def record(self,context,selected,receipt):
        state=self.state;agenda=state['goals'];view=context['observation'];now=view['at'];kind=selected['goal']
        Base.record(self,context,selected,receipt);state['goals']=agenda
        objective=selected.get('objective',kind+'.'+{'resources':'materials','growth':'advance','learning':'theory','relationships':'exchange','recovery':'restore'}[kind])
        goal=self.goal(kind,objective)
        if goal is None:
            state['goal_serial']+=1
            goal=dict(id=f"{state['actor']}.goal.{state['goal_serial']}",kind=kind,objective=objective,status='suspended',since=now,
                last_progress=now,progress=0.,decisions=0,failures=0,money_spent=0,last_money=view['self']['money'],
                elapsed=0,last_at=now,last_reason='personally_proposed',dependencies=[],baseline_cash=view['self']['money'],
                baseline_resolved=state['resolved'],budget=dict(money=max(1,view['self']['money']*(.2+.6*state['traits']['assertiveness']/100)),
                seconds=86400*(1+6*state['traits']['patience']/100)))
            goal['progress']=self.measure(goal,view);agenda.append(goal)
        for other in agenda:
            if other is not goal and other['status']=='active':self._transition(other,'suspended',now,'selected_alternative_objective')
        operation=selected.get('operation','continue')
        self._transition(goal,{'defer':'suspended','abandon':'abandoned'}.get(operation,'active'),now,'model_'+operation)
        goal['decisions']+=1;goal['last_at']=now;goal['dependencies']=list(selected.get('evidence_refs',[]))
        if receipt and not receipt['accepted']:goal['failures']+=1
        action=selected['action'];payload=read_message(action['terms'].get('text')) or {};entry=state['memories'][-1]
        entry.update(semantic=self.semantic(action),receipt_reference=receipt.get('reference') if receipt else None,
                     money_before=view['self']['money'],goal_id=goal['id'])
        peer=action['terms'].get('to')
        asset=action['terms'].get('lot')
        if action['verb']=='respond':
            proposal=next((p for p in view['social']['proposals'] if p['id']==action['terms']['proposal']),None)
            if proposal:peer=proposal['author'];asset=proposal['lot']
        if action['verb']=='use_access':
            access=next((p for p in view['practice']['access'] if p['id']==action['terms']['access']),None)
            if access:peer=access['owner'];asset=access['copy']
        if action['verb']=='accept_reading':
            offer=next((p for p in view['continuation']['offers'] if p['id']==action['terms']['offer']),None)
            if offer:peer=offer['owner'];asset=offer['copy']
        entry.update(peer=peer,asset=asset)
        if peer:
            evidence=self.evidence_for(peer,payload.get('topic','stock'),now)
            entry['basis']=dict(state=evidence['state'],value=evidence['value'],until=self.availability(peer,now)['until'])
        if receipt and receipt['accepted']:
            if action['verb'] in ('respond','buy_respond') or payload.get('reply_to') is not None:state['resolved']+=1
            reference=receipt.get('reference')
            if reference in state['threads'] and goal['id'] not in state['threads'][reference]['goal_ids']:
                state['threads'][reference]['goal_ids'].append(goal['id'])
        state['goals']=agenda[-12:]
