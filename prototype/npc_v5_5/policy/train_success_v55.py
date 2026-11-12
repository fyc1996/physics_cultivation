"""Outcome-linked imitation/preference experiment on the frozen v55 architecture.

This is an additional training recipe, never a runtime action rule. Unobserved
outcomes are not negatives. Every demonstration references an executed course.
The exact recipe is archived and hashed alongside every checkpoint.
"""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import shutil
import warnings
import numpy as np
import torch
from . import train_v55 as base,model_v55 as arch,course_v55 as course
from prototype.policy_learning.round2.gpu.optimizer import TensorAdamW

RECIPE='observed-linked-success/2'


def _output_gain(outputs,before,endview):
    old={r['id']:r['quantity'] for r in before.get('inventory',[])}
    held={r['id']:r['quantity'] for r in endview.get('inventory',[])}
    return any(r.get('owner')==before['actor'] and
               min(r['quantity'],held.get(r['lot'],0))-old.get(r['lot'],0)>0 for r in outputs)


def _agreement_contributes(reference,before,endview,objective):
    agreement=next((r for r in endview.get('society',{}).get('agreements',[])
                    if r['id']==reference),None)
    if not agreement or agreement.get('status')!='completed':return False
    actor=before['actor'];roles=agreement.get('roles',{})
    if actor not in roles.values() or agreement.get('ended',-1)<before['at']:return False
    if objective=='learning.skill' and agreement['kind']=='teaching':
        terms=agreement['terms'];recipe=terms['recipe']
        return (terms['teacher']!=actor and recipe not in before.get('society',{}).get('skills',[])
                and recipe in endview.get('society',{}).get('skills',[]))
    if objective=='cooperation.produce' and agreement['kind']=='cooperation':
        return _output_gain(agreement.get('outputs',[]),before,endview)
    return False


