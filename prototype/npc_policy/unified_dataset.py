"""Audited personal-K corpus; real autonomy and scripted fixtures are distinct."""
import argparse,copy,gzip,json,random
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from . import unified_policy as policy
from .g1_information_dataset import dump,sha
from prototype.shared_world.tools.validate_foundation_practice import sources as world_sources
from prototype.shared_world.foundation_practice import World,KIT
from prototype.shared_world.continuation import DAY,TARGET

PARENT=Path('prototype/npc_policy/runs/d72b-foundation-joint-v1')
SOURCES=('prototype/npc_policy/unified_policy.py','prototype/npc_policy/unified_rubric.py',__file__)
NEEDED={'G1','supply','theory','practice','control','growth','source_blocked','information','reading_busy','practice_busy','source_permission','book_permission'}


def bindings():return {**world_sources(),**{p:sha(p) for p in SOURCES}}


def _private_truth(value,path=()):
    if isinstance(value,dict):
        for key in {'meridians','effective','potency','draw','seed','inboxes'}&set(value):
            allowed=(path==('evidence',) and value[key]=='unknown') or (len(path)==2 and path[0]=='events' and key=='effective' and value.get('kind')=='PracticeEnded')
            if not allowed:raise ValueError('unified private truth in K: '+'.'.join(map(str,(*path,key))))
        for key,item in value.items():_private_truth(item,(*path,key))
    elif isinstance(value,list):
        for i,item in enumerate(value):_private_truth(item,(*path,i))


def record(view,pref,plans,origin,actual,augmentation=False):
    _private_truth(view);c=policy.options(view,pref,plans);x=policy.encode(view,pref,plans,c);p,ok=policy.targets(view,pref,plans,c)
    return dict(view=copy.deepcopy(view),preferences=copy.deepcopy(pref),plan_before=copy.deepcopy(plans),origin=copy.deepcopy(origin),
        actual=copy.deepcopy(actual),preference_augmentation=augmentation,candidates=c,features=x.tolist(),probability=p.tolist(),acceptable=ok.tolist())


def audit_record(row):
    _private_truth(row['view']);c=policy.options(row['view'],row['preferences'],row['plan_before'])
    if policy.digest(c)!=policy.digest(row['candidates']):raise ValueError('unified course proposal binding')
    x=policy.encode(row['view'],row['preferences'],row['plan_before'],c);p,ok=policy.targets(row['view'],row['preferences'],row['plan_before'],c)
    if not np.array_equal(x,np.asarray(row['features'],np.float32)):raise ValueError('unified course feature binding')
    if not np.array_equal(p,np.asarray(row['probability'],np.float32)) or not np.array_equal(ok,np.asarray(row['acceptable'],bool)):raise ValueError('unified course rubric binding')
    if not np.isfinite(x).all() or not np.isfinite(p).all() or not np.isclose(p.sum(),1) or not ok.any():raise ValueError('unified invalid numerical course')
    if not row['origin'].get('world_group'):raise ValueError('unified missing world group')


def audit_groups(groups):
    if set(groups['train'])&set(groups['validation']):raise ValueError('unified derived world group overlap')


def admitted(coverage):
    return all(NEEDED<=set(c['stages']) and c['unique_observations'].get('information',0)>=8 and
        c['multi_answer_frames']>0 and c['actual_failed_practice_frames']>0 for c in coverage.values())


def observation_id(origin):
    source=origin.get('source');group=origin.get('world_group');line=origin.get('line')
    if type(line) is not int or line<1 or not isinstance(source,str):raise ValueError('unified origin identity types')
    fields={'source','world_group','line'}
    parents={'16-standing':'seed:58216','16-segment':'seed:58216','16-absent':'seed:58216','32-standing':'seed:58232'}
    if source in parents:
        fields|={'row_sha256','parent_trace_sha256'}
        if group!=parents[source]:raise ValueError('unified parent identity group')
        for name in ('row_sha256','parent_trace_sha256'):
            value=origin.get(name)
            if not isinstance(value,str) or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):raise ValueError('unified origin digest shape')
    elif source=='scripted_actual_fixture':
        if group not in ('curated:58311','curated:58361'):raise ValueError('unified scripted identity')
    elif source.startswith('scripted_information_fixture.'):
        suffix=source.rsplit('.',1)[1]
        if not suffix.isdigit() or suffix!=str(int(suffix)) or int(suffix) not in (*range(58321,58329),*range(58371,58379)) or group!='curated:'+suffix:raise ValueError('unified source alias/group')
    else:raise ValueError('unified unregistered origin identity')
    if set(origin)!=fields:raise ValueError('unified unexpected origin metadata')
    return policy.digest([source,group,line])


