"""Independent K/plan recalculation and world-truth supply lineage evidence."""
import argparse
from collections import Counter
import copy
import gzip
import json
from pathlib import Path

from .validate_procurement import configure, SOURCE
from . import validate_preparation as runner
from prototype.shared_world.g1_procurement import World
from prototype.shared_world.procurement_policy import choose
from prototype.shared_world.g1_execution import MEDIUM


def load(path): return json.loads(Path(path).read_text(encoding='utf-8'))


def audit_controller(path):
    checkpoint,initial=load(path/'checkpoint.json'),load(path/'initial.json')
    prefs=checkpoint['preferences']
    plans={actor:dict(goal='prepare_G1_and_respond_to_actual_feedback',status='unstarted') for actor in prefs}
    reviews=dict.fromkeys(prefs,initial['now'])
    pending,counter=None,0
    witnesses={}
    with gzip.open(path/'trace.jsonl.gz','rt',encoding='utf-8') as stream:
        for line in stream:
            row=json.loads(line)
            if pending is not None: assert row['op']=='command' and row['actor']==pending[0]
            if row['op']=='observe':
                actor,view=row['actor'],row['view']
                assert actor==view['actor']==view['self']['id']
                assert not {'roots','meridians','potency','effective','probability','draw'} & set(view['self'])
                assert all(not {'potency','effective','expires'} & set(lot) for lot in view['inventory']+view['offers'])
                before_choice=copy.deepcopy(plans[actor])
                decision,review,status=choose(view,prefs[actor],plans[actor],86400)
                plans[actor]['status']=status;reviews[actor]=review
                if decision: pending=actor,decision,view,before_choice
            elif row['op']=='command':
                actor,decision,view,before_choice=pending
                assert row['source']==SOURCE and row['preferences']==prefs[actor]
                assert row['goal']==plans[actor]['goal'] and (row['verb'],row['terms'])==decision
                assert row['cid']=='prepared-command.'+str(counter)
                assert row['receipt']['command_id']==row['cid']
                counter+=1;receipt=row['receipt'];plans[actor]['last_receipt']=receipt
                if not receipt['accepted']:
                    reviews[actor]=view['at']+(30 if receipt['reason']=='missing_qualified_inputs' else 7)*86400
                elif row['verb']=='start':
                    witnesses[receipt['reference']]=dict(K=view,plan_before_choice=before_choice,
                        plan_after_command_receipt=copy.deepcopy(plans[actor]),command=row)
                pending=None
    assert pending is None and counter==checkpoint['counter']
    assert plans==checkpoint['plans'] and reviews==checkpoint['reviews']
    world=World(json.loads(checkpoint['world']))
    assert world.state==load(path/'final.json')
    return dict(path=str(path),controller_K_only=True,checkpoint_readback=True,commands=counter,
        checkpoint_sha256=runner.sha(path/'checkpoint.json'),trace_sha256=runner.sha(path/'trace.jsonl.gz')),world.state,witnesses


def root_lot(state,key):
    seen=set()
    while key.startswith('lot.split.'):
        assert key not in seen;seen.add(key)
        key=state['offers'][key.removeprefix('lot.split.')]['lot']
    return state['lots'][key]