def linked_success(group,endview,*,events=None):
    """Require a matching actual record AND contribution to the selected predicate.

    Full saved events are label-audit evidence only, never model inputs. Personal
    event windows can omit old starts/ends; absent evidence excludes a positive.
    Unsupported work/predicate links are deliberately not inferred from a verb.
    """
    complete=bool(group['probability_mask'][0] and group['probability'][0])
    progress=bool(group['continuous_mask'][5] and group['continuous'][5]>1e-6)
    debt=bool(group['continuous_mask'][6] and group['continuous'][6]>0)
    if not (complete or progress or debt):return False
    before=group['before'];actor=before.get('actor');goal=group.get('goal')
    if not actor or actor!=endview.get('actor') or not goal:return False
    objective=goal.get('desired_state',{}).get('predicate',goal['objective'])
    start,finish=course._predicate(goal,before),course._predicate(goal,endview)
    if start is None or finish is None or finish<=start:return False
    events=endview.get('events',[]) if events is None else events
    personal=[e for e in events if e.get('actor')==actor and e['at']<=endview['at']]
    later=[e for e in personal if e['at']>=before['at']]
    action=group['execution']['action'];verb=action['verb'];terms=action['terms']
    receipt=group['execution'].get('receipt') or {}
    waiting=verb=='wait';work=before.get('active_work') or {}
    if waiting and not work:return False
    if not waiting and receipt.get('accepted') is not True:return False
    command=[e for e in later if receipt.get('command_id') and
             e.get('command_id')==receipt['command_id'] and e['at']==before['at']]
    if verb in ('society_propose','society_respond'):
        if verb=='society_respond' and terms.get('decision')!='accept':return False
        reference=terms.get('proposal',receipt.get('reference'))
        p=next((p for p in endview.get('society',{}).get('proposals',[]) if p['id']==reference),None)
        kind='SocietyProposed' if verb=='society_propose' else 'SocietyResponded'
        return bool(p and receipt.get('reference')==reference and
                    any(e['kind']==kind and e.get('proposal')==reference for e in command) and
                    _agreement_contributes(p.get('agreement'),before,endview,objective))
    if verb=='repay':
        reference=terms.get('obligation')
        old=next((r for r in before.get('interactions',{}).get('obligations',[]) if r['id']==reference),None)
        new=next((r for r in endview.get('interactions',{}).get('obligations',[]) if r['id']==reference),None)
        return bool(objective=='agreement.resolve' and reference==receipt.get('reference') and old and new
                    and old.get('debtor')==actor and new.get('debtor')==actor
                    and old['remaining']>new['remaining'] and new.get('paid',0)>old.get('paid',0)
                    and any(e['kind']=='SocialRepaid' and e.get('obligation')==reference
                            and e.get('amount',0)>0 for e in command))
    if verb=='organization_join':
        reference=terms.get('organization')
        member=lambda view:any(r['id']==reference and r.get('member')
                               for r in view.get('society',{}).get('organizations',[]))
        return bool(objective=='organization.belong' and reference==receipt.get('reference')
                    and not member(before) and member(endview)
                    and any(e['kind']=='SocietyOrganization' and e.get('organization')==reference
                            and e.get('verb')==verb for e in command))
    if (waiting and work.get('kind')=='attempt') or verb=='start_with_lots':
        reference=work.get('id') if waiting else receipt.get('reference')
        old=before.get('attempt') or {};new=endview.get('attempt') or {}
        milestones={'condensing':'CondensingStarted','stabilizing':'ProvisionalFoundation','stable':'FoundationStable'}
        return bool(objective=='growth.advance' and reference and new.get('id')==reference
                    and (not waiting or old.get('id')==reference)
                    and (waiting or any(e['kind']=='SettlingStarted' and e.get('attempt')==reference for e in command))
                    and any(e['kind']==milestones.get(new.get('phase')) and e.get('attempt')==reference
                            for e in later)
                    and not any(e['kind']=='AttemptEnded' and e.get('attempt')==reference
                                and e.get('outcome')!='stable' for e in later))
    if not waiting and verb not in ('society_work','travel','gather'):return False
    # Job starts carry immutable actor/verb/terms/command identity; the end is
    # matched by that same work ID, never by another completed job's outcome.
    reference=work.get('id') if waiting else (group.get('work_after') or {}).get('id',receipt.get('reference'))
    job=next((e.get('job') for e in personal if e['kind']=='SocietyJobStarted'
              and (e.get('work')==reference if waiting else
                   receipt.get('command_id') and e.get('command_id')==receipt['command_id'])
              and e.get('job',{}).get('actor')==actor),None)
    if not job:return False
    if waiting and (job['started']>before['at'] or
                    work.get('started') is not None and work['started']!=job['started']):return False
    if not waiting and group.get('work_after') and group['work_after'].get('id')!=job['id']:return False
    reference=job['id']
    if not waiting and (job.get('command_id')!=receipt.get('command_id') or job['verb']!=verb
                        or job['terms']!=terms or job['started']!=before['at']):return False
    if not waiting and verb!='society_work' and receipt.get('reference')!=reference:return False
    ends=[e for e in later if e['kind']=='SocietyJobEnded' and e.get('work')==reference]
    if len(ends)!=1 or ends[0].get('outcome')!='completed':return False
    if job['verb']=='society_work':
        if not waiting and receipt.get('reference')!=job.get('agreement'):return False
        return _agreement_contributes(job.get('agreement'),before,endview,objective)
    if job['verb']=='travel' and objective=='exploration.discover':
        place=job['terms']['place']
        return (place not in before.get('society',{}).get('known_places',[])
                and place in endview.get('society',{}).get('known_places',[]))
    if job['verb']=='gather' and objective=='resources.materials':
        outputs=[dict(owner=actor,lot=e['lot'],quantity=e['quantity']) for e in later
                 if e['kind']=='SocietyProduced' and e.get('origin')==reference and e.get('item')=='res.medium_g1']
        return _output_gain(outputs,before,endview)
    return False


