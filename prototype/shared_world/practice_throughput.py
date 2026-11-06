"""Equivalent authority with per-validation indexes and immutable rollback rows.

All serialized state and validation predicates remain the frozen protocol.
Indexes are local to one validation, rebuilt after every possible mutation.
"""
import copy
from bisect import bisect_right
from collections import defaultdict
from .foundation_practice import World as Reference,KIT
from .continuation import DAY,THEORY,TARGET,CAP
from .g1_execution import integer

SCHEMA='practice-state-execution/0.1'


class HistoricalQueries:
    def __init__(self,state):
        self.by_event=defaultdict(list);self.missing_work=set();self.deaths=set();self.controls=defaultdict(list);self.control_days=defaultdict(int);self.theory={}
        for event in state['events']:
            if event['kind'] in ('PracticeStarted','PracticeEnded','PreparationStarted'):
                if 'work' not in event:self.missing_work.add(event['kind'])
                elif isinstance(event['work'],str):self.by_event[(event['kind'],event['work'])].append(event)
            if event['kind']=='Died' and isinstance(event['actor'],str):self.deaths.add((event['actor'],event['at']))
        for job in list(state['preparation']['history'].values())+list(state['preparation']['jobs'].values()):
            if job['verb']=='train_control' and job['initial']['stage']==TARGET:
                self.controls[job['actor']].append(job)
                self.control_days[(job['actor'],str(job['started']//DAY))]+=job['work_s']
        records=defaultdict(list)
        for job in state['continuation']['history'].values():records[job['actor']].append((job['ended'],job['work_s']))
        for actor,rows in records.items():
            rows.sort(key=lambda row:row[0]);times=[];prefix=[0]
            for at,work in rows:times.append(at);prefix.append(prefix[-1]+work)
            self.theory[actor]=(times,prefix)

    def events(self,kind,work):
        if kind in self.missing_work:raise KeyError('work')
        return self.by_event.get((kind,work),[])
    def died(self,actor,at):return (actor,at) in self.deaths
    def control_day(self,actor,day):return self.control_days.get((actor,day),0)
    def theory_before(self,actor,at):
        times,prefix=self.theory.get(actor,([], [0]));return prefix[bisect_right(times,at)]


class World(Reference):
    def _transaction_backup(self):
        # Frozen InformationWorld's immutable records plus completed course
        # records and delivered notices. Active jobs/pending delivery stay deep.
        s=self.state;info=s['information'];r=s['responsive']
        immutable=[p['K'] for p in s['actors'].values() if p['K'] is not None]
        immutable+=list(s['events'])+list(s['receipts'].values())+list(s['preparation']['history'].values())
        immutable+=[info['initial_labels']]+list(info['history'].values())+list(info['input_commits'].values())
        immutable+=[row for labels in info['labels'].values() for row in labels.values()]
        immutable+=[row for lots in info['statements'].values() for records in lots.values() for row in records]
        immutable+=list(s['continuation']['history'].values())+list(s['practice']['history'].values())
        immutable+=list(r['notices'].values())+list(r['self_studies'].values())
        immutable+=[m for box in r['inboxes'].values() for m in box if m['received_at'] is not None]
        return copy.deepcopy(s,{id(row):row for row in immutable})

    def _validate_learning(self):
        s=self.state;q=s['practice'];c=s['continuation'];cap=480*3600;index=HistoricalQueries(s)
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
            before=next(e['sequence'] for e in index.events('PracticeStarted',j['id']))
            check(self._source_before(source,before) and index.theory_before(a,start)==THEORY,'work actual source/theory')
            cost=self.practice_rules['start_mana']+(0 if t['vent'] else self.practice_rules['unsafe_exit_extra_mana'])
            check(j['mana_spent']==cost and integer(j['initial_mana'],cost,s['actors'][a]['mana_capacity']),'actual mana commitment')
            starts=index.events('PracticeStarted',j['id'])
            check(len(starts)==1 and all(starts[0][k]==v for k,v in dict(actor=a,at=start,source=t['source'],mana=cost,due=j['due']).items()),'start event')
            if end is None:
                check(q['jobs'].get(a)==j and j['due']>s['now'] and s['actors'][a]['alive'],'active practice')
                check(not super(Reference,self)._busy(a),'exclusive practice body');continue
            check(integer(end,start,min(s['now'],j['due'])) and q['history'].get(j['id'])==j and j['outcome'] in ('completed','cancelled','death'),'end')
            measurement=self._measurement(t);effective=end-start if measurement>=self.practice_rules['measurement_threshold_permille'] else 0
            assessed=j['outcome']=='completed' and effective>=self.practice_rules['minimum_assessment_seconds']
            check(j['work_s']==end-start and j['measurement']==measurement and j['effective_s']==effective,'actual sensor/work')
            if j['outcome']=='completed':check(end==j['due'],'completion time')
            elif j['outcome']=='cancelled':self._command_origin(j['end_command'],a,('cancel',),{},j['id'],end)
            else:check(index.died(a,end),'death source')
            ends=index.events('PracticeEnded',j['id'])
            check(len(ends)==1 and all(ends[0][k]==v for k,v in dict(actor=a,at=end,outcome=j['outcome'],seconds=end-start,effective=effective,measurement=measurement,assessed=assessed).items()),'end event')
            progress[a]=min(cap,progress[a]+effective);daily[a][day]=daily[a].get(day,0)+end-start
            if assessed:evidence[a].setdefault(t['exercise'],j['id'])
        check(progress==q['progress'] and daily==q['daily'] and evidence==q['evidence'],'learning reconstruction')
        for a,p in s['actors'].items():
            if p['stage']!=TARGET:continue
            learned=progress[a]==cap and len(evidence[a])==3
            check(p['chapter_learned']==learned,'current chapter evidence')
            control=(0,0);prep=s['preparation'];controls=index.controls.get(a,[])
            for j in sorted(controls,key=lambda j:j['order']):
                before=next(e['sequence'] for e in index.events('PreparationStarted',j['id']))
                check(KIT in q['sources'] and self._source_before(q['sources'][KIT],before) and index.theory_before(a,j['started'])==THEORY,'control actual source/theory')
                check(j['due']<=(j['started']//DAY+1)*DAY and j['requested_s']<=CAP,'control day bounds')
                check((j['initial']['control'],j['initial']['control_work_s'])==control,'control source')
                control=self.native.training(*control,j['work_s'])
            check((p['control'],p['control_work_s'])==control,'current control reconstruction')
            days=set(c['daily'][a])|set(daily[a])|{str(j['started']//DAY) for j in controls}
            for day in days:check(c['daily'][a].get(day,0)+daily[a].get(day,0)+index.control_day(a,day)<=CAP,'combined daily cap')
        check(self._ordinary_count()<=s['preparation']['ordinary_capacity'] and self._tool_occupied()<=s['preparation']['calibration_capacity'],'combined occupancy')