def audit_parent_row(row,original,expected_group):
    if row['origin']['world_group']!=expected_group or row['origin']['row_sha256']!=policy.digest(original):raise ValueError('unified actual origin group/digest')
    for key in ('view','plan_before'):
        if policy.digest(row[key])!=policy.digest(original[key]):raise ValueError('unified fabricated origin '+key)
    if policy.digest(row['actual'])!=policy.digest(dict(action=original['action'],receipt=original['receipt'])):raise ValueError('unified fabricated actual execution')
    if not row['preference_augmentation'] and row['preferences']!=original['preferences']:raise ValueError('unified unmarked preference counterfactual')
    if row['preference_augmentation'] and row['preferences'] not in [dict(preparation=p,standing_access=d) for p,d in [(10,False),(50,None),(90,True)]]:raise ValueError('unified undeclared preference counterfactual')


def stage(view):
    q=view['practice'];c=view['continuation'];me=view['self']
    if q['ongoing']:return 'practice_busy'
    if c['ongoing']:return 'reading_busy'
    if not policy.reference.previous.busy(view):
        if any(s['owner']==view['actor'] and not s['published'] for s in q['sources']):return 'source_permission'
        if any(b['owner']==view['actor'] and b['holder']==view['actor'] for b in c['copies']) and not any(a['owner']==view['actor'] and a['revoked_at'] is None and a['expires']>view['at'] for a in q['access']):return 'book_permission'
    if me['stage']==TARGET and not view['attempt']:
        if c['theory_seconds']<c['required_theory_seconds']:return 'theory'
        if not q['sources'] and not me['chapter_learned']:return 'source_blocked'
        if not me['chapter_learned']:return 'practice'
        if me['control']<20:return 'control'
        return 'growth'
    if view['information']['ongoing'] or any(l['item']=='res.medium_g1' and l['label_made_at'] is None for l in view['inventory']):return 'information'
    return 'supply' if view['supply']['role']!='consumer' else 'G1'


