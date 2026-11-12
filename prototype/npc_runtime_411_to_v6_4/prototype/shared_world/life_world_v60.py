"""Long-running life mechanics for a v59-compatible interaction authority.

Compose as SocialWorld(LifeWorldMixin, InteractionWorld). The parent owns the
clock, work, organization membership, inventories and command transactions.
The life index is derived from the same save's events and accepted receipts.
"""
from collections import Counter, defaultdict
from copy import deepcopy

from .cultivation_world_v57 import DUTY_GRAMS, HERB, SCROLL, SECT
from .g1_execution import Rejected, integer, need
from .open_work import current_work
from .social_v54 import DAY, _hash

__all__ = ['LifeWorldMixin', 'SOCIAL_VERBS', 'options']

SCHEMA = 'life-world/0.6.0'
ACTION = 'LifeAction'
ROUND = 'LifeContestResolved'
ESTATE = 'LifeEstateSettled'
LIFE_EVENTS = frozenset((ACTION, ROUND, ESTATE))
SOCIAL_VERBS = frozenset(('life_invite_contest', 'life_decline_contest'))
OFFICE_TERMS = {
    'life_claim_office': (),
    'life_offer_handover': ('to', 'seconds'),
    'life_accept_handover': ('handover',),
    'life_grant_access': ('to', 'seconds'),
    'life_revoke_access': ('permit',),
    'life_read_archive': ('record',),
}
CONTEST_TERMS = {
    'life_invite_contest': ('to',),
    'life_accept_contest': ('contest',),
    'life_decline_contest': ('contest',),
    'life_play_contest': ('contest', 'move'),
    'life_retreat_contest': ('contest',),
}
TERMS = {
    **OFFICE_TERMS, **CONTEST_TERMS,
    'life_retreat': ('practice', 'seconds'),
    'life_set_heir': ('to', 'lots'),
    'life_revoke_heir': (),
}
PRACTICES = ('cultivate', 'train_control', 'breathe')
MOVES = {'balance': 'reach', 'reach': 'yield', 'yield': 'balance'}
TURN = 60
ROUNDS = 3
INVITATION = 600
MAX_WINDOW = 7 * DAY
MAX_RETREAT = 30 * DAY
MAX_LOTS = 4
COMMUNICATION = SOCIAL_VERBS | {
    'inquire', 'inform', 'claim', 'refuse', 'thanks', 'apology', 'remind', 'end_contact',
    'social_disclose', 'social_verify', 'social_request_mediation', 'social_consent_mediation',
    'social_mediate', 'news_ask', 'news_answer', 'news_decline',
}


def _id(sequence):
    return f'life.{sequence}'


def _terms(verb, terms, at):
    need(set(terms) == set(TERMS[verb]), 'life_terms')
    for field, value in terms.items():
        if field == 'seconds':
            limit = MAX_RETREAT if verb == 'life_retreat' else MAX_WINDOW
            need(integer(value, 1, min(limit, 2**63 - 1 - at)), 'life_duration')
        elif field == 'lots':
            need(isinstance(value, list) and 1 <= len(value) <= MAX_LOTS
                 and all(isinstance(lot, str) for lot in value)
                 and len(value) == len(set(value)), 'estate_lots')
        else:
            need(isinstance(value, str), 'life_terms')