def retry_evidence(state,witnesses):
    previous={};repeats=[];case=None
    for attempt in sorted(state['attempts'].values(),key=lambda a:a['order']):
        actor=attempt['actor'];old=previous.get(actor);previous[actor]=attempt
        if not old or old['outcome']!='backlash': continue
        failure=next(e for e in state['events'] if e['kind']=='BacklashReceived' and e['attempt']==old['id'])
        chain=[]
        for trade in state['events']:
            if not (trade['kind']=='Traded' and trade['actor']==actor and trade['item']==MEDIUM and
                    failure['at']<trade['at']<=attempt['started']): continue
            offer=state['offers'][trade['offer']];lot=root_lot(state,offer['lot'])
            production=next((e for e in state['events'] if e['kind']=='SupplyProduced' and e['lot']==lot['id']),None)
            if not production: continue
            job=state['supply']['history'][production['origin']]
            assert job['outcome']=='completed' and job['terms']['recipe']=='proc.medium1'
            assert lot['created_at']>state['supply']['t0'] and lot['expires']>attempt['started']
            sellers=[cid for cid,r in state['receipts'].items() if r['request']['verb']=='sell' and
                     r['receipt']['accepted'] and r['receipt']['reference']==offer['id']]
            buyers=[cid for cid,r in state['receipts'].items() if r['request']['actor']==actor and
                    r['receipt']['accepted'] and r['at']==trade['at'] and
                    ((r['request']['verb']=='accept' and r['request']['terms']['offer']==offer['id']) or
                     (r['request']['verb']=='accept_set' and offer['id'] in r['request']['terms']['offers']))]
            assert sellers and buyers
            herbs=[]
            for entry in job['inputs']:
                if entry['lot']['item']!='res.dew_herb': continue
                raw=root_lot(state,entry['lot']['id'])
                harvest=next(e for e in state['events'] if e['kind']=='SupplyProduced' and e['lot']==raw['id'])
                work=state['supply']['history'][harvest['origin']]
                plant=state['supply']['plants'][work['plant']]
                herbs.append(dict(plant=plant['id'],harvest_work=work['id'],
                    actual_growth_s=plant['growth_s']-plant['initial_growth_s'],herb_used_g=entry['quantity']))
            assert herbs
            chain.append(dict(trade=trade,offer=offer,root_lot=lot['id'],seller_commands=sellers,buyer_commands=buyers,
                real_processing_job=job,actual_harvests=herbs))
        if sum(e['trade']['quantity'] for e in chain)<4: continue
        summary=dict(actor=actor,first_attempt=old['id'],next_attempt=attempt['id'],outcome=attempt['outcome'])
        repeats.append(summary)
        if case is None or (case['next_attempt']['outcome']!='stable' and attempt['outcome']=='stable'):
            case=dict(schema='observed-procurement-retry/0.2',source=SOURCE,human_gold=False,
                evidence_scope='W lineage audit; only separately named personal K/plan are decision input',
                first_attempt=old,received_failure=failure,new_material_chain=chain,next_attempt=attempt,
                personal_K_plan_and_request_before_retry=witnesses[attempt['id']],later_K=state['actors'][actor]['K'])
    return repeats,case


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);args=p.parse_args()
    configure();root=Path(args.root);protocol=load(root/'protocol.json')
    assert protocol['runtime_sources']==runner.sources()
    assert load(root/'verification.json')['status']=='PASS'
    checks=[];metrics=[];actual=0;cases={}
    for count in protocol['populations']:
        for mode in ('full','cut','resumed'):
            path=root/str(count)/mode;v=load(path/'verification.json')
            assert v['status']=='PASS' and v['full_trace_replay'] and v['runtime_sources']==runner.sources()
            assert runner.sha(path/'trace.jsonl.gz')==v['trace_sha256']
            check,state,witnesses=audit_controller(path)
            checks.append(check);actual+=v['new_commands']
            if mode=='full':
                repeats,case=retry_evidence(state,witnesses)
                cases[str(count)]=case
                plans=load(path/'checkpoint.json')['plans']
                holdings=Counter()
                for lot in state['lots'].values():
                    if lot['item']==MEDIUM and root_lot(state,lot['id'])['created_at']>state['supply']['t0']:
                        holdings[lot['owner']]+=lot['quantity']
                metrics.append(dict(population=count,rule_commands=v['new_commands'],outcomes=v['outcomes'],
                    repeats=repeats,new_medium_produced=state['supply']['produced'][MEDIUM],
                    new_medium_holdings=dict(holdings),actual_trades=sum(e['kind']=='Traded' for e in state['events']),
                    plan_phases=dict(Counter(plan['procurement']['phase'] for plan in plans.values() if 'procurement' in plan)),
                    plan_modes=dict(Counter(plan['procurement']['mode'] for plan in plans.values() if 'procurement' in plan))))
            print('PASS K/controller/plans/readback',count,mode,flush=True)
        assert load(root/str(count)/'full/checkpoint.json')==load(root/str(count)/'resumed/checkpoint.json')
    runner.dump(root/'observed-retry-chains.json',cases)
    runner.dump(root/'procurement-controller-audit.json',dict(status='PASS',checks=checks,metrics=metrics,
        actual_new_selected_rule_commands=actual,actual_G1_network_choices=0,new_GPU_training=0,
        retry_500_behavior_passed=any(m['population']==500 and m['repeats'] for m in metrics),
        current_runtime_sources=runner.sources(),witness_sha256=runner.sha(root/'observed-retry-chains.json')))


if __name__=='__main__': main()
