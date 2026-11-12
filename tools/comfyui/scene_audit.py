"""Versioned object-stage audits and bounded correction decisions for scene production."""
from contextlib import contextmanager
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
STAGES = ('description', 'scene_image', 'object_detail', 'part_detail', 'mesh', 'assembly')
VERDICTS = ('passed', 'needs_fix', 'uncertain')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def project_path(value):
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError('Audit evidence must be inside the project')
    return path


def key(object_id, stage):
    if stage not in STAGES or not object_id or ':' in object_id:
        raise ValueError('Invalid object ID or stage')
    return object_id + ':' + stage


def load(run_dir):
    return json.loads((Path(run_dir) / 'audit.json').read_text(encoding='utf-8'))


@contextmanager
def transaction(run_dir):
    directory = project_path(run_dir)
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / '.audit.lock'
    for attempt in range(100):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            break
        except FileExistsError:
            time.sleep(.05)
    else:
        raise RuntimeError('Audit is locked by another writer')
    try:
        data = load(directory) if (directory / 'audit.json').exists() else {}
        yield data
        if data:
            temp = directory / ('.audit-' + uuid.uuid4().hex + '.tmp')
            temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            os.replace(temp, directory / 'audit.json')
    finally:
        lock.unlink()


def init_run(run_dir, purpose='production'):
    if purpose not in ('production', 'component_validation'):
        raise ValueError('Unknown run purpose')
    directory = project_path(run_dir)
    directory.mkdir(parents=True, exist_ok=True)
    data = {'version': 1, 'purpose': purpose, 'correction_limit': 2, 'nodes': {},
            'human': {'design': None, 'final': None}, 'events': []}
    with transaction(directory) as current:
        if not current:
            current.update(data)
        elif current['purpose'] != purpose:
            raise ValueError('Existing audit purpose differs')
    return load(directory)


def current_hashes(paths):
    return {str(project_path(path).relative_to(ROOT)): digest(project_path(path)) for path in paths}


def _refresh(data):
    changed = []
    for node_key, node in data['nodes'].items():
        if not node['history']:
            continue
        latest = node['history'][-1]
        stale = any(not project_path(path).is_file() or digest(project_path(path)) != sha
                    for path, sha in latest['hashes'].items())
        for dependency, revision in latest['dependency_versions'].items():
            upstream = data['nodes'].get(dependency)
            stale = stale or upstream is None or upstream['revision'] != revision or upstream['status'] != 'passed'
        if stale and node['status'] != 'stale':
            node['status'] = 'stale'
            changed.append(node_key)
    # Propagate even when a dependent was inserted earlier than its upstream.
    if changed:
        changed.extend(_refresh(data))
    for checkpoint in ('design', 'final'):
        decision = data['human'].get(checkpoint)
        evidence_changed = bool(decision) and (not project_path(decision['evidence']).is_file()
                            or digest(project_path(decision['evidence'])) != decision['sha256'])
        if decision and (evidence_changed or any(data['nodes'].get(k, {}).get('revision') != rev
                            or data['nodes'][k]['status'] != 'passed'
                            for k, rev in decision['versions'].items())):
            decision['current'] = False
    return changed


def refresh(run_dir):
    with transaction(run_dir) as data:
        if not data:
            raise ValueError('Initialize audit first')
        return _refresh(data)


def can_start(run_dir, stage, dependencies=()):
    if stage not in STAGES:
        raise ValueError('Unknown stage')
    refresh(run_dir)
    data = load(run_dir)
    invalid = [dep for dep in dependencies if data['nodes'].get(dep, {}).get('status') != 'passed']
    if invalid:
        return {'allowed': False, 'reason': 'upstream_review', 'dependencies': invalid}
    if data['purpose'] == 'production' and STAGES.index(stage) >= 2:
        if not (data['human']['design'] and data['human']['design']['current']):
            return {'allowed': False, 'reason': 'await_user_design'}
    return {'allowed': True, 'reason': 'ready'}


