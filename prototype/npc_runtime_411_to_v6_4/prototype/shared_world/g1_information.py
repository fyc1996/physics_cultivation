"""Personal evidence and explicit material use in the same authoritative World."""
import copy
import hashlib
import json
from pathlib import Path

from .g1_procurement import World as ProcurementWorld
from .g1_execution import MEDIUM,need,integer

SCHEMA='g1-information-world/0.2'
PROFILE=Path(__file__).with_name('information_profile.json')


class World(ProcurementWorld):
    def __init__(self,state,native=None):
        self.profile=json.loads(PROFILE.read_text(encoding='utf-8'))
        self._selected_inputs=None;self._taken=[]
        super().__init__(state,native)

    @classmethod
    def fixture(cls,*args,unknown_labels=(),**kwargs):
        base=ProcurementWorld.fixture(*args,**kwargs)
        return cls.from_initial_state(base.state,base.native,unknown_labels=unknown_labels)

    @classmethod
    def from_initial_state(cls,state,native=None,unknown_labels=()):
        s=copy.deepcopy(state)
        if s['attempts'] or s['consumed'][MEDIUM]:raise ValueError('information adapter requires pre-attempt initial state')
        known={actor:{} for actor in s['actors']}
        for lot in s['lots'].values():
            if lot['owner'] in unknown_labels and lot['item']==MEDIUM:continue
            known[lot['owner']][lot['id']]=dict(value=lot['label_made_at'],source='initial_declaration',
                at=s['now'],event=None)
        s['information']=dict(schema=SCHEMA,profile_sha256=hashlib.sha256(PROFILE.read_bytes()).hexdigest(),
            t0=s['now'],initial_labels=copy.deepcopy(known),labels=known,
            initial_holders={lot['id']:lot['owner'] for lot in s['lots'].values()},
            statements={actor:{} for actor in s['actors']},jobs={},history={},input_commits={})
        s['information']['initial_declaration_sha256']=cls._initial_digest(s['information'])
        for offer in s['offers'].values():
            record=known[offer['maker']].get(offer['lot'])
            offer.update(label_claim=record['value'] if record else None,claim_origin=copy.deepcopy(record))
        return cls(s,native)

    @staticmethod
    def _initial_digest(info):
        payload=dict(t0=info['t0'],labels=info['initial_labels'],holders=info['initial_holders'])
        return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()

    def _command_origin(self,cid,actor,verbs,terms,reference,at):
        record=self.state['receipts'].get(cid)
        if record is None:
            pending=self._pending_command
            if (pending and pending[0]==cid and pending[1]==actor and pending[2] in verbs and
                pending[3]==terms and at==self.state['now']):return
            raise ValueError('information original command missing')
        request,receipt=record['request'],record['receipt']
        if (request['actor']!=actor or request['verb'] not in verbs or request['terms']!=terms or record['at']!=at or
            not receipt['accepted'] or receipt['reference']!=reference or receipt.get('command_id')!=cid):
            raise ValueError('information original command binding')

    def _busy(self,actor):
        return actor in self.state['information']['jobs'] or super()._busy(actor)

    def _transaction_backup(self):
        s=self.state;info=s['information']
        immutable=[p['K'] for p in s['actors'].values() if p['K'] is not None]
        immutable+=list(s['events'])+list(s['receipts'].values())+list(s['preparation']['history'].values())
        immutable+=[info['initial_labels']]+list(info['history'].values())+list(info['input_commits'].values())
        immutable+=[r for labels in info['labels'].values() for r in labels.values()]
        immutable+=[r for lots in info['statements'].values() for records in lots.values() for r in records]
        return copy.deepcopy(s,{id(value):value for value in immutable})

    def _remember(self,actor,lot,value,source,event):
        info=self.state['information'];record=dict(value=value,source=source,at=self.state['now'],event=event)
        if source=='seller_statement':
            info['statements'][actor].setdefault(lot,[]).append(record)
            previous=info['labels'][actor].get(lot)
            if previous and previous['source']!='seller_statement':return
        info['labels'][actor][lot]=record

    def _produce(self,*args,**kwargs):
        key=super()._produce(*args,**kwargs)
        if key:
            lot=self.state['lots'][key]
            self._remember(lot['owner'],key,lot['label_made_at'],'own_production',self.state['sequence'])
        return key

    def _take(self,actor,item,quantity):
        snapshots=[]
        lots=[l for l in self.state['lots'].values() if l['owner']==actor and l['item']==item and l['quantity']]
        lots.sort(key=lambda l:(l['label_made_at'] is None,-(l['label_made_at'] or 0),l['id']))
        for lot in lots:
            n=min(quantity,lot['quantity']);snapshots.append(dict(lot=copy.deepcopy(lot),quantity=n))
            lot['quantity']-=n;self.state['consumed'][item]+=n;quantity-=n
            if quantity==0:break
        need(quantity==0,'missing_inputs');return snapshots

    def _consume(self,actor,item,quantity,*,lot_id=None,qualified=False):
        if self._selected_inputs is None or item!=MEDIUM or not qualified:
            return super()._consume(actor,item,quantity,lot_id=lot_id,qualified=qualified)
        for entry in self._selected_inputs:
            lot=self.state['lots'][entry['lot']]
            self._taken.append(dict(lot=copy.deepcopy(lot),quantity=entry['quantity']))
            lot['quantity']-=entry['quantity'];self.state['consumed'][MEDIUM]+=entry['quantity']

    def _apply(self,actor,verb,terms):
        s=self.state;info=s['information']
        need(actor in s['actors'] and s['actors'][actor]['alive'],'actor_dead_or_unknown')
        if verb=='cancel' and actor in info['jobs']:
            need(not terms,'unsupported_terms');job=info['jobs'][actor];self._finish_read(job,'cancelled');return job['id']
        need(actor not in info['jobs'],'actor_busy')
        if verb=='start':
            need('inputs' in terms,'explicit_material_selection_required')
            verb='start_with_lots'  # runtime protocol alias, identical explicit inputs
        if verb=='read_label':
            need(set(terms)=={'lot'},'read_terms');lot=s['lots'].get(terms['lot'])
            need(lot is not None and lot['owner']==actor and lot['quantity']>0,'target_not_owned_or_empty')
            need(not self._busy(actor),'actor_busy')
            key='label-work.'+str(len(info['jobs'])+len(info['history'])+1)
            cid=self._pending_command[0]
            job=dict(id=key,actor=actor,lot=lot['id'],started=s['now'],due=s['now']+self.profile['read_label_seconds'],
                ended=None,outcome=None,command_id=cid,result_event=None,end_command_id=None)
            info['jobs'][actor]=job
            self._event('ReadLabelStarted',actor,work=key,lot=lot['id'],due=job['due'])
            return key
        if verb=='start_with_lots':
            need(set(terms)<={'inputs','assistance'} and 'inputs' in terms,'material_terms')
            entries=terms['inputs']
            need(isinstance(entries,list) and 1<=len(entries)<=4 and
                all(isinstance(e,dict) and set(e)=={'lot','quantity'} and isinstance(e['lot'],str) and
                    integer(e['quantity'],1,4) for e in entries),'material_selection')
            need(len({e['lot'] for e in entries})==len(entries) and sum(e['quantity'] for e in entries)==4,'material_selection')
            for entry in entries:
                lot=s['lots'].get(entry['lot'])
                need(lot is not None and lot['owner']==actor and lot['item']==MEDIUM and lot['quantity']>=entry['quantity'],
                     'selected_material_not_held')
            self._selected_inputs=entries;self._taken=[]
            try:
                key=super()._apply(actor,'start',{'assistance':terms['assistance']} if 'assistance' in terms else {})
                snapshots=copy.deepcopy(self._taken)
            finally:self._selected_inputs=None;self._taken=[]
            info['input_commits'][key]=dict(actor=actor,at=s['now'],command_id=self._pending_command[0],
                inputs=copy.deepcopy(entries),snapshots=snapshots,
                request_terms=copy.deepcopy(self._pending_command[3]))
            self._event('MaterialSelected',actor,attempt=key,inputs=copy.deepcopy(entries))
            return key
        before=s['sequence'];result=super()._apply(actor,verb,terms)
        if verb=='sell':
            offer=s['offers'][result];record=info['labels'][actor].get(offer['lot'])
            offer.update(label_claim=record['value'] if record else None,claim_origin=copy.deepcopy(record))
        if verb in ('accept','accept_set'):
            for event in s['events'][before:]:
                if event['kind']!='Traded':continue
                offer=s['offers'][event['offer']];original=s['lots'][offer['lot']]
                key=original['id'] if original['owner']==actor else 'lot.split.'+offer['id']
                self._remember(actor,key,offer['label_claim'],'seller_statement',event['sequence'])
        return result

    def _extra_boundaries(self):
        return super()._extra_boundaries()+[j['due'] for j in self.state['information']['jobs'].values()]

    @staticmethod
    def _input_quality(commit):
        return all(x['lot']['effective'] and (x['lot']['expires'] is None or x['lot']['expires']>commit['at'])
                   for x in commit['snapshots'])

    def _finish_read(self,job,outcome):
        s=self.state;info=s['information'];info['jobs'].pop(job['actor'])
        job.update(ended=s['now'],outcome=outcome)
        if outcome=='cancelled':job['end_command_id']=self._pending_command[0]
        if outcome=='completed':
            value=s['lots'][job['lot']]['label_made_at']
            self._event('LabelRead',job['actor'],work=job['id'],lot=job['lot'],value=value)
            job['result_event']=s['sequence'];self._remember(job['actor'],job['lot'],value,'mark_read',s['sequence'])
        self._event('ReadLabelEnded',job['actor'],work=job['id'],outcome=outcome)
        info['history'][job['id']]=job

    def _boundary(self):
        s=self.state;info=s['information']
        for a in sorted(s['attempts'].values(),key=lambda attempt:attempt['order']):
            key=a['id']
            p=s['actors'][a['actor']];commit=info['input_commits'].get(key)
            if (commit and a['phase']=='settling' and a['due']<=s['now'] and p['alive'] and
                p['birth_at']+p['life_limit_s']-p['life_debt_s']>s['now'] and not self._input_quality(commit)):
                self._event('MaterialPreparationFailed',a['actor'],attempt=key)
                self._end(a,'material_preparation_failed')
        super()._boundary()
        for job in sorted(info['jobs'].values(),key=lambda work:int(work['id'].split('.')[-1])):
            p=s['actors'][job['actor']];lot=s['lots'][job['lot']]
            if not p['alive']:self._finish_read(job,'death')
            elif lot['owner']!=job['actor'] or not lot['quantity']:self._finish_read(job,'target_lost')
            elif s['now']>=job['due']:self._finish_read(job,'completed')

    def observe(self,actor):
        view=super().observe(actor);info=self.state['information'];labels=info['labels'][actor]
        for row in view['inventory']:
            record=labels.get(row['id'])
            row['label_made_at']=record['value'] if record else None
            row['label_evidence']='observed_mark_not_quality' if record and record['source']=='mark_read' else record['source'] if record else 'unknown'
        for row in view['offers']:
            row['label_made_at']=self.state['offers'][row['id']]['label_claim'];row['label_evidence']='seller_statement'
            row.pop('claim_origin',None)
        job=info['jobs'].get(actor)
        view['information']=dict(schema=SCHEMA,labels=copy.deepcopy(labels),
            statements=copy.deepcopy(info['statements'][actor]),
            ongoing={k:job[k] for k in ('id','lot','started','due')} if job else None,
            failures=[dict(at=e['at'],attempt=e['attempt'],inputs=copy.deepcopy(info['input_commits'][e['attempt']]['inputs']))
                      for e in self.state['events'] if e['actor']==actor and e['kind']=='MaterialPreparationFailed'])
        view['schema']='g1-informed-personal-view/0.1'
        self.state['actors'][actor]['K']=copy.deepcopy(view);return view

    def _validate_record(self,actor,lot,record):
        info=self.state['information'];s=self.state
        if record['value'] is not None and not integer(record['value']):raise ValueError('label claim value')
        if record['source']=='initial_declaration':
            if (info['initial_labels'][actor].get(lot)!=record or record['at']!=info['t0'] or record['event'] is not None or
                info['initial_holders'].get(lot)!=actor):raise ValueError('initial label source')
            return
        n=record['event']
        if not integer(n,1,len(s['events'])):raise ValueError('label evidence event')
        e=s['events'][n-1]
        if e['actor']!=actor or e['at']!=record['at']:raise ValueError('label evidence actor/time')
        if record['source']=='mark_read':
            if e['kind']!='LabelRead' or e['lot']!=lot or e['value']!=record['value']:raise ValueError('read label evidence')
        elif record['source']=='own_production':
            if e['kind']!='SupplyProduced' or e['lot']!=lot or s['lots'][lot]['label_made_at']!=record['value']:
                raise ValueError('production label evidence')
        elif record['source']=='seller_statement':
            offer=s['offers'].get(e.get('offer'))
            if (e['kind']!='Traded' or not offer or lot not in (offer['lot'],'lot.split.'+offer['id']) or
                offer['label_claim']!=record['value']):raise ValueError('seller statement evidence')
        else:raise ValueError('unknown label evidence source')

    def validate(self):
        super().validate();s=self.state;info=s.get('information')
        if not info or info['schema']!=SCHEMA or info['profile_sha256']!=hashlib.sha256(PROFILE.read_bytes()).hexdigest():
            raise ValueError('information schema/profile')
        if self._initial_digest(info)!=info['initial_declaration_sha256']:raise ValueError('initial declaration digest')
        if set(info['labels'])!=set(s['actors']) or set(info['initial_labels'])!=set(s['actors']):raise ValueError('information actors')
        for actor,labels in info['initial_labels'].items():
            for lot,record in labels.items():
                if record['source']!='initial_declaration':raise ValueError('initial declaration kind')
                self._validate_record(actor,lot,record)
        for actor,labels in info['labels'].items():
            for lot,record in labels.items():
                if lot not in s['lots']:raise ValueError('label lot identity')
                self._validate_record(actor,lot,record)
        for actor,lots in info['statements'].items():
            for lot,records in lots.items():
                for record in records:self._validate_record(actor,lot,record)
        for offer in s['offers'].values():
            origin=offer.get('claim_origin')
            if origin is not None:self._validate_record(offer['maker'],offer['lot'],origin)
            if offer.get('label_claim')!=(origin['value'] if origin else None):raise ValueError('quote label claim')
        starts_by_work={};ends_by_work={};selections_by_attempt={}
        for event in s['events']:
            if event['kind']=='ReadLabelStarted':starts_by_work.setdefault(event['work'],[]).append(event)
            elif event['kind']=='ReadLabelEnded':ends_by_work.setdefault(event['work'],[]).append(event)
            elif event['kind']=='MaterialSelected':selections_by_attempt.setdefault(event['attempt'],[]).append(event)
        for actor,job in info['jobs'].items():
            if job['actor']!=actor or job['ended'] is not None:raise ValueError('active read actor/index')
        for key,job in info['history'].items():
            if key!=job['id'] or job['ended'] is None:raise ValueError('read history index')
        for job in list(info['jobs'].values())+list(info['history'].values()):
            if job['actor'] not in s['actors'] or job['lot'] not in s['lots']:raise ValueError('read actor/lot')
            self._command_origin(job['command_id'],job['actor'],('read_label',),dict(lot=job['lot']),job['id'],job['started'])
            if job['due']!=job['started']+self.profile['read_label_seconds']:raise ValueError('read work duration')
            starts=starts_by_work.get(job['id'],[]);ends=ends_by_work.get(job['id'],[])
            if (len(starts)!=1 or starts[0]['at']!=job['started'] or starts[0]['lot']!=job['lot'] or
                starts[0]['actor']!=job['actor'] or starts[0]['due']!=job['due']):raise ValueError('read work origin')
            if job['ended'] is None:
                if ends or job['due']<=s['now']:raise ValueError('pending read work')
            elif len(ends)!=1 or ends[0]['at']!=job['ended'] or ends[0]['outcome']!=job['outcome'] or ends[0]['actor']!=job['actor']:
                raise ValueError('read work end')
            if job['outcome']=='cancelled':
                self._command_origin(job['end_command_id'],job['actor'],('cancel',),{},job['id'],job['ended'])
            if job['outcome']=='completed':
                if not integer(job['result_event'],1,len(s['events'])):raise ValueError('read result event')
                event=s['events'][job['result_event']-1]
                if (job['ended']!=job['due'] or event['kind']!='LabelRead' or event['work']!=job['id'] or
                    event['actor']!=job['actor'] or event['lot']!=job['lot'] or event['at']!=job['due'] or
                    event['value']!=s['lots'][job['lot']]['label_made_at']):
                    raise ValueError('read result origin')
        if set(info['input_commits'])!=set(s['attempts']):raise ValueError('explicit attempt inputs')
        if s['consumed'][MEDIUM]!=4*len(info['input_commits']):raise ValueError('explicit medium consumption')
        for key,commit in info['input_commits'].items():
            a=s['attempts'][key]
            if commit['actor']!=a['actor'] or commit['at']!=a['started']:raise ValueError('material commit origin')
            if commit['request_terms'].get('inputs')!=commit['inputs']:raise ValueError('material request selection')
            self._command_origin(commit['command_id'],commit['actor'],('start_with_lots','start'),
                commit['request_terms'],key,commit['at'])
            if sum(e['quantity'] for e in commit['inputs'])!=4 or len({e['lot'] for e in commit['inputs']})!=len(commit['inputs']):
                raise ValueError('material commit quantities')
            if len(commit['snapshots'])!=len(commit['inputs']):raise ValueError('material snapshots')
            for entry,snapshot in zip(commit['inputs'],commit['snapshots']):
                original=s['lots'][entry['lot']];saved=snapshot['lot']
                if (not integer(entry['quantity'],1,4) or entry['quantity']!=snapshot['quantity'] or saved['id']!=entry['lot'] or
                    saved['owner']!=commit['actor'] or saved['quantity']<entry['quantity'] or saved['item']!=MEDIUM or any(
                    saved[k]!=original[k] for k in ('item','effective','expires','created_at','potency','lineage'))):
                    raise ValueError('material snapshot binding')
            selections=selections_by_attempt.get(key,[])
            if (len(selections)!=1 or selections[0]['inputs']!=commit['inputs'] or selections[0]['actor']!=commit['actor'] or
                selections[0]['at']!=commit['at']):raise ValueError('material selection event')
            if a['outcome']=='material_preparation_failed' and (self._input_quality(commit) or a['binding'] is not None):
                raise ValueError('material failure result')
