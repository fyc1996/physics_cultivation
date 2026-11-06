"""Pinned, read-only historical K/candidate/label audit; no model or World run."""
import argparse,copy,gzip,hashlib,io,json
from collections import Counter
from pathlib import Path
import numpy as np
from . import unified_policy_v3 as previous,unified_policy_v4 as policy
from . import learning_access_policy as access
from prototype.shared_world.audit_prefix_cache import bound_bytes,sha,dump,equal

ROOTS={
    'midterm':('prototype/npc_policy/runs/unified-midterm-v1','cee296ce55c56f866df005b12ada0394b6b9bcd98a3b7faa93f0acfd1d149d4e'),
    'messages':('prototype/npc_policy/runs/message-throughput-joint-v1','1574dd8ec621a5fad12a8481432c44d1e9dcb9ea7899cc1b15b6d0a860157712'),
    'projection':('prototype/npc_policy/runs/projection-joint-v1','94ff299f734af821a7e0dc96037bd3b903d0935a6feabca3dd8dc4f1deeec13a')}
NAMES=tuple(f'{n}-{mode}' for n in (16,32,500) for mode in ('neural','rule'))

def sealed_root(kind):
    if kind not in ROOTS:raise ValueError('access audit unregistered root')
    folder,h=ROOTS[kind];return json.loads(bound_bytes(Path(folder)/'verification.json',h))

def bindings():
    frozen=sealed_root('projection')['sources']
    return {**frozen,**{p:sha(p) for p in ('prototype/npc_policy/learning_access_policy.py','prototype/npc_policy/unified_policy_v4.py','prototype/npc_policy/learning_access_audit.py')}}

def check_guards(guards):
    for file,h in guards.items():bound_bytes(file,h)

def input_guards():
    guards={}
    for kind,(folder,h) in ROOTS.items():
        root=Path(folder);proof=sealed_root(kind)
        if proof['integrity_status']!='PASS':raise ValueError('access audit nonadmitted prefix')
        guards[str(root/'verification.json')]=h;guards[str(root/'registration.json')]=proof['registration_sha256']
        for file,digest in proof['sources'].items():
            guards[file]=digest;p=Path(file);rel=p.relative_to(Path.cwd()) if p.is_absolute() else p
            guards[str(root/'source_snapshot'/rel)]=digest
        for row in proof['results']:
            if row['id'] not in NAMES:continue
            guards.update(row.get('lineage_guards',{}))
            for seg in row['segments']:
                for file,digest in seg['artifacts'].items():
                    p=Path(file);guards[str(p if p.is_absolute() or kind=='projection' else Path(seg['path'])/p)]=digest
    check_guards(guards);return guards

def analyze(row):
    v=row['view'];pref=row['preferences'];plan=row['plan_before'];c=previous.options(v,pref,plan);record=row['policy'];selected=row['selected']
    ids=[q['id'] for q in c];index=record['selected'];source=record['source']
    if (row['actor']!=v['actor'] or record['feature_schema']!=previous.SCHEMA or record.get('model_fallback') is not False or
        type(index) is not int or not 0<=index<len(c) or record['candidate_ids']!=ids or record['selected_id']!=ids[index] or not equal(selected,c[index])):raise ValueError('access audit changed original candidate/selection')
    old_p,old_ok=previous.targets(v,pref,plan,c)
    if source=='UNIFIED_NEURAL_POLICY_V3':
        x=previous.encode(v,pref,plan,c)
        if not equal(record['features'],x.tolist()):raise ValueError('access audit changed original model features')
    elif source=='RULE_UNIFIED_RUBRIC_V3':
        if record['features']!=[] or not equal(record['scores'],old_p.tolist()):raise ValueError('access audit changed original rule result')
    elif source=='PROGRAM_INACTIVE_OR_SINGLE':
        if len(c)!=1 or record['features']!=[] or record['scores']!=[]:raise ValueError('access audit inactive source')
    else:raise ValueError('access audit unknown decision source')
    if source!='PROGRAM_INACTIVE_OR_SINGLE':
        scores=np.asarray(record['scores'])
        if scores.shape!=(len(c),) or not np.isfinite(scores).all() or int(scores.argmax())!=index:raise ValueError('access audit invalid original scores')
    facts=[access.facts(v,q) for q in c];new_p,new_ok=policy.targets(v,pref,plan,c)
    has_busy=any(f['occupancy']=='KNOWN_BUSY' for f in facts);unchanged=np.array_equal(old_p,new_p) and np.array_equal(old_ok,new_ok)
    if not has_busy and not unchanged:raise ValueError('access audit unknown/nonlearning labels changed')
    if any(f['applicable'] for f in facts):
        x=policy.encode(v,pref,plan,c)
        if not np.array_equal(x[:,:144],previous.encode(v,pref,plan,c)):raise ValueError('access audit altered old feature prefix')
    return dict(candidates=c,facts=facts,selected_facts=facts[index],has_known_busy=has_busy,labels_exactly_equal=bool(unchanged),
        old_selected_acceptable=bool(old_ok[index]),new_selected_acceptable=bool(new_ok[index]),
        old_probability=old_p.tolist(),new_probability=new_p.tolist(),old_acceptable=old_ok.tolist(),new_acceptable=new_ok.tolist())

