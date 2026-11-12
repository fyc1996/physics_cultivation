"""Real plant/industrial supply in the same authoritative preparation World."""
import copy
import json

from .g1_preparation import World as PreparationWorld
from .g1_execution import need, integer, Rejected
from .supply_rules import SupplyRules

SCHEMA = 'g1-supply/0.3'
MANA_DEN = 36000000


class World(PreparationWorld):
    def __init__(self, state, native=None):
        super().__init__(state, native, SupplyRules())

    @classmethod
    def fixture(cls, count=16, seed=1, rooms=2, world_id='g1-supply-test', plants=8,
                initial_age_days=300, native=None, grower='actor.0', maker='actor.1'):
        base = PreparationWorld.fixture(count, seed, rooms, world_id, native)
        s, rules = base.state, SupplyRules()
        if not integer(plants, 0, rules.plant['capacity_plants']) or not integer(initial_age_days, 0, 450):
            raise ValueError('plant fixture bounds')
        for item in rules.items:
            s['initial'].setdefault(item, 0); s['consumed'].setdefault(item, 0)
        s['supply'] = dict(schema=SCHEMA, t0=s['now'], location='loc.herb_valley',
            produced=dict.fromkeys(rules.items, 0), jobs={}, history={}, plants={}, furnace_condition=100,
            furnace_capacity=1, waste=[], water=dict(stored_n=1000*rules.day, initial_L=1000,
                overflow_n=0, withdrawn_L=0),
            initial_plant_history='declared existing qualified plants; prior seed/compost/water/care funded beforeT0, not current stock or invented social history')
        s['supply']['initial_plant_inputs'] = dict(seed_count=plants,
            prior_water_L=plants*initial_age_days*2, prior_compost_g=plants*((initial_age_days+29)//30)*20,
            prior_labor_s=plants*3600+initial_age_days*(14400+36*plants),
            accounting='declared preT0 funded amounts, excluded from current spendable stock')
        for p in s['actors'].values():
            p.update(supply_recipes=[], alchemy=0, flame_score=0, cast_control_capacity=0, supply_role='consumer')
        if grower not in s['actors'] or maker not in s['actors'] or grower == maker:
            raise ValueError('distinct real supplier identities')
        s['actors'][grower]['supply_role'] = 'grower'
        s['actors'][maker].update(supply_recipes=list(rules.recipes), alchemy=60, supply_role='maker',
                                     flame_score=60, cast_control_capacity=1)
        for lot in s['lots'].values():
            shelf = rules.materials[lot['item']]['shelf_life_days']
            lot['expires'] = None if shelf is None else s['now']+shelf*rules.day
            lot.update(created_at=s['now'], label_made_at=s['now'], potency=None,
                       lineage=['INITIAL_HISTORY'], location='loc.herb_valley')
        for i in range(plants):
            key = f'plant.{i+1}'
            s['supply']['plants'][key] = cls._plant(key, grower, s['now'], initial_age_days*rules.day, 100)
        # Explicit funded industrial holdings; none is replenished by calendar.
        for actor, item, quantity in [(grower, 'res.herb_seed', 40), (grower, 'res.compost', 20000),
            (maker, 'res.rice', 10000), (maker, 'res.charcoal', 60000), (maker, 'res.ash', 20000)]:
            cls._fund_state(s, rules, actor, item, quantity, None)
        return cls(s, base.native)

    @staticmethod
    def _plant(key, owner, now, age, potency):
        return dict(id=key, owner=owner, alive=True, born=now, initial_growth_s=age, growth_s=age,
            potency=potency, nutrient_until=now, paid_day=-1, paid_until=now,
            deficit_since=now, intervals=[], mature=False, seed_ready=False, ended=None)

    @staticmethod
    def _fund_state(s, rules, actor, item, quantity, potency):
        key = f'fund.{len(s["lots"])+1}'
        days = rules.materials[item]['shelf_life_days']
        s['lots'][key] = dict(id=key, owner=actor, item=item, quantity=quantity, effective=True,
            expires=None if days is None else s['now']+days*rules.day,
            created_at=s['now'], label_made_at=s['now'], potency=potency,
            lineage=['DECLARED_T0_FUNDING'], location='loc.herb_valley')
        s['initial'][item] += quantity

    def _fund(self, actor, item, quantity, potency=None):
        if self.state['now'] != self.state['supply']['t0'] or self.state['receipts']:
            raise ValueError('funding only before actual T0 commands')
        self._fund_state(self.state, self.rules, actor, item, quantity, potency)
        self.validate()

    def _resource_ids(self):
        return self.rules.items

    def _resource_produced(self):
        return self.state['supply']['produced']

    def restore(self, text):
        self.state = World(json.loads(text), self.native).state

    def _busy(self, actor):
        return actor in self.state['supply']['jobs'] or super()._busy(actor)

    def _produce(self, actor, item, quantity, origin, *, born=None, potency=None, effective=True, lineage=None):
        if quantity == 0:
            return None
        s, r = self.state, self.rules
        born = s['now'] if born is None else born
        key = 'supply-lot.'+str(s['sequence']+1)
        shelf = r.materials[item]['shelf_life_days']
        s['lots'][key] = dict(id=key, owner=actor, item=item, quantity=quantity,
            effective=effective, expires=None if shelf is None else born+shelf*r.day,
            created_at=born, label_made_at=born, potency=potency,
            lineage=list(lineage or [origin]), location='loc.herb_valley')
        s['supply']['produced'][item] += quantity
        self._event('SupplyProduced', actor, lot=key, item=item, quantity=quantity, origin=origin)
        return key

    def _take(self, actor, item, quantity):
        snapshots = []
        # Public date labels determine ordinary withdrawal order, never hidden
        # efficacy/expiry/potency. False or misleading labels can still fail.
        for lot in sorted(self.state['lots'].values(), key=lambda l: (-l['label_made_at'], l['id'])):
            if lot['owner'] != actor or lot['item'] != item or lot['quantity'] == 0:
                continue
            n = min(quantity, lot['quantity'])
            snapshots.append(dict(lot=copy.deepcopy(lot), quantity=n))
            lot['quantity'] -= n
            self.state['consumed'][item] += n
            quantity -= n
            if quantity == 0:
                break
        need(quantity == 0, 'missing_inputs')
        return snapshots

    def _apply(self, actor, verb, terms):
        s, r = self.state, self.rules
        need(actor in s['actors'] and s['actors'][actor]['alive'], 'actor_dead_or_unknown')
        supply, p = s['supply'], s['actors'][actor]
        if verb == 'cancel' and actor in supply['jobs']:
            need(not terms, 'unsupported_terms')
            job = supply['jobs'][actor]
            self._finish_supply(job, 'cancelled')
            return job['id']
        if verb not in ('tend', 'harvest', 'sow', 'make', 'draw_water'):
            if verb in ('start', 'resume', 'recover'):
                need(actor not in supply['jobs'], 'actor_busy')
            return super()._apply(actor, verb, terms)
        need(not self._busy(actor), 'actor_busy')
        key = 'supply-work.'+str(len(supply['history'])+len(supply['jobs'])+1)
        job = dict(id=key, actor=actor, verb=verb, started=s['now'], work_s=0,
            terms=copy.deepcopy(terms), ended=None, outcome=None, inputs=[], plant=None,
            heat_start=None, heat_s=0, wear_applied=False, fuel_quantity=0, labor_n=0)
        if verb == 'tend':
            need(set(terms) == {'days'} and integer(terms['days'], 1, 30), 'care_days_range')
            need(any(v['owner'] == actor and v['alive'] for v in supply['plants'].values()), 'no_live_plants')
            seconds = terms['days']*r.day
        elif verb == 'sow':
            need(not terms, 'unsupported_terms')
            need(sum(v['alive'] for v in supply['plants'].values())+
                 sum(j['verb'] == 'sow' for j in supply['jobs'].values()) < r.plant['capacity_plants'], 'plant_capacity')
            self._take(actor, 'res.herb_seed', 1)
            self._take(actor, 'res.compost', 20)
            seconds = 3600
        elif verb == 'harvest':
            need(set(terms) == {'plant', 'product'} and terms['product'] in ('herb', 'seed'), 'harvest_terms')
            plant = supply['plants'].get(terms['plant'])
            need(plant and plant['owner'] == actor and plant['alive'], 'plant_unavailable')
            target = r.plant['growth_days'] if terms['product'] == 'herb' else r.plant['seed_route']['total_growth_days']
            need(plant['growth_s'] >= target*r.day, 'plant_immature')
            plant.update(alive=False, ended=s['now'])  # cutting cannot be undone to claim another product
            job['plant'] = plant['id']
            seconds = 1800
        elif verb == 'draw_water':
            need(set(terms) == {'quantity'} and integer(terms['quantity'], 1, 2000), 'water_quantity')
            need(supply['water']['stored_n'] >= terms['quantity']*r.day, 'water_empty')
            supply['water']['stored_n'] -= terms['quantity']*r.day
            supply['water']['withdrawn_L'] += terms['quantity']
            seconds = 300  # explicit local industrial transfer calibration, not ordinary living work
        else:
            need(set(terms) == {'recipe', 'heat'} and terms['recipe'] in r.recipes and
                 terms['heat'] in ('stove', 'controlled'), 'unsupported_process')
            recipe = r.recipes[terms['recipe']]
            need(recipe['id'] in p['supply_recipes'] and (recipe['skill_ref'] is None or p['alchemy'] >= recipe['minimum_score']), 'recipe_unlearned')
            need(sum(j['verb'] == 'make' for j in supply['jobs'].values()) < supply['furnace_capacity'], 'furnace_busy')
            need(supply['furnace_condition']-recipe['tool_condition_loss'] >= 40, 'furnace_unusable')
            for row in recipe['inputs']:
                job['inputs'] += self._take(actor, row['resource_ref'], row['quantity'])
            job['fuel_quantity'] = (recipe['fuel_heat_units']+r.fuel_per_g-1)//r.fuel_per_g
            job['inputs'] += self._take(actor, 'res.charcoal', job['fuel_quantity'])
            preparation = 0
            if terms['heat'] == 'controlled':
                need(p['flame_score'] >= 60 and p['cast_control_capacity'] >= 1 and p['mana'] >= 1, 'flame_unavailable')
                p['mana'] -= 1
                preparation = r.flame['preparation_s']
            job['heat_start'] = s['now']+preparation
            seconds = recipe['work_hours']*3600+preparation
        job['due'] = s['now']+int(seconds)
        supply['jobs'][actor] = job
        self._event('SupplyWorkStarted', actor, work=key, verb=verb, terms=copy.deepcopy(terms), due=job['due'])
        if verb == 'tend':
            self._fund_care(actor)
        if verb == 'make' and job['heat_start'] == s['now']:
            self._start_heat(job)
        return key

    def _water_used(self, actor, quantity):
        w, s, r = self.state['supply']['water'], self.state, self.rules
        need(w['stored_n'] >= quantity*r.day, 'water_empty')
        w['stored_n'] -= quantity*r.day; w['withdrawn_L'] += quantity
        s['supply']['produced']['res.clean_water'] += quantity
        s['consumed']['res.clean_water'] += quantity

    def _fund_care(self, actor):
        s, r = self.state, self.rules
        day = (s['now']-s['supply']['t0'])//r.day
        next_day = s['supply']['t0']+(day+1)*r.day
        funded, compost = [], 0
        for _, plant in sorted(s['supply']['plants'].items()):
            if not plant['alive'] or plant['owner'] != actor:
                continue
            if plant['nutrient_until'] <= s['now']:
                good = [l for l in s['lots'].values() if l['owner'] == actor and l['item'] == 'res.compost'
                        and l['effective'] and (l['expires'] is None or l['expires'] > s['now'])]
                if sum(l['quantity'] for l in good) < 20:
                    continue
                self._consume(actor, 'res.compost', 20, qualified=True)
                plant['nutrient_until'] = s['now']+30*r.day; compost += 20
            if plant['paid_day'] == day:
                if plant['paid_until'] > s['now']:
                    plant['deficit_since'] = None
                continue
            if s['supply']['water']['stored_n'] < 2*r.day:
                continue
            self._water_used(actor, 2)
            plant.update(paid_day=day, paid_until=next_day, deficit_since=None)
            funded.append(plant['id'])
        if funded or compost:
            self._event('CareInputsCommitted', actor, plants=funded, water_L=2*len(funded), compost_g=compost)

    def _start_heat(self, job):
        if not job['wear_applied']:
            wear = self.rules.recipes[job['terms']['recipe']]['tool_condition_loss']
            self.state['supply']['furnace_condition'] -= wear
            job['wear_applied'] = True
            self._event('HeatStarted', job['actor'], work=job['id'], condition_loss=wear)

    def _extra_boundaries(self):
        s, r = self.state, self.rules
        supply = s['supply']
        result = [supply['t0']+((s['now']-supply['t0'])//r.day+1)*r.day]
        for job in supply['jobs'].values():
            result.append(job['due'])
            if job['verb'] == 'make' and job['heat_start'] > s['now']:
                result.append(job['heat_start'])
            elif job['verb'] == 'make' and job['terms']['heat'] == 'controlled':
                p = s['actors'][job['actor']]
                seconds = (p['mana']*MANA_DEN+p['mana_remainder'])//20000
                if seconds > 0:
                    result.append(s['now']+seconds)
        for plant in supply['plants'].values():
            if plant['alive'] and plant['nutrient_until'] > s['now']:
                job = supply['jobs'].get(plant['owner'])
                if job and job['verb'] == 'tend':
                    result.append(plant['nutrient_until'])
            if plant['alive'] and plant['deficit_since'] is not None:
                death = plant['deficit_since']+r.plant['deprivation_death_days']*r.day
                if death > s['now']:
                    result.append(death)
        return result

    def _integrate_extra(self, elapsed):
        s, r = self.state, self.rules
        supply, old = s['supply'], s['now']-elapsed
        water = supply['water']
        new = water['stored_n']+r.water_rate*elapsed
        maximum = r.water_capacity*r.day
        water['overflow_n'] += max(0, new-maximum); water['stored_n'] = min(maximum, new)
        for job in supply['jobs'].values():
            job['work_s'] += elapsed
            if job['verb'] == 'make':
                heat = max(0, s['now']-max(old, job['heat_start']))
                job['heat_s'] += heat
                if job['terms']['heat'] == 'controlled':
                    p = s['actors'][job['actor']]
                    total = p['mana']*MANA_DEN+p['mana_remainder']-20000*heat
                    if total < 0:
                        raise ValueError('negative actual heat mana')
                    p['mana'], p['mana_remainder'] = divmod(total, MANA_DEN)
            elif job['verb'] == 'tend':
                job['labor_n'] += elapsed*14400
                for plant in supply['plants'].values():
                    if not plant['alive'] or plant['owner'] != job['actor'] or min(plant['paid_until'], plant['nutrient_until']) <= old:
                        continue
                    amount = min(elapsed, plant['paid_until']-old, plant['nutrient_until']-old,
                                 450*r.day-plant['growth_s'])
                    if amount > 0:
                        intervals = plant['intervals']
                        if intervals and intervals[-1]['end'] == old and intervals[-1]['job'] == job['id']:
                            intervals[-1]['end'] += amount
                        else:
                            intervals.append(dict(start=old, end=old+amount, job=job['id']))
                        plant['growth_s'] += amount
                        job['labor_n'] += amount*36

    def _quality(self, job):
        r, now = self.rules, self.state['now']
        recipe = r.recipes[job['terms']['recipe']]
        stability = 75 if job['terms']['heat'] == 'controlled' else 60
        if stability < recipe.get('minimum_heat_stability', 0):
            return False
        for entry in job['inputs']:
            lot = entry['lot']
            if not lot['effective'] or (lot['expires'] is not None and lot['expires'] <= now):
                return False
            for q in recipe['quality_requirements']:
                if lot['item'] == q['resource_ref']:
                    shelf = r.materials[lot['item']]['shelf_life_days']*r.day
                    freshness = max(0, 100*(lot['created_at']+shelf-now)//shelf)
                    if lot['potency'] is None:
                        raise ValueError('missing actual medicinal potency')
                    if freshness < q['freshness_min'] or lot['potency'] < q['potency_min']:
                        return False
        return True

    def _finish_supply(self, job, outcome):
        s, r = self.state, self.rules
        supply, actor = s['supply'], job['actor']
        if job['verb'] == 'make':
            recipe = r.recipes[job['terms']['recipe']]
            burnt = job['fuel_quantity']*job['heat_s']//int(recipe['work_hours']*3600)
            self._produce(actor, 'res.ash', burnt//20, job['id']+'.fuel_ash',
                          effective=all(e['lot']['effective'] for e in job['inputs'] if e['lot']['item'] == 'res.charcoal'))
            if outcome == 'completed' and self._quality(job):
                for output in recipe['outputs']:
                    self._produce(actor, output['resource_ref'], output['quantity'], job['id'],
                                  lineage=[e['lot']['id'] for e in job['inputs']])
            else:
                outcome = 'waste' if outcome == 'completed' else outcome
                supply['waste'].append(dict(job=job['id'], unburned_fuel_g=job['fuel_quantity']-burnt,
                                             committed_inputs=[(e['lot']['item'], e['quantity']) for e in job['inputs']]))
        elif outcome == 'completed':
            if job['verb'] == 'harvest':
                plant = supply['plants'][job['plant']]
                item, quantity = ('res.dew_herb', 100) if job['terms']['product'] == 'herb' else ('res.herb_seed', 5)
                self._produce(actor, item, quantity, job['id'], born=job['started'],
                              potency=plant['potency'] if item == 'res.dew_herb' else None,
                              lineage=[plant['id']])
            elif job['verb'] == 'sow':
                key = 'plant.'+str(len(supply['plants'])+1)
                plant = self._plant(key, actor, s['now'], 0, 100)
                plant['nutrient_until'] = s['now']+30*r.day
                supply['plants'][key] = plant
            elif job['verb'] == 'draw_water':
                self._produce(actor, 'res.clean_water', job['terms']['quantity'], job['id'])
        elif job['verb'] == 'draw_water':
            # Reserved transfer was spilled, rather than refunded or copied.
            supply['produced']['res.clean_water'] += job['terms']['quantity']
            s['consumed']['res.clean_water'] += job['terms']['quantity']
            self._event('WaterTransferSpilled', actor, quantity=job['terms']['quantity'], work=job['id'])
        job.update(ended=s['now'], outcome=outcome)
        supply['jobs'].pop(actor)
        supply['history'][job['id']] = job
        self._event('SupplyWorkEnded', actor, work=job['id'], outcome=outcome)

    def _boundary(self):
        super()._boundary()
        s, r = self.state, self.rules
        supply = s['supply']
        for job in sorted(list(supply['jobs'].values()), key=lambda j: int(j['id'].rsplit('.', 1)[1])):
            p = s['actors'][job['actor']]
            if not p['alive']:
                self._finish_supply(job, 'death'); continue
            if job['verb'] == 'make' and job['heat_start'] <= s['now']:
                self._start_heat(job)
            if job['due'] <= s['now']:
                self._finish_supply(job, 'completed')
            elif job['verb'] == 'make' and job['terms']['heat'] == 'controlled' and job['heat_start'] <= s['now'] and p['mana']*MANA_DEN+p['mana_remainder'] < 20000:
                self._finish_supply(job, 'mana_exhausted')
        for _, plant in sorted(supply['plants'].items()):
            if not plant['alive']:
                continue
            job = supply['jobs'].get(plant['owner'])
            if job and job['verb'] == 'tend':
                self._fund_care(plant['owner'])
            cared = (job is not None and job['verb'] == 'tend' and
                     min(plant['paid_until'], plant['nutrient_until']) > s['now'])
            if not cared and plant['deficit_since'] is None:
                plant['deficit_since'] = s['now']
            if plant['deficit_since'] is not None and s['now'] >= plant['deficit_since']+10*r.day:
                plant.update(alive=False, ended=s['now'])
                self._event('PlantDied', plant['owner'], plant=plant['id'])

    def observe(self, actor):
        view = super().observe(actor)
        s, r = self.state, self.rules
        supply = s['supply']
        for row in view['inventory']:
            row['label_made_at'] = s['lots'][row['id']]['label_made_at']
            row['label_evidence'] = 'declared_label_not_efficacy'
        for row in view['offers']:
            row['label_made_at'] = s['lots'][row['lot']]['label_made_at']
            row['label_evidence'] = 'seller_item_label'
        job = supply['jobs'].get(actor)
        view['supply'] = dict(schema=SCHEMA, role=s['actors'][actor]['supply_role'],
            ongoing={k: job[k] for k in ('id', 'verb', 'due')} if job else None,
            plants=[dict(id=p['id'], alive=p['alive'], herb_ready=p['growth_s'] >= 360*r.day,
                         seed_ready=p['growth_s'] >= 450*r.day,
                         deficit_warning=p['deficit_since'] is not None and s['now'] >=
                             p['deficit_since']+r.plant['deficit_grace_days']*r.day)
                    for _, p in sorted(supply['plants'].items()) if p['owner'] == actor],
            recipes=list(s['actors'][actor]['supply_recipes']), furnace_busy=any(j['verb'] == 'make' for j in supply['jobs'].values()),
            label_shelf_days={item: m['shelf_life_days'] for item, m in r.materials.items()})
        view['schema'] = 'g1-supplied-personal-view/0.1'
        s['actors'][actor]['K'] = copy.deepcopy(view)
        return view

    def validate(self):
        super().validate()
        s, r = self.state, self.rules
        supply = s['supply']
        if supply['schema'] != SCHEMA:
            raise ValueError('supply version')
        water = supply['water']
        lhs = water['stored_n']+water['overflow_n']+water['withdrawn_L']*r.day
        rhs = water['initial_L']*r.day+r.water_rate*(s['now']-supply['t0'])
        if lhs != rhs or not integer(water['stored_n'], 0, r.water_capacity*r.day):
            raise ValueError('natural water conservation')
        if not integer(supply['furnace_condition'], 0, 100) or sum(j['verb'] == 'make' for j in supply['jobs'].values()) > supply['furnace_capacity']:
            raise ValueError('furnace occupancy')
        if supply['furnace_condition'] != 100-sum(e['condition_loss'] for e in s['events'] if e['kind']=='HeatStarted'):
            raise ValueError('actual furnace condition')
        for lot in s['lots'].values():
            if lot['id'].startswith('lot.split.'):
                offer = s['offers'].get(lot['id'].removeprefix('lot.split.'))
                original = s['lots'].get(offer['lot']) if offer else None
                if not original or any(lot[k] != original[k] for k in ('item', 'effective', 'expires', 'created_at', 'potency', 'lineage')):
                    raise ValueError('split lot inherits actual properties')
        records = list(supply['history'].values())+list(supply['jobs'].values())
        if sum(p['alive'] for p in supply['plants'].values())+sum(j['verb']=='sow' for j in supply['jobs'].values()) > r.plant['capacity_plants']:
            raise ValueError('plant slot reservation')
        by_id = {job['id']: job for job in records}
        produced = dict.fromkeys(r.items, 0)
        for event in s['events']:
            if event['kind'] == 'SupplyProduced':
                produced[event['item']] += event['quantity']
                lot = s['lots'].get(event['lot'])
                origin = event['origin'].removesuffix('.fuel_ash')
                job = by_id.get(origin)
                if not lot or not job or job['ended'] is None or lot['item'] != event['item']:
                    raise ValueError('actual supply origin')
                born = job['started'] if job['verb'] == 'harvest' else job['ended']
                shelf = r.materials[lot['item']]['shelf_life_days']
                if lot['created_at'] != born or lot['expires'] != (None if shelf is None else born+shelf*r.day):
                    raise ValueError('actual batch birth/expiry')
            elif event['kind'] == 'CareInputsCommitted':
                produced['res.clean_water'] += event['water_L']
            elif event['kind'] == 'WaterTransferSpilled':
                produced['res.clean_water'] += event['quantity']
        if produced != supply['produced']:
            raise ValueError('production ledger source')
        starts = {}
        for event in s['events']:
            if event['kind'] == 'SupplyWorkStarted':
                starts.setdefault(event['work'], []).append(event)
        receipts = {}
        for rec in s['receipts'].values():
            if rec['receipt']['accepted'] and rec['request']['verb'] in ('tend', 'sow', 'harvest', 'draw_water', 'make'):
                receipts.setdefault(rec['receipt']['reference'], []).append(rec)
        for job in records:
            end = s['now'] if job['ended'] is None else job['ended']
            if job['work_s'] != end-job['started'] or not integer(end, job['started'], min(job['due'], s['now'])):
                raise ValueError('supply actual work')
            origin = starts.get(job['id'], [])
            if len(origin) != 1 or (origin[0]['actor'], origin[0]['verb'], origin[0]['terms'], origin[0]['at'], origin[0]['due']) != (job['actor'], job['verb'], job['terms'], job['started'], job['due']):
                raise ValueError('supply start binding')
            command = receipts.get(job['id'], [])
            pending = self._pending_command
            if command:
                if len(command) != 1 or command[0]['request'] != dict(actor=job['actor'], verb=job['verb'], terms=job['terms']) or command[0]['at'] != job['started']:
                    raise ValueError('supply command binding')
            elif pending is None or pending[1:] != (job['actor'], job['verb'], job['terms']) or job['started'] != s['now']:
                raise ValueError('missing supply authorization')
            expected = {'sow': 3600, 'harvest': 1800, 'draw_water': 300}.get(job['verb'])
            if job['verb'] == 'tend': expected = job['terms']['days']*r.day
            if job['verb'] == 'make': expected = int(r.recipes[job['terms']['recipe']]['work_hours']*3600)+(10 if job['terms']['heat']=='controlled' else 0)
            if job['due'] != job['started']+expected:
                raise ValueError('supply duration')
            if job['verb'] == 'make':
                recipe = r.recipes[job['terms']['recipe']]
                heat_start = job['started']+(r.flame['preparation_s'] if job['terms']['heat']=='controlled' else 0)
                if job['heat_start'] != heat_start or job['heat_s'] != max(0, end-heat_start):
                    raise ValueError('actual process heat work')
                expected_inputs = {row['resource_ref']: row['quantity'] for row in recipe['inputs']}
                fuel = (recipe['fuel_heat_units']+r.fuel_per_g-1)//r.fuel_per_g
                expected_inputs['res.charcoal'] = expected_inputs.get('res.charcoal', 0)+fuel
                actual_inputs = {}
                for entry in job['inputs']:
                    lot, quantity = entry['lot'], entry['quantity']
                    original = s['lots'].get(lot['id'])
                    if not original or not integer(quantity, 1) or any(lot[k] != original[k] for k in
                        ('item','created_at','expires','potency','effective','lineage','location')):
                        raise ValueError('actual process source batch')
                    actual_inputs[lot['item']] = actual_inputs.get(lot['item'], 0)+quantity
                if actual_inputs != expected_inputs or job['fuel_quantity'] != fuel:
                    raise ValueError('actual recipe/fuel inputs')
                starts_heat = [e for e in s['events'] if e['kind']=='HeatStarted' and e['work']==job['id']]
                if bool(starts_heat) != job['wear_applied'] or len(starts_heat) > 1:
                    raise ValueError('actual furnace wear binding')
                if starts_heat and (starts_heat[0]['at'] != heat_start or starts_heat[0]['condition_loss'] != recipe['tool_condition_loss']):
                    raise ValueError('actual heat start')
            if job['ended'] is None:
                p = s['actors'][job['actor']]
                attempt = self._active(job['actor'])
                if (not p['alive'] or job['actor'] in s['preparation']['jobs'] or
                    (attempt and attempt['phase'] in ('settling', 'condensing', 'stabilizing', 'resettling')) or
                    (p['wound'] and p['wound']['active'])):
                    raise ValueError('supply simultaneous work')
        for plant in supply['plants'].values():
            growth = sum(i['end']-i['start'] for i in plant['intervals'])
            if plant['growth_s'] != plant['initial_growth_s']+growth or not integer(plant['growth_s'], 0, 450*r.day):
                raise ValueError('real plant growth')
            for interval in plant['intervals']:
                job = next((j for j in records if j['id'] == interval['job']), None)
                if not job or job['verb'] != 'tend' or job['actor'] != plant['owner'] or interval['start'] < job['started'] or interval['end'] > (s['now'] if job['ended'] is None else job['ended']):
                    raise ValueError('care labor binding')
        for job in records:
            if job['verb'] == 'tend':
                plant_time = sum(i['end']-i['start'] for p in supply['plants'].values() for i in p['intervals'] if i['job']==job['id'])
                if job['labor_n'] != job['work_s']*14400+plant_time*36:
                    raise ValueError('actual care labor')