def _curated(root,split,seed):
    w=World.fixture(count=4,seed=seed,rooms=4,owner='actor.1',practice_source=True)
    for a in ('actor.0','actor.1','actor.2'):
        p=w.state['actors'][a];p.update(stage=TARGET,control=0,chapter_learned=False,source_control=80,
            progress=0,mana_capacity=w.rules.stages[TARGET]['mana_capacity'],life_limit_s=w.rules.life['realm.foundation'])
    w.state['course_origin']='explicit preT0 stable foundation actors0/1/2; no foundation theory, proficiency or control granted'
    w.validate();initial=w.dump();trace=[];rows=[];plans={a:policy.initial_plan() for a in w.state['actors']};counter=0
    group=f'curated:{seed}';pref=dict(preparation=75)
    def observe(actor='actor.2'):
        view=w.observe(actor);trace.append(dict(op='observe',actor=actor,view=view))
        rows.append(record(view,pref,plans[actor],dict(world_group=group,source='scripted_actual_fixture',line=len(trace)),None))
    def cmd(actor,verb,**terms):
        nonlocal counter
        cid=f'curated.{seed}.{counter}';counter+=1;r=w.command(cid,actor,verb,**terms)
        if not r['accepted']:raise ValueError('unified curated command '+r['reason'])
        plans[actor]['continuation']['last_receipt']=r
        plans[actor]['active_goal']=policy.goal_for(verb,policy.current_goal(plans[actor]),w.state['actors'][actor]['stage'])
        trace.append(dict(op='command',cid=cid,actor=actor,verb=verb,terms=terms,receipt=r));return r
    def advance(seconds):w.advance(seconds);trace.append(dict(op='advance',seconds=seconds))
    cmd('actor.1','publish_practice',source=KIT)
    access=cmd('actor.1','grant_access',copy='copy.foundation.1',price=2,expires=w.state['now']+360*DAY)['reference']
    observe('actor.0');cmd('actor.0','tend',days=1);advance(DAY);observe('actor.0')
    for i in range(20):
        observe();cmd('actor.2','use_access',access=access,seconds=8*3600)
        if i==0:advance(4*3600);observe();advance(DAY-4*3600)
        else:advance(DAY)
    for i in range(60):
        if w.state['actors']['actor.2']['mana']<3:
            cmd('actor.2','breathe',seconds=8*3600);advance(DAY)
        observe();cmd('actor.2','practice_foundation',source=KIT,exercise='gentle',seconds=8*3600,pulse=1,route=['gather','cycle','release'],vent=True)
        if i==0:advance(4*3600);observe();advance(DAY-4*3600)
        else:advance(DAY)
    observe()  # 480h and one test only: still not learned.
    if w.state['actors']['actor.2']['mana']<3:cmd('actor.2','breathe',seconds=8*3600);advance(DAY)
    cmd('actor.2','practice_foundation',source=KIT,exercise='gentle',seconds=3600,pulse=3,route=['gather','cycle','release'],vent=True);advance(3600);observe()
    cmd('actor.1','unpublish_practice',source=KIT);observe()
    cmd('actor.1','publish_practice',source=KIT);observe()
    for exercise,pulse in [('steady',2),('strong',3)]:
        if w.state['actors']['actor.2']['mana']<1:cmd('actor.2','breathe',seconds=8*3600);advance(DAY)
        cmd('actor.2','practice_foundation',source=KIT,exercise=exercise,seconds=3600,pulse=pulse,route=['gather','cycle','release'],vent=True);advance(3600)
    advance(DAY-w.state['now']%DAY)
    for _ in range(20):observe();cmd('actor.2','train_control',seconds=8*3600);advance(DAY)
    observe();cmd('actor.2','cultivate',seconds=30*DAY);advance(30*DAY);observe()
    replay=World(json.loads(initial),w.native)
    for row in trace:
        if row['op']=='advance':replay.advance(row['seconds'])
        elif row['op']=='observe':
            if replay.observe(row['actor'])!=row['view']:raise ValueError('unified curated K replay')
        elif replay.command(row['cid'],row['actor'],row['verb'],**row['terms'])!=row['receipt']:raise ValueError('unified curated command replay')
    if replay.dump()!=w.dump():raise ValueError('unified curated final replay')
    path=root/f'curated-{split}.jsonl.gz'
    with gzip.open(path,'wt',encoding='utf-8') as f:
        f.write(json.dumps(dict(op='initial',state=json.loads(initial)))+'\n')
        for row in trace:f.write(json.dumps(row)+'\n')
        f.write(json.dumps(dict(op='final',world_sha256=policy.digest(w.state)))+'\n')
    return rows,dict(world_group=group,trace_sha256=sha(path),actual_commands=counter,
        initial_origin=w.state['course_origin'],actual_autonomous_choices=0,full_World_K_command_replay=True,
        hours=480,distinct_tests=len(w.state['practice']['evidence']['actor.2']),final_progress=w.state['actors']['actor.2']['progress'])