def record_review(run_dir, object_id, stage, artifacts, technical, visual,
                  dependencies=(), issues=(), action='', reviewer='executor'):
    node_key = key(object_id, stage)
    if not artifacts:
        raise ValueError('A review needs actual artifacts')
    for check in (technical, visual):
        if check.get('verdict') not in VERDICTS or not check.get('evidence'):
            raise ValueError('Each check needs a verdict and evidence files')
    paths = list(artifacts) + technical['evidence'] + visual['evidence']
    snapshots = current_hashes(paths)
    with transaction(run_dir) as data:
        _refresh(data)
        if any(dep == node_key or data['nodes'].get(dep, {}).get('status') != 'passed' for dep in dependencies):
            raise ValueError('Dependencies must be current passed reviews')
        if data['purpose'] == 'production' and STAGES.index(stage) >= 2:
            if not (data['human']['design'] and data['human']['design']['current']):
                raise ValueError('Overall design awaits user confirmation')
        node = data['nodes'].setdefault(node_key, {'status': 'uncertain', 'revision': 0,
                                                  'corrections': 0, 'history': []})
        if node.get('stopped'):
            raise ValueError('Correction budget exhausted; requires user decision')
        if node['history'] and node['status'] != 'passed' and not node.get('pending_correction'):
            raise ValueError('Reserve a correction before replacing a failed or stale review')
        verdicts = [technical['verdict'], visual['verdict']]
        status = 'needs_fix' if 'needs_fix' in verdicts else ('uncertain' if 'uncertain' in verdicts else 'passed')
        node['revision'] += 1
        node.pop('pending_correction', None)
        node['status'] = status
        node['history'].append({'revision': node['revision'], 'hashes': snapshots,
                                'technical': technical, 'visual': visual, 'issues': list(issues),
                                'action': action, 'reviewer': reviewer, 'time': time.time(),
                                'dependency_versions': {dep: data['nodes'][dep]['revision'] for dep in dependencies}})
        if node['corrections'] >= data['correction_limit'] and status != 'passed':
            node['stopped'] = True
            node['status'] = 'blocked'
        _refresh(data)
        return node['status']


def reserve_correction(run_dir, object_id, stage, action):
    if not action.strip():
        raise ValueError('Describe a targeted correction')
    with transaction(run_dir) as data:
        _refresh(data)
        node = data['nodes'][key(object_id, stage)]
        if node.get('stopped') or node['corrections'] >= data['correction_limit']:
            raise ValueError('Two correction rounds exhausted')
        if node['status'] == 'passed' or node.get('pending_correction'):
            raise ValueError('No failed review to correct, or correction already pending')
        node['corrections'] += 1
        node['pending_correction'] = True
        data['events'].append({'event': 'correction', 'node': key(object_id, stage),
                               'round': node['corrections'], 'action': action, 'time': time.time()})
        return node['corrections']


def execute_stage(run_dir, object_id, stage, produce, assess, correct, dependencies=()):
    """Agent-supplied stage adapters perform generation, inspection and targeted fixes.

    produce(attempt_dir) and correct(review, attempt_dir) return stage artifacts.
    assess(artifacts) returns record_review keyword arguments, including actual evidence.
    No user decisions, shell commands or repair actions are invented by this controller.
    """
    gate = can_start(run_dir, stage, dependencies)
    if not gate['allowed']:
        return gate
    node_key = key(object_id, stage)
    existing = load(run_dir)['nodes'].get(node_key)
    if existing and existing.get('stopped'):
        return {'allowed': False, 'reason': 'correction_limit', 'status': existing['status']}
    def attempt_directory():
        path = project_path(run_dir) / 'attempts' / object_id / stage / uuid.uuid4().hex
        path.mkdir(parents=True, exist_ok=False)
        return path
    artifacts = produce(attempt_directory())
    while True:
        review = assess(artifacts)
        status = record_review(run_dir, object_id, stage, dependencies=dependencies, **review)
        if status in ('passed', 'blocked'):
            return {'allowed': status == 'passed', 'status': status}
        if any(issue.get('requires_user_decision') for issue in review.get('issues', [])):
            return {'allowed': False, 'status': 'uncertain', 'reason': 'design_ambiguity'}
        action = review.get('action', '').strip()
        if not action:
            return {'allowed': False, 'status': 'uncertain', 'reason': 'no_targeted_repair'}
        try:
            reserve_correction(run_dir, object_id, stage, action)
        except ValueError:
            return {'allowed': False, 'status': 'blocked', 'reason': 'correction_limit'}
        # The correction adapter regenerates only the affected object into a new version directory.
        artifacts = correct(review, attempt_directory())


