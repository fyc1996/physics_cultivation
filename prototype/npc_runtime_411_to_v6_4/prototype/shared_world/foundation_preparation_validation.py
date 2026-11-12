"""Versioned D2 validator: preserve all checks; current-realm learning is validated by PracticeWorld.
Frozen original g1_preparation.py is not changed.
"""
from .g1_preparation import SCHEMA,VERBS
from .g1_execution import integer,TARGET

class FoundationPreparationValidation:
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
            if p['stage'] == TARGET and p['source_control'] is None:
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