def _information_scene(root,split,seed):
    w=World.fixture(count=4,seed=seed,rooms=4,owner='actor.0',practice_source=False,unknown_labels=['actor.2'])
    w.state['lots']['medium.2']['effective']=False
    w.state['course_origin']='declared T0 uncertain material mark and hidden ineffective actual batch; never input efficacy'
    w.validate();initial=w.dump();trace=[];rows=[];plan=policy.initial_plan();pref=dict(preparation=65,standing_access=False);counter=0
    def observe():
        v=w.observe('actor.2');trace.append(dict(op='observe',actor='actor.2',view=v))
        rows.append(record(v,pref,plan,dict(world_group=f'curated:{seed}',source=f'scripted_information_fixture.{seed}',line=len(trace)),None))
    def cmd(actor,verb,**terms):
        nonlocal counter
        cid=f'information-curated.{seed}.{counter}';counter+=1;r=w.command(cid,actor,verb,**terms)
        if not r['accepted']:raise ValueError('unified information fixture '+r['reason'])
        trace.append(dict(op='command',cid=cid,actor=actor,verb=verb,terms=terms,receipt=r))
        if actor=='actor.2':
            plan['g1']['last_receipt']=r;plan['active_goal']=policy.goal_for(verb,policy.current_goal(plan),w.state['actors'][actor]['stage'])
        return r
    def advance(seconds):w.advance(seconds);trace.append(dict(op='advance',seconds=seconds))
    observe();cmd('actor.2','read_label',lot='medium.2');observe();advance(60);observe()
    cmd('actor.2','start_with_lots',inputs=[dict(lot='medium.2',quantity=4)]);advance(w.rules.gate['settling_days']*DAY);observe()
    offer=cmd('actor.3','sell',lot='medium.3',quantity=4,price=4)['reference'];observe()
    cmd('actor.2','accept',offer=offer);observe()
    replay=World(json.loads(initial),w.native)
    for row in trace:
        if row['op']=='advance':replay.advance(row['seconds'])
        elif row['op']=='observe':
            if replay.observe(row['actor'])!=row['view']:raise ValueError('unified information K replay')
        elif replay.command(row['cid'],row['actor'],row['verb'],**row['terms'])!=row['receipt']:raise ValueError('unified information execution replay')
    if replay.dump()!=w.dump():raise ValueError('unified information final replay')
    path=root/f'information-{split}-{seed}.jsonl.gz'
    with gzip.open(path,'wt',encoding='utf-8') as f:
        f.write(json.dumps(dict(op='initial',state=json.loads(initial)))+'\n')
        for row in trace:f.write(json.dumps(row)+'\n')
        f.write(json.dumps(dict(op='final',world_sha256=policy.digest(w.state)))+'\n')
    return rows,dict(world_group=f'curated:{seed}',path=path.name,trace_sha256=sha(path),actual_commands=counter,actual_autonomous_choices=0,full_World_K_command_replay=True)


