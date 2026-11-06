"""Versioned operational practice in the single responsive authority."""
import copy,hashlib,json
from pathlib import Path
from .responsive_continuation import World as ResponsiveWorld
from .continuation import DAY,CAP,THEORY,TARGET,UNIT
from .g1_execution import need,integer
from .foundation_preparation_validation import FoundationPreparationValidation

SCHEMA='foundation-practice/0.1'
PROFILE=Path(__file__).resolve().parents[2]/'docs/game_content/packages/data/foundation_practice_v0.1.json'
KIT='practice.foundation.1'


class World(FoundationPreparationValidation,ResponsiveWorld):
    def __init__(self,state,native=None):
        self.practice_rules=json.loads(PROFILE.read_text(encoding='utf-8'))
        if (self.practice_rules['unit']!=UNIT or self.practice_rules['theory_hours']*3600!=THEORY or
            self.practice_rules['practice_hours']!=480 or self.practice_rules['effective_hours_per_day']*3600!=CAP or
            len(self.practice_rules['exercises'])!=3):raise ValueError('unsupported practice profile')
        super().__init__(state,native)

    @classmethod
    def fixture(cls,*args,practice_source=False,**kwargs):
        base=ResponsiveWorld.fixture(*args,**kwargs);s=copy.deepcopy(base.state)
        initial=dict(sequence=s['sequence'],source=bool(practice_source),owner='actor.1',
            origin='separate finite preT0 commissioned fixture; not funded from current stock; no repeat replenishment')
        sources={KIT:dict(id=KIT,unit=UNIT,owner='actor.1',published=False,changes=[])} if practice_source else {}
        s['practice']=dict(schema=SCHEMA,profile_sha256=hashlib.sha256(PROFILE.read_bytes()).hexdigest(),
            initial=initial,initial_sha256=hashlib.sha256(json.dumps(initial,sort_keys=True).encode()).hexdigest(),
            sources=sources,access={},uses={},jobs={},history={},progress=dict.fromkeys(s['actors'],0),
            daily={a:{} for a in s['actors']},evidence={a:{} for a in s['actors']})
        return cls(s,base.native)

    def _command_origin(self,cid,actor,verbs,terms,reference,at):
        r=self.state['practice']['uses'].get(cid)
        if r is None:return super()._command_origin(cid,actor,verbs,terms,reference,at)
        super()._command_origin(cid,r['actor'],('use_access',),dict(access=r['access'],seconds=r['seconds']),r['work'],r['at'])
        good=at==r['at']
        if verbs==('post_reading',):good=good and actor==self.state['practice']['access'].get(r['access'],{}).get('owner') and reference==r['offer'] and terms==dict(copy=r['copy'],price=r['price'],expires=r['at']+1)
        elif verbs==('accept_reading',):good=good and actor==r['actor'] and reference==r['work'] and terms==dict(offer=r['offer'],seconds=r['seconds'])
        else:good=False
        if not good:raise ValueError('practice access derived origin')

    def _apply(self,actor,verb,terms):
        s=self.state;c=s['continuation'];q=s['practice'];person=s['actors'].get(actor)
        if actor in q['jobs']:
            need(verb=='cancel' and not terms,'practice_body_busy')
            job=q['jobs'][actor];self._finish_practice(job,'cancelled');return job['id']
        if verb in ('self_study','accept_reading','use_access') and person:
            need(integer(terms.get('seconds'),1,max(0,self._learning_left(actor))),'combined_learning_time_cap')
        if verb=='train_control' and person and person['stage']!=TARGET:
            need(self._tool_occupied()<s['preparation']['calibration_capacity'],'calibration_tool_busy')
        if verb=='practice_foundation' or (verb=='train_control' and person and person['stage']==TARGET):
            need(person is not None and person['alive'] and person['stage']==TARGET and not person['active_attempt'],'foundation_not_stable')
            need(not self._busy(actor),'actor_busy')
            need(c['theory'][actor]==THEORY,'theory_not_understood')
            need(isinstance(terms.get('source',KIT),str),'practice_source_terms')
            source=q['sources'].get(terms.get('source',KIT))
            need(source is not None and source['published'],'operational_source_unavailable')
            need(self._ordinary_count()<s['preparation']['ordinary_capacity'] and self._tool_occupied()<s['preparation']['calibration_capacity'],'practice_tool_busy')
            need(person['meridians']>=self.practice_rules['minimum_meridians'],'body_not_ready')
            seconds=terms.get('seconds');need(integer(seconds,1,max(0,self._learning_left(actor))),'combined_learning_time_cap')
            if verb=='train_control':
                need(set(terms)=={'seconds'} and person['control']<100,'control_terms')
                prep=s['preparation'];order=len(prep['history'])+len(prep['jobs'])+1;key='work.'+str(order)
                initial={k:copy.deepcopy(person[k]) for k in ('stage','method','roots','progress','growth_remainder','control','control_work_s','mana','mana_capacity','mana_remainder','breath_score')}
                prep['jobs'][actor]=dict(id=key,order=order,actor=actor,verb=verb,started=s['now'],due=s['now']+seconds,work_s=0,requested_s=seconds,initial=initial,ended=None,outcome=None)
                self._event('PreparationStarted',actor,work=key,verb=verb,seconds=seconds);return key
            need(set(terms)=={'source','exercise','seconds','pulse','route','vent'} and isinstance(terms['exercise'],str),'practice_terms')
            exercise=self.practice_rules['exercises'].get(terms['exercise'])
            need(exercise is not None and integer(terms['pulse'],0,5) and isinstance(terms['route'],list) and all(isinstance(x,str) for x in terms['route']) and type(terms['vent']) is bool,'practice_operation_terms')
            need(q['progress'][actor]<480*3600 or len(q['evidence'][actor])<3,'practice_tier_complete')
            need(seconds<=max(3600,480*3600-q['progress'][actor]),'practice_remaining')
            cost=self.practice_rules['start_mana']+(0 if terms['vent'] else self.practice_rules['unsafe_exit_extra_mana'])
            need(person['mana']>=cost,'insufficient_mana')
            key='practice-work.'+str(len(q['history'])+len(q['jobs'])+1)
            q['jobs'][actor]=dict(id=key,actor=actor,started=s['now'],due=s['now']+seconds,ended=None,outcome=None,command_id=self._pending_command[0],
                end_command=None,terms=copy.deepcopy(terms),initial_mana=person['mana'],mana_spent=cost,work_s=0,effective_s=0,measurement=None)
            person['mana']-=cost;self._event('PracticeStarted',actor,work=key,source=source['id'],mana=cost,due=s['now']+seconds);return key
        if verb in ('grant_access','revoke_access','use_access','publish_practice','unpublish_practice'):
            need(person is not None and person['alive'],'actor_dead_or_unknown')
            cid=self._pending_command[0]
            if verb=='grant_access':
                need(set(terms)=={'copy','price','expires'} and isinstance(terms['copy'],str),'access_terms')
                book=c['copies'].get(terms['copy'])
                need(book is not None and book['owner']==actor and book['holder']==actor and not self._busy(actor),'own_copy_unavailable')
                need(integer(terms['price'],0,1000000) and integer(terms['expires'],s['now']+1,s['now']+360*DAY),'access_bounds')
                need(not any(a['copy']==book['id'] and a['revoked_at'] is None and a['expires']>s['now'] for a in q['access'].values()),'duplicate_access')
                key='access.'+str(len(q['access'])+1)
                q['access'][key]=dict(id=key,owner=actor,posted=s['now'],command_id=cid,revoked_at=None,revoke_command=None,**terms)
                self._event('AccessGranted',actor,access=key);return key
            if verb=='revoke_access':
                need(set(terms)=={'access'} and isinstance(terms['access'],str),'access_terms');a=q['access'].get(terms['access'])
                need(a is not None and a['owner']==actor and a['revoked_at'] is None,'access_not_owned')
                a.update(revoked_at=s['now'],revoke_command=cid);self._event('AccessRevoked',actor,access=a['id']);return a['id']
            if verb=='use_access':
                need(set(terms)=={'access','seconds'} and isinstance(terms['access'],str) and integer(terms['seconds'],1,CAP),'access_terms')
                a=q['access'].get(terms['access']);need(a is not None and a['owner']!=actor and a['revoked_at'] is None and a['expires']>s['now'],'access_unavailable')
                oid='reading-offer.'+str(len(c['offers'])+1);key='reading.'+str(len(c['jobs'])+len(c['history'])+1)
                q['uses'][cid]=dict(actor=actor,at=s['now'],access=a['id'],offer=oid,work=key,copy=a['copy'],price=a['price'],seconds=terms['seconds'])
                c['offers'][oid]=dict(id=oid,owner=a['owner'],posted=s['now'],command_id=cid,status='open',copy=a['copy'],price=a['price'],expires=s['now']+1)
                return super()._apply(actor,'accept_reading',dict(offer=oid,seconds=terms['seconds']))
            need(set(terms)=={'source'} and isinstance(terms['source'],str),'practice_source_terms');source=q['sources'].get(terms['source'])
            need(source is not None and source['owner']==actor,'practice_source_not_owned')
            need(not self._busy(actor),'actor_busy')
            published=verb=='publish_practice';need(source['published']!=published,'practice_source_unchanged')
            source['published']=published
            self._event('PracticePublished' if published else 'PracticeUnpublished',actor,source=source['id'])
            source['changes'].append(dict(at=s['now'],published=published,command_id=cid,sequence=s['sequence']));return source['id']
        return super()._apply(actor,verb,terms)

    def _busy(self,actor):
        return actor in self.state['practice']['jobs'] or super()._busy(actor)

    def _ordinary_count(self):
        return len(self.state['practice']['jobs'])+super()._ordinary_count()

    def _tool_occupied(self):
        return len(self.state['practice']['jobs'])+sum(j['verb']=='train_control' for j in self.state['preparation']['jobs'].values())

    def _control_day(self,actor,day):
        prep=self.state['preparation'];records=list(prep['history'].values())+list(prep['jobs'].values())
        return sum(j['work_s'] for j in records if j['actor']==actor and j['verb']=='train_control' and j['initial']['stage']==TARGET and str(j['started']//DAY)==day)

    def _learning_left(self,actor):
        s=self.state;day=str(s['now']//DAY)
        used=s['continuation']['daily'][actor].get(day,0)+s['practice']['daily'][actor].get(day,0)+self._control_day(actor,day)
        return min(CAP-used,DAY-s['now']%DAY)

    def _measurement(self,terms):
        definition=self.practice_rules['exercises'][terms['exercise']]
        if terms['route']!=definition['route'] or not terms['vent']:return 0
        return max(0,1000-500*abs(terms['pulse']-definition['pulse']))

    def _source_before(self,source,sequence):
        opened=False
        for change in source['changes']:
            if change['sequence']<sequence:opened=change['published']
        return opened

    def _theory_before(self,actor,at):
        return sum(j['work_s'] for j in self.state['continuation']['history'].values() if j['actor']==actor and j['ended']<=at)

    def _finish_practice(self,job,outcome):
        s=self.state;q=s['practice'];elapsed=s['now']-job['started'];measurement=self._measurement(job['terms'])
        effective=elapsed if measurement>=self.practice_rules['measurement_threshold_permille'] else 0
        job.update(ended=s['now'],outcome=outcome,work_s=elapsed,effective_s=effective,measurement=measurement,
            end_command=self._pending_command[0] if outcome=='cancelled' else None)
        actor=job['actor'];q['progress'][actor]=min(480*3600,q['progress'][actor]+effective)
        day=str(job['started']//DAY);q['daily'][actor][day]=q['daily'][actor].get(day,0)+elapsed
        assessed=outcome=='completed' and effective>=self.practice_rules['minimum_assessment_seconds']
        if assessed:q['evidence'][actor].setdefault(job['terms']['exercise'],job['id'])
        del q['jobs'][actor];q['history'][job['id']]=job
        if q['progress'][actor]==480*3600 and len(q['evidence'][actor])==3:s['actors'][actor]['chapter_learned']=True
        self._event('PracticeEnded',actor,work=job['id'],outcome=outcome,seconds=elapsed,effective=effective,measurement=measurement,assessed=assessed)

    def _extra_boundaries(self):
        return list(super()._extra_boundaries())+[j['due'] for j in self.state['practice']['jobs'].values()]

    def _boundary(self):
        super()._boundary();s=self.state
        for job in sorted(list(s['practice']['jobs'].values()),key=lambda j:int(j['id'].split('.')[-1])):
            if not s['actors'][job['actor']]['alive']:self._finish_practice(job,'death')
            elif job['due']<=s['now']:self._finish_practice(job,'completed')
        self._sync_notices()

    def _payload(self,e,public_copies):
        if e['kind']=='AccessGranted':
            a=self.state['practice']['access'][e['access']]
            return dict(kind='access_offer',access=a['id'],copy=a['copy'],owner=a['owner'],price=a['price']),None
        if e['kind']=='AccessRevoked':return dict(kind='access_closed',access=e['access']),None
        if e['kind'] in ('PracticePublished','PracticeUnpublished'):
            return dict(kind='practice_source',source=e['source'],available=e['kind']=='PracticePublished'),None
        if e['kind']=='PracticeEnded':return dict(kind='practice_tool_available',source=KIT),None
        return super()._payload(e,public_copies)

    def _notice_sources(self):
        # A published standing quote makes later releases public, just like a
        # posted single-use quote. Never disclose earlier private use.
        public=set();r=self.state['responsive'];c=self.state['continuation']
        for e in self.state['events']:
            if e['kind']=='ReadingOffered':public.add(c['offers'][e['offer']]['copy'])
            if e['kind']=='AccessGranted':public.add(self.state['practice']['access'][e['access']]['copy'])
            if e['sequence']<=r['initial']['sequence']:continue
            payload,targets=self._payload(e,public)
            if payload is not None:yield e,payload,targets or r['initial']['actors']

    def observe(self,actor):
        v=super().observe(actor);q=self.state['practice'];now=self.state['now']
        private_quotes={u['offer'] for u in q['uses'].values()}
        v['continuation']['offers']=[o for o in v['continuation']['offers'] if o['id'] not in private_quotes]
        v['practice']=dict(schema=SCHEMA,progress_seconds=q['progress'][actor],required_practice_seconds=480*3600,
            evidence=copy.deepcopy(q['evidence'][actor]),ongoing=copy.deepcopy(q['jobs'].get(actor)),
            sources=[copy.deepcopy(source) for source in q['sources'].values() if source['published'] or source['owner']==actor],
            access=[{k:a[k] for k in ('id','owner','copy','price','posted','expires','revoked_at')} for a in q['access'].values()],
            today_seconds=q['daily'][actor].get(str(now//DAY),0)+v['continuation']['today_seconds']+self._control_day(actor,str(now//DAY)),
            available_seconds=self._learning_left(actor),proficiency=30 if self.state['actors'][actor]['chapter_learned'] and self.state['actors'][actor]['stage']==TARGET else 0,
            tool_occupied=self._tool_occupied(),tool_capacity=self.state['preparation']['calibration_capacity'])
        # Operational instructions are learned only by access to this published
        # or owned source. No hidden body parameters enter the instruction.
        if v['practice']['sources']:v['practice']['procedure']=copy.deepcopy(self.practice_rules['exercises'])
        self.state['actors'][actor]['K']=copy.deepcopy(v);return v

    def validate(self):
        super().validate();s=self.state;q=s['practice'];c=s['continuation']
        def check(ok,message):
            if not ok:raise ValueError('practice '+message)
        check(q['schema']==SCHEMA and q['profile_sha256']==hashlib.sha256(PROFILE.read_bytes()).hexdigest(),'profile/schema')
        check(hashlib.sha256(json.dumps(q['initial'],sort_keys=True).encode()).hexdigest()==q['initial_sha256'],'initial')
        check(set(q['sources'])==({KIT} if q['initial']['source'] else set()),'finite sources')
        for key,source in q['sources'].items():
            check(source['id']==key and source['unit']==UNIT and source['owner']==q['initial']['owner'],'source origin')
            state=False;source_events=[e for e in s['events'] if e['kind'] in ('PracticePublished','PracticeUnpublished') and e['source']==key]
            check(len(source_events)==len(source['changes']) and len({change['command_id'] for change in source['changes']})==len(source['changes']),'source changes')
            for change,event in zip(source['changes'],source_events):
                check(type(change['published']) is bool and change['published']!=state,'source change')
                verb='publish_practice' if change['published'] else 'unpublish_practice'
                self._command_origin(change['command_id'],source['owner'],(verb,),dict(source=key),key,change['at'])
                check(event['sequence']==change['sequence'] and event['at']==change['at'] and event['actor']==source['owner'] and (event['kind']=='PracticePublished')==change['published'],'source event');state=change['published']
            check(source['published']==state,'published state')
        for key,a in q['access'].items():
            check(a['id']==key and a['copy'] in c['copies'] and a['owner']==c['copies'][a['copy']]['owner'],'access owner')
            check(integer(a['price'],0,1000000) and integer(a['expires'],a['posted']+1,a['posted']+360*DAY),'access bounds')
            self._command_origin(a['command_id'],a['owner'],('grant_access',),dict(copy=a['copy'],price=a['price'],expires=a['expires']),key,a['posted'])
            if a['revoked_at'] is not None:self._command_origin(a['revoke_command'],a['owner'],('revoke_access',),dict(access=key),key,a['revoked_at'])
        for cid,u in q['uses'].items():
            a=q['access'].get(u['access']);o=c['offers'].get(u['offer']);j=c['history'].get(u['work']) or c['jobs'].get(u['actor'])
            check(a is not None and o is not None and j is not None and j['id']==u['work'],'use records')
            check(u['copy']==a['copy']==o['copy'] and u['price']==a['price'] and o['owner']==a['owner'] and u['actor']!=a['owner'],'use terms')
            check(a['posted']<=u['at']<a['expires'],'use expiry')
            use_event=next(e for e in s['events'] if e['kind']=='ReadingStarted' and e['work']==u['work'])
            grant_event=next(e for e in s['events'] if e['kind']=='AccessGranted' and e['access']==a['id'])
            check(grant_event['sequence']<use_event['sequence'],'grant before use')
            if a['revoked_at'] is not None:
                revoke_event=next(e for e in s['events'] if e['kind']=='AccessRevoked' and e['access']==a['id'])
                check(use_event['sequence']<revoke_event['sequence'],'revoked consent')
        self._validate_learning()

    def _validate_learning(self):
        s=self.state;q=s['practice'];c=s['continuation'];cap=480*3600
        def check(ok,msg):
            if not ok:raise ValueError('practice '+msg)
        check(set(q['progress'])==set(q['daily'])==set(q['evidence'])==set(s['actors']),'learning people')
        progress=dict.fromkeys(s['actors'],0);daily={a:{} for a in s['actors']};evidence={a:{} for a in s['actors']}
        records=list(q['history'].values())+list(q['jobs'].values())
        check(sorted(int(j['id'].split('.')[-1]) for j in records)==list(range(1,len(records)+1)),'work identities')
        for j in sorted(records,key=lambda j:int(j['id'].split('.')[-1])):
            a=j['actor'];t=j['terms'];start=j['started'];end=j['ended'];day=str(start//DAY)
            check(a in s['actors'] and t['source'] in q['sources'] and t['exercise'] in self.practice_rules['exercises'],'work source')
            check(integer(start,0,s['now']) and integer(t['seconds'],1,CAP) and j['due']==start+t['seconds'] and j['due']<=(start//DAY+1)*DAY,'work timing')
            self._command_origin(j['command_id'],a,('practice_foundation',),t,j['id'],start)
            source=q['sources'][t['source']]
            before=next(e['sequence'] for e in s['events'] if e['kind']=='PracticeStarted' and e['work']==j['id'])
            check(self._source_before(source,before) and self._theory_before(a,start)==THEORY,'work actual source/theory')
            cost=self.practice_rules['start_mana']+(0 if t['vent'] else self.practice_rules['unsafe_exit_extra_mana'])
            check(j['mana_spent']==cost and integer(j['initial_mana'],cost,s['actors'][a]['mana_capacity']),'actual mana commitment')
            starts=[e for e in s['events'] if e['kind']=='PracticeStarted' and e['work']==j['id']]
            check(len(starts)==1 and all(starts[0][k]==v for k,v in dict(actor=a,at=start,source=t['source'],mana=cost,due=j['due']).items()),'start event')
            if end is None:
                check(q['jobs'].get(a)==j and j['due']>s['now'] and s['actors'][a]['alive'],'active practice')
                check(not super()._busy(a),'exclusive practice body');continue
            check(integer(end,start,min(s['now'],j['due'])) and q['history'].get(j['id'])==j and j['outcome'] in ('completed','cancelled','death'),'end')
            measurement=self._measurement(t);effective=end-start if measurement>=self.practice_rules['measurement_threshold_permille'] else 0
            assessed=j['outcome']=='completed' and effective>=self.practice_rules['minimum_assessment_seconds']
            check(j['work_s']==end-start and j['measurement']==measurement and j['effective_s']==effective,'actual sensor/work')
            if j['outcome']=='completed':check(end==j['due'],'completion time')
            elif j['outcome']=='cancelled':self._command_origin(j['end_command'],a,('cancel',),{},j['id'],end)
            else:check(any(e['kind']=='Died' and e['actor']==a and e['at']==end for e in s['events']),'death source')
            ends=[e for e in s['events'] if e['kind']=='PracticeEnded' and e['work']==j['id']]
            check(len(ends)==1 and all(ends[0][k]==v for k,v in dict(actor=a,at=end,outcome=j['outcome'],seconds=end-start,effective=effective,measurement=measurement,assessed=assessed).items()),'end event')
            progress[a]=min(cap,progress[a]+effective);daily[a][day]=daily[a].get(day,0)+end-start
            if assessed:evidence[a].setdefault(t['exercise'],j['id'])
        check(progress==q['progress'] and daily==q['daily'] and evidence==q['evidence'],'learning reconstruction')
        for a,p in s['actors'].items():
            if p['stage']!=TARGET:continue
            learned=progress[a]==cap and len(evidence[a])==3
            check(p['chapter_learned']==learned,'current chapter evidence')
            control=(0,0);prep=s['preparation'];controls=[j for j in list(prep['history'].values())+list(prep['jobs'].values()) if j['actor']==a and j['verb']=='train_control' and j['initial']['stage']==TARGET]
            for j in sorted(controls,key=lambda j:j['order']):
                before=next(e['sequence'] for e in s['events'] if e['kind']=='PreparationStarted' and e['work']==j['id'])
                check(KIT in q['sources'] and self._source_before(q['sources'][KIT],before) and self._theory_before(a,j['started'])==THEORY,'control actual source/theory')
                check(j['due']<=(j['started']//DAY+1)*DAY and j['requested_s']<=CAP,'control day bounds')
                check((j['initial']['control'],j['initial']['control_work_s'])==control,'control source')
                control=self.native.training(*control,j['work_s'])
            check((p['control'],p['control_work_s'])==control,'current control reconstruction')
            days=set(c['daily'][a])|set(daily[a])|{str(j['started']//DAY) for j in controls}
            for day in days:check(c['daily'][a].get(day,0)+daily[a].get(day,0)+self._control_day(a,day)<=CAP,'combined daily cap')
        check(self._ordinary_count()<=s['preparation']['ordinary_capacity'] and self._tool_occupied()<=s['preparation']['calibration_capacity'],'combined occupancy')
