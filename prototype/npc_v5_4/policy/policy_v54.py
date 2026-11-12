"""Typed multi-domain decisions; shared personal context, objects and complete terms."""
from collections import defaultdict
from math import log1p
import numpy as np
from .policy_v53 import DecisionSpace as ParentSpace,encode as parent_encode,teacher as parent_teacher
from .mind_v5 import TRAITS,VALUES,digest
from .model_v54 import WIDTH,CONTEXT_WIDTH,ACTION_WIDTH

DOMAINS=('legacy','information','property','service','cooperation','relationship','organization','dispute','agreement','facility','self')
CONTEXT_NAMES=tuple('trait_'+n for n in TRAITS)+tuple('value_'+n for n in VALUES)+(
    'cash','stock','material_gap','busy','theory','practice','control','mana','own_copy','own_source','published_source',
    'source_known','reading_access','reading_offer','learning_left','pending','obligations','overdue','social_memory',
    'frustration','gratitude','learning_interest','growth_interest','active_goals','fulfilled','relationships',
    'known_statements','known_contacts','time_days','supply_capable','service_busy','unpublished_source','theory_gap',
    'practice_gap','cash_pressure','known_negative','known_positive','evidence_conflict','responsibility_pressure',
    'physical_progress','attempt_active','recovery_need','spare','reserved0','reserved1','reserved2','reserved3','reserved4','reserved5','reserved6')
ACTION_NAMES=('legacy',)+tuple('domain_'+d for d in DOMAINS[1:])+(
    'ask','inform','refuse','propose','accept','counter','perform','give','repay','remind','repair','wait','cancel',
    'progress','information','income','cost','time','risk','help','commitment','repeat','honesty','disclosure','privacy',
    'fulfillment','own_need','peer_affinity','known_positive','known_negative','uncertainty','deadline','quantity',
    'duration','relation_repair','claim_verified','requested','prerequisite','exit','availability_delay','already_pending',
    'cash_gap','knowledge_gap','source_gap','terms_revision','self_work_conflict','observed_failure','known_service',
    'contribution','return_due','loss','heat_controlled','recipe_medium')
assert len(CONTEXT_NAMES)==CONTEXT_WIDTH,(len(CONTEXT_NAMES),CONTEXT_WIDTH)
assert len(ACTION_NAMES)==ACTION_WIDTH,(len(ACTION_NAMES),ACTION_WIDTH)
FEATURE_SHA=digest(dict(parent='mind-choice-features/0.5.3',context=CONTEXT_NAMES,action=ACTION_NAMES))


def shared_context(context,mind):
    v=context['observation'];s=mind.state;p=v['practice'];inter=v.get('interactions',{})
    stock=sum(r['quantity'] for r in v['inventory'] if r['item']=='res.medium_g1')
    required=v['routes']['material_count'];theory=v['continuation']['theory_seconds']/max(1,v['continuation']['required_theory_seconds'])
    own=[r for r in p['sources'] if r['owner']==v['actor']]
    obligations=inter.get('obligations',[])
    claims=defaultdict(set)
    for e in s['social_evidence']:claims[(e.get('subject'),e.get('topic'))].add(digest(e.get('value')))
    values={**{'trait_'+k:s['traits'][k]/100 for k in TRAITS},**{'value_'+k:s['values'][k]/100 for k in VALUES},
        'evidence_conflict':min(2,sum(len(v)>1 for v in claims.values())/8),
        'cash':min(3,v['self']['money']/40),'stock':min(3,stock/4),'material_gap':max(0,required-stock)/4,
        'busy':float(v.get('active_work') is not None),'theory':theory,'practice':p['progress_seconds']/max(1,p['required_practice_seconds']),
        'control':v['self']['control']/100,'mana':v['self']['mana']/max(1,v['self']['mana_capacity']),
        'own_copy':float(bool(v['continuation']['copies'])),'own_source':float(bool(own)),
        'published_source':float(any(r['published'] for r in p['sources'])),'source_known':float(bool(p['sources'])),
        'unpublished_source':float(any(not r['published'] for r in own)),
        'reading_access':min(2,len(p['access'])/4),'reading_offer':min(2,len(v['continuation']['offers'])/4),
        'learning_left':p['available_seconds']/28800,'pending':min(2,len(inter.get('proposals',[]))/4),
        'obligations':min(2,len(obligations)/4),'overdue':min(2,sum(r.get('status')=='overdue' for r in obligations)/4),
        'social_memory':min(1,len(s['social_memory'])/64),'frustration':s['emotions']['frustration']/100,
        'gratitude':s['emotions']['gratitude']/100,'learning_interest':s['interests']['learning']/100,'growth_interest':s['interests']['growth']/100,
        'active_goals':min(2,sum(g['status']=='active' for g in s['goals']+s['social_agenda'])/3),
        'fulfilled':min(2,sum(r.get('status') in ('fulfilled','settled') for r in obligations)/4),
        'relationships':min(2,len(s['relations'])/12),'known_statements':min(2,len(s['social_evidence'])/16),
        'known_contacts':min(2,len(v['social']['contacts'])/24),'time_days':min(2,v['at']/86400/360),
        'supply_capable':float(bool(context.get('personal_view',v).get('supply',{}).get('recipes'))),
        'service_busy':float(bool(inter.get('work'))),'theory_gap':1-theory,'practice_gap':1-p['progress_seconds']/max(1,p['required_practice_seconds']),
        'cash_pressure':max(0,10-v['self']['money'])/10,'known_negative':min(2,sum(e.get('value')==0 for e in s['evidence'])/8),
        'known_positive':min(2,sum(isinstance(e.get('value'),int) and e['value']>0 for e in s['evidence'])/8),
        'responsibility_pressure':min(2,sum(r.get('status') in ('due','overdue','active') for r in obligations)/4),
        'physical_progress':v['self']['progress']/10000,'attempt_active':float(v.get('routes',{}).get('attempt') is not None),
        'recovery_need':1-v['self']['mana']/max(1,v['self']['mana_capacity']),'spare':max(0,stock-required)/4}
    return np.asarray([values.get(k,0.) for k in CONTEXT_NAMES],np.float32)


