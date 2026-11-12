"""One authoritative G1 world with native, stateless preparation operators."""
import copy
import json

from .g1_execution import World as ReferenceWorld, need, integer, Rejected, SOURCE, TARGET
from .g1_rules import digest
from .preparation_rules import PreparationRules
from .native_growth import NativeGrowth

SCHEMA = 'g1-preparation/0.1'
VERBS = ('cultivate', 'train_control', 'breathe')


class World(ReferenceWorld):
    def __init__(self, state, native=None, rules=None):
        self.native = native or NativeGrowth()
        self._pending_command = None
        super().__init__(state, rules or PreparationRules())

    def command(self, cid, actor, verb, **terms):
        self._pending_command = (cid, actor, verb, terms)
        try:
            return super().command(cid, actor, verb, **terms)
        finally:
            self._pending_command = None

    def _transaction_backup(self):
        # A command never mutates a previous K snapshot or past append-only
        # record. Containers still copy, as current commands append/insert.
        s = self.state
        immutable = [p['K'] for p in s['actors'].values() if p['K'] is not None]
        immutable += list(s['events'])+list(s['receipts'].values())
        immutable += list(s['preparation']['history'].values())
        return copy.deepcopy(s, {id(value): value for value in immutable})

    @classmethod
    def fixture(cls, count=16, seed=1, rooms=2, world_id='g1-preparation-test', native=None):
        state = ReferenceWorld.fixture(count, seed, rooms, world_id).state
        state['content_bindings'] = PreparationRules().bindings
        native = native or NativeGrowth()
        state['preparation'] = dict(schema=SCHEMA, native_binding=native.binding,
            ordinary_capacity=max(1, count//2), calibration_capacity=1,
            jobs={}, history={}, origin='finite shared E1 seats and real calibration toolkit; complete self-study and assessed breath60 before T0')
        for p in state['actors'].values():
            p.update(roots=[50]*5, growth_remainder=[0, 1], control_work_s=0,
                     mana_remainder=0, breath_score=60, assessment_ready=True,
                     source_control=None)
        return cls(state, native)

    def restore(self, text):
        candidate = World(json.loads(text), self.native)
        self.state = candidate.state

    def _ordinary_count(self):
        return len(self.state['preparation']['jobs'])+sum(bool(p['wound'] and p['wound']['active'])
                                                          for p in self.state['actors'].values())

    def _busy(self, actor):
        return actor in self.state['preparation']['jobs'] or super()._busy(actor)

    def _apply(self, actor, verb, terms):
        s, r = self.state, self.rules
        need(actor in s['actors'], 'unknown_actor')
        p, prep = s['actors'][actor], s['preparation']
        need(p['alive'], 'actor_dead')
        if verb == 'cancel' and actor in prep['jobs']:
            need(not terms, 'unsupported_terms')
            job = prep['jobs'][actor]
            self._finish(job, 'cancelled')
            return job['id']
        if verb in ('start', 'resume', 'recover'):
            need(actor not in prep['jobs'], 'actor_busy')
            if verb == 'start':
                need(p['mana'] >= (p['mana_capacity']*4+4)//5, 'insufficient_mana')
            if verb == 'recover':
                need(self._ordinary_count() < prep['ordinary_capacity'], 'ordinary_seats_full')
        if verb not in VERBS:
            return super()._apply(actor, verb, terms)
        need(set(terms) == {'seconds'} and integer(terms['seconds'], 1, 360*r.day), 'duration_range')
        need(not self._busy(actor), 'actor_busy')
        need(self._ordinary_count() < prep['ordinary_capacity'], 'ordinary_seats_full')
        if verb == 'cultivate':
            need(p['chapter_learned'] and p['control'] >= 20 and p['meridians'] >= 40, 'growth_requirements')
            need(p['progress'] < 10000, 'bottleneck_full')
        elif verb == 'train_control':
            need(p['chapter_learned'] and p['assessment_ready'] and p['control'] < 100 and p['meridians'] >= 40,
                 'training_assessment_unbound')
            need(sum(j['verb'] == verb for j in prep['jobs'].values()) < prep['calibration_capacity'], 'calibration_tool_busy')
        else:
            need(p['breath_score'] in (30, 60, 80) and p['mana'] < p['mana_capacity'], 'breath_requirements')
        order = len(prep['history'])+len(prep['jobs'])+1
        key = 'work.'+str(order)
        initial = {k: copy.deepcopy(p[k]) for k in ('stage', 'method', 'roots', 'progress', 'growth_remainder',
            'control', 'control_work_s', 'mana', 'mana_capacity', 'mana_remainder', 'breath_score')}
        seconds = terms['seconds']
        if verb == 'cultivate':
            result = self.native.growth(p['stage'], p['method'], p['roots'],
                (p['progress'], *p['growth_remainder']), seconds)
            seconds = result[3]  # release at actual full accumulation, not an arbitrary job deadline
        job = dict(id=key, order=order, actor=actor, verb=verb, started=s['now'], due=s['now']+seconds,
                   work_s=0, requested_s=terms['seconds'], initial=initial, ended=None, outcome=None)
        prep['jobs'][actor] = job
        self._event('PreparationStarted', actor, work=key, verb=verb, seconds=seconds)
        return key

    def _result(self, job, elapsed):
        p = job['initial']
        if job['verb'] == 'cultivate':
            return self.native.growth(p['stage'], p['method'], p['roots'],
                                     (p['progress'], *p['growth_remainder']), elapsed)[:3]
        if job['verb'] == 'train_control':
            return self.native.training(p['control'], p['control_work_s'], elapsed)
        effective = max(0, elapsed-self.rules.breath['preparation_s'])
        return self.native.breath(p['mana'], p['mana_capacity'], p['breath_score'], p['mana_remainder'], effective)

    def _integrate_jobs(self, elapsed):
        for job in sorted(self.state['preparation']['jobs'].values(), key=lambda j: j['order']):
            p = self.state['actors'][job['actor']]
            job['work_s'] += elapsed
            values = self._result(job, job['work_s'])
            if job['verb'] == 'cultivate':
                p['progress'], n, d = values
                p['growth_remainder'] = [n, d]
            elif job['verb'] == 'train_control':
                old = p['control']
                p['control'], p['control_work_s'] = values
                for score in range(old+1, p['control']+1):
                    # Timestamp is assigned at the exact assessment boundary by advance().
                    self._event('ControlPointAssessed', p['id'], work=job['id'], score=score)
            else:
                p['mana'], p['mana_remainder'] = values

    def _finish(self, job, outcome):
        job.update(ended=self.state['now'], outcome=outcome)
        self.state['preparation']['jobs'].pop(job['actor'])
        self.state['preparation']['history'][job['id']] = job
        self._event('PreparationEnded', job['actor'], work=job['id'], outcome=outcome)

    def _backlash(self, a, guard_allowed=False):
        p = self.state['actors'][a['actor']]
        was_foundation = p['stage'] == TARGET
        job = self.state['preparation']['jobs'].get(a['actor'])
        if was_foundation and job:
            self._finish(job, 'realm_changed')
        super()._backlash(a, guard_allowed)
        if was_foundation:
            p.update(control=p['source_control'], chapter_learned=True, source_control=None, control_work_s=0)
            if p['mana'] == p['mana_capacity']:
                p['mana_remainder'] = 0

    def _boundary(self):
        s = self.state
        before = {k: p['stage'] for k, p in s['actors'].items()}
        super()._boundary()
        for actor, p in sorted(s['actors'].items()):
            if before[actor] == SOURCE and p['stage'] == TARGET:
                p.update(source_control=p['control'], control=0, control_work_s=0, chapter_learned=False)
        for job in sorted(list(s['preparation']['jobs'].values()), key=lambda j: j['order']):
            p = s['actors'][job['actor']]
            if not p['alive'] or job['due'] <= s['now']:
                self._finish(job, 'completed' if p['alive'] else 'death')

    def advance(self, seconds):
        if not integer(seconds) or self.state['now']+seconds >= 2**63:
            raise ValueError('advance seconds')
        s, r = self.state, self.rules
        target = s['now']+seconds
        while s['now'] < target:
            dates = [target, s['now']+360*r.day, *self._extra_boundaries()]
            for a in s['attempts'].values():
                if a['phase'] != 'terminal':
                    dates.extend(t for t in (a['due'], None if a['deadline'] is None else a['deadline']+1) if t is not None)
            for job in s['preparation']['jobs'].values():
                dates.append(job['due'])
                if job['verb'] == 'train_control':
                    p = s['actors'][job['actor']]
                    if p['control'] < 100:
                        band = next(b for b in r.control_bands if b['from'] <= p['control'] < b['to'])
                        dates.append(s['now']+band['hours_per_point']*3600-p['control_work_s'])
            for p in s['actors'].values():
                if p['alive']:
                    dates.append(p['birth_at']+p['life_limit_s']-p['life_debt_s'])
                    if p['wound'] and p['wound']['active']:
                        dates.append(s['now']+p['wound']['required_s']-p['wound']['work_s'])
            boundary = min(dates)
            if boundary <= s['now']:
                raise ValueError('invalid preparation boundary')
            elapsed = boundary-s['now']
            # Event timestamps use the shared boundary; all actual work is for
            # the elapsed interval, before same-second death/phase resolution.
            s['now'] = boundary
            self._integrate_jobs(elapsed)
            self._integrate_extra(elapsed)
            for a in s['attempts'].values():
                if a['phase'] == 'stabilizing':
                    a['work_s'] += elapsed
            for p in s['actors'].values():
                if p['wound'] and p['wound']['active']:
                    p['wound']['work_s'] += elapsed
            self._boundary()
        self.validate()

    def _extra_boundaries(self):
        return []

    def _integrate_extra(self, elapsed):
        pass

    def observe(self, actor):
        view = super().observe(actor)
        p = self.state['actors'][actor]
        prep = self.state['preparation']
        job = prep['jobs'].get(actor)
        view['schema'] = 'g1-prepared-personal-view/0.1'
        view['preparation'] = dict(schema=SCHEMA,
            ongoing={k: job[k] for k in ('id', 'verb', 'started', 'due', 'work_s')} if job else None,
            ordinary_capacity=prep['ordinary_capacity'], ordinary_occupied=self._ordinary_count(),
            calibration_capacity=prep['calibration_capacity'],
            calibration_occupied=sum(j['verb'] == 'train_control' for j in prep['jobs'].values()),
            breath_score=p['breath_score'], control_work_s=p['control_work_s'],
            recovery_active=bool(p['wound'] and p['wound']['active']))
        if view['attempt']:
            view['attempt']['due'] = self._active(actor)['due']
        p['K'] = copy.deepcopy(view)
        return view

    def validate(self):
        # One ephemeral execution-only index per validation, never a persisted
        # truth cache and never a policy input. Avoid N scans of the same past.
        index = {'attempt': {}, 'actor': {}}
        for e in self.state['events']:
            if 'attempt' in e:
                index['attempt'].setdefault(e['attempt'], []).append(e)
            index['actor'].setdefault(e['actor'], []).append(e)
        self._validation_event_index = index
        try:
            super().validate()
        finally:
            self._validation_event_index = None
        self._validate_preparation()

    def _validate_preparation(self):
        s, r = self.state, self.rules
        prep = s.get('preparation')
        if not prep or prep['schema'] != SCHEMA or prep['native_binding'] != self.native.binding:
            raise ValueError('preparation schema/native binding')
        if (not integer(prep['ordinary_capacity'], 1, 500) or
                not integer(prep['calibration_capacity'], 1, 500) or self._ordinary_count() > prep['ordinary_capacity'] or
                sum(j['verb'] == 'train_control' for j in prep['jobs'].values()) > prep['calibration_capacity']):
            raise ValueError('preparation capacity')
        for actor, p in s['actors'].items():
            if (not isinstance(p['growth_remainder'], list) or len(p['growth_remainder']) != 2 or
                not all(integer(x) for x in p['growth_remainder']) or p['growth_remainder'][1] <= p['growth_remainder'][0] or
                not integer(p['mana_remainder'], 0, 36000000-1) or type(p['assessment_ready']) is not bool):
                raise ValueError('preparation personal fields')
            self.native.training(p['control'], p['control_work_s'], 0)
            if p['stage'] == TARGET and (p['chapter_learned'] or p['control'] != 0 or p['source_control'] is None):
                raise ValueError('new realm knowledge/control not granted')
        records = list(prep['history'].items())+[(j['id'], j) for j in prep['jobs'].values()]
        starts = {}
        for record in s['receipts'].values():
            request, receipt = record['request'], record['receipt']
            if receipt['accepted'] and request['verb'] in VERBS:
                starts.setdefault(receipt['reference'], []).append(record)
        events = {}
        for event in s['events']:
            if event['kind'] == 'PreparationStarted':
                events.setdefault(event['work'], []).append(event)
        if sorted(j['order'] for _, j in records) != list(range(1, len(records)+1)):
            raise ValueError('preparation commit order')
        for key, job in records:
            if (job['id'] != key or job['actor'] not in s['actors'] or job['verb'] not in VERBS or
                    not integer(job['started'], 0, s['now']) or not integer(job['due'], job['started']+1) or
                    not integer(job['requested_s'], 1, 360*r.day)):
                raise ValueError('preparation job fields')
            origin = starts.get(key, [])
            pending = self._pending_command
            if len(origin) == 1:
                request = origin[0]['request']
                valid_origin = (origin[0]['at'] == job['started'] and request['actor'] == job['actor'] and
                    request['verb'] == job['verb'] and request['terms'] == {'seconds': job['requested_s']})
            else:
                valid_origin = (not origin and pending is not None and pending[1:] ==
                    (job['actor'], job['verb'], {'seconds': job['requested_s']}) and job['started'] == s['now'])
            start_events = events.get(key, [])
            if (not valid_origin or len(start_events) != 1 or start_events[0]['at'] != job['started'] or
                    start_events[0]['actor'] != job['actor'] or start_events[0]['verb'] != job['verb'] or
                    start_events[0]['seconds'] != job['due']-job['started']):
                raise ValueError('preparation execution origin/timing')
            expected_duration = job['requested_s']
            initial = job['initial']
            if job['verb'] == 'cultivate':
                expected_duration = self.native.growth(initial['stage'], initial['method'], initial['roots'],
                    (initial['progress'], *initial['growth_remainder']), job['requested_s'])[3]
            if job['due'] != job['started']+expected_duration:
                raise ValueError('preparation requested duration')
            end = s['now'] if job['ended'] is None else job['ended']
            if not integer(end, job['started'], min(s['now'], job['due'])) or job['work_s'] != end-job['started']:
                raise ValueError('preparation actual work binding')
            active = job['ended'] is None
            if active != (job['actor'] in prep['jobs'] and prep['jobs'][job['actor']]['id'] == key):
                raise ValueError('preparation backlink')
            if active:
                p = s['actors'][job['actor']]
                if any(initial[k] != p[k] for k in ('stage', 'method', 'roots', 'mana_capacity', 'breath_score')):
                    raise ValueError('preparation actual source binding')
                attempt = self._active(job['actor'])
                if not p['alive'] or (attempt and attempt['phase'] in ('settling', 'condensing', 'stabilizing', 'resettling')) or (p['wound'] and p['wound']['active']):
                    raise ValueError('simultaneous personal work')
                values = self._result(job, job['work_s'])
                actual = ((p['progress'], *p['growth_remainder']) if job['verb'] == 'cultivate' else
                    (p['control'], p['control_work_s']) if job['verb'] == 'train_control' else (p['mana'], p['mana_remainder']))
                if values != actual:
                    raise ValueError('preparation native result binding')
