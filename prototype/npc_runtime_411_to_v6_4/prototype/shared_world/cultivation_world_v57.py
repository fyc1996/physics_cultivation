"""Open cultivation content over the v56 clock, inventories and consent engine.

The three inherited place IDs stay stable in commands and checkpoints. The
content projection names the places and presents local opportunities in them.
"""
from collections import Counter
from copy import deepcopy

from .brain_runtime_v56 import SocialWorld as PreviousWorld
from .g1_execution import Rejected, integer, need
from .social_v54 import DAY


SCHEMA = 'cultivation-world/0.5.7'
STORE = 'cultivation_v57'
EVENT_PREFIX = 'Cultivation'
DEFAULT_VARIANT = 'market'
VARIANTS = ('market', 'herb_valley', 'workshops')
PLACES = {
    'valley': ('workshops', '炎窟作坊'),
    'fields': ('herb_valley', '长汀药谷'),
    'guild': ('market', '双溪坊'),
}
STARTS = {name: place for place, (name, _) in PLACES.items()}
HERB = 'res.dew_herb'
SCROLL = 'unit.tech.inspect_herb'
FURNACE = 'facility.red_guild_furnace'
SECT = 'valley_guild'
RECIPE = 'proc.medium1'
DUTY_GRAMS = 10
GATHER_GRAMS = 10
PATCHES = {
    'dew.spring_bank': ('泉畔凝露草', 85),
    'dew.dry_slope': ('坡地凝露草', 45),
}
STOCK = {
    'market': (70, 60),
    'herb_valley': (60, 80),
    'workshops': (50, 60),
}
WORK_SECONDS = {'cultivation_study': 600, 'cultivation_identify': 120}


def _sources(variant):
    return {key: dict(id=key, place='fields', item=HERB, capacity=stock, initial=stock, daily=0)
            for key, stock in zip(PATCHES, STOCK[variant])}


