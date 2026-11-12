"""K-only mixed proposals, bound selection and explicit execution feedback."""
import copy,hashlib,json
import numpy as np
from . import g1_information_policy as legacy
from . import foundation_policy as reference
from prototype.shared_world.continuation import DAY,CAP,TARGET

SCHEMA='unified-candidate-policy/0.1'
MAX_CANDIDATES=24
NEW_VERBS=('post_reading','withdraw_reading','accept_reading','self_study','grant_access','revoke_access',
           'use_access','publish_practice','unpublish_practice','practice_foundation')
EXTRA=('foundation','theory_fraction','practice_fraction','assessment_fraction','chapter_current',
       'learning_available','visible_source_count','procedure_known','tool_free','own_copy_count','own_copy_available',
       'visible_access_count','own_access_count','delegation_known','delegation_value','continuation_receipt_known',
       'continuation_rejected','execution_known','execution_rejected','domain_g1','domain_continuation',
       'candidate_duration','candidate_price','candidate_new_assessment','candidate_wait','candidate_cancel',
       'practice_outcome_known','practice_failed','practice_cancelled')
GOALS=('breakthrough','theory','practice','control','growth','access','resources','recovery')
FEATURES=legacy.FEATURES+EXTRA+tuple('verb_'+v for v in NEW_VERBS)+('goal_known',)+tuple('goal_'+g for g in GOALS)+('candidate_same_goal',)
FEATURE_SHA=hashlib.sha256(json.dumps(FEATURES,separators=(',',':')).encode()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()


def initial_plan():return dict(g1=dict(goal='prepare_G1_and_respond_to_actual_feedback',status='unstarted'),continuation={})


def current_goal(plans):
    if plans.get('active_goal') in GOALS:return plans['active_goal']
    old=plans.get('continuation',{}).get('goal')
    return {'understand_foundation_theory':'theory','understand_own_foundation_copy':'theory',
        'learn_current_realm_operations':'practice','practice_current_chapter':'practice','seek_real_practice_source':'practice',
        'train_current_realm_control':'control','accumulate_current_realm':'growth','restore_actual_mana_for_practice':'recovery',
        'fund_theory_from_owned_assets':'resources','prepare_owned_breakthrough_aid':'breakthrough',
        'rent_owned_copy_with_preconsent':'access','offer_theory_access':'access','open_finite_self_study_facility':'access'}.get(old)


def goal_for(verb,prior=None,stage=None):
    if verb in ('start','start_with_lots','resume'):return 'breakthrough'
    if verb in ('recover','breathe'):return 'recovery'
    if verb=='train_control':return 'control'
    if verb=='practice_foundation':return 'practice'
    if verb in ('self_study','accept_reading','use_access'):return 'theory'
    if verb=='cultivate':return 'growth' if stage in (None,TARGET) else 'breakthrough'
    if verb in NEW_VERBS:return 'access'
    if verb in ('tend','sow','harvest','draw_water','make','sell','accept','accept_set','read_label'):return 'resources'
    return prior


def _binding(view,pref,plans):return digest(dict(schema=SCHEMA,view=view,preferences=pref,plans=plans))


def options(view,pref,plans):
    now=view['at'];me=view['self'];actor=view['actor'];q=view['practice'];c=view['continuation']
    base=copy.deepcopy(plans);base.setdefault('g1',{});base.setdefault('continuation',{})
    base['g1'].setdefault('status','unstarted')
    binding=_binding(view,pref,plans);rows=[];seen=set()
    def add(domain,kind,action,review,status,branch=None):
        if review<=now:raise ValueError('unified non-progressing review')
        key=digest([domain,action,review])
        if key in seen:return
        seen.add(key);p=copy.deepcopy(branch if branch is not None else base)
        p[domain if domain=='g1' else 'continuation']['status']=status
        goal=goal_for(action[0] if action else None,current_goal(plans),me['stage']);p['active_goal']=goal
        row=dict(domain=domain,kind=kind,action=copy.deepcopy(action),review=review,status=status,goal=goal,plan=p,observation_sha256=binding)
        row['id']='proposal.'+digest(row);rows.append(row)
    if not me['alive']:
        add('continuation','terminal',None,now+365*DAY,'inactive');return rows
    action,review,cont=reference.choose(view,pref,base['continuation'])
    proposal=copy.deepcopy(base);proposal['continuation']=cont
    if q['ongoing'] or c['ongoing']:
        job=q['ongoing'] or c['ongoing']
        add('continuation','continue',None,job['due'],'continue_actual_commitment')
        add('continuation','cancel',('cancel',{}),now+1,'cancel_actual_commitment')
        return rows
    stable=me['stage']==TARGET and not view['attempt']
    if stable and reference.previous.busy(view):
        job=view['preparation']['ongoing'] or view['supply']['ongoing'] or view['information']['ongoing']
        add('continuation','continue',None,job['due'] if job else now+DAY,'continue_actual_work')
        add('continuation','cancel',('pause_recovery' if view['preparation']['recovery_active'] else 'cancel',{}),now+1,'interrupt_actual_work')
        return rows
    if action:
        add('continuation','continuation',action,review,cont['status'],proposal)
    if not stable:
        for old in legacy.options(view,pref,base['g1']):
            branch=copy.deepcopy(base);branch['g1']=old['plan']
            add('g1',old['kind'],old['action'],old['review'],old['status'],branch)
    busy=reference.previous.busy(view)
    if not busy and not view['attempt']:
        profiles=[]
        if view['supply']['plants']:profiles.append('grower')
        if view['supply']['recipes']:profiles.append('maker')
        for profile in profiles:
            # Choose a planner from known assets/recipes. This temporary role
            # selects old planning code; it does not change identity or W.
            known=dict(view,supply=dict(view['supply'],role=profile));branch=copy.deepcopy(base)
            branch['g1']=legacy.old.normalized(base['g1'],now)
            a,r,status=legacy.old.procurement.supply_choose(known,pref,branch['g1'],DAY)
            if a:add('g1','advance',a,r,status,branch)
    # Supply roles describe initial assets and skills, not a prohibition on
    # personal cultivation. Unknown body/efficacy remains an execution risk.
    if (not stable and not busy and not view['attempt'] and not view['backlash_present'] and
        me['progress']==10000 and me['chapter_learned'] and me['control']>=40 and
        me['mana']>=(me['mana_capacity']*4+4)//5 and view['rooms']['occupied']<view['rooms']['capacity']):
        entries=legacy.select_inputs(view)
        if entries:
            branch=copy.deepcopy(base);branch['g1']=legacy.old.normalized(base['g1'],now)
            add('g1','risk',('start_with_lots',dict(inputs=entries)),now+1,'voluntary_personal_breakthrough',branch)
    if not busy:
        owned=[b for b in c['copies'] if b['owner']==actor and b['holder']==actor]
        active=[a for a in q['access'] if a['revoked_at'] is None and a['expires']>now]
        for book in owned[:2]:
            if not any(a['copy']==book['id'] for a in active):
                add('continuation','permission',('grant_access',dict(copy=book['id'],price=2,expires=now+360*DAY)),now+1,'offer_repeated_access')
            if not any(o['copy']==book['id'] and o['status']=='open' and o['expires']>now for o in c['offers']):
                add('continuation','permission',('post_reading',dict(copy=book['id'],price=2,expires=now+60*DAY)),now+1,'offer_single_segment')
        for a in [a for a in active if a['owner']==actor][:2]:
            add('continuation','permission',('revoke_access',dict(access=a['id'])),now+1,'withdraw_future_consent')
        for source in [s for s in q['sources'] if s['owner']==actor][:2]:
            verb='unpublish_practice' if source['published'] else 'publish_practice'
            add('continuation','permission',(verb,dict(source=source['id'])),now+1,'change_owned_source_access')
    if stable:
        remaining=c['required_theory_seconds']-c['theory_seconds'];seconds=min(q['available_seconds'],remaining)
        if remaining>0 and seconds>0:
            for book in [b for b in c['copies'] if b['owner']==actor and b['holder']==actor][:2]:
                add('continuation','study',('self_study',dict(copy=book['id'],seconds=seconds)),now+seconds,'study_owned_source')
            for a in [a for a in q['access'] if a['owner']!=actor and a['revoked_at'] is None and a['expires']>now and a['price']<=me['money']][:2]:
                add('continuation','study',('use_access',dict(access=a['id'],seconds=seconds)),now+seconds,'accept_repeated_quote')
            for o in [o for o in c['offers'] if o['owner']!=actor and o['status']=='open' and o['expires']>now and o['price']<=me['money']][:2]:
                add('continuation','study',('accept_reading',dict(offer=o['id'],seconds=seconds)),now+seconds,'accept_single_quote')
        if not remaining:
            sources=[s for s in q['sources'] if s['published']]
            available=q['available_seconds']
            if sources and available>0 and q['tool_occupied']<q['tool_capacity'] and view['preparation']['ordinary_occupied']<view['preparation']['ordinary_capacity']:
                if me['control']<100:
                    add('continuation','control',('train_control',dict(seconds=available)),now+available,'guided_current_control')
                if (q['progress_seconds']<q['required_practice_seconds'] or len(q['evidence'])<3) and me['mana']>=1:
                    for exercise,definition in sorted(q.get('procedure',{}).items()):
                        n=min(available,max(3600,q['required_practice_seconds']-q['progress_seconds']))
                        add('continuation','practice',('practice_foundation',dict(source=sources[0]['id'],exercise=exercise,seconds=n,
                            pulse=definition['pulse'],route=definition['route'],vent=True)),now+n,'practice_acquired_procedure')
            if me['chapter_learned'] and me['control']>=20 and me['progress']<10000:
                add('continuation','growth',('cultivate',dict(seconds=30*DAY)),now+30*DAY,'accumulate_current_realm')
            if me['mana']<me['mana_capacity'] and view['preparation']['ordinary_occupied']<view['preparation']['ordinary_capacity']:
                add('continuation','recover',('breathe',dict(seconds=8*3600)),now+8*3600,'restore_mana_without_learning_credit')
    domain='continuation' if stable else 'g1'
    add(domain,'wait_short',None,(now//DAY+1)*DAY,'wait_for_known_opportunity')
    add(domain,'wait_long',None,now+7*DAY,'wait_and_reconsider')
    if len(rows)>MAX_CANDIDATES:raise ValueError('unified representative candidate capacity')
    return rows


def candidate_facts(view,candidate):
    action=candidate['action'];verb=action[0] if action else 'none';terms=action[1] if action else {}
    price=0
    if verb=='use_access':price=next(a['price'] for a in view['practice']['access'] if a['id']==terms['access'])
    if verb=='accept_reading':price=next(a['price'] for a in view['continuation']['offers'] if a['id']==terms['offer'])
    return dict(verb=verb,price=price,seconds=terms.get('seconds',0),new_assessment=verb=='practice_foundation' and terms['exercise'] not in view['practice']['evidence'])


def encode(view,pref,plans,candidates):
    adapted=[dict(c,plan=c['plan']['g1']) for c in candidates]
    old=legacy.encode(view,pref,plans.get('g1',{}),adapted)
    q=view['practice'];c=view['continuation'];me=view['self'];actor=view['actor'];receipt=plans.get('continuation',{}).get('last_receipt');execution=plans.get('last_execution')
    owned=[b for b in c['copies'] if b['owner']==actor]
    active=[a for a in q['access'] if a['revoked_at'] is None and a['expires']>view['at']]
    common=[me['stage']==TARGET,c['theory_seconds']/c['required_theory_seconds'],q['progress_seconds']/q['required_practice_seconds'],len(q['evidence'])/3,
        me['chapter_learned'] and me['stage']==TARGET,q['available_seconds']/CAP,len(q['sources'])/2,bool(q.get('procedure')),
        (q['tool_capacity']-q['tool_occupied'])/max(1,q['tool_capacity']),len(owned),sum(b['holder']==actor for b in owned),
        len(active)/2,sum(a['owner']==actor for a in active)/2,type(pref.get('standing_access')) is bool,bool(pref.get('standing_access')),
        receipt is not None,receipt is not None and not receipt['accepted'],execution is not None,execution is not None and not execution['accepted']]
    extra=[]
    outcomes=[e for e in view['events'] if e['kind']=='PracticeEnded' and e['actor']==actor]
    outcome=outcomes[-1] if outcomes else None
    for candidate in candidates:
        f=candidate_facts(view,candidate)
        extra.append(common+[candidate['domain']=='g1',candidate['domain']=='continuation',f['seconds']/CAP,f['price']/40,
            f['new_assessment'],candidate['kind'].startswith('wait'),f['verb'] in ('cancel','pause_recovery'),
            outcome is not None,outcome is not None and outcome['measurement']<900,outcome is not None and outcome['outcome']=='cancelled']+[f['verb']==v for v in NEW_VERBS])
    goal=current_goal(plans)
    for i,candidate in enumerate(candidates):extra[i]+=[goal is not None]+[goal==g for g in GOALS]+[goal is not None and candidate['goal']==goal]
    x=np.concatenate([old,np.clip(np.asarray(extra,np.float32),-4,4)],axis=1)
    if x.shape!=(len(candidates),len(FEATURES)) or not np.isfinite(x).all():raise ValueError('unified feature shape/nonfinite')
    return x


def select(view,pref,plans,candidates,proposal_id):
    # Rebuild from the same K, never from W. This also rejects a transport that
    # kept the ID but changed price, deadline, action or a proposed plan.
    canonical=options(view,pref,plans);by_id={c['id']:c for c in canonical}
    if len(candidates)!=len(canonical) or {c['id'] for c in candidates}!=set(by_id):raise ValueError('unified candidate binding')
    if any(digest(c)!=digest(by_id[c['id']]) for c in candidates):raise ValueError('unified changed proposal')
    if proposal_id not in by_id:raise ValueError('unified unknown selection')
    return copy.deepcopy(by_id[proposal_id])


def feedback(selected,receipt):
    if type(receipt.get('accepted')) is not bool or not isinstance(receipt.get('command_id'),str):raise ValueError('unified actual receipt required')
    if selected['action'] is None:raise ValueError('unified wait has no command receipt')
    p=copy.deepcopy(selected['plan']);p[selected['domain']]['last_receipt']=copy.deepcopy(receipt)
    p['last_execution']=dict(proposal=selected['id'],**copy.deepcopy(receipt));return p


def targets(view,pref,plans,candidates):
    from .unified_rubric import targets as rubric
    return rubric(view,pref,plans,candidates)