def feedback(dataset_path,data,meta):
    positives=[];negatives=[];goal_ids={};verbs=Counter();pairs=defaultdict(list)
    root=Path(dataset_path).resolve().parent
    for name,digest in meta['provenance']['trajectories'].items():
        file=root/name
        if arch.sha(file)!=digest:raise ValueError('feedback actual trajectory changed')
        trajectory=course.read_gzip(file);start,end=trajectory['array_extent']
        if end-start!=len(trajectory['groups']):raise ValueError('feedback group extent')
        for local,g in enumerate(trajectory['groups']):
            index=start+local;actor=g['before']['actor']
            if linked_success(g,trajectory['endviews'][actor],events=trajectory['final']['runtime']['world']['events']):
                positives.append(index);goal_ids[str(index)]=g['goal']['objective'];verbs[g['execution']['action']['verb']]+=1
            if g['probability_mask'][1] and g['probability'][1]:negatives.append(index)
            pair=trajectory.get('branch',{}).get('pair_id')
            if local==0 and pair and data['return_mask'][index]:
                pairs[pair].append((index,float(data['returns'][index])))
    preferences=[]
    for rows in pairs.values():
        for i,(a,va) in enumerate(rows):
            for b,vb in rows[:i]:
                if abs(va-vb)<1e-6:continue
                xa=data['x'][data['offsets'][a]:data['offsets'][a+1]]
                xb=data['x'][data['offsets'][b]:data['offsets'][b+1]]
                if not np.array_equal(xa,xb):raise ValueError('executed pair has different decision inputs')
                preferences.append([a,b] if va>vb else [b,a])
    if not positives:raise ValueError('no actual linked successful choices')
    return dict(positive=positives,negative=negatives,preferences=preferences,goals=goal_ids,
                positive_verbs=dict(verbs),positive_goals=dict(Counter(goal_ids.values())))


def imitate(logits,valid,chosen,positive,negative):
    logp=torch.log_softmax(logits+(1-valid)*-1e9,dim=-1)
    selected=(chosen*logp).sum(-1)
    success=-(selected*positive).sum()/positive.sum().clamp_min(1)
    p=selected.exp().clamp(max=1-1e-6)
    failure=-(torch.log(1-p)*negative).sum()/negative.sum().clamp_min(1)
    return success+.25*failure


def preference_loss(good,bad):
    z=bad-good;shift=z.detach().clamp_min(0)
    return (shift+torch.log(torch.exp(-shift)+torch.exp(z-shift))).mean()


def loss(model,data,ids,device,selected_feedback,rng):
    original,stats=base.batch_loss(model,data,ids,device)
    x,valid,chosen=base._batch(data,ids,device)
    logits=model(x);pos=base._tensor(np.isin(ids,selected_feedback['positive']).astype(np.float32),device)
    neg=base._tensor(np.isin(ids,selected_feedback['negative']).astype(np.float32),device)
    action=imitate(logits,valid,chosen,pos,neg)
    gx,gv,gc=base._batch(data,ids,device,prefix='goal_',width=32)
    goal=imitate(model.score_goals(gx),gv,gc,pos,torch.zeros_like(neg))
    preference=original*0
    if selected_feedback['preferences']:
        selected=np.asarray(selected_feedback['preferences'])
        selected=selected[rng.choice(len(selected),size=min(8,len(selected)),replace=False)]
        ax,av,ac=base._batch(data,selected[:,0],device)
        bx,bv,bc=base._batch(data,selected[:,1],device)
        preference=preference_loss((model(ax)*ac).sum(-1),(model(bx)*bc).sum(-1))
    total=.25*original+2*action+goal+.5*preference
    return total,dict(original=float(original.detach().cpu()),imitation=float(action.detach().cpu()),
        goal_imitation=float(goal.detach().cpu()),preference=float(preference.detach().cpu()))


