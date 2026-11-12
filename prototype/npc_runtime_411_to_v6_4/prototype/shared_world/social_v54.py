"""Bounded, personal social contracts on the existing authoritative world.

No separate clock, inventories, teaching simulator or reputation authority.
Native child commands have ordinary receipts; their parent social command is
recorded separately, so the frozen native provenance checks remain effective.
"""
from copy import deepcopy
from collections import Counter
import hashlib
import json

from .g1_execution import integer, need, Rejected
from .open_social import OpenWorld

SCHEMA = 'social-v54/1'
DAY = 86400
MAX_DURATION = 360 * DAY
TOPICS = {'money', 'inventory', 'skills', 'work'}
KINDS = {'gift', 'barter', 'loan', 'borrow', 'extend', 'service', 'help',
         'permission', 'resource_use', 'compensation', 'settlement'}
VERBS = {'social_propose', 'social_respond', 'repay', 'service_work',
         'inquire', 'inform', 'claim', 'refuse', 'apology', 'thanks', 'end_contact', 'remind',
         'withdraw_proposal', 'cancel_service'}


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


class SocialWorld(OpenWorld):
    def __init__(self, state, native=None):
        super().__init__(state, native)

    @classmethod
    def fixture(cls, count=8, seed=1, **kwargs):
        kwargs.setdefault('owner', 'actor.2' if count > 2 else 'actor.0')
        base = OpenWorld.fixture(count=count, seed=seed, **kwargs)
        # Explicit finite pre-T0 industrial stocks; never replenish on demand.
        base._fund(kwargs.get('maker', 'actor.1'), 'res.clean_water', 20)
        s = base.state
        for i in range(0, count - 1, 2):
            delta = 32 + seed % 3
            s['actors'][f'actor.{i}']['money'] -= delta
            s['actors'][f'actor.{i+1}']['money'] += delta
        # Preserve the two professional benchmark holdings; other pairs have
        # complementary finite material needs, without fabricating past deals.
        for i in range(2, count - 1, 2):
            s['lots'][f'medium.{i}']['quantity'] = 0
            s['lots'][f'medium.{i+1}']['quantity'] = 8
        c = s['continuation']
        c['initial']['money'] = {a: p['money'] for a, p in s['actors'].items()}
        # The native initial declaration uses its original JSON encoding.
        c['initial_sha256'] = hashlib.sha256(json.dumps(c['initial'], sort_keys=True).encode()).hexdigest()
        s['social_v54'] = dict(schema=SCHEMA, proposals={}, obligations={}, evidence=[],
            ended_contacts=[], initial=dict(at=s['now'], money=dict(c['initial']['money']),
            origin='finite declared T0 holdings and existing native professional skills; no invented social history'))
        return cls(s, base.native)

    def restore(self, text):
        self.state = type(self)(json.loads(text), self.native).state

    def command(self, cid, actor, verb, **terms):
        # Request payloads become immutable authoritative receipt history.
        return super().command(cid, actor, verb, **deepcopy(terms))

    def _counterparty(self, actor, other, contact=True):
        people = self.state['actors']
        need(isinstance(other, str) and other in people and other != actor
             and people[other]['alive'], 'counterparty_unavailable')
        if contact:
            need(not any({actor, other} == set(pair) for pair in
                         self.state['social_v54']['ended_contacts']), 'contact_ended')

    def _personal(self, actor, topic):
        s = self.state
        if topic == 'money':
            return s['actors'][actor]['money']
        if topic == 'inventory':
            return [dict(id=l['id'], item=l['item'], quantity=l['quantity'])
                    for _, l in sorted(s['lots'].items()) if l['owner'] == actor]
        if topic == 'skills':
            return dict(recipes=list(s['actors'][actor]['supply_recipes']),
                        role=s['actors'][actor]['supply_role'])
        jobs = [store['jobs'][actor] for store in (s['supply'], s['preparation'],
                s['continuation'], s['practice'], s['information']) if actor in store['jobs']]
        return [dict(id=j['id'], verb=j.get('verb', 'reading'), started=j['started'], due=j['due'])
                for j in jobs]

    def _emit(self, kind, actor, other=None, **fields):
        if self._pending_command is not None:
            fields['command_id'] = self._pending_command[0]
        self._event('Social' + kind, actor, other, **deepcopy(fields))
        return f'social-event.{self.state["sequence"]}'

    def _inquiry(self, key, actor, other, topic=None):
        need(isinstance(key, str) and key.startswith('social-event.'), 'inquiry_unavailable')
        suffix = key[len('social-event.'):]
        need(suffix.isdigit() and integer(int(suffix), 1, len(self.state['events'])), 'inquiry_unavailable')
        e = self.state['events'][int(suffix)-1]
        need(e['kind'] == 'SocialInquiry' and (e['actor'], e['other']) == (other, actor)
             and (topic is None or e['topic'] == topic), 'inquiry_unavailable')
        need(not any(v['kind'] in ('SocialInformed', 'SocialRefused') and v.get('inquiry') == key
                     for v in self.state['events']), 'inquiry_already_answered')

    def _terms(self, kind, terms):
        need(kind in KINDS and isinstance(terms, dict), 'social_terms')
        t = terms
        if kind == 'gift':
            if set(t) == {'amount'}:
                need(integer(t['amount'], 1, 10000), 'money_terms')
            else:
                self._basket([t])
        elif kind == 'barter':
            need(set(t) == {'give', 'take'}, 'barter_terms')
            self._basket(t['give']); self._basket(t['take'])
            need(not ({r['lot'] for r in t['give']} & {r['lot'] for r in t['take']}), 'barter_same_lot')
        elif kind in ('loan', 'borrow'):
            need(set(t) == {'amount', 'duration'} and integer(t['amount'], 1, 10000), 'loan_terms')
        elif kind == 'extend':
            need(set(t) == {'obligation', 'duration'} and isinstance(t['obligation'], str), 'extension_terms')
        elif kind in ('settlement', 'compensation'):
            need(set(t) == {'obligation', 'amount'} and isinstance(t['obligation'], str)
                 and integer(t['amount'], 1, 10000), 'settlement_terms')
        elif kind in ('service', 'help'):
            required = {'recipe', 'heat', 'duration'} | ({'fee'} if kind == 'service' else set())
            need(set(t) == required and isinstance(t.get('recipe'), str)
                 and t['recipe'] in self.rules.recipes and t.get('heat') in ('stove', 'controlled')
                 and integer(t.get('fee', 0), 0, 10000), 'service_terms')
            seconds = int(self.rules.recipes[t['recipe']]['work_hours'] * 3600)
            seconds += self.rules.flame['preparation_s'] if t['heat'] == 'controlled' else 0
            need(integer(t['duration'], seconds, MAX_DURATION), 'service_duration')
        else:
            need(set(t) == {'copy', 'seconds', 'price', 'duration'} and isinstance(t['copy'], str)
                 and t['copy'] in self.state['continuation']['copies']
                 and integer(t['seconds'], 1, 8 * 3600) and integer(t['price'], 0, 10000), 'permission_terms')
        if 'duration' in t:
            need(integer(t['duration'], 1, MAX_DURATION), 'duration_terms')

    @staticmethod
    def _basket(rows):
        need(isinstance(rows, list) and 1 <= len(rows) <= 8, 'basket_terms')
        seen = set()
        for row in rows:
            need(isinstance(row, dict) and set(row) == {'lot', 'quantity'}
                 and isinstance(row['lot'], str) and integer(row['quantity'], 1, 1000000)
                 and row['lot'] not in seen, 'basket_terms')
            seen.add(row['lot'])

    def _stock(self, actor, rows):
        for row in rows:
            l = self.state['lots'].get(row['lot'])
            need(l is not None and l['owner'] == actor and l['quantity'] >= row['quantity'], 'stock_changed')

    def _transfer(self, actor, other, rows, reference):
        self._stock(actor, rows)
        for row in rows:
            l = self.state['lots'][row['lot']]
            if row['quantity'] == l['quantity']:
                l['owner'] = other
                key = l['id']
            else:
                key = f'social-lot.{self.state["sequence"]+1}'
                part = deepcopy(l)
                part.update(id=key, owner=other, quantity=row['quantity'])
                l['quantity'] -= row['quantity']
                self.state['lots'][key] = part
            self._emit('Transfer', actor, other, reference=reference, lot=key,
                       source=row['lot'], item=l['item'], quantity=row['quantity'])

    def _pay(self, actor, other, amount, reference):
        need(integer(amount, 1, 10000), 'money_terms')
        people = self.state['actors']
        need(people[actor]['money'] >= amount, 'insufficient_money')
        # Existing reading reservations must remain spendable until settlement.
        reserved = sum(j['price'] for j in self.state['continuation']['jobs'].values()
                       if j['actor'] == actor)
        need(people[actor]['money'] - amount >= reserved, 'reading_funds_reserved')
        people[actor]['money'] -= amount
        people[other]['money'] += amount
        # Frozen continuation reconstructs all money from Traded/ReadingEnded.
        # This is an explicitly typed money-only settlement, no invented goods.
        self._event('Traded', actor, other, offer=None, item=None, quantity=0,
                    money=amount, social_settlement=reference)
        self._emit('Paid', actor, other, reference=reference, amount=amount)

    def _debt(self, key, actor):
        need(isinstance(key, str), 'obligation_unavailable')
        o = self.state['social_v54']['obligations'].get(key)
        need(o is not None and actor in (o['creditor'], o['debtor']), 'obligation_unavailable')
        return o

    def _check_roles(self, p):
        a, b, t, kind = p['roles']['initiator'], p['roles']['recipient'], p['terms'], p['kind']
        if kind == 'gift' and 'lot' in t:
            self._stock(a, [t])
        elif kind == 'barter':
            self._stock(a, t['give']); self._stock(b, t['take'])
        elif kind in ('extend', 'settlement', 'compensation'):
            o = self._debt(t['obligation'], a)
            need({a, b} == {o['creditor'], o['debtor']} and o['remaining'] > 0,
                 'obligation_not_payable')
            if kind == 'extend':
                need(self.state['now'] + t['duration'] > o['due'], 'extension_must_increase_due')
            else:
                need(a == o['debtor'] and t['amount'] <= o['remaining'], 'settlement_terms')
        elif kind in ('service', 'help'):
            need(t['recipe'] in self.state['actors'][b]['supply_recipes'], 'worker_recipe_unlearned')
        elif kind in ('permission', 'resource_use'):
            book = self.state['continuation']['copies'][t['copy']]
            need(book['owner'] == b and a != b, 'resource_not_owned')

    def _propose54(self, actor, other, kind, terms, expires, parent=None):
        rows = self.state['social_v54']['proposals']
        key = f'social-proposal.{len(rows)+1}'
        roles = dict(initiator=actor, recipient=other) if parent is None else deepcopy(parent['roles'])
        p = dict(id=key, author=actor, to=other, kind=kind, terms=deepcopy(terms),
                 roles=roles, version=1 if parent is None else parent['version']+1,
                 parent=None if parent is None else parent['id'], created=self.state['now'],
                 expires=expires, status='open', obligation=None, result=None,
                 command_id=self._pending_command[0])
        self._check_roles(p)
        need(not any(r['status'] == 'open' and r['expires'] > self.state['now'] and
                     r['roles'] == roles and r['kind'] == kind and r['terms'] == terms
                     for r in rows.values()), 'duplicate_social_proposal')
        rows[key] = p
        self._emit('Proposed', actor, other, proposal=key, version=p['version'])
        return key

    def _native_command(self, actor, verb, terms, reference):
        pending = self._pending_command
        cid = 'v54.native.' + _hash([pending[0], reference, actor, verb, terms])
        try:
            receipt = super().command(cid, actor, verb, **terms)
        finally:
            self._pending_command = pending
        need(receipt['accepted'], receipt['reason'])
        return receipt['reference']

    def _new_obligation(self, p, kind, creditor, debtor, remaining):
        store = self.state['social_v54']['obligations']
        key = f'social-obligation.{len(store)+1}'
        row = dict(id=key, proposal=p['id'], kind=kind, creditor=creditor, debtor=debtor,
                   created=self.state['now'], due=self.state['now']+p['terms']['duration'],
                   status='active' if kind == 'loan' else 'accepted', remaining=remaining,
                   paid=0, work=None, outputs=[], completed_at=None, terms=deepcopy(p['terms']))
        store[key] = row
        p['obligation'] = key
        return row

    def _repay(self, actor, o, amount, reference):
        need(actor == o['debtor'] and o['remaining'] > 0 and integer(amount, 1, o['remaining']),
             'repayment_terms')
        need(self.state['actors'][o['creditor']]['alive'], 'counterparty_unavailable')
        self._pay(actor, o['creditor'], amount, reference)
        o['remaining'] -= amount
        o['paid'] += amount
        if o['remaining'] == 0:
            o['status'] = 'settled'
        self._emit('Repaid', actor, o['creditor'], obligation=o['id'], amount=amount, payment_reference=reference)

    def _accept54(self, p):
        a, b = p['roles']['initiator'], p['roles']['recipient']
        t, kind, key = p['terms'], p['kind'], p['id']
        self._check_roles(p)
        if kind == 'gift':
            if 'amount' in t:
                self._pay(a, b, t['amount'], key)
            else:
                self._transfer(a, b, [t], key)
        elif kind == 'barter':
            self._transfer(a, b, t['give'], key)
            self._transfer(b, a, t['take'], key)
        elif kind in ('loan', 'borrow'):
            lender, borrower = (a, b) if kind == 'loan' else (b, a)
            self._pay(lender, borrower, t['amount'], key)
            self._new_obligation(p, 'loan', lender, borrower, t['amount'])
        elif kind == 'extend':
            o = self._debt(t['obligation'], a)
            o['due'] = self.state['now'] + t['duration']
            o['status'] = 'active' if o['kind'] == 'loan' else 'completed'
            p['obligation'] = o['id']
            self._emit('Extended', a, b, obligation=o['id'], due=o['due'])
        elif kind in ('compensation', 'settlement'):
            o = self._debt(t['obligation'], a)
            self._repay(a, o, t['amount'], key)
            p['obligation'] = o['id']
        elif kind in ('service', 'help'):
            self._new_obligation(p, 'service', b, a, 0)
        else:
            # Classify the grant before the native command synchronizes its
            # notices. Waiting until it returns would already broadcast it.
            p['result'] = f'access.{len(self.state["practice"]["access"])+1}'
            result = self._native_command(b, 'grant_access',
                dict(copy=t['copy'], price=t['price'], expires=self.state['now']+t['duration']), key)
            need(result == p['result'], 'native_access_identity')

    def _apply(self, actor, verb, terms):
        # Private permission uses the existing executable reading mechanism.
        if verb == 'use_access' and isinstance(terms.get('access'), str):
            for p in self.state['social_v54']['proposals'].values():
                if p['result'] == terms['access'] and p['kind'] in ('permission', 'resource_use'):
                    need(actor == p['roles']['initiator'] and terms.get('seconds') == p['terms']['seconds'],
                         'personal_permission_only')
        if verb not in VERBS:
            result = super()._apply(actor, verb, terms)
            self._sync_services()
            return result
        need(actor in self.state['actors'] and self.state['actors'][actor]['alive'], 'actor_unavailable')
        s, social = self.state, self.state['social_v54']
        if verb == 'social_propose':
            need(set(terms) == {'to', 'kind', 'terms', 'ttl'} and isinstance(terms['kind'], str)
                 and integer(terms['ttl'], 1, 7*DAY), 'proposal_terms')
            self._counterparty(actor, terms['to'])
            self._terms(terms['kind'], terms['terms'])
            return self._propose54(actor, terms['to'], terms['kind'], terms['terms'], s['now']+terms['ttl'])
        if verb == 'withdraw_proposal':
            need(set(terms) == {'proposal', 'version'} and isinstance(terms['proposal'], str)
                 and integer(terms['version'], 1), 'withdrawal_terms')
            p = social['proposals'].get(terms['proposal'])
            need(p is not None and p['author'] == actor and p['version'] == terms['version']
                 and p['status'] == 'open' and p['expires'] > s['now'], 'proposal_unavailable')
            p.update(status='withdrawn', responded_at=s['now'], response_command=self._pending_command[0])
            self._emit('Withdrawn', actor, p['to'], proposal=p['id'], version=p['version'])
            return p['id']
        if verb == 'social_respond':
            need(set(terms) <= {'proposal', 'version', 'decision', 'terms'}
                 and {'proposal', 'version', 'decision'} <= set(terms)
                 and isinstance(terms['proposal'], str) and integer(terms['version'], 1)
                 and terms['decision'] in ('accept', 'decline', 'counter'), 'response_terms')
            p = social['proposals'].get(terms['proposal'])
            need(p is not None and p['to'] == actor and p['status'] == 'open'
                 and p['version'] == terms['version'] and s['now'] < p['expires'], 'proposal_unavailable')
            self._counterparty(actor, p['author'])
            decision = terms['decision']
            if decision == 'counter':
                need('terms' in terms and terms['terms'] != p['terms'], 'counter_terms')
                self._terms(p['kind'], terms['terms'])
                p['status'] = 'superseded'
                return self._propose54(actor, p['author'], p['kind'], terms['terms'], p['expires'], p)
            need('terms' not in terms, 'response_terms')
            if decision == 'accept':
                self._accept54(p)
            p['status'] = 'accepted' if decision == 'accept' else 'declined'
            p['responded_at'] = s['now']
            p['response_command'] = self._pending_command[0]
            self._emit('Responded', actor, p['author'], proposal=p['id'], decision=decision, version=p['version'])
            return p['id']
        if verb in ('repay', 'service_work', 'remind', 'cancel_service'):
            need(set(terms) == ({'obligation', 'amount'} if verb == 'repay' else {'obligation'}), 'obligation_terms')
            o = self._debt(terms['obligation'], actor)
            if verb == 'repay':
                self._repay(actor, o, terms['amount'], o['id'])
            elif verb == 'remind':
                other = o['creditor'] if actor == o['debtor'] else o['debtor']
                self._counterparty(actor, other)
                need(o['status'] != 'settled', 'obligation_settled')
                self._emit('Reminder', actor, other, obligation=o['id'], remaining=o['remaining'])
            elif verb == 'cancel_service':
                need(o['kind'] == 'service' and o['creditor'] == actor and o['status'] == 'accepted'
                     and o['work'] is None, 'service_not_cancellable')
                o['status'] = 'cancelled'
                self._emit('ServiceCancelled', actor, o['debtor'], obligation=o['id'])
            else:
                need(o['kind'] == 'service' and o['creditor'] == actor and o['status'] == 'accepted',
                     'service_not_startable')
                t = o['terms']
                seconds = int(self.rules.recipes[t['recipe']]['work_hours']*3600)
                seconds += self.rules.flame['preparation_s'] if t['heat'] == 'controlled' else 0
                need(s['now']+seconds <= o['due'] and s['actors'][o['debtor']]['alive'], 'service_deadline')
                o['work'] = self._native_command(actor, 'make', dict(recipe=t['recipe'], heat=t['heat']), o['id'])
                o['status'] = 'working'
                self._emit('WorkStarted', actor, o['debtor'], obligation=o['id'], work=o['work'])
            return o['id']
        other = terms.get('to')
        self._counterparty(actor, other)
        if verb in ('apology', 'thanks', 'end_contact'):
            need(set(terms) == {'to'}, 'contact_terms')
            if verb == 'end_contact':
                social['ended_contacts'].append([actor, other])
            return self._emit({'apology': 'Apology', 'thanks': 'Thanks', 'end_contact': 'ContactEnded'}[verb], actor, other)
        if verb == 'refuse':
            need(set(terms) == {'to', 'inquiry'}, 'refusal_terms')
            self._inquiry(terms['inquiry'], actor, other)
            return self._emit('Refused', actor, other, inquiry=terms['inquiry'])
        if verb == 'claim':
            need(set(terms) == {'to', 'topic', 'value'} and isinstance(terms['topic'], str)
                 and terms['topic'] in TOPICS, 'claim_terms')
            self._claim_value(terms['topic'], terms['value'])
            value, topic = deepcopy(terms['value']), terms['topic']
            key = self._emit('Claimed', actor, other, topic=topic, value=value)
            social['evidence'].append(dict(id=key, subject=actor, to=other, topic=topic,
                value=value, at=s['now'], source='speaker_claim'))
            return key
        need(set(terms) <= {'to', 'topic', 'inquiry'} and {'to', 'topic'} <= set(terms)
             and isinstance(terms['topic'], str) and terms['topic'] in TOPICS, 'information_terms')
        topic = terms['topic']
        if verb == 'inquire':
            need('inquiry' not in terms, 'information_terms')
            return self._emit('Inquiry', actor, other, topic=topic)
        if 'inquiry' in terms:
            self._inquiry(terms['inquiry'], actor, other, topic)
        value = self._personal(actor, topic)
        key = self._emit('Informed', actor, other, topic=topic, value=value, inquiry=terms.get('inquiry'))
        social['evidence'].append(dict(id=key, subject=actor, to=other, topic=topic,
            value=deepcopy(value), at=s['now'], source='verified_personal_snapshot'))
        return key

    def _claim_value(self, topic, value):
        if topic == 'money':
            need(integer(value, 0, 1000000), 'claim_money')
        elif topic == 'skills':
            need(isinstance(value, dict) and set(value) == {'recipes', 'role'}
                 and isinstance(value['recipes'], list) and len(value['recipes']) <= 2
                 and all(isinstance(r, str) and r in self.rules.recipes for r in value['recipes'])
                 and value['role'] in ('consumer', 'grower', 'maker'), 'claim_skills')
        elif topic == 'inventory':
            need(isinstance(value, list) and len(value) <= 32, 'claim_inventory')
            for row in value:
                need(isinstance(row, dict) and {'item', 'quantity'} <= set(row)
                     and set(row) <= {'id', 'item', 'quantity'} and isinstance(row['item'], str)
                     and row['item'] in self.rules.items and integer(row['quantity'], 0, 1000000)
                     and ('id' not in row or isinstance(row['id'], str) and 0 < len(row['id']) <= 128), 'claim_inventory')
        else:
            need(isinstance(value, list) and len(value) <= 8, 'claim_work')
            for row in value:
                need(isinstance(row, dict) and {'verb', 'started', 'due'} <= set(row)
                     and set(row) <= {'id', 'verb', 'started', 'due'}
                     and row['verb'] in ('make', 'tend', 'harvest', 'sow', 'draw_water', 'reading',
                                         'cultivate', 'train_control', 'breathe', 'read_label', 'practice_foundation')
                     and integer(row['started']) and integer(row['due'], row['started']+1)
                     and ('id' not in row or isinstance(row['id'], str) and 0 < len(row['id']) <= 128), 'claim_work')

    def _sync_services(self):
        s = self.state
        for o in s['social_v54']['obligations'].values():
            if o['kind'] != 'service' or o['status'] != 'working':
                continue
            job = s['supply']['history'].get(o['work'])
            if job is None:
                continue
            worker, client = o['creditor'], o['debtor']
            if job['outcome'] == 'completed' and s['actors'][client]['alive']:
                outputs = [dict(lot=e['lot'], quantity=e['quantity']) for e in s['events']
                           if e['kind'] == 'SupplyProduced' and e['origin'] == o['work']]
                if outputs:
                    self._transfer(worker, client, outputs, o['id'])
                    o['outputs'] = outputs
                    o['completed_at'] = s['now']
                    o['remaining'] = o['terms'].get('fee', 0)
                    o['status'] = 'completed' if o['remaining'] else 'settled'
                    self._emit('WorkCompleted', worker, client, obligation=o['id'], work=o['work'], fee=o['remaining'])
                    continue
            o['status'] = 'failed'
            self._emit('WorkFailed', worker, client, obligation=o['id'], work=o['work'], outcome=job['outcome'])

    def _extra_boundaries(self):
        dates = list(super()._extra_boundaries())
        if 'social_v54' not in self.state:
            return dates
        social, now = self.state['social_v54'], self.state['now']
        dates += [p['expires'] for p in social['proposals'].values() if p['status'] == 'open' and p['expires'] > now]
        dates += [o['due'] for o in social['obligations'].values()
                  if o['status'] in ('active', 'accepted', 'working', 'completed') and o['due'] > now]
        return dates

    def _boundary(self):
        super()._boundary()
        self._sync_services()
        social, now = self.state['social_v54'], self.state['now']
        for p in social['proposals'].values():
            if p['status'] == 'open' and p['expires'] <= now:
                p['status'] = 'expired'
                self._emit('Expired', p['author'], p['to'], proposal=p['id'])
        for o in social['obligations'].values():
            if o['status'] in ('active', 'accepted', 'completed') and o['due'] <= now:
                o['status'] = 'overdue'
                self._emit('Overdue', o['creditor'], o['debtor'], obligation=o['id'], remaining=o['remaining'])

    def _private_access(self):
        return {p['result']: p for p in self.state['social_v54']['proposals'].values()
                if p['kind'] in ('permission', 'resource_use') and p['result'] is not None}

    def _payload(self, event, public_copies):
        private = self._private_access()
        private_uses = {u['offer']: u for u in self.state['practice']['uses'].values() if u['access'] in private}
        return self._permission_payload(event, public_copies, private, private_uses)

    def _permission_payload(self, event, public_copies, private, private_uses):
        if event['kind'] in ('AccessGranted', 'AccessRevoked') and event['access'] in private:
            p = private[event['access']]
            access = self.state['practice']['access'][event['access']]
            payload = (dict(kind='access_offer', access=access['id'], copy=access['copy'],
                            owner=access['owner'], price=access['price'])
                       if event['kind'] == 'AccessGranted' else dict(kind='access_closed', access=access['id']))
            return payload, sorted(p['roles'].values())
        if event['kind'] in ('ReadingOffered', 'ReadingWithdrawn') and event['offer'] in private_uses:
            return None, None
        if event['kind'] == 'ReadingEnded':
            job = self.state['continuation']['history'][event['work']]
            use = private_uses.get(job['offer'])
            if use is not None:
                p = private[use['access']]
                return dict(kind='copy_available', copy=job['copy'], owner=job['owner']), sorted(p['roles'].values())
        return super()._payload(event, public_copies)

    def _notice_sources(self):
        # A private grant/use never publishes the copy for later broadcasts.
        # Explicit legacy public grants and posted reading offers still do.
        s, public = self.state, set()
        private = self._private_access()
        private_uses = {u['offer']: u for u in s['practice']['uses'].values() if u['access'] in private}
        for e in s['events']:
            if e['kind'] == 'ReadingOffered' and e['offer'] not in private_uses:
                public.add(s['continuation']['offers'][e['offer']]['copy'])
            if e['kind'] == 'AccessGranted' and e['access'] not in private:
                public.add(s['practice']['access'][e['access']]['copy'])
            if e['sequence'] <= s['responsive']['initial']['sequence']:
                continue
            payload, targets = self._permission_payload(e, public, private, private_uses)
            if payload is not None:
                yield e, payload, targets or s['responsive']['initial']['actors']

    def observe(self, actor):
        view = super().observe(actor)
        social = self.state['social_v54']
        proposals = [deepcopy(p) for p in social['proposals'].values() if actor in (p['author'], p['to'])]
        for p in proposals:
            p.pop('command_id', None); p.pop('response_command', None)
        obligations = [deepcopy(o) for o in social['obligations'].values() if actor in (o['creditor'], o['debtor'])]
        private_access = self._private_access()
        view['practice']['access'] = [a for a in view['practice']['access']
            if a['id'] not in private_access or actor in private_access[a['id']]['roles'].values()]
        jobs = self.state['supply']['jobs']
        work = [dict(obligation=o['id'], **{k: jobs[actor][k] for k in ('id', 'started', 'due', 'work_s')})
                for o in obligations if o['creditor'] == actor and o['status'] == 'working' and actor in jobs]
        view['interactions'] = dict(schema=SCHEMA, proposals=proposals, obligations=obligations,
            evidence=deepcopy([e for e in social['evidence'] if actor in (e['subject'], e['to'])]),
            events=[{k: deepcopy(v) for k, v in e.items() if k != 'command_id'}
                    for e in view['events'] if e['kind'].startswith('Social')], work=work,
            ended_contacts=deepcopy([pair for pair in social['ended_contacts'] if actor in pair]))
        self.state['actors'][actor]['K'] = deepcopy(view)
        return view

    def validate(self):
        super().validate()
        try:
            self._validate54()
        except (KeyError, TypeError, Rejected, IndexError) as error:
            raise ValueError('social save fields: ' + str(error)) from error

    def _validate54(self):
        s = self.state
        social = s['social_v54']
        def check(condition, reason):
            if not condition:
                raise ValueError('social save ' + reason)
        check(social['schema'] == SCHEMA, 'schema')
        check(social['initial']['at'] == s['supply']['t0']
              and social['initial']['money'] == s['continuation']['initial']['money'], 'initial declaration')
        proposals, obligations = social['proposals'], social['obligations']
        superseded = set()
        for index, p in enumerate(proposals.values(), 1):
            check(p['id'] == f'social-proposal.{index}' and proposals[p['id']] == p, 'proposal identity')
            check(p['author'] in s['actors'] and p['to'] in s['actors'] and p['author'] != p['to'], 'participants')
            check(set(p['roles']) == {'initiator', 'recipient'} and set(p['roles'].values()) == {p['author'], p['to']}, 'roles')
            self._terms(p['kind'], p['terms'])
            check(integer(p['created'], social['initial']['at'], s['now']) and
                  integer(p['expires'], p['created']+1, p['created']+7*DAY), 'proposal time')
            check(p['status'] in ('open', 'accepted', 'declined', 'superseded', 'expired', 'withdrawn'), 'proposal status')
            if p['parent'] is None:
                check(p['version'] == 1 and p['roles'] == dict(initiator=p['author'], recipient=p['to']), 'initial consent')
                request = dict(to=p['to'], kind=p['kind'], terms=p['terms'], ttl=p['expires']-p['created'])
                verb = 'social_propose'
            else:
                parent = proposals[p['parent']]
                check(p['parent'] not in superseded and parent['status'] == 'superseded'
                      and parent['roles'] == p['roles'] and parent['kind'] == p['kind']
                      and parent['expires'] == p['expires'] and parent['terms'] != p['terms']
                      and (p['author'], p['to']) == (parent['to'], parent['author'])
                      and integer(p['version'], 2) and p['version'] == parent['version']+1
                      and int(parent['id'].split('.')[-1]) < index, 'counter consent')
                superseded.add(p['parent'])
                request = dict(proposal=parent['id'], version=parent['version'], decision='counter', terms=p['terms'])
                verb = 'social_respond'
            self._command_origin(p['command_id'], p['author'], (verb,), request, p['id'], p['created'])
            if p['status'] in ('accepted', 'declined'):
                decision = 'accept' if p['status'] == 'accepted' else 'decline'
                self._command_origin(p['response_command'], p['to'], ('social_respond',),
                    dict(proposal=p['id'], version=p['version'], decision=decision), p['id'], p['responded_at'])
                check(p['responded_at'] < p['expires'], 'expired consent')
                if p['status'] == 'accepted' and p['kind'] in ('loan', 'borrow', 'service', 'help'):
                    check(p['obligation'] in obligations and obligations[p['obligation']]['proposal'] == p['id'], 'accepted obligation exists')
                if p['status'] == 'accepted' and p['kind'] in ('permission', 'resource_use'):
                    access = s['practice']['access'].get(p['result'])
                    check(access is not None and access['owner'] == p['roles']['recipient']
                          and access['copy'] == p['terms']['copy'] and access['price'] == p['terms']['price']
                          and access['posted'] == p['responded_at']
                          and access['expires'] == p['responded_at'] + p['terms']['duration'], 'native permission grant')
            if p['status'] == 'withdrawn':
                self._command_origin(p['response_command'], p['author'], ('withdraw_proposal',),
                    dict(proposal=p['id'], version=p['version']), p['id'], p['responded_at'])
                check(p['responded_at'] < p['expires'], 'withdrawal time')
            check((p['status'] != 'open' or p['expires'] > s['now']) and
                  (p['status'] != 'expired' or p['expires'] <= s['now']), 'expiry')
        check(superseded == {p['id'] for p in proposals.values() if p['status'] == 'superseded'}, 'counter links')
        events = s['events']
        expected_transfers = []
        for p in proposals.values():
            if p['status'] != 'accepted':
                continue
            a, b, t = p['roles']['initiator'], p['roles']['recipient'], p['terms']
            legs = []
            if p['kind'] == 'gift' and 'lot' in t:
                legs = [(a, b, [t])]
            elif p['kind'] == 'barter':
                legs = [(a, b, t['give']), (b, a, t['take'])]
            for sender, receiver, basket in legs:
                expected_transfers += [(sender, receiver, r['lot'], r['quantity'], p['id'], p['responded_at']) for r in basket]
            if p['kind'] in ('settlement', 'compensation', 'extend'):
                kind = 'SocialExtended' if p['kind'] == 'extend' else 'SocialRepaid'
                matches = [e for e in events if e['kind'] == kind and e.get('command_id') == p['response_command']]
                check(len(matches) == 1 and matches[0]['obligation'] == t['obligation'], 'agreement execution')
        for index, o in enumerate(obligations.values(), 1):
            check(o['id'] == f'social-obligation.{index}' and obligations[o['id']] == o, 'obligation identity')
            p = proposals[o['proposal']]
            check(p['status'] == 'accepted' and p['obligation'] == o['id'] and o['terms'] == p['terms'], 'obligation consent')
            roles = p['roles']
            creditor, debtor = ((roles['initiator'], roles['recipient']) if p['kind'] == 'loan'
                                else (roles['recipient'], roles['initiator']))
            check((o['creditor'], o['debtor']) == (creditor, debtor)
                  and o['kind'] == ('loan' if p['kind'] in ('loan', 'borrow') else 'service')
                  and o['created'] == p['responded_at'], 'obligation roles')
            paid = sum(e['amount'] for e in events if e['kind'] == 'SocialRepaid' and e['obligation'] == o['id'])
            principal = p['terms']['amount'] if o['kind'] == 'loan' else (p['terms'].get('fee', 0) if o['completed_at'] is not None else 0)
            check(integer(o['paid']) and o['paid'] == paid and integer(o['remaining'])
                  and o['remaining'] + paid == principal, 'debt conservation')
            due = o['created'] + p['terms']['duration']
            for e in events:
                if e['kind'] == 'SocialExtended' and e['obligation'] == o['id']:
                    check(e['due'] > due, 'extension direction')
                    due = e['due']
            check(o['due'] == due and o['status'] in ('active', 'accepted', 'working', 'completed', 'settled', 'failed', 'overdue', 'cancelled'), 'due/status')
            if o['status'] == 'settled':
                check(o['remaining'] == 0 and (o['kind'] == 'loan' or o['completed_at'] is not None), 'settled evidence')
            if o['kind'] == 'service' and o['work'] is not None:
                job = s['supply']['history'].get(o['work']) or s['supply']['jobs'].get(creditor)
                check(job is not None and job['id'] == o['work'] and job['actor'] == creditor
                      and job['verb'] == 'make' and job['terms'] == {k: p['terms'][k] for k in ('recipe', 'heat')}, 'native service work')
                if o['completed_at'] is not None:
                    check(job['outcome'] == 'completed' and job['ended'] == o['completed_at'] and bool(o['outputs']), 'service completion')
                    actual_outputs = [dict(lot=e['lot'], quantity=e['quantity']) for e in events
                                      if e['kind'] == 'SupplyProduced' and e['origin'] == o['work']]
                    check(o['outputs'] == actual_outputs, 'native service output quantity')
                    expected_transfers += [(creditor, debtor, r['lot'], r['quantity'], o['id'], o['completed_at']) for r in actual_outputs]
                if o['status'] == 'working':
                    check(job['ended'] is None, 'service ongoing')
                starts = [e for e in events if e['kind'] == 'SocialWorkStarted' and e['obligation'] == o['id']]
                check(len(starts) == 1 and starts[0]['work'] == o['work'] and starts[0]['at'] == job['started'], 'service start evidence')
                start = starts[0]
                self._command_origin(start['command_id'], creditor, ('service_work',), dict(obligation=o['id']), o['id'], start['at'])
            elif o['kind'] == 'service':
                check(o['completed_at'] is None and not o['outputs'] and o['status'] in ('accepted', 'overdue', 'cancelled'), 'service unstarted')
            if o['status'] == 'cancelled':
                cancelled = [e for e in events if e['kind'] == 'SocialServiceCancelled' and e['obligation'] == o['id']]
                check(len(cancelled) == 1, 'service cancellation evidence')
                e = cancelled[0]
                self._command_origin(e['command_id'], creditor, ('cancel_service',), dict(obligation=o['id']), o['id'], e['at'])
        expected = [dict(id=f'social-event.{e["sequence"]}', subject=e['actor'], to=e['other'],
                    topic=e['topic'], value=deepcopy(e['value']), at=e['at'],
                    source='verified_personal_snapshot' if e['kind'] == 'SocialInformed' else 'speaker_claim')
                    for e in events if e['kind'] in ('SocialInformed', 'SocialClaimed')]
        check(social['evidence'] == expected, 'personal evidence origin')
        check(social['ended_contacts'] == [[e['actor'], e['other']] for e in events if e['kind'] == 'SocialContactEnded'], 'contact origin')
        actual_transfers = [(e['actor'], e['other'], e['source'], e['quantity'], e['reference'], e['at'])
                            for e in events if e['kind'] == 'SocialTransfer']
        check(Counter(expected_transfers) == Counter(actual_transfers), 'actual asset delivery')
        # A social split inherits the exact same hidden physical batch data.
        transfers = {e['lot']: e for e in events if e['kind'] == 'SocialTransfer' and e['lot'] != e['source']}
        for key, lot in s['lots'].items():
            if key.startswith('social-lot.'):
                check(key in transfers, 'split origin')
                original = s['lots'][transfers[key]['source']]
                check(all(lot[k] == original[k] for k in ('item', 'effective', 'expires', 'created_at',
                      'potency', 'lineage', 'location', 'label_made_at')), 'split physical inheritance')
        expected_payments = []
        for p in proposals.values():
            if p['status'] != 'accepted':
                continue
            a, b = p['roles']['initiator'], p['roles']['recipient']
            if p['kind'] in ('loan', 'borrow') or p['kind'] == 'gift' and 'amount' in p['terms']:
                payer, payee = (b, a) if p['kind'] == 'borrow' else (a, b)
                expected_payments.append((payer, payee, p['terms']['amount'], p['id'], p['responded_at']))
        repaid_commands = set()
        for e in events:
            if e['kind'] != 'SocialRepaid':
                continue
            o = obligations[e['obligation']]
            check(e['command_id'] not in repaid_commands and (e['actor'], e['other']) == (o['debtor'], o['creditor']), 'repayment consent')
            repaid_commands.add(e['command_id'])
            reference = e['payment_reference']
            if reference == o['id']:
                self._command_origin(e['command_id'], e['actor'], ('repay',),
                    dict(obligation=o['id'], amount=e['amount']), o['id'], e['at'])
            else:
                p = proposals[reference]
                check(p['status'] == 'accepted' and p['kind'] in ('compensation', 'settlement')
                      and p['terms'] == dict(obligation=o['id'], amount=e['amount'])
                      and p['response_command'] == e['command_id'] and p['responded_at'] == e['at'], 'settlement payment')
            expected_payments.append((e['actor'], e['other'], e['amount'], reference, e['at']))
        actual_payments = [(e['actor'], e['other'], e['money'], e['social_settlement'], e['at'])
                           for e in events if e['kind'] == 'Traded' and 'social_settlement' in e]
        check(Counter(expected_payments) == Counter(actual_payments), 'money settlement origin')
        balances = dict(social['initial']['money'])
        for e in events:
            if e['kind'] in ('Traded', 'ReadingEnded'):
                balances[e['actor']] -= e['money']
                balances[e['other']] += e['money']
            if e['kind'] not in ('SocialInformed', 'SocialClaimed'):
                continue
            request = dict(to=e['other'], topic=e['topic'])
            if e['kind'] == 'SocialClaimed':
                self._claim_value(e['topic'], e['value'])
                request['value'] = e['value']
                verb = 'claim'
            else:
                verb = 'inform'
                if e['inquiry'] is not None:
                    request['inquiry'] = e['inquiry']
                if e['topic'] == 'money':
                    check(e['value'] == balances[e['actor']], 'verified historical money')
            self._command_origin(e['command_id'], e['actor'], (verb,), request,
                                 f'social-event.{e["sequence"]}', e['at'])
