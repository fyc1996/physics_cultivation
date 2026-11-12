"""Bounded v55 society on the frozen v54 transaction and unified clock.

Two independent work consents, real bodies and resources. Public geography is
declarative; private agreements never become public opportunity advertisements.
"""
from collections import Counter, defaultdict
from copy import deepcopy
from time import perf_counter

from .social_v54 import SocialWorld as Previous, DAY, _hash
from .g1_execution import integer, need, Rejected

SCHEMA = 'society-v55/1'
PLACES = {'valley': ['fields', 'guild'], 'fields': ['valley'], 'guild': ['valley']}
SOURCES = {'rice_fields': dict(id='rice_fields', place='fields', item='res.rice',
                              capacity=40, initial=20, daily=10)}
ORGANIZATIONS = {'valley_guild': dict(id='valley_guild', place='guild', capacity=32)}
TEACH_SECONDS = {'proc.binder': 1800, 'proc.medium1': 3600}
COOP_INPUTS = {'res.rice': 4, 'res.clean_water': 2}
VERBS = {'society_propose', 'society_respond', 'society_withdraw', 'society_work',
         'society_exit', 'travel', 'gather', 'organization_join',
         'organization_contribute', 'organization_leave'}
# Native industrial facilities/plants and training seats are in the valley.
LOCAL_NATIVE = {'make', 'draw_water', 'tend', 'sow', 'harvest', 'start', 'start_with_lots',
                'resume', 'recover', 'cultivate', 'train_control', 'breathe',
                'practice_foundation', 'service_work', 'accept_reading', 'use_access', 'self_study'}


