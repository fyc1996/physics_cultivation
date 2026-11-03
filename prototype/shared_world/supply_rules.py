import json
from .preparation_rules import PreparationRules
from .g1_rules import DATA
from .g1_execution import ITEMS


class SupplyRules(PreparationRules):
    def __init__(self):
        super().__init__()  # already verifies both authored sources against adoption
        source = json.loads((DATA/'resources_processes_v0.8.json').read_text(encoding='utf-8'))
        ability = json.loads((DATA/'ability_library_v0.6.json').read_text(encoding='utf-8'))
        self.plant = next(p for p in source['plants'] if p['id'] == 'plant.dew')
        self.recipes = {p['id']: p for p in source['processes'] if p['id'] in ('proc.binder', 'proc.medium1')}
        self.items = (*ITEMS, 'res.herb_seed', 'res.compost', 'res.clean_water', 'res.rice',
                      'res.charcoal', 'res.ash', 'res.binder', 'res.dew_herb')
        self.materials = {m['id']: m for m in source['materials'] if m['id'] in self.items}
        routes = json.loads((DATA/'foundation_routes_v0.12.json').read_text(encoding='utf-8'))
        self.materials.update({m['id']: {**m, 'shelf_life_days': m['ideal_shelf_life_days']}
                               for m in routes['materials'] if m['id'] in self.items})
        self.flame = next(e for e in ability['entries'] if e['id'] == 'tech.tend_flame')['operation']
        self.water_rate = source['water']['valley_irrigation_spring_L_day']
        self.water_capacity = source['water']['valley_irrigation_storage_L']
        self.fuel_per_g = source['fuel']['per_g']['res.charcoal']
