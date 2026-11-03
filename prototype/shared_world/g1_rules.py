"""Read the adopted G1 subset, never the independent historical W2 fixture."""
import hashlib
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2]/'docs/game_content/packages/data'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False).encode('utf-8')).hexdigest()


class Rules:
    def __init__(self):
        adoption_path = DATA/'content_adoption_v0.14.json'
        adoption = json.loads(adoption_path.read_text(encoding='utf-8'))
        self.bindings = {adoption_path.name: hashlib.sha256(adoption_path.read_bytes()).hexdigest()}
        loaded = {}
        for name in ('realm_lifespan_v0.5.json', 'resources_processes_v0.8.json', 'foundation_routes_v0.12.json'):
            path = DATA/name
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            binding = next(d for d in adoption['dependencies'] if d['file'] == name)
            if actual != binding['sha256']:
                raise ValueError('adopted content digest: '+name)
            self.bindings[name] = actual
            loaded[name] = json.loads(path.read_text(encoding='utf-8'))
        growth = loaded['realm_lifespan_v0.5.json']
        self.day = growth['calendar']['seconds_per_day']
        self.year = self.day*growth['calendar']['days_per_year']
        self.gate = next(g for g in growth['gates'] if g['id'] == 'gate.foundation')
        self.probability = growth['bottleneck_probability']
        self.stages = {s['id']: s for s in growth['stages'] if s['id'] in
                       (self.gate['source_stage_ref'], self.gate['target_stage_ref'])}
        self.life = {r['id']: r['base_lifespan_years']*self.year for r in growth['realms']
                     if r['id'] in ('realm.qi', 'realm.foundation')}
        self.effects = {e['material_ref']: e for e in loaded['foundation_routes_v0.12.json']['effect_profiles']}
        self.medium_shelf_s = next(r['shelf_life_days']*self.day for r in
            loaded['resources_processes_v0.8.json']['materials'] if r['id'] == 'res.medium_g1')

    def chance(self, control, meridians, forced, bonus):
        p, g = self.probability, self.gate
        value = (g['reference_probability_permille'] + p['control_coefficient']*(control-p['control_reference'])
                 + p['meridian_coefficient']*(meridians-p['meridian_reference']) + bonus
                 - (p['forced_penalty'] if forced else 0))
        return min(p['clamp_max'], max(p['clamp_min'], value))
