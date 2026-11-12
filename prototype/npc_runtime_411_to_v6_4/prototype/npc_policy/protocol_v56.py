"""Typed parameter domains for the existing world command protocol."""
from copy import deepcopy
from functools import lru_cache

from .brain_features_v56 import DAY, evidence_by_peer, relevant_peers
from .social_choices_v54 import recipes
from prototype.shared_world.social_v54 import MAX_DURATION
from prototype.shared_world.social_v55 import TEACH_SECONDS

LEASES = (DAY, 2*DAY, 7*DAY)


@lru_cache(maxsize=1)
def controlled_preparation():
    from prototype.shared_world.supply_rules import SupplyRules
    return SupplyRules().flame['preparation_s']


def material_slots(stock, excluded=()):
    rows = stock if isinstance(stock, list) else []
    return {
        item: tuple(sorted(r['id'] for r in rows if isinstance(r, dict) and r.get('item') == item
                           and isinstance(r.get('id'), str) and r['id'] not in excluded
                           and r.get('quantity', 0) >= amount))[:8]
        for item, amount in (('res.rice', 2), ('res.clean_water', 1))
    }


def domains(view, state=None, preferred=()):
    actor = view['actor']
    society = view.get('society', {})
    public = view.get('interactions', {})
    now = view['at']
    peers = relevant_peers(view, state or {'relations': {}}, evidence_by_peer(view), limit=24, preferred=preferred)
    evidence = {(r['subject'], r['topic']): r['value'] for r in public.get('evidence', [])
                if r['to'] == actor and now-r['at'] <= 2*DAY}
    own = set(society.get('skills', []))
    own_slots = material_slots(view['inventory'])
    own_lots = {r['id'] for r in view['inventory']}
    for peer in peers:
        report = evidence.get((peer, 'skills'), {})
        known = set(report.get('recipes', ())) if isinstance(report, dict) else set()
        for recipe, seconds in TEACH_SECONDS.items():
            for teacher in (actor, peer):
                if teacher == actor and (recipe not in own or recipe in known):
                    continue
                if teacher == peer and (recipe not in known or recipe in own):
                    continue
                yield dict(peer=peer, kind='teaching', actor=actor, fixed=dict(teacher=teacher, recipe=recipe),
                           axes=dict(seconds=tuple(sorted({seconds, seconds*2, seconds*4, 28800})),
                                     fee=(0, 2, 8, 16, 32), ttl=LEASES))
            if recipe in known:
                duration = int(recipes()[recipe]['work_hours'] * 3600)
                yield dict(peer=peer, kind='service', actor=actor, fixed=dict(recipe=recipe),
                           axes=dict(heat=('stove', 'controlled'), fee=(0, 2, 8, 16, 32),
                                     duration=(DAY, 7*DAY, 30*DAY), ttl=LEASES), base_duration=duration)
        their_slots = material_slots(evidence.get((peer, 'inventory'), []), own_lots)
        if all(own_slots.values()) and all(their_slots.values()):
            yield dict(peer=peer, kind='cooperation', actor=actor, fixed=dict(recipe='compost', seconds=600),
                       axes=dict(own_rice=own_slots['res.rice'], own_water=own_slots['res.clean_water'],
                                 peer_rice=their_slots['res.rice'], peer_water=their_slots['res.clean_water'],
                                 initiator_units=(1, 2, 3), ttl=LEASES))
        for kind in ('borrow', 'loan'):
            yield dict(peer=peer, kind=kind, actor=actor, fixed={},
                       axes=dict(amount=(2, 8, 16, 32), duration=(DAY, 7*DAY, 30*DAY), ttl=LEASES))
    for p in society.get('proposals', []):
        if p['to'] != actor or p['status'] != 'open' or p['expires'] <= now:
            continue
        t = p['terms']
        if p['kind'] == 'teaching':
            minimum = TEACH_SECONDS[t['recipe']]
            axes = dict(seconds=tuple(sorted({minimum, minimum*2, t['seconds'], 28800})),
                        fee=tuple(sorted({0, 2, 8, 16, 32, t['fee'], min(10000, t['fee']+2)})))
        else:
            axes = dict(initiator_units=(1, 2, 3))
        yield dict(peer=p['author'], actor=actor, kind=p['kind'], counter=p['id'], version=p['version'],
                   fixed=t, axes=axes)


def axis_values(spec, key, chosen):
    values = spec['axes'][key]
    if key == 'duration' and spec['kind'] == 'service':
        # The game rule is the same one used by SocialWorld._terms.
        seconds = spec['base_duration']
        if chosen['heat'] == 'controlled':
            seconds += controlled_preparation()
        values = tuple(sorted({max(seconds, n) for n in values if max(seconds, n) <= MAX_DURATION}))
    if spec.get('counter') and key == next(reversed(spec['axes'])):
        original = spec['fixed']
        if all(original.get(k) == v for k, v in chosen.items()):
            values = tuple(v for v in values if v != original[key])
    if key in ('own_rice', 'own_water', 'peer_rice', 'peer_water'):
        values = tuple(v for v in values if v not in chosen.values())
    return values


def compose(spec, selected):
    if set(selected) != set(spec['axes']):
        raise ValueError('incomplete parameterized command')
    prefix = {}
    for key in spec['axes']:
        if selected[key] not in axis_values(spec, key, prefix):
            raise ValueError('term outside known command domain: '+key)
        prefix[key] = selected[key]
    terms = dict(deepcopy(spec['fixed']), **prefix)
    if spec.get('counter'):
        return dict(verb='society_respond', terms=dict(proposal=spec['counter'], version=spec['version'],
                                                       decision='counter', terms=terms))
    ttl = terms.pop('ttl')
    if spec['kind'] == 'cooperation':
        terms['materials'] = {
            role: [dict(lot=terms.pop(source+'_rice'), quantity=2), dict(lot=terms.pop(source+'_water'), quantity=1)]
            for role, source in (('initiator', 'own'), ('recipient', 'peer'))
        }
    verb = 'society_propose' if spec['kind'] in ('teaching', 'cooperation') else 'social_propose'
    return dict(verb=verb, terms=dict(to=spec['peer'], kind=spec['kind'], terms=terms, ttl=ttl))
