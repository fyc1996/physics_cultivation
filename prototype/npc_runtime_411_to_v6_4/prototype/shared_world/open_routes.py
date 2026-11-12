"""Personal prerequisites for routes already handled by the world authority."""

from .g1_execution import FOCUS, GUARD, MEDIUM, SOURCE, integer
from .open_work import current_work


def opportunities(view, world):
    person, inventory = view['self'], view['inventory']
    busy = current_work(view)
    material_count = world.rules.gate['material_quantity']
    lots = {row['id']: row['quantity'] for row in inventory if row['item'] == MEDIUM and row['quantity'] > 0}
    blockers = []
    due = busy['due'] if busy else None
    if person['stage'] != SOURCE or person['method'] != 'method.clear_balance':
        blockers.append('wrong_stage_or_method')
    if not person['chapter_learned'] or person['progress'] != 10000 or person['control'] < world.rules.gate['control_min']:
        blockers.append('preparation_incomplete')
    if busy or view['attempt'] or view['backlash_present']:
        blockers.append('unfinished_work_or_backlash')
    if sum(lots.values()) < material_count:
        blockers.append('material_shortage')
    if view['rooms']['occupied'] >= view['rooms']['capacity']:
        blockers.append('environment_full')
    return dict(material_count=material_count, medium_lots=lots, blockers=blockers,
                aids=[row['id'] for row in inventory if row['item'] in (FOCUS, GUARD) and row['quantity'] > 0],
                attempt=view['attempt'], buy_items=list(world.rules.items),
                max_wait=max(30 * world.rules.day, due - view['at'] if due is not None else 0))


def valid_inputs(terms, info):
    inputs = terms.get('inputs')
    if not isinstance(inputs, list) or not 1 <= len(inputs) <= info['material_count']:
        return False
    used, total = set(), 0
    for row in inputs:
        if not isinstance(row, dict) or set(row) != {'lot', 'quantity'}:
            return False
        lot, quantity = row['lot'], row['quantity']
        if not isinstance(lot, str) or lot in used or not integer(quantity, 1, info['medium_lots'].get(lot, 0)):
            return False
        used.add(lot)
        total += quantity
    return total == info['material_count'] and ('assistance' not in terms or terms['assistance'] in info['aids'])


def allocations(lots, target):
    entries = sorted(lots.items())

    def search(offset, remaining, used):
        if remaining == 0:
            yield used
            return
        for index in range(offset, len(entries)):
            lot, stock = entries[index]
            for quantity in range(min(remaining, stock), 0, -1):
                yield from search(index + 1, remaining - quantity, used + [dict(lot=lot, quantity=quantity)])

    yield from search(0, target, [])