def legacy_options(context,mind):
    from .goals_v53 import OBJECTIVES
    space=ParentSpace(context,mind);rows=[];truncated=0
    for objective in OBJECTIVES:
        for route in space.routes(objective):
            targets=space.targets(objective,route)
            for target in targets:
                terms=space.terms(objective,route,target)
                # Keep parameter diversity per object; larger spaces are explicitly audited.
                if len(terms)>12:
                    indices=np.linspace(0,len(terms)-1,12,dtype=int);truncated+=len(terms)-12;terms=[terms[i] for i in indices]
                for term in terms:
                    row=space.option(objective,route,target,term,'final');row['domain']='legacy';rows.append(row)
    return rows,truncated


def options(context,mind,*,new_interactions=True):
    old,truncated=legacy_options(context,mind)
    new=[]
    if new_interactions:
        from .social_choices_v54 import social_options
        new=social_options(context,mind)
    rows=old+new
    for row in rows:row.setdefault('key',digest((row['objective'],row['action'])))
    contacts=len(context['observation']['social']['contacts'])
    return rows,dict(legacy=len(old),social=len(new),terms_truncated=truncated,objects_truncated=max(0,contacts-12),
        legacy_contact_limit=24,social_contact_limit=12)


def action_features(context,mind,row):
    v=context['observation'];a=row['action'];verb=a['verb'];terms=a['terms'];domain=row.get('domain','legacy')
    x=dict(row.get('effects',{}));x.update(row.get('facts54',{}))
    x.update(legacy=float(domain=='legacy'),**{'domain_'+domain:float(domain!='legacy')},
        wait=float(verb=='wait'),cancel=float(verb=='cancel'),repeat=float(mind.repeated(a,v['at'])))
    # Resolve only the actor's visible contract. A proposal is not a command,
    # and a counteroffer must describe its replacement terms rather than the
    # original fee. Never inspect another actor's inventory or private skills.
    actor=v['actor'];inter=v.get('interactions',{});contract=None
    conditions=terms;kind=None;provider=False
    if verb=='social_propose':
        conditions=terms['terms'];kind=terms['kind'];provider=False
    elif verb in ('social_respond','withdraw_proposal'):
        contract=next((p for p in inter.get('proposals',[]) if p['id']==terms['proposal']),None)
        if contract:
            kind=contract['kind'];conditions=terms.get('terms',contract['terms'])
            provider=actor==contract['roles']['recipient']
    elif 'obligation' in terms:
        contract=next((o for o in inter.get('obligations',[]) if o['id']==terms['obligation']),None)
        if contract:
            kind=contract['kind'];conditions=dict(contract['terms'],**terms)
            provider=actor==contract['creditor']
    quantity=conditions.get('quantity',conditions.get('amount',conditions.get('value',0)))
    x['quantity']=min(1.,log1p(max(0,quantity))/log1p(1000000)) if isinstance(quantity,(int,float)) else 0.
    duration=conditions.get('duration',conditions.get('seconds',0))
    x['duration']=min(1.,log1p(max(0,duration)/86400)/log1p(360))
    recipe=conditions.get('recipe')
    x['heat_controlled']=float(conditions.get('heat')=='controlled')
    x['recipe_medium']=float(recipe=='proc.medium1')
    considers_commitment=verb in ('social_propose','service_work','make') or (verb=='social_respond' and terms['decision'] in ('accept','counter'))
    if kind in ('service','help','permission','resource_use') and considers_commitment:
        fee=conditions.get('fee',conditions.get('price',0))
        x.update(income=fee/40 if provider else 0.,cost=0. if provider else fee/40)
    if recipe and (verb=='make' or provider) and considers_commitment:
        from .social_choices_v54 import recipes
        known=context.get('personal_view',v).get('supply',{}).get('recipes',[])
        rule=recipes().get(recipe) if recipe in known else None
        x['known_service']=float(rule is not None)
        if rule:
            stock=defaultdict(float)
            for lot in v['inventory']:stock[lot['item']]+=lot['quantity']
            coverage=min((min(1.,stock[r['resource_ref']]/r['quantity']) for r in rule['inputs']),default=1.)
            x.update(prerequisite=coverage,own_need=1.-coverage)
        else:x.update(prerequisite=0.,own_need=1.)
    peer=row.get('contact',terms.get('to'))
    if peer:
        relation=mind.state['relations'].get(peer,{})
        x['peer_affinity']=relation.get('affinity',0)/100
        evidence=relation.get('evidence',[])
        x.setdefault('known_negative',min(1,sum(e.get('kind')=='observed_service_failure' for e in evidence)/4))
        x.setdefault('known_positive',min(1,sum(e.get('kind') in ('SocialWorkCompleted','SocialRepaid','SocialTransfer') for e in evidence)/4))
    previous=mind.state['retry_index'].get(mind.semantic(a))
    if previous and previous.get('accepted') is False:
        x['observed_failure']=1.
        x['self_work_conflict']=float('busy' in (previous.get('reason') or ''))
        x['availability_delay']=float(any(k in (previous.get('reason') or '') for k in ('busy','unavailable')))
    return np.asarray([x.get(k,0.) for k in ACTION_NAMES],np.float32)