def confirm(run_dir, checkpoint, user_evidence_file):
    if checkpoint not in ('design', 'final'):
        raise ValueError('Unknown checkpoint')
    path = project_path(user_evidence_file)
    evidence = json.loads(path.read_text(encoding='utf-8'))
    if evidence.get('actor') != 'user' or evidence.get('decision') != 'approved' or not evidence.get('message', '').strip():
        raise ValueError('Explicit user confirmation evidence required')
    stage = 'scene_image' if checkpoint == 'design' else 'assembly'
    with transaction(run_dir) as data:
        _refresh(data)
        relevant = {k: n['revision'] for k, n in data['nodes'].items() if k.endswith(':'+stage)}
        if not relevant or any(data['nodes'][k]['status'] != 'passed' for k in relevant):
            raise ValueError('Checkpoint reviews are incomplete')
        data['human'][checkpoint] = {'current': True, 'versions': relevant,
                                     'evidence': str(path.relative_to(ROOT)), 'sha256': digest(path),
                                     'message': evidence['message'], 'time': time.time()}


def resume_object(run_dir, object_id, stage, user_evidence_file):
    """Resume a stopped object only after the user chooses its next treatment."""
    path=project_path(user_evidence_file)
    evidence=json.loads(path.read_text(encoding='utf-8'))
    if (evidence.get('actor')!='user' or evidence.get('decision')!='resume'
            or evidence.get('object_id')!=object_id or evidence.get('stage')!=stage
            or not evidence.get('message','').strip()):
        raise ValueError('Object-specific user continuation evidence required')
    with transaction(run_dir) as data:
        node=data['nodes'][key(object_id,stage)]
        if not node.get('stopped'):
            raise ValueError('Object is not stopped')
        data['events'].append({'event':'user_resume','node':key(object_id,stage),
            'previous_corrections':node['corrections'],'evidence':str(path.relative_to(ROOT)),
            'sha256':digest(path),'message':evidence['message'],'time':time.time()})
        node['corrections']=0
        node['stopped']=False
        node['status']='needs_fix'


def overview(run_dir):
    refresh(run_dir)
    directory = project_path(run_dir)
    data = load(directory)
    cards = []
    for node_key, node in data['nodes'].items():
        labels={'passed':'通过','needs_fix':'需修正','uncertain':'无法判断','stale':'输入已变化，待复核','blocked':'已停止，待用户决定'}
        body = '<h2>'+html.escape(node_key)+'</h2><p>'+labels[node['status']]+f' · 纠正 {node["corrections"]}/2</p>'
        for review in node['history']:
            body += f'<h3>版本 {review["revision"]}</h3><p>'+html.escape(review['action'])+'</p>'
            for issue in review['issues']:
                body += '<pre>'+html.escape(json.dumps(issue, ensure_ascii=False, indent=2))+'</pre>'
            for path in review['hashes']:
                target = project_path(path)
                url = html.escape(Path(os.path.relpath(target, directory)).as_posix(), quote=True)
                body += '<p><a href="'+url+'">'+html.escape(target.name)+'</a></p>'
                if target.suffix.lower() in ('.png', '.jpg', '.jpeg'):
                    body += '<a href="'+url+'"><img src="'+url+'" style="max-width:650px;width:100%"></a>'
        cards.append('<section>'+body+'</section>')
    human = '<p>整体设计确认 '+('已收到' if data['human']['design'] and data['human']['design']['current'] else '待用户确认')
    human += ' · 最终组装确认 '+('已收到' if data['human']['final'] and data['human']['final']['current'] else '待用户确认')+'</p>'
    page='<!doctype html><meta charset="utf-8"><title>场景自动审查</title><style>body{background:#1b251f;color:#eee;font:16px/1.6 system-ui;margin:28px}a{color:#dfbf7d}section{padding:16px;border-top:1px solid #687568}pre{white-space:pre-wrap}</style><h1>对象级审查与纠正记录</h1>'+human+''.join(cards)
    (directory/'audit.html').write_text(page, encoding='utf-8')
    return directory/'audit.html'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('refresh', 'overview'))
    parser.add_argument('run_dir', type=Path)
    args = parser.parse_args()
    print(overview(args.run_dir) if args.command == 'overview' else refresh(args.run_dir))
