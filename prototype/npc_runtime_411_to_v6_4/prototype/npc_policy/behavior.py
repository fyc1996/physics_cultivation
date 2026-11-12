"""Read-only diagnostics, never policy inputs or automatic error labels."""
import argparse
from collections import Counter,defaultdict
import gzip
import hashlib
import json
from pathlib import Path

from .candidates import build_candidates,RECIPE
from .dataset import read_rows


def classify_failure(request,trace,candidate=None):
    if trace['actor']!=request['actor_id'] or trace['at']<request['at']:
        raise ValueError('failure/request binding')
    result={'category':'unresolved','known_invalid_target_retry':False,'choice_quality':None}
    if trace.get('K_version')!=request['k_version']:
        return dict(result,category='execution_knowledge_unavailable')
    reason=trace['receipt']['reason']
    target=trace['step'].get('target')
    plan=request.get('plan')
    if reason=='offer_closed':
        if plan and plan.get('status')=='blocked' and plan.get('blocked_reason')=='offer_closed':
            steps=plan['steps'];cursor=plan['cursor']
            if cursor<len(steps) and steps[cursor].get('target')==target:
                return dict(result,category='known_invalid_target_retry',known_invalid_target_retry=True)
        terms=(candidate or {}).get('terms') or {}
        if terms.get('id')==target and terms.get('status')=='open' and terms.get('expires',0)>request['at']:
            stale=request.get('notices_observed_at')
            return dict(result,category='stale_quote_at_authorization' if stale is not None and stale<request['at']
                        else 'open_quote_at_authorization')
        return dict(result,category='quote_knowledge_unavailable')
    if reason in ('workstation_full','environment_full'):
        facts=request['view']
        names=['workstation.busy'] if reason=='workstation_full' else ['seats.capacity','seats.occupied']
        values=[facts.get(k,{'state':'unknown'}) for k in names]
        if any(v['state']=='stale' for v in values):return dict(result,category='stale_capacity_information')
        if any(v['state']!='known' for v in values):return dict(result,category='capacity_information_unavailable')
        busy=bool(values[0]['value']) if reason=='workstation_full' else values[1]['value']>=values[0]['value']
        return dict(result,category='known_capacity_pressure' if busy else 'capacity_changed_after_observation')
    if reason=='teacher_busy':return dict(result,category='counterparty_availability_unresolved')
    return dict(result,category='other_'+reason)


def candidate_offer_recall(view,*,profile='legacy-v1'):
    """C1 eligibility in this K only; no global stock, future state or policy."""
    exposed={(c.strategy,c.terms['id']) for c in build_candidates(view,profile=profile)
             if c.terms and c.strategy in ('buy_material','buy_ink','seek_teaching','accept_commission')}
    eligible=set();me=view['self'];at=view['at']
    closed=set(view.get('known_closed_offers',{}))|set(view.get('known_declined_offers',{}))
    if me['alive'] and not me['busy']:
        for offer in view.get('offers',[]):
            if (offer['maker']==me['id'] or offer['status']!='open' or offer['expires']<=at or
                offer['declined_by_me'] or str(offer['id']) in closed):continue
            strategy=None;kind=offer['kind']
            affordable=offer['price']<=min(me['money'],12)
            if kind=='sell' and affordable:
                item=offer['item'];quantity=me['inventory'][item]
                if quantity is None or quantity<(*RECIPE,200)[item]:
                    strategy='buy_ink' if item==3 else 'buy_material'
            elif kind=='commission' and me.get('knows_ink') is not False and view.get('workstation_busy') is not True:
                strategy='accept_commission'
            elif kind=='teach' and me.get('knows_ink') is not True and affordable:
                strategy='seek_teaching'
            if strategy:eligible.add((strategy,offer['id']))
    if not exposed<=eligible:raise ValueError('candidate recall rules disagree with builder')
    missing=eligible-exposed
    items={o['id']:o['item'] for o in view.get('offers',[])}
    return dict(eligible=len(eligible),exposed=len(exposed),omitted=len(missing),
                missing=[{'strategy':s,'target':t} for s,t in sorted(missing)],
                historical_decision_recall=None,physical_feasibility=None,
                eligible_resource_items=sorted({items[t] for s,t in eligible if s in ('buy_material','buy_ink')}),
                exposed_resource_items=sorted({items[t] for s,t in exposed if s in ('buy_material','buy_ink')}),
                scope='final personal K snapshot; C1 eligibility, not all conceivable plans')


