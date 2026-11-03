"""Auditable candidate retrieval context, outside the neural request/tensor."""
import copy

from .candidates import build_candidates,PROFILES,TERMS
from .contracts import DecisionRequest
from .encoding import project_request

SELF=('id','entity_id','money','inventory','knows_ink','busy','alive','progress')
VIEW=('schema','actor','at','version','self','stock','offers','seats','workstation_busy',
      'experiences','known_closed_offers','known_declined_offers','observed_at')


def candidate_context(view,profile):
    if profile not in PROFILES:raise ValueError('candidate profile')
    if len(view['offers'])>4096:raise ValueError('candidate context quote budget')
    data={k:copy.deepcopy(view[k]) for k in VIEW if k not in ('self','offers')}
    data['self']={k:copy.deepcopy(view['self'][k]) for k in SELF}
    data['offers']=[{k:copy.deepcopy(o[k]) for k in TERMS} for o in view['offers']]
    return {'schema':'npc-candidate-context/0.1','profile':profile,'view':data}


def validate_context(context,request,profile):
    if (not isinstance(context,dict) or set(context)!= {'schema','profile','view'} or
        context['schema']!='npc-candidate-context/0.1' or context['profile']!=profile or
        profile not in PROFILES):raise ValueError('candidate context schema/profile')
    view=context['view'];req=DecisionRequest.from_dict(request)
    if (set(view)!=set(VIEW) or set(view['self'])!=set(SELF) or
        (view['actor'],view['version'],view['at'])!=(req.actor_id,req.k_version,req.at)):
        raise ValueError('candidate context personal binding')
    expected=build_candidates(view,profile=profile)
    if [c.to_dict() for c in expected]!=[c.to_dict() for c in req.candidates]:
        raise ValueError('candidate context candidates')
    projected=project_request(view,dict(req.preferences),req.request_id,expected)
    if dict(projected.view)!=dict(req.view) or projected.notices_observed_at!=req.notices_observed_at:
        raise ValueError('candidate context facts')
    old_experience=[dict(m) for m in req.memories if m['event_ref'].startswith('experience:')]
    if [dict(m) for m in projected.memories]!=old_experience:
        raise ValueError('candidate context experience')
    return len(expected)
