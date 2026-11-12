"""Versioned allowlist projection; publish independent personal K once at the end.
Copied field rules from the frozen layered projection, not runtime source rewriting.
No cross-actor observation cache or hidden world fields are exposed.
"""
import copy
from .message_throughput import World as Previous
from . import g1_execution as layer0
from . import g1_preparation as layer1
from . import g1_supply as layer2
from . import g1_information as layer3
from . import continuation as layer4
from . import responsive_continuation as layer5
from . import foundation_practice as layer6

class World(Previous):
    def observe(self, actor):
        # g1_execution visibility rules, in original order.
        s = self.state
        p = s['actors'][actor]
        previous = p['K']
        a = self._active(actor)
        view = dict(schema='g1-personal-view/0.1', actor=actor, at=s['now'], version=previous['version'] + 1 if previous else 1, self={k: copy.deepcopy(p[k]) for k in ('id', 'stage', 'method', 'progress', 'control', 'mana', 'mana_capacity', 'alive', 'money', 'chapter_learned', 'recovery_learned')}, inventory=[dict(id=view['id'], item=view['item'], quantity=view['quantity']) for _, view in sorted(s['lots'].items()) if view['owner'] == actor], attempt={k: a[k] for k in ('id', 'phase', 'work_s', 'deadline')} if a else None, backlash_present=p['wound'] is not None, rooms=dict(capacity=s['room_capacity'], occupied=self._room_count()), offers=[copy.deepcopy(o) for _, o in sorted(s['offers'].items())], events=[copy.deepcopy(e) for e in s['events'] if actor in (e['actor'], e['other'])], evidence=dict(self='direct_practice', offers='public_notice', efficacy='unknown', meridians='unknown'))
        # g1_preparation visibility rules, in original order.
        p = self.state['actors'][actor]
        prep = self.state['preparation']
        job = prep['jobs'].get(actor)
        view['schema'] = 'g1-prepared-personal-view/0.1'
        view['preparation'] = dict(schema=layer1.SCHEMA, ongoing={k: job[k] for k in ('id', 'verb', 'started', 'due', 'work_s')} if job else None, ordinary_capacity=prep['ordinary_capacity'], ordinary_occupied=self._ordinary_count(), calibration_capacity=prep['calibration_capacity'], calibration_occupied=sum((j['verb'] == 'train_control' for j in prep['jobs'].values())), breath_score=p['breath_score'], control_work_s=p['control_work_s'], recovery_active=bool(p['wound'] and p['wound']['active']))
        if view['attempt']:
            view['attempt']['due'] = self._active(actor)['due']
        # g1_supply visibility rules, in original order.
        s, r = (self.state, self.rules)
        supply = s['supply']
        for row in view['inventory']:
            row['label_made_at'] = s['lots'][row['id']]['label_made_at']
            row['label_evidence'] = 'declared_label_not_efficacy'
        for row in view['offers']:
            row['label_made_at'] = s['lots'][row['lot']]['label_made_at']
            row['label_evidence'] = 'seller_item_label'
        job = supply['jobs'].get(actor)
        view['supply'] = dict(schema=layer2.SCHEMA, role=s['actors'][actor]['supply_role'], ongoing={k: job[k] for k in ('id', 'verb', 'due')} if job else None, plants=[dict(id=p['id'], alive=p['alive'], herb_ready=p['growth_s'] >= 360 * r.day, seed_ready=p['growth_s'] >= 450 * r.day, deficit_warning=p['deficit_since'] is not None and s['now'] >= p['deficit_since'] + r.plant['deficit_grace_days'] * r.day) for _, p in sorted(supply['plants'].items()) if p['owner'] == actor], recipes=list(s['actors'][actor]['supply_recipes']), furnace_busy=any((j['verb'] == 'make' for j in supply['jobs'].values())), label_shelf_days={item: m['shelf_life_days'] for item, m in r.materials.items()})
        view['schema'] = 'g1-supplied-personal-view/0.1'
        # g1_information visibility rules, in original order.
        info = self.state['information']
        labels = info['labels'][actor]
        for row in view['inventory']:
            record = labels.get(row['id'])
            row['label_made_at'] = record['value'] if record else None
            row['label_evidence'] = 'observed_mark_not_quality' if record and record['source'] == 'mark_read' else record['source'] if record else 'unknown'
        for row in view['offers']:
            row['label_made_at'] = self.state['offers'][row['id']]['label_claim']
            row['label_evidence'] = 'seller_statement'
            row.pop('claim_origin', None)
        job = info['jobs'].get(actor)
        view['information'] = dict(schema=layer3.SCHEMA, labels=copy.deepcopy(labels), statements=copy.deepcopy(info['statements'][actor]), ongoing={k: job[k] for k in ('id', 'lot', 'started', 'due')} if job else None, failures=[dict(at=e['at'], attempt=e['attempt'], inputs=copy.deepcopy(info['input_commits'][e['attempt']]['inputs'])) for e in self.state['events'] if e['actor'] == actor and e['kind'] == 'MaterialPreparationFailed'])
        view['schema'] = 'g1-informed-personal-view/0.1'
        # continuation visibility rules, in original order.
        c = self.state['continuation']
        j = c['jobs'].get(actor)
        view['continuation'] = dict(schema=layer4.SCHEMA, theory_seconds=c['theory'][actor], required_theory_seconds=layer4.THEORY, today_seconds=c['daily'][actor].get(str(self.state['now'] // layer4.DAY), 0), daily_cap_seconds=layer4.CAP, ongoing=copy.deepcopy(j), copies=[copy.deepcopy(b) for b in c['copies'].values() if actor in (b['owner'], b['holder'])], offers=[{k: c['offers'][key][k] for k in ('id', 'owner', 'copy', 'price', 'posted', 'expires', 'status')} for key in sorted(c['offers'])])
        # responsive_continuation visibility rules, in original order.
        r = self.state['responsive']
        c = self.state['continuation']
        view['continuation']['offers'] = [o for o in view['continuation']['offers'] if c['offers'][o['id']].get('access_mode') != 'self']
        view['responsive'] = dict(schema=layer5.SCHEMA, messages=[dict(id=m['notice'], order=r['notices'][m['notice']]['order'], received_at=m['received_at'], **r['notices'][m['notice']]['payload']) for m in r['inboxes'][actor] if m['received_at'] is not None])
        # foundation_practice visibility rules, in original order.
        q = self.state['practice']
        now = self.state['now']
        private_quotes = {u['offer'] for u in q['uses'].values()}
        view['continuation']['offers'] = [o for o in view['continuation']['offers'] if o['id'] not in private_quotes]
        view['practice'] = dict(schema=layer6.SCHEMA, progress_seconds=q['progress'][actor], required_practice_seconds=480 * 3600, evidence=copy.deepcopy(q['evidence'][actor]), ongoing=copy.deepcopy(q['jobs'].get(actor)), sources=[copy.deepcopy(source) for source in q['sources'].values() if source['published'] or source['owner'] == actor], access=[{k: a[k] for k in ('id', 'owner', 'copy', 'price', 'posted', 'expires', 'revoked_at')} for a in q['access'].values()], today_seconds=q['daily'][actor].get(str(now // layer6.DAY), 0) + view['continuation']['today_seconds'] + self._control_day(actor, str(now // layer6.DAY)), available_seconds=self._learning_left(actor), proficiency=30 if self.state['actors'][actor]['chapter_learned'] and self.state['actors'][actor]['stage'] == layer6.TARGET else 0, tool_occupied=self._tool_occupied(), tool_capacity=self.state['preparation']['calibration_capacity'])
        if view['practice']['sources']:
            view['practice']['procedure'] = copy.deepcopy(self.practice_rules['exercises'])
        self.state['actors'][actor]['K'] = copy.deepcopy(view)
        return view