def train(dataset_path,output_dir,initial_manifest,*,updates=300,seed=None,device='directml'):
    if type(updates) is not int or updates<1:raise ValueError('positive update count required')
    source_bytes=Path(__file__).read_bytes();recipe_sha=hashlib.sha256(source_bytes).hexdigest()
    data,meta,identity=base.load_dataset(dataset_path)
    selected_feedback=feedback(dataset_path,data,meta)
    output=Path(output_dir).resolve()
    if output.exists():raise FileExistsError(output)
    initial=json.loads(Path(initial_manifest).read_text(encoding='utf-8'))
    seed=initial['seed'] if seed is None else seed;width=initial['hidden_width']
    selected_device,device_name=base.select_device(device);torch.set_num_threads(1)
    model,parent=base.initialize_model(width,seed,initial_manifest);model.to(selected_device).train()
    optimizer=TensorAdamW([p for p in model.parameters() if p.requires_grad],lr=.0005,weight_decay=.0001)
    rng=np.random.default_rng(seed);strata=defaultdict(list)
    for i in selected_feedback['positive']:strata[selected_feedback['goals'][str(i)]].append(i)
    strata=list(strata.values());other=np.flatnonzero(data['return_mask'] | data['probability_mask'][data['offsets'][:-1]+data['selected']].any(-1))
    sources=arch.bindings();history=[];before=model.route_head.weight.detach().cpu().clone()
    with warnings.catch_warnings():
        warnings.filterwarnings('error',message='.*[Ff]all.*');warnings.filterwarnings('error',message='.*not currently supported.*')
        for step in range(updates):
            positive=[rng.choice(strata[rng.integers(len(strata))]) for _ in range(24)]
            ids=np.asarray(positive+list(rng.choice(other,size=min(8,len(other)))))
            optimizer.zero_grad(set_to_none=True);value,stats=loss(model,data,ids,selected_device,selected_feedback,rng)
            if not torch.isfinite(value).item():raise RuntimeError('nonfinite success loss')
            value.backward()
            if any(p.grad is not None and not torch.isfinite(p.grad).all().item() for p in model.parameters()):
                raise RuntimeError('nonfinite success gradient')
            optimizer.step();residency=base.residency(model,optimizer,selected_device)
            history.append(dict(update=step+1,loss=float(value.detach().cpu()),**stats))
            if (step+1)%50==0:print(json.dumps(history[-1]),flush=True)
    probe=torch.from_numpy(data['x'][:64]).to(selected_device)
    with torch.no_grad():gpu=model(probe).cpu().numpy()
    model.cpu().eval()
    with torch.no_grad():cpu=model(probe.cpu()).numpy()
    np.testing.assert_allclose(gpu,cpu,atol=3e-4,rtol=3e-4)
    expected,_=arch.selected_parent()
    if any(not torch.equal(v,expected.state_dict()[k]) for k,v in model.parent.state_dict().items()):raise ValueError('frozen v54 parent changed')
    if arch.bindings()!=sources or Path(__file__).read_bytes()!=source_bytes:raise ValueError('success training source changed')
    _,_,final_identity=base.load_dataset(dataset_path)
    if final_identity!=identity:raise ValueError('success training dataset changed')
    if arch.sha(parent['initial_manifest'])!=parent['initial_manifest_sha256']:raise ValueError('initial model changed')
    output.mkdir(parents=True,exist_ok=False);(output/'training-recipe.py').write_bytes(source_bytes)
    manifest=base.write_checkpoint(model,output,dict(**identity,**parent,seed=seed,updates=updates,
        device=str(selected_device),device_name=device_name,**residency,history=history,
        inference_parity_error=float(np.max(abs(gpu-cpu))),
        parameter_max_change=float((before-model.route_head.weight.detach().cpu()).abs().max()),
        training_mode='actual linked-success imitation plus observed executed-pair preference and masked offline actor/value/outcome loss',
        training_recipe=dict(schema=RECIPE,file='training-recipe.py',sha256=recipe_sha),
        feedback=dict(positive=len(selected_feedback['positive']),negative=len(selected_feedback['negative']),
            preferences=len(selected_feedback['preferences']),positive_verbs=selected_feedback['positive_verbs'],
            positive_goals=selected_feedback['positive_goals']),
        accepted=False,default_replaced=False,provenance=meta['provenance']))
    scorer=arch.Scorer(manifest);np.testing.assert_allclose(scorer.score(data['x'][:64]),cpu,atol=1e-6,rtol=1e-6)
    print(json.dumps(dict(manifest=str(manifest),feedback=json.loads(manifest.read_text(encoding='utf-8'))['feedback'])),flush=True)
    return manifest


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dataset-path',required=True)
    p.add_argument('--output-dir',required=True);p.add_argument('--initial-manifest',required=True)
    p.add_argument('--updates',type=int,default=300);p.add_argument('--seed',type=int,default=None)
    p.add_argument('--device',default='directml');train(**vars(p.parse_args()))
