"""Versioned personal context; semantic retries and persistent social responsibilities."""
from copy import deepcopy
from .mind_v53 import Mind as Previous
from .mind_v5 import digest,read_message

SCHEMA='npc-mind/0.5.4'
EXTRA=('social_agenda','social_evidence','social_memory','social_cursor','responsibilities','known_self','retry_index')


class Mind(Previous):
    @classmethod
    def create(cls,actor,seed):
        state=Previous.create(actor,seed).dump()
        state.update(schema=SCHEMA,social_agenda=[],social_evidence=[],social_memory=[],social_cursor=0,responsibilities=[],known_self={},retry_index={})
        return cls(state)

    @classmethod
    def load(cls,state):
        if not isinstance(state,dict) or state.get('schema')!=SCHEMA or set(state)!=set(cls.create('validation',0).state):
            raise ValueError('mind54 schema')
        parent=deepcopy(state)
        for key in EXTRA:parent.pop(key)
        parent['schema']='npc-mind/0.5.3';Previous.load(parent)
        for key,limit in (('social_agenda',24),('social_evidence',96),('social_memory',128),('responsibilities',4096)):
            if not isinstance(state[key],list) or len(state[key])>limit or any(not isinstance(r,dict) for r in state[key]):
                raise ValueError('mind54 '+key)
        if type(state['social_cursor']) is not int or state['social_cursor']<0 or not isinstance(state['known_self'],dict):
            raise ValueError('mind54 personal cursor')
        if (not isinstance(state['retry_index'],dict) or len(state['retry_index'])>1024
            or any(not isinstance(k,str) or not isinstance(v,dict) or set(v)!={'at','basis','accepted','reason','reference'}
                   or type(v['at']) is not int or not isinstance(v['basis'],str)
                   or v['accepted'] is not None and type(v['accepted']) is not bool
                   or v['reason'] is not None and not isinstance(v['reason'],str)
                   for k,v in state['retry_index'].items())):
            raise ValueError('mind54 retry index')
        return cls(deepcopy(state))

    def basis(self,peer,topic,now):
        evidence=self.evidence_for(peer,topic,now);until=self.availability(peer,now)['until']
        return dict(state=evidence['state'],value=evidence['value'],until=until if until and until>now else None)

    def repeated(self,action,now):
        if action['verb']=='wait':return False
        key=self.semantic(action)
        indexed=self.state['retry_index'].get(key)
        if indexed and 0<=now-indexed['at']<86400:
            return indexed['basis']==self.retry_basis(action,now)
        rows=[r for r in self.state['memories'] if r.get('semantic')==key and now-r['at']<r.get('retry_seconds',86400)]
        if not rows:return False
        if action['verb'] in ('social_propose','social_respond','inquire','inform','refuse','repay','service_work','remind','apology','thanks','end_contact','claim','withdraw_proposal','cancel_service'):
            return rows[-1].get('social_basis')==self.social_basis(action,now)
        peer=action.get('terms',{}).get('to')
        if peer:
            topic=(read_message(action['terms'].get('text')) or {}).get('topic','stock')
            previous=dict(rows[-1].get('basis') or {})
            if previous.get('until') is not None and previous['until']<=now:previous['until']=None
            if self.basis(peer,topic,now)!=previous:return False
        return True

    def retry_basis(self,action,now):
        if action['verb'] in ('say','propose','respond','buy_request','buy_respond'):
            peer=action['terms'].get('to')
            if peer:
                topic=(read_message(action['terms'].get('text')) or {}).get('topic','stock')
                return digest(self.basis(peer,topic,now))
        return self.social_basis(action,now)

    def index_attempt(self,action,now,receipt):
        index={k:v for k,v in self.state['retry_index'].items() if 0<=now-v['at']<86400}
        receipt=receipt or {}
        index[self.semantic(action)]=dict(at=now,basis=self.retry_basis(action,now),accepted=receipt.get('accepted'),
                                          reason=receipt.get('reason'),reference=receipt.get('reference'))
        self.state['retry_index']=dict(sorted(index.items(),key=lambda pair:(pair[1]['at'],pair[0]))[-1024:])

    def social_basis(self,action,now):
        terms=action['terms'];peer=terms.get('to');topic=terms.get('topic')
        records={}
        for e in self.state['social_evidence']:
            if peer is not None and e.get('subject')!=peer:continue
            if topic is not None and e.get('topic')!=topic:continue
            records[(e.get('subject'),e.get('topic'))]=(e.get('value'),e.get('source'),now-e.get('at',now)>2*86400)
        verb=action['verb'];own=self.state['known_self'];responsibilities=self.state['responsibilities']
        relation=None
        if verb in ('inquire','refuse','thanks','apology','end_contact'):
            own={};responsibilities=[]
            if verb in ('thanks','apology','end_contact'):relation=self.state['relations'].get(peer,{}).get('evidence',[])
        elif verb in ('inform','claim'):
            keys={'money':('cash',),'inventory':('stock',),'work':('busy','work')}.get(topic,())
            own={k:own.get(k) for k in keys};responsibilities=[]
        return digest(dict(evidence=sorted((str(k),v) for k,v in records.items()),
            obligations=responsibilities,self=own,relation=relation))

    def observe(self,context):
        super().observe(context)
        view=context['observation'];social=view.get('interactions',{});now=view['at']
        # These records are already projected to this person by the authority.
        self.state['social_evidence']=deepcopy(social.get('evidence',[])[-96:])
        obligations=social.get('obligations',[])
        self.state['known_self']=dict(cash=view['self']['money'],stock=[(r['item'],r['quantity']) for r in view['inventory']],
            busy=bool(view.get('active_work')),work=(view.get('active_work') or {}).get('id'),control=view['self']['control'],
            mana=view['self']['mana'],theory=view['continuation']['theory_seconds'],practice=view['practice']['progress_seconds'])
        self.state['responsibilities']=[{k:r.get(k) for k in ('id','kind','creditor','debtor','status','remaining','due','work')}
            for r in obligations if r.get('status') not in ('settled','failed','cancelled','released')]
        cursor=self.state['social_cursor']
        for event in social.get('events',[]):
            if event['sequence']<=cursor:continue
            peer=event.get('actor') if event.get('other')==view['actor'] else event.get('other')
            if not peer or peer==view['actor']:continue
            relation=self.state['relations'].setdefault(peer,dict(honesty=None,fulfillment=None,affinity=0,evidence=[]))
            if event.get('other')==view['actor'] and event['kind'] in ('SocialWorkCompleted','SocialRepaid','SocialTransfer'):
                relation['affinity']=min(100,relation.get('affinity',0)+2)
                relation['evidence']=(relation.get('evidence',[])+[dict(kind=event['kind'],reference=event['sequence'],at=now)])[-32:]
            elif event.get('other')==view['actor'] and event['kind']=='SocialWorkFailed':
                # Failure is evidence of an outcome, not automatic proof of malice.
                relation['evidence']=(relation.get('evidence',[])+[dict(kind='observed_service_failure',reference=event['sequence'],at=now)])[-32:]
        proposals=social.get('proposals',[])
        for goal in self.state['social_agenda']:
            reference=goal.get('reference');prior=(goal['status'],goal['progress'])
            proposal=next((p for p in proposals if p['id']==reference),None)
            record=next((r for r in obligations if reference is not None and
                         (reference in (r['id'],r.get('work'),r.get('proposal'))
                          or proposal and proposal.get('obligation')==r['id'])),None)
            if record:
                done=record.get('status') in ('settled','released')
                # Delivery and payment are separate facts. The client may have
                # received its goods while the worker is still owed a fee.
                payment=goal.get('verb')=='repay' or goal.get('purpose') in ('settlement','compensation')
                if record['kind']=='service' and record.get('outputs') and not payment:
                    done=True
                progress=1. if done else record.get('paid',0)/max(1,record.get('paid',0)+record.get('remaining',0))
                status='completed' if done else 'failed' if record.get('status') in ('failed','cancelled') else 'active'
                goal.update(progress=progress,status=status,obligation=record['id'])
            elif proposal:
                status=proposal['status']
                goal.update(status='completed' if status=='accepted' else status if status!='open' else 'active',
                            progress=1. if status=='accepted' else 0.)
            if prior!=(goal['status'],goal['progress']):
                self.state['trajectory']=(self.state['trajectory']+[dict(goal=goal['id'],objective=goal['objective'],at=now,
                    kind='observed_outcome',status=goal['status'],progress=goal['progress'],reference=reference)])[-256:]
        self.state['social_cursor']=max([cursor]+[e['sequence'] for e in social.get('events',[])])

    def record(self,context,selected,receipt):
        if selected['action']['verb']!='wait':self.index_attempt(selected['action'],context['observation']['at'],receipt)
        if selected.get('domain','legacy')=='legacy':
            super().record(context,selected,receipt)
            peer=selected['action']['terms'].get('to')
            if peer:
                topic=(read_message(selected['action']['terms'].get('text')) or {}).get('topic','stock')
                self.state['memories'][-1]['basis']=self.basis(peer,topic,context['observation']['at'])
            return
        state=self.state;now=context['observation']['at'];action=deepcopy(selected['action'])
        state['decisions']+=1;state['revision']+=1;state['random_cursor']+=1
        entry=dict(at=now,action=action,semantic=self.semantic(action),accepted=receipt.get('accepted') if receipt else None,
                   reason=receipt.get('reason') if receipt else None,receipt=deepcopy(receipt),
                   reference=receipt.get('reference') if receipt else None,goal=selected['objective'],domain=selected['domain'],
                   social_basis=self.social_basis(action,now))
        state['social_memory']=(state['social_memory']+[entry])[-128:]
        state['memories']=(state['memories']+[dict(entry,retry_seconds=86400)])[-64:]
        peer=selected.get('contact',action['terms'].get('to'))
        thread=action['terms'].get('obligation',action['terms'].get('proposal'))
        purpose=action['terms'].get('kind')
        if action['verb']=='social_respond':
            proposal=next((p for p in context['observation'].get('interactions',{}).get('proposals',[]) if p['id']==thread),None)
            if proposal:purpose=proposal['kind']
        if action['verb']=='social_propose':
            thread=receipt.get('reference') if receipt and receipt.get('accepted') else self.semantic(action)
        goal=next((g for g in state['social_agenda'] if g['objective']==selected['objective'] and g['status']=='active'
                   and g.get('peer')==peer and g.get('thread')==thread),None)
        if goal is None:
            state['goal_serial']+=1
            goal=dict(id=f"{state['actor']}.social.{state['goal_serial']}",objective=selected['objective'],status='active',
                      since=now,progress=0.,decisions=0,dependencies=selected.get('dependencies',[]),reference=None,
                      peer=peer,thread=thread,verb=action['verb'],purpose=purpose)
            state['social_agenda'].append(goal)
        goal['decisions']+=1
        # A submission receipt is a reference, never proof of goal fulfillment.
        if receipt and receipt.get('accepted'):goal['reference']=thread or receipt.get('reference')
        state['social_agenda']=state['social_agenda'][-24:]
        state['trajectory']=(state['trajectory']+[dict(goal=goal['id'],objective=selected['objective'],at=now,
            kind='choice',status=goal['status'],progress=goal['progress'],action=action,reference=goal['reference'])])[-256:]
