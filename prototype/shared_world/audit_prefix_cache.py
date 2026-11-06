"""Controller-only admitted prefixes. Disk PASS cannot populate this cache."""
import copy,gzip,json,math,time,hashlib,io
from pathlib import Path
from collections import Counter
from .practice_throughput import World as Baseline
from .unified_window import Machine,policy
from .tools import midterm_unified as old

ROOT=Path('prototype/npc_policy/runs/unified-midterm-v1')
ROOT_SHA='cee296ce55c56f866df005b12ada0394b6b9bcd98a3b7faa93f0acfd1d149d4e'
load,dump,sha,equal=old.load,old.dump,old.sha,old.equal
FILES=('checkpoint.json','trace.jsonl.gz','start.json','protocol.json','execution.json','memory.json','os-memory.json','pending.json','verification.json')

def fingerprint(raw):return hashlib.sha256(raw).hexdigest()
def bound_bytes(path,expected):
    raw=Path(path).read_bytes()
    if fingerprint(raw)!=expected:raise ValueError('cache bound artifact changed')
    return raw
def sealed_proof():return json.loads(bound_bytes(ROOT/'verification.json',ROOT_SHA))

def measured_peak(memory):
    samples=memory.get('samples');complete=True;peak=0
    if not isinstance(samples,list) or not samples:return None
    for s in samples:
        people=s.get('processes',{})
        if not people or s.get('unmeasured_pids') or s.get('process_enumeration_error'):complete=False
        for p in people.values():
            for k in ('rss_bytes','rss_highwater_bytes','private_bytes'):
                if k not in p:complete=False;continue
                if type(p[k]) is not int or p[k]<0:raise ValueError('cache invalid memory evidence')
            if all(k in p for k in ('rss_bytes','rss_highwater_bytes')) and p['rss_highwater_bytes']<p['rss_bytes']:raise ValueError('cache impossible memory highwater')
        if people and all('rss_bytes' in p and 'rss_highwater_bytes' in p for p in people.values()):
            peak=max(peak,sum(p['rss_bytes'] for p in people.values()),max(p['rss_highwater_bytes'] for p in people.values()))
    return peak if complete else None

def sources():
    proof=sealed_proof()
    return {**proof['sources'],**{p:sha(p) for p in (__file__,'prototype/shared_world/message_throughput.py','prototype/shared_world/tools/continue_midterm_fast.py')}}

def check_sources(config):
    if sha(ROOT/'verification.json')!=ROOT_SHA or not equal(config['sources'],sources()):raise ValueError('cache changed root/code')
    if any(sha(p)!=h for p,h in config['sources'].items()):raise ValueError('cache changed frozen source')
    old.frozen.frozen_model()

def root_machine(origin):
    if origin not in old.ORIGINS or sha(ROOT/'verification.json')!=ROOT_SHA:raise ValueError('cache sealed origin')
    proof=sealed_proof();row=next(r for r in proof['results'] if r['id']==origin);seg=row['segments'][-1];folder=Path(seg['path'])
    if ROOT.resolve() not in folder.resolve().parents:raise ValueError('cache origin path')
    for item in row['segments']:
        for file,h in item['artifacts'].items():bound_bytes(Path(item['path'])/file,h)
    return json.loads(bound_bytes(folder/'checkpoint.json',seg['artifacts']['checkpoint.json']))['machine'],folder

def configuration(origin,end_day):
    machine,folder=root_machine(origin)
    if type(end_day) is not int or not (json.loads(machine['world'])['now']-machine['t0'])/86400<end_day<=155:raise ValueError('cache endpoint')
    cfg=dict(schema='message-throughput-execution/0.1',origin=origin,end_day=end_day,count=machine['config']['count'],seed=machine['config']['seed'],mode=machine['config']['mode'],
        root_sha256=ROOT_SHA,origin_checkpoint_sha256=sha(folder/'checkpoint.json'),sources=sources(),
        model_manifest_sha256=old.frozen.MANIFEST_SHA,model_checkpoint_sha256=old.frozen.WEIGHT_SHA)
    check_sources(cfg);return cfg