def encode(context,mind,rows):
    x=np.zeros((len(rows),WIDTH),np.float32);indices=[i for i,r in enumerate(rows) if r.get('domain','legacy')=='legacy']
    if indices:x[indices,:280]=parent_encode(context,mind,[rows[i] for i in indices])
    x[:,280:344]=shared_context(context,mind)
    for i,row in enumerate(rows):x[i,344:]=action_features(context,mind,row)
    return x


def bootstrap_scores(x):
    """K-only bootstrap preferences, explicitly not the final learning objective."""
    x=np.asarray(x,np.float32);flat=x.reshape(-1,WIDTH);c={k:flat[:,280+i] for i,k in enumerate(CONTEXT_NAMES)}
    a={k:flat[:,344+i] for i,k in enumerate(ACTION_NAMES)}
    score=parent_teacher(flat[:,:280])*a['legacy']
    fresh=1-a['legacy'];wealth=c['value_wealth'];learning=c['learning_interest'];integrity=c['value_integrity']
    value=(1+2*wealth)*(a['income']-a['cost'])+(1+learning+c['value_cultivation'])*a['progress']
    value+=(.2+c['trait_sociability']+c['value_reciprocity'])*a['help']
    value+=(.3+2*integrity)*a['fulfillment']+(c['trait_caution']+c['trait_suspicion']+.2)*a['information']
    value-= (1+c['trait_caution']+c['value_survival'])*a['risk']+(1.5-c['trait_patience'])*a['time']
    value-=c['value_autonomy']*a['commitment']+(.3+c['value_integrity'])*a['honesty']
    value+=c['value_affiliation']*a['relation_repair']-.6*a['uncertainty']-1.5*a['own_need']
    score+=fresh*value
    score-=4*a['repeat']+2*a['already_pending']
    return score.reshape(x.shape[:-1]).astype(np.float32)


class Teacher:
    source='BOOTSTRAP_PREFERENCE_V54'
    def score(self,x):return bootstrap_scores(x)


def choose(context,mind,scorer,*,collect=None,new_interactions=True):
    rows,audit=options(context,mind,new_interactions=new_interactions);x=encode(context,mind,rows)
    scores=np.asarray(scorer.score(x),np.float32)
    if scores.shape!=(len(rows),) or not np.isfinite(scores).all():raise ValueError('mind54 score')
    i=int(np.argmax(scores));selected=rows[i]
    groups=defaultdict(list)
    for j,r in enumerate(rows):groups[(r['objective'],r['route'],r.get('target','self'))].append(j)
    # Each branch score is the best fully specified continuation, not a teacher-picked route.
    trace=[dict(stage='complete_branches',options=[dict(objective=k[0],route=k[1],target=k[2],
        score=float(max(scores[j] for j in ids)),terms=len(ids)) for k,ids in groups.items()],audit=audit),
        dict(stage='final',selected=i,scores=scores.tolist(),options=rows)]
    if collect:collect(context,mind,rows,x,scores,i)
    return selected,trace