def build(output,per_stage=64):
    root=Path(output)
    if root.exists():raise ValueError('preserve unified corpus')
    if not 8<=per_stage<=128:raise ValueError('unified corpus bound')
    proof=json.loads((PARENT/'final-verification.json').read_text(encoding='utf-8'))
    if proof['status']!='PASS' or proof['sources']!=world_sources():raise ValueError('unified parent/source proof')
    root.mkdir(parents=True);source=bindings();groups={};coverage={};curated={}
    dump(root/'protocol.json',dict(schema='unified-course-protocol/0.1',sources=source,parent_final_sha256=sha(PARENT/'final-verification.json'),
        human_gold=False,development_validation_only=True,per_stage=per_stage,actual_choice_count_not_augmented=True,
        templates_can_overlap=True,new_GPU_training_count=0,official_49001_opened=False))
    for name in source:
        p=Path(name);relative=p.relative_to(Path.cwd()) if p.is_absolute() else p
        target=root/'source_snapshot'/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(p.read_bytes())
    parent_checks={x['id']:x for x in proof['checks']}
    for split,names in [('train',['16-standing','16-segment','16-absent']),('validation',['32-standing'])]:
        reservoir=defaultdict(list);counts=Counter();rng=random.Random(713 if split=='train' else 719)
        for name in names:
            path=PARENT/name/'trace.jsonl.gz'
            if sha(path)!=parent_checks[name]['artifacts']['trace.jsonl.gz']:raise ValueError('unified changed parent trace')
            seed=58216 if name.startswith('16') else 58232
            with gzip.open(path,'rt',encoding='utf-8') as f:
                for line_no,line in enumerate(f,1):
                    row=json.loads(line)
                    if row['op']!='decision' or not row['view']['self']['alive']:continue
                    bucket=stage(row['view']);counts[bucket]+=1
                    item=(row,dict(world_group=f'seed:{seed}',source=name,line=line_no,row_sha256=policy.digest(row),parent_trace_sha256=sha(path) if line_no==1 else parent_checks[name]['artifacts']['trace.jsonl.gz']))
                    if len(reservoir[bucket])<per_stage:reservoir[bucket].append(item)
                    else:
                        index=rng.randrange(counts[bucket])
                        if index<per_stage:reservoir[bucket][index]=item
        samples=[]
        for bucket in sorted(reservoir):
            for raw,origin in reservoir[bucket]:
                prefs=[raw['preferences']]
                if split=='train':prefs+=[dict(preparation=p,standing_access=delegation) for p,delegation in [(10,False),(50,None),(90,True)]]
                for index,pref in enumerate(prefs):
                    samples.append(record(raw['view'],pref,raw['plan_before'],origin,dict(action=raw['action'],receipt=raw['receipt']),index>0))
        extra,curated[split]=_curated(root,split,58311 if split=='train' else 58361);samples+=extra
        information=[]
        for seed in range(58321 if split=='train' else 58371,58329 if split=='train' else 58379):
            extra,summary=_information_scene(root,split,seed);samples+=extra;information.append(summary)
        curated[split+'_information']=information
        # Explicit exposure balancing, not extra world decisions. Origins and
        # genuine versus counterfactual preferences remain attached to repeats.
        buckets=defaultdict(list)
        for row in samples:buckets[stage(row['view'])].append(row)
        if split=='train':
            for bucket,rows in buckets.items():
                for i in range(max(0,64-len(rows))):
                    repeated=copy.deepcopy(rows[i%len(rows)]);repeated['exposure_repeat']=i+1;samples.append(repeated)
        x=[];p=[];masks=[];goods=[];stages=Counter();verbs=Counter();multi=0;outcomes=0
        with gzip.open(root/f'{split}.jsonl.gz','wt',encoding='utf-8') as f:
            for row in samples:
                audit_record(row);n=len(row['candidates'])
                if n==1:continue
                features=np.zeros((policy.MAX_CANDIDATES,len(policy.FEATURES)),np.float32);features[:n]=row['features']
                y=np.zeros(policy.MAX_CANDIDATES,np.float32);y[:n]=row['probability'];ok=np.zeros(policy.MAX_CANDIDATES,bool);ok[:n]=row['acceptable']
                x.append(features);p.append(y);masks.append(np.arange(policy.MAX_CANDIDATES)<n);goods.append(ok)
                stages[stage(row['view'])]+=1;verbs.update(c['action'][0] for c in row['candidates'] if c['action']);multi+=int(sum(row['acceptable'])>1)
                outcomes+=int(any(e['kind']=='PracticeEnded' and e.get('measurement',900)<900 for e in row['view']['events']))
                f.write(json.dumps(row,separators=(',',':'))+'\n')
        np.savez_compressed(root/f'{split}.npz',x=np.stack(x),p=np.stack(p),mask=np.stack(masks),acceptable=np.stack(goods))
        groups[split]=sorted({row['origin']['world_group'] for row in samples})
        unique={bucket:len({observation_id(row['origin']) for row in rows}) for bucket,rows in buckets.items()}
        coverage[split]=dict(decisions=len(x),stages=dict(stages),unique_observations=unique,candidate_verbs=dict(verbs),multi_answer_frames=multi,actual_failed_practice_frames=outcomes,
            training_exposure_repeats=sum('exposure_repeat' in row for row in samples),
            file_sha256=sha(root/f'{split}.npz'),raw_sha256=sha(root/f'{split}.jsonl.gz'),curated_trace_sha256=sha(root/f'curated-{split}.jsonl.gz'),
            information_traces={row['path']:row['trace_sha256'] for row in information})
    audit_groups(groups)
    manifest=dict(schema='unified-course/0.1',policy_manifest=dict(feature_count=len(policy.FEATURES),feature_schema=policy.SCHEMA),
        feature_spec=dict(sha256=policy.FEATURE_SHA,names=policy.FEATURES),sources=source,coverage=coverage,groups=groups,
        parent_final_sha256=sha(PARENT/'final-verification.json'),curated=curated,eligible_for_bounded_GPU_training=admitted(coverage),
        human_gold=False,development_validation_only=True,parent_World_K_replay_verified=True,all_new_candidates_features_labels_rechecked=True,
        new_world_behavior_not_yet_validated=True)
    dump(root/'manifest.json',manifest);return manifest


