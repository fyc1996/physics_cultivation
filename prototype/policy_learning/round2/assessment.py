"""Independent authored cases, actual deadline/resource outcomes and CPU benchmark."""
import argparse
import gzip
import json
from pathlib import Path
import time

import numpy as np

from experiment import ROOT,BASE,Environment,make_scenario,initialize,candidates,encode,teacher,v1


def dump(path,obj):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')


def case_passes(expect,chosen,base):
    if expect in ('accept','decline'):return chosen['kind']==expect
    if expect=='decline_or_counter':return chosen['kind'] in ('decline','counter')
    if expect=='same_as_safe_income':
        return all(chosen[k]==base[k] for k in ('kind','fee','deposit','duration'))
    raise ValueError('unaudited diagnostic expectation')


def resource_checks(d):
    # Process(k3), acceptance(k2) and return(k4) lock the one furnace.
    exclusive=[a for a in d.get('commands',[]) if a['kind'] in (2,3,4) and a['status']==1]
    overlaps=any(max(a['start'],b['start'])<min(a['end'],b['end'])
                 for i,a in enumerate(exclusive) for b in exclusive[i+1:])
    return dict(money_conserved=d['money_total']==d['initial_money_total'],
                nonnegative_wallets=d['owner_money']>=0 and d['borrower_money']>=0,
                deposits_consistent=all(0<=l['refunded']<=l['deposit'] for l in d['loans']),
                all_responsibilities_settled=all(l['complete'] and l['returned_at']>=0 for l in d['loans']),
                tool_returned=d['tool_container']=='bag_lan',finite_tool_commands=not overlaps)


def fraction(values):
    return dict(numerator=sum(bool(v) for v in values),denominator=len(values),
                rate=sum(bool(v) for v in values)/len(values) if values else None)


def summarize(rows):
    return dict(worlds=len(rows),practice_by_deadline=fraction([r['outcome']['practice_by_deadline'] for r in rows if r['outcome']['practice_applicable']]),
                claim_on_time=fraction([r['outcome']['claim_on_time'] for r in rows if r['outcome']['claim_applicable']]),
                claim_delivered=fraction([r['outcome']['claim_delivered'] for r in rows if r['outcome']['claim_applicable']]),
                mean_income_delta=sum(r['income_delta'] for r in rows)/len(rows),
                resources={k:fraction([r['resources'][k] for r in rows]) for k in rows[0]['resources']},
                selected_kinds={k:sum(r['chosen']['kind']==k for r in rows) for k in ('accept','decline','counter')})


def evaluate(only_gpu=False,only_equal=False):
    import torch
    from learning import Scorer,NativeScorer,export_model,rows as read_rows,metrics,load_arrays
    from runtime import NativeScorer as LegacyScorer
    from cases import diagnostic_cases
    torch.set_num_threads(4)
    # All architecture/data selection is already sealed in experiments.json.
    selection=json.loads((ROOT/'artifacts/experiments.json').read_text())
    checkpoint=torch.load(ROOT/'artifacts/runs/small-32768-20261030.pt',weights_only=True)
    small=Scorer(checkpoint['hidden']).eval();small.load_state_dict(checkpoint['state_dict'])
    export_model(small,ROOT/'artifacts/assessment_small.onnx')
    # Equal-data capacity control, separate from the retained small/32768 diagnostic.
    size=selection['selected']['worlds']
    cp=torch.load(ROOT/f'artifacts/runs/small-{size}-20261030.pt',weights_only=True)
    equal=Scorer(cp['hidden']).eval();equal.load_state_dict(cp['state_dict'])
    export_model(equal,ROOT/'artifacts/assessment_small_equal.onnx')
    data=list(read_rows('test'));report={};probes={}
    if only_gpu or only_equal:
        report=json.loads((ROOT/'artifacts/assessment.json').read_text())['metrics']
        probes=json.loads((ROOT/'artifacts/probes.json').read_text())
    with LegacyScorer(BASE/'artifacts/scorer.onnx') as old,NativeScorer(ROOT/'artifacts/assessment_small.onnx') as small_net, \
         NativeScorer(ROOT/'artifacts/selected.onnx') as selected,NativeScorer(ROOT/'gpu/selected.onnx') as gpu, \
         NativeScorer(ROOT/'artifacts/assessment_small_equal.onnx') as small_equal:
        def choose(name,v,cs):
            if name=='rule_v1':score=v1.teacher(v,cs)[0]
            elif name=='rule_v2':score=teacher(v,cs)[0]
            elif name=='network_v1':score=old.score(np.asarray(v1.encode(v,cs),dtype='float32'))
            else:score=(small_net if name=='small_v2' else small_equal if name=='small_equal_data' else gpu if name=='gpu_v2' else selected).score(np.asarray(encode(v,cs),dtype='float32'))
            return int(np.argmax(score)),[float(x) for x in score]
        for name in (('gpu_v2',) if only_gpu else ('small_equal_data',) if only_equal else ('rule_v1','network_v1','rule_v2','small_v2','small_equal_data','selected_v2','gpu_v2')):
            outcomes=[]
            with gzip.open(ROOT/f'artifacts/traces_{name}.jsonl.gz','wt',encoding='utf-8') as f,Environment() as e:
                for row in data:
                    s=make_scenario(row['seed']);v,h=initialize(e,s)
                    assert v==row['view']
                    cs=candidates(v);idx,scores=choose(name,v,cs);before=e.debug()['owner_money']
                    after=e.step(cs[idx]);out=e.finish();d=e.debug()
                    record=dict(seed=row['seed'],family=s['family'],chosen=cs[idx],outcome=out,resources=resource_checks(d),income_delta=d['owner_money']-before)
                    outcomes.append(record)
                    f.write(json.dumps(dict(**record,view=v,candidates=cs,scores=scores,selected=idx,observed_after=after,
                                            execution_debug=d),separators=(',',':'))+'\n')
            report[name]=summarize(outcomes)
            report[name]['by_family']={family:summarize([r for r in outcomes if r['family']==family]) for family in {r['family'] for r in outcomes}}
            results=[];safe=None
            for case,s,expect in diagnostic_cases():
                with Environment() as e:
                    v,h=initialize(e,s);cs=candidates(v);idx,scores=choose(name,v,cs);a=cs[idx]
                    if case=='safe_income':safe=a
                    after=e.step(a);out=e.finish()
                    results.append(dict(case=case,expectation=expect,passed=case_passes(expect,a,safe),chosen=a,
                                        view=v,candidates=cs,scores=scores,observed_after=after,outcome=out,execution_debug=e.debug()))
            probes[name]=results
            print(name,{k:v for k,v in report[name].items() if k!='by_family'},'probes',sum(r['passed'] for r in results),len(results),flush=True)
    dump(ROOT/'artifacts/assessment.json',dict(metrics=report,selection=selection['selected'],
         limitations=['v1 model lacks seven new features and used a different teacher/data; improvements are not capacity-only effects',
                      'driver handles secondary claim and continuations; only first response is learned',
                      'fixed deadlines checked using recorded successful completion times; advancing past deadline cannot turn a late action into on-time success']))
    dump(ROOT/'artifacts/probes.json',probes)


