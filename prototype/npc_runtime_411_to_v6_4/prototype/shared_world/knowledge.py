"""Local observation only. W debug data must not cross policy_input()."""
import copy
from collections import defaultdict
from bisect import bisect_right

_SCALAR_TYPES={str,int,bool,float,type(None)}


def _owned_record(record):
    """Own the row; immutable JSON scalars need no recursive copy machinery."""
    return {k:(v if type(v) in _SCALAR_TYPES else copy.deepcopy(v)) for k,v in record.items()}


class ObservationIndex:
    """Per-tick execution-side index. Only observe() projects personal data."""
    def __init__(self,state):
        self.events=defaultdict(list);self.sequences=defaultdict(list)
        self.offers={o['id']:o for o in state['offers']};self.owned=defaultdict(list)
        self.active=[];self.jobs=defaultdict(list);self.agreements=defaultdict(list)
        for e in state['events']:
            for actor in {e['actor'],e['other']}:
                if actor>=0:self.events[actor].append(e);self.sequences[actor].append(e['sequence'])
        self.last_event=state['events'][-1]['sequence'] if state['events'] else 0
        for o in state['offers']:
            self.owned[o['maker']].append(o)
            if o['status'] in ('open','running'):self.active.append(o)
            if o['status']=='running':
                for actor in {o['maker'],o['taker']}:self.agreements[actor].append(o)
        for j in state['jobs']:
            self.jobs[j['actor']].append(j)
            if j['kind']=='learn' and j['owner']!=j['actor']:self.jobs[j['owner']].append(j)
    def events_after(self,actor,sequence):
        return self.events[actor][bisect_right(self.sequences[actor],sequence):]
    def notices(self,actor):
        values={o['id']:o for o in self.active}
        values.update({o['id']:o for o in self.owned[actor]})
        return [values[k] for k in sorted(values)]


