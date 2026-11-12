"""Decision assessments for v6.4 reservation and relationship commitments."""
from prototype.shared_world.cultivation_world_v57 import SCROLL
from .deliberation_v62 import _plan
from .mind_v5 import digest


def slot_paths(view):
    if view.get('active_work'):
        return
    location, now = view.get('society', {}).get('location'), view['at']
    route = {'fields': ('valley', 600), 'valley': ('guild', 300)}.get(location)
    for slot in view.get('facility_reservations', ()):
        if slot['facility'] != SCROLL or slot['status'] != 'reserved':
            continue
        latest_study = slot['end'] - 600
        if route and slot['start']-route[1] <= now <= latest_study-route[1]:
            step, _ = route
            if any(o.get('kind') == 'travel' and o.get('place') == step
                   for o in view['society'].get('opportunities', ())):
                action = dict(verb='travel', terms=dict(place=step))
                yield dict(action=action, target=SCROLL, objective='learning.skill', route='travel',
                           domain='facility', evidence_refs=[slot['id']], key=digest(action))
        if location == 'guild' and now < slot['start'] <= now+600:
            action = dict(verb='wait', terms=dict(seconds=slot['start']-now))
            yield dict(action=action, target=SCROLL, objective='learning.skill', route='wait',
                       domain='facility', evidence_refs=[slot['id']], key=digest(action))


def relationship_input(view, mind, row):
    action = row['action']
    if action['verb'] != 'relationship_reply':
        return None
    layer = view.get('relationships_v64', {})
    terms = action['terms']
    request = next((r for r in layer.get('requests', ()) if r['id'] == terms['request']), None)
    if request is None:
        return None
    relation = layer.get('peers', {}).get(request['author'], {})
    return [(mind.state['traits']['caution']-50)/50, max(-1., min(1., relation.get('trust', 0)/5)),
            float(request['kind'] == 'friendship'), float(request['kind'] == 'support'),
            float(request['kind'] == 'apology')]


def assess(view, mind, row):
    action = row['action']
    verb, terms = action['verb'], action['terms']
    now = view['at']
    refs = row.get('evidence_refs', [])
    slots = view.get('facility_reservations', ())
    if verb in ('travel', 'wait') and row.get('domain') == 'facility':
        slot = next((r for r in slots if r['id'] in refs and r['status'] == 'reserved'), None)
        if slot:
            duration = 300 if verb == 'travel' else terms['seconds']
            return _plan(row, 'facility', start=now, finish=now+duration, deadline=slot['end']-600,
                         deadline_kind='facility_latest_start', first_at=now, evidence=[slot['id']])
    if verb == 'relationship_reply':
        return _plan(row, 'relationship', start=now, first_at=now, evidence=refs)
    if verb == 'relationship_invite' and terms['kind'] == 'friendship':
        layer = view.get('relationships_v64', {})
        peer = terms['to']
        relation = layer.get('peers', {}).get(peer, {})
        past = any(peer in (record['author'], record['to']) and record['kind'] == 'friendship'
                   for record in layer.get('requests', ()))
        if relation.get('trust', 0) > 0 and not past:
            return _plan(row, 'relationship', start=now, first_at=now, evidence=refs)
    if verb in ('facility_reserve', 'facility_enqueue') and terms['facility'] == SCROLL:
        if SCROLL not in view.get('cultivation', {}).get('knowledge', ()):
            failures = [e for e in mind.state.get('episodes', ()) if e.get('accepted') is False
                        and e['action']['terms'].get('facility') == SCROLL and 0 <= now-e['at'] < 900]
            conflict = any(e['action']['verb'] == 'facility_reserve'
                           and e.get('reason') == 'facility_capacity_or_time_conflict' for e in failures)
            if verb == 'facility_enqueue' and not conflict:
                return None
            failed = any(e['action'] == action for e in failures)
            return _plan(row, 'facility', start=now, first_at=now, evidence=refs,
                         blocked='facility_retry_pending' if failed else None)
    if verb == 'cultivation_study':
        slot = next((r for r in slots
                     if r['facility'] == SCROLL and r['status'] == 'reserved'
                     and r['start'] <= now < r['end']), None)
        if slot:
            return _plan(row, 'facility', start=now, first_at=now, evidence=[slot['id']])
    return None