class _Life:
    def __init__(self, state):
        self.state = state
        self.count = 0
        self.tail = None
        self.places = dict.fromkeys(state['actors'], 'valley')
        self.members = {}
        self.dead = {}
        self.ended_contacts = set()
        self.travel = {}
        self.office = None
        self.nomination = None
        self.permits = {}
        self.permits_by_actor = {}
        self.archive = {}
        self.read = defaultdict(list)
        self.wills = {}
        self.estates = defaultdict(list)
        self.contests = {}
        self.inviting = {}
        self.playing = {}
        self.retreats = {}
        self.native_retreats = {}
        self.commands = set()
        self.visible = defaultdict(list)
        self.owners = dict(state['information']['initial_holders'])
        self.inherited = set()
        self.listed = defaultdict(Counter)

    def local(self, actor):
        return actor in self.places and self.places[actor] == 'guild' and actor not in self.travel

    def holder(self):
        if self.office and not self.office['vacant']:
            actor = self.office['holder']
            if actor in self.members and actor not in self.dead:
                return actor
        return None

    def qualified(self, actor):
        return sum(event['terms']['quantity'] for event in self.members.get(actor, ())) >= DUTY_GRAMS

    def access(self, actor, at):
        permit = self.permits.get(self.permits_by_actor.get(actor))
        valid = bool(permit and self.holder() and permit['office'] == self.office['id']
                     and at < permit['until'] and permit['revoked'] is None)
        return dict(allowed=self.office is None or actor == self.holder() or valid,
                    permit=permit['id'] if valid else None, until=permit['until'] if valid else None)

    def busy(self, actor):
        return actor in self.playing or bool(self.retreats.get(actor) and self.retreats[actor]['ended'] is None)

    def offer(self, actor, other):
        need(other in self.places and other != actor and other not in self.dead, 'life_recipient')
        need(frozenset((actor, other)) not in self.ended_contacts, 'contact_ended')

    def observe_parent(self, event):
        kind, actor = event['kind'], event['actor']
        if kind == 'Died':
            self.dead[actor] = event['at']
        elif kind == 'SocialContactEnded':
            self.ended_contacts.add(frozenset((actor, event['other'])))
        elif kind == 'SocietyOrganization' and event['organization'] == SECT:
            if event['verb'] == 'organization_join':
                self.members[actor] = []
            elif event['verb'] == 'organization_contribute':
                if self.state['lots'][event['terms']['lot']]['item'] == HERB:
                    self.members[actor].append(event)
            elif event['verb'] == 'organization_leave':
                del self.members[actor]
                if self.office and actor == self.office['holder'] and not self.office['vacant']:
                    self.nomination = None
                    # A later rejoin cannot revive a vacated term.
                    self.office = dict(self.office, vacant=True)
        elif kind == 'SocietyJobStarted' and event['job']['verb'] == 'travel':
            self.travel[actor] = event['job']['terms']['place']
        elif kind == 'SocietyJobEnded' and actor in self.travel:
            place = self.travel.pop(actor)
            if event['outcome'] == 'completed':
                self.places[actor] = place
        elif kind == 'PreparationEnded' and event['work'] in self.native_retreats:
            self.native_retreats[event['work']].update(ended=event['at'], outcome=event['outcome'])

    def office_action(self, actor, verb, terms, result):
        key, at = result['id'], result['at']
        need(self.local(actor), 'office_not_local')
        holder = self.holder()
        if verb == 'life_claim_office':
            need(self.qualified(actor) and holder is None, 'office_unavailable')
            result.update(holder=actor, previous=self.office['id'] if self.office else None, handover=None)
        elif verb == 'life_accept_handover':
            offer = self.nomination
            need(holder and offer and offer['id'] == terms['handover'] and offer['to'] == actor
                 and offer['office'] == self.office['id'] and at < offer['until'] and self.qualified(actor),
                 'handover_unavailable')
            self.offer(actor, holder)
            result.update(holder=actor, previous=self.office['id'], handover=offer['id'])
        elif verb == 'life_read_archive':
            record = terms['record']
            need(actor in self.members and record in self.archive and record not in self.read[actor],
                 'archive_unavailable')
            self.read[actor].append(record)
            result['record'] = record
            return [actor]
        else:
            need(holder == actor, 'office_authority_required')
            if verb == 'life_revoke_access':
                permit = self.permits.get(terms['permit'])
                need(permit and self.access(permit['to'], at)['permit'] == permit['id'], 'permit_unavailable')
                permit['revoked'] = at
                result['permit'] = permit['id']
                return [actor, permit['to']]
            other = terms['to']
            self.offer(actor, other)
            need(self.local(other), 'recipient_not_local')
            result.update(office=self.office['id'], to=other, until=at + terms['seconds'])
            if verb == 'life_offer_handover':
                self.nomination = dict(result)
            else:
                self.permits[key] = dict(result, revoked=None)
                self.permits_by_actor[other] = key
            return [actor, other]

        result['contributions'] = [event['sequence'] for event in self.members[actor]]
        self.archive[key] = dict(result)
        self.office = dict(result, vacant=False)
        self.nomination = None
        return [actor, holder] if holder else [actor]

    def contest_action(self, actor, verb, terms, result):
        key, at = result['id'], result['at']
        if verb == 'life_invite_contest':
            other = terms['to']
            self.offer(actor, other)
            previous = self.contests.get(self.inviting.get(actor))
            need(not self.pending(previous, at) and actor not in self.playing, 'contest_invitation_open')
            need(self.local(actor) and self.local(other), 'contest_not_local')
            need(integer(at + INVITATION), 'contest_time_range')
            result.update(players=[actor, other], expires=at + INVITATION)
            self.contests[key] = dict(result, status='invited', rounds=[], moves={}, started=None,
                                      due=None, winner=None, ended=None)
            self.inviting[actor] = key
            return [actor, other]
        contest = self.contests.get(terms['contest'])
        need(contest and actor in contest['players'], 'contest_unavailable')
        players = contest['players']
        result['contest'] = contest['id']
        if verb in ('life_accept_contest', 'life_decline_contest'):
            need(self.pending(contest, at) and actor == players[1], 'contest_invitation_unavailable')
            if verb == 'life_decline_contest':
                contest.update(status='declined', ended=at)
                return players
            self.offer(actor, players[0])
            need(all(self.local(p) and not self.busy(p) for p in players), 'contest_not_ready')
            need(integer(at + TURN * ROUNDS), 'contest_time_range')
            contest.update(status='active', started=at, due=at + TURN)
            self.playing.update(dict.fromkeys(players, contest['id']))
            result['due'] = contest['due']
        else:
            need(self.playing.get(actor) == contest['id'] and at < contest['due'], 'contest_unavailable')
            if verb == 'life_play_contest':
                move = terms['move']
                need(move in MOVES and actor not in contest['moves'], 'contest_move_unavailable')
                contest['moves'][actor] = move
                result.update(move=move, turn=len(contest['rounds']) + 1)
                return [actor]
            winner = next(person for person in players if person != actor)
            self.finish_contest(contest, 'retreated', at, winner)
            result['winner'] = winner
        return players

    def pending(self, contest, at):
        return (contest and contest['status'] == 'invited' and at < contest['expires']
                and not any(p in self.dead for p in contest['players']))

    def finish_contest(self, contest, outcome, at, winner):
        for person in contest['players']:
            del self.playing[person]
        contest.update(status=outcome, due=None, ended=at, winner=winner, moves={})

    def resolve_contest(self, contest, at):
        players = contest['players']
        if any(person in self.dead for person in players):
            need(any(self.dead.get(p) == at for p in players) and at <= contest['due'], 'contest_death_time')
            row = None
            self.finish_contest(contest, 'interrupted', at, None)
        else:
            need(at == contest['due'], 'contest_turn_time')
            first, second = (contest['moves'].get(p) for p in players)
            winner = None
            if first != second:
                winner = players[0] if second is None or MOVES.get(first) == second else players[1]
            row = dict(at=at, moves=dict(contest['moves']), winner=winner)
            contest['rounds'].append(row)
            scores = [sum(r['winner'] == p for r in contest['rounds']) for p in players]
            if max(scores) == 2 or len(contest['rounds']) == ROUNDS:
                winner = players[scores.index(max(scores))] if scores[0] != scores[1] else None
                self.finish_contest(contest, 'completed', at, winner)
            else:
                contest.update(due=at + TURN, moves={})
        return dict(contest=contest['id'], round=row, status=contest['status'],
                    due=contest['due'], winner=contest['winner'])

    def action(self, actor, verb, terms, key, at, work=None):
        _terms(verb, terms, at)
        need(actor in self.places and actor not in self.dead, 'actor_unavailable')
        if verb not in COMMUNICATION and verb not in ('life_play_contest', 'life_retreat_contest'):
            need(not self.busy(actor), 'actor_busy')
        result = dict(id=key, at=at)
        if verb in OFFICE_TERMS:
            audience = self.office_action(actor, verb, terms, result)
        elif verb in CONTEST_TERMS:
            audience = self.contest_action(actor, verb, terms, result)
        else:
            audience = [actor]
            if verb == 'life_retreat':
                need(self.places[actor] == 'valley' and actor not in self.travel and work is not None,
                     'retreat_work_unavailable')
                result.update(work=work, practice=terms['practice'])
                self.retreats[actor] = self.native_retreats[work] = dict(result, ended=None, outcome=None)
            elif verb == 'life_set_heir':
                other = terms['to']
                self.offer(actor, other)
                result.update(owner=actor, heir=other, lots=list(terms['lots']))
                self.wills[actor] = dict(result)
            else:
                need(actor in self.wills, 'estate_plan_unavailable')
                result['will'] = self.wills.pop(actor)['id']
        return result, sorted(audience)