def release_messages(view,copy_id):
    return [m for m in view['responsive']['messages'] if m.get('kind')=='copy_available' and m.get('copy')==copy_id
        and access.timestamp(m.get('received_at')) and m['received_at']<=view['at']]

def rejection_marker(view,copy_id):return dict(at=view['at'],seen=[m['id'] for m in release_messages(view,copy_id)])

def repeat_kind(before,view,copy_id):
    if before is None:return 'first_rejected_try_within_this_audit_slice'
    newer=any(m['received_at']>=before['at'] and m['id'] not in before['seen'] for m in release_messages(view,copy_id))
    return 'repeat_after_new_release_signal' if newer else 'repeat_without_new_release_signal'

def audit_path(kind,row,guards,cases):
    counts=Counter();last={};source_counts=Counter();captured=set()
    for segment in row['segments']:
        path=Path(segment['path'])/'trace.jsonl.gz';key=str(path)
        if key not in guards:
            key=next((p for p in guards if Path(p).resolve()==path.resolve()),None)
        if key is None:raise ValueError('access audit missing trace binding')
        raw=bound_bytes(path,guards[key]);segment_sources=Counter()
        with gzip.open(io.BytesIO(raw),'rt',encoding='utf-8') as stream:
            for line_no,line in enumerate(stream,1):
                r=json.loads(line)
                if r.get('op')!='decision':continue
                for case in cases:
                    before=case['original_row']
                    if case['root']==kind and case['path_id']==row['id'] and 'next_actual_decision' not in case and before['actor']==r['actor'] and before['cid']!=r['cid']:
                        case['next_actual_decision']=copy.deepcopy(r);case['next_line_binding']=dict(trace=str(path),line=line_no,line_sha256=hashlib.sha256(line.encode('utf-8')).hexdigest())
                result=analyze(r);f=result['selected_facts'];counts['decision_frames']+=1;source_counts[r['policy']['source']]+=1;segment_sources[r['policy']['source']]+=1
                learning=any(x['applicable'] for x in result['facts']);known=sum(x['occupancy']=='KNOWN_BUSY' for x in result['facts'])
                counts['learning_candidate_frames']+=learning;counts['learning_candidates']+=sum(x['applicable'] for x in result['facts']);counts['known_busy_candidates']+=known
                counts['known_busy_candidate_frames']+=int(known>0);counts['changed_probability_or_acceptable_frames']+=not result['labels_exactly_equal']
                counts['no_known_busy_learning_frames_labels_exactly_preserved']+=bool(learning and not known and result['labels_exactly_equal'])
                rec=r.get('receipt')
                if not f['applicable']:continue
                counts['actual_selected_learning']+=1
                if rec:
                    counts['actual_selected_learning_accepted' if rec['accepted'] else 'actual_selected_learning_rejected']+=1
                if not rec or rec['accepted'] or rec['reason']!='copy_unavailable':category='unknown_actual_accepted' if rec and rec['accepted'] and f['occupancy']=='UNKNOWN' else None
                else:
                    category='known_busy_refused' if f['occupancy']=='KNOWN_BUSY' else 'unknown_refused'
                    counts['copy_unavailable_total']+=1;counts[category]+=1;counts[category+'_old_acceptable']+=result['old_selected_acceptable'];counts[category+'_new_acceptable']+=result['new_selected_acceptable']
                    copy_key=(r['actor'],f['copy_id']);repeat=repeat_kind(last.get(copy_key),r['view'],f['copy_id']);counts[repeat]+=1;last[copy_key]=rejection_marker(r['view'],f['copy_id'])
                wanted=(kind=='midterm' and category=='known_busy_refused') or (kind=='projection' and category in ('unknown_refused','unknown_actual_accepted'))
                if row['id']=='500-neural' and wanted and category not in captured:
                    captured.add(category);cases.append(dict(root=kind,path_id=row['id'],category=category,
                        line_binding=dict(trace=str(path),line=line_no,line_sha256=hashlib.sha256(line.encode('utf-8')).hexdigest(),trace_sha256=guards[key]),
                        original_row=copy.deepcopy(r),counterfactual_audit=result,
                        scope='personal view before actual choice; receipt/plan_after and next decision are subsequent feedback, not earlier model input'))
        expected=Counter({k:v for k,v in segment['result']['new_choices'].items() if v})
        if segment_sources!=expected:raise ValueError('access audit original choice count mismatch')
    if counts['copy_unavailable_total']!=counts['known_busy_refused']+counts['unknown_refused']:raise ValueError('access audit subset count')
    config=row['segments'][0]['result']['config']
    return dict(root=kind,path_id=row['id'],physical_world_group=f"seed:{config['seed']}",
        slice_scope='this registered tail only; repeats reset at each root/path, never lifetime counts',counts=dict(counts),historical_recorded_sources=dict(source_counts))