def _signature(row):
    return dict(view=policy.digest(row['view']),plan_before=policy.digest(row['plan_before']),actual=policy.digest(row['actual']),
        pref=row['preferences'],augmentation=row['preference_augmentation'],origin=row['origin'])


def _audit_origins(root,split,requests,manifest):
    parent=json.loads((PARENT/'final-verification.json').read_text(encoding='utf-8'))
    if sha(PARENT/'final-verification.json')!=manifest['parent_final_sha256'] or parent['sources']!=world_sources():raise ValueError('unified changed parent proof')
    checks={c['id']:c for c in parent['checks']}
    allowed={'16-standing','16-segment','16-absent'} if split=='train' else {'32-standing'}
    for source,items in requests.items():
        if source in allowed:
            path=PARENT/source/'trace.jsonl.gz';expected=checks[source]['artifacts']['trace.jsonl.gz']
            if sha(path)!=expected:raise ValueError('unified changed raw origin')
            found=set()
            with gzip.open(path,'rt',encoding='utf-8') as f:
                for i,line in enumerate(f,1):
                    if i not in items:continue
                    raw=json.loads(line);found.add(i)
                    for sig in items[i]:
                        origin=sig['origin'];group='seed:58216' if split=='train' else 'seed:58232'
                        if origin['world_group']!=group or origin['row_sha256']!=policy.digest(raw) or origin['parent_trace_sha256']!=expected:raise ValueError('unified origin identity')
                        if sig['view']!=policy.digest(raw['view']) or sig['plan_before']!=policy.digest(raw['plan_before']) or sig['actual']!=policy.digest(dict(action=raw['action'],receipt=raw['receipt'])):raise ValueError('unified origin K/plan/actual')
                        if not sig['augmentation'] and sig['pref']!=raw['preferences']:raise ValueError('unified altered actual preference')
                        if sig['augmentation'] and sig['pref'] not in [dict(preparation=p,standing_access=d) for p,d in [(10,False),(50,None),(90,True)]]:raise ValueError('unified unknown preference augmentation')
            if found!=set(items):raise ValueError('unified missing original lines')
            continue
        info=source.startswith('scripted_information_fixture.')
        if source!='scripted_actual_fixture' and not info:raise ValueError('unified unregistered origin')
        if info:
            seed=int(source.rsplit('.',1)[1]);allowed_seeds=range(58321,58329) if split=='train' else range(58371,58379)
            if seed not in allowed_seeds:raise ValueError('unified information fixture group')
        path=root/(f'information-{split}-{seed}.jsonl.gz' if info else f'curated-{split}.jsonl.gz');found=set()
        with gzip.open(path,'rt',encoding='utf-8') as f:
            initial=json.loads(next(f));w=World(initial['state']);plans={a:policy.initial_plan() for a in w.state['actors']}
            for i,line in enumerate(f,1):
                step=json.loads(line)
                if step['op']=='advance':w.advance(step['seconds'])
                elif step['op']=='command':
                    receipt=w.command(step['cid'],step['actor'],step['verb'],**step['terms'])
                    if receipt!=step['receipt']:raise ValueError('unified independent fixture command')
                    if not info or step['actor']=='actor.2':
                        plans[step['actor']]['g1' if info else 'continuation']['last_receipt']=receipt
                        plans[step['actor']]['active_goal']=policy.goal_for(step['verb'],policy.current_goal(plans[step['actor']]),w.state['actors'][step['actor']]['stage'])
                elif step['op']=='observe':
                    view=w.observe(step['actor'])
                    if view!=step['view']:raise ValueError('unified independent fixture K')
                    if i in items:
                        found.add(i)
                        for sig in items[i]:
                            expected_pref=dict(preparation=65,standing_access=False) if info else dict(preparation=75)
                            if (sig['origin']['world_group']!=f"curated:{w.state['seed']}" or sig['view']!=policy.digest(view) or
                                sig['plan_before']!=policy.digest(plans[step['actor']]) or sig['pref']!=expected_pref or sig['augmentation'] or sig['actual']!=policy.digest(None)):
                                raise ValueError('unified fixture sample binding')
                elif step['op']=='final' and policy.digest(w.state)!=step['world_sha256']:raise ValueError('unified independent fixture final')
        if found!=set(items):raise ValueError('unified missing fixture observations')