def observe(state, actor, previous=None,*,index=None,compact=False,read_notices=True,reference_copies=False):
    previous = previous or {}
    if previous and previous.get('actor')!=actor:
        raise ValueError('previous knowledge belongs to another actor')
    old_seq = previous.get('last_event', 0)
    feedback = [copy.deepcopy(e) for e in (index.events_after(actor,old_seq) if index else state['events'])
                if e['sequence'] > old_seq and actor in (e['actor'], e['other'])]
    event_memory=(copy.deepcopy(previous.get('event_memory',{})) if reference_copies else
                  {k:_owned_record(e) if isinstance(e,dict) else copy.deepcopy(e)
                   for k,e in previous.get('event_memory',{}).items()})
    clone_record=copy.deepcopy if reference_copies else _owned_record
    event_memory.update({str(e['sequence']):clone_record(e) for e in feedback})
    offers = []
    visible=index.notices(actor) if compact and index else state['offers']
    for o in visible:
        # All actors in this limited prototype are physically at the same noticeboard.
        # These whitelisted native fields are strings/integers. Keep a generic
        # nested fallback so future valid extensions still own mutable values.
        offers.append({k: (copy.deepcopy(o[k]) if reference_copies or type(o[k]) not in _SCALAR_TYPES else o[k]) for k in
                       ('id', 'maker', 'kind', 'item', 'quantity', 'price', 'status', 'expires')})
        offers[-1]['declined_by_me'] = actor in o['declined']
    ongoing = []
    for j in (index.jobs[actor] if index else state['jobs']):
        if j['actor'] != actor and not (j['kind'] == 'learn' and j['owner'] == actor):
            continue
        known = {k: j[k] for k in ('kind', 'actor', 'owner', 'reference', 'due')}
        if j['kind'] == 'learn':
            known['role'] = 'pupil' if j['actor'] == actor else 'teacher'
            known['cancel_effect'] = ('lesson incomplete; paid tuition not refunded' if known['role'] == 'pupil' else
                                      'agreed pupil loses lesson; you retain paid tuition; pupil observes your cancellation')
        elif j['kind'] == 'process':
            known['cancel_effect'] = 'committed materials become waste; no product; unearned commission refunded'
        elif j['kind'] == 'cultivate':
            known['cancel_effect'] = 'retains actual progress; releases cultivation seat'
        else:
            known['cancel_effect'] = 'no future output; reserved recovery material returns to cache'
        ongoing.append(known)
    agreements = [{k: o[k] for k in ('id','kind','maker','taker','price','status','expires')}
                  for o in (index.agreements[actor] if index else state['offers']) if actor in (o['maker'], o['taker']) and o['status'] == 'running']
    experiences = copy.deepcopy(previous.get('experiences', {}))
    for e in feedback:
        other = e['other'] if e['actor'] == actor else e['actor']
        if other < 0 or other == actor:
            continue
        kind = e['kind']
        if kind == 'Cancelled':
            kind = 'CancelledByMe' if e['actor'] == actor else 'CancelledByPartner'
        record = experiences.setdefault(str(other), {})
        record[kind] = record.get(kind, 0) + 1
    closed=clone_record(previous.get('known_closed_offers',{}))
    if compact and index and read_notices:
        for o in previous.get('offers',()):
            current=index.offers.get(o['id'])
            if o['status']=='open' and current and current['status']!='open':closed[str(o['id'])]=state['now']
    if not read_notices and previous:
        offers=[clone_record(o) for o in previous['offers'] if o['maker']!=actor]+[o for o in offers if o['maker']==actor]
    result={
        'schema': 'personal-view/0.2', 'actor': actor, 'at': state['now'],
        'version': previous.get('version', 0) + 1,
        'self': {k:copy.deepcopy(state['actors'][actor][k]) for k in
                 ('id','entity_id','money','inventory','knows_ink','busy','alive','progress')},
        'stock': copy.deepcopy(state['stock']), 'offers': offers,
        'seats': copy.deepcopy(state['seats']),
        'workstation_busy': state['workstation_busy'], 'feedback': feedback,
        'ongoing': ongoing, 'agreements': agreements, 'experiences': experiences,
        'last_event': index.last_event if index else max((e['sequence'] for e in state['events']), default=0),
        'attempt_feedback':copy.deepcopy(previous.get('attempt_feedback',[])),
        'event_memory':event_memory,
        'known_closed_offers':closed,
        'known_declined_offers':clone_record(previous.get('known_declined_offers',{})),
        'evidence': {'self': 'direct', 'stock': 'local_inspection',
                     'offers': 'public_notice', 'others_private': 'unknown'},
        'observed_at': {'self': state['now'], 'stock': state['now'], 'offers': state['now']},
    }
    if not read_notices and previous:
        result['stock']=list(previous['stock'])
        result['evidence']['offers']='previous_public_notice'
        for k in ('offers','stock'):result['observed_at'][k]=previous['observed_at'][k]
    if 'receipt_feedback' in previous:result['receipt_feedback']=copy.deepcopy(previous['receipt_feedback'])
    return result


def policy_input(view, options, preferences, goal):
    """Bounded decision encoding; private state of other people is absent, not zero."""
    return {
        'schema': 'strategy-choice/0.1', 'at': view['at'], 'K_version': view['version'],
        'self': copy.deepcopy(view['self']), 'preferences': dict(preferences),
        'goal': copy.deepcopy(goal), 'evidence': dict(view['evidence']),
        'observed_at': dict(view['observed_at']),
        'ongoing': copy.deepcopy(view.get('ongoing')), 'agreements': copy.deepcopy(view.get('agreements')),
        'experiences': copy.deepcopy(view.get('experiences')),
        'local_stock': list(view['stock']), 'seats': dict(view['seats']),
        'workstation_busy': view['workstation_busy'],
        'feedback': copy.deepcopy(view['feedback'][-4:]),
        'candidates': copy.deepcopy(options),
    }
