"""Compare duty and retreat across a native world year, death and succession.

Run with python -B -m prototype.shared_world.tools.authority_longevity_diagnostic.
The four-person fixture uses scripted commands and declares one near-limit age.
The report includes authoritative evidence for diagnosis, including private records.
"""

import argparse
import hashlib
import json

from ..authority_longevity_v64 import AuthorityWorld, EVENT, LAYER
from ..cultivation_world_v57 import DUTY_GRAMS, HERB, SECT
from ..life_world_v60 import ESTATE


INCUMBENT, SUCCESSOR, CREDITOR, OUTSIDER = (f'actor.{i}' for i in range(4))
LOT = 'focus.0'
TRAVEL_SECONDS = 300
AMOUNT = 2


def _submit(world, label, actor, verb, **terms):
    receipt = world.command(f'authority-diagnostic.{label}', actor, verb, **terms)
    if not receipt['accepted']:
        raise RuntimeError(f'{actor} {verb}: {receipt["reason"]}')
    return receipt['reference']


def _travel(world, destination, label, *actors):
    for actor in actors:
        _submit(world, f'{label}.{actor}', actor, 'travel', place=destination)
    world.advance(TRAVEL_SECONDS)


def prepare(seed=64):
    """Set up the shared native loan and succession record before branching."""
    world = AuthorityWorld.fixture(count=4, seed=seed, variant='workshops', plants=0)
    stewards = INCUMBENT, SUCCESSOR
    # Declare age before play. Death is scheduled by the normal life limit.
    person = world.state['actors'][INCUMBENT]
    setup_seconds = 5 * TRAVEL_SECONDS
    death = world.state['now'] + setup_seconds + world.rules.year + world.rules.day
    person['birth_at'] = death - person['life_limit_s']

    _travel(world, 'fields', 'outbound', *stewards)
    for actor in stewards:
        _submit(world, f'gather.{actor}', actor, 'gather', source='dew.spring_bank', quantity=DUTY_GRAMS)
    world.advance(TRAVEL_SECONDS)
    _travel(world, 'valley', 'return-to-valley', *stewards)
    _travel(world, 'guild', 'assemble-at-guild', *stewards, OUTSIDER)
    for actor in stewards:
        _submit(world, f'join.{actor}', actor, 'organization_join', organization=SECT)
        lot = next(row['id'] for row in world.observe(actor)['inventory'] if row['item'] == HERB)
        _submit(world, f'contribute.{actor}', actor, 'organization_contribute',
                organization=SECT, lot=lot, quantity=DUTY_GRAMS)
    office = _submit(world, 'incumbent', INCUMBENT, 'life_claim_office')
    will = _submit(world, 'will', INCUMBENT, 'life_set_heir', to=SUCCESSOR, lots=[LOT])
    _travel(world, 'valley', 'successor-away', SUCCESSOR)
    proposal = _submit(world, 'loan', CREDITOR, 'social_propose', to=INCUMBENT,
                       kind='loan', ttl=60, terms=dict(amount=AMOUNT, duration=world.rules.year))
    _submit(world, 'accept-loan', INCUMBENT, 'social_respond', proposal=proposal, version=1, decision='accept')
    obligation = world.state['social_v54']['proposals'][proposal]['obligation']
    record = _submit(world, 'file-loan', INCUMBENT, 'authority_file_loan', obligation=obligation)
    start = world.state['now']
    due = world.state['social_v54']['obligations'][obligation]['due']
    return world, dict(start=start, due=due, death=death, office=office, will=will,
                       record=record, obligation=obligation)


