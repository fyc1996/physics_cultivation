"""Delivered local notices and owned-copy study, extending frozen D7.1."""
import copy,hashlib,json
from .continuation import World as ReadingWorld,DAY,CAP,THEORY,TARGET
from .g1_information import World as InformationWorld
from .g1_execution import need,integer,GUARD

SCHEMA='responsive-continuation/0.1'

class World(ReadingWorld):
    @classmethod
    def fixture(cls,*args,owner='actor.2',notice_delay=0,redistribute=False,**kwargs):
        base=InformationWorld.fixture(*args,**kwargs)
        if redistribute:
            s=copy.deepcopy(base.state);lots=sorted((l for l in s['lots'].values() if l['item']==GUARD),key=lambda l:l['id'])
            for first,second in zip(lots[::2],lots[1::2]):first['owner']=second['owner']
            base=InformationWorld.from_initial_state(s,base.native)
        base=ReadingWorld.adopt(base,owner)
        return cls.adopt_responsive(base,notice_delay)

    @classmethod
    def adopt_responsive(cls,base,delay=0):
        if not integer(delay,0,30*DAY):raise ValueError('notice delay')
        s=copy.deepcopy(base.state)
        if 'responsive' in s:raise ValueError('already responsive')
        initial=dict(sequence=s['sequence'],actors=sorted(s['actors']),delay=delay)
        s['responsive']=dict(schema=SCHEMA,initial=initial,initial_sha256=hashlib.sha256(json.dumps(initial,sort_keys=True).encode()).hexdigest(),
            self_studies={},notices={},inboxes={a:[] for a in s['actors']})
        return cls(s,base.native)

    def _self_origin(self,cid):
        r=self.state['responsive']['self_studies'][cid];saved=self.state['receipts'].get(cid)
        terms=dict(copy=r['copy'],seconds=r['seconds'])
        if saved:
            if (saved['request']!=dict(actor=r['actor'],verb='self_study',terms=terms) or saved['at']!=r['at'] or
                not saved['receipt']['accepted'] or saved['receipt']['reference']!=r['work'] or saved['receipt']['command_id']!=cid):raise ValueError('self study original command')
        elif self._pending_command!=(cid,r['actor'],'self_study',terms) or self.state['now']!=r['at']:
            raise ValueError('self study missing origin')
        return r

    def _command_origin(self,cid,actor,verbs,terms,reference,at):
        if cid not in self.state['responsive']['self_studies']:return super()._command_origin(cid,actor,verbs,terms,reference,at)
        r=self._self_origin(cid)
        valid=(actor==r['actor'] and at==r['at'])
        if verbs==('post_reading',):valid=valid and reference==r['offer'] and terms==dict(copy=r['copy'],price=0,expires=r['at']+r['seconds']+1)
        elif verbs==('accept_reading',):valid=valid and reference==r['work'] and terms==dict(offer=r['offer'],seconds=r['seconds'])
        elif verbs==('withdraw_reading',):valid=valid and reference in r['withdrawn'] and terms==dict(offer=reference)
        else:valid=False
        if not valid:raise ValueError('self study derived record binding')

    def _apply(self,actor,verb,terms):
        if verb=='self_study':
            s=self.state;c=s['continuation'];p=s['actors'].get(actor)
            need(p is not None and p['alive'] and p['stage']==TARGET and p['active_attempt'] is None,'foundation_not_stable')
            need(set(terms)=={'copy','seconds'} and isinstance(terms['copy'],str) and integer(terms['seconds'],1,CAP),'self_study_terms')
            book=c['copies'].get(terms['copy']);need(book is not None and book['owner']==actor and book['holder']==actor,'own_copy_unavailable')
            need(not self._busy(actor) and not any(j['copy']==book['id'] for j in c['jobs'].values()),'copy_or_body_busy')
            n=terms['seconds'];day=str(s['now']//DAY)
            need(n<=min(CAP-c['daily'][actor].get(day,0),DAY-s['now']%DAY,THEORY-c['theory'][actor]),'reading_time_cap')
            oid='reading-offer.'+str(len(c['offers'])+1);key='reading.'+str(len(c['jobs'])+len(c['history'])+1);cid=self._pending_command[0]
            withdrawn=[o['id'] for o in c['offers'].values() if o['copy']==book['id'] and o['status']=='open']
            self.state['responsive']['self_studies'][cid]=dict(actor=actor,copy=book['id'],at=s['now'],seconds=n,work=key,offer=oid,withdrawn=withdrawn)
            for old in withdrawn:
                c['offers'][old].update(status='withdrawn',withdraw_command=cid,withdraw_at=s['now'])
                self._event('ReadingWithdrawn',actor,offer=old)
            c['offers'][oid]=dict(id=oid,owner=actor,copy=book['id'],price=0,posted=s['now'],expires=s['now']+n+1,status='running',command_id=cid,access_mode='self')
            c['jobs'][actor]=dict(id=key,actor=actor,offer=oid,copy=book['id'],owner=actor,price=0,day=day,started=s['now'],due=s['now']+n,
                ended=None,outcome=None,charged=0,work_s=0,command_id=cid,end_command=None)
            self._event('ReadingStarted',actor,actor,work=key,offer=oid,due=s['now']+n);return key
        if verb=='accept_reading' and isinstance(terms.get('offer'),str):
            o=self.state['continuation']['offers'].get(terms['offer'])
            if o:need(not any(j['copy']==o['copy'] for j in self.state['continuation']['jobs'].values()),'copy_unavailable')
        return super()._apply(actor,verb,terms)

    def _payload(self,e,public_copies):
        c=self.state['continuation'];kind=e['kind']
        if kind=='ReadingOffered':
            o=c['offers'][e['offer']];return dict(kind='reading_offer',offer=o['id'],copy=o['copy'],owner=o['owner'],price=o['price']),None
        if kind=='ReadingWithdrawn':return dict(kind='reading_offer_closed',offer=e['offer']),None
        if kind=='ReadingEnded':
            j=c['history'][e['work']]
            if j['copy'] not in public_copies:return None,None
            return dict(kind='copy_available',copy=j['copy'],owner=j['owner']),None
        if kind=='SalePosted':
            o=self.state['offers'][e['offer']];return dict(kind='sale_offer',offer=o['id'],item=o['item'],price=o['price']),None
        if kind=='Traded':return dict(kind='payment_feedback',offer=e['offer'],money=e['money'],payer=e['actor'],payee=e['other']),[e['actor'],e['other']]
        return None,None

    def _notice_sources(self):
        public=set();r=self.state['responsive'];c=self.state['continuation']
        for e in self.state['events']:
            if e['kind']=='ReadingOffered':public.add(c['offers'][e['offer']]['copy'])
            if e['sequence']<=r['initial']['sequence']:continue
            payload,targets=self._payload(e,public)
            if payload is not None:yield e,payload,targets or r['initial']['actors']

    def _sync_notices(self):
        s=self.state;r=s['responsive'];seen={n['source_sequence'] for n in r['notices'].values()}
        for e,payload,targets in self._notice_sources():
            if e['sequence'] in seen:continue
            key='notice.'+str(len(r['notices'])+1);order=len(r['notices'])+1
            n=dict(id=key,order=order,source_sequence=e['sequence'],posted=e['at'],payload=payload,targets=targets)
            r['notices'][key]=n
            for actor in n['targets']:
                due=e['at']+r['initial']['delay'];r['inboxes'][actor].append(dict(notice=key,due=due,received_at=due if due<=s['now'] else None))
        for inbox in r['inboxes'].values():
            for m in inbox:
                if m['received_at'] is None and m['due']<=s['now']:m['received_at']=m['due']

    def next_delivery(self):
        dates=[m['due'] for box in self.state['responsive']['inboxes'].values() for m in box if m['received_at'] is None]
        return min(dates) if dates else None

    def command(self,*args,**kwargs):
        result=super().command(*args,**kwargs)
        if result['accepted']:self._sync_notices()
        self.validate();return result

    def _boundary(self):
        super()._boundary();self._sync_notices()

    def _extra_boundaries(self):
        dates=list(super()._extra_boundaries());n=self.next_delivery()
        if n is not None and n>self.state['now']:dates.append(n)
        return dates

    def observe(self,actor):
        v=super().observe(actor);r=self.state['responsive'];c=self.state['continuation']
        v['continuation']['offers']=[o for o in v['continuation']['offers'] if c['offers'][o['id']].get('access_mode')!='self']
        v['responsive']=dict(schema=SCHEMA,messages=[dict(id=m['notice'],order=r['notices'][m['notice']]['order'],received_at=m['received_at'],
            **r['notices'][m['notice']]['payload']) for m in r['inboxes'][actor] if m['received_at'] is not None])
        self.state['actors'][actor]['K']=copy.deepcopy(v);return v

    def validate(self):
        super().validate();s=self.state;r=s['responsive'];c=s['continuation']
        def check(ok,label):
            if not ok:raise ValueError('responsive '+label)
        check(r['schema']==SCHEMA and hashlib.sha256(json.dumps(r['initial'],sort_keys=True).encode()).hexdigest()==r['initial_sha256'],'initial/schema')
        check(r['initial']['actors']==sorted(s['actors']) and set(r['inboxes'])==set(s['actors']) and integer(r['initial']['delay'],0,30*DAY),'recipients')
        for o in c['offers'].values():
            rec=r['self_studies'].get(o['command_id'])
            check(o.get('access_mode') in (None,'self') and (o.get('access_mode')=='self')==(rec is not None and rec['offer']==o['id']),'private source kind')
        for cid in r['self_studies']:
            rec=self._self_origin(cid);o=c['offers'].get(rec['offer']);j=c['history'].get(rec['work']) or c['jobs'].get(rec['actor'])
            check(o is not None and o.get('access_mode')=='self' and j is not None and j['id']==rec['work'] and j['actor']==j['owner']==rec['actor'] and j['price']==0 and j['copy']==rec['copy'],'self record')
            withdrawals=[e for e in s['events'] if e['kind']=='ReadingWithdrawn' and c['offers'][e['offer']].get('withdraw_command')==cid]
            check([e['offer'] for e in withdrawals]==rec['withdrawn'] and len(set(rec['withdrawn']))==len(rec['withdrawn']),'self withdrawal events')
            start=next(e for e in s['events'] if e['kind']=='ReadingStarted' and e['work']==rec['work'])
            check([e['sequence'] for e in withdrawals]==list(range(start['sequence']-len(withdrawals),start['sequence'])),'self withdrawal command segment')
            for e in withdrawals:
                public=c['offers'][e['offer']]
                check(e['actor']==rec['actor'] and e['at']==rec['at'] and public['copy']==rec['copy'] and public['posted']<=e['at'] and
                    any(start['kind']=='ReadingOffered' and start['offer']==e['offer'] and start['sequence']<e['sequence'] for start in s['events']),'self withdrawal origin')
        for cid,record in s['receipts'].items():
            if record['receipt']['accepted'] and record['request']['verb']=='withdraw_reading':
                o=c['offers'].get(record['receipt']['reference'])
                check(o is not None and o.get('withdraw_command')==cid,'standalone withdrawal command')
        expected=list(self._notice_sources())
        # During synchronous command validation, newly emitted notices are not
        # published until the accepted receipt exists. No observation occurs here.
        count=len(r['notices']);check(count<=len(expected) and (self._pending_command is not None or count==len(expected)),'notice count')
        boxes={a:[] for a in s['actors']}
        for i,(e,payload,targets) in enumerate(expected[:count],1):
            key=f'notice.{i}';n=r['notices'].get(key)
            check(n==dict(id=key,order=i,source_sequence=e['sequence'],posted=e['at'],payload=payload,targets=targets),'notice origin')
            for actor in targets:
                due=e['at']+r['initial']['delay'];boxes[actor].append(dict(notice=key,due=due,received_at=due if due<=s['now'] else None))
        check(boxes==r['inboxes'],'actual delivery')
