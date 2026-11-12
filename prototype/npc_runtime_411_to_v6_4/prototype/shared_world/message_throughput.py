"""Same message truth and checks, streamed reconstruction and isolated boxes."""
import copy,hashlib,json
from .practice_throughput import World as Baseline
from .responsive_continuation import World as ResponsiveWorld,SCHEMA
from .continuation import DAY
from .g1_execution import integer

class ResponsiveStreaming(ResponsiveWorld):
    def validate(self):
        super(ResponsiveWorld,self).validate();s=self.state;r=s['responsive'];c=s['continuation']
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
            due=e['at']+r['initial']['delay']
            # One immutable temporary expectation per notice, shared only in
            # this validation. Every actual inbox row still compares in full.
            expected_row=dict(notice=key,due=due,received_at=due if due<=s['now'] else None)
            for actor in targets:boxes[actor].append(expected_row)
        check(boxes==r['inboxes'],'actual delivery')

class World(Baseline,ResponsiveStreaming):
    def _transaction_backup(self):
        s=self.state;info=s['information'];r=s['responsive']
        immutable=[p['K'] for p in s['actors'].values() if p['K'] is not None]
        immutable+=list(s['events'])+list(s['receipts'].values())+list(s['preparation']['history'].values())
        immutable+=[info['initial_labels']]+list(info['history'].values())+list(info['input_commits'].values())
        immutable+=[row for labels in info['labels'].values() for row in labels.values()]
        immutable+=[row for lots in info['statements'].values() for records in lots.values() for row in records]
        immutable+=list(s['continuation']['history'].values())+list(s['practice']['history'].values())
        immutable+=list(r['notices'].values())+list(r['self_studies'].values())
        memo={id(row):row for row in immutable}
        for box in r['inboxes'].values():memo[id(box)]=[m if m['received_at'] is not None else copy.deepcopy(m,memo) for m in box]
        return copy.deepcopy(s,memo)
