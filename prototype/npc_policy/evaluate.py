"""Independent evidence linking, scoring replay, world replay and report metrics."""
import argparse
from collections import Counter,defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import statistics
import time
import os
from contextlib import ExitStack

import numpy as np

from .backend import NativePolicyBackend
from .contracts import DecisionRequest
from .encoding import encode_requests
from .teacher import annotate,CURRENT_RUBRIC
from .dataset import collect_episode,dump,read_rows
from .dataset import sha,ROOT

from native import NativeWorld
from validation import check_world


def quantiles(values):
    a=sorted(values)
    if not a:return {'count':0,'p50':None,'p95':None,'max':None}
    return {'count':len(a),'p50':statistics.median(a),'p95':a[min(len(a)-1,int(.95*len(a)))],'max':a[-1]}


def audit_run(path,replay=True,mode=None):
    started = time.perf_counter()
    result = _audit_mode_run(path,replay,mode)
    result.setdefault('audit_wall_seconds',time.perf_counter()-started)
    result['world_replay_performed'] = bool(replay and result.get('audit_status','complete')=='complete')
    from .performance import acceptance_report
    episode = json.loads(Path(path,'episode.json').read_text(encoding='utf-8'))
    memory_path = Path(path,'memory.json')
    memory = json.loads(memory_path.read_text(encoding='utf-8')) if memory_path.exists() else None
    audit_memory_path=Path(path,'audit-memory.json')
    audit_memory=json.loads(audit_memory_path.read_text(encoding='utf-8')) if (
        result.get('audit_mode')=='streaming' and audit_memory_path.exists()) else None
    result['acceptance'] = acceptance_report(episode,result,memory=memory,audit_memory=audit_memory)
    return result


def _audit_mode_run(path,replay=True,mode=None):
    report=json.loads(Path(path,'episode.json').read_text(encoding='utf-8'))
    mode=mode or report.get('configuration',{}).get('audit_mode','memory')
    if mode=='memory':return _audit_run(path,replay)
    if mode!='streaming':raise ValueError('audit mode')
    from .audit_store import DiskStore,AuditBudget
    from metrics import Sampler
    sampler=Sampler();sampler.start();started=time.perf_counter()
    def rss():
        rows=sampler.samples[-1].get('processes',{}) if sampler.samples else {}
        return sum(r['rss_bytes'] for r in rows.values())
    try:
        cfg=report['configuration']
        with DiskStore(path,wall_seconds=cfg.get('audit_wall_limit_seconds',1800),rss_check=rss,
                       rss_limit=cfg.get('rss_budget_mib',8192)*1024**2) as store:
            result=_audit_run(path,replay,store)
            result.update(audit_mode='streaming',audit_status='complete',indexed_decisions=report['decisions'],sqlite_cache_mib=8)
    except (AuditBudget,MemoryError) as e:
        result={'errors':[str(e) or 'audit_memory_error'],'audit_status':'incomplete','audit_mode':'streaming',
                'population':report['population'],'network_people':None,'submitted_people':None,'stage_pass':False}
    finally:
        memory=sampler.stop();dump(Path(path)/'audit-memory.json',memory)
    result['audit_wall_seconds']=time.perf_counter()-started
    result['audit_rss_highwater_mib']=max((v['rss_highwater_bytes']/1024**2 for r in memory['samples'] for v in r['processes'].values()),default=None)
    return result


