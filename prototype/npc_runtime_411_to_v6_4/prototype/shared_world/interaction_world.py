"""Interaction authority with conditional consent and bounded command transactions."""
from collections import Counter
from copy import deepcopy
from threading import RLock
from time import perf_counter

from .g1_execution import Rejected, integer, need
from .social_v54 import MAX_DURATION
from .social_v55 import COOP_INPUTS, SocialWorld as FrozenWorld


INFO_EVENTS = {
    'inquire': 'SocialInquiry', 'inform': 'SocialInformed', 'refuse': 'SocialRefused',
    'claim': 'SocialClaimed', 'thanks': 'SocialThanks', 'apology': 'SocialApology',
    'end_contact': 'SocialContactEnded',
}
INTRODUCTIONS = {'social_propose': 'SocialProposed', 'society_propose': 'SocietyProposed'}
WITHDRAWALS = {'withdraw_proposal': 'SocialWithdrawn', 'society_withdraw': 'SocietyResponded'}
AUDIT_INTERVAL = 128


class CommandDelta:
    """Undo entries for the whitelisted single-event commands."""
    def __init__(self, state):
        self.state = state
        self.sequence = state['sequence']
        self.events = len(state['events'])
        self.rows = []
        self.tails = []

    def row(self, store, key):
        self.rows.append((store, key, key in store, deepcopy(store.get(key))))

    def tail(self, rows):
        self.tails.append((rows, len(rows)))

    def rollback(self):
        for store, key, existed, old in reversed(self.rows):
            if existed:
                store[key] = old
            else:
                store.pop(key, None)
        for rows, size in self.tails:
            del rows[size:]
        del self.state['events'][self.events:]
        self.state['sequence'] = self.sequence