def load_checked(root,split,require_admitted=True):
    root=Path(root);m=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if m['schema']!='unified-course/0.1' or m['sources']!=bindings() or m['feature_spec']['sha256']!=policy.FEATURE_SHA:raise ValueError('unified corpus source/schema')
    audit_groups(m['groups'])
    if require_admitted and (not m['eligible_for_bounded_GPU_training'] or not admitted(m['coverage'])):raise ValueError('unified corpus admission failed')
    for s in ('train','validation'):
        if (sha(root/f'{s}.npz')!=m['coverage'][s]['file_sha256'] or sha(root/f'{s}.jsonl.gz')!=m['coverage'][s]['raw_sha256'] or
            sha(root/f'curated-{s}.jsonl.gz')!=m['coverage'][s]['curated_trace_sha256'] or
            any(sha(root/name)!=value for name,value in m['coverage'][s]['information_traces'].items())):raise ValueError('unified corpus artifact')
    data={k:v for k,v in np.load(root/f'{split}.npz').items()}
    count=m['coverage'][split]['decisions'];shape=(count,policy.MAX_CANDIDATES)
    if (set(data)!= {'x','p','mask','acceptable'} or data['x'].shape!=(*shape,len(policy.FEATURES)) or
        data['p'].shape!=shape or data['mask'].shape!=shape or data['acceptable'].shape!=shape or
        data['x'].dtype!=np.float32 or data['p'].dtype!=np.float32 or data['mask'].dtype!=np.bool_ or data['acceptable'].dtype!=np.bool_):raise ValueError('unified tensor types/shapes')
    rows=[];origins=defaultdict(lambda:defaultdict(list));stages=Counter();unique=defaultdict(set);verbs=Counter();multi=failed=repeats=0
    with gzip.open(root/f'{split}.jsonl.gz','rt',encoding='utf-8') as f:
        for i,line in enumerate(f):
            row=json.loads(line);audit_record(row);n=len(row['candidates']);rows.append(row['origin']['world_group'])
            origins[row['origin']['source']][row['origin']['line']].append(_signature(row))
            bucket=stage(row['view']);stages[bucket]+=1;unique[bucket].add(observation_id(row['origin']))
            verbs.update(c['action'][0] for c in row['candidates'] if c['action']);multi+=int(sum(row['acceptable'])>1)
            failed+=int(any(e['kind']=='PracticeEnded' and e.get('measurement',900)<900 for e in row['view']['events']));repeats+=int('exposure_repeat' in row)
            if (not np.array_equal(data['x'][i,:n],np.asarray(row['features'],np.float32)) or not np.array_equal(data['p'][i,:n],np.asarray(row['probability'],np.float32)) or
                not np.array_equal(data['acceptable'][i,:n],np.asarray(row['acceptable'],bool)) or not np.array_equal(data['mask'][i],np.arange(policy.MAX_CANDIDATES)<n) or
                np.any(data['x'][i,n:]!=0) or np.any(data['p'][i,n:]!=0) or np.any(data['acceptable'][i,n:])):raise ValueError('unified tensor/raw binding')
    if len(rows)!=len(data['x']) or sorted(set(rows))!=m['groups'][split]:raise ValueError('unified corpus raw groups')
    if dict(stages)!=m['coverage'][split]['stages'] or {k:len(v) for k,v in unique.items()}!=m['coverage'][split]['unique_observations']:raise ValueError('unified fabricated coverage')
    measured=dict(decisions=len(rows),candidate_verbs=dict(verbs),multi_answer_frames=multi,actual_failed_practice_frames=failed,training_exposure_repeats=repeats)
    if any(m['coverage'][split][k]!=value for k,value in measured.items()):raise ValueError('unified fabricated admission counters')
    _audit_origins(root,split,origins,m)
    return data


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--per-stage',type=int,default=64);a=p.parse_args()
    print(json.dumps(build(a.output,a.per_stage)['coverage']),flush=True)