class SocialWorld(Previous):
    def _profile(self,name,started):
        if not hasattr(self,'performance_counters'):self.performance_counters={}
        self.performance_counters[name]=self.performance_counters.get(name,0.)+(perf_counter()-started)*1000

    def _transaction_backup(self):
        started=perf_counter()
        try:return super()._transaction_backup()
        finally:self._profile('transaction_backup_ms',started)
    def __init__(self, state, native=None):
        # Canonicalize numeric identity stores after lexically sorted JSON.
        for layer, stores in (('social_v54', ('proposals', 'obligations')),
                              ('social_v55', ('proposals', 'agreements', 'history', 'escrow'))):
            for store in stores:
                rows = state.get(layer, {}).get(store, {})
                if isinstance(rows, dict):
                    state[layer][store] = dict(sorted(rows.items(), key=lambda kv:
                        int(kv[0].rsplit('.', 1)[-1]) if kv[0].rsplit('.', 1)[-1].isdigit() else -1))
        super().__init__(state, native)

    @classmethod
    def fixture(cls, count=8, seed=1, **kwargs):
        base = Previous.fixture(count=count, seed=seed, **kwargs)
        s = base.state
        initial = dict(at=s['now'], skills={a: list(p['supply_recipes']) for a, p in s['actors'].items()},
                       alchemy={a: p['alchemy'] for a, p in s['actors'].items()})
        s['social_v55'] = dict(schema=SCHEMA, initial=initial, initial_hash=_hash(initial),
            locations=dict.fromkeys(s['actors'], 'valley'), proposals={}, agreements={},
            jobs={}, history={}, sources={k: dict(v, stock=v['initial'], regenerated=0,
                overflow=0, withdrawn=0, ticks=0) for k, v in SOURCES.items()},
            organizations={k: dict(v, members=[], contributions={}) for k, v in ORGANIZATIONS.items()},
            produced=dict.fromkeys(base.rules.items, 0), escrow={})
        return cls(s, base.native)

    def _busy(self, actor):
        return actor in self.state.get('social_v55', {}).get('jobs', {}) or super()._busy(actor)

    def _resource_produced(self):
        result = dict(super()._resource_produced())
        for item, n in self.state.get('social_v55', {}).get('produced', {}).items():
            result[item] += n
        return result

    def _stock(self, actor, rows):
        need(not any(r['lot'] in self.state.get('social_v55', {}).get('escrow', {}) for r in rows), 'organization_custody')
        return super()._stock(actor, rows)

    def _take(self, actor, item, quantity):
        # Sealed organizational lots remain in native conservation but cannot
        # be used as the custodian's private production inputs.
        escrow = self.state.get('social_v55', {}).get('escrow', {})
        available = sum(l['quantity'] for k, l in self.state['lots'].items()
                        if l['owner'] == actor and l['item'] == item and k not in escrow)
        need(available >= quantity, 'missing_inputs')
        held = {k: self.state['lots'].pop(k) for k in escrow}
        try:
            return super()._take(actor, item, quantity)
        finally:
            self.state['lots'].update(held)

    def _consume(self, actor, item, quantity, **kwargs):
        escrow = self.state.get('social_v55', {}).get('escrow', {})
        need(kwargs.get('lot_id') not in escrow, 'organization_custody')
        held = {k: self.state['lots'].pop(k) for k in escrow}
        try:
            return super()._consume(actor, item, quantity, **kwargs)
        finally:
            self.state['lots'].update(held)

    def _emit55(self, kind, actor, other=None, **fields):
        if self._pending_command is not None:
            fields['command_id'] = self._pending_command[0]
        self._event('Society' + kind, actor, other, **deepcopy(fields))

    def _terms55(self, kind, t, roles=None):
        need(isinstance(t, dict), 'society_terms')
        if kind == 'teaching':
            need(set(t) == {'teacher', 'recipe', 'seconds', 'fee'} and
                 isinstance(t['teacher'], str) and isinstance(t['recipe'], str) and
                 t['recipe'] in TEACH_SECONDS and integer(t['seconds'], TEACH_SECONDS[t['recipe']], 28800)
                 and integer(t['fee'], 0, 10000), 'teaching_terms')
            if roles is not None:
                need(t['teacher'] in roles.values(), 'teacher_not_participant')
        else:
            need(kind == 'cooperation' and set(t) == {'recipe', 'seconds', 'materials', 'initiator_units'}
                 and t['recipe'] == 'compost' and integer(t['seconds'], 600, 600)
                 and integer(t['initiator_units'], 1, 3) and isinstance(t['materials'], dict)
                 and set(t['materials']) == {'initiator', 'recipient'}, 'cooperation_terms')
            totals = Counter()
            seen = set()
            for role, basket in t['materials'].items():
                self._basket(basket)
                for row in basket:
                    lot = self.state['lots'].get(row['lot'])
                    need(lot is not None and row['lot'] not in seen, 'cooperation_material')
                    # Ownership can change after a proposal; actual availability is
                    # rechecked at execution, not silently guaranteed by a proposal.
                    seen.add(row['lot'])
                    totals[lot['item']] += row['quantity']
            need(totals == Counter(COOP_INPUTS), 'cooperation_recipe_inputs')

    def _roles55(self, p, execution=False):
        roles, t = p['roles'], p['terms']
        self._terms55(p['kind'], t, roles)
        if p['kind'] == 'teaching':
            teacher = self.state['actors'][t['teacher']]
            need(t['recipe'] in teacher['supply_recipes'] and
                 teacher['alchemy'] >= self.rules.recipes[t['recipe']]['minimum_score'], 'teacher_unqualified')
            student = next(a for a in roles.values() if a != t['teacher'])
            need(t['recipe'] not in self.state['actors'][student]['supply_recipes'], 'skill_already_learned')
        else:
            for role, actor in roles.items():
                self._stock(actor, t['materials'][role])
        if execution:
            a, b = roles.values()
            need(self.state['social_v55']['locations'][a] == self.state['social_v55']['locations'][b]
                 == 'valley', 'participants_not_at_workplace')

    def _new_proposal55(self, actor, to, kind, terms, expires, parent=None):
        q = self.state['social_v55']['proposals']
        key = 'society-proposal.'+str(len(q)+1)
        roles = dict(initiator=actor, recipient=to) if parent is None else dict(parent['roles'])
        p = dict(id=key, author=actor, to=to, kind=kind, terms=deepcopy(terms), roles=roles,
                 created=self.state['now'], expires=expires, status='open',
                 version=1 if parent is None else parent['version']+1,
                 parent=None if parent is None else parent['id'], agreement=None,
                 command_id=self._pending_command[0])
        self._roles55(p)
        need(not any(r['status'] == 'open' and r['roles'] == roles and r['kind'] == kind and
                     r['terms'] == terms for r in q.values()), 'duplicate_society_proposal')
        q[key] = p
        self._emit55('Proposed', actor, to, proposal=key)
        return key

    def _agreement55(self, actor, key):
        need(isinstance(key, str), 'agreement_terms')
        row = self.state['social_v55']['agreements'].get(key)
        need(row is not None and actor in row['roles'].values(), 'agreement_unavailable')
        return row

    def _start_job55(self, actor, verb, terms, seconds, agreement=None):
        store = self.state['social_v55']
        key = 'society-job.'+str(len(store['jobs'])+len(store['history'])+1)
        job = dict(id=key, actor=actor, verb=verb, terms=deepcopy(terms),
                   started=self.state['now'], due=None if seconds is None else self.state['now']+seconds,
                   agreement=agreement, ended=None, outcome=None, command_id=self._pending_command[0])
        store['jobs'][actor] = job
        self._emit55('JobStarted', actor, work=key, job=job)
        return key

    def _end_job55(self, job, outcome):
        store = self.state['social_v55']
        job.update(ended=self.state['now'], outcome=outcome)
        store['jobs'].pop(job['actor'])
        store['history'][job['id']] = job
        self._emit55('JobEnded', job['actor'], work=job['id'], outcome=outcome)

    def _produce55(self, actor, item, quantity, origin):
        s = self.state
        key = 'society-lot.'+str(s['sequence']+1)
        shelf = self.rules.materials[item]['shelf_life_days']
        s['lots'][key] = dict(id=key, owner=actor, item=item, quantity=quantity,
            effective=True, expires=None if shelf is None else s['now']+shelf*DAY,
            created_at=s['now'], label_made_at=s['now'], potency=None,
            lineage=[origin], location='loc.herb_valley')
        s['social_v55']['produced'][item] += quantity
        self._emit55('Produced', actor, item=item, quantity=quantity, lot=key, origin=origin)
        return dict(lot=key, quantity=quantity)

    def _finish55(self, g, outcome):
        s, t = self.state, g['terms']
        a, b = g['roles']['initiator'], g['roles']['recipient']
        g.update(status=outcome, ended=s['now'])
        if outcome == 'completed':
            if g['kind'] == 'teaching':
                student = a if t['teacher'] == b else b
                p = s['actors'][student]
                p['supply_recipes'].append(t['recipe'])
                p['supply_recipes'].sort()
                p['alchemy'] = max(p['alchemy'], self.rules.recipes[t['recipe']]['minimum_score'])
                self._emit55('SkillLearned', student, t['teacher'], agreement=g['id'], recipe=t['recipe'])
            else:
                for actor, units in ((a, t['initiator_units']), (b, 4-t['initiator_units'])):
                    g['outputs'].append(dict(owner=actor, **self._produce55(actor, 'res.compost', units, g['id'])))
        for actor in g['ready']:
            job = s['social_v55']['jobs'].get(actor)
            if job and job['agreement'] == g['id']:
                self._end_job55(job, outcome)
        self._emit55('WorkEnded', a, b, agreement=g['id'], outcome=outcome,
                     work_s=g['work_s'])

    def _apply(self, actor, verb, terms):
        s = self.state
        need(actor in s['actors'] and s['actors'][actor]['alive'], 'actor_dead_or_unknown')
        q = s['social_v55']; now = s['now']
        need(not any(terms.get(key) in q['escrow'] for key in ('lot', 'assistance') if isinstance(terms.get(key), str)), 'organization_custody')
        if isinstance(terms.get('inputs'), list):
            need(not any(isinstance(row, dict) and isinstance(row.get('lot'), str)
                         and row['lot'] in q['escrow'] for row in terms['inputs']), 'organization_custody')
        if verb == 'cancel' and actor in q['jobs']:
            need(not terms, 'unsupported_terms')
            j = q['jobs'][actor]
            if j['agreement'] is not None:
                self._finish55(q['agreements'][j['agreement']], 'cancelled')
            else:
                self._end_job55(j, 'cancelled')
            return j['id']
        if verb not in VERBS:
            if verb in LOCAL_NATIVE:
                need(q['locations'][actor] == 'valley', 'facility_not_local')
                need(actor not in q['jobs'], 'actor_busy')
            return super()._apply(actor, verb, terms)
        if verb == 'society_propose':
            need(set(terms) == {'to', 'kind', 'terms', 'ttl'} and integer(terms['ttl'], 1, 7*DAY), 'society_proposal_terms')
            self._counterparty(actor, terms['to'])
            return self._new_proposal55(actor, terms['to'], terms['kind'], terms['terms'], now+terms['ttl'])
        if verb in ('society_respond', 'society_withdraw'):
            required = {'proposal', 'version'} | ({'decision'} if verb == 'society_respond' else set())
            need(required <= set(terms) <= required | {'terms'} and isinstance(terms['proposal'], str)
                 and integer(terms['version'], 1), 'society_response_terms')
            p = q['proposals'].get(terms['proposal'])
            need(p is not None and p['status'] == 'open' and p['version'] == terms['version']
                 and now < p['expires'], 'society_proposal_unavailable')
            if verb == 'society_withdraw':
                need(set(terms) == required and p['author'] == actor, 'withdrawal_not_author')
                decision = 'withdraw'
            else:
                need(actor == p['to'] and terms['decision'] in ('accept', 'decline', 'counter'), 'society_response_participant')
                self._counterparty(actor, p['author'])
                decision = terms['decision']
            if decision == 'counter':
                need('terms' in terms and terms['terms'] != p['terms'], 'unchanged_counter')
                p['status'] = 'superseded'
                return self._new_proposal55(actor, p['author'], p['kind'], terms['terms'], p['expires'], p)
            need('terms' not in terms, 'unexpected_response_terms')
            if decision == 'accept':
                self._roles55(p)
                key = 'society-agreement.'+str(len(q['agreements'])+1)
                q['agreements'][key] = dict(id=key, proposal=p['id'], kind=p['kind'],
                    terms=deepcopy(p['terms']), roles=dict(p['roles']), created=now, status='accepted',
                    ready=[], started=None, due=None, ended=None, work_s=0, inputs={}, outputs=[], tuition=0,
                    contributions=dict.fromkeys(p['roles'].values(), 0))
                p['agreement'] = key
            p.update(status={'accept': 'accepted', 'decline': 'declined', 'withdraw': 'withdrawn'}[decision],
                     responded_at=now, response_command=self._pending_command[0])
            self._emit55('Responded', actor, p['author'] if decision != 'withdraw' else p['to'],
                         proposal=p['id'], decision=decision)
            return p['id']
        if verb in ('society_work', 'society_exit'):
            need(set(terms) == {'agreement'}, 'society_work_terms')
            g = self._agreement55(actor, terms['agreement'])
            need(g['status'] in ('accepted', 'waiting', 'working'), 'society_work_ended')
            if verb == 'society_exit':
                self._finish55(g, 'cancelled')
            else:
                need(g['status'] != 'working' and actor not in g['ready'] and not self._busy(actor), 'actor_busy')
                self._roles55(g, execution=True)
                need(all(s['actors'][a]['alive'] for a in g['roles'].values()), 'participant_dead')
                self._start_job55(actor, verb, terms, None, g['id'])
                g['ready'].append(actor); g['status'] = 'waiting'
                self._emit55('Ready', actor, next(a for a in g['roles'].values() if a != actor), agreement=g['id'])
                if len(g['ready']) == 2:
                    t = g['terms']; a, b = g['roles'].values()
                    if g['kind'] == 'cooperation':
                        for role, participant in g['roles'].items():
                            g['inputs'][participant] = []
                            for row in t['materials'][role]:
                                lot = s['lots'][row['lot']]
                                snapshot = deepcopy(lot)
                                lot['quantity'] -= row['quantity']; s['consumed'][lot['item']] += row['quantity']
                                g['inputs'][participant].append(dict(lot=snapshot, quantity=row['quantity']))
                    elif t['fee']:
                        student = a if t['teacher'] == b else b
                        reserved = sum(j['price'] for j in s['continuation']['jobs'].values() if j['actor'] == student)
                        need(s['actors'][student]['money'] >= t['fee']+reserved, 'tuition_unfunded')
                        s['actors'][student]['money'] -= t['fee']; s['actors'][t['teacher']]['money'] += t['fee']
                        self._event('Traded', student, t['teacher'], offer=None, item=None, quantity=0,
                                    money=t['fee'], society_settlement=g['id'])
                        g['tuition'] = t['fee']
                    g.update(status='working', started=now, due=now+t['seconds'])
                    for participant in g['ready']:
                        q['jobs'][participant]['due'] = g['due']
                    self._emit55('WorkStarted', a, b, agreement=g['id'], due=g['due'])
            return g['id']
        need(not self._busy(actor), 'actor_busy')
        if verb == 'travel':
            need(set(terms) == {'place'} and isinstance(terms['place'], str)
                 and terms['place'] in PLACES[q['locations'][actor]], 'travel_not_adjacent')
            return self._start_job55(actor, verb, terms, 300)
        if verb == 'gather':
            need(set(terms) == {'source', 'quantity'} and isinstance(terms['source'], str)
                 and integer(terms['quantity'], 1, 10), 'gather_terms')
            source = q['sources'].get(terms['source'])
            need(source is not None and source['place'] == q['locations'][actor], 'source_not_local')
            need(source['stock'] >= terms['quantity'], 'source_empty')
            source['stock'] -= terms['quantity']; source['withdrawn'] += terms['quantity']
            return self._start_job55(actor, verb, terms, 300)
        required = {'organization', 'lot', 'quantity'} if verb == 'organization_contribute' else {'organization'}
        need(set(terms) == required and isinstance(terms['organization'], str), 'organization_terms')
        org = q['organizations'].get(terms['organization'])
        need(org is not None and (org['place'] == q['locations'][actor] or
             verb == 'organization_leave' and actor in org['members']), 'organization_not_local')
        if verb == 'organization_join':
            need(actor not in org['members'] and len(org['members']) < org['capacity'], 'organization_membership')
            org['members'].append(actor); org['members'].sort()
        elif verb == 'organization_leave':
            need(actor in org['members'], 'organization_not_member')
            org['members'].remove(actor)
        else:
            need(actor in org['members'] and isinstance(terms['lot'], str)
                 and integer(terms['quantity'], 1, 1000000), 'contribution_terms')
            self._stock(actor, [dict(lot=terms['lot'], quantity=terms['quantity'])])
            lot = s['lots'][terms['lot']]
            source = deepcopy(lot)
            lot['quantity'] -= terms['quantity']
            key = 'society-escrow.'+str(s['sequence']+1)
            custodian = next(a for a in sorted(s['actors']) if a != actor)
            s['lots'][key] = dict(source, id=key, owner=custodian, quantity=terms['quantity'])
            q['escrow'][key] = dict(organization=org['id'], contributor=actor, source=source['id'],
                                  quantity=terms['quantity'], custodian=custodian)
            org['contributions'][actor] = org['contributions'].get(actor, 0)+terms['quantity']
        self._emit55('Organization', actor, organization=org['id'], verb=verb, terms=terms)
        return org['id']

    def _extra_boundaries(self):
        dates = list(super()._extra_boundaries())
        if 'social_v55' in self.state:
            q = self.state['social_v55']; now = self.state['now']
            dates += [j['due'] for j in q['jobs'].values() if j['due'] is not None and j['due'] > now]
            dates += [p['expires'] for p in q['proposals'].values() if p['status'] == 'open' and p['expires'] > now]
        return dates

    def _integrate_extra(self, elapsed):
        super()._integrate_extra(elapsed)
        if 'social_v55' in self.state:
            for g in self.state['social_v55']['agreements'].values():
                if g['status'] == 'working':
                    g['work_s'] += elapsed
                    for actor in g['roles'].values():
                        g['contributions'][actor] += elapsed

    def _boundary(self):
        super()._boundary()
        if 'social_v55' not in self.state:
            return
        s = self.state; q = s['social_v55']; now = s['now']
        for source in q['sources'].values():
            ticks = (now-q['initial']['at'])//DAY-source['ticks']
            if ticks:
                n = ticks*source['daily']; overflow = max(0, source['stock']+n-source['capacity'])
                source['stock'] += n-overflow; source['overflow'] += overflow
                source['regenerated'] += n; source['ticks'] += ticks
        for p in q['proposals'].values():
            if p['status'] == 'open' and p['expires'] <= now:
                p['status'] = 'expired'
                self._emit55('Expired', p['author'], p['to'], proposal=p['id'])
        for g in q['agreements'].values():
            if g['status'] in ('accepted', 'waiting', 'working'):
                if any(not s['actors'][a]['alive'] for a in g['roles'].values()):
                    self._finish55(g, 'death')
                elif g['status'] == 'working' and g['due'] <= now:
                    self._finish55(g, 'completed')
        for job in list(q['jobs'].values()):
            if job['agreement'] is not None:
                continue
            actor = job['actor']
            if not s['actors'][actor]['alive']:
                self._end_job55(job, 'death')
            elif job['due'] <= now:
                if job['verb'] == 'travel':
                    q['locations'][actor] = job['terms']['place']
                else:
                    source = q['sources'][job['terms']['source']]
                    self._produce55(actor, source['item'], job['terms']['quantity'], job['id'])
                self._end_job55(job, 'completed')

    def _personal(self, actor, topic):
        result = super()._personal(actor, topic)
        if topic == 'inventory':
            result = [r for r in result if r['id'] not in self.state['social_v55']['escrow']]
        if topic == 'work':
            j = self.state['social_v55']['jobs'].get(actor)
            if j:
                result.append({k: deepcopy(j[k]) for k in ('id', 'verb', 'started', 'due')})
        if topic == 'skills':
            result['location'] = self.state['social_v55']['locations'][actor]
        return result

    def observe(self, actor):
        v = super().observe(actor); s = self.state; q = s['social_v55']; place = q['locations'][actor]
        v['inventory'] = [r for r in v['inventory'] if r['id'] not in q['escrow']]
        def clean(row):
            return {k: deepcopy(value) for k, value in row.items() if k not in ('command_id', 'response_command')}
        jobs = [clean(q['jobs'][actor])] if actor in q['jobs'] else []
        orgs = [dict(id=o['id'], place=o['place'], capacity=o['capacity'],
                     vacancies=o['capacity']-len(o['members']), member=actor in o['members'],
                     own_contribution=o['contributions'].get(actor, 0), contribution_use='sealed_communal_custody')
                for o in q['organizations'].values() if o['place'] == place or actor in o['members']]
        sources = [deepcopy(source) for source in q['sources'].values() if source['place'] == place]
        events = [clean(e) for e in v['events'] if e['kind'].startswith('Society')]
        agreements = [clean(g) for g in q['agreements'].values() if actor in g['roles'].values()]
        for agreement in agreements:
            agreement['inputs'] = {participant: [dict(quantity=r['quantity'], lot={
                k: r['lot'][k] for k in ('id', 'item', 'owner')}) for r in rows]
                for participant, rows in agreement['inputs'].items()}
        skills = list(s['actors'][actor]['supply_recipes'])
        opportunities = [dict(kind='travel', place=p, seconds=300) for p in PLACES[place]]
        opportunities += [dict(kind='gather', source=r['id'], item=r['item'], stock=r['stock'], seconds=300) for r in sources]
        opportunities += [dict(kind='organization', organization=o['id'], member=o['member'], vacancies=o['vacancies']) for o in orgs]
        if place == 'valley':
            opportunities += [dict(kind='produce', recipe=r) for r in skills]
        known_places = ['valley']
        for job in sorted(q['history'].values(), key=lambda j: (j['ended'], int(j['id'].split('.')[-1]))):
            if job['actor'] == actor and job['verb'] == 'travel' and job['outcome'] == 'completed' and job['terms']['place'] not in known_places:
                known_places.append(job['terms']['place'])
        v['society'] = dict(schema=SCHEMA, location=place, skills=skills, jobs=jobs,
            proposals=[clean(p) for p in q['proposals'].values() if actor in p['roles'].values()],
            agreements=agreements, known_places=known_places, places=[dict(id=p, adjacent=list(edges)) for p, edges in PLACES.items()],
            sources=sources, organizations=orgs, opportunities=opportunities, events=events,
            evidence=[dict(subject=e['actor'], to=e['other'], domain='learning' if e['kind'] == 'SocietySkillLearned' else 'cooperation',
                           source='actual_work', at=e['at'], agreement=e['agreement'], outcome=e.get('outcome', 'learned'))
                      for e in events if e['kind'] in ('SocietySkillLearned', 'SocietyWorkEnded')])
        if jobs:
            v['active_work'] = deepcopy(jobs[0])
        s['actors'][actor]['K'] = deepcopy(v)
        return v

    def validate(self):
        started=perf_counter()
        try:self._validate_all()
        finally:self._profile('validation_ms',started)

    def _validate_all(self):
        super().validate()
        if 'social_v55' not in self.state:
            raise ValueError('v55 store missing')
        try:
            self._validate55()
        except (KeyError, TypeError, IndexError, Rejected, StopIteration) as error:
            raise ValueError('v55 save fields: '+str(error)) from error

    def _validate55(self):
        s = self.state; q = s['social_v55']; events = s['events']; now = s['now']
        by_kind=defaultdict(list);by_reference=defaultdict(list)
        for event in events:
            by_kind[event['kind']].append(event)
            for field in ('work','agreement','proposal','origin'):
                value=event.get(field)
                if isinstance(value,str):by_reference[(event['kind'],field,value)].append(event)
        def check(ok, reason):
            if not ok:
                raise ValueError('v55 save '+reason)
        check(q['schema'] == SCHEMA and _hash(q['initial']) == q['initial_hash']
              and q['initial']['at'] == s['supply']['t0'], 'initial/schema')
        def ev(kind, **terms):
            name='Society'+kind;pool=by_kind.get(name,[])
            indexed=[by_reference.get((name,k,v),[]) for k,v in terms.items()
                     if k in ('work','agreement','proposal','origin') and isinstance(v,str)]
            if indexed:pool=min(indexed,key=len)
            return [e for e in pool if all(e.get(k)==v for k,v in terms.items())]
        # Independent proposal consent binds every initial/counter/response to its receipt.
        children = set()
        for i, p in enumerate(q['proposals'].values(), 1):
            check(p['id'] == 'society-proposal.'+str(i) and q['proposals'][p['id']] == p, 'proposal identity')
            check(p['author'] in s['actors'] and p['to'] in s['actors'] and p['author'] != p['to']
                  and set(p['roles']) == {'initiator', 'recipient'}
                  and set(p['roles'].values()) == {p['author'], p['to']}, 'proposal parties')
            self._terms55(p['kind'], p['terms'], p['roles'])
            check(integer(p['created'], q['initial']['at'], now) and integer(p['expires'], p['created']+1, p['created']+7*DAY), 'proposal time')
            if p['parent'] is None:
                check(p['version'] == 1 and p['roles'] == dict(initiator=p['author'], recipient=p['to']), 'proposal roles')
                verb = 'society_propose'; request = dict(to=p['to'], kind=p['kind'], terms=p['terms'], ttl=p['expires']-p['created'])
            else:
                parent = q['proposals'][p['parent']]
                check(parent['status'] == 'superseded' and parent['id'] not in children and
                      p['version'] == parent['version']+1 and p['roles'] == parent['roles'] and
                      p['kind'] == parent['kind'] and p['expires'] == parent['expires'] and p['terms'] != parent['terms']
                      and (p['author'], p['to']) == (parent['to'], parent['author']), 'counter consent')
                children.add(parent['id']); verb = 'society_respond'
                request = dict(proposal=parent['id'], version=parent['version'], decision='counter', terms=p['terms'])
            self._command_origin(p['command_id'], p['author'], (verb,), request, p['id'], p['created'])
            check(p['status'] in ('open', 'accepted', 'declined', 'withdrawn', 'superseded', 'expired'), 'proposal status')
            if p['status'] in ('accepted', 'declined', 'withdrawn'):
                decision = {'accepted': 'accept', 'declined': 'decline', 'withdrawn': 'withdraw'}[p['status']]
                request = dict(proposal=p['id'], version=p['version'])
                if decision != 'withdraw': request['decision'] = decision
                self._command_origin(p['response_command'], p['author'] if decision == 'withdraw' else p['to'],
                    ('society_withdraw' if decision == 'withdraw' else 'society_respond',), request, p['id'], p['responded_at'])
                check(p['created'] <= p['responded_at'] < p['expires'], 'response expiry')
            check((p['status'] != 'open' or now < p['expires']) and (p['status'] != 'expired' or now >= p['expires']), 'expiry')
            check((p['agreement'] is not None) == (p['status'] == 'accepted'), 'agreement consent')
            if p['agreement'] is not None:
                check(q['agreements'][p['agreement']]['proposal'] == p['id'], 'agreement link')
        check(children == {p['id'] for p in q['proposals'].values() if p['status'] == 'superseded'}, 'counter links')
        expected_produced = Counter(); expected_skills = deepcopy(q['initial']['skills']); expected_alchemy = dict(q['initial']['alchemy'])
        for i, g in enumerate(q['agreements'].values(), 1):
            p = q['proposals'][g['proposal']]
            check(g['id'] == 'society-agreement.'+str(i) and p['agreement'] == g['id'] and p['status'] == 'accepted'
                  and all(g[k] == p[k] for k in ('terms', 'roles', 'kind')) and g['created'] == p['responded_at'], 'agreement origin')
            ready_events = ev('Ready', agreement=g['id'])
            check(g['ready'] == [e['actor'] for e in ready_events] and len(set(g['ready'])) == len(g['ready']) <= 2
                  and set(g['ready']) <= set(g['roles'].values()), 'independent readiness')
            for e in ready_events:
                self._command_origin(e['command_id'], e['actor'], ('society_work',), dict(agreement=g['id']), g['id'], e['at'])
            check(g['status'] in ('accepted', 'waiting', 'working', 'completed', 'cancelled', 'death'), 'agreement status')
            starts, ends = ev('WorkStarted', agreement=g['id']), ev('WorkEnded', agreement=g['id'])
            end = now if g['ended'] is None else g['ended']
            elapsed = 0 if g['started'] is None else end-g['started']
            check(g['work_s'] == elapsed and g['contributions'] == dict.fromkeys(g['roles'].values(), elapsed), 'actual labor contributions')
            if g['started'] is None:
                check(not starts and g['due'] is None and g['work_s'] == 0 and not g['inputs'] and not g['outputs'] and g['tuition'] == 0, 'unstarted work')
            else:
                check(len(g['ready']) == 2 and len(starts) == 1 and starts[0]['at'] == g['started'] == ready_events[-1]['at']
                      and g['due'] == g['started']+g['terms']['seconds'] == starts[0]['due'], 'work start/duration')
                end = now if g['ended'] is None else g['ended']
                check(integer(end, g['started'], min(now, g['due'])) and g['work_s'] == end-g['started'], 'actual contribution time')
                if g['kind'] == 'cooperation':
                    check(set(g['inputs']) == set(g['roles'].values()), 'input contributors')
                    for role, actor in g['roles'].items():
                        committed = g['inputs'][actor]
                        check([(r['lot']['id'], r['quantity']) for r in committed] ==
                              [(r['lot'], r['quantity']) for r in g['terms']['materials'][role]], 'committed inputs')
                        for row in committed:
                            lot = s['lots'][row['lot']['id']]
                            check(all(lot[k] == row['lot'][k] for k in ('item', 'effective', 'created_at', 'expires', 'potency', 'lineage'))
                                  and row['lot']['owner'] == actor, 'input physical origin')
                else:
                    check(not g['inputs'] and g['tuition'] == g['terms']['fee'], 'teaching tuition')
                if g['kind'] == 'teaching' and g['tuition']:
                    payments = [e for e in events if e.get('society_settlement') == g['id']]
                    teacher = g['terms']['teacher']; student = next(a for a in g['roles'].values() if a != teacher)
                    check(len(payments) == 1 and (payments[0]['actor'], payments[0]['other'], payments[0]['money'], payments[0]['at'])
                          == (student, teacher, g['tuition'], g['started']), 'actual tuition settlement')
            if g['ended'] is None:
                check(not ends and g['status'] in ('accepted', 'waiting', 'working'), 'ongoing work')
                for actor in g['ready']:
                    check(q['jobs'].get(actor, {}).get('agreement') == g['id'], 'participant occupancy')
            else:
                check(len(ends) == 1 and ends[0]['at'] == g['ended'] and ends[0]['outcome'] == g['status']
                      and ends[0]['work_s'] == g['work_s'], 'work end evidence')
                if g['status'] == 'cancelled':
                    e = ends[0]; rec = s['receipts'].get(e.get('command_id'))
                    pending = self._pending_command
                    request = rec['request'] if rec else dict(actor=pending[1], verb=pending[2], terms=pending[3])
                    check(request['actor'] in g['roles'].values() and request['verb'] in ('cancel', 'society_exit'), 'exit consent')
                if g['status'] == 'completed':
                    check(g['started'] is not None and g['ended'] == g['due'], 'completed actual duration')
                    if g['kind'] == 'teaching':
                        teacher = g['terms']['teacher']; student = next(a for a in g['roles'].values() if a != teacher)
                        recipe = g['terms']['recipe']
                        check(recipe in expected_skills[teacher] and recipe not in expected_skills[student], 'teaching ability origin')
                        expected_skills[student].append(recipe); expected_skills[student].sort()
                        expected_alchemy[student] = max(expected_alchemy[student], self.rules.recipes[recipe]['minimum_score'])
                    else:
                        check(isinstance(g['outputs'], list) and len(g['outputs']) == 2, 'output count')
                        for role, actor in g['roles'].items():
                            n = g['terms']['initiator_units'] if role == 'initiator' else 4-g['terms']['initiator_units']
                            out = [e for e in ev('Produced', origin=g['id']) if e['actor'] == actor]
                            check(len(out) == 1 and out[0]['item'] == 'res.compost' and out[0]['quantity'] == n
                                  and dict(owner=actor, lot=out[0]['lot'], quantity=n) in g['outputs'], 'cooperative output split')
                            expected_produced['res.compost'] += n
                else:
                    check(not g['outputs'], 'interrupted output')
        check(expected_skills == {a: p['supply_recipes'] for a, p in s['actors'].items()} and
              expected_alchemy == {a: p['alchemy'] for a, p in s['actors'].items()}, 'executable skills origin')
        locations = dict.fromkeys(s['actors'], 'valley'); withdrawn = Counter()
        records = list(q['history'].values())+list(q['jobs'].values())
        check(len({j['id'] for j in records}) == len(records), 'job identity')
        for j in sorted(records, key=lambda j: int(j['id'].split('.')[-1])):
            start = ev('JobStarted', work=j['id']); ends = ev('JobEnded', work=j['id'])
            check(len(start) == 1 and start[0]['at'] == j['started'] and start[0]['actor'] == j['actor'], 'job start evidence')
            check(all(j[k] == start[0]['job'][k] for k in j if k not in ('ended', 'outcome', 'due')), 'job origin')
            reference = j['agreement'] or j['id']
            self._command_origin(j['command_id'], j['actor'], (j['verb'],), j['terms'], reference, j['started'])
            if j['agreement'] is not None:
                g = q['agreements'][j['agreement']]
                check(j['due'] == g['due'], 'work occupancy duration')
            else:
                check(j['verb'] in ('travel', 'gather') and j['due'] == j['started']+300, 'job duration')
                if j['verb'] == 'gather':
                    source = q['sources'][j['terms']['source']]
                    check(locations[j['actor']] == source['place'] and integer(j['terms']['quantity'], 1, 10), 'gather location')
                    withdrawn[source['id']] += j['terms']['quantity']
                else:
                    check(j['terms']['place'] in PLACES[locations[j['actor']]], 'travel edge')
            if j['ended'] is None:
                check(not ends and q['jobs'].get(j['actor']) == j and s['actors'][j['actor']]['alive']
                      and (j['due'] is None or j['due'] > now) and not super()._busy(j['actor']), 'active exclusive body')
            else:
                check(len(ends) == 1 and ends[0]['at'] == j['ended'] and ends[0]['outcome'] == j['outcome']
                      and integer(j['ended'], j['started'], min(now, j['due'] or now)) and j['outcome'] in ('completed', 'cancelled', 'death'), 'ended job')
                if j['outcome'] == 'completed':
                    check(j['due'] == j['ended'], 'job completion time')
                    if j['verb'] == 'travel': locations[j['actor']] = j['terms']['place']
                    if j['verb'] == 'gather':
                        source = q['sources'][j['terms']['source']]; out = ev('Produced', origin=j['id'])
                        check(len(out) == 1 and out[0]['actor'] == j['actor'] and out[0]['item'] == source['item']
                              and out[0]['quantity'] == j['terms']['quantity'], 'gather actual output')
                        expected_produced[source['item']] += j['terms']['quantity']
        check(locations == q['locations'], 'personal location origin')
        for key, definition in SOURCES.items():
            source = q['sources'][key]
            stock, overflow, tick = definition['initial'], 0, 0
            for j in sorted((j for j in records if j['verb'] == 'gather' and j['terms']['source'] == key),
                            key=lambda j: (j['started'], int(j['id'].split('.')[-1]))):
                new_tick = (j['started']-q['initial']['at'])//DAY
                replenished = stock+(new_tick-tick)*definition['daily']
                overflow += max(0, replenished-definition['capacity'])
                stock = min(definition['capacity'], replenished)-j['terms']['quantity']
                check(stock >= 0, 'source historical availability')
                tick = new_tick
            new_tick = (now-q['initial']['at'])//DAY
            replenished = stock+(new_tick-tick)*definition['daily']
            overflow += max(0, replenished-definition['capacity']); stock = min(definition['capacity'], replenished)
            check(source['stock'] == stock and source['overflow'] == overflow, 'source regeneration history')
            check(all(source[k] == v for k, v in definition.items()) and source['ticks'] == (now-q['initial']['at'])//DAY
                  and source['withdrawn'] == withdrawn[key] and source['regenerated'] == source['ticks']*source['daily']
                  and integer(source['stock'], 0, source['capacity']) and integer(source['overflow'])
                  and source['stock']+source['overflow']+source['withdrawn'] == source['initial']+source['regenerated'], 'finite source ledger')
        members = {k: [] for k in ORGANIZATIONS}; contributions = {k: {} for k in ORGANIZATIONS}
        for e in ev('Organization'):
            t, actor, verb = e['terms'], e['actor'], e['verb']; key = e['organization']
            self._command_origin(e['command_id'], actor, (verb,), t, key, e['at'])
            if verb == 'organization_join':
                check(actor not in members[key], 'membership duplicate'); members[key].append(actor); members[key].sort()
            elif verb == 'organization_leave':
                check(actor in members[key], 'leave member'); members[key].remove(actor)
            else:
                check(actor in members[key], 'contribute member')
                contributions[key][actor] = contributions[key].get(actor, 0)+t['quantity']
        for key, definition in ORGANIZATIONS.items():
            org = q['organizations'][key]
            check(all(org[k] == v for k, v in definition.items()) and org['members'] == members[key]
                  and org['contributions'] == contributions[key] and len(org['members']) <= org['capacity'], 'organization origin')
        contributions_events = [e for e in ev('Organization') if e['verb'] == 'organization_contribute']
        check(len(q['escrow']) == len(contributions_events), 'custody count')
        for (key, entry), e in zip(q['escrow'].items(), contributions_events):
            lot, source = s['lots'][key], s['lots'][entry['source']]
            check(entry['organization'] == e['organization'] and entry['contributor'] == e['actor']
                  and entry['source'] == e['terms']['lot'] and lot['quantity'] == entry['quantity'] == e['terms']['quantity']
                  and lot['owner'] == entry['custodian'] and all(lot[k] == source[k] for k in
                  ('item', 'effective', 'created_at', 'expires', 'potency', 'lineage', 'location', 'label_made_at')), 'sealed custody origin')
        actual = Counter()
        for e in ev('Produced'):
            actual[e['item']] += e['quantity']; lot = s['lots'][e['lot']]
            check(lot['created_at'] == e['at'] and lot['item'] == e['item'] and lot['lineage'] == [e['origin']], 'produced lot origin')
        check(actual == expected_produced and all(q['produced'][k] == expected_produced[k] for k in self.rules.items), 'v55 production conservation')
