"""Causal personal receipt evidence and a versioned, NOT deployed feature extension."""
import copy
from dataclasses import dataclass,replace
import hashlib
import json
import math

import numpy as np

from prototype.shared_world import receipt_feedback as receipts
from .contracts import DecisionRequest
from .encoding import SPEC,encode_requests
from .teacher import annotate

PROFILES=('legacy-v1','receipt-v1')
CONTEXT_SCHEMA='npc-receipt-context/0.1'
HORIZON=12*3600
REASONS=('offer_closed','teacher_busy','actor_busy','workstation_full','environment_full',
         'seller_stock_changed','insufficient_money','missing_inputs','no_stock','other')
EXTENSION_NAMES=('feedback.coverage_known','feedback.recent_window_complete','feedback.any_recent',
                 'feedback.latest_age','feedback.latest_known_age','feedback.recent_count',
                 *(f'feedback.reason.{r}' for r in REASONS),
                 'candidate.failure.same_target','candidate.failure.same_partner',
                 'candidate.failure.same_verb','candidate.failure.process_route','candidate.failure.cultivation_route')
FEATURE_SPEC=dict(schema='npc-policy-features/0.2-feedback-prepared',base_sha256=SPEC['sha256'],
    extension_names=EXTENSION_NAMES,feature_count=len(SPEC['names'])+len(EXTENSION_NAMES),
    horizon_seconds=HORIZON,ids='binding/equality only; not numeric features',deployed=False)
FEATURE_SPEC['sha256']=hashlib.sha256(json.dumps(FEATURE_SPEC,sort_keys=True).encode()).hexdigest()


def world_identity(configuration):
    # Older evidence used a lineage alias, scoped by its original run artifact.
    # Fresh collectors persist an independent world id; never rekey old receipts.
    value=configuration.get('feedback_world_id',configuration.get('root_history',configuration['group']))
    if configuration.get('feedback_world_id_origin') not in (None,'world_group','explicit_world_id','legacy_lineage_alias'):
        raise ValueError('feedback world identity origin')
    receipts.text(value)
    return value


def capture(view,world_id,execution_cutoff):
    receipts.integer(execution_cutoff);receipts.text(world_id)
    return dict(schema=CONTEXT_SCHEMA,actor_id=view['actor'],k_version=view['version'],at=view['at'],
                world_id=world_id,execution_cutoff=execution_cutoff,ledger=copy.deepcopy(view.get('receipt_feedback')))


def validate_context(context,request):
    if not isinstance(request,DecisionRequest):raise ValueError('feedback requires scoped request')
    if (not isinstance(context,dict) or set(context)!= {'schema','actor_id','k_version','at','world_id','execution_cutoff','ledger'} or
        context['schema']!=CONTEXT_SCHEMA or
        (context['actor_id'],context['k_version'],context['at'])!=(request.actor_id,request.k_version,request.at)):
        raise ValueError('feedback context request binding')
    receipts.integer(context['execution_cutoff']);receipts.text(context['world_id'])
    for key in ('actor_id','at'):receipts.integer(context[key])
    receipts.integer(context['k_version'],1)
    ledger=context['ledger']
    if ledger is not None:
        receipts.validate(ledger,request.actor_id,context['world_id'],request.at)
        # A synchronous receipt arrives AFTER the K version used to attempt it.
        # Same-second receipts cannot be attached to that earlier snapshot.
        if any(r['received_after_k_version']>=request.k_version for r in ledger['records']):
            raise ValueError('feedback after request version cutoff')
    return ledger


def recent_records(request,context):
    ledger=validate_context(context,request)
    return [] if ledger is None else [r for r in ledger['records'] if request.at-r['known_at']<HORIZON]


def extension_rows(request,context):
    ledger=validate_context(context,request);recent=recent_records(request,context)
    latest=recent[-1] if recent else None
    common=[float(ledger is not None),float(ledger is not None and ledger['covered_since']<=request.at-HORIZON and
        (ledger['pruned_through_at'] is None or ledger['pruned_through_at']<=request.at-HORIZON)),float(bool(recent)),
        (request.at-latest['at'])/HORIZON if latest else 0.,
        (request.at-latest['known_at'])/HORIZON if latest else 0.,len(recent)/receipts.LIMIT]
    reason=(latest['reason'] if latest['reason'] in REASONS else 'other') if latest else None
    common += [float(reason==r) for r in REASONS]
    rows=[]
    for candidate in request.candidates:
        terms=candidate.terms or {};targets={s['target'] for s in candidate.steps if 'target' in s}
        verbs={s['verb'] for s in candidate.steps}
        rows.append(common+[
            float(any(r['target'] is not None and r['target'] in targets for r in recent)),
            float(any(r['partner'] is not None and r['partner']==terms.get('maker') for r in recent)),
            float(any(r['verb'] in verbs for r in recent)),
            float('process' in verbs and any(r['reason']=='workstation_full' for r in recent)),
            float('cultivate' in verbs and any(r['reason']=='environment_full' for r in recent))])
    return np.asarray(rows,dtype=np.float32)