def run(output):
    folder=Path(output)
    if folder.exists():raise ValueError('preserve access audit evidence')
    source=bindings();check_guards(source);guards=input_guards();folder.mkdir(parents=True);results=[];cases=[]
    for kind in ROOTS:
        for row in sealed_root(kind)['results']:
            if row['id'] in NAMES:results.append(audit_path(kind,row,guards,cases))
    check_guards(guards);check_guards(source)
    totals=Counter()
    for row in results:totals.update(row['counts'])
    proof=dict(schema='learning-access-label-audit/0.1',integrity_status='PASS',scope='read-only original personal K/candidates; no World replay or model calls',
        roots={k:dict(path=p,sha256=h) for k,(p,h) in ROOTS.items()},sources=source,input_artifacts=guards,results=results,totals=dict(totals),
        policy=dict(schema=policy.SCHEMA,feature_count=len(policy.FEATURES),feature_sha256=policy.FEATURE_SHA,names=list(policy.FEATURES)),
        physical_world_groups=sorted({r['physical_world_group'] for r in results}),
        human_gold=False,eligible_for_GPU_training=False,training_gate='needs complete reencoded course, independent group split and trace replay admission; this is an audit not a training dataset',
        new_autonomous_choices=0,new_model_calls=0,new_GPU_training_count=0,old_default_replaced=False,behavior_improvement_validated=False)
    dump(folder/'audit.json',proof);dump(folder/'cases.json',dict(schema='learning-access-audit-cases/0.1',cases=cases))
    for file,h in source.items():
        path=Path(file);rel=path.relative_to(Path.cwd()) if path.is_absolute() else path;dest=folder/'source_snapshot'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(bound_bytes(path,h))
    print(json.dumps(dict(status='PASS',totals=dict(totals),results=[dict(root=r['root'],id=r['path_id'],counts=r['counts']) for r in results]),ensure_ascii=False),flush=True)
    return proof

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();run(a.output)