def _event(kind, actor, audience, result, at, sequence, **fields):
    return dict(kind=kind, actor=actor, other=None, audience=audience, result=result,
                at=at, sequence=sequence, **fields)


def _native_id(command, actor, terms):
    return 'v54.native.' + _hash([command, 'life-retreat', actor, terms['practice'],
                                  dict(seconds=terms['seconds'])])


def _event_view(event):
    return {key: value for key, value in event.items() if key != 'command_id'}


class LifeWorldMixin:
    """Cooperative extension of the interaction world's native work and event log."""

    def _estate_stock(self, actor, lots):
        s = self.state
        listed = {offer['lot'] for offer in s['offers'].values()
                  if offer['maker'] == actor and offer['status'] == 'open'}
        need(not listed.intersection(lots), 'estate_assets_listed')
        basket = [dict(lot=key, quantity=s['lots'].get(key, {}).get('quantity', 0)) for key in lots]
        need(all(row['quantity'] > 0 for row in basket), 'estate_assets_unavailable')
        self._stock(actor, basket)
        return basket

    def _journal_event(self, life, event):
        s = self.state
        kind, actor, at, sequence = (event[k] for k in ('kind', 'actor', 'at', 'sequence'))
        if kind == ACTION:
            cid = event['command_id']
            record = s['receipts'].get(cid)
            if record is None:
                pending = self._pending_command
                need(pending and pending[0] == cid, 'life_command_missing')
                _, issuer, verb, terms = pending
            else:
                request = record['request']
                issuer, verb, terms = (request[k] for k in ('actor', 'verb', 'terms'))
            need(cid not in life.commands and actor == issuer and verb in TERMS, 'life_command_origin')
            work = None
            if verb == 'life_retreat':
                _terms(verb, terms, at)
                need(terms['practice'] in PRACTICES, 'retreat_practice')
                work = s['receipts'][_native_id(cid, actor, terms)]['receipt']['reference']
                self._command_origin(_native_id(cid, actor, terms), actor, (terms['practice'],),
                                     dict(seconds=terms['seconds']), work, at)
                start = s['events'][sequence - 2]
                need(start['kind'] == 'PreparationStarted' and start['work'] == work
                     and start['actor'] == actor and start['at'] == at, 'retreat_native_start')
            if verb == 'life_set_heir':
                _terms(verb, terms, at)
                need(all(lot in s['lots'] and s['lots'][lot]['created_at'] <= at
                         and lot not in s['social_v55']['escrow'] and life.owners.get(lot, actor) == actor
                         and life.listed[actor][lot] <= 0 for lot in terms['lots']), 'estate_declaration_assets')
            result, audience = life.action(actor, verb, terms, _id(sequence), at, work)
            need(event == _event(kind, actor, audience, result, at, sequence, verb=verb, command_id=cid),
                 'life_action_payload')
            self._command_origin(cid, actor, (verb,), terms, result['id'], at)
            life.commands.add(cid)
        elif kind == ROUND:
            contest = life.contests[event['result']['contest']]
            need(contest['status'] == 'active' and actor == contest['players'][0], 'contest_turn_origin')
            result = life.resolve_contest(contest, at)
            need(event == _event(kind, actor, sorted(contest['players']), result, at, sequence),
                 'contest_turn_payload')
        elif kind == ESTATE:
            will = life.wills.pop(actor)
            heir = will['heir']
            need(life.dead.get(actor) == at, 'estate_death_origin')
            outcome = event['result']['outcome']
            transfers = event['result']['transfers']
            lots = will['lots']
            unavailable = any(life.owners.get(lot, actor) != actor or life.listed[actor][lot] > 0
                              or not s['lots'][lot]['quantity'] for lot in lots)
            if heir in life.dead:
                need(outcome == 'heir_unavailable' and not transfers, 'estate_heir_outcome')
            elif outcome == 'transferred':
                need([e['lot'] for e in transfers] == lots, 'estate_transfer_lots')
                for move in transfers:
                    lot = s['lots'][move['lot']]
                    need(life.owners.get(lot['id'], actor) == actor and life.listed[actor][lot['id']] <= 0
                         and move == dict(lot=lot['id'], item=lot['item'], quantity=move['quantity'])
                         and integer(move['quantity'], max(1, lot['quantity'])), 'estate_actual_transfer')
                    life.owners[lot['id']] = heir
                life.inherited.update(lots)
            else:
                need(outcome == 'assets_unavailable' and unavailable and not transfers, 'estate_asset_outcome')
            result = dict(will=will['id'], owner=actor, heir=heir, at=at, outcome=outcome,
                          transfers=transfers)
            need(event == _event(kind, actor, sorted((actor, heir)), result, at, sequence), 'estate_payload')
            for person in (actor, heir):
                life.estates[person].append(result)
        else:
            life.observe_parent(event)
            if kind == 'SocialTransfer':
                life.owners[event['lot']] = event['other']
            elif kind in ('SupplyProduced', 'SocietyProduced'):
                life.owners[event['lot']] = actor
            elif kind == 'SalePosted':
                life.listed[actor][s['offers'][event['offer']]['lot']] += 1
            elif kind == 'Traded' and event['offer'] is not None:
                offer = s['offers'][event['offer']]
                split = f'lot.split.{offer["id"]}'
                life.listed[event['other']][offer['lot']] -= 1
                life.owners[split if split in s['lots'] else offer['lot']] = actor
            elif kind == 'CultivationJobStarted' and event['job']['verb'] == 'cultivation_study':
                need(life.access(actor, at)['allowed'], 'scroll_access_origin')
            return

        for person in event['audience']:
            life.visible[person].append(event)

    def _life_index(self, fresh=False):
        s = self.state
        events = s['events']
        life = None if fresh else getattr(self, '_life_cache', None)
        if (life is None or life.state is not s or life.count > len(events)
                or (life.count and life.tail is not events[life.count - 1])):
            life = _Life(s)
        for i in range(life.count, len(events)):
            self._journal_event(life, events[i])
        life.count, life.tail = len(events), events[-1] if events else None
        if not fresh:
            self._life_cache = life
        return life

    def _busy(self, actor):
        return super()._busy(actor) or self._life_index().busy(actor)

    def _apply(self, actor, verb, terms):
        life = self._life_index()
        s, at = self.state, self.state['now']
        if verb not in TERMS:
            if life.busy(actor) and verb not in COMMUNICATION:
                need(verb == 'cancel' and actor not in life.playing, 'life_work_active')
            if verb == 'cultivation_study':
                need(life.access(actor, at)['allowed'], 'scroll_access_required')
            return super()._apply(actor, verb, terms)

        _terms(verb, terms, at)
        need(actor in s['actors'] and s['actors'][actor]['alive'], 'actor_unavailable')
        if verb not in SOCIAL_VERBS and verb not in ('life_play_contest', 'life_retreat_contest'):
            need(not self._busy(actor), 'actor_busy')
        if verb == 'life_accept_contest':
            contest = life.contests.get(terms['contest'])
            need(contest and actor == contest['players'][1], 'contest_invitation_unavailable')
            need(not self._busy(contest['players'][0]), 'contest_not_ready')
        if verb == 'life_set_heir':
            self._estate_stock(actor, terms['lots'])

        work = None
        if verb == 'life_retreat':
            need(terms['practice'] in PRACTICES, 'retreat_practice')
            work = self._native_command(actor, terms['practice'], dict(seconds=terms['seconds']), 'life-retreat')
            life = self._life_index()
        # Only a committed event may update the cache. Life commands use the
        # parent's full transaction path, including the native retreat child.
        self._life_cache = None
        result, audience = life.action(actor, verb, terms, _id(s['sequence'] + 1), at, work)
        self._event(ACTION, actor, audience=audience, result=result, verb=verb,
                    command_id=self._pending_command[0])
        return result['id']

    def _extra_boundaries(self):
        life = self._life_index()
        return [*super()._extra_boundaries(),
                *(life.contests[key]['due'] for key in sorted(set(life.playing.values())))]

    def _boundary(self):
        super()._boundary()
        life, at = self._life_index(), self.state['now']
        if not life.playing and not life.dead.keys() & life.wills.keys():
            return
        self._life_cache = None
        for key in sorted(set(life.playing.values()), key=lambda ref: int(ref.split('.')[1])):
            contest = life.contests[key]
            players = contest['players']
            if contest['due'] == at or any(person in life.dead for person in players):
                result = life.resolve_contest(contest, at)
                self._event(ROUND, players[0], audience=sorted(players), result=result)

        # Parent deaths and native work/escrow settlement precede all estates.
        for actor in sorted(life.dead.keys() & life.wills.keys()):
            will = life.wills[actor]
            heir = will['heir']
            transfers = []
            if heir in life.dead:
                outcome = 'heir_unavailable'
            else:
                try:
                    basket = self._estate_stock(actor, will['lots'])
                except Rejected:
                    outcome = 'assets_unavailable'
                else:
                    # The basket has passed the native ownership and escrow
                    # checks in full. Whole lots keep their IDs and provenance.
                    for row in basket:
                        lot = self.state['lots'][row['lot']]
                        lot['owner'] = heir
                        transfers.append(dict(row, item=lot['item']))
                    outcome = 'transferred'
            result = dict(will=will['id'], owner=actor, heir=heir, at=at, outcome=outcome,
                          transfers=transfers)
            self._event(ESTATE, actor, audience=sorted((actor, heir)), result=result)

    def validate(self):
        super().validate()
        with self._lock:
            try:
                self._validate_life()
            except (Rejected, KeyError, TypeError, IndexError, AttributeError) as error:
                raise ValueError('v60 life save: ' + str(error)) from error

    def _validate_life(self):
        life, s = self._life_index(fresh=True), self.state
        need(all(cid in life.commands for cid, row in s['receipts'].items()
                 if row['receipt']['accepted'] and row['request']['verb'] in TERMS), 'life_event_missing')
        need(not life.dead.keys() & life.wills.keys(), 'estate_resolution_missing')
        need(all(s['lots'][key]['owner'] == life.owners[key] for key in life.inherited), 'estate_current_owner')
        for actor, key in life.playing.items():
            contest = life.contests[key]
            need(actor not in life.dead and contest['due'] > s['now'] and life.local(actor)
                 and not super()._busy(actor), 'contest_active_body')
        for actor, person in s['actors'].items():
            view = person['K'] or {}
            visible = {e['sequence']: _event_view(e) for e in life.visible.get(actor, ())}
            layer = view.get('life_v60', {})
            for e in (*layer.get('events', ()), *(e for e in view.get('events', ()) if e['kind'] in LIFE_EVENTS)):
                need(visible.get(e['sequence']) == e and e['at'] <= view['at'], 'life_private_event')
            for contest in layer.get('contests', ()):
                need(actor in life.contests[contest['id']]['players'], 'life_private_contest')
                for turn, row in enumerate(contest['rounds']):
                    need(row == life.contests[contest['id']]['rounds'][turn] and row['at'] <= view['at'],
                         'life_private_round')
            for estate in layer.get('estates', ()):
                need(estate in life.estates.get(actor, ()) and estate['at'] <= view['at'], 'life_private_estate')
            for record in layer.get('archive', ()):
                need(record['id'] in life.read.get(actor, ()) and record == life.archive[record['id']],
                     'life_archive_read')
            for key in ('retreat', 'last_retreat'):
                retreat = layer.get(key)
                if retreat:
                    start = next((e for e in visible.values() if e.get('verb') == 'life_retreat'
                                  and e['result']['id'] == retreat['id']), None)
                    need(start and start['actor'] == actor and start['at'] <= view['at']
                         and all(retreat[k] == v for k, v in start['result'].items()), 'life_private_retreat')
            if layer.get('will'):
                need(any(e.get('verb') == 'life_set_heir' and e['result'] == layer['will'] and e['actor'] == actor
                         and e['at'] <= view['at'] for e in visible.values()), 'life_private_will')

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            life, at = self._life_index(), view['at']
            local = view['self']['alive'] and life.local(actor)
            active = life.contests.get(life.playing.get(actor))
            retreat = life.retreats.get(actor)
            if active:
                work = dict(id=active['id'], verb='life_contest', started=active['started'], due=active['due'])
            elif retreat and retreat['ended'] is None:
                native = view['preparation']['ongoing']
                work = dict(id=native['id'], verb='life_retreat', started=native['started'], due=native['due'])
            else:
                work = None
            if work:
                view['active_work'] = dict(work)
                view['society']['jobs'] = [dict(work)]
            busy = bool(work or view.get('active_work') or current_work(view))
            nomination = life.nomination
            holder = life.holder()
            if not nomination or actor not in (holder, nomination['to']) or nomination['until'] <= at or not holder:
                nomination = None
            contests = []
            for contest in life.contests.values():
                if actor not in contest['players']:
                    continue
                row = {key: value for key, value in contest.items() if key != 'moves'}
                row['move'] = contest['moves'].get(actor)
                if row['status'] == 'invited' and not life.pending(contest, at):
                    row['status'] = 'expired'
                contests.append(row)
            events = [_event_view(e) for e in life.visible.get(actor, ())]
            access = life.access(actor, at)
            for scroll in view['cultivation']['scrolls']:
                if scroll['id'] == SCROLL:
                    scroll['available'] &= access['allowed']
            local_peers = [p for p in sorted(life.places) if local and p != actor and life.local(p)
                           and p not in life.dead and frozenset((p, actor)) not in life.ended_contacts]
            listed = {row['lot'] for row in view['offers']
                      if row['maker'] == actor and row['status'] == 'open'}
            obligations = view['interactions']['obligations']
            layer = dict(
                schema=SCHEMA, busy=busy, local=bool(local), local_peers=local_peers,
                office=dict(holder=holder, record=life.office['id'] if life.office else None,
                            qualified=life.qualified(actor)) if local else None,
                handover=nomination, access=access,
                issued_permits=[permit for permit in life.permits.values()
                                if holder == actor and life.access(permit['to'], at)['permit'] == permit['id']],
                archive_index=[key for key in life.archive if key not in life.read.get(actor, ())]
                              if local and actor in life.members else [],
                archive=[life.archive[key] for key in life.read.get(actor, ())],
                will=life.wills.get(actor), estates=life.estates.get(actor, []),
                estate_lots=[row['id'] for row in view['inventory'] if row['quantity'] and row['id'] not in listed],
                pressure=[dict(id=row['id'], status=row['status'], due=row['due'], remaining=row['remaining'])
                          for row in obligations if row['status'] in ('active', 'accepted', 'working', 'completed', 'overdue')],
                contests=contests, retreat=dict(retreat, due=work['due'])
                if retreat and retreat['ended'] is None else None,
                last_retreat=retreat if retreat and retreat['ended'] is not None else None,
                events=events,
            )
            view['life_v60'] = deepcopy(layer)
            view['events'] = sorted([e for e in view['events'] if e['kind'] not in LIFE_EVENTS]
                                    + deepcopy(events), key=lambda e: e['sequence'])
            self.state['actors'][actor]['K'] = deepcopy(view)
            return view


