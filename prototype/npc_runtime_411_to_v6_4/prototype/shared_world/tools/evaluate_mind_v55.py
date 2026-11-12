"""Independent v55 evaluation: dev, blind, calibrate, controls, learned-controls, personality,
population and resume. Importing never collects, trains or starts services.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import gzip
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

import numpy as np
from prototype.npc_policy import course_v55 as course

DAY = course.DAY
TOOL = 'prototype/shared_world/tools/evaluate_mind_v55.py'
PRODUCER = 'prototype/npc_policy/course_v55.py'
PROFILE_NOTE = ('total includes choice and command_submit; policy_* are inside choice. '
                'world_transaction_backup_ms and world_validation_ms are included within '
                'command_submit, not additive. Each timer reports its own sample count.')


def prediction_metrics(predictions, targets, masks, reference=None):
    """Masked raw actual outcomes, zero baseline and descriptive class frequency.

    Censored NaNs are ignored. Default frequencies use these observed cells,
    so this is a descriptive optimistic constant, not held-out calibration.
    reference optionally provides two externally fitted class probabilities.
    """
    from prototype.npc_policy.model_v55 import OUTCOMES
    p, y, mask = np.asarray(predictions), np.asarray(targets), np.asarray(masks, bool)
    if p.shape != y.shape or mask.shape != y.shape or y.ndim != 2 or y.shape[1] != len(OUTCOMES):
        raise ValueError('forecast metric shape')
    if reference is not None and (len(reference)!=2 or any(v is not None and not 0<=v<=1 for v in reference)):
        raise ValueError('class frequency probabilities')
    result = {}
    for i, name in enumerate(OUTCOMES):
        valid = mask[:, i]; n = int(valid.sum())
        cell = dict(observed=n, censored=int(len(valid)-n))
        if n:
            target, prediction = y[valid, i], p[valid, i]
            if not np.isfinite(target).all() or not np.isfinite(prediction).all():
                raise ValueError('nonfinite observed forecast')
            if i < 2:
                if not np.isin(target, [0, 1]).all() or np.any((prediction<0)|(prediction>1)):
                    raise ValueError('binary outcome/probability range')
                frequency = float(target.mean()); base = frequency if reference is None else reference[i]
                bins = []
                for k in range(10):
                    selected = (prediction>=k/10)&((prediction<(k+1)/10) if k<9 else (prediction<=1))
                    if selected.any():
                        bins.append(dict(lower=k/10, count=int(selected.sum()),
                                         probability=float(prediction[selected].mean()), actual=float(target[selected].mean())))
                cell.update(model_brier=float(np.mean((prediction-target)**2)), zero_brier=float(np.mean(target**2)),
                    class_frequency_brier=None if base is None else float(np.mean((base-target)**2)),
                    class_frequency=base, baseline_fit='same observed cells (descriptive)' if reference is None else 'external reference',
                    positives=int(target.sum()), negatives=int(n-target.sum()), frequency=frequency,
                    mean_probability=float(prediction.mean()), calibration_bins=bins,
                    ece=float(sum(b['count']*abs(b['actual']-b['probability']) for b in bins)/n))
            else:
                cell.update(model_mse=float(np.mean((prediction-target)**2)), zero_mse=float(np.mean(target**2)),
                            model_mae=float(np.mean(abs(prediction-target))), zero_mae=float(np.mean(abs(target))))
        result[name] = cell
    return result


def source_audit(strict=True):
    """Evaluator is separately audited, never part of trained model identity."""
    from prototype.npc_policy.model_v55 import bindings
    sources = bindings(); compatible = PRODUCER in sources and TOOL not in sources
    result = dict(schema='mind-evaluation-source/0.5.5', model_sources=sources,
        required_model_sources=[PRODUCER], excluded_model_sources=[TOOL],
        evaluator_sha256=course.sha(__file__), compatible=compatible)
    if strict and not compatible:
        raise ValueError('v55 source binding must include course producer and exclude independent evaluator')
    return result


def _cpu():
    import torch
    torch.set_num_threads(1)


def _bounds(decisions, seconds, wall_seconds):
    if (type(decisions) is not int or not 1<=decisions<=10000000 or type(seconds) is not int
            or not 1<=seconds<=365*DAY or isinstance(wall_seconds,bool)
            or not math.isfinite(wall_seconds) or wall_seconds<=0):
        raise ValueError('finite positive evaluation budgets required')


def physical(world):
    """Authority diagnostic only; never supplied to the policy."""
    s = world.state; q = s['social_v55']; old = s['social_v54']
    return dict(at=s['now'], alive=sum(bool(p['alive']) for p in s['actors'].values()),
        cash=sum(p['money'] for p in s['actors'].values()),
        theory=sum(s['continuation']['theory'].values()), practice=sum(s['practice']['progress'].values()),
        control=sum(p['control'] for p in s['actors'].values()), skills=sum(len(p['supply_recipes']) for p in s['actors'].values()),
        locations=dict(Counter(q['locations'].values())), memberships=sum(len(o['members']) for o in q['organizations'].values()),
        contributions=sum(sum(o['contributions'].values()) for o in q['organizations'].values()),
        unpaid=sum(o.get('remaining',0) for o in old['obligations'].values()),
        service_deliveries=sum(o['kind']=='service' and o.get('completed_at') is not None for o in old['obligations'].values()),
        agreement_states=dict(Counter(g['kind']+':'+g['status'] for g in q['agreements'].values())),
        events=dict(Counter(e['kind'] for e in s['events'])))


def queue_snapshot(runtime):
    s = runtime.world.state; notices = s.get('responsive',{})
    inbox = [r for rows in notices.get('inboxes',{}).values() for r in rows]
    delays=[max(0,s['now']-t) for t in runtime.reviews.values()]
    notice_delays=[]; per_actor={}
    for actor,rows in notices.get('inboxes',{}).items():
        pending=[r for r in rows if r['received_at'] is None or
                 notices['notices'][r['notice']]['order']>runtime.notice_order.get(actor,0)]
        ages=[max(0,s['now']-(r['due'] if r['received_at'] is None else r['received_at'])) for r in pending]
        per_actor[actor]=dict(pending=len(pending),max_delay_seconds=max(ages,default=0))
        notice_delays.extend(ages)
    return dict(reviews=len(runtime.reviews), reviews_due=sum(t<=s['now'] for t in runtime.reviews.values()),
        review_delay_seconds=dict(max=max(delays,default=0),p50=float(np.median(delays)) if delays else 0.,
                                  p95=float(np.percentile(delays,95)) if delays else 0.,
                                  per_actor={a:max(0,s['now']-t) for a,t in runtime.reviews.items()}),
        pending_notice_delay_seconds=dict(max=max(notice_delays,default=0),
            p95=float(np.percentile(notice_delays,95)) if notice_delays else 0.,per_actor=per_actor,
            scope='delivery due lag or delivered notice awaiting scheduler cursor; not a claim the actor read it'),
        stimuli_per_actor={a:len(v) for a,v in runtime.pending_stimuli.items()},
        pending_stimuli=sum(len(v) for v in runtime.pending_stimuli.values()),
        notice_delivery_pending=sum(r['received_at'] is None for r in inbox),
        authority_private_busy=sum(bool(runtime.world._busy(a)) for a in s['actors']),
        society_jobs=len(s['social_v55']['jobs']),
        open_proposals=sum(p['status']=='open' for p in s['social_v55']['proposals'].values()))


def _stats(profiles):
    return {k:dict(count=len(v), total=float(sum(v)), p50=float(np.percentile(v,50)),
                   p95=float(np.percentile(v,95)), p99=float(np.percentile(v,99))) for k,v in profiles.items() if v}


def _outcome(initial, before_views, after_views):
    from prototype.npc_policy.mind_v55 import Mind
    from prototype.npc_policy.learning_v55 import net_assets, utility, goal_progress
    people = {}
    for actor,before in before_views.items():
        mind = Mind.load(initial['minds'][actor]); mind.observe(dict(actor=actor,observation=deepcopy(before)))
        goals = deepcopy(mind.state['personal_goals']); after = after_views[actor]
        people[actor] = dict(net_assets=float(net_assets(after)-net_assets(before)),
            goal_progress=float(goal_progress(before,after,goals)), utility=float(utility(before,after,goals,[],state=mind.state)))
    return dict(people=people, totals={k:sum(p[k] for p in people.values()) for k in ('net_assets','goal_progress','utility')},
                metric_scope='fixed initial personal goals, actual observed endpoint utility; no event-count rewards')


def _rank(scorer,x,scores,selected,candidates):
    import torch
    with torch.no_grad():
        old = scorer.model.parent(torch.as_tensor(x[:,:408],device=scorer.device)).cpu().numpy()
    # Deterministic bounded pairs: diagnostics must not become a quadratic loop.
    left,right=np.triu_indices(min(len(old),128),1)
    left,right=left[:4096],right[:4096]
    valid=old[left]!=old[right]; pairs=int(valid.sum())
    agree=int(np.sum((np.sign(old[left]-old[right])==np.sign(scores[left]-scores[right]))&valid))
    old_top,new_top = int(np.argmax(old)),int(np.argmax(scores))
    return dict(goal_id=candidates[selected]['goal_id'], candidates=len(x), old_top=old_top,new_top=new_top,
                same=old_top==new_top,selected_old_rank=int(np.sum(old>old[selected]))+1,
                comparable_pairs=pairs,concordant_pairs=agree,pair_limit=4096,candidate_pair_prefix_limit=128)


def work_review(row):
    """Classify only delivered row stimuli; never reconstruct messages from truth.

    Own command events are separate from a peer event addressed to this actor.
    Same-work means still occupied immediately after this decision, not eventual
    productive completion or proof that a message caused a cancellation.
    """
    actor=row['actor']; before=row.get('work_before'); after=row.get('work_after')
    unique={course.digest(e):e for e in row.get('stimuli',[])}
    own=[e for e in unique.values() if e.get('actor')==actor]
    peer=[e for e in unique.values() if e.get('actor') and e['actor']!=actor and e.get('other')==actor
          and e.get('kind','').startswith(('Social','Society','Interaction','Agreement','Obligation','Service','Open'))]
    busy=bool(before); same=bool(before and after and before.get('id')==after.get('id') and before.get('kind')==after.get('kind')
                               and before.get('started')==after.get('started'))
    cancel=row['action']['verb'] in ('cancel','society_exit')
    accepted_cancel=cancel and (row.get('receipt') or {}).get('accepted') is True
    within=[e for e in peer if before and before.get('started') is not None and
            before['started']<=e.get('at',-1)<=row['at']]
    counts=dict(busy_reviews=int(busy),incoming_private_reviews=int(bool(peer)),busy_incoming_private_reviews=int(busy and bool(peer)),
        same_work_continued=int(same),busy_incoming_same_work_continued=int(busy and bool(peer) and same),
        explicit_cancel_choices=int(cancel),accepted_cancel_receipts=int(accepted_cancel),
        busy_incoming_cancel_choices=int(busy and bool(peer) and cancel),
        busy_incoming_accepted_cancels=int(busy and bool(peer) and accepted_cancel),
        busy_own_command_event_reviews=int(busy and any('command_id' in e for e in own)),
        busy_other_wake_reviews=int(busy and not peer),
        private_arrival_within_known_work_interval_reviews=int(bool(within)))
    compact=dict(work_before=deepcopy(before),work_after=deepcopy(after),
        stimulus_counts=dict(total=len(row.get('stimuli',[])),unique=len(unique),incoming_private=len(peer),
            own_actor_events=len(own),own_command_events=sum('command_id' in e for e in own),
            other_events=len(unique)-len(own)-len(peer),incoming_within_known_work_interval=len(within)),
        work_review=counts)
    return counts,compact


def run_world(world, scorer, *, decisions, seconds, wall_seconds, trace, forecast_limit=128, horizon=DAY, runtime=None):
    """Actual event execution with bounded forecast/ranking samples and trace.

    Atomic decisions and final full validation can exceed the wall cap. No time
    is filled after a cap. Setup, endpoint views, and validation are measured.
    """
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    from prototype.npc_policy.policy_v55 import goal_features
    _cpu(); _bounds(decisions,seconds,wall_seconds)
    if type(forecast_limit) is not int or not 0<=forecast_limit<=10000 or type(horizon) is not int or horizon<1:
        raise ValueError('forecast budgets')
    clock=perf_counter(); audit=source_audit(strict=False)
    if runtime is None: runtime=MindRuntime(world,scorer,player=None)
    if runtime.world is not world or runtime.scorer is not scorer or runtime.player is not None:
        raise ValueError('evaluation runtime/world/scorer/player mismatch')
    initial=runtime.checkpoint()
    initial_views=course.personal_endviews(runtime); start=world.state['now']; end=start+seconds
    physical_before=physical(world)
    event_start=len(world.state['events']); actions=Counter(); actors=Counter(); rejects=Counter()
    profiles=defaultdict(list); pending=[]; captured=[]; ranks=[]; count=0; stop='time_window'
    first_actors=Counter(); first_profiles=defaultdict(list); first_queues=None
    first_wall=None; first_elapsed=None; all_coverage=None; work_counts=Counter(); first_work_counts=Counter()

    def collect(context,mind,candidates,x,scores,selected):
        goals=[g for g in mind.state['personal_goals'] if g['status'] not in ('abandoned','completed')] or mind.state['personal_goals']
        sample=dict(x_sha256=course.array_sha(x),goal_x_sha256=course.array_sha(goal_features(context,mind,goals)))
        if len(pending)<forecast_limit:
            prediction=None
            if hasattr(scorer,'evaluate'):
                _,info=scorer.evaluate(np.asarray(x[selected:selected+1],np.float32))
                prediction=np.asarray(info['outcomes'])[0].tolist()
            sample['forecast']=dict(before=deepcopy(context['observation']),state=mind.dump(),prediction=prediction)
        if len(ranks)<forecast_limit and hasattr(getattr(scorer,'model',None),'parent'):
            ranks.append(_rank(scorer,x,scores,selected,candidates))
        captured.append(sample)

    runtime.collect=collect
    try:
        while world.state['now']<end and count<decisions:
            if perf_counter()-clock>=wall_seconds: stop='wall_budget'; break
            at=world.state['now']; batch=list(runtime.iter_run(1,end-at))
            for row in batch:
                if 'action' not in row: continue
                sample=captured.pop(0); count+=1; actions[row['action']['verb']]+=1; actors[row['actor']]+=1
                if len(actors)==len(runtime.minds) and all_coverage is None:
                    all_coverage=dict(decisions=count,wall_seconds=perf_counter()-clock,elapsed_seconds=world.state['now']-start)
                receipt=row.get('receipt') or {}
                review_counts,review_compact=work_review(row); work_counts.update(review_counts)
                if receipt.get('accepted') is False: rejects[receipt['reason']]+=1
                for key,value in row['profile_ms'].items(): profiles[key].append(value)
                if count<=500:
                    first_actors[row['actor']]+=1
                    first_work_counts.update(review_counts)
                    for key,value in row['profile_ms'].items(): first_profiles[key].append(value)
                    if count==500:
                        first_queues=queue_snapshot(runtime); first_wall=perf_counter()-clock; first_elapsed=world.state['now']-start
                compact=course.compact(row)
                compact.update(profile_ms=row['profile_ms'],x_sha256=sample['x_sha256'],goal_x_sha256=sample['goal_x_sha256'],
                    evaluation_binding=course.digest(audit),model=getattr(scorer,'identity',None),**review_compact)
                trace.write(json.dumps(compact,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')
                cap=sample.get('forecast')
                if cap is not None:
                    first=row['mind_decision']['trace'][0]
                    cap.update(goal=deepcopy(next(g for g in first['options'] if g['id']==first['selected_goal'])),receipt=receipt)
                    pending.append(cap)
            if world.state['now']==at and not batch:
                stop='boundary_budget' if runtime.last_run.get('boundary_budget_exhausted') else 'no_progress'; break
        if world.state['now']<end and count>=decisions: stop='decision_cap'
    finally:
        del runtime.collect
    loop_wall=perf_counter()-clock; endviews=course.personal_endviews(runtime); forecast=[]; targets=[]; masks=[]
    for cap in pending:
        label=course.labels(cap['before'],endviews[cap['before']['actor']],cap['goal'],cap['receipt'],horizon=horizon,state=cap['state'])
        if cap['prediction'] is not None:
            forecast.append(cap['prediction']); targets.append(label['probability']+label['continuous'])
            masks.append(label['probability_mask']+label['continuous_mask'])
    validation_start=perf_counter(); world.validate(); validation_wall=perf_counter()-validation_start
    queues=queue_snapshot(runtime); physical_result=physical(world); outcome=_outcome(initial,initial_views,endviews)
    wall=perf_counter()-clock; elapsed=world.state['now']-start
    result=dict(decisions=count,unique_actors=len(actors),actor_decisions=dict(actors),actions=dict(actions),rejections=dict(rejects),
        elapsed_seconds=elapsed,requested_seconds=seconds,full_horizon=elapsed==seconds,stop=stop,
        wall_budget_seconds=wall_seconds,wall_seconds=wall,wall_overshoot_seconds=max(0.,wall-wall_seconds),
        loop_wall_seconds=loop_wall,final_validation_wall_seconds=validation_wall,profile_ms=_stats(profiles),profile_overlap=PROFILE_NOTE,
        physical=physical_result,physical_before=physical_before,
        physical_changes={k:physical_result[k]-v for k,v in physical_before.items() if type(v) is int and k!='at'},
        queues=queues,**outcome,
        first_500=dict(decisions=sum(first_actors.values()),unique_actors=len(first_actors),actor_decisions=dict(first_actors),
                       profile_ms=_stats(first_profiles),queues=first_queues or queues,
                       work_review_counts=dict(first_work_counts),
                       wall_seconds=first_wall if first_wall is not None else loop_wall,
                       elapsed_seconds=first_elapsed if first_elapsed is not None else elapsed),
        first_all_actor_coverage=all_coverage,
        work_review_counts=dict(work_counts),
        work_review_scope='delivered participant peer events only; own actor/command events separate; continued means same occupancy immediately after review, not productive completion or causality',
        all_unique_vs_first_500=dict(all=len(actors),first_500=len(first_actors),population=len(runtime.minds)),
        natural_occurrences=dict(Counter(e['kind'] for e in world.state['events'][event_start:])),forecast_samples=len(forecast),
        forecast_limit=forecast_limit,forecast_horizon_seconds=horizon,
        forecasts=prediction_metrics(np.asarray(forecast).reshape(-1,10),np.asarray(targets).reshape(-1,10),np.asarray(masks,bool).reshape(-1,10)),
        forecast_scope='selected factual endpoints with horizon censoring; no counterfactual claims',
        diagnostic_overhead_included_in_choice=forecast_limit>0,
        rank_retention=dict(samples=len(ranks),same_top=sum(r['same'] for r in ranks),rows=ranks,
            scope='within selected goal ranking diagnostic only; not old capability acceptance'),
        scripted_tasks=False,player=None,evaluation_binding=audit)
    return result,runtime,initial


def _replay_world(initial,trace_path,elapsed):
    from prototype.shared_world.social_v55 import SocialWorld
    if type(elapsed) is not int or elapsed<0: raise ValueError('matched horizon')
    world=SocialWorld(deepcopy(initial['runtime']['world'])); target=world.state['now']+elapsed
    with gzip.open(trace_path,'rt',encoding='utf-8') as stream:
        for line in stream:
            row=json.loads(line)
            if row['at']>target: break
            if row['at']<world.state['now']: raise ValueError('nonmonotonic trajectory')
            world.advance(row['at']-world.state['now']); receipt=row.get('receipt')
            if receipt is None: continue
            action=row['action']; terms=deepcopy(action['terms'])
            if action['verb'] in ('grant_access','post_reading'): terms['expires']=world.state['now']+terms.pop('ttl')
            actual=world.command(receipt['command_id'],row['actor'],action['verb'],**terms)
            if actual!=receipt: raise AssertionError('matched-time command replay mismatch')
    world.advance(target-world.state['now']); world.validate(); return world


def replay_at(initial,trace_path,elapsed):
    return physical(_replay_world(initial,trace_path,elapsed))


def matched_metrics(initial,trace_path,elapsed,scorer):
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    baseline=MindRuntime.restore(initial,scorer); before=course.personal_endviews(baseline)
    baseline.world=_replay_world(initial,trace_path,elapsed)
    # Replaying world commands does not replay the brain's observation calls.
    # Restore personally known completed travel from the actor's own projection;
    # otherwise an observed round trip is forgotten when the endpoint is home.
    for actor,mind in baseline.minds.items():
        known=baseline.world.observe(actor).get('society',{}).get('known_places',[])
        mind.state['visited_places']=sorted(set(mind.state['visited_places'])|set(known))
    after=course.personal_endviews(baseline)
    return dict(elapsed_seconds=elapsed,physical=physical(baseline.world),**_outcome(initial,before,after))


def _semantic(selected,trace):
    goal=next(g for g in trace[0]['options'] if g['id']==trace[0]['selected_goal'])
    return dict(objective=goal['objective'],desired_state=goal['desired_state'],route=selected['route'],
                target=selected.get('target'),operation=selected.get('operation'),action=selected['action'])


def persona_probes(runtime,limit=4):
    """Fixed checkpoint/K/cursor; vary exactly one own trait or value."""
    from prototype.npc_policy.mind_v55 import Mind
    from prototype.npc_policy.mind_v5 import TRAITS,VALUES
    from prototype.npc_policy.policy_v55 import choose
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    if type(limit) is not int or limit<1: raise ValueError('persona sample count')
    rows=[]; saved=runtime.checkpoint()
    for actor in sorted(runtime.minds)[:limit]:
        for group,dimensions in (('traits',TRAITS),('values',VALUES)):
            for name in dimensions:
                pair=[]
                for value in (10,90):
                    probe=MindRuntime.restore(saved,runtime.scorer); context=probe.context(actor)
                    mind=Mind.load(probe.minds[actor].dump()); mind.state[group][name]=value
                    mind.observe(context); context['mind']=mind.dump()
                    if hasattr(probe.scorer,'begin_decision'): probe.scorer.begin_decision(actor,mind.state['random_cursor'])
                    selected,trace=choose(context,mind,probe.scorer)
                    pair.append(dict(value=value,semantic=_semantic(selected,trace),cursor=mind.state.get('random_cursor')))
                axis={'caution':'risk/cost','patience':'time','sociability':'social contact','wealth':'net assets',
                    'cultivation':'growth','integrity':'responsibility','reciprocity':'exchange/help',
                    'autonomy':'exit/refusal','affiliation':'membership'}.get(name,'not prespecified')
                rows.append(dict(actor=actor,dimension=group+'.'+name,low=pair[0],high=pair[1],
                    different=pair[0]['semantic']!=pair[1]['semantic'],expected_semantic_axis=axis,
                    interpretation='inspect goal/route/terms against axis; difference alone is not alignment evidence'))
    if runtime.checkpoint()!=saved: raise AssertionError('persona probe mutated live runtime')
    return dict(executed=True,randomness_claim=False,scope='semantic decision sensitivity only; no personality adequacy/life outcome claim',
                pairs=rows,changed=sum(r['different'] for r in rows),total=len(rows))


def controlled_mechanics(output=None,seed=99010):
    """Command-only teaching/cooperation witness; never autonomous credit."""
    from prototype.shared_world.social_v55 import SocialWorld
    rows=[]
    for profile in ('teaching','cooperation'):
        runtime,preparation=course.initial(seed,profile); world=runtime.world; before=physical(world)
        world.advance(course.WINDOWS[profile]); world.validate()
        g=next(g for g in world.state['social_v55']['agreements'].values() if g['kind']==profile)
        checks=dict(completed=g['status']=='completed',work_seconds=g['work_s'],contributions=deepcopy(g['contributions']))
        restored=SocialWorld(json.loads(json.dumps(world.state))); finished=deepcopy(g)
        restored.advance(1); restored.validate()
        checks['no_double_settlement']=restored.state['social_v55']['agreements'][g['id']]==finished
        witness=[]
        if profile=='cooperation':
            outputs=g['outputs']; checks['output_units']=sum(o['quantity'] for o in outputs)
            checks['owned_output_units']={a:sum(o['quantity'] for o in outputs if o['owner']==a) for a in ('actor.0','actor.1')}
            checks['actual_inputs']=deepcopy(g['inputs'])
            checks['output_lots_present']=all(world.state['lots'][o['lot']]['quantity']==o['quantity'] and
                world.state['lots'][o['lot']]['owner']==o['owner'] for o in outputs)
        else:
            a,b='actor.0','actor.1'; definition=world.rules.recipes['proc.binder']
            inputs={r['resource_ref']:r['quantity'] for r in definition['inputs']}
            inputs['res.charcoal']=(definition['fuel_heat_units']+world.rules.fuel_per_g-1)//world.rules.fuel_per_g
            def cmd(actor,verb,**terms):
                receipt=world.command('eval55.witness.'+str(len(witness)),actor,verb,**terms)
                witness.append(dict(actor=actor,action=dict(verb=verb,terms=terms),receipt=receipt))
                if not receipt['accepted']: raise ValueError('controlled skill witness rejected: '+str(receipt))
                return receipt['reference']
            for item,quantity in inputs.items():
                lot=next(l['id'] for l in world.state['lots'].values() if l['owner']==b and l['item']==item and l['quantity']>=quantity)
                proposal=cmd(b,'social_propose',to=a,kind='gift',ttl=60,terms=dict(lot=lot,quantity=quantity))
                cmd(a,'social_respond',proposal=proposal,version=1,decision='accept')
            def stock(): return sum(l['quantity'] for l in world.state['lots'].values() if l['owner']==a and l['item']=='res.binder')
            old=stock(); cmd(a,'make',recipe='proc.binder',heat='stove'); world.advance(1800); world.validate()
            checks['usable_skill']='proc.binder' in world.observe(a)['society']['skills'] and stock()>old
        rows.append(dict(profile=profile,controlled=True,neural_decisions=0,preparation=preparation,before=before,
                         physical=physical(world),checks=checks,witness=witness))
    if output is not None:
        root=Path(output); root.mkdir(parents=True,exist_ok=False)
        course.write_json(root/'report.json',dict(schema='mind-mechanics-evaluation/0.5.5',results=rows,
            evaluation_binding=source_audit(strict=False),natural_success_claim=False))
    return rows


def _save_run(root,prefix,world,scorer,*,decisions,seconds,wall_seconds,forecast_limit=128,runtime=None):
    trace_path=root/f'{prefix}.jsonl.gz'; clock=perf_counter()
    with gzip.open(trace_path,'wt',encoding='utf-8',compresslevel=1) as trace:
        result,runtime,initial=run_world(world,scorer,decisions=decisions,seconds=seconds,
            wall_seconds=wall_seconds,trace=trace,forecast_limit=forecast_limit,runtime=runtime)
    files=dict(trace=trace_path,initial=root/f'{prefix}-initial.json.gz',final=root/f'{prefix}-final.json.gz')
    course.write_gzip(files['initial'],initial); final=runtime.checkpoint(); course.write_gzip(files['final'],final)
    result['artifacts']={k:dict(path=p.name,sha256=course.sha(p)) for k,p in files.items()}
    artifact_wall=perf_counter()-clock
    result.update(artifact_wall_seconds=artifact_wall,artifact_overhead_wall_seconds=max(0.,artifact_wall-result['wall_seconds']),
                  wall_budget_scope='run_world setup through full final validation and metrics; fixture/model load and artifact saves separately measured',
                  initial_checkpoint_sha256=course.digest(initial),
                  final_checkpoint_sha256=course.digest(final))
    return result,runtime,initial,trace_path


def _finish(root,report,audit):
    if source_audit()!=audit: raise ValueError('sources changed during evaluation; report not finalized')
    report.update(evaluation_binding=audit,default_replaced=False,acceptance_claim=False)
    course.write_json(root/'report.json',report); return report


def evaluate(model,output,*,seeds=course.BLIND_SEEDS,population=8,decisions=20000,seconds=180*DAY,
             wall_seconds=120.,forecast_limit=128,allow_dev=False):
    """Natural Scorer worlds only; blind CLI fixes all six reserved seeds."""
    from prototype.npc_policy.model_v55 import Scorer
    from prototype.shared_world.social_v55 import SocialWorld
    command_clock=perf_counter(); _cpu(); _bounds(decisions,seconds,wall_seconds)
    allowed=course.SEEDS['dev'] if allow_dev else course.BLIND_SEEDS
    if not seeds or len(set(seeds))!=len(seeds) or any(type(s) is not int or s not in allowed for s in seeds):
        raise ValueError('reserved dev/blind seeds only; no train overlap')
    if type(population) is not int or not 2<=population<=500: raise ValueError('population 2..500')
    audit=source_audit(); scorer=Scorer(model,device='cpu'); root=Path(output); root.mkdir(parents=True,exist_ok=False); results=[]
    model_setup_wall=perf_counter()-command_clock
    for seed in seeds:
        fixture_clock=perf_counter()
        world=SocialWorld.fixture(count=population,seed=seed,rooms=max(2,population//4),practice_source=True,notice_delay=300,redistribute=True)
        fixture_wall=perf_counter()-fixture_clock
        result,_,_,_=_save_run(root,str(seed),world,scorer,decisions=decisions,seconds=seconds,wall_seconds=wall_seconds,forecast_limit=forecast_limit)
        result.update(seed=seed,model=scorer.identity,fixture_wall_seconds=fixture_wall)
        if len(seeds)==1:
            result['first_500']['command_wall_seconds']=model_setup_wall+fixture_wall+result['first_500']['wall_seconds']
            if result['first_all_actor_coverage'] is not None:
                result['first_all_actor_coverage']['command_wall_seconds']=model_setup_wall+fixture_wall+result['first_all_actor_coverage']['wall_seconds']
        results.append(result)
        course.write_json(root/'progress.json',dict(complete=False,results=results,evaluation_binding=audit))
        print(json.dumps({k:result[k] for k in ('seed','decisions','unique_actors','elapsed_seconds','stop','wall_seconds')}),flush=True)
    return _finish(root,dict(schema='mind-evaluation/0.5.5',results=results,model=scorer.identity,split='dev' if allow_dev else 'blind',
        population=population,scripted_tasks=False,player=None,complete_seed_set=tuple(seeds)==tuple(allowed),
        full_horizon=all(r['full_horizon'] for r in results),model_setup_wall_seconds=model_setup_wall,
        command_wall_seconds=perf_counter()-command_clock),audit)


def select_development(runs,requested_seconds):
    if not runs: raise ValueError('development runs required')
    coverage=all(len(r['worlds'])==len(course.SEEDS['dev']) and all(w['elapsed_seconds']==requested_seconds and
        w['full_horizon'] for w in r['worlds']) for r in runs)
    ordered=sorted(runs,key=lambda r:(-r['same_horizon_utility'],-r['same_horizon_goal_progress'],r['width'],r['seed']))
    return dict(eligible=coverage,selected=ordered[0]['model'] if coverage else None,
        criterion='sum actual utility, then actual goal progress; common simulated horizon per world; no capped winner',
        ranking=[dict(model=r['model'],width=r['width'],seed=r['seed'],utility=r['same_horizon_utility'],
                      goal_progress=r['same_horizon_goal_progress']) for r in ordered])


def develop(models,output,*,population=8,decisions=20000,seconds=8*DAY,wall_seconds=120.):
    """Four actual newly trained Scorers, dev97000..97003 only."""
    from prototype.npc_policy.model_v55 import Scorer
    from prototype.shared_world.social_v55 import SocialWorld
    _cpu(); _bounds(decisions,seconds,wall_seconds)
    if type(population) is not int or not 2<=population<=32: raise ValueError('dev population 2..32')
    audit=source_audit(); scorers=[Scorer(path,device='cpu') for path in models]
    pairs=[(s.metadata['hidden_width'],s.metadata['seed']) for s in scorers]
    if len(pairs)!=4 or set(pairs)!={(w,s) for w in (64,96) for s in (618,619)}:
        raise ValueError('dev requires four models: capacities64/96 x seeds618/619')
    if any(s.metadata.get('updates',0)<1 for s in scorers): raise ValueError('dev requires actual newly trained models')
    root=Path(output); root.mkdir(parents=True,exist_ok=False)
    runs=[dict(model=s.identity,manifest=str(Path(p).resolve()),width=w,seed=seed,worlds=[],
               same_horizon_utility=0.,same_horizon_goal_progress=0.) for p,s,(w,seed) in zip(models,scorers,pairs)]
    for seed in course.SEEDS['dev']:
        fixture=SocialWorld.fixture(count=population,seed=seed,rooms=max(2,population//4),practice_source=True,notice_delay=300,redistribute=True)
        completed=[]
        for entry,scorer in zip(runs,scorers):
            prefix=f"dev-{seed}-width{entry['width']}-seed{entry['seed']}"
            world=SocialWorld(deepcopy(fixture.state),fixture.native)
            result,_,initial,path=_save_run(root,prefix,world,scorer,decisions=decisions,seconds=seconds,wall_seconds=wall_seconds,forecast_limit=8)
            result['seed']=seed; entry['worlds'].append(result); completed.append((entry,scorer,result,initial,path))
        common=min(r['elapsed_seconds'] for _,_,r,_,_ in completed)
        for entry,scorer,result,initial,path in completed:
            matched=matched_metrics(initial,path,common,scorer); result['same_horizon']=matched
            entry['same_horizon_utility']+=matched['totals']['utility']
            entry['same_horizon_goal_progress']+=matched['totals']['goal_progress']
        course.write_json(root/'progress.json',dict(complete=False,runs=runs,evaluation_binding=audit))
        print(json.dumps(dict(dev_seed=seed,common_elapsed_seconds=common)),flush=True)
    return _finish(root,dict(schema='mind-development-selection/0.5.5',seeds=list(course.SEEDS['dev']),runs=runs,
        selection=select_development(runs,seconds),blind_seeds_used=False,requested_seconds=seconds),audit)


LEARNED_PROFILES=('teaching_offer','teaching_accepted','teaching',
                  'cooperation_offer','cooperation_accepted','cooperation','loan_due','service')


def learned_controls(model,output,*,seeds=(99010,99011),profiles=LEARNED_PROFILES,
                     population=8,decisions=256,seconds=None,wall_seconds=60.):
    """Actual Scorer argmax after T0 preparation; no forced continuation.

    All independently accepted T0 terms and deferred peer schedules are saved.
    A control is neither a natural occurrence nor a mechanical success witness.
    """
    from prototype.npc_policy.model_v55 import Scorer
    _cpu(); _bounds(decisions,1 if seconds is None else seconds,wall_seconds)
    if (not seeds or len(set(seeds))!=len(seeds) or any(type(s) is not int or s not in (99010,99011) for s in seeds)
            or not profiles or len(set(profiles))!=len(profiles) or any(p not in LEARNED_PROFILES for p in profiles)
            or type(population) is not int or not 2<=population<=32):
        raise ValueError('finite learned-control profiles, seeds99010/99011, population2..32 required')
    audit=source_audit(); scorer=Scorer(model,device='cpu'); root=Path(output); root.mkdir(parents=True,exist_ok=False); results=[]
    for seed in seeds:
        for profile in profiles:
            runtime,preparation=course.initial(seed,profile,count=population,scorer=scorer)
            now=runtime.world.state['now']; event_start=len(runtime.world.state['events'])
            due=[g['due']-now+1 for g in runtime.world.state['social_v55']['agreements'].values() if g.get('due') is not None]
            window=max([seconds or 1,preparation['window_seconds']]+due)
            result,runtime,_,trace_path=_save_run(root,f'{seed}-{profile}',runtime.world,scorer,decisions=decisions,
                seconds=window,wall_seconds=wall_seconds,forecast_limit=8,runtime=runtime)
            accepted=Counter(); rejected=Counter(); responses=Counter()
            with gzip.open(trace_path,'rt',encoding='utf-8') as stream:
                for line in stream:
                    row=json.loads(line); action=row['action']; receipt=row.get('receipt') or {}
                    if receipt.get('accepted') is True:
                        accepted[action['verb']]+=1
                        if action['verb'].endswith('respond'): responses[action['terms']['decision']]+=1
                    elif receipt.get('accepted') is False: rejected[action['verb']]+=1
            events=runtime.world.state['events'][event_start:]
            result.update(seed=seed,profile=profile,model=scorer.identity,controlled=True,preparation=preparation,
                neural_decisions=result['decisions'],forced_post_t0_responses=False,accepted_commands=dict(accepted),
                rejected_commands=dict(rejected),responses=dict(responses),
                controlled_occurrences=result.pop('natural_occurrences'),
                actual_society_work_starts=sum(e['kind']=='SocietyWorkStarted' for e in events),
                actual_society_completions=sum(e['kind']=='SocietyWorkEnded' and e.get('outcome')=='completed' for e in events),
                resource_unreachable_rejections={k:v for k,v in result['rejections'].items()
                    if any(word in k for word in ('stock','material','location','local','room','skill','insufficient'))},
                final_agreements=[dict(id=g['id'],kind=g['kind'],status=g['status'],started=g['started'],due=g['due'],
                                      work_seconds=g['work_s'],contributions=g['contributions'],outputs=g['outputs'])
                                  for g in runtime.world.state['social_v55']['agreements'].values()])
            results.append(result)
            course.write_json(root/'progress.json',dict(complete=False,results=results,evaluation_binding=audit))
    return _finish(root,dict(schema='mind-learned-controls/0.5.5',model=scorer.identity,results=results,
        natural_success_claim=False,scope='prepared opportunity/consent/working stages; all post-T0 decisions are actual neural argmax'),audit)


def calibrate(model,dataset,output,*,batch_size=256):
    """Score actual selected dev NPZ cells, preserving all independent masks."""
    from prototype.npc_policy.model_v55 import Scorer,resolve
    from prototype.npc_policy.train_v55 import load_dataset
    _cpu()
    if type(batch_size) is not int or not 1<=batch_size<=65536: raise ValueError('calibration batch size')
    audit=source_audit(); scorer=Scorer(model,device='cpu'); dataset=resolve(dataset)
    data,meta,identity=load_dataset(dataset); provenance=meta['provenance']; worlds=provenance.get('worlds',[])
    if sorted(worlds)!=list(course.SEEDS['dev']) or any(type(s) is not int for s in worlds):
        raise ValueError('calibration requires actual dev97000..97003 NPZ, never train/blind')
    absolute=data['offsets'][:-1]+data['selected']; x=data['x'][absolute]; predictions=[]
    for begin in range(0,len(x),batch_size):
        predictions.extend(scorer.evaluate(x[begin:begin+batch_size])[1]['outcomes'].tolist())
    target=np.concatenate((data['probability'][absolute],data['continuous'][absolute]),axis=1)
    mask=np.concatenate((data['probability_mask'][absolute],data['continuous_mask'][absolute]),axis=1)
    prediction=np.asarray(predictions).reshape(-1,10)
    profiles=defaultdict(list); seen=set()
    for name in provenance['trajectories']:
        path=Path(name); trajectory=course.read_gzip(path if path.is_absolute() else dataset.parent/path)
        preparation=trajectory['preparation']; lo,hi=trajectory['array_extent']
        if (preparation['seed'] not in course.SEEDS['dev'] or type(lo) is not int or type(hi) is not int
                or not 0<=lo<=hi<=len(x) or len(trajectory['groups'])!=hi-lo):
            raise ValueError('dev trajectory extent/seed')
        for i,group in zip(range(lo,hi),trajectory['groups']):
            if i in seen: raise ValueError('overlapping actual dev trajectory extents')
            for prefix in ('','goal_'):
                key=prefix+'x'; offset=data[prefix+'offsets']; matrix=data[key][offset[i]:offset[i+1]]
                recorded=group.get(key+'_sha256')
                if recorded is None and key in group: recorded=course.array_sha(group[key])
                if course.array_sha(matrix)!=recorded or int(data[prefix+'selected'][i])!=group[prefix+'selected']:
                    raise ValueError('actual dev feature/trajectory mismatch')
            # Bind every factual label/mask to the hashed producer trajectory.
            for family in ('probability','continuous'):
                for suffix in ('','_mask'):
                    right=data[family+suffix][absolute[i]]; left=np.asarray(group[family+suffix],dtype=right.dtype)
                    if not np.array_equal(left,right,equal_nan=True):
                        raise ValueError('actual dev label/trajectory mismatch')
            seen.add(i); profiles['controlled' if preparation['controlled'] else 'natural'].append(i)
    if seen!=set(range(len(x))): raise ValueError('unmapped dev calibration rows')
    frequencies=[float(target[mask[:,i],i].mean()) if mask[:,i].any() else None for i in range(2)]
    report=dict(schema='mind-outcome-calibration/0.5.5',model=scorer.identity,dataset=identity,worlds=worlds,
        selected_rows=len(x),unselected_rows_excluded=len(data['x'])-len(x),metrics=prediction_metrics(prediction,target,mask),
        groups={name:dict(rows=len(ids),metrics=prediction_metrics(prediction[ids],target[ids],mask[ids],reference=frequencies))
                for name,ids in profiles.items()},
        baseline_scope='zero plus empirical frequencies fitted on observed dev labels; descriptive optimistic constant, not held-out calibration',
        policy_accuracy_claim=False)
    if course.sha(dataset)!=identity['dataset_sha256'] or course.sha(dataset.with_suffix('.json'))!=identity['dataset_metadata_sha256']:
        raise ValueError('dataset changed during calibration')
    root=Path(output); root.mkdir(parents=True,exist_ok=False)
    return _finish(root,report,audit)


def population(model,output,*,seed=98000,decisions=10000000,seconds=8*DAY,wall_seconds=600.):
    """One real standalone 500-actor world, with forecast/rank callbacks disabled."""
    if seed not in course.BLIND_SEEDS: raise ValueError('population reserved blind seed')
    report=evaluate(model,output,seeds=(seed,),population=500,decisions=decisions,seconds=seconds,
                    wall_seconds=wall_seconds,forecast_limit=0)
    report.update(standalone_population=True,formal_population_configuration=seconds==8*DAY and wall_seconds==600.,
                  profile_overlap=PROFILE_NOTE,forecast_and_rank_probes=False,
                  sustained_window_completed_within_total_budget=report['full_horizon'] and report['command_wall_seconds']<=wall_seconds)
    course.write_json(Path(output)/'report.json',report); return report


def _continuation(runtime,decisions,seconds,output=None):
    _bounds(decisions,seconds,120.); rows=[]; remaining=decisions; target=runtime.world.state['now']+seconds
    while remaining and runtime.world.state['now']<target:
        at=runtime.world.state['now']; batch=list(runtime.iter_run(min(remaining,1000),target-at))
        rows.extend(course.semantic(r) for r in batch); remaining-=len(batch)
        if not batch and runtime.world.state['now']==at: break
    runtime.world.validate()
    if output is not None:
        path=Path(output)
        course.write_gzip(path.with_name(path.stem+'-final.json.gz'),runtime.checkpoint())
        with gzip.open(path.with_name(path.stem+'-trace.jsonl.gz'),'wt',encoding='utf-8',compresslevel=1) as stream:
            for row in rows:
                if 'action' in row: stream.write(json.dumps(course.compact(row),ensure_ascii=False,allow_nan=False)+'\n')
    return dict(trace_sha256=course.digest(rows),checkpoint_sha256=course.digest(runtime.checkpoint()),
                decisions=sum('action' in r for r in rows),elapsed_to=runtime.world.state['now'])


def fresh_process_resume(runtime,model_path,output,*,decisions=8,seconds=DAY,timeout=120):
    """Real fresh Python/Scorer; exact complete semantic trace and checkpoint."""
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    from prototype.npc_policy.model_v55 import resolve
    _cpu(); _bounds(decisions,seconds,float(timeout)); audit=source_audit()
    root=Path(output); root.mkdir(parents=True,exist_ok=False); saved=runtime.checkpoint()
    request=dict(checkpoint=saved,model=str(resolve(model_path).resolve()),decisions=decisions,seconds=seconds,evaluation_binding=audit)
    course.write_json(root/'request.json',request)
    expected=_continuation(MindRuntime.restore(saved,runtime.scorer),decisions,seconds)
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',PYTHONUTF8='1',
             OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    actuals=[]
    for index in range(2):
        response=root/f'actual-{index}.json'
        command=[sys.executable,'-B','-m','prototype.shared_world.tools.evaluate_mind_v55','_resume-worker',
                 '--request',str((root/'request.json').resolve()),'--output',str(response.resolve())]
        completed=subprocess.run(command,cwd=course.ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=timeout)
        if completed.returncode: raise RuntimeError('fresh process resume failed: '+completed.stderr[-4000:])
        actual=json.loads(response.read_text(encoding='utf-8'))
        if actual['evaluation_binding']!=audit or expected!=actual['continuation']: raise AssertionError('fresh process exact continuation differs')
        if actual['pid']==os.getpid(): raise AssertionError('resume process must be independent')
        actuals.append(actual)
    if actuals[0]['pid']==actuals[1]['pid']: raise AssertionError('fresh worker process identities differ')
    if runtime.checkpoint()!=saved: raise AssertionError('resume check mutated input runtime')
    return _finish(root,dict(schema='mind-cross-process-resume/0.5.5',exact=True,parent_pid=os.getpid(),child_pid=actuals[0]['pid'],
        child_pids=[a['pid'] for a in actuals],request_sha256=course.sha(root/'request.json'),
        response_sha256=[course.sha(root/f'actual-{i}.json') for i in range(2)],**expected),audit)


def resume(model,checkpoint,output,*,decisions=8,seconds=DAY,timeout=120):
    from prototype.npc_policy.model_v55 import Scorer
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    _cpu(); source_audit(); scorer=Scorer(model,device='cpu'); path=Path(checkpoint)
    saved=course.read_gzip(path) if path.suffix=='.gz' else json.loads(path.read_text(encoding='utf-8'))
    return fresh_process_resume(MindRuntime.restore(saved,scorer),model,output,decisions=decisions,seconds=seconds,timeout=timeout)


def personality(model,checkpoint,output,*,limit=4):
    from prototype.npc_policy.model_v55 import Scorer
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    _cpu(); audit=source_audit(); scorer=Scorer(model,device='cpu'); path=Path(checkpoint)
    saved=course.read_gzip(path) if path.suffix=='.gz' else json.loads(path.read_text(encoding='utf-8'))
    runtime=MindRuntime.restore(saved,scorer); root=Path(output); root.mkdir(parents=True,exist_ok=False)
    return _finish(root,dict(schema='mind-personality-diagnostic/0.5.5',model=scorer.identity,**persona_probes(runtime,limit)),audit)


def main(argv=None):
    argv=list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0]=='_resume-worker':
        p=argparse.ArgumentParser(); p.add_argument('--request',required=True); p.add_argument('--output',required=True)
        args=p.parse_args(argv[1:]); _cpu(); request=json.loads(Path(args.request).read_text(encoding='utf-8'))
        if source_audit()!=request['evaluation_binding']: raise ValueError('resume evaluator/source identity')
        from prototype.npc_policy.model_v55 import Scorer
        from prototype.shared_world.mind_runtime_v55 import MindRuntime
        scorer=Scorer(request['model'],device='cpu'); runtime=MindRuntime.restore(request['checkpoint'],scorer)
        continuation=_continuation(runtime,request['decisions'],request['seconds'],output=args.output)
        path=Path(args.output)
        artifacts={name:dict(path=p.name,sha256=course.sha(p)) for name,p in
            (('checkpoint',path.with_name(path.stem+'-final.json.gz')),('trace',path.with_name(path.stem+'-trace.jsonl.gz')))}
        course.write_json(args.output,dict(pid=os.getpid(),continuation=continuation,evaluation_binding=source_audit(),artifacts=artifacts)); return
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    for name in ('dev','blind','calibrate','controls','learned-controls','personality','population','resume'):
        cmd=sub.add_parser(name); cmd.add_argument('--output',required=True)
        if name=='dev': cmd.add_argument('--models',nargs='+',required=True)
        elif name!='controls': cmd.add_argument('--model',required=True)
        if name in ('dev','blind','population'):
            if name!='population': cmd.add_argument('--population',type=int,default=8)
            cmd.add_argument('--decisions',type=int,default=10000000 if name=='population' else 20000)
            cmd.add_argument('--seconds',type=int,default=180*DAY if name=='blind' else 8*DAY)
            cmd.add_argument('--wall-seconds',type=float,default=600. if name=='population' else 120.)
        if name=='calibrate':
            cmd.add_argument('--dataset',required=True); cmd.add_argument('--batch-size',type=int,default=256)
        if name=='learned-controls':
            cmd.add_argument('--seeds',nargs='+',type=int,default=(99010,99011))
            cmd.add_argument('--profiles',nargs='+',choices=LEARNED_PROFILES,default=LEARNED_PROFILES)
            cmd.add_argument('--population',type=int,default=8); cmd.add_argument('--decisions',type=int,default=256)
            cmd.add_argument('--seconds',type=int); cmd.add_argument('--wall-seconds',type=float,default=60.)
        if name in ('resume','personality'): cmd.add_argument('--checkpoint',required=True)
        if name=='personality': cmd.add_argument('--limit',type=int,default=4)
        if name=='resume':
            cmd.add_argument('--decisions',type=int,default=8); cmd.add_argument('--seconds',type=int,default=DAY); cmd.add_argument('--timeout',type=float,default=120.)
        if name in ('controls','population'): cmd.add_argument('--seed',type=int,default=99010 if name=='controls' else 98000)
    args=vars(p.parse_args(argv)); command=args.pop('command')
    entry={'dev':develop,'blind':evaluate,'calibrate':calibrate,'controls':controlled_mechanics,'learned-controls':learned_controls,
           'personality':personality,'population':population,'resume':resume}[command]
    result=entry(**args)
    print(json.dumps(dict(command=command,output=str(Path(args['output']).resolve()),acceptance_claim=False)),flush=True)
    return result


if __name__=='__main__': main()