def world_result_people(events):
    people=set()
    for event in events:
        kind=event['kind'];actor=event['actor'];other=event['other']
        if ((kind in ('CultivationProgress','ProcessProduced') and event['quantity']>0) or
            (kind=='Completed' and event.get('quantity',0)>0 and 0<=event.get('item',-1)<3)):
            people.add(actor)
        if kind in ('Traded','CommissionSettled','Learned'):
            people.update(x for x in (actor,other) if x>=0)
    return people


def repeated_failures(traces):
    last={};counts=Counter();sources=Counter()
    for trace in traces:
        if trace['receipt']['accepted']:continue
        actor=trace['actor'];reason=trace['receipt']['reason'];target=trace['step'].get('target')
        previous=last.get(actor)
        if previous and previous[0]==reason and 0<=trace['at']-previous[2]<=12*3600:
            counts['same_reason_within_12h']+=1
            relation=('no_explicit_target' if previous[1] is None or target is None else
                      'same_explicit_target' if previous[1]==target else 'different_explicit_target')
            counts[relation]+=1
            sources[trace.get('source','unknown')]+=1
        last[actor]=(reason,target,trace['at'])
    return {**counts,'by_execution_source':dict(sources)}


def analyze_run(path):
    path=Path(path)
    files=['episode.json','audit.json','decisions.jsonl.gz','execution.jsonl.gz','people.json.gz','final.debug.json']
    hashes={name:hashlib.sha256((path/name).read_bytes()).hexdigest() for name in files}
    def load(name):
        p=path/name
        if name.endswith('.gz'):
            with gzip.open(p,'rt',encoding='utf-8') as stream:return json.load(stream)
        return json.loads(p.read_text(encoding='utf-8'))
    episode=load('episode.json');audit=load('audit.json')
    profile=episode['configuration'].get('candidate_profile','legacy-v1')
    if audit.get('errors')!=[] or audit.get('audit_status')!='complete':
        raise ValueError('diagnostic requires a previously complete clean audit')
    decisions=list(read_rows(path/'decisions.jsonl.gz'))
    traces=list(read_rows(path/'execution.jsonl.gz'))
    people=load('people.json.gz');world=load('final.debug.json')
    accepted={t['actor'] for t in traces if t['receipt']['accepted']}
    attempts={t['actor'] for t in traces}
    historical=episode.get('historical_decisions',0)
    new_model_people={r['request']['actor_id'] for r in decisions
                      if r['source']=='NETWORK_NEW' and r['decision_index']>=historical}
    if (len(people)!=episode['population'] or len(decisions)!=episode['decisions'] or
        len(accepted)!=audit['successful_people'] or len(attempts)!=audit['submitted_people'] or
        len(new_model_people)!=audit['network_people_new']):
        raise ValueError('diagnostic input count binding differs from prior audit')
    results=world_result_people(world['events'])
    classifications=Counter();reasons=Counter();examples=defaultdict(list)
    by_person=defaultdict(Counter);chosen=defaultdict(Counter)
    repeated=repeated_failures(traces);prior_accepts={};world_explanations=Counter();sources=Counter()
    for row in decisions:
        chosen[row['request']['actor_id']][row['request']['candidates'][row['chosen']]['strategy']]+=1
    for index,trace in enumerate(traces):
        actor=trace['actor'];sources[trace['source']]+=1
        row=decisions[trace['decision']]
        request=row['request'];candidate=request['candidates'][row['chosen']]
        if trace['receipt']['accepted']:
            by_person[actor]['accepted_steps']+=1
            if trace['step']['verb']=='accept':prior_accepts[trace['step']['target']]=(index,actor)
            continue
        reason=trace['receipt']['reason'];reasons[reason]+=1;by_person[actor]['rejections']+=1
        diagnosis=classify_failure(request,trace,candidate)
        category=diagnosis['category'];classifications[category]+=1;by_person[actor][category]+=1
        explanation=None
        if reason=='offer_closed' and trace['step'].get('target') in prior_accepts:
            explanation={'prior_accept_trace':prior_accepts[trace['step']['target']][0],
                         'role':'world explanation only; not personal knowledge'}
            world_explanations['closed_with_recorded_prior_accept']+=1
        if len(examples[category])<3:
            examples[category].append(dict(trace_index=index,actor=actor,request_id=request['request_id'],
                decision=trace['decision'],reason=reason,step=trace['step'],diagnosis=diagnosis,
                world_explanation=explanation))
    # Final K is stored; historical full notice boards were not stored per request.
    recall=Counter();recall_people=Counter();recall_examples=[];completed=set();goal_switches=0
    for person in people:
        item=candidate_offer_recall(person['K'],profile=profile)
        for key in ('eligible','exposed','omitted'):recall[key]+=item[key]
        if item['eligible']:recall_people['people_with_eligible_quotes']+=1
        if item['omitted']:
            recall_people['people_with_omitted_quotes']+=1
            if len(recall_examples)<3:recall_examples.append({'actor':person['id'],'missing':item['missing'][:5]})
        goals=person['goals_history']+([person['goal']] if person['goal'] else [])
        if any(g['status']=='completed' and g['kind'] not in (
            'review_later','preserve_current_work','avoid_unwanted_commitment','release_time_and_accept_loss')
            and g.get('evidence') for g in goals):completed.add(person['id'])
        goal_switches+=sum(a['kind']!=b['kind'] for a,b in zip(goals,goals[1:]))
    no_accepted=[p['id'] for p in people if p['id'] not in accepted]
    cohorts=[]
    for p in people:
        if p['id'] not in accepted:
            cohorts.append(dict(actor=p['id'],preferences=p['preferences'],
                chosen_strategies=dict(chosen[p['id']]),failure_categories=dict(by_person[p['id']]),
                final_goal=p['goal']['kind'] if p['goal'] else None,
                final_intent=p['intent']['kind'] if p.get('intent') else None))
    preference_groups={}
    for preference in ('growth','wealth','learning','autonomy','patience'):
        buckets={}
        for name,low,high in [('low',0,33),('middle',34,66),('high',67,100)]:
            ids={p['id'] for p in people if low<=p['preferences'][preference]<=high}
            buckets[name]=dict(people=len(ids),accepted_step_people=len(ids&accepted),world_result_people=len(ids&results),
                               no_accepted_step_people=len(ids-accepted))
        preference_groups[preference]=buckets
    participants={o[k] for o in world['offers'] if o['status']=='running' for k in ('maker','taker') if o[k]>=0}
    if hashes!={name:hashlib.sha256((path/name).read_bytes()).hexdigest() for name in files}:
        raise ValueError('diagnostic inputs changed during analysis')
    request_recall=Counter()
    for row in decisions:
        context=row.get('candidate_context')
        if context is None:continue
        item=candidate_offer_recall(context['view'],profile=profile)
        request_recall['recorded_decisions']+=1
        for key in ('eligible','exposed','omitted'):request_recall[key]+=item[key]
        request_recall['eligible_resource_item_slots']+=len(item['eligible_resource_items'])
        request_recall['exposed_resource_item_slots']+=len(item['exposed_resource_items'])
    return dict(schema='npc-behavior-diagnostic/0.2',run=str(path),population=episode['population'],
        candidate_profile=profile,recorded_request_recall=dict(request_recall) if request_recall else None,
        source_sha256=hashes,
        prior_audit_reused=True,new_world_simulation=False,human_gold=False,training_labels=False,choice_quality=None,
        counts=dict(model_people_new=audit['network_people_new'],attempt_people=len(attempts),
            accepted_step_people=len(accepted),no_accepted_step_people=len(no_accepted),
            world_result_people=len(results),observed_nonwait_completed_goal_people=len(completed),
            recorded_goal_kind_switches=goal_switches,unsettled_agreement_people=len(participants)),
        result_scope='physical transfers/completions/progress; not net benefit, preference fit or game quality',
        deadline_metrics=None,failure_reasons=dict(reasons),failure_categories=dict(classifications),
        execution_sources=dict(sources),world_explanations=dict(world_explanations),
        repeated_failures=dict(repeated),repeated_failure_scope='diagnostic, not error labels; waits do not prove progress',
        final_K_offer_recall=dict(recall,**recall_people,examples=recall_examples,historical_decision_recall=None,
            scope='final K only; denominator C1 known quote eligibility; physical feasibility unknown'),
        no_accepted_people=cohorts,preference_groups=preference_groups,examples=dict(examples))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--runs',nargs='+',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args();output=Path(args.output)
    if output.exists():raise ValueError('diagnostic output exists; preserve previous results')
    output.mkdir(parents=True)
    for run in args.runs:
        result=analyze_run(run)
        (output/(Path(run).name+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({'run':run,'counts':result['counts'],'final_K_offer_recall':{
            k:v for k,v in result['final_K_offer_recall'].items() if k!='examples'}},ensure_ascii=False),flush=True)