def begin_retreat(world, context, *, duty_first):
    day = world.rules.day
    # Duty-first keeps the last day available for repayment, then takes a
    # shorter retreat. Starting three days before the due date leaves at
    # least 72 hours of training before death, even after the walk home.
    lead = day if duty_first else 3 * day
    world.advance(context['due'] - lead - world.state['now'])
    _submit(world, 'incumbent-permit', INCUMBENT, 'life_grant_access', to=OUTSIDER, seconds=6 * day)
    terms = dict(obligation=context['obligation'], amount=AMOUNT)
    if duty_first:
        _submit(world, 'repay', INCUMBENT, 'repay', **terms)
    _travel(world, 'valley', 'incumbent-to-retreat', INCUMBENT)
    _submit(world, 'retreat', INCUMBENT, 'life_retreat', practice='train_control',
            seconds=day // 2 if duty_first else 5 * day)
    if not duty_first:
        world.command('authority-diagnostic.repay-during-retreat', INCUMBENT, 'repay', **terms)


def finish(world, context, *, decision, segmented=False):
    """Continue from an active retreat, optionally stepping the due/death boundaries."""
    def advance_to(target):
        world.advance(target - world.state['now'])

    death, due = context['death'], context['due']
    if segmented:
        for target in (due - 1, due, death - 1, death):
            advance_to(target)
    advance_to(death + world.rules.day)

    away_view = world.observe(SUCCESSOR)
    vacancy = world.observe(OUTSIDER)['life_v60']
    _travel(world, 'guild', 'successor-returns', SUCCESSOR)
    successor_office = _submit(world, 'successor', SUCCESSOR, 'life_claim_office')
    before_read = world.observe(SUCCESSOR)[LAYER]
    outsider_read = world.command('authority-diagnostic.outsider-read', OUTSIDER,
                                  'authority_read_record', record=context['record'])
    premature = world.command('authority-diagnostic.premature-review', SUCCESSOR,
                              'authority_review_record', record=context['record'], decision='recognize')
    _submit(world, 'read', SUCCESSOR, 'authority_read_record', record=context['record'])
    if decision is not None:
        _submit(world, 'review', SUCCESSOR, 'authority_review_record', record=context['record'], decision=decision)
    _submit(world, 'read-office-archive', SUCCESSOR, 'life_read_archive', record=successor_office)
    _submit(world, 'successor-permit', SUCCESSOR, 'life_grant_access', to=OUTSIDER, seconds=world.rules.day)
    successor = world.observe(SUCCESSOR)
    outsider = world.observe(OUTSIDER)
    person = world.state['actors'][INCUMBENT]
    world.validate()

    def event(kind, **fields):
        matches = (row for row in world.state['events'] if row['kind'] == kind
                   and all(row.get(key) == value for key, value in fields.items()))
        return next(matches, None)

    record, = successor[LAYER]['records']
    reviews = successor[LAYER]['reviews']
    retreat_end = event('PreparationEnded', actor=INCUMBENT)
    retry = world.state['receipts'].get('authority-diagnostic.repay-during-retreat')
    return dict(repaid=event('SocialRepaid', obligation=context['obligation']),
                overdue=event('SocialOverdue', obligation=context['obligation']),
                repay_during_retreat=retry['receipt'] if retry else None,
                retreat_end=retreat_end, death=event('Died', actor=INCUMBENT),
                estate=event(ESTATE, actor=INCUMBENT), estate_owner=world.state['lots'][LOT]['owner'],
                control=person['control'], vacant_holder=vacancy['office']['holder'],
                holder=successor['life_v60']['office']['holder'], vacancy_access=vacancy['access'],
                incumbent_grant=event('LifeAction', actor=INCUMBENT, verb='life_grant_access'),
                successor_access=outsider['life_v60']['access'],
                away=away_view[LAYER], before_read=before_read, outsider=outsider[LAYER], outsider_read=outsider_read,
                review_before_read=premature, successor_office=successor['life_v60']['archive'][0],
                read_event=event(EVENT, verb='authority_read_record'), record=record,
                review=reviews[0] if reviews else None,
                obligation=world.state['social_v54']['obligations'][context['obligation']])


def compare(seed=64):
    world, context = prepare(seed)
    saved = world.dump()
    branches = {}
    for label, duty_first, decision in (('duty_first', True, None), ('retreat_first', False, 'recognize'),
                                        ('retreat_declined', False, 'decline')):
        branch = AuthorityWorld(json.loads(saved), world.native)
        begin_retreat(branch, context, duty_first=duty_first)
        branches[label] = finish(branch, context, decision=decision)
    return dict(provenance='controlled_world_commands', seed=seed, year_seconds=world.rules.year,
                start=context['start'], initial_snapshot_sha256=hashlib.sha256(saved.encode('utf-8')).hexdigest(),
                branches=branches)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=64)
    args = parser.parse_args()
    print(json.dumps(compare(args.seed), indent=2))


if __name__ == '__main__':
    main()
