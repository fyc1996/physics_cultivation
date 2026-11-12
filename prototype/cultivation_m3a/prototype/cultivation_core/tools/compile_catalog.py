"""Offline, versioned authoring-data subset compiler. No runtime world/K export."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re


EXPECTED = {
    'realm_lifespan_v0.5.json': '0.5.0', 'ability_library_v0.6.json': '0.6.0',
    'regions_peoples_v0.7.json': '0.7.0', 'resources_processes_v0.8.json': '0.8.0',
    'joint_calibration_v0.9.json': '0.9.0', 'foundation_routes_v0.12.json': '0.12.0',
    'foundation_applications_v0.13.json': '0.13.0',
}


def integer(value, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError('required integer outside supported range')
    return value


def quoted(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,256}', value):
        raise ValueError('unsupported definition identifier')
    return json.dumps(value)


def compile_catalog(adoption_path: Path, output_path: Path) -> None:
    try:
        raw = adoption_path.read_bytes()
        adoption = json.loads(raw)
        if any(adoption[key] != '0.14.0' for key in ['schema_version', 'content_version', 'ruleset_version']):
            raise ValueError('unsupported adoption version')
        sources = {}
        metadata = []
        for item in adoption['dependencies']:
            name = item['file']
            if name not in EXPECTED or name in sources:
                raise ValueError('unsupported or duplicate source')
            source = (adoption_path.parent / name).resolve()
            if source.parent != adoption_path.parent.resolve():
                raise ValueError('source path outside catalog directory')
            payload = source.read_bytes()
            data = json.loads(payload)
            digest = hashlib.sha256(payload).hexdigest()
            if digest != item['sha256'] or data['content_version'] != item['version'] or item['version'] != EXPECTED[name]:
                raise ValueError('source hash/version mismatch: ' + name)
            sources[name] = data
            metadata.append((name, item['version'], digest))
        if set(sources) != set(EXPECTED):
            raise ValueError('missing required source')
        realm = sources['realm_lifespan_v0.5.json']
        if realm['calendar']['seconds_per_day'] != 86400 or realm['calendar']['days_per_year'] != 360:
            raise ValueError('unsupported calendar')
        if realm['growth_policy']['fit_bands'] != [
            {'min': 0, 'max': 29, 'factor': 500}, {'min': 30, 'max': 69, 'factor': 1000},
            {'min': 70, 'max': 100, 'factor': 1500}]:
            raise ValueError('unsupported fit bands')
        stages = realm['stages']
        ids = [x['id'] for x in stages]
        if len(ids) != len(set(ids)):
            raise ValueError('duplicate stage ID')
        life = {x['id']: x for x in realm['realms']}
        selected = [x for x in stages if x['realm_ref'] in ['realm.qi', 'realm.foundation']]
        required = {f'realm.qi.layer_{x:02}' for x in range(1, 14)} | {'realm.foundation.' + x for x in ['early', 'middle', 'late']}
        if {x['id'] for x in selected} != required:
            raise ValueError('incomplete or unsupported stage subset')
        lines = ['// Generated from pinned authoring definitions; not a world snapshot.', '#pragma once',
                 'namespace cultivation {', 'inline ContentCatalog generated_catalog() {',
                 'ContentCatalog c;', 'c.content_version = "0.14.0";',
                 'c.binding_hash = "' + hashlib.sha256(raw).hexdigest() + '";']
        for name, version, digest in sorted(metadata):
            lines.append('c.sources.push_back({' + ','.join(map(quoted, [name, version, digest])) + '});')
        for stage in sorted(selected, key=lambda x: x['id']):
            days = integer(stage['standard_work_days'], 1, 1_000_000)
            tier = integer(stage['min_environment_tier'], 1, 7)
            years = integer(life[stage['realm_ref']]['base_lifespan_years'], 1, 100000)
            if stage['progress_target'] != 10000:
                raise ValueError('unsupported progress target')
            lines.append('c.stages.push_back({' + ','.join([quoted(stage['id']), quoted(stage['realm_ref']), str(days), str(tier), str(years)]) + '});')
        methods = [x for x in sources['ability_library_v0.6.json']['entries'] if x['kind'] == 'method']
        modes = {'constant_if_root_eligible': 'Constant', 'aptitude_channel': 'Fire', 'floor_mean_channels': 'WaterWood'}
        if {x['id'] for x in methods} != {'method.clear_balance', 'method.red_furnace', 'method.hidden_return'} or len(methods) != 3:
            raise ValueError('unsupported method subset')
        for method in sorted(methods, key=lambda x: x['id']):
            fit = method['fit_rule']
            mode = modes[fit['mode']]
            if mode == 'Fire' and fit['channel'] != 'fire' or mode == 'WaterWood' and fit['channels'] != ['water', 'wood']:
                raise ValueError('unsupported aptitude channels')
            score = integer(fit.get('score', 0), 0, 100)
            minimum = integer(method['normal_growth_control_min'], 20, 20)
            lines.append('c.methods.push_back({' + ','.join([quoted(method['id']), quoted(method['definition_version']), 'FitRule::' + mode, str(score), str(minimum)]) + '});')
        lines += ['return c;', '}', '}']
        result = '\n'.join(lines) + '\n'
    except (KeyError, TypeError, OSError, json.JSONDecodeError) as error:
        raise ValueError('invalid or missing source data: ' + str(error)) from error
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_suffix(output_path.suffix + '.tmp')
    temporary.write_text(result, encoding='utf8')
    os.replace(temporary, output_path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--adoption', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    compile_catalog(args.adoption, args.output)
