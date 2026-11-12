"""Bind actual v5.4 artifacts; preserve failed gates and incomplete windows."""
import argparse
from collections import Counter
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('training','evaluation','population','output'):p.add_argument('--'+key,required=True)
    p.add_argument('--browser');p.add_argument('--controlled');p.add_argument('--calibration');p.add_argument('--verification')
    p.add_argument('--continuations',nargs='*',default=[]);args=p.parse_args()
    from prototype.npc_policy.model_v52 import sha
    from prototype.npc_policy.model_v54 import Scorer,bindings
    def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
    training=read(args.training);selected=training['selected_manifest'] or training.get('diagnostic_manifest')
    if training['status'] not in ('COMPLETE','RETENTION_GATE_FAILED') or not selected:raise ValueError('no registered trained candidate')
    if training['status']=='RETENTION_GATE_FAILED' and not training.get('diagnostic_only'):raise ValueError('rejected model must remain diagnostic')
    model=Scorer(selected);evaluation=read(args.evaluation);population=read(args.population)
    if evaluation['model']!=model.identity or population['model']!=model.identity:raise ValueError('model mismatch')
    expected={(seed,mode) for seed in range(93000,93006) for mode in ('v53','v54_without_social','v54')}
    if {(r['seed'],r['mode']) for r in evaluation['results']}!=expected or len(evaluation['results'])!=18:
        raise ValueError('all eighteen fresh-world comparisons required')
    if population['population']!=500:raise ValueError('500-person evidence required; small tool smoke is separate')
    if evaluation['sources']!=bindings() or population['sources']!=bindings():raise ValueError('evaluation sources differ')
    from prototype.shared_world.tools.event_runtime_v54 import binding as driver_binding
    driver=driver_binding()
    if evaluation.get('execution_driver')!=driver or population.get('execution_driver')!=driver:
        raise ValueError('final execution driver mismatch')
    continuations=[read(path) for path in args.continuations]
    if continuations and any(r!=continuations[0] for r in continuations):raise ValueError('fresh process continuation mismatch')
    actions=Counter();domains=Counter();rejections=Counter();new=[r for r in evaluation['results'] if r['mode']=='v54']
    for row in new:actions.update(row['actions']);domains.update(row['domains']);rejections.update(row['rejections'])
    paths=[args.training,args.evaluation,args.population,selected,*args.continuations]
    browser=read(args.browser) if args.browser else None
    if browser:
        if browser.get('execution_driver')!=driver:raise ValueError('browser driver mismatch')
        if browser['model']!=model.identity or not browser['actual_edge'] or browser['failed']:
            raise ValueError('actual browser model/checks mismatch')
        if sha(browser['screenshot'])!=browser['screenshot_sha256']:raise ValueError('browser screenshot changed')
        paths.extend([args.browser,browser['screenshot']])
    extra={key:read(getattr(args,key)) for key in ('controlled','calibration','verification') if getattr(args,key)}
    for key,value in extra.items():
        if key!='verification' and value['model']!=model.identity:raise ValueError(key+' model mismatch')
        if key=='controlled' and value.get('execution_driver')!=driver:raise ValueError('controlled driver mismatch')
        paths.append(getattr(args,key))
    report=dict(schema='mind-evidence/0.5.4',model=model.identity,candidate_manifest=selected,
        selected_manifest=training['selected_manifest'],diagnostic_only=training.get('diagnostic_only',False),sources=bindings(),
        artifact_sha256={path:sha(path) for path in paths},training=dict(status=training['status'],
        experiments=len(training['experiments']),selected=model.metadata,blind_used_for_selection=training['blind_used_for_selection']),
        evaluation=evaluation,population=population,continuations=continuations,
        browser=browser,
        supplemental=extra,
        natural_summary=dict(worlds=len(new),full_windows=sum(r['stop']=='time_window' for r in new),
            actions=dict(actions),domains=dict(domains),rejections=dict(rejections)),
        personal_goal_counter_scope='bounded social_agenda interaction subgoals; not primary needs satisfied',
        default_replaced=False,full_product_accepted=False,execution_driver=driver)
    report['artifact_sha256']['prototype/shared_world/tools/event_runtime_v54.py']=sha('prototype/shared_world/tools/event_runtime_v54.py')
    calibration=extra.get('calibration',{}).get('groups',{}).get('all',{})
    report['quality_gates']=dict(parent_retention=model.metadata['catastrophic_forgetting_gate_pass'],
        natural_full_windows=sum(r['stop']=='time_window' for r in new),natural_worlds=len(new),
        population_full_window=population['stop']=='time_window',
        population_one_second_first_round=population['one_second_first_round_passed'],
        forecast_heads_beating_zero=[k for k,v in calibration.items() if v['mae'] is not None and v['mae']<v['zero_predictor_mae']])
    Path(args.output).parent.mkdir(parents=True,exist_ok=True)
    Path(args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps(dict(model=model.identity,natural=report['natural_summary'],population_stop=population['stop'])),flush=True)


if __name__=='__main__':main()