class AuditCache:
    digest=staticmethod(policy.digest)
    def __init__(self,config):
        check_sources(config);expected=configuration(config['origin'],config['end_day'])
        if not equal(config,expected):raise ValueError('cache configuration')
        self.config=copy.deepcopy(config);self._config_digest=self.digest(config);self._entries={};self.audit_count=0;self.cache_hits=0;self.audit_seconds=0.;self.audit_model_calls=0;self.cache_check_seconds=0.;self.cache_lookups=0
        _,self._folder=root_machine(config['origin']);proof=sealed_proof();row=next(r for r in proof['results'] if r['id']==config['origin'])
        self._root_guards=[(Path(s['path'])/f,h) for s in row['segments'] for f,h in s['artifacts'].items()]
        self._root_hash=row['segments'][-1]['artifacts']['checkpoint.json']
    def load(self,key=None):
        began=time.perf_counter()
        try:return self._load(key)
        finally:self.cache_check_seconds+=time.perf_counter()-began;self.cache_lookups+=1
    def _load(self,key=None):
        if self.digest(self.config)!=self._config_digest:raise ValueError('cache configuration mutated')
        check_sources(self.config)
        for path,h in self._root_guards:bound_bytes(path,h)
        if key is None:
            return json.loads(bound_bytes(self._folder/'checkpoint.json',self._root_hash))['machine']
        if key not in self._entries:raise ValueError('cache prefix not independently admitted')
        current=key;final_bytes=None
        while current is not None:
            if current not in self._entries:raise ValueError('cache ancestor missing')
            item=self._entries[current]
            for file,h in item['artifacts'].items():
                raw=bound_bytes(item['folder']/file,h)
                if current==key and file=='checkpoint.json':final_bytes=raw
            current=item['parent']
        self.cache_hits+=1;return json.loads(final_bytes)['machine']
    def audit(self,folder,parent_key,request):
        folder=Path(folder);start=self.load(parent_key);check_sources(self.config)
        parent=self._entries.get(parent_key);depth=parent['depth']+1 if parent else 1;reserved=parent['reserved'] if parent else 0
        budget=request['budget'];cut=request['cut_decisions']
        if (depth>3 or type(budget) not in (int,float) or not 0<=budget<=300 or reserved+budget>900 or
            (cut is not None and (type(cut) is not int or cut<=0))):raise ValueError('cache registered budget/segment limit')
        raw={file:(folder/file).read_bytes() for file in FILES if file!='verification.json'}
        original={file:fingerprint(data) for file,data in raw.items()}
        previous_receipt=(folder/'verification.json').read_bytes() if (folder/'verification.json').exists() else None
        expected_request=dict(config=self.config,start_digest=self.digest(start),parent_key=parent_key,output=str(folder),budget=request['budget'],cut_decisions=request['cut_decisions'])
        p=json.loads(raw['protocol.json'])
        if not equal(p,expected_request) or not equal(json.loads(raw['start.json']),start):raise ValueError('cache worker protocol/start')
        for file,h in self.config['sources'].items():
            path=Path(file);rel=path.relative_to(Path.cwd()) if path.is_absolute() else path
            if sha(folder/'source_snapshot'/rel)!=h:raise ValueError('cache snapshot')
        pending=json.loads(raw['pending.json']);cp=json.loads(raw['checkpoint.json']);execution=json.loads(raw['execution.json'])
        if pending['integrity_status']!='PENDING' or cp.get('schema')!='message-throughput-checkpoint/0.1' or not equal(cp.get('config'),self.config):raise ValueError('cache worker cannot self certify/version')
        if set(execution['phase_wall_seconds'])-{'decision','advance','deliveries','reevaluation'}:raise ValueError('cache invalid phase')
        began=time.perf_counter();backend=old.frozen.scorer(self.config);m=Machine(start,backend,Baseline);end=m.t0+self.config['end_day']*86400
        with gzip.open(io.BytesIO(raw['trace.jsonl.gz']),'rt',encoding='utf-8') as f:
            for line in f:
                row=m.next(end)
                if row is None or self.digest(row)!=self.digest(json.loads(line)):raise ValueError('cache independent schedule/K/choice/receipt mismatch')
        expected=m.checkpoint()
        if not equal(cp.get('machine'),expected):raise ValueError('cache independent final state mismatch')
        elapsed=time.perf_counter()-began;delta=Counter(m.stats['sources']);delta.subtract(Counter(start['stats']['sources']))
        calls=backend.calls if backend else 0
        if calls!=delta.get('UNIFIED_NEURAL_POLICY_V3',0):raise ValueError('cache model count')
        if calls==0 and pending['model_inference_seconds']!=0:raise ValueError('cache impossible unused inference time')
        g=execution['generation_seconds'];status=pending['completion_status'];n=sum(delta.values())
        if type(g) not in (int,float) or not math.isfinite(g) or g<0 or not equal(g,pending['generation_seconds']):raise ValueError('cache observed timing')
        timing=list(execution['phase_wall_seconds'].values())+[pending['model_inference_seconds']]
        if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 or x>g+1e-6 for x in timing) or sum(execution['phase_wall_seconds'].values())>g+1e-6:raise ValueError('cache timing fields')
        complete=m.world.state['now']==end and m.cursor is None
        if raw['memory.json']!=raw['os-memory.json']:raise ValueError('cache inconsistent worker memory receipts')
        memory=json.loads(raw['memory.json']);peak=measured_peak(memory)
        over=any(sum(p.get('rss_bytes',0) for p in s.get('processes',{}).values())>2*1024**3 for s in memory['samples'])
        if (status not in ('COMPLETE','CUT','BUDGET_STOP','MEMORY_STOP') or (status=='COMPLETE')!=complete or
            status=='CUT' and (request['cut_decisions'] is None or n!=request['cut_decisions']) or
            status=='BUDGET_STOP' and g+1e-6<budget or status=='MEMORY_STOP' and not over):raise ValueError('cache false stopping reason')
        result=dict(integrity_status='PASS',completion_status=status,config=self.config,parent_key=parent_key,
            start_day=(json.loads(start['world'])['now']-m.t0)/86400,end_day=(m.world.state['now']-m.t0)/86400,
            generation_seconds=g,phase_wall_seconds=execution['phase_wall_seconds'],model_inference_seconds=pending['model_inference_seconds'],
            new_choices=dict(delta),new_model_calls=calls,new_target_neural_choices=m.stats['target_neural_choices']-start['stats']['target_neural_choices'],
            new_model_people=sum(n>start['stats']['model_people'].get(a,0) for a,n in m.stats['model_people'].items()),
            audit_seconds=elapsed,audit_model_calls=calls,reference='frozen previous runtime practice_throughput.World',
            full_World_K_choice_receipt_plan_cursor_equal=True,checkpoint_sha256=original['checkpoint.json'],trace_sha256=original['trace.jsonl.gz'],
            observed_worker_peak_RSS_bytes=peak,
            cache_semantics='RAM-only controller admissions; cold process must reaudit unsealed tails',model_fallback=0,new_GPU_training_count=0,long500_validated=False)
        check_sources(self.config)
        for file,h in original.items():bound_bytes(folder/file,h)
        snapshots={}
        for file,h in self.config['sources'].items():
            path=Path(file);rel=path.relative_to(Path.cwd()) if path.is_absolute() else path
            name=(Path('source_snapshot')/rel).as_posix();bound_bytes(folder/name,h);snapshots[name]=h
        if previous_receipt is not None:
            prior=json.loads(previous_receipt)
            if set(prior)!=set(result) or any(not equal(prior[k],v) for k,v in result.items() if k!='audit_seconds') or type(prior['audit_seconds']) not in (int,float) or not math.isfinite(prior['audit_seconds']) or prior['audit_seconds']<0:raise ValueError('cache cold receipt differs from reaudited truth')
            receipt_bytes=previous_receipt;bound_bytes(folder/'verification.json',fingerprint(receipt_bytes))
        else:
            receipt_bytes=json.dumps(result,ensure_ascii=False,indent=2).encode('utf-8');(folder/'verification.json').write_bytes(receipt_bytes)
        # Admission binds the bytes actually audited, never a later reread.
        artifacts={**original,'verification.json':fingerprint(receipt_bytes),**snapshots}
        key=self.digest(dict(config=self.config,parent=parent_key,artifacts=artifacts))
        self._entries[key]=dict(folder=folder,artifacts=artifacts,parent=parent_key,depth=depth,reserved=reserved+budget);self.audit_count+=1;self.audit_seconds+=elapsed;self.audit_model_calls+=calls
        return key
