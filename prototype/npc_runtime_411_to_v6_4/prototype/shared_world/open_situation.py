"""Read-only organization of facts already in one actor's personal input."""


def situation(context):
    from .open_autonomy import _action_schema

    view = context['observation']
    actor, now = view['actor'], view['at']
    own, stock = view['self'], context['decision_facts']['owned_stock']
    verbs = [row['properties']['verb']['const']
             for row in _action_schema(view)['properties']['action']['oneOf']]
    incoming = []
    for row in view['social']['proposals']:
        if row['to'] != actor or row['status'] != 'open' or row['expires'] <= now:
            continue
        selling = row['seller'] == actor
        blockers = []
        if selling and stock.get(row['lot'], 0) < row['quantity']:
            blockers.append('own_stock_insufficient')
        if not selling and own['money'] < row['price']:
            blockers.append('own_funds_insufficient')
        incoming.append(dict(id=row['id'], author=row['author'], item=row['item'], lot=row['lot'],
                             parent=row['parent'], own_role='seller' if selling else 'buyer',
                             quantity=row['quantity'], total_price=row['price'],
                             remaining_seconds=row['expires'] - now, known_acceptance_blockers=blockers,
                             seller_stock=stock.get(row['lot'], 0) if selling else 'unknown',
                             buyer_funds='unknown' if selling else own['money']))
    learning = view['continuation']
    study = dict(owned_free_copies=[row['id'] for row in learning['copies'] if row['owner'] == row['holder'] == actor],
                 seconds_remaining=max(0, learning['required_theory_seconds'] - learning['theory_seconds']),
                 available_learning_seconds=view['practice']['available_seconds'],
                 visible_paid_access=[])
    for rows, verb in ((learning['offers'], 'accept_reading'), (view['practice']['access'], 'use_access')):
        for row in rows:
            if row['owner'] != actor and row['expires'] > now and row.get('status', 'open') == 'open' and row.get('revoked_at') is None:
                study['visible_paid_access'].append(dict(id=row['id'], verb=verb, owner=row['owner'],
                    price=row['price'], remaining_seconds=row['expires'] - now, copy_availability='not_confirmed'))
    return dict(available_verbs=verbs, incoming=incoming, own_money=own['money'],
                unread_lots=[key for key in stock if key not in context['decision_facts']['verified_labels']],
                ongoing=view['ongoing'], study=study,
                growth=dict(progress=own['progress'], ceiling=10000, chapter_learned=own['chapter_learned'],
                            control=own['control'], selectable='cultivate' in verbs))


def model_input(context):
    view = context['observation']
    return {**{key: value for key, value in context.items() if key != 'observation'},
            'observation': {key: view[key] for key in ('at', 'self', 'inventory', 'ongoing', 'events', 'active_work',
                                                      'retry_rules', 'routes')
                            if key in view},
            'contacts': view['social']['contacts'], 'received_notices': view['responsive']['messages']}
