"""Explicit deployed layouts. Old models never silently consume extra channels."""
import copy
from dataclasses import replace
import hashlib
import json

from .contracts import FEATURE_SCHEMA
from .encoding import SPEC,EncodedBatch,encode_requests
from . import feedback

FEEDBACK_SCHEMA='npc-policy-features/0.2'
_feedback_spec={k:copy.deepcopy(v) for k,v in feedback.FEATURE_SPEC.items() if k!='sha256'}
_feedback_spec.update(schema=FEEDBACK_SCHEMA,deployed=True,feedback_context_schema=feedback.CONTEXT_SCHEMA)
_feedback_spec['sha256']=hashlib.sha256(json.dumps(_feedback_spec,sort_keys=True).encode()).hexdigest()


def spec_for(schema):
    if schema==FEATURE_SCHEMA:return copy.deepcopy(SPEC)
    if schema==FEEDBACK_SCHEMA:return copy.deepcopy(_feedback_spec)
    raise ValueError('unregistered feature layout')


def feedback_manifest(base):return replace(base,feature_schema=FEEDBACK_SCHEMA,feature_count=529)


def encode(requests,manifest,contexts=None):
    if manifest.feature_schema==FEATURE_SCHEMA:
        if contexts is not None:raise ValueError('legacy model does not consume feedback contexts')
        return encode_requests(requests,manifest)
    if manifest.feature_schema!=FEEDBACK_SCHEMA or manifest.feature_count!=529:raise ValueError('feature layout mismatch')
    if contexts is None:raise ValueError('529 feature layout requires bound personal feedback contexts')
    base=replace(manifest,feature_schema=FEATURE_SCHEMA,feature_count=len(SPEC['names']))
    prepared=feedback.encode_prepared(requests,contexts,base)
    return EncodedBatch(prepared.features,prepared.offsets,prepared.mask,prepared.bindings)


def context_digest(context):
    return hashlib.sha256(json.dumps(context,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
