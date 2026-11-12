"""Restrictions determined solely by facts available to the acting person."""

from collections import defaultdict


TERMS = ('to', 'lot', 'quantity', 'price')
REVIEW_SECONDS = 1800


def rules(view):
    now, actor = view['at'], view['actor']
    blocked, reopened = {}, {}
    information = view['information']
    for lot in view['inventory']:
        key = lot['id']
        note = information['labels'].get(key)
        if not note or note['source'] != 'mark_read' or lot['quantity'] <= 0:
            continue
        claims = information['statements'].get(key, [])
        latest = claims[-1] if claims else None
        if latest and latest['event'] > note['event'] and latest['value'] is not None and latest['value'] != note['value']:
            reopened[key] = dict(reason='new_conflicting_statement', event=latest['event'], at=latest['at'],
                                 verified=note['value'], claimed=latest['value'])
        else:
            blocked[key] = dict(event=note['event'], at=note['at'], mark=note['value'])
    sent = [entry for entry in view['social']['proposals'] if entry['author'] == actor]
    pending = [{key: entry[key] for key in (*TERMS, 'id', 'expires')} for entry in sent
               if entry['status'] == 'open' and entry['expires'] > now]
    released = [{key: entry[key] for key in ('id', *TERMS, 'status', 'expires')} for entry in sent
                if entry['status'] != 'open'][-4:]
    return dict(blocked_labels=blocked, reopened_labels=reopened, pending_proposals=pending, released_proposals=released)


def blocked_attempt(view, action):
    ruleset = view.get('retry_rules')
    if ruleset is None:
        return None
    verb, terms = action['verb'], action['terms']
    review = view['at'] + REVIEW_SECONDS
    if verb == 'read_label' and terms['lot'] in ruleset['blocked_labels']:
        lot = terms['lot']
        return dict(reason='known_label_no_new_evidence', lot=lot, retry_at=review,
                    mark=ruleset['blocked_labels'][lot], unlock='new_conflicting_statement')
    if verb == 'propose':
        for entry in ruleset['pending_proposals']:
            if all(entry[key] == terms[key] for key in TERMS):
                return dict(reason='duplicate_open_proposal', proposal=entry['id'], retry_at=min(review, entry['expires']),
                            expires=entry['expires'], unlock='proposal_closes_or_terms_change')
    return None


def _ranges(low, high, excluded):
    for value in sorted({value for value in excluded if low <= value <= high}):
        if low < value:
            yield low, value - 1
        low = value + 1
    if low <= high:
        yield low, high


def proposal_schema(properties, blocked, object_schema):
    if not blocked:
        return object_schema(properties)
    by_person = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    for entry in blocked:
        by_person[entry['to']][entry['lot']][entry['quantity']].add(entry['price'])
    variants = []

    def add(people, lots, quantity=None, price=None):
        if not people or not lots:
            return
        changed = dict(properties, to={'type': 'string', 'enum': people}, lot={'type': 'string', 'enum': lots})
        for field, bounds in (('quantity', quantity), ('price', price)):
            if bounds:
                changed[field] = dict(type='integer', minimum=bounds[0], maximum=bounds[1])
        variants.append(object_schema(changed))

    people, lots = properties['to']['enum'], properties['lot']['enum']
    add([actor for actor in people if actor not in by_person], lots)
    for actor in people:
        if actor not in by_person:
            continue
        per_lot = by_person[actor]
        add([actor], [lot for lot in lots if lot not in per_lot])
        for lot in lots:
            if lot not in per_lot:
                continue
            per_quantity = per_lot[lot]
            for interval in _ranges(1, 1000000, per_quantity):
                add([actor], [lot], interval)
            for number, prices in sorted(per_quantity.items()):
                for interval in _ranges(0, 10000, prices):
                    add([actor], [lot], (number, number), interval)
    return {'oneOf': variants}