def options(view):
    """Build scoped candidate rows from an actor's observation."""
    life = view.get('life_v60')
    if not life or not view['self']['alive']:
        return []
    rows = []

    def add(verb, target, objective, route, terms=None, **facts):
        rows.append(dict(action=dict(verb=verb, terms=terms or {}), objective=objective,
                         route=route, domain='life_v60', target=target, facts54=facts))

    actor, busy = view['actor'], life['busy']
    peers = life['local_peers']
    contests = life['contests']
    active = next((row for row in contests if row['status'] == 'active'), None)
    for contest in contests:
        if contest['status'] == 'invited' and actor == contest['players'][1]:
            key = contest['id']
            add('life_decline_contest', key, 'relationships.exchange', 'decline', dict(contest=key))
            if not busy and contest['players'][0] in peers:
                add('life_accept_contest', key, 'relationships.exchange', 'accept',
                    dict(contest=key), time=TURN / DAY)
    if active:
        key = active['id']
        if active['move'] is None:
            for move in MOVES:
                add('life_play_contest', key, 'relationships.exchange', move, dict(contest=key, move=move))
        add('life_retreat_contest', key, 'recovery.restore', 'retreat', dict(contest=key), exit=1.)
    elif peers and not any(row['status'] == 'invited' and row['players'][0] == actor for row in contests):
        for other in peers:
            add('life_invite_contest', other, 'relationships.exchange', 'invite', dict(to=other))
    if busy:
        if life['retreat']:
            add('cancel', life['retreat']['work'], 'recovery.restore', 'cancel', exit=1.)
        return rows

    office = life['office']
    if office:
        if office['qualified'] and office['holder'] is None:
            add('life_claim_office', SECT, 'organization.belong', 'claim_office')
        handover = life['handover']
        if office['qualified'] and handover and handover['to'] == actor:
            add('life_accept_handover', handover['id'], 'organization.belong', 'accept_handover',
                dict(handover=handover['id']))
        if office['holder'] == actor:
            granted = {row['to'] for row in life['issued_permits']}
            for other in peers:
                if other not in granted:
                    add('life_grant_access', other, 'organization.belong', 'grant_access',
                        dict(to=other, seconds=DAY))
                if not handover:
                    add('life_offer_handover', other, 'organization.belong', 'offer_handover',
                        dict(to=other, seconds=DAY))
            for permit in life['issued_permits']:
                add('life_revoke_access', permit['id'], 'organization.belong', 'revoke_access',
                    dict(permit=permit['id']))
        for key in life['archive_index']:
            add('life_read_archive', key, 'relationships.exchange', 'read_archive', dict(record=key), inform=1.)

    if view['society']['location'] == 'valley':
        own, preparation = view['self'], view['preparation']
        available = preparation['ordinary_occupied'] < preparation['ordinary_capacity']
        if available:
            practice = []
            if own['chapter_learned'] and own['progress'] < 10000 and own['control'] >= 20:
                practice.append(('cultivate', DAY, 'growth.advance'))
            if (own['chapter_learned'] and own['control'] < 100
                    and preparation['calibration_occupied'] < preparation['calibration_capacity']):
                practice.append(('train_control', 3 * DAY, 'learning.control'))
            if own['mana'] < own['mana_capacity'] and preparation['breath_score'] in (30, 60, 80):
                practice.append(('breathe', 3600, 'recovery.restore'))
            for kind, seconds, objective in practice:
                add('life_retreat', actor, objective, kind, dict(practice=kind, seconds=seconds), time=seconds / DAY)

    will = life['will']
    if will:
        add('life_revoke_heir', will['id'], 'relationships.exchange', 'revoke_heir')
    else:
        ended = {p for pair in view['interactions']['ended_contacts'] for p in pair if p != actor}
        contacts = {p for e in view['interactions']['events'] for p in (e['actor'], e['other']) if p}
        for other in sorted((contacts | set(peers)) - ended - {actor}):
            for lot in life['estate_lots'][:MAX_LOTS]:
                add('life_set_heir', other, 'relationships.exchange', 'designate_heir', dict(to=other, lots=[lot]))
    return rows