@dataclass(frozen=True)
class PreparedBatch:
    features:np.ndarray
    offsets:np.ndarray
    mask:np.ndarray
    bindings:tuple
    feature_spec:dict


def encode_prepared(requests,contexts,manifest):
    if len(requests)!=len(contexts):raise ValueError('feedback batch binding')
    base=encode_requests(requests,manifest)
    extensions=[extension_rows(r,c) for r,c in zip(requests,contexts)]
    extension=np.concatenate(extensions) if extensions else np.empty((0,len(EXTENSION_NAMES)),np.float32)
    return PreparedBatch(np.concatenate([base.features,extension],axis=1),base.offsets,base.mask,base.bindings,copy.deepcopy(FEATURE_SPEC))


def propose(request,context):
    ledger=validate_context(context,request)
    # New proposal relies on precise receipts for rejection timing/objects.
    # Generic refusal is not bad character; cancellation memories remain intact.
    scoped=replace(request,memories=tuple(m for m in request.memories if m['kind']!='Rejected')) if ledger is not None else request
    base=annotate(scoped,rubric='npc-policy-rubric/0.2' if ledger is not None else None)
    values=list(base.utilities);recent=recent_records(request,context)
    patience=request.preferences.get('patience',0)/100
    for i,candidate in enumerate(request.candidates):
        verbs={s['verb'] for s in candidate.steps};terms=candidate.terms or {}
        penalties=[];wait_bonus=0.
        for row in recent:
            freshness=max(0.,1-(request.at-row['known_at'])/HORIZON);reason=row['reason']
            same_target=row['target'] is not None and any(s.get('target')==row['target'] for s in candidate.steps)
            same_partner=row['partner'] is not None and row['partner']==terms.get('maker')
            penalty=0.
            if reason=='offer_closed' and same_target:penalty=1.
            if reason=='teacher_busy' and same_partner and candidate.strategy=='seek_teaching':penalty=.6
            if reason=='workstation_full' and 'process' in verbs:penalty=.8+.4*patience
            if reason=='environment_full' and 'cultivate' in verbs:penalty=.45+.2*patience
            penalties.append(freshness*penalty)
            if reason in ('workstation_full','environment_full','teacher_busy') and candidate.strategy=='wait':
                hours=sum(s.get('quantity',0) for s in candidate.steps if s['verb']=='wait')/3600
                wait_bonus=max(wait_bonus,freshness*patience*.24*min(hours,3)/3)
        values[i]-=max(penalties,default=0.);values[i]+=wait_bonus
    top=max(values);weights=[math.exp((v-top)/.35) for v in values];total=sum(weights)
    return dict(probabilities=[v/total for v in weights],utilities=values,
        acceptable=[i for i,v in enumerate(values) if v>=top-.4],
        source='heuristic_k_only_unreviewed',rubric='npc-policy-rubric/0.4-feedback',review='automatic_proposal')


def audit_context(context,request,attempts,world_id,coverage_start,trace_count):
    ledger=validate_context(context,request)
    if context['world_id']!=world_id or context['execution_cutoff']>trace_count or ledger is None:
        raise ValueError('feedback source context')
    expected=receipts.create(request.actor_id,world_id,coverage_start)
    for index,trace,partner in attempts:
        # Receipt delivery is synchronous. Every failed attempt from an older
        # personal observation is already known, regardless of a supplied cut.
        if trace['K_version']<request.k_version:
            if index>=context['execution_cutoff'] or trace['at']>request.at:
                raise ValueError('feedback cutoff omits known personal receipt')
            receipts.receive(expected,trace['actor'],trace['command_id'],trace['at'],trace['K_version'],
                             trace['step'],trace['receipt'],partner=partner)
        elif index<context['execution_cutoff']:
            raise ValueError('feedback cutoff includes later personal receipt')
    if expected!=ledger:raise ValueError('feedback source receipt/cutoff binding')
    return True