def _audit_run(path,replay=True,store=None):
    path=Path(path)
    report=json.loads((path/'episode.json').read_text(encoding='utf-8'))
    # The current full replay materializes all K/trace rows. Do not turn a
    # long-window recording test into an unbounded audit-memory allocation.
    budget=report.get('configuration',{}).get('audit_max_decisions',20000)
    if store is None and report['decisions']>budget:
        return {'errors':['audit_decision_budget'],'audit_status':'incomplete',
                'population':report['population'],'network_people':None,'submitted_people':None,
                'successful_people':None,'stage_pass':False,'decision_budget':budget,
                'recorded_decisions':report['decisions'],'replay_is_new_model_participation':False}
    initial=json.loads((path/'initial.debug.json').read_text(encoding='utf-8'))
    final=json.loads((path/'final.debug.json').read_text(encoding='utf-8'))
    rows=store.sequence('decisions',read_rows(path/'decisions.jsonl.gz')) if store else list(read_rows(path/'decisions.jsonl.gz'))
    traces=store.sequence('traces',read_rows(path/'execution.jsonl.gz')) if store else list(read_rows(path/'execution.jsonl.gz'))
    errors=check_world(final)
    from prototype.shared_world import generation
    initial_generation=None;generation_verified=False
    try:
        profile=report['configuration'].get('generation_profile','legacy-v1')
        settings=generation.settings_for(profile,report['configuration'].get('generation_settings'))
        generation_file=path/'initial-generation.json'
        if profile!='legacy-v1':
            initial_generation=generation.generate(report['configuration']['population'],report['configuration']['seed'],
                report['configuration'].get('scarcity',1),settings)
            if generation.canonical(json.loads(generation_file.read_text(encoding='utf-8')))!=generation.canonical(initial_generation):
                raise ValueError('initial generation provenance')
            if report.get('initial_generation_sha256')!=initial_generation['sha256']:raise ValueError('initial generation digest')
            generation_verified=True
        elif generation_file.exists():raise ValueError('initial generation profile downgrade')
    except (ValueError,KeyError,TypeError,OSError):errors.append('initial_generation_binding')
    from .selection import validate_settings,SCHEMA as SELECTION_SCHEMA
    cfg=report['configuration']
    try:validate_settings(cfg.get('selection_mode','argmax-v1'),cfg.get('policy_seed',0))
    except ValueError:errors.append('selection_configuration')
    if cfg.get('score_selection_schema') not in (None,SELECTION_SCHEMA):errors.append('selection_configuration')
    # New execution bundles always contain the introduced decoder module.
    # A deletable configuration marker cannot downgrade their fresh suffix to
    # legacy. Historical prefixes still use their recorded format/authorization.
    selection_format_required=(cfg.get('score_selection_schema')==SELECTION_SCHEMA or
                               'prototype/npc_policy/selection.py' in report.get('source_sha256',{}))
    if len(rows)!=report['decisions']:errors.append('decision_row_count')
    by_request=store.requests if store else {r['request']['request_id']:r for r in rows}
    if len(by_request)!=len(rows):errors.append('duplicate_decision_id')
    rawcalls=read_rows(path/'native_calls.jsonl.gz') if (path/'native_calls.jsonl.gz').exists() else ()
    calls=store.sequence('calls',rawcalls) if store else list(rawcalls)
    evidence=store.mapping('evidence') if store else {}
    from . import feature_registry as registry
    feedback_layout_sha=registry.spec_for(registry.FEEDBACK_SCHEMA)['sha256']
    for call in calls:
        if call.get('actual_backend') not in ('cpp_onnxruntime_cpu','torch_directml_gpu'):
            errors.append('forged_backend_source')
        for binding_index,binding in enumerate(call['bindings']):
            key=tuple(binding)
            if key in evidence:errors.append('duplicate_native_binding')
            feedback_bindings=call.get('feedback_bindings',[])
            if feedback_bindings and len(feedback_bindings)!=len(call['bindings']):errors.append('feedback_call_binding')
            evidence[key]={'call_id':call['call_id'],'model_sha256':call['model_sha256'],
                'feature_sha256':call.get('feature_sha256'),
                'feedback_binding':feedback_bindings[binding_index] if binding_index<len(feedback_bindings) else None}
    network_people=set();new_network_people=set();submitted_people=set();new_submitted_people=set();success_people=set();regrets=[]
    historical=report.get('historical_decisions',0)
    historical_traces=0
    checked_contexts=0;has_feedback_context=False
    resume=report['configuration'].get('resume_from')
    if resume:
        from .recovery import read_checkpoint
        meta,_=read_checkpoint(resume)
        for key,default in (('selection_mode','argmax-v1'),('policy_seed',0)):
            if cfg.get(key,default)!=meta['configuration'].get(key,default):errors.append('resume_selection_configuration')
        historical_traces=meta['counts']['traces']
        from .recovery import verify_prefixes
        try:
            verify_prefixes(resume,meta);verify_prefixes(path,meta)
        except ValueError:errors.append('resume_evidence_prefix')
        changed=meta.get('execution_bindings')!=report['source_sha256'] or meta.get('backend_class')!=report.get('backend_class')
        if changed and not(report.get('execution_branch') and report['configuration'].get('allow_execution_branch')):
            errors.append('resume_execution_identity')
        if report.get('execution_branch') and report.get('origin_source_sha256')!=meta.get('execution_bindings'):
            errors.append('resume_execution_origin')
        if meta['counts']['decisions']!=historical:errors.append('resume_prefix_binding')
        from itertools import islice
        for i,oldrow in enumerate(islice(read_rows(Path(resume)/'decisions.jsonl.gz'),historical)):
            if rows[i]!=oldrow:errors.append('resume_prefix_binding')
    elif historical:errors.append('resume_prefix_binding')
    for row in rows:
        has_feedback_context=has_feedback_context or bool(row.get('feedback_context',{}).get('ledger'))
        req=DecisionRequest.from_dict(row['request'])
        context=row.get('candidate_context')
        required=report['configuration'].get('record_candidate_context') and row['decision_index']>=historical
        if context is not None:
            from .shortlist import validate_context
            try:
                validate_context(context,row['request'],report['configuration'].get('candidate_profile','legacy-v1'))
                checked_contexts+=1
            except (ValueError,KeyError,TypeError,IndexError):errors.append('candidate_context_binding')
        elif required:errors.append('candidate_context_missing')
        choice=row['chosen']
        if type(choice) is not int or not 0<=choice<len(req.candidates):errors.append('invalid_choice');continue
        if row['source']=='NETWORK_NEW':
            network_people.add(req.actor_id)
            if row['decision_index']>=historical:new_network_people.add(req.actor_id)
            if (req.request_id,req.actor_id,req.k_version) not in evidence:
                errors.append('missing_native_evidence')
            else:
                proof=evidence.get((req.request_id,req.actor_id,req.k_version))
                if row.get('call_id')!=proof['call_id'] or row.get('model_sha256')!=proof['model_sha256']:
                    errors.append('network_call_binding')
        annotation=annotate(req)
        regrets.append(max(annotation.utilities)-annotation.utilities[choice])
    by_command=store.mapping('commands') if store else {}
    step_cursors=Counter();cash_spent=Counter();known_closed={}
    need_feedback=cfg.get('feedback_profile')=='receipt-v1' or has_feedback_context
    feedback_attempts=store.receipt_index(traces) if store and need_feedback else defaultdict(list)
    for trace_index,trace in enumerate(traces):
        i=trace['decision']
        if not 0<=i<len(rows) or trace['actor']!=rows[i]['request']['actor_id']:
            errors.append('execution_actor_binding');continue
        row=rows[i];req=DecisionRequest.from_dict(row['request']);selected=req.candidates[row['chosen']]
        if trace_index>=historical_traces:new_submitted_people.add(trace['actor'])
        if trace['at']<req.at:errors.append('execution_before_authorization')
        if trace['at']-req.at>selected.budget['seconds']:errors.append('execution_time_budget')
        allowed={'NETWORK_NEW':('NETWORK_NEW','NETWORK_POLICY_REUSE'),
                 'RULE_BASELINE':('RULE_BASELINE',),'MODEL_NEW':('MODEL_NEW','MODEL_POLICY_REUSE')}.get(row['source'],(row['source'],))
        if trace['source'] not in allowed:errors.append('execution_source_binding')
        cursor=step_cursors[i]
        if cursor>=len(selected.steps) or dict(selected.steps[cursor])!=trace['step']:
            errors.append('execution_step_authorization')
        if trace['K_version']<req.k_version:errors.append('execution_knowledge_binding')
        if trace['receipt']['accepted']:step_cursors[i]+=1
        terms=selected.terms or {};verb=trace['step']['verb']
        if need_feedback and not trace['receipt']['accepted'] and trace.get('command_id'):
            partner=terms.get('maker') if terms and trace['step'].get('target')==terms.get('id') else None
            if store:feedback_attempts.add(trace['actor'],trace_index,partner)
            else:feedback_attempts[trace['actor']].append((trace_index,trace,partner))
        cost=terms.get('price',0) if verb=='accept' and terms.get('kind') in ('sell','teach') else trace['step'].get('price',0) if verb=='commission' else 0
        if trace['receipt']['accepted']:cash_spent[i]+=cost
        if cash_spent[i]>selected.budget['cash']:errors.append('execution_cash_budget')
        target=trace['step'].get('target')
        closed=known_closed.setdefault(trace['actor'],set())
        if verb in ('accept','decline') and target in closed:errors.append('known_closed_offer_retry')
        if verb=='accept' and (trace['receipt']['accepted'] or trace['receipt']['reason']=='offer_closed'):closed.add(target)
        if verb=='decline' and trace['receipt']['accepted']:closed.add(target)
        if trace.get('command_id'):
            if trace['command_id'] in by_command:errors.append('duplicate_command_evidence')
            by_command[trace['command_id']]=trace
        submitted_people.add(trace['actor'])
        if trace['receipt']['accepted']:success_people.add(trace['actor'])
        if trace['source'] in ('NETWORK_NEW','NETWORK_POLICY_REUSE') and rows[i]['source']!='NETWORK_NEW':
            errors.append('reuse_without_network_authorization')
    model_path=report.get('model_manifest_path')
    people=json.loads(gzip.open(path/'people.json.gz','rt',encoding='utf-8').read())
    from . import feedback
    from prototype.shared_world import receipt_feedback as receipt_records
    feedback_profile=cfg.get('feedback_profile','legacy-v1');checked_feedback=0;feedback_known_rows=0
    feedback_model_people=set();feedback_model_choices=0;new_network_choices=0
    tracked_people=any('receipt_feedback' in p for p in people)
    if feedback_profile not in feedback.PROFILES or (feedback_profile=='receipt-v1')!=tracked_people:
        errors.append('feedback_configuration')
    pointer=path/'checkpoint.latest.json'
    if pointer.exists():
        saved_config=json.loads(pointer.read_text(encoding='utf-8'))['configuration']
        saved_profile=saved_config.get('feedback_profile','legacy-v1')
        if saved_profile!=feedback_profile:errors.append('feedback_configuration')
        if feedback.world_identity(saved_config)!=feedback.world_identity(cfg):errors.append('feedback_configuration')
        if (saved_config.get('generation_profile','legacy-v1')!=cfg.get('generation_profile','legacy-v1') or
            saved_config.get('generation_settings',{})!=cfg.get('generation_settings',{})):
            errors.append('initial_generation_binding')
    feedback_world_id=feedback.world_identity(cfg)
    for row in rows:
        request_key=(row['request']['request_id'],row['request']['actor_id'],row['request']['k_version'])
        native_proof=evidence.get(request_key,{})
        consumes=(row['source']=='NETWORK_NEW' and native_proof.get('feature_sha256')==feedback_layout_sha)
        is_new=row['decision_index']>=historical and row['source']=='NETWORK_NEW'
        if is_new:new_network_choices+=1
        context=row.get('feedback_context')
        if context is None:
            if feedback_profile=='receipt-v1' or consumes or cfg.get('record_feedback_context') and row['decision_index']>=historical:
                errors.append('feedback_context_missing')
            continue
        try:
            req=DecisionRequest.from_dict(row['request'])
            if feedback_profile=='receipt-v1':
                feedback.audit_context(context,req,feedback_attempts[req.actor_id],feedback_world_id,initial['now'],len(traces))
                feedback_known_rows+=1
            else:
                feedback.validate_context(context,req)
                if (context['ledger'] is not None or context['world_id']!=feedback_world_id or
                    context['execution_cutoff']>len(traces)):raise ValueError('unknown feedback source/profile')
            checked_feedback+=1
            extension=feedback.extension_rows(req,context)
            if (row.get('feedback_feature_sha256')!=feedback.FEATURE_SPEC['sha256'] or
                row.get('feedback_extension_sha256')!=hashlib.sha256(extension.tobytes()).hexdigest()):
                errors.append('feedback_feature_binding')
            if row.get('feedback_proposal')!=feedback.propose(req,context):errors.append('feedback_proposal_binding')
            if row.get('feedback_consumed_by_model') is not consumes:errors.append('feedback_model_coverage')
            if consumes and native_proof.get('feedback_binding')!=registry.context_digest(context):errors.append('feedback_call_binding')
            if consumes and is_new:feedback_model_people.add(req.actor_id);feedback_model_choices+=1
        except (ValueError,KeyError,TypeError,IndexError):errors.append('feedback_source_binding')
    if tracked_people:
        for person in people:
            try:
                expected=receipt_records.create(person['id'],feedback_world_id,initial['now'])
                for _,trace,partner in feedback_attempts[person['id']]:
                    receipt_records.receive(expected,trace['actor'],trace['command_id'],trace['at'],trace['K_version'],
                                            trace['step'],trace['receipt'],partner=partner)
                if person.get('receipt_feedback')!=expected:raise ValueError('feedback final receipt state')
                if person.get('K') and person['K'].get('receipt_feedback')!=expected:
                    raise ValueError('feedback final personal K')
            except (ValueError,KeyError,TypeError):errors.append('feedback_source_binding')
    goal_times={}
    for person in people:
        for goal in person['goals_history']+([person['goal']] if person['goal'] else []):
            if goal['status']=='completed':
                for proof in goal.get('evidence',[]):
                    if type(proof.get('at')) is int:goal_times.setdefault(proof['at'],set()).add(person['id'])
    observed_states={}
    score_error=0.;replayed_commands=0
    model_paths=report.get('model_manifest_paths',[])+([model_path] if model_path else [])
    if network_people and not model_paths:errors.append('model_manifest_evidence_missing')
    if model_paths and calls and replay:
        with ExitStack() as stack:
            models={}
            for model_reference in set(model_paths):
                recorded=report.get('model_manifest_digests',{}).get(model_reference)
                if model_reference==model_path:recorded=report.get('model_manifest_sha256')
                if recorded and sha(model_reference)!=recorded:errors.append('deployment_manifest_digest')
                policy=stack.enter_context(NativePolicyBackend(model_reference))
                models[policy.manifest.model_sha256]=policy
            for call in calls:
                backend=models.get(call['model_sha256'])
                if backend is None:errors.append('native_model_digest');continue
                requests=[]
                for request_id,actor,k in call['bindings']:
                    row=by_request.get(request_id)
                    if row is None:errors.append('missing_call_request');continue
                    req=DecisionRequest.from_dict(row['request'])
                    if (req.actor_id,req.k_version)!=(actor,k):errors.append('native_actor_binding')
                    requests.append(req)
                if not requests:continue
                try:
                    contexts=[by_request[req.request_id].get('feedback_context') for req in requests] if backend.requires_feedback else None
                    encoded=backend.encode(requests,contexts)
                except (ValueError,KeyError,TypeError):errors.append('native_feedback_input');continue
                if call.get('feature_sha256')!=backend.feature_spec['sha256']:errors.append('native_feature_binding')
                if hashlib.sha256(encoded.features.tobytes()).hexdigest()!=call['input_sha256']:
                    errors.append('native_input_digest')
                if encoded.offsets.tolist()!=call['offsets']:errors.append('native_offsets')
                expected=np.asarray(call['scores'],np.float32);actual=backend.score(encoded.features)
                if expected.shape!=actual.shape:errors.append('native_score_shape');continue
                score_error=max(score_error,float(np.abs(actual-expected).max()))
                if not np.allclose(actual,expected,atol=1e-4,rtol=1e-4):errors.append('native_score_replay')
                for i,req in enumerate(requests):
                    lo,hi=encoded.offsets[i:i+2]
                    row=by_request[req.request_id];picked=row['chosen']
                    from .selection import select
                    cfg=report['configuration']
                    try:
                        chosen,proof=select(expected[lo:hi],req.actor_id,req.k_version,req.at,
                            mode=cfg.get('selection_mode','argmax-v1'),seed=cfg.get('policy_seed',0))
                        logged=row.get('selection')
                        if logged is None:
                            if (cfg.get('selection_mode','argmax-v1')!='argmax-v1' or
                                selection_format_required and row['decision_index']>=historical):
                                errors.append('selection_replay')
                            if picked!=chosen:errors.append('logged_choice_not_original_argmax')
                        elif logged!=proof or picked!=chosen:errors.append('selection_replay')
                        selections=call.get('selections')
                        if selections is not None:
                            if len(selections)!=len(requests) or selections[i]!=logged:errors.append('selection_call_binding')
                        elif logged is not None or cfg.get('selection_mode','argmax-v1')!='argmax-v1':
                            errors.append('selection_call_binding')
                    except (ValueError,TypeError,IndexError):errors.append('selection_replay')
                    if actual[lo:hi].max()-actual[lo:hi][picked]>1e-4+1e-4*abs(float(actual[lo:hi].max())):
                        errors.append('native_choice_replay')
                if call['model_sha256']!=backend.manifest.model_sha256:errors.append('native_model_digest')
    if replay:
        cfg=report['configuration'];dll=None
        expected=report.get('source_sha256',{}).get('prototype/shared_world/build/shared_world.dll')
        archived=path/'source_snapshot/prototype/shared_world/build/shared_world.dll'
        if expected and sha(ROOT/'prototype/shared_world/build/shared_world.dll')!=expected and archived.exists():
            if sha(archived)!=expected:errors.append('archived_binary_digest')
            else:dll=archived
        w=NativeWorld(cfg['population'],cfg['seed'],cfg.get('scarcity',1),dll_path=dll)
        try:
            if initial_generation:generation.initialize(w,initial_generation)
            if w.state()!=initial:errors.append('initial_world_mismatch')
            cursors=Counter()
            now=initial['now']
            times=iter(sorted(goal_times));next_observation=next(times,None)
            def advance_to(target):
                nonlocal now,next_observation
                while next_observation is not None and next_observation<=target:
                    if next_observation<now:
                        errors.append('goal_observation_time');next_observation=next(times,None);continue
                    if next_observation>now:w.advance(next_observation-now)
                    now=next_observation
                    state=w.state()
                    for actor in goal_times[now]:
                        observed_states[(actor,now)]={k:state['actors'][actor][k] for k in ('progress','inventory','knows_ink','busy')}
                    next_observation=next(times,None)
                if target>now:w.advance(target-now)
                now=target
            for trace in traces:
                if trace['at']<now:errors.append('replay_time_order');break
                advance_to(trace['at'])
                history=people[trace['actor']]['history'];cursor=cursors[trace['actor']]
                cid=trace.get('command_id') or history[cursor]['command']
                cursors[trace['actor']]+=1
                receipt=w.command(cid,trace['actor'],**trace['step'])
                if receipt!=trace['receipt']:errors.append('execution_receipt_replay')
                replayed_commands+=1
            advance_to(final['now'])
            if w.state()!=final:errors.append('final_world_replay')
        finally:w.close()
    # Goal evidence is checked independently against actual authorized commands
    # and world events, never by calling Simulation._update_goal again.
    event_index={e['sequence']:e for e in final['events']}
    for person in people:
        actor=person['id']
        for goal in person['goals_history']+([person['goal']] if person['goal'] else []):
            decision=goal.get('decision')
            if type(decision) is not int or not 0<=decision<len(rows):
                errors.append('goal_source_binding');continue
            row=rows[decision];candidate=row['request']['candidates'][row['chosen']]
            if row['request']['actor_id']!=actor or candidate['goal']!=goal['kind']:
                errors.append('goal_source_binding')
            commands=[]
            for command in goal['commands']:
                actual=by_command.get(command['command_id'])
                if actual is None:
                    # Pre command_id diagnostic format: recover only by exact person history id.
                    history=person['history']
                    position=next((i for i,h in enumerate(history) if h['command']==command['command_id']),None)
                    actual=([t for t in traces if t['actor']==actor][position] if position is not None else None)
                if actual is None or actual['decision']!=decision or not actual['receipt']['accepted'] or actual['step']['verb']!=command['verb'] or actual['receipt']['reference']!=command['reference']:
                    errors.append('goal_command_binding');continue
                commands.append(command)
            if goal['status']!='completed':continue
            proofs=goal.get('evidence',[])
            if not proofs:errors.append('goal_completion_evidence');continue
            valid_completion=False
            for proof in proofs:
                at=proof.get('at')
                if proof.get('kind')!='scoped_result' or type(at) is not int or not row['request']['at']<=at<=final['now']:
                    errors.append('goal_completion_evidence');continue
                events=proof.get('events',[])
                if any(e.get('sequence') not in event_index or e!=event_index[e['sequence']] or e['at']>at or actor not in (e['actor'],e['other']) for e in events):
                    errors.append('goal_completion_evidence');continue
                if replay and observed_states.get((actor,at))!=proof.get('observation'):
                    errors.append('goal_observation_evidence');continue
                def refs(verb):return {c['reference'] for c in commands if c['verb']==verb and c['reference']>=0}
                kind=goal['kind'];supported=False
                for e in events:
                    k,r=e['kind'],e['reference']
                    if kind=='advance_cultivation' and k=='CultivationProgress' and r in refs('cultivate') and e['actor']==actor and e['quantity']>0:supported=True
                    if kind=='learn_ink_recipe' and k=='Learned' and r in refs('accept') and e['actor']==actor:supported=True
                    if kind=='obtain_crafted_ink' and k=='CommissionSettled' and r in refs('commission') and e['other']==actor:supported=True
                    if kind=='obtain_known_offer' and k=='Traded' and r in refs('accept') and e['actor']==actor:supported=True
                    if kind.startswith('earn_') and ((k=='Traded' and r in refs('sell') and e['other']==actor) or
                        (kind=='earn_by_cooperation' and k=='CommissionSettled' and r in refs('accept') and e['actor']==actor) or
                        (k=='LessonAccepted' and r in refs('teach') and e['other']==actor)):supported=True
                    if kind=='avoid_unwanted_commitment' and k=='Declined' and r in refs('decline') and e['actor']==actor:supported=True
                    if kind=='release_time_and_accept_loss' and k=='Cancelled' and r in refs('cancel') and e['actor']==actor:supported=True
                if kind=='prepare_crafting_inputs':
                    for receipt in proof.get('receipts',[]):
                        commit=event_index.get(receipt.get('reference'))
                        if receipt in commands and receipt['verb']=='process' and commit and commit['kind']=='InputsCommitted' and commit['actor']==actor and commit['at']<=at:supported=True
                    if any(c['verb']=='gather' for c in commands) and proof.get('observation') and all(proof['observation']['inventory'][i]>=q for i,q in enumerate((1000,100,1))):supported=True
                if kind=='review_later' and any(c['verb']=='wait' for c in commands):
                    supported=at>=row['request']['at']+candidate['steps'][0]['quantity']
                valid_completion=valid_completion or supported
            if not valid_completion:errors.append('goal_completion_evidence')
    return {'errors':sorted(set(errors)),'population':report['population'],
            'network_people':len(network_people),'submitted_people':len(submitted_people),
            'network_people_new':len(new_network_people),'historical_decisions':historical,
            'submitted_people_new':len(new_submitted_people),
            'candidate_context_rows':checked_contexts,
            'successful_people':len(success_people),'native_batches':len(calls),'replayed_commands':replayed_commands,
            'score_replay_max_error':score_error,'selected_heuristic_regret_mean':statistics.mean(regrets) if regrets else None,
            'regret_source':'automatic K-only '+CURRENT_RUBRIC+', not human correctness',
            'failure_reasons':dict(Counter(t['receipt']['reason'] for t in traces if not t['receipt']['accepted'])),
            'world_events':dict(Counter(e['kind'] for e in final['events'])),
            'performance':{k:quantiles(v) for k,v in report['timings'].items()},
            'encoding_ms':quantiles([c['encoding_ms'] for c in calls]),
            'inference_ms':quantiles([c['inference_ms'] for c in calls]),
            'initial_generation_verified':generation_verified and replay,
            'feedback_context_rows':checked_feedback,'feedback_known_context_rows':feedback_known_rows,
            'feedback_model_people_new':len(feedback_model_people),'feedback_model_choices_new':feedback_model_choices,
            'new_feedback_model_coverage':feedback_model_choices/new_network_choices if new_network_choices else 0,
            'replay_is_new_model_participation':False}