class SocialWorld(PreviousWorld):
    @classmethod
    def fixture(cls, count=8, seed=1, variant=DEFAULT_VARIANT, **kwargs):
        if not isinstance(variant, str) or variant not in VARIANTS:
            raise ValueError('unknown v57 cultivation variant')
        base = PreviousWorld.fixture(count=count, seed=seed, **kwargs)
        # Finite workshop stock, declared before the first command.
        base._fund(kwargs.get('maker', 'actor.1'), 'res.binder', 100)
        s = base.state
        s['social_v55']['sources'].update({
            key: dict(source, stock=source['initial'], regenerated=0, overflow=0, withdrawn=0, ticks=0)
            for key, source in _sources(variant).items()
        })
        s[STORE] = dict(schema=SCHEMA, variant=variant, jobs={}, knowledge={}, assays={})
        world = cls(s, base.native)
        if STARTS[variant] != 'valley':
            # Record the focal actor's arrival through inherited travel. The
            # first playable observation follows arrival with an idle body.
            receipt = world.command('v57.initial_arrival', 'actor.0', 'travel', place=STARTS[variant])
            if not receipt['accepted']:
                raise ValueError('v57 fixture arrival: ' + receipt['reason'])
            world.advance(300)
        return world

    def _busy(self, actor):
        return actor in self.state.get(STORE, {}).get('jobs', {}) or super()._busy(actor)

    def _extra_boundaries(self):
        return [*super()._extra_boundaries(),
                *(j['due'] for j in self.state.get(STORE, {}).get('jobs', {}).values())]

    def _place(self, actor):
        return self.state['social_v55']['locations'][actor]

    def _facility_access(self, actor):
        society = self.state['social_v55']
        member = actor in society['organizations'][SECT]['members']
        grams = 0
        if member:
            for event in reversed(self.state['events']):
                if (event['kind'], event['actor'], event.get('organization')) != ('SocietyOrganization', actor, SECT):
                    continue
                if event['verb'] == 'organization_join':
                    break
                if event['verb'] == 'organization_contribute':
                    terms = event['terms']
                    if self.state['lots'][terms['lot']]['item'] == HERB:
                        grams += terms['quantity']
        licensed = RECIPE in society['initial']['skills'][actor]
        return dict(authorized=licensed or grams >= DUTY_GRAMS, licensed=licensed,
                    member=member, contributed_grams=grams, required_grams=DUTY_GRAMS)

    def _produce55(self, actor, item, quantity, origin):
        output = super()._produce55(actor, item, quantity, origin)
        if item == HERB and STORE in self.state:
            job = self.state['social_v55']['jobs'][actor]
            self.state['lots'][output['lot']]['potency'] = PATCHES[job['terms']['source']][1]
        return output

    def _finish55(self, agreement, outcome):
        super()._finish55(agreement, outcome)
        if (STORE in self.state and outcome == 'completed' and agreement['kind'] == 'teaching'
                and agreement['terms']['recipe'] == RECIPE):
            student = next(a for a in agreement['roles'].values() if a != agreement['terms']['teacher'])
            self.state['actors'][student].update(flame_score=60, cast_control_capacity=1)

    def _apply(self, actor, verb, terms):
        if STORE not in self.state:
            return super()._apply(actor, verb, terms)
        s = self.state
        q = s[STORE]
        if verb == 'make' and terms.get('recipe') == RECIPE and actor in s['actors']:
            need(self._place(actor) == 'valley', 'facility_not_local')
            need(self._facility_access(actor)['authorized'], 'furnace_access_required')
        if verb == 'cancel' and actor in q['jobs']:
            need(not terms, 'unsupported_terms')
            job = q['jobs'][actor]
            self._finish_cultivation(job, 'cancelled')
            return job['id']
        if verb not in WORK_SECONDS:
            return super()._apply(actor, verb, terms)
        need(actor in s['actors'] and s['actors'][actor]['alive'], 'actor_dead_or_unknown')
        need(not self._busy(actor), 'actor_busy')
        if verb == 'cultivation_study':
            need(terms == {'scroll': SCROLL}, 'cultivation_scroll_terms')
            need(self._place(actor) == 'guild', 'scroll_not_local')
            need(actor not in q['knowledge'], 'scroll_already_learned')
            need(not any(j['verb'] == verb for j in q['jobs'].values()), 'scroll_in_use')
        else:
            need(set(terms) == {'lot'} and isinstance(terms['lot'], str), 'cultivation_assay_terms')
            need(actor in q['knowledge'], 'herb_technique_unlearned')
            self._stock(actor, [dict(lot=terms['lot'], quantity=1)])
            need(s['lots'][terms['lot']]['item'] == HERB, 'not_medicinal_herb')
        cid = self._pending_command[0]
        key = f'cultivation-work.{s["sequence"]+1}'
        job = dict(id=key, actor=actor, verb=verb, terms=deepcopy(terms), started=s['now'],
                   due=s['now']+WORK_SECONDS[verb])
        q['jobs'][actor] = job
        self._event('CultivationJobStarted', actor, work=key, job=deepcopy(job), command_id=cid)
        return key

    def _assay(self, lot, at):
        shelf = self.rules.materials[HERB]['shelf_life_days'] * DAY
        freshness = max(0, 100 * (lot['created_at']+shelf-at) // shelf)
        return dict(at=at, potency=lot['potency'], freshness=freshness,
                    qualified=bool(lot['effective'] and freshness >= 40 and (lot['potency'] or 0) >= 60))

    def _finish_cultivation(self, job, outcome):
        s = self.state
        q = s[STORE]
        actor, now = job['actor'], s['now']
        result = None
        if outcome == 'completed':
            if job['verb'] == 'cultivation_study':
                q['knowledge'][actor] = now
                result = SCROLL
            else:
                key = job['terms']['lot']
                lot = s['lots'][key]
                if lot['owner'] == actor and lot['quantity'] and key not in s['social_v55']['escrow']:
                    result = self._assay(lot, now)
                    q['assays'].setdefault(actor, {})[key] = result
                else:
                    outcome = 'sample_unavailable'
        del q['jobs'][actor]
        self._event('CultivationJobEnded', actor, work=job['id'], outcome=outcome,
                    result=deepcopy(result), command_id=self._pending_command[0] if outcome == 'cancelled' else None)

    def _boundary(self):
        super()._boundary()
        s = self.state
        active = s.get(STORE, {}).get('jobs', {})
        for job in sorted(active.values(), key=lambda j: int(j['id'].split('.')[-1])):
            if not s['actors'][job['actor']]['alive']:
                self._finish_cultivation(job, 'death')
            elif job['due'] <= s['now']:
                self._finish_cultivation(job, 'completed')

    def observe(self, actor):
        with self._lock:
            view = super().observe(actor)
            if STORE not in self.state:
                return view
            s = self.state
            q = s[STORE]
            place = self._place(actor)
            location, title = PLACES[place]
            society = view['society']
            sources = [dict(id=r['id'], title=PATCHES[r['id']][0], item=HERB,
                            available=r['stock'] >= GATHER_GRAMS, quantity=GATHER_GRAMS, seconds=300)
                       for r in society['sources'] if r['id'] in PATCHES]
            society['sources'] = [r for r in society['sources'] if r['id'] not in PATCHES]
            society['opportunities'] = [r for r in society['opportunities']
                                        if r.get('source') not in PATCHES]
            if not self._facility_access(actor)['authorized']:
                society['opportunities'] = [r for r in society['opportunities'] if r.get('recipe') != RECIPE]
            inventory = {r['id'] for r in view['inventory'] if r['quantity'] > 0}
            assays = {k: v for k, v in q['assays'].get(actor, {}).items() if k in inventory}
            job = q['jobs'].get(actor)
            jobs = [job] if job else []
            if job:
                society['jobs'] = deepcopy(jobs)
                view['active_work'] = deepcopy(job)
            as_actor = s['actors'][actor]
            view['cultivation'] = deepcopy(dict(
                schema=SCHEMA, location=location, title=title, jobs=jobs,
                knowledge=[SCROLL] if actor in q['knowledge'] else [], assays=assays,
                scrolls=[dict(id=SCROLL, title='藏息传承·察药抄本', seconds=WORK_SECONDS['cultivation_study'],
                              available=not any(j['verb'] == 'cultivation_study' for j in q['jobs'].values()))]
                        if place == 'guild' else [],
                sources=sources,
                sect=dict(id=SECT, title='赤炉会馆', **self._facility_access(actor)),
                facility=dict(id=FURNACE, title='炎窟作坊·炼制炉', local=place == 'valley',
                              busy=view['supply']['furnace_busy'] if place == 'valley' else None,
                              controlled_heat=as_actor['flame_score'] >= 60 and as_actor['cast_control_capacity'] >= 1,
                              recipe=RECIPE, seconds=14410,
                              inputs={**{r['resource_ref']: r['quantity'] for r in self.rules.recipes[RECIPE]['inputs']},
                                      'res.charcoal': (self.rules.recipes[RECIPE]['fuel_heat_units']
                                                       +self.rules.fuel_per_g-1)//self.rules.fuel_per_g})))
            for event in view['events']:
                if event['kind'].startswith(EVENT_PREFIX):
                    event.pop('command_id', None)
            as_actor['K'] = deepcopy(view)
            return view

    def validate(self):
        super().validate()
        s = self.state
        if 'social_v55' not in s:
            return
        try:
            self._validate_cultivation()
        except (KeyError, TypeError, IndexError, Rejected) as error:
            raise ValueError('v57 save fields: ' + str(error)) from error

    def _validate_cultivation(self):
        s = self.state
        society = s['social_v55']
        sources = society['sources']

        def check(ok, reason):
            if not ok:
                raise ValueError('v57 save ' + reason)

        if STORE not in s:
            check(not (sources.keys() & PATCHES.keys())
                  and not any(e['kind'].startswith(EVENT_PREFIX) for e in s['events']), 'content store missing')
            return
        q = s[STORE]
        check(q['schema'] == SCHEMA and q['variant'] in VARIANTS, 'schema/variant')
        gathered = Counter()
        for j in (*society['history'].values(), *society['jobs'].values()):
            if j['verb'] == 'gather' and j['terms']['source'] in PATCHES:
                gathered[j['terms']['source']] += j['terms']['quantity']
        for key, source in _sources(q['variant']).items():
            check(sources[key] == dict(source, stock=source['initial']-gathered[key],
                                       withdrawn=gathered[key], regenerated=0, overflow=0,
                                       ticks=(s['now']-society['initial']['at'])//DAY)
                  and 0 <= gathered[key] <= source['initial'], 'finite herb stock')

        jobs, knowledge, assays = {}, {}, {}
        qualified = {a for a, skills in society['initial']['skills'].items() if RECIPE in skills}
        locations = dict.fromkeys(s['actors'], 'valley')
        for event in s['events']:
            kind, actor, at = event['kind'], event['actor'], event['at']
            if kind == 'SocietyProduced' and event['item'] == HERB:
                job = society['history'][event['origin']]
                lot = s['lots'][event['lot']]
                check(lot['potency'] == PATCHES[job['terms']['source']][1] and lot['effective']
                      and lot['expires'] == at+self.rules.materials[HERB]['shelf_life_days']*DAY,
                      'real harvested batch')
            elif kind == 'SocietySkillLearned' and event['recipe'] == RECIPE:
                check(event['other'] in qualified, 'controlled heat instruction origin')
                qualified.add(actor)
            elif kind == 'SocietyJobEnded' and event['outcome'] == 'completed':
                job = society['history'][event['work']]
                if job['verb'] == 'travel':
                    locations[actor] = job['terms']['place']
            elif kind == 'CultivationJobStarted':
                job = event['job']
                verb, terms = job['verb'], job['terms']
                key = f'cultivation-work.{event["sequence"]}'
                check(actor in s['actors'] and actor not in jobs and event['work'] == key and
                      job == dict(id=key, actor=actor, verb=verb, terms=terms, started=at,
                                  due=at+WORK_SECONDS[verb]), 'work start')
                self._command_origin(event['command_id'], actor, (verb,), terms, key, at)
                if verb == 'cultivation_study':
                    check(terms == {'scroll': SCROLL} and locations[actor] == 'guild'
                          and actor not in knowledge and not any(j['verb'] == verb for j in jobs.values()),
                          'study access')
                else:
                    check(set(terms) == {'lot'} and actor in knowledge and
                          s['lots'][terms['lot']]['item'] == HERB, 'assay source')
                jobs[actor] = job
            elif kind == 'CultivationJobEnded':
                job = jobs.pop(actor)
                outcome = event['outcome']
                check(event['work'] == job['id'] and integer(at, job['started'], job['due'])
                      and outcome in ('cancelled', 'death', 'completed', 'sample_unavailable'), 'work end')
                result = None
                if outcome == 'cancelled':
                    self._command_origin(event['command_id'], actor, ('cancel',), {}, job['id'], at)
                elif outcome == 'completed':
                    check(at == job['due'], 'work duration')
                    if job['verb'] == 'cultivation_study':
                        knowledge[actor] = at
                        result = SCROLL
                    else:
                        lot = job['terms']['lot']
                        result = self._assay(s['lots'][lot], at)
                        assays.setdefault(actor, {})[lot] = result
                elif outcome == 'sample_unavailable':
                    check(at == job['due'] and job['verb'] == 'cultivation_identify', 'lost sample duration')
                check(event['result'] == result, 'work result')
            else:
                check(not kind.startswith(EVENT_PREFIX), 'unknown event')
        check((jobs, knowledge, assays) == (q['jobs'], q['knowledge'], q['assays']), 'personal evidence ledger')
        check(all(s['actors'][actor]['alive'] and job['due'] > s['now'] and not super(SocialWorld, self)._busy(actor)
                  for actor, job in jobs.items()), 'exclusive work')
        check(all((p['flame_score'], p['cast_control_capacity']) == ((60, 1) if a in qualified else (0, 0))
                  for a, p in s['actors'].items()), 'executable controlled heat origin')


def options(view):
    """Return cultivation action rows from one personal observation."""
    content = view.get('cultivation')
    if not content or not view['self']['alive']:
        return []
    rows = []
    actor = view['actor']
    society = view['society']
    facility = content['facility']
    sect = content['sect']
    inventory = [r for r in view['inventory'] if r['quantity'] > 0]
    counts = Counter()
    for lot in inventory:
        counts[lot['item']] += lot['quantity']

    def add(verb, target, objective, route, domain, terms, **facts):
        rows.append(dict(action=dict(verb=verb, terms=terms), target=target, objective=objective,
                         route=route, domain=domain, facts54=facts))

    if content['jobs']:
        job = content['jobs'][0]
        add('cancel', job['id'], 'learning.skill', 'cancel', 'cultivation', {}, exit=1.)
    busy = bool(view.get('active_work') or society.get('jobs') or view.get('attempt')
                or view.get('preparation', {}).get('recovery_active')
                or any(view.get(k, {}).get('ongoing') for k in ('supply', 'preparation', 'practice',
                                                               'continuation', 'information')))
    if busy:
        return rows

    for passage in society['opportunities']:
        if passage['kind'] == 'travel':
            place = passage['place']
            add('travel', place, 'exploration.discover', 'travel', 'exploration', dict(place=place),
                time=passage['seconds']/DAY)
    for scroll in content['scrolls']:
        if scroll['available'] and scroll['id'] not in content['knowledge']:
            add('cultivation_study', scroll['id'], 'learning.skill', 'study', 'cultivation',
                dict(scroll=scroll['id']), progress=1., time=scroll['seconds']/DAY)
    for source in content['sources']:
        if source['available']:
            add('gather', source['id'], 'resources.materials', 'gather', 'cultivation',
                dict(source=source['id'], quantity=source['quantity']), time=source['seconds']/DAY,
                quantity=source['quantity']/50, uncertainty=.5)
    herbs = [r for r in inventory if r['item'] == HERB]
    for lot in herbs:
        if SCROLL in content['knowledge'] and lot['id'] not in content['assays']:
            add('cultivation_identify', lot['id'], 'learning.skill', 'identify', 'cultivation',
                dict(lot=lot['id']), progress=.2, time=WORK_SECONDS['cultivation_identify']/DAY)
    for org in society['organizations']:
        if org['id'] != SECT:
            continue
        if org['member'] and org['place'] == society['location'] and sect['contributed_grams'] < sect['required_grams']:
            lot = next(iter(herbs), None)
            if lot:
                grams = min(lot['quantity'], sect['required_grams']-sect['contributed_grams'])
                add('organization_contribute', SECT, 'organization.belong', 'contribute', 'organization',
                    dict(organization=SECT, lot=lot['id'], quantity=grams), contribution=grams/DUTY_GRAMS)
        elif not org['member'] and org['vacancies'] > 0:
            add('organization_join', SECT, 'organization.belong', 'participate', 'organization',
                dict(organization=SECT), commitment=.2)

    ready = (facility['local'] and not facility['busy'] and sect['authorized']
             and facility['controlled_heat'] and facility['recipe'] in society['skills']
             and view['self']['mana'] >= 1 and all(counts[k] >= n for k, n in facility['inputs'].items()))
    if ready:
        add('make', facility['id'], 'resources.materials', 'produce', 'cultivation',
            dict(recipe=facility['recipe'], heat='controlled'), perform=1., time=facility['seconds']/DAY)
        for order in view.get('interactions', {}).get('obligations', []):
            if (order['kind'] == 'service' and order['creditor'] == actor and order['status'] == 'accepted'
                    and order['terms']['recipe'] == facility['recipe'] and order['terms']['heat'] == 'controlled'
                    and order['due'] >= view['at']+facility['seconds']):
                add('service_work', order['id'], 'resources.money', 'commission', 'agreement',
                    dict(obligation=order['id']), time=facility['seconds']/DAY, income=order['terms']['fee']/40)
    return rows
