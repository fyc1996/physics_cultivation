"""Finite paid reading access in the single authoritative information World."""
import copy
import json
import hashlib
from .g1_information import World as InformationWorld
from .g1_execution import need,integer,TARGET

SCHEMA='continuation-reading/0.1'
UNIT='unit.method.clear_balance.foundation'
DAY=86400
HOUR=3600
THEORY=160*HOUR
CAP=8*HOUR


class World(InformationWorld):
    @classmethod
    def fixture(cls,*args,**kwargs):
        base=InformationWorld.fixture(*args,**kwargs)
        return cls.adopt(base)

    @classmethod
    def adopt(cls,world,owner='actor.0'):
        s=copy.deepcopy(world.state)
        if 'continuation' in s:raise ValueError('already has continuation')
        if owner not in s['actors']:raise ValueError('copy owner missing')
        s['continuation']=dict(schema=SCHEMA,content_sha256=world.rules.bindings['ability_library_v0.6.json'],
            origin='finite declared complete theory copy; no teacher mastery or operational chapter granted',
            copies={'copy.foundation.1':dict(id='copy.foundation.1',unit=UNIT,owner=owner,holder=owner)},
            theory=dict.fromkeys(s['actors'],0),daily={a:{} for a in s['actors']},offers={},jobs={},history={})
        c=s['continuation'];c['initial']=dict(owner=owner,money={a:p['money'] for a,p in s['actors'].items()},sequence=s['sequence'])
        c['initial_sha256']=hashlib.sha256(json.dumps(c['initial'],sort_keys=True).encode()).hexdigest()
        return cls(s,world.native)

    def restore(self,text):
        candidate=type(self)(json.loads(text),self.native);self.state=candidate.state

    def _busy(self,actor):
        return actor in self.state['continuation']['jobs'] or super()._busy(actor)

    def _apply(self,actor,verb,terms):
        s=self.state;c=s['continuation'];p=s['actors'].get(actor)
        need(p is not None and p['alive'],'actor_dead_or_unknown')
        if actor in c['jobs']:
            need(verb=='cancel' and not terms,'reading_body_busy')
            job=c['jobs'][actor];self._finish_reading(job,'cancelled');return job['id']
        if verb=='post_reading':
            need(not self._busy(actor),'actor_busy')
            need(set(terms)=={'copy','price','expires'} and isinstance(terms['copy'],str),'reading_terms')
            book=c['copies'].get(terms['copy'])
            need(book is not None and book['owner']==actor and book['holder']==actor,'copy_unavailable')
            need(integer(terms['price'],0,1000000) and integer(terms['expires'],s['now']+1,s['now']+360*DAY),'reading_price_expiry')
            need(not any(o['copy']==book['id'] and o['status']=='open' for o in c['offers'].values()),'duplicate_reading_offer')
            key='reading-offer.'+str(len(c['offers'])+1)
            c['offers'][key]=dict(id=key,owner=actor,posted=s['now'],status='open',command_id=self._pending_command[0],**terms)
            self._event('ReadingOffered',actor,offer=key);return key
        if verb=='withdraw_reading':
            need(set(terms)=={'offer'} and isinstance(terms['offer'],str),'reading_terms');o=c['offers'].get(terms['offer'])
            need(o is not None and o['owner']==actor and o['status']=='open','reading_offer_not_owned')
            o['status']='withdrawn';o['withdraw_command']=self._pending_command[0]
            o['withdraw_at']=s['now'];self._event('ReadingWithdrawn',actor,offer=o['id']);return o['id']
        if verb=='accept_reading':
            need(set(terms)=={'offer','seconds'} and isinstance(terms['offer'],str) and integer(terms['seconds'],1,CAP),'reading_terms')
            need(not self._busy(actor),'actor_busy')
            need(p['stage']==TARGET and p['active_attempt'] is None,'foundation_not_stable')
            o=c['offers'].get(terms['offer'])
            need(o is not None and o['status']=='open' and o['expires']>s['now'] and o['owner']!=actor,'reading_offer_unavailable')
            book=c['copies'][o['copy']]
            need(book['holder']==o['owner'],'copy_unavailable')
            need(p['money']>=o['price'],'insufficient_money')
            day=str(s['now']//DAY);used=c['daily'][actor].get(day,0);seconds=terms['seconds']
            need(seconds<=min(CAP-used,DAY-s['now']%DAY,THEORY-c['theory'][actor]),'reading_time_cap')
            key='reading.'+str(len(c['history'])+len(c['jobs'])+1)
            job=dict(id=key,actor=actor,offer=o['id'],copy=book['id'],owner=book['owner'],price=o['price'],day=day,
                started=s['now'],due=s['now']+seconds,ended=None,outcome=None,charged=0,work_s=0,
                command_id=self._pending_command[0],end_command=None)
            c['jobs'][actor]=job;book['holder']=actor;o['status']='running'
            self._event('ReadingStarted',actor,book['owner'],work=key,offer=o['id'],due=job['due']);return key
        return super()._apply(actor,verb,terms)

    def _finish_reading(self,job,outcome):
        s=self.state;c=s['continuation'];elapsed=s['now']-job['started'];duration=job['due']-job['started']
        fee=(job['price']*elapsed+duration-1)//duration
        job.update(ended=s['now'],outcome=outcome,charged=fee,work_s=elapsed,
            end_command=self._pending_command[0] if outcome=='cancelled' else None)
        s['actors'][job['actor']]['money']-=fee;s['actors'][job['owner']]['money']+=fee
        c['theory'][job['actor']]+=elapsed
        daily=c['daily'][job['actor']];daily[job['day']]=daily.get(job['day'],0)+elapsed
        c['copies'][job['copy']]['holder']=job['owner'];c['offers'][job['offer']]['status']='closed'
        del c['jobs'][job['actor']];c['history'][job['id']]=job
        self._event('ReadingEnded',job['actor'],job['owner'],work=job['id'],outcome=outcome,seconds=elapsed,money=fee)

    def _extra_boundaries(self):
        c=self.state['continuation']
        return list(super()._extra_boundaries())+[j['due'] for j in c['jobs'].values()]+[
            o['expires'] for o in c['offers'].values() if o['status']=='open' and o['expires']>self.state['now']]

    def _boundary(self):
        super()._boundary();s=self.state;c=s['continuation']
        for j in sorted(list(c['jobs'].values()),key=lambda j:int(j['id'].split('.')[-1])):
            if not s['actors'][j['actor']]['alive']:self._finish_reading(j,'death')
            elif j['due']<=s['now']:self._finish_reading(j,'completed')
        for o in c['offers'].values():
            if o['status']=='open' and o['expires']<=s['now']:o['status']='expired'

    def observe(self,actor):
        v=super().observe(actor);c=self.state['continuation'];j=c['jobs'].get(actor)
        v['continuation']=dict(schema=SCHEMA,theory_seconds=c['theory'][actor],required_theory_seconds=THEORY,
            today_seconds=c['daily'][actor].get(str(self.state['now']//DAY),0),daily_cap_seconds=CAP,
            ongoing=copy.deepcopy(j),copies=[copy.deepcopy(b) for b in c['copies'].values() if actor in (b['owner'],b['holder'])],
            offers=[{k:c['offers'][key][k] for k in ('id','owner','copy','price','posted','expires','status')} for key in sorted(c['offers'])])
        self.state['actors'][actor]['K']=copy.deepcopy(v);return v

    def validate(self):
        super().validate();s=self.state;c=s['continuation']
        def check(ok,msg):
            if not ok:raise ValueError('continuation '+msg)
        check(c['schema']==SCHEMA and c['content_sha256']==self.rules.bindings['ability_library_v0.6.json'],'version/content')
        check(set(c['theory'])==set(c['daily'])==set(s['actors']),'people')
        check(set(c['copies'])=={'copy.foundation.1'},'finite copy origin')
        book=c['copies']['copy.foundation.1'];check(book['id']=='copy.foundation.1' and book['unit']==UNIT,'copy unit')
        check(hashlib.sha256(json.dumps(c['initial'],sort_keys=True).encode()).hexdigest()==c['initial_sha256'] and
            book['owner']==c['initial']['owner'],'declared copy/money origin')
        check(book['owner'] in s['actors'] and book['holder'] in s['actors'],'copy owner/holder')
        starts={};ends={}
        for e in s['events']:
            if e['kind']=='ReadingStarted':starts.setdefault(e['work'],[]).append(e)
            if e['kind']=='ReadingEnded':ends.setdefault(e['work'],[]).append(e)
        totals=dict.fromkeys(s['actors'],0);daily={a:{} for a in s['actors']};active=[]
        for o in c['offers'].values():
            check(o['id'] in c['offers'] and o['copy']==book['id'] and o['owner']==book['owner'],'offer copy')
            check(integer(o['price'],0,1000000) and integer(o['posted'],0,s['now']) and integer(o['expires'],o['posted']+1,o['posted']+360*DAY),'offer bounds')
            check(o['status'] in ('open','running','closed','withdrawn','expired'),'offer status')
            self._command_origin(o['command_id'],o['owner'],('post_reading',),
                dict(copy=o['copy'],price=o['price'],expires=o['expires']),o['id'],o['posted'])
            if o['status']=='withdrawn':self._command_origin(o['withdraw_command'],o['owner'],('withdraw_reading',),dict(offer=o['id']),o['id'],o['withdraw_at'])
        records=list(c['history'].values())+list(c['jobs'].values())
        check(len({j['id'] for j in records})==len(records),'job identity')
        for j in records:
            check(j['actor'] in s['actors'] and j['offer'] in c['offers'],'job people/offer')
            o=c['offers'][j['offer']]
            check(j['owner']==o['owner'] and j['copy']==o['copy'] and j['price']==o['price'],'job terms')
            check(integer(j['started'],o['posted'],min(s['now'],o['expires']-1)) and integer(j['due'],j['started']+1,j['started']+CAP),'job time')
            check(j['day']==str(j['started']//DAY) and j['due']<=(int(j['day'])+1)*DAY,'day boundary')
            self._command_origin(j['command_id'],j['actor'],('accept_reading',),
                dict(offer=j['offer'],seconds=j['due']-j['started']),j['id'],j['started'])
            ev=starts.get(j['id'],[])
            check(len(ev)==1 and ev[0]['actor']==j['actor'] and ev[0]['other']==j['owner'] and ev[0]['at']==j['started'] and ev[0]['due']==j['due'] and ev[0]['offer']==j['offer'],'start event')
            if j['ended'] is None:
                check(c['jobs'].get(j['actor'])==j and j['due']>s['now'] and not ends.get(j['id']) and o['status']=='running','active job')
                person=s['actors'][j['actor']]
                check(person['alive'] and person['stage']==TARGET and person['active_attempt'] is None and not super()._busy(j['actor']),'active reader body')
                check(s['actors'][j['actor']]['money']>=j['price'],'reserved funds');active.append(j)
            else:
                check(j['outcome'] in ('completed','cancelled','death') and integer(j['ended'],j['started'],min(j['due'],s['now'])),'end time')
                seconds=j['ended']-j['started'];fee=(j['price']*seconds+j['due']-j['started']-1)//(j['due']-j['started'])
                check(j['work_s']==seconds and j['charged']==fee and c['history'].get(j['id'])==j and o['status']=='closed','credit/fee')
                ev=ends.get(j['id'],[])
                check(len(ev)==1 and all(ev[0][k]==value for k,value in dict(actor=j['actor'],other=j['owner'],at=j['ended'],seconds=seconds,money=fee,outcome=j['outcome']).items()),'end event')
                if j['outcome']=='completed':check(j['ended']==j['due'],'completion timing')
                if j['outcome']=='cancelled':self._command_origin(j['end_command'],j['actor'],('cancel',),{},j['id'],j['ended'])
                if j['outcome']=='death':
                    person=s['actors'][j['actor']]
                    check(not person['alive'] and j['ended']==person['birth_at']+person['life_limit_s']-person['life_debt_s'] and
                        any(e['kind']=='Died' and e['actor']==j['actor'] and e['at']==j['ended'] for e in s['events']),'death source')
                totals[j['actor']]+=seconds;d=daily[j['actor']];d[j['day']]=d.get(j['day'],0)+seconds
        check(len(active)<=1 and book['holder']==(active[0]['actor'] if active else book['owner']),'exclusive holder')
        check(totals==c['theory'] and daily==c['daily'],'learning reconstruction')
        check(all(integer(n,0,THEORY) for n in totals.values()) and all(integer(n,0,CAP) for d in daily.values() for n in d.values()),'learning cap')
        for j in active:
            check(totals[j['actor']]+j['due']-j['started']<=THEORY and daily[j['actor']].get(j['day'],0)+j['due']-j['started']<=CAP,'reserved learning cap')
        balances=dict(c['initial']['money'])
        for e in s['events'][c['initial']['sequence']:]:
            if e['kind'] in ('Traded','ReadingEnded'):
                balances[e['actor']]-=e['money'];balances[e['other']]+=e['money']
        check(balances=={a:p['money'] for a,p in s['actors'].items()},'payment reconstruction')
        for field in ('actor','copy'):
            groups={}
            for j in records:groups.setdefault(j[field],[]).append(j)
            for jobs in groups.values():
                jobs.sort(key=lambda j:(j['started'],int(j['id'].split('.')[-1])))
                check(all((a['ended'] if a['ended'] is not None else a['due'])<=b['started'] for a,b in zip(jobs,jobs[1:])),'overlapping reading')