class SocialWorld(FrozenWorld):
    def __init__(self, state, native=None):
        self._lock = RLock()
        self._since_audit = 0
        super().__init__(state, native)

    def _terms55(self, kind, terms, roles=None):
        if kind != 'cooperation':
            return super()._terms55(kind, terms, roles)
        need(isinstance(terms, dict)
             and set(terms) == {'recipe', 'seconds', 'materials', 'initiator_units'}
             and terms['recipe'] == 'compost' and integer(terms['seconds'], 600, 600)
             and integer(terms['initiator_units'], 1, 3) and isinstance(terms['materials'], dict)
             and set(terms['materials']) == {'initiator', 'recipient'}, 'cooperation_terms')
        for basket in terms['materials'].values():
            self._basket(basket)
        rows = [r for basket in terms['materials'].values() for r in basket]
        need(len({r['lot'] for r in rows}) == len(rows)
             and sum(r['quantity'] for r in rows) == sum(COOP_INPUTS.values()),
             'cooperation_recipe_quantity')

    def _roles55(self, proposal, execution=False):
        self._terms55(proposal['kind'], proposal['terms'], proposal['roles'])
        if not execution:
            return
        if not proposal['ready']:
            _, actor, _, _ = self._pending_command
            need(self.state['social_v55']['locations'][actor] == 'valley', 'workplace_not_local')
            return
        super()._roles55(proposal, execution=True)
        if proposal['kind'] == 'cooperation':
            totals = Counter()
            for basket in proposal['terms']['materials'].values():
                for row in basket:
                    totals[self.state['lots'][row['lot']]['item']] += row['quantity']
            need(totals == Counter(COOP_INPUTS), 'cooperation_recipe_inputs')

    def _terms(self, kind, terms):
        if kind not in ('permission', 'resource_use'):
            return super()._terms(kind, terms)
        need(isinstance(terms, dict) and set(terms) == {'copy', 'seconds', 'price', 'duration'}
             and isinstance(terms['copy'], str) and integer(terms['seconds'], 1, 28800)
             and integer(terms['price'], 0, 10000)
             and integer(terms['duration'], 1, MAX_DURATION), 'permission_terms')

    def _check_roles(self, proposal):
        _, _, verb, terms = self._pending_command
        if verb == 'social_propose' or terms.get('decision') == 'counter':
            return
        if proposal['kind'] in ('service', 'help'):
            return  # Capability is checked by the native executor when work is attempted.
        if proposal['kind'] in ('permission', 'resource_use'):
            need(proposal['terms']['copy'] in self.state['continuation']['copies'], 'copy_unavailable')
        super()._check_roles(proposal)

    def _apply(self, actor, verb, terms):
        try:
            return super()._apply(actor, verb, terms)
        except Rejected as error:
            reason = str(error)
            if verb == 'society_work' and reason in {
                'teacher_unqualified', 'skill_already_learned', 'stock_changed',
                'cooperation_recipe_inputs', 'participants_not_at_workplace',
                'tuition_unfunded', 'organization_custody', 'participant_dead',
            }:
                raise Rejected('work_requirements_unmet') from None
            if verb == 'social_respond' and terms.get('decision') == 'accept' and reason not in {
                'response_terms', 'proposal_unavailable', 'counterparty_unavailable', 'contact_ended',
            }:
                raise Rejected('settlement_requirements_unmet') from None
            raise

    def _validate55(self):
        super()._validate55()
        for agreement in self.state['social_v55']['agreements'].values():
            if agreement['kind'] == 'cooperation' and agreement['started'] is not None:
                totals = Counter()
                for rows in agreement['inputs'].values():
                    for row in rows:
                        totals[row['lot']['item']] += row['quantity']
                if totals != Counter(COOP_INPUTS):
                    raise ValueError('cooperation committed recipe inputs')

    def _prepare_delta(self, cid, actor, verb, terms):
        s = self.state
        delta = CommandDelta(s)
        delta.row(s['receipts'], cid)
        old, new = s['social_v54'], s['social_v55']
        if verb in INFO_EVENTS:
            if verb in ('inform', 'claim'):
                delta.tail(old['evidence'])
            elif verb == 'end_contact':
                delta.tail(old['ended_contacts'])
            return delta, INFO_EVENTS[verb]
        if verb in ('travel', 'gather'):
            delta.row(new['jobs'], actor)
            if verb == 'gather' and isinstance(terms.get('source'), str):
                delta.row(new['sources'], terms['source'])
            return delta, 'SocietyJobStarted'
        if verb not in INTRODUCTIONS and verb not in WITHDRAWALS and verb not in ('social_respond', 'society_respond'):
            return None
        if verb == 'social_respond' and terms.get('decision') == 'accept':
            return None  # May transfer assets or create delayed notices through a nested native command.
        society = verb.startswith('society_')
        prefix = 'society' if society else 'social'
        p = (new if society else old)['proposals']
        decision = terms.get('decision')
        if verb in INTRODUCTIONS or decision == 'counter':
            delta.row(p, f'{prefix}-proposal.{len(p)+1}')
        if verb not in INTRODUCTIONS and isinstance(terms.get('proposal'), str):
            delta.row(p, terms['proposal'])
        if society and decision == 'accept':
            agreements = new['agreements']
            delta.row(agreements, f'society-agreement.{len(agreements)+1}')
        event = INTRODUCTIONS.get(verb) or WITHDRAWALS.get(verb)
        if event is None:
            event = ('Society' if society else 'Social') + ('Proposed' if decision == 'counter' else 'Responded')
        return delta, event

    def _validate_delta(self, delta, expected, cid, actor, verb, reference):
        s = self.state
        if len(s['events']) != delta.events+1 or s['sequence'] != delta.sequence+1:
            raise ValueError('command event extent')
        event = s['events'][-1]
        if (event['sequence'], event['at'], event['kind'], event['actor'], event.get('command_id')) != (
            s['sequence'], s['now'], expected, actor, cid,
        ):
            raise ValueError('command event origin')
        if expected in INFO_EVENTS.values():
            if event['other'] == actor or event['other'] not in s['actors']:
                raise ValueError('message participants')
            old = s['social_v54']
            if verb in ('claim', 'inform'):
                row = old['evidence'][-1]
                if (row['id'], row['subject'], row['to'], row['topic'], row['value'], row['at']) != (
                    reference, actor, event['other'], event['topic'], event['value'], s['now'],
                ):
                    raise ValueError('message evidence origin')
            elif verb == 'end_contact' and old['ended_contacts'][-1] != [actor, event['other']]:
                raise ValueError('contact change origin')
        elif verb in ('travel', 'gather'):
            job = s['social_v55']['jobs'][actor]
            if job != event['job'] or job['id'] != reference or job['due'] != s['now']+300:
                raise ValueError('job origin')
            if verb == 'gather':
                source = s['social_v55']['sources'][job['terms']['source']]
                if not (0 <= source['stock'] <= source['capacity']
                        and source['stock'] == source['initial']+source['regenerated']-source['overflow']-source['withdrawn']):
                    raise ValueError('source conservation')
        else:
            store = s['social_v55' if verb.startswith('society_') else 'social_v54']
            proposal = store['proposals'][reference]
            if event['proposal'] != reference or {actor, event['other']} != set(proposal['roles'].values()):
                raise ValueError('proposal event link')
            if expected.endswith('Proposed'):
                if proposal['author'] != actor or proposal['status'] != 'open' or proposal['created'] != s['now']:
                    raise ValueError('proposal publication')
                if proposal['parent'] and store['proposals'][proposal['parent']]['status'] != 'superseded':
                    raise ValueError('counter link')
            elif proposal['status'] == 'accepted':
                agreement = store['agreements'][proposal['agreement']]
                if (agreement['proposal'] != reference or agreement['ready'] or agreement['status'] != 'accepted'
                        or agreement['roles'] != proposal['roles'] or agreement['terms'] != proposal['terms']):
                    raise ValueError('agreement consent')
            elif proposal['responded_at'] != s['now'] or proposal['response_command'] != cid:
                raise ValueError('proposal response')

    def command(self, cid, actor, verb, **terms):
        with self._lock:
            if not isinstance(cid, str) or not cid or len(cid) > 256:
                raise ValueError('command identity')
            request = dict(actor=actor, verb=verb, terms=deepcopy(terms))
            previous = self.state['receipts'].get(cid)
            if previous is not None:
                if previous['request'] != request:
                    raise ValueError('command id reused with different payload')
                return deepcopy(previous['receipt'])
            if not isinstance(actor, str) or not isinstance(verb, str):
                raise ValueError('command actor/verb')
            started = perf_counter()
            fast = self._prepare_delta(cid, actor, verb, terms)
            if fast is None:
                return super().command(cid, actor, verb, **terms)
            self._profile('delta_backup_ms', started)
            delta, expected = fast
            self._pending_command = (cid, actor, verb, request['terms'])
            try:
                reference = self._apply(actor, verb, request['terms'])
                receipt = dict(accepted=True, reason='', reference=reference, command_id=cid)
                self.state['receipts'][cid] = dict(request=request, receipt=receipt, at=self.state['now'])
                started = perf_counter()
                self._validate_delta(delta, expected, cid, actor, verb, reference)
                self._profile('delta_validation_ms', started)
                self._since_audit += 1
                if self._since_audit >= AUDIT_INTERVAL:
                    self.validate()
            except Rejected as error:
                delta.rollback()
                receipt = dict(accepted=False, reason=str(error), reference=None, command_id=cid)
                self.state['receipts'][cid] = dict(request=request, receipt=receipt, at=self.state['now'])
            except BaseException:
                delta.rollback()
                raise
            finally:
                self._pending_command = None
            return deepcopy(receipt)

    def validate(self):
        with self._lock:
            super().validate()
            self._since_audit = 0

    def advance(self, seconds):
        with self._lock:
            return super().advance(seconds)

    def observe(self, actor):
        with self._lock:
            return super().observe(actor)

    def dump(self):
        with self._lock:
            self.validate()
            return super().dump()

    def restore(self, text):
        with self._lock:
            super().restore(text)
            self._since_audit = 0