def benchmark():
    # A standalone invocation does not import torch. NativeScorer located by import
    # from learning would load it, so use the same small ctypes wrapper directly.
    import ctypes as ct
    import importlib.util
    import psutil
    from experiment import DIM,library
    dll=library();dll.pl_model_load.argtypes=[ct.c_wchar_p,ct.c_wchar_p];dll.pl_model_load.restype=ct.c_void_p
    dll.pl_model_destroy.argtypes=[ct.c_void_p];ptr=ct.POINTER(ct.c_float)
    dll.pl_score.argtypes=[ct.c_void_p,ptr,ct.c_longlong,ct.c_longlong,ptr]
    ort=Path(importlib.util.find_spec('onnxruntime').origin).parent/'capi/onnxruntime.dll'
    proc=psutil.Process();before=proc.memory_info().rss
    handle=dll.pl_model_load(str(ROOT/'artifacts/selected.onnx'),str(ort));assert handle
    def score(x):
        out=np.empty(len(x),dtype='float32');assert dll.pl_score(handle,x.ctypes.data_as(ptr),*x.shape,out.ctypes.data_as(ptr));return out
    def stat(xs):return dict(p50_ms=float(np.percentile(xs,50)),p95_ms=float(np.percentile(xs,95)),samples=len(xs))
    report=dict(rss_before_runtime=before,rss_after_runtime=proc.memory_info().rss,batches=[],
                boundary='reset/initialization/candidates excluded; encode includes array allocation; infer ctypes+ORT+output; execute step+finish with independent worlds and K feedback, not shared500 world; peak working set cumulative')
    for n in (1,16,64,500):
        envs=[];views=[];css=[]
        for i in range(n):
            e=Environment();envs.append(e);v,h=initialize(e,make_scenario(55000000+i));views.append(v);css.append(candidates(v))
        lengths=[len(c) for c in css];offsets=np.cumsum([0]+lengths)
        assert len({json.dumps(v,sort_keys=True) for v in views})==n
        def pack():return np.asarray([r for v,c in zip(views,css) for r in encode(v,c)],dtype='float32')
        x=pack()
        for _ in range(20):score(x)
        times={k:[] for k in ('encode','infer','decode','execute')}
        for _ in range(40):
            t0=time.perf_counter_ns();x=pack();t1=time.perf_counter_ns();s=score(x);t2=time.perf_counter_ns()
            choices=[c[int(s[a:b].argmax())] for c,a,b in zip(css,offsets[:-1],offsets[1:])];t3=time.perf_counter_ns()
            for k,a,b in [('encode',t0,t1),('infer',t1,t2),('decode',t2,t3)]:times[k].append((b-a)/1e6)
        for _ in range(8):
            for i,e in enumerate(envs):initialize(e,make_scenario(55000000+i))
            t=time.perf_counter_ns()
            for e,c in zip(envs,choices):e.step(c);e.finish()
            times['execute'].append((time.perf_counter_ns()-t)/1e6)
        mem=proc.memory_info();r=dict(persons=n,candidate_rows=len(x),unique_views=n,**{k:stat(v) for k,v in times.items()},
                                   rss_bytes=mem.rss,peak_working_set_bytes=getattr(mem,'peak_wset',None),input_bytes=x.nbytes)
        report['batches'].append(r);print(r,flush=True)
        for e in envs:e.close()
    dll.pl_model_destroy(handle);dump(ROOT/'artifacts/benchmark.json',report)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['evaluate','benchmark']);p.add_argument('--only-gpu',action='store_true');p.add_argument('--only-equal-small',action='store_true');a=p.parse_args()
    evaluate(a.only_gpu,a.only_equal_small) if a.command=='evaluate' else benchmark()
