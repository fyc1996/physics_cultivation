"""G1 shared domain reference authority; not yet the native500/model adapter.

All mutable assets, people, work, receipts and draws belong to ONE state. Only
observe() publishes personal knowledge. No old early-stage state is converted.
"""
import copy
import json

from .g1_rules import Rules, digest

SCHEMA = 'g1-execution/0.1'
MEDIUM = 'res.medium_g1'
FOCUS = 'res.g1_focus_draught'
GUARD = 'res.g1_channel_guard'
ITEMS = (MEDIUM, FOCUS, GUARD)
SOURCE = 'realm.qi.layer_13'
TARGET = 'realm.foundation.early'
TERMINAL = 'terminal'
ROOM_PHASES = ('settling', 'condensing', 'stabilizing', 'resettling')


class Rejected(Exception):
    pass


def need(condition, reason):
    if not condition:
        raise Rejected(reason)


def integer(value, low=0, high=2**63-1):
    return type(value) is int and low <= value <= high


class World:
    def __init__(self, state, rules=None):
        self.rules = rules or Rules()
        self.state = state
        self.validate()

    @classmethod
    def fixture(cls, count=16, seed=1, rooms=2, world_id='g1-domain-test'):
        if not integer(count, 2, 500) or not integer(seed) or not integer(rooms, 1, count):
            raise ValueError('fixture bounds')
        r = Rules()
        now = 1000*r.year
        state = dict(schema=SCHEMA, content_bindings=r.bindings, world_id=world_id, now=now,
            seed=seed, sequence=0, draw_cursor=0, actors={}, lots={}, offers={}, attempts={},
            receipts={}, events=[], room_capacity=rooms, recovery_capacity=max(1, count//4),
            initial={item: 0 for item in ITEMS}, consumed={item: 0 for item in ITEMS}, money_initial=40*count,
            origin='declared finite T0; learned clear-balance final chapter/control/recovery before T0; no invented interactions',
            additional_trial_binding='method.clear_balance/normal-G1:none-in-this-admitted-reference-slice')
        for i in range(count):
            actor = f'actor.{i}'
            state['actors'][actor] = dict(id=actor, stage=SOURCE, method='method.clear_balance',
                progress=10000, control=80, meridians=100, mana=46, mana_capacity=46,
                chapter_learned=True, recovery_learned=True, alive=True,
                birth_at=now-20*r.year, life_limit_s=r.life['realm.qi'],
                life_debt_s=0, money=40, active_attempt=None, wound=None, K=None)
            # Reference fixtures use the documented meridian80 benchmark. It is
            # actual W, not a diagnosis automatically exported to personal K.
            state['actors'][actor]['meridians'] = 80
            for prefix, item, quantity in [('medium', MEDIUM, 4), ('focus', FOCUS, 1), ('guard', GUARD, 1)]:
                key = f'{prefix}.{i}'
                state['lots'][key] = dict(id=key, owner=actor, item=item, quantity=quantity,
                    effective=True, expires=now+r.medium_shelf_s if item == MEDIUM else None)
                state['initial'][item] += quantity
        return cls(state, r)

    def dump(self):
        return json.dumps(self.state, sort_keys=True, separators=(',', ':'), ensure_ascii=False)

    def restore(self, text):
        # Candidate is fully validated before current state publication.
        candidate = World(json.loads(text), self.rules)
        self.state = candidate.state

    def _event(self, kind, actor, other=None, **fields):
        s = self.state
        s['sequence'] += 1
        s['events'].append(dict(sequence=s['sequence'], at=s['now'], kind=kind,
                                actor=actor, other=other, **fields))

    def _room_count(self):
        return sum(a['phase'] in ROOM_PHASES for a in self.state['attempts'].values())

    def _active(self, actor):
        ref = self.state['actors'][actor]['active_attempt']
        return self.state['attempts'].get(ref)

    def _busy(self, actor):
        a = self._active(actor)
        wound = self.state['actors'][actor]['wound']
        return bool((a and a['phase'] in ROOM_PHASES) or (wound and wound['active']))

    def _consume(self, actor, item, quantity, *, lot_id=None, qualified=False):
        s = self.state
        lots = [v for k, v in sorted(s['lots'].items()) if v['owner'] == actor and v['item'] == item
                and (lot_id is None or k == lot_id)]
        if qualified:
            lots = [v for v in lots if v['effective'] and (v['expires'] is None or v['expires'] > s['now'])]
        need(sum(v['quantity'] for v in lots) >= quantity, 'missing_qualified_inputs' if qualified else 'missing_inputs')
        for lot in lots:
            spent = min(quantity, lot['quantity'])
            lot['quantity'] -= spent
            quantity -= spent
            s['consumed'][item] += spent
            if quantity == 0:
                break

    def _transaction_backup(self):
        return copy.deepcopy(self.state)

    def _resource_ids(self):
        return ITEMS

    def _resource_produced(self):
        return dict.fromkeys(self._resource_ids(), 0)

    def command(self, cid, actor, verb, **terms):
        if not isinstance(cid, str) or not cid or len(cid) > 256:
            raise ValueError('command identity')
        request = dict(actor=actor, verb=verb, terms=terms)
        old = self.state['receipts'].get(cid)
        if old is not None:
            if old['request'] != request:
                raise ValueError('command id reused with different payload')
            return copy.deepcopy(old['receipt'])
        backup = self._transaction_backup()
        try:
            reference = self._apply(actor, verb, terms)
            receipt = dict(accepted=True, reason='', reference=reference)
            self.validate()
        except Rejected as error:
            self.state = backup
            receipt = dict(accepted=False, reason=str(error), reference=None)
        except BaseException:
            self.state = backup
            raise
        self.state['receipts'][cid] = dict(request=request, receipt=receipt, at=self.state['now'])
        return copy.deepcopy(receipt)

    def _apply(self, actor, verb, terms):
        s, r = self.state, self.rules
        need(actor in s['actors'], 'unknown_actor')
        person = s['actors'][actor]
        need(person['alive'], 'actor_dead')
        keys = {'start': {'assistance'}, 'cancel': set(), 'resume': set(), 'recover': set(),
                'pause_recovery': set(), 'sell': {'lot', 'quantity', 'price'}, 'accept': {'offer'}}
        need(verb in keys and set(terms) <= keys[verb], 'unsupported_action_or_terms')
        if verb == 'start':
            need(person['stage'] == SOURCE and person['method'] == 'method.clear_balance', 'unsupported_stage_or_method')
            need(person['active_attempt'] is None and person['wound'] is None, 'unfinished_attempt_or_backlash')
            need(person['progress'] == 10000 and person['chapter_learned'] and
                 person['control'] >= r.gate['control_min'], 'preparation_incomplete')
            # This first slice admits the normal branch only; forced operation
            # requires its own bound training/observations, not a silent success.
            need(person['meridians'] >= r.gate['normal_meridians_min'], 'forced_branch_not_admitted')
            need(self._room_count() < s['room_capacity'], 'environment_full')
            aid = terms.get('assistance')
            need(aid is None or (isinstance(aid, str) and aid in s['lots'] and
                 s['lots'][aid]['owner'] == actor and s['lots'][aid]['quantity'] >= 1 and
                 s['lots'][aid]['item'] in (FOCUS, GUARD)), 'assistance_not_owned')
            self._consume(actor, MEDIUM, r.gate['material_quantity'], qualified=True)
            key = f'attempt.{len(s["attempts"])+1}'
            s['attempts'][key] = dict(id=key, order=len(s['attempts'])+1, actor=actor, phase='settling',
                started=s['now'], due=s['now']+r.gate['settling_days']*r.day,
                selected_lot=aid, effect=None, probability=None, binding=None,
                draw=None, draw_index=None, deadline=None, work_s=0, outcome=None)
            person['active_attempt'] = key
            self._event('SettlingStarted', actor, attempt=key, medium_spent=r.gate['material_quantity'])
            return key
        if verb in ('cancel', 'resume'):
            a = self._active(actor)
            need(a is not None and a['phase'] != TERMINAL, 'no_running_attempt')
            if verb == 'resume':
                need(a['phase'] == 'paused', 'not_paused')
                need(self._room_count() < s['room_capacity'], 'environment_full')
                a['phase'] = 'resettling'
                a['due'] = s['now']+r.gate['resume_overhead_days']*r.day
                self._event('StabilizationResumed', actor, attempt=a['id'])
            elif a['phase'] in ('stabilizing', 'resettling'):
                a['phase'], a['due'] = 'paused', None
                self._event('StabilizationPaused', actor, attempt=a['id'])
            elif a['phase'] == 'settling':
                self._end(a, 'cancelled_before_condensing')
            elif a['phase'] == 'condensing':
                self._backlash(a, guard_allowed=True)
            else:
                need(False, 'already_paused')
            return a['id']
        if verb in ('recover', 'pause_recovery'):
            wound = person['wound']
            need(wound is not None and person['recovery_learned'], 'recovery_unavailable')
            if verb == 'recover':
                need(not self._busy(actor), 'actor_busy')
                need(sum(bool(p['wound'] and p['wound']['active']) for p in s['actors'].values())
                     < s['recovery_capacity'], 'recovery_environment_full')
                wound['active'] = True
            else:
                need(wound['active'], 'not_recovering')
                wound['active'] = False
            self._event('RecoveryStarted' if verb == 'recover' else 'RecoveryPaused', actor, wound=wound['id'])
            return wound['id']
        need(not self._busy(actor), 'actor_busy')
        if verb == 'sell':
            lot = s['lots'].get(terms.get('lot'))
            need(lot is not None and lot['owner'] == actor, 'not_owner')
            quantity, price = terms.get('quantity'), terms.get('price')
            need(integer(quantity, 1, 1000000) and integer(price, 0, 10000) and
                 lot['quantity'] >= quantity, 'sale_terms')
            key = f'offer.{len(s["offers"])+1}'
            s['offers'][key] = dict(id=key, maker=actor, lot=lot['id'], item=lot['item'],
                quantity=quantity, price=price, status='open', taker=None)
            self._event('SalePosted', actor, offer=key)
            return key
        offer = s['offers'].get(terms.get('offer'))
        need(offer is not None and offer['status'] == 'open', 'offer_closed')
        need(offer['maker'] != actor and s['actors'][offer['maker']]['alive'], 'not_counterparty')
        lot = s['lots'][offer['lot']]
        need(lot['owner'] == offer['maker'] and lot['quantity'] >= offer['quantity'], 'seller_stock_changed')
        need(person['money'] >= offer['price'], 'insufficient_money')
        person['money'] -= offer['price']
        s['actors'][offer['maker']]['money'] += offer['price']
        if offer['quantity'] == lot['quantity']:
            lot['owner'] = actor
        else:
            lot['quantity'] -= offer['quantity']
            part = copy.deepcopy(lot)
            part.update(id='lot.split.'+offer['id'], owner=actor, quantity=offer['quantity'])
            s['lots'][part['id']] = part
        offer.update(status='done', taker=actor)
        self._event('Traded', actor, offer['maker'], offer=offer['id'], item=lot['item'],
                    quantity=offer['quantity'], money=offer['price'])
        return offer['id']

    def _end(self, attempt, outcome):
        attempt.update(phase=TERMINAL, due=None, outcome=outcome)
        self.state['actors'][attempt['actor']]['active_attempt'] = None
        self._event('AttemptEnded', attempt['actor'], attempt=attempt['id'], outcome=outcome)

    def _backlash(self, a, guard_allowed=False):
        s, r = self.state, self.rules
        p = s['actors'][a['actor']]
        if p['stage'] == TARGET:
            p.update(stage=SOURCE, mana_capacity=r.stages[SOURCE]['mana_capacity'],
                     life_limit_s=r.life['realm.qi'])
            p['mana'] = min(p['mana'], p['mana_capacity'])
        guarded = guard_allowed and a['effect'] == GUARD
        effect = r.effects[GUARD]
        loss = effect['normal_backlash_loss'] if guarded else r.gate['normal_meridian_loss']
        days = effect['normal_recovery_full_loss_days'] if guarded else r.gate['normal_recovery_days']
        actual = min(p['meridians'], loss)
        p['meridians'] -= actual
        p['progress'] = max(0, p['progress']-r.gate['normal_progress_loss'])
        p['wound'] = dict(id='wound.'+a['id'], loss=actual,
            required_s=(actual*days*r.day+loss-1)//loss, work_s=0, active=False)
        self._event('BacklashReceived', a['actor'], attempt=a['id'], actual_loss=actual)
        self._end(a, 'backlash')

    def _draw(self, index):
        ceiling = 2**256-(2**256 % 1000)
        nonce = 0
        while True:
            value = int(digest([SCHEMA, self.state['seed'], index, nonce]), 16)
            if value < ceiling:
                return value % 1000
            nonce += 1

    def _boundary(self):
        s, r = self.state, self.rules
        # At equal seconds life expiration precedes condensation or healing.
        for _, p in sorted(s['actors'].items()):
            if p['alive'] and s['now'] >= p['birth_at']+p['life_limit_s']-p['life_debt_s']:
                p['alive'] = False
                if p['wound']:
                    p['wound']['active'] = False
                a = self._active(p['id'])
                if a:
                    self._end(a, 'death')
                self._event('Died', p['id'])
        for a in sorted(s['attempts'].values(), key=lambda entry: entry['order']):
            if a['phase'] == TERMINAL:
                continue
            p = s['actors'][a['actor']]
            if a['deadline'] is not None and (s['now'] > a['deadline'] or p['meridians'] < r.gate['meridians_min']):
                self._backlash(a)
                continue
            if a['due'] is None or a['due'] > s['now']:
                continue
            if a['phase'] == 'settling':
                f = r.gate['mana_cost_fraction']
                cost = (p['mana_capacity']*f['numerator']+f['denominator']-1)//f['denominator']
                if p['mana'] < cost:
                    self._end(a, 'condensing_requirements_lost')
                    continue
                effect, bonus = None, 0
                if a['selected_lot'] is not None:
                    lot = s['lots'][a['selected_lot']]
                    # Actual efficacy is checked only by execution; an inert or
                    # expired selected dose is still physically spent.
                    try:
                        self._consume(a['actor'], lot['item'], 1, lot_id=lot['id'])
                    except Rejected:
                        self._end(a, 'selected_assistance_lost')
                        continue
                    if lot['effective'] and (lot['expires'] is None or lot['expires'] > s['now']):
                        effect = lot['item']
                        bonus = r.effects[effect]['residual_bonus_permille']
                p['mana'] -= cost
                binding = dict(control=p['control'], meridians=p['meridians'], forced=False, bonus=bonus)
                a.update(phase='condensing', due=s['now']+r.gate['condensing_days']*r.day,
                    effect=effect, binding=binding, probability=r.chance(**binding))
                self._event('CondensingStarted', a['actor'], attempt=a['id'], mana_spent=cost)
            elif a['phase'] == 'condensing':
                index = s['draw_cursor']
                a.update(draw=self._draw(index), draw_index=index)
                s['draw_cursor'] += 1
                if a['draw'] < a['probability']:
                    p.update(stage=TARGET, mana_capacity=r.stages[TARGET]['mana_capacity'],
                             life_limit_s=r.life['realm.foundation'])
                    a.update(phase='stabilizing', deadline=s['now']+r.gate['stabilization_calendar_limit_days']*r.day,
                             due=s['now']+r.gate['stabilizing_work_days']*r.day)
                    self._event('ProvisionalFoundation', a['actor'], attempt=a['id'])
                else:
                    self._backlash(a, guard_allowed=True)
            elif a['phase'] == 'resettling':
                a.update(phase='stabilizing', due=s['now']+r.gate['stabilizing_work_days']*r.day-a['work_s'])
            elif a['phase'] == 'stabilizing':
                if a['work_s'] != r.gate['stabilizing_work_days']*r.day:
                    raise ValueError('stabilization work is incomplete')
                p['progress'] = 0
                self._event('FoundationStable', a['actor'], attempt=a['id'])
                self._end(a, 'stable')
        for _, p in sorted(s['actors'].items()):
            wound = p['wound']
            if p['alive'] and wound and wound['active'] and wound['work_s'] >= wound['required_s']:
                p['meridians'] += wound['loss']
                p['wound'] = None
                self._event('RecoveryCompleted', p['id'])
            # A collapsed provisional lifespan may already be exhausted.
            if p['alive'] and s['now'] >= p['birth_at']+p['life_limit_s']-p['life_debt_s']:
                p['alive'] = False
                self._event('Died', p['id'])

    def advance(self, seconds):
        if not integer(seconds) or self.state['now']+seconds > 2**63-1:
            raise ValueError('advance seconds')
        s = self.state
        target = s['now']+seconds
        while s['now'] < target:
            dates = [target]
            for a in s['attempts'].values():
                if a['phase'] != TERMINAL:
                    if a['due'] is not None:
                        dates.append(a['due'])
                    if a['deadline'] is not None:
                        dates.append(a['deadline']+1)
            for p in s['actors'].values():
                if not p['alive']:
                    continue
                dates.append(p['birth_at']+p['life_limit_s']-p['life_debt_s'])
                if p['wound'] and p['wound']['active']:
                    dates.append(s['now']+p['wound']['required_s']-p['wound']['work_s'])
            boundary = min(dates)
            if boundary <= s['now']:
                raise ValueError('invalid pending boundary')
            elapsed = boundary-s['now']
            for a in s['attempts'].values():
                if a['phase'] == 'stabilizing':
                    a['work_s'] += elapsed
            for p in s['actors'].values():
                if p['wound'] and p['wound']['active']:
                    p['wound']['work_s'] += elapsed
            s['now'] = boundary
            self._boundary()
        self.validate()

    def observe(self, actor):
        s = self.state
        p = s['actors'][actor]
        previous = p['K']
        a = self._active(actor)
        # Actual dose efficacy, actual meridians, probability, draw, seed and
        # other people's private holdings are not in this allowlist.
        view = dict(schema='g1-personal-view/0.1', actor=actor, at=s['now'],
            version=(previous['version']+1 if previous else 1),
            self={k: copy.deepcopy(p[k]) for k in ('id', 'stage', 'method', 'progress', 'control',
                'mana', 'mana_capacity', 'alive', 'money', 'chapter_learned', 'recovery_learned')},
            inventory=[dict(id=v['id'], item=v['item'], quantity=v['quantity']) for _, v in sorted(s['lots'].items())
                       if v['owner'] == actor],
            attempt={k: a[k] for k in ('id', 'phase', 'work_s', 'deadline')} if a else None,
            backlash_present=p['wound'] is not None,
            rooms=dict(capacity=s['room_capacity'], occupied=self._room_count()),
            offers=[copy.deepcopy(o) for _, o in sorted(s['offers'].items())],
            events=[copy.deepcopy(e) for e in s['events'] if actor in (e['actor'], e['other'])],
            evidence=dict(self='direct_practice', offers='public_notice', efficacy='unknown', meridians='unknown'))
        p['K'] = copy.deepcopy(view)
        return view

    def _validate_attempt_time(self, a):
        """Reconstruct work from executed events, not editable due/work fields."""
        r, now = self.rules, self.state['now']
        index = getattr(self, '_validation_event_index', None)
        events = (index['attempt'].get(a['id'], []) if index is not None else
                  [e for e in self.state['events'] if e.get('attempt') == a['id']])
        if not events or events[0]['kind'] != 'SettlingStarted' or events[0]['at'] != a['started']:
            raise ValueError('G1 save attempt origin')
        phase, due, deadline = 'settling', a['started']+r.gate['settling_days']*r.day, None
        work, working_since = 0, None
        target = r.gate['stabilizing_work_days']*r.day
        for e in events[1:]:
            at, kind = e['at'], e['kind']
            if kind == 'CondensingStarted':
                if at != due or phase != 'settling':
                    raise ValueError('G1 save condensing time')
                phase, due = 'condensing', at+r.gate['condensing_days']*r.day
            elif kind == 'ProvisionalFoundation':
                if at != due or phase != 'condensing':
                    raise ValueError('G1 save provisional time')
                phase, working_since = 'stabilizing', at
                due, deadline = at+target, at+r.gate['stabilization_calendar_limit_days']*r.day
            elif kind == 'StabilizationPaused':
                if phase not in ('stabilizing', 'resettling'):
                    raise ValueError('G1 save pause origin')
                work += max(0, at-working_since)
                working_since, phase, due = None, 'paused', None
            elif kind == 'StabilizationResumed':
                if phase != 'paused':
                    raise ValueError('G1 save resume origin')
                phase, due = 'resettling', at+r.gate['resume_overhead_days']*r.day
                working_since = due
            elif kind == 'AttemptEnded':
                if working_since is not None:
                    work += max(0, at-working_since)
                working_since, phase, due = None, TERMINAL, None
                if e['outcome'] == 'stable' and work != target:
                    raise ValueError('G1 save completed stabilization work')
        if phase == 'resettling' and now >= due:
            phase, due = 'stabilizing', working_since+target-work
        if working_since is not None:
            work += max(0, now-working_since)
        if (a['phase'], a['due'], a['deadline'], a['work_s']) != (phase, due, deadline, work):
            raise ValueError('G1 save phase timing/work binding')

    def _validate_wound(self, p):
        w, s, r = p['wound'], self.state, self.rules
        a = next((a for a in s['attempts'].values() if 'wound.'+a['id'] == w['id']
                  and a['actor'] == p['id']), None)
        if a is None or a['outcome'] != 'backlash':
            raise ValueError('G1 save wound origin')
        index = getattr(self, '_validation_event_index', None)
        related = index['attempt'].get(a['id'], []) if index is not None else [e for e in s['events'] if e.get('attempt') == a['id']]
        losses = [e for e in related if e['kind'] == 'BacklashReceived']
        provisional = any(e['kind'] == 'ProvisionalFoundation' for e in related)
        guarded = a['effect'] == GUARD and not provisional
        effect = r.effects[GUARD]
        loss = effect['normal_backlash_loss'] if guarded else r.gate['normal_meridian_loss']
        days = effect['normal_recovery_full_loss_days'] if guarded else r.gate['normal_recovery_days']
        if (len(losses) != 1 or w['loss'] != losses[0]['actual_loss'] or w['loss'] > loss or
                w['required_s'] != (w['loss']*days*r.day+loss-1)//loss):
            raise ValueError('G1 save wound recovery profile')
        work, since = 0, None
        for e in (index['actor'].get(p['id'], []) if index is not None else s['events']):
            if e['actor'] != p['id'] or e['sequence'] <= losses[0]['sequence']:
                continue
            if e.get('wound') == w['id']:
                if e['kind'] == 'RecoveryStarted':
                    if since is not None:
                        raise ValueError('G1 save duplicate recovery work')
                    since = e['at']
                elif e['kind'] == 'RecoveryPaused':
                    if since is None:
                        raise ValueError('G1 save recovery pause')
                    work += e['at']-since
                    since = None
            if e['kind'] == 'RecoveryCompleted':
                raise ValueError('G1 save completed wound still present')
            if e['kind'] == 'Died' and since is not None:
                work += e['at']-since
                since = None
        if since is not None:
            work += s['now']-since
        if w['work_s'] != work or w['active'] != (since is not None):
            raise ValueError('G1 save actual healing work')

    def validate(self):
        s, r = self.state, self.rules
        def valid(ok, message):
            if not ok:
                raise ValueError('G1 save '+message)
        valid(s['schema'] == SCHEMA and s['content_bindings'] == r.bindings, 'version/content')
        valid(isinstance(s['world_id'], str) and 0 < len(s['world_id']) <= 256, 'world identity')
        valid(integer(s['now']) and integer(s['seed']), 'clock/seed')
        valid(integer(s['draw_cursor'], 0, len(s['attempts'])), 'draw cursor range')
        valid(s['additional_trial_binding'] == 'method.clear_balance/normal-G1:none-in-this-admitted-reference-slice', 'trial binding')
        valid(integer(s['room_capacity'], 1, 500) and self._room_count() <= s['room_capacity'], 'occupancy')
        valid(integer(s['recovery_capacity'], 1, 500), 'recovery capacity')
        items = self._resource_ids()
        produced = self._resource_produced()
        totals = dict.fromkeys(items, 0)
        for key, lot in s['lots'].items():
            valid(lot['id'] == key and lot['owner'] in s['actors'] and lot['item'] in items, 'lot identity')
            valid(integer(lot['quantity']) and type(lot['effective']) is bool and
                  (lot['expires'] is None or integer(lot['expires'])), 'lot fields')
            totals[lot['item']] += lot['quantity']
        valid(set(s['initial']) == set(s['consumed']) == set(produced) == set(items), 'item ledger keys')
        for item in items:
            valid(integer(s['initial'][item]) and integer(s['consumed'][item]) and
                  integer(produced[item]) and totals[item]+s['consumed'][item] == s['initial'][item]+produced[item], 'resource conservation')
        valid(sum(p['money'] for p in s['actors'].values()) == s['money_initial'], 'money conservation')
        active = set()
        for key, p in s['actors'].items():
            valid(p['id'] == key and p['stage'] in (SOURCE, TARGET) and p['method'] == 'method.clear_balance', 'actor identity')
            for field, maximum in [('control', 100), ('meridians', 100), ('progress', 10000),
                                   ('money', 2**63-1), ('mana', p['mana_capacity'])]:
                valid(integer(p[field], 0, maximum), 'actor '+field)
            realm = 'realm.qi' if p['stage'] == SOURCE else 'realm.foundation'
            valid(p['life_limit_s'] == r.life[realm] and p['mana_capacity'] == r.stages[p['stage']]['mana_capacity'], 'realm profile')
            valid(integer(p['birth_at'], 0, s['now']) and integer(p['life_debt_s']) and type(p['alive']) is bool, 'age/body')
            valid(not p['alive'] or p['birth_at']+p['life_limit_s']-p['life_debt_s'] > s['now'], 'expired living actor')
            valid(type(p['chapter_learned']) is bool and type(p['recovery_learned']) is bool, 'learned methods')
            ref = p['active_attempt']
            if ref is not None:
                valid(ref in s['attempts'] and s['attempts'][ref]['actor'] == key and
                      s['attempts'][ref]['phase'] != TERMINAL and p['alive'], 'active attempt')
                active.add(ref)
            if p['wound']:
                w = p['wound']
                valid(integer(w['loss'], 0, 30) and integer(w['required_s'], 1) and
                      integer(w['work_s'], 0, w['required_s']) and type(w['active']) is bool and
                      p['meridians']+w['loss'] <= 100 and (not w['active'] or p['alive']), 'wound')
                self._validate_wound(p)
            valid(p['K'] is None or (p['K']['actor'] == key and p['K']['at'] <= s['now']), 'personal knowledge')
        valid(sum(bool(p['wound'] and p['wound']['active']) for p in s['actors'].values())
              <= s['recovery_capacity'], 'recovery occupancy')
        draws = []
        valid(sorted(a['order'] for a in s['attempts'].values()) == list(range(1, len(s['attempts'])+1)), 'attempt commit order')
        for key, a in s['attempts'].items():
            valid(a['id'] == key and a['actor'] in s['actors'] and
                  a['phase'] in (*ROOM_PHASES, 'paused', TERMINAL), 'attempt fields')
            valid((a['phase'] == TERMINAL) == (key not in active), 'attempt backlink')
            valid(integer(a['started'], 0, s['now']) and integer(a['work_s'], 0, r.gate['stabilizing_work_days']*r.day), 'attempt work')
            valid(a['due'] is None or integer(a['due'], s['now']+1), 'pending time')
            valid((a['phase'] in ROOM_PHASES) == (a['due'] is not None), 'phase due')
            if a['binding'] is not None:
                valid(a['probability'] == r.chance(**a['binding']), 'probability binding')
            provisional = a['phase'] in ('stabilizing', 'resettling', 'paused') or a['outcome'] == 'stable'
            if provisional:
                valid(a['draw'] is not None and a['draw'] < a['probability'] and
                      a['deadline'] is not None, 'provisional draw')
                valid(s['actors'][a['actor']]['stage'] == TARGET, 'provisional realm')
            if a['phase'] == 'condensing':
                valid(a['binding'] is not None and a['draw'] is None and a['deadline'] is None, 'condensing state')
            self._validate_attempt_time(a)
            if a['draw'] is not None:
                valid(integer(a['draw_index']) and a['draw'] == self._draw(a['draw_index']), 'recorded draw')
                draws.append(a['draw_index'])
        valid(sorted(draws) == list(range(s['draw_cursor'])), 'draw cursor')
        valid(s['sequence'] == len(s['events']) and all(e['sequence'] == i+1 and e['at'] <= s['now']
              for i, e in enumerate(s['events'])), 'event sequence')
        for o in s['offers'].values():
            valid(o['maker'] in s['actors'] and o['lot'] in s['lots'] and o['status'] in ('open', 'done') and
                  integer(o['quantity'], 1) and integer(o['price'], 0, 10000), 'offer')
