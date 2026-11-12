"""Independent K-only controller audit, checkpoint reads and observed retry lineage."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from . import validate_preparation as runner
from .validate_supply import configure, configured_choose
from prototype.shared_world.g1_supply import World
from prototype.shared_world.g1_execution import MEDIUM


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def audit_controller(path):
    checkpoint = load(path/'checkpoint.json')
    initial = load(path/'initial.json')
    prefs = checkpoint['preferences']
    plans = {actor: dict(goal='prepare_G1_and_respond_to_actual_feedback', status='unstarted') for actor in prefs}
    reviews = dict.fromkeys(prefs, initial['now'])
    pending, counter = None, 0
    commands, failures, people = Counter(), Counter(), set()
    before_start_views = {}
    with gzip.open(path/'trace.jsonl.gz', 'rt', encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if pending is not None:
                assert row['op']=='command' and row['actor']==pending[0]
            if row['op']=='observe':
                actor, view = row['actor'], row['view']
                assert actor == view['self']['id'] == view['actor']
                assert not {'roots','meridians','potency','effective','probability','draw'} & set(view['self'])
                assert all(not {'potency','effective','expires'} & set(lot) for lot in view['inventory'])
                decision, review, status = configured_choose(view, prefs[actor], plans[actor], 86400)
                plans[actor]['status'] = status
                reviews[actor] = review
                if decision:
                    pending = (actor, decision, view['at'], view)
            elif row['op']=='command':
                actor, decision, at, view = pending
                assert row['source']=='RULE_SUPPLY_BASELINE' and row['preferences']==prefs[actor]
                assert row['goal']==plans[actor]['goal'] and (row['verb'],row['terms'])==decision
                assert row['cid']=='prepared-command.'+str(counter)
                counter += 1; people.add(actor); commands[row['verb']] += 1
                receipt = row['receipt']
                plans[actor]['last_receipt'] = receipt
                if not receipt['accepted']:
                    reviews[actor] = at+(30 if receipt['reason']=='missing_qualified_inputs' else 7)*86400
                    failures[receipt['reason']] += 1
                elif row['verb']=='start':
                    before_start_views[receipt['reference']] = dict(K=view, cid=row['cid'], receipt=receipt)
                pending = None
    assert pending is None and counter==checkpoint['counter']
    assert plans==checkpoint['plans'] and reviews==checkpoint['reviews']
    w = World(json.loads(checkpoint['world']))
    assert w.state==load(path/'final.json')
    return dict(path=str(path), controller_K_only=True, checkpoint_readback=True, commands=counter,
        submitted_people=len(people), by_verb=dict(commands), failures=dict(failures),
        outcomes=dict(Counter(a['outcome'] or a['phase'] for a in w.state['attempts'].values())),
        final_sha256=runner.sha(path/'final.json'), checkpoint_sha256=runner.sha(path/'checkpoint.json'),
        trace_sha256=runner.sha(path/'trace.jsonl.gz')), w.state, before_start_views


def retry_case(state, witnesses, path):
    s, case = state, None
    previous = {}
    repeats, repeated_actors = [], set()
    for attempt in sorted(s['attempts'].values(), key=lambda a:a['order']):
        actor = attempt['actor']
        old = previous.get(actor)
        if old and old['outcome']=='backlash':
            failure = next(e for e in s['events'] if e['kind']=='BacklashReceived' and e['attempt']==old['id'])
            buys = [e for e in s['events'] if e['kind']=='Traded' and e['actor']==actor and
                    e['item']==MEDIUM and failure['at'] < e['at'] <= attempt['started']]
            new_buys = []
            for event in buys:
                offer = s['offers'][event['offer']]
                lot = s['lots'][offer['lot']]
                produced = next((e for e in s['events'] if e['kind']=='SupplyProduced' and e['lot']==lot['id']), None)
                job = s['supply']['history'].get(produced['origin']) if produced else None
                if job and job['verb']=='make' and job['terms']['recipe']=='proc.medium1' and job['outcome']=='completed':
                    assert lot['created_at'] > s['supply']['t0'] and lot['expires'] > attempt['started']
                    herbs = []
                    for entry in job['inputs']:
                        if entry['lot']['item']!='res.dew_herb': continue
                        harvest = next(e for e in s['events'] if e['kind']=='SupplyProduced' and e['lot']==entry['lot']['id'])
                        harvest_job = s['supply']['history'][harvest['origin']]
                        plant = s['supply']['plants'][harvest_job['plant']]
                        herbs.append(dict(plant=plant['id'], harvest_work=harvest_job['id'],
                            preT0_growth_s=plant['initial_growth_s'], actual_growth_s=plant['growth_s']-plant['initial_growth_s'],
                            harvest_quantity=harvest['quantity'], herb_used_g=entry['quantity']))
                    new_buys.append(dict(event=event, seller_consent=offer, lot=lot['id'],
                        actual_seller_commands=[cid for cid, rec in s['receipts'].items() if
                            rec['request']['verb']=='sell' and rec['receipt']['accepted'] and rec['receipt']['reference']==offer['id']],
                        actual_buyer_commands=[cid for cid, rec in s['receipts'].items() if
                            rec['request']['verb']=='accept' and rec['request']['actor']==actor and
                            rec['receipt']['accepted'] and rec['receipt']['reference']==offer['id']],
                        produced_at=lot['created_at'], expires=lot['expires'],
                        processing_work=job['id'], processing_actor=job['actor'],
                        actual_work_s=job['work_s'], heat_s=job['heat_s'], charcoal_g=job['fuel_quantity'],
                        raw_input_quantities=[dict(item=e['lot']['item'],quantity=e['quantity']) for e in job['inputs']],
                        herbs=herbs))
            if sum(b['event']['quantity'] for b in new_buys) >= 4:
                repeats.append(dict(actor=actor, first_attempt=old['id'], next_attempt=attempt['id'], outcome=attempt['outcome']))
                repeated_actors.add(actor)
                if case is None or (case['next_attempt']['outcome']!='stable' and attempt['outcome']=='stable'):
                    case = dict(schema='observed-supply-retry/0.1', run=str(path),
                        actor=actor, source='RULE_SUPPLY_BASELINE', neural_G1_choices=0, human_gold=False,
                        evidence_scope='world-truth lineage audit; only the separately named personal K is policy input',
                        first_attempt=old, received_failure=failure,
                        personal_recovery_and_preparation=[j for j in s['preparation']['history'].values()
                            if j['actor']==actor and failure['at']<=j['started']<=attempt['started']],
                        recovery_events=[e for e in s['events'] if e['actor']==actor and e['kind'] in ('RecoveryStarted','RecoveryCompleted')],
                        real_new_material_trades=new_buys, next_attempt=attempt,
                        personal_K_and_command_before_retry=witnesses[attempt['id']],
                        later_personal_K=s['actors'][actor]['K'])
        previous[actor] = attempt
    return repeats, case


def main():
    p = argparse.ArgumentParser(); p.add_argument('--root', required=True); args=p.parse_args()
    root = Path(args.root); configure()
    protocol = load(root/'protocol.json')
    assert protocol['runtime_sources']==runner.sources()
    assert load(root/'verification.json')['status']=='PASS'
    checks, repeat_summary, actual_commands = [], [], 0
    case = None
    for count in (16,32,500):
        for mode in ('full','cut','resumed'):
            path = root/str(count)/mode
            verification = load(path/'verification.json')
            assert verification['status']=='PASS' and verification['full_trace_replay']
            assert verification['runtime_sources']==runner.sources()
            check, state, witnesses = audit_controller(path)
            assert runner.sha(path/'trace.jsonl.gz')==verification['trace_sha256']
            actual_commands += verification['new_commands']
            checks.append(check)
            if mode=='full':
                repeats, candidate = retry_case(state, witnesses, path)
                # A correct finite supply does not guarantee that500 agents
                # coordinate it. Preserve the large-world behavior failure.
                if count in (16,32):
                    assert repeats, f'no mechanism witness at{count}'
                holdings = Counter()
                for lot in state['lots'].values():
                    if lot['item']==MEDIUM and lot['id'].startswith('supply-lot.'):
                        holdings[lot['owner']] += lot['quantity']
                repeat_summary.append(dict(population=count, repeats=repeats,
                    created_new_medium=state['supply']['produced'][MEDIUM],
                    new_medium_remaining_by_owner=dict(holdings),
                    actual_trades=sum(e['kind']=='Traded' for e in state['events'])))
                if case is None and candidate:
                    case = candidate
            print('PASS K/controller/readback',count,mode,flush=True)
        assert load(root/str(count)/'full/checkpoint.json')==load(root/str(count)/'resumed/checkpoint.json')
    runner.dump(root/'observed-retry-chain.json',case)
    runner.dump(root/'supply-controller-audit.json',dict(status='PASS',checks=checks,
        independent_logical_worlds=3, actual_new_selected_rule_commands=actual_commands,
        actual_G1_network_choices=0, model_training=0, repeat_summary=repeat_summary,
        witness_sha256=runner.sha(root/'observed-retry-chain.json'),current_runtime_sources=runner.sources()))


if __name__=='__main__': main()
