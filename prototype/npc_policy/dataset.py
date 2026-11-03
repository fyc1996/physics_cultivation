"""Continuous shared trajectories, grouped splits and bounded numerical caches."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import random
import shutil
import sys
import time

import numpy as np

from .contracts import DecisionRequest, PolicyManifest, validate_experiment
from .encoding import encode_requests, encoding_manifest, feature_spec
from .candidates import build_candidates
from .teacher import annotate, HeuristicBackend

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'prototype/shared_world'))
from native import NativeWorld
from simulation import Simulation
from knowledge import observe,ObservationIndex
from validation import check_world


def dump(path,value):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for data in iter(lambda:f.read(1024*1024),b''):h.update(data)
    return h.hexdigest()


def split_worlds(world_groups,seed):
    roots=sorted({w['root_history'] for w in world_groups})
    random.Random(seed).shuffle(roots)
    assignment={r:('train' if i<max(1,int(.7*len(roots))) else
                   'validation' if i<max(2,int(.85*len(roots))) else 'blind_test')
                for i,r in enumerate(roots)}
    if len({g['world_id'] for g in world_groups})!=len(world_groups):
        raise ValueError('duplicate world id')
    return {w['world_id']:assignment[w['root_history']] for w in world_groups}


def audit_dataset(rows):
    roots={}
    count=0
    for row in rows:
        group,split=row['group'],row['split']
        if group in roots and roots[group]!=split:
            raise ValueError('shared history crosses splits')
        roots[group]=split; count+=1
    return {'decisions':count,'world_groups':len(roots),'group_splits':roots}


def classify_outcome(receipts,goal,horizon=False):
    if goal and goal.get('status')=='completed': return 'observed_completed'
    if receipts and all(not r['accepted'] for r in receipts): return 'attempt_rejected'
    if horizon:return 'unsettled'
    return 'ongoing'


def source_hashes():
    paths=list((ROOT/'prototype/npc_policy').glob('*.py'))+list((ROOT/'prototype/shared_world').glob('*.py'))
    paths+=list((ROOT/'prototype/shared_world/cpp').glob('*.*'))
    paths+=list((ROOT/'prototype/npc_policy/native').glob('*.*'))
    paths+=[ROOT/'prototype/npc_policy/build/policy_ort.dll']
    paths+=[ROOT/'prototype/shared_world/build/shared_world.dll',ROOT/'prototype/shared_world/profile.json']
    return {str(p.relative_to(ROOT)).replace('\\','/'):sha(p) for p in paths if p.is_file()}


def collect_episode(config,policies,memory_monitor=None):
    from itertools import islice
    from .performance import PhaseTimer
    from .shortlist import candidate_context
    from .candidates import PROFILES
    from .recovery import write_checkpoint,read_checkpoint,verify_prefixes,canonical
    config=dict(config);explicit_profile='candidate_profile' in config
    explicit_selection={key for key in ('selection_mode','policy_seed') if key in config}
    explicit_feedback='feedback_profile' in config
    explicit_generation='generation_profile' in config;explicit_generation_settings='generation_settings' in config
    explicit_feedback_world='feedback_world_id' in config
    explicit_feedback_origin='feedback_world_id_origin' in config
    from prototype.shared_world import generation
    config.setdefault('audit_mode','streaming');path=Path(config['output'])
    config.setdefault('candidate_profile','legacy-v1')
    if config['candidate_profile'] not in PROFILES:raise ValueError('unknown candidate profile')
    meter=PhaseTimer('collect',background_load=config.get('background_load','unknown'),
                     includes={'periodic_checkpoint':bool(config.get('checkpoint_interval_hours'))})
    if path.exists() and any(path.iterdir()):raise ValueError('episode output already contains artifacts')
    path.mkdir(parents=True,exist_ok=True)
    started=time.perf_counter();n=0;sources=Counter();new_sources=Counter();new_people=set();prefix_calls=[]
    hashes=source_hashes()
    backend_class=type(policies).__module__+'.'+type(policies).__qualname__
    if config.get('archive_source'):
        for name,digest in hashes.items():
            target=path/'source_snapshot'/name;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/name,target)
            if sha(target)!=digest:raise ValueError('source changed during archive')
    identity=({'manifest_sha256':sha(policies.metadata_path)} if hasattr(policies,'metadata_path') else
              {'backend':policies.name,'seed':getattr(policies,'seed',None),'explore':getattr(policies,'explore',None)})
    if hasattr(policies,'model_manifest_paths'):identity['model_manifests']=[sha(p) for p in policies.model_manifest_paths]
    if not hasattr(policies,'metadata_path'):identity['rubric']=__import__('prototype.npc_policy.teacher',fromlist=['CURRENT_RUBRIC']).CURRENT_RUBRIC
    if hasattr(policies,'metadata_path'):config['model_manifest_path']=str(policies.metadata_path)
    resume=config.get('resume_from');checkpoint=None;old=None
    if resume:
        with meter.measure('checkpoint_read_and_verify'):
            old,snapshot=read_checkpoint(resume)
            verify_prefixes(resume,old)
        if not explicit_profile:config['candidate_profile']=old['configuration'].get('candidate_profile','legacy-v1')
        if config['candidate_profile'] not in PROFILES:raise ValueError('unknown saved candidate_profile')
        if 'record_candidate_context' not in config:
            config['record_candidate_context']=old['configuration'].get('record_candidate_context',False)
        if 'record_feedback_context' not in config:
            config['record_feedback_context']=old['configuration'].get('record_feedback_context',False)
        saved_feedback=old['configuration'].get('feedback_profile','legacy-v1')
        if explicit_feedback and config['feedback_profile']!=saved_feedback:
            raise ValueError('resume world configuration mismatch: feedback_profile')
        config['feedback_profile']=saved_feedback
        saved_feedback_world=old['configuration'].get('feedback_world_id',
            old['configuration'].get('root_history',old['configuration']['group']))
        if explicit_feedback_world and config['feedback_world_id']!=saved_feedback_world:
            raise ValueError('resume world configuration mismatch: feedback_world_id')
        config['feedback_world_id']=saved_feedback_world
        saved_origin=old['configuration'].get('feedback_world_id_origin',
            'explicit_world_id' if 'feedback_world_id' in old['configuration'] else 'legacy_lineage_alias')
        if explicit_feedback_origin and config['feedback_world_id_origin']!=saved_origin:
            raise ValueError('resume world configuration mismatch: feedback_world_id_origin')
        config['feedback_world_id_origin']=saved_origin
        saved_generation=old['configuration'].get('generation_profile','legacy-v1')
        if explicit_generation and config['generation_profile']!=saved_generation:
            raise ValueError('resume world configuration mismatch: generation_profile')
        config['generation_profile']=saved_generation
        saved_settings=generation.settings_for(saved_generation,old['configuration'].get('generation_settings'))
        if (explicit_generation_settings and
            generation.settings_for(saved_generation,config['generation_settings'])!=saved_settings):
            raise ValueError('resume world configuration mismatch: generation_settings')
        config['generation_settings']=saved_settings
        for key,default in (('selection_mode','argmax-v1'),('policy_seed',0)):
            saved=old['configuration'].get(key,default)
            if key in explicit_selection and config[key]!=saved:
                raise ValueError('resume world configuration mismatch: '+key)
            config[key]=saved
        if not old.get('execution_bindings'):raise ValueError('resume execution identity unknown; use original build')
        changed=old['backend_identity']!=identity or old['execution_bindings']!=hashes or old.get('backend_class')!=backend_class
        if changed and not config.get('allow_execution_branch'):
            raise ValueError('resume execution identity/model mismatch; explicit execution branch required')
        # The default is historical legacy only for a fresh world, not a resumed profile.
        if 'candidate_profile' not in old['configuration'] and config['candidate_profile']!='legacy-v1':
            raise ValueError('resume world configuration mismatch: candidate_profile')
        for key in ('population','seed','scarcity','preference_shift','message_delay','group','split','candidate_profile'):
            value=old['configuration'].get(key,0 if key in ('preference_shift','message_delay') else 1 if key=='scarcity' else 'legacy-v1' if key=='candidate_profile' else None)
            if key in config and config[key]!=value:raise ValueError('resume world configuration mismatch: '+key)
            if value is not None:config[key]=value
        config['root_history']=old['configuration'].get('root_history',old['configuration']['group'])
        config['execution_branch']=bool(changed)
        config['origin_source_sha256']=old['execution_bindings']
        config['origin_backend_identity']=old['backend_identity']
        references=old['configuration'].get('lineage_model_manifests',[])+[old['configuration'].get('model_manifest_path')]
        if hasattr(policies,'metadata_path'):references.append(str(policies.metadata_path))
        config['lineage_model_manifests']=list(dict.fromkeys(p for p in references if p))
    from .selection import validate_settings,SCHEMA as SELECTION_SCHEMA
    config.setdefault('generation_profile','legacy-v1')
    config['generation_settings']=generation.settings_for(config['generation_profile'],config.get('generation_settings'))
    from . import feedback
    config.setdefault('feedback_profile','receipt-v1' if getattr(policies,'requires_feedback',False) else 'legacy-v1')
    if config['feedback_profile'] not in feedback.PROFILES:raise ValueError('unknown feedback_profile')
    if type(config.get('record_feedback_context',False)) is not bool:raise ValueError('feedback context capture flag')
    config['record_feedback_context']=(config.get('record_feedback_context',False) or
        config['feedback_profile']=='receipt-v1' or getattr(policies,'requires_feedback',False))
    config.setdefault('selection_mode','argmax-v1');config.setdefault('policy_seed',0)
    validate_settings(config['selection_mode'],config['policy_seed'])
    if hasattr(policies,'configure_selection'):
        policies.configure_selection(config['selection_mode'],config['policy_seed'])
        config['score_selection_schema']=SELECTION_SCHEMA
    elif config['selection_mode']!='argmax-v1':raise ValueError('selection_mode requires score policy backend')
    elif config['policy_seed']!=0:raise ValueError('policy_seed requires a backend that forwards selection settings')
    init_begin=time.perf_counter()
    initial_generation=(generation.generate(config['population'],config['seed'],config.get('scarcity',1),
                        config['generation_settings']) if config['generation_profile']!='legacy-v1' else None)
    world=NativeWorld(config['population'],config['seed'],config.get('scarcity',1))
    try:
        if initial_generation:
            with meter.measure('initial_generation_native_validation'):generation.initialize(world,initial_generation)
            if resume:
                previous=Path(resume)/'initial-generation.json'
                if not previous.exists() or generation.canonical(json.loads(previous.read_text(encoding='utf-8')))!=generation.canonical(initial_generation):
                    raise ValueError('resume initial generation provenance mismatch')
            dump(path/'initial-generation.json',initial_generation)
    except BaseException:
        world.close();raise
    world_init_ms=(time.perf_counter()-init_begin)*1000
    meter.add('world_init',world_init_ms)
    if hasattr(policies,'world_ref'):policies.world_ref=config['group']
    initial=world.state() if not resume else json.loads(Path(resume,'initial.debug.json').read_text(encoding='utf-8'))
    dump(path/'initial.debug.json',initial)
    out=gzip.open(path/'decisions.jsonl.gz','wt',encoding='utf-8')
    execution=gzip.open(path/'execution.jsonl.gz','wt',encoding='utf-8')
    calls_out=gzip.open(path/'native_calls.jsonl.gz','wt',encoding='utf-8')
    evidence_hashes={k:hashlib.sha256() for k in ('decisions','execution','native_calls')}
    contexts={};feedback_contexts={}
    config.setdefault('feedback_world_id',config['group'])
    config.setdefault('feedback_world_id_origin','explicit_world_id' if explicit_feedback_world else 'world_group')
    feedback_world_id=feedback.world_identity(config)
    def candidates_for_person(view):
        options=build_candidates(view,profile=config['candidate_profile'])
        if config.get('record_candidate_context') and options:
            contexts[(view['actor'],view['version'])]=candidate_context(view,config['candidate_profile'])
        if config['record_feedback_context'] and options:
            feedback_contexts[(view['actor'],view['version'])]=feedback.capture(view,feedback_world_id,len(sim.traces))
        return options
    def emit(label,stream,row):
        line=canonical(row);stream.write(line);evidence_hashes[label].update(line.encode('utf-8'))
    def record(decision):
        nonlocal n
        req=DecisionRequest.from_dict(decision['request'])
        with meter.measure('teacher_annotation'):
            annotation=annotate(req).to_dict()
        row={'schema':'npc-policy-trajectory/0.1','group':config['group'],'split':config['split'],
             'trajectory_id':f"{config['group']}/npc-{req.actor_id}",'decision_index':n,
             'request':req.to_dict(),'annotation':annotation,'chosen':decision['choice'],
             'source':decision['source'],'phase':decision['phase'],'call_id':decision.get('call_id'),
             'model_sha256':decision.get('model_sha256')}
        if config.get('record_candidate_context'):
            row['candidate_context']=contexts.pop((req.actor_id,req.k_version))
        if 'selection' in decision:row['selection']=decision['selection']
        if config['record_feedback_context']:
            context=feedback_contexts.pop((req.actor_id,req.k_version))
            row['feedback_context']=context
            row['feedback_extension_sha256']=hashlib.sha256(feedback.extension_rows(req,context).tobytes()).hexdigest()
            row['feedback_feature_sha256']=feedback.FEATURE_SPEC['sha256']
            row['feedback_proposal']=feedback.propose(req,context)
            from .feature_registry import FEEDBACK_SCHEMA
            row['feedback_consumed_by_model']=decision.get('feature_schema')==FEEDBACK_SCHEMA and decision['source']=='NETWORK_NEW'
        emit('decisions',out,row)
        sources[decision['source']]+=1;new_sources[decision['source']]+=1;n+=1
        if decision['source']=='NETWORK_NEW':new_people.add(req.actor_id)
    if hasattr(policies,'set_feedback_provider'):
        policies.set_feedback_provider(lambda req:feedback_contexts[(req.actor_id,req.k_version)])
    sim=Simulation(world,policies,seed=initial_generation['streams']['scheduler'] if initial_generation else config['seed'],
        initial_preferences=[p['preferences'] for p in initial_generation['actors']] if initial_generation else None,
        preference_shift=config.get('preference_shift',0),
        message_delay=config.get('message_delay',0),event_driven=True,candidate_factory=candidates_for_person,
        decision_observer=record,retain_policy_payloads=False,compact_observations=config.get('compact_observations',True),
        receipt_feedback=config['feedback_profile']=='receipt-v1',feedback_world_id=feedback_world_id)
    if old:
        restore_begin=time.perf_counter()
        sim.loads(snapshot)
        meter.add('snapshot_restore',(time.perf_counter()-restore_begin)*1000)
        prefix_begin=time.perf_counter()
        for row in islice(read_rows(Path(resume)/'decisions.jsonl.gz'),old['counts']['decisions']):
            emit('decisions',out,row);sources[row['source']]+=1;n+=1
        if n!=old['counts']['decisions']:raise ValueError('resume missing decision prefix')
        sim.traces=list(islice(read_rows(Path(resume)/'execution.jsonl.gz'),old['counts']['traces']))
        prefix_calls=list(islice(read_rows(Path(resume)/'native_calls.jsonl.gz'),old['counts']['calls']))
        if len(sim.traces)!=old['counts']['traces'] or len(prefix_calls)!=old['counts']['calls']:
            raise ValueError('resume missing execution/call prefix')
        for t in sim.traces:emit('execution',execution,t)
        for c in prefix_calls:emit('native_calls',calls_out,c)
        for backend in (getattr(policies,'current',None),getattr(policies,'historical',None),policies):
            if backend and hasattr(backend,'calls'):
                prefix=backend.world_ref+'/native-batch-'
                backend.call_offset=max((int(c['call_id'][len(prefix):])+1 for c in prefix_calls if c['call_id'].startswith(prefix)),default=0)
        meter.add('evidence_prefix_copy',(time.perf_counter()-prefix_begin)*1000)
    historical=n;trace_cursor=len(sim.traces)
    config['compact_observations']=sim.compact_observations
    call_backends=([policies.current,policies.historical] if hasattr(policies,'current') else
                   [policies] if hasattr(policies,'calls') else [])
    call_positions={id(b):0 for b in call_backends}
    reevaluate_at=old['reevaluate_at'] if old else config.get('reevaluate_at',config['rounds']//2)
    def sync_evidence():
        nonlocal trace_cursor
        for t in sim.traces[trace_cursor:]:emit('execution',execution,t)
        trace_cursor=len(sim.traces)
        for b in call_backends:
            for c in b.calls[call_positions[id(b)]:]:emit('native_calls',calls_out,c)
            call_positions[id(b)]=len(b.calls)
        for f in (out,execution,calls_out):f.flush()
    checkpoint_error=None
    def checkpoint_now():
        nonlocal checkpoint,checkpoint_error
        sync_evidence()
        try:
            with meter.measure('checkpoint_build_and_write'):
                checkpoint=write_checkpoint(path,sim,config,identity,{'decisions':n,'traces':len(sim.traces),
                    'calls':len(prefix_calls)+len(getattr(policies,'calls',[]))},reevaluate_at,
                    {k:h.hexdigest() for k,h in evidence_hashes.items()},hashes,backend_class)
            checkpoint_error=None
        except (ValueError,OSError,MemoryError) as e:checkpoint_error=str(e)
    status='complete';error=None;safe_boundary=True
    checkpoint_now()  # A hard interruption during the first tick can return here.
    try:
        for hour in range(config['rounds']):
            if time.perf_counter()-started>config.get('wall_limit_seconds',1800):raise TimeoutError('episode wall budget')
            if hour>=config.get('stop_after_hours',config['rounds']):raise TimeoutError('controlled hour budget')
            if memory_monitor and memory_monitor()>config.get('rss_budget_mib',8192)*1024*1024:raise MemoryError('episode process RSS budget')
            forced=sim.round==reevaluate_at
            phase='cold_start' if sim.round==0 else 'reevaluation' if forced else 'steady'
            safe_boundary=False
            sim.run(1,phase=phase,force_review=forced)
            safe_boundary=True;sync_evidence()
            interval=config.get('checkpoint_interval_hours',0)
            if interval and sim.round%interval==0:checkpoint_now()
            if config.get('progress_every_hours') and sim.round%config['progress_every_hours']==0:
                print(json.dumps({'event':'episode_progress','group':config['group'],'hours':sim.round,
                    'decisions':n,'wall_seconds':time.perf_counter()-started}),flush=True)
    except (Exception,KeyboardInterrupt) as e:
        status='incomplete';error=type(e).__name__+': '+str(e)
    finally:
        if safe_boundary:checkpoint_now()
        else:sync_evidence()
        for f in (out,execution,calls_out):f.close()
    if checkpoint_error and status=='complete':status='incomplete';error='checkpoint: '+checkpoint_error
    final_begin=time.perf_counter()
    final=world.state()
    if hasattr(policies,'calls'):dump(path/'model_manifest.json',policies.metadata)
    with gzip.open(path/'people.json.gz','wt',encoding='utf-8') as f:json.dump(sim.people,f,ensure_ascii=False,separators=(',',':'))
    with gzip.open(path/'observations.jsonl.gz','wt',encoding='utf-8') as f:
        observation_index=ObservationIndex(final) if sim.compact_observations else None
        for p in sim.people:
            v=observe(final,p['id'],p['K'],index=observation_index,compact=sim.compact_observations)
            f.write(json.dumps({'actor':p['id'],'final_observed':v,'goal':p['goal'],'plan':p['plan']},separators=(',',':'))+'\n')
    dump(path/'final.debug.json',final)
    meter.add('final_export_and_write',(time.perf_counter()-final_begin)*1000)
    for name,values in sim.timings.items():
        for value in values:meter.add(name,value)
    report={'path':str(path),'group':config['group'],'split':config['split'],'configuration':config,
        'status':status,'error':error,'decisions':n,'sources':dict(sources),'population':len(sim.people),
        'historical_decisions':historical,'new_decisions':n-historical,'network_coverage_new':len(new_people),
        'new_decision_sources':dict(new_sources),
        'execution_branch':config.get('execution_branch',False),'origin_source_sha256':config.get('origin_source_sha256'),
        'backend_class':backend_class,'root_history':config.get('root_history',config['group']),
        'network_coverage':len({d['actor'] for d in sim.decision_log if d['source']=='NETWORK_NEW'}),
        'attempt_rejections':sum(not t['receipt']['accepted'] for t in sim.traces),'strategies':sim.report()['strategies'],
        'replans':sim.report()['replans'],'correctness_errors':check_world(final),
        'checkpoint_readable':checkpoint is not None,'checkpoint_error':checkpoint_error,
        'checkpoint_world_at':checkpoint['world_at'] if checkpoint else None,
        'checkpoint_is_final':bool(safe_boundary and checkpoint and checkpoint['world_at']==final['now'] and checkpoint['counts']['decisions']==n),
        'stopped_at_safe_boundary':safe_boundary,
        'world_seconds':final['now']-initial['now'],'wall_seconds':time.perf_counter()-started,
        'world_init_ms':world_init_ms,'source_sha256':hashes,'timings':dict(sim.timings),
        'phase_measurements':meter.report(),
        'historical_world_seconds':old['world_at']-initial['now'] if old else 0,
        'teacher':'heuristic_k_only_unreviewed','human_gold':False}
    report['initial_generation_sha256']=initial_generation['sha256'] if initial_generation else None
    if hasattr(policies,'metadata_path'):
        report.update(model_manifest_sha256=sha(policies.metadata_path),model_manifest_path=str(policies.metadata_path))
    if hasattr(policies,'model_manifest_paths'):
        report['model_manifest_paths']=policies.model_manifest_paths
        report['model_manifest_digests']={p:sha(p) for p in policies.model_manifest_paths}
    if config.get('lineage_model_manifests'):
        report['model_manifest_paths']=list(dict.fromkeys(report.get('model_manifest_paths',[])+config['lineage_model_manifests']))
        report['model_manifest_digests']={p:sha(p) for p in report['model_manifest_paths']}
    dump(path/'episode.json',report);world.close();return report


def read_rows(path):
    with gzip.open(path,'rt',encoding='utf-8') as f:
        for line in f:yield json.loads(line)


def sample_phases(rows,seed,per_phase=500):
    rng=random.Random(seed); buckets={}; counts=Counter()
    for row in rows:
        phase=row['phase'];counts[phase]+=1
        bucket=buckets.setdefault(phase,[])
        if len(bucket)<per_phase:bucket.append(row)
        else:
            index=rng.randrange(counts[phase])
            if index<per_phase:bucket[index]=row
    return sorted([r for values in buckets.values() for r in values],key=lambda r:r['decision_index'])


def pack_episodes(episodes,path,manifest,relabel=False,maximum_effective_decisions=20000):
    from . import feature_registry as registry,feedback
    from .recovery import canonical
    feedback_layout=manifest.feature_schema==registry.FEEDBACK_SCHEMA
    audit_dataset([{'group':e.get('root_history',e['group']),'split':e['split']}
                   for e in episodes if e['split'] in ('train','validation')])
    roots={e['group']:e.get('root_history',e['group']) for e in episodes}
    source_audits=[]
    if feedback_layout:
        seed_splits={}
        for e in episodes:
            seed=e['configuration']['seed']
            if seed in seed_splits and seed_splits[seed]!=e['split']:raise ValueError('generation seed crosses splits')
            seed_splits[seed]=e['split']
        authoritative=[]
        for e in episodes:
            recorded=json.loads(Path(e['path'],'episode.json').read_text(encoding='utf-8'))
            for field in ('group','split','configuration','population','decisions','source_sha256'):
                if canonical(e.get(field))!=canonical(recorded.get(field)):
                    raise ValueError('episode metadata/configuration binding: '+field)
            if e.get('root_history',e['group'])!=recorded.get('root_history',recorded['group']):
                raise ValueError('episode metadata root_history binding')
            recorded['path']=e['path'];authoritative.append(recorded)
        episodes=authoritative
        audit_dataset([{'group':e.get('root_history',e['group']),'split':e['split']} for e in episodes])
        roots={e['group']:e.get('root_history',e['group']) for e in episodes}
        from .evaluate import audit_run
        for e in episodes:
            if e['split'] not in ('train','validation'):raise ValueError('do not pack validation-test/blind episodes as training sources')
            verified=audit_run(e['path'])
            if verified['errors'] or not verified['world_replay_performed'] or verified.get('audit_status','complete')!='complete':
                raise ValueError('feedback source episode audit incomplete/failed')
            target=Path(e['path'])/'packing-audit.json';dump(target,verified)
            source_audits.append({'path':str(target),'sha256':sha(target),
                'decisions_sha256':sha(Path(e['path'])/'decisions.jsonl.gz')})
    path=Path(path); path.mkdir(parents=True,exist_ok=True)
    audits=[]; coverage={}; rng=random.Random(311)
    def scoped_rows(episode):
        for row in read_rows(Path(episode['path'])/'decisions.jsonl.gz'):
            if feedback_layout and (row.get('group')!=episode['group'] or row.get('split')!=episode['split']):
                raise ValueError('episode row group/split binding')
            yield row
    for split in ('train','validation'):
        rows=[]
        for episode in episodes:
            if episode['split']==split:
                rows.extend(sample_phases(scoped_rows(episode),
                                          seed=episode['configuration']['seed']+311))
        audits.extend({'group':roots[r['group']],'split':split} for r in rows)
        if not rows:raise ValueError('missing training/validation rows')
        rng.shuffle(rows)
        requests=[DecisionRequest.from_dict(r['request']) for r in rows]
        if relabel:
            for row,req in zip(rows,requests):
                row['annotation']=feedback.propose(req,row['feedback_context']) if feedback_layout else annotate(req).to_dict()
        source_decisions=len(rows)
        if feedback_layout:
            seen_wait=set();kept=[]
            for row,req in zip(rows,requests):
                if req.candidates[row['chosen']].strategy=='wait':
                    encoded=registry.encode([req],manifest,[row['feedback_context']])
                    signature=(roots[row['group']],req.actor_id,hashlib.sha256(encoded.features.tobytes()+
                        canonical(row['annotation']).encode()).hexdigest())
                    if signature in seen_wait:continue
                    seen_wait.add(signature)
                kept.append((row,req))
            rows=[r for r,q in kept];requests=[q for r,q in kept]
        largest=max(len(r.candidates) for r in requests)
        x=np.zeros((len(rows),largest,manifest.feature_count),np.float32)
        soft=np.zeros((len(rows),largest),np.float32)
        acceptable=np.zeros((len(rows),largest),bool); mask=np.zeros_like(acceptable)
        for i,(row,req) in enumerate(zip(rows,requests)):
            n=len(req.candidates)
            contexts=[row['feedback_context']] if feedback_layout else None
            x[i,:n]=registry.encode([req],manifest,contexts).features
            soft[i,:n]=row['annotation']['probabilities'];mask[i,:n]=True
            acceptable[i,row['annotation']['acceptable']]=True
        np.savez_compressed(path/f'{split}.npz',x=x,p=soft,acceptable=acceptable,mask=mask)
        coverage[split]={'decisions':len(rows),'groups':sorted({r['group'] for r in rows}),
                         'candidate_max':largest,'strategies':dict(Counter(c.strategy for r in requests for c in r.candidates)),
                         'annotation_sources':dict(Counter(r['annotation']['source'] for r in rows)),
                         'array_sha256':hashlib.sha256(x.tobytes()).hexdigest(),'file_sha256':sha(path/f'{split}.npz')}
        if feedback_layout:
            coverage[split].update(source_sampled_decisions=source_decisions,exact_wait_duplicates_removed=source_decisions-len(rows))
    audit=audit_dataset(audits)
    result={'schema':'npc-policy-dataset/0.1','coverage':coverage,'audit':audit,'policy_manifest':manifest.to_dict(),
            'feature_spec':registry.spec_for(manifest.feature_schema),'source_sha256':source_hashes(),'episodes':[str(Path(e['path'])/'episode.json') for e in episodes],
            'blind_test_opened':False,'annotation_review':'automatic_proposals_not_human_gold',
            'sampling':'per episode and phase reservoir up to500 each; root histories stay in same split',
            'maximum_effective_decisions':maximum_effective_decisions,
            'label_versions':sorted({r['annotation']['rubric'] for r in rows})}
    if feedback_layout:result['source_audits']=source_audits
    if audit['decisions']>maximum_effective_decisions:raise ValueError('effective sample budget')
    dump(path/'manifest.json',result)
    return result


def generate(config_path,output,reuse_root=None):
    config=json.loads(Path(config_path).read_text(encoding='utf-8'));validate_experiment(config)
    output=Path(output)
    if output.exists() and any(output.iterdir()):raise ValueError('dataset output exists')
    output.mkdir(parents=True,exist_ok=True)
    dump(output/'config.snapshot.json',config)
    episodes=[]
    for split in ('train','validation'):
        grid=config['generation_rules'][split]
        for i,(group,seed) in enumerate(zip(config['world_groups'][split],config['seed_pools'][split])):
            spec={k:grid[k][i%len(grid[k])] for k in ('populations','scarcity','preference_shift','message_delay')}
            spec['population']=spec.pop('populations')
            spec.update(group=group,seed=seed,split=split,rounds=24,output=str(output/'episodes'/group))
            reusable=Path(reuse_root)/'episodes'/group/'episode.json' if reuse_root else None
            if reusable and reusable.exists():
                episode=json.loads(reusable.read_text(encoding='utf-8'))
                for key in ('population','seed','split','scarcity','preference_shift','message_delay','rounds'):
                    if episode['configuration'][key]!=spec[key]:raise ValueError('reuse configuration mismatch')
                for name,digest in episode['source_sha256'].items():
                    if name.endswith('dataset.py'):continue  # only bounded selection/resume changed
                    if sha(ROOT/name)!=digest:raise ValueError('reused producer changed: '+name)
            else:
                episode=collect_episode(spec,HeuristicBackend(seed=seed+701,explore=True))
            episodes.append(episode)
            print(json.dumps({'event':'episode','group':group,'decisions':episode['decisions'],'status':episode['status']}),flush=True)
            if episode['status']!='complete' or episode['correctness_errors']:raise ValueError('episode failed')
    base=PolicyManifest.from_dict(config['policy_manifest'])
    sources=source_hashes()
    digest=hashlib.sha256(json.dumps(sources,sort_keys=True).encode()).hexdigest()
    manifest=encoding_manifest(PolicyManifest('shared-world-source:'+digest,base.content_binding))
    return pack_episodes(episodes,output,manifest)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--config',required=True);p.add_argument('--output',required=True)
    p.add_argument('--reuse-episodes')
    a=p.parse_args(); result=generate(a.config,a.output,a.reuse_episodes)
    print(json.dumps({'event':'dataset_ready','coverage':result['coverage']},ensure_ascii=False))