def evaluate_suite(model_manifest,matrix):
    results=[]
    for cfg in matrix:
        from metrics import Sampler
        sampler=Sampler();sampler.start()
        try:
            startup_begin=time.perf_counter()
            if cfg.get('backend')=='gpu':
                from .gpu_backend import GpuPolicyBackend
                factory=GpuPolicyBackend
            else:factory=NativePolicyBackend
            with factory(model_manifest) as backend:
                startup_ms=(time.perf_counter()-startup_begin)*1000
                def memory_now():
                    latest=sampler.samples[-1] if sampler.samples else {}
                    return latest.get('processes',{}).get(str(os.getpid()),{}).get('rss_bytes',0)
                report=collect_episode(cfg,backend,memory_now)
            report['backend_load_ms']=startup_ms
            report['world_and_model_wall_seconds']=report['wall_seconds']+startup_ms/1000
            dump(Path(report['path'])/'episode.json',report)
            dump(Path(report['path'])/'memory.json',sampler.stop())
        finally:
            if not sampler.stop_event.is_set():sampler.stop()
        audit=audit_run(report['path'])
        audit['stage_pass']=(report['status']=='complete' and not audit['errors'] and
                             audit['network_people']==cfg['population'] and audit['submitted_people']==cfg['population'])
        dump(Path(report['path'])/'audit.json',audit)
        results.append({'episode':report,'audit':audit})
        print(json.dumps({'event':'evaluated','group':cfg['group'],'population':cfg['population'],
                          'network_people':audit['network_people'],'errors':audit['errors'],
                          'wall_seconds':report['wall_seconds']}),flush=True)
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model');p.add_argument('--matrix');p.add_argument('--audit');p.add_argument('--audit-mode',choices=('memory','streaming'))
    a=p.parse_args()
    if a.audit:print(json.dumps(audit_run(a.audit,mode=a.audit_mode),ensure_ascii=False))
    else:
        results=evaluate_suite(a.model,json.loads(Path(a.matrix).read_text(encoding='utf-8')))
        dump(Path(a.matrix).with_suffix('.results.json'),results)
