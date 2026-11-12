"""Bounded, independent v5.5 observer. Runtime imports happen only at launch.

Contract: SocialWorld.fixture(count=..., seed=...), Scorer(manifest),
MindRuntime(world, scorer, player=...), policy_v55.options(context, mind) -> (rows, audit).
The browser submits a current candidate key, never arbitrary world commands.
"""
import argparse
import hashlib
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import RLock
from urllib.parse import parse_qs, urlsplit

SCHEMA = 'mind55-observer/1'
MAX_ROWS = 2000
MAX_HISTORY_BYTES = 4 * 1024 * 1024
MAX_BODY = 16 * 1024 * 1024
STATIC = {'/': ('mind55.html', 'text/html'),
          '/mind55.html': ('mind55.html', 'text/html'),
          '/mind55.js': ('mind55.js', 'text/javascript'),
          '/mind55.css': ('mind55.css', 'text/css')}


def observer_binding():
    return dict(schema='mind55-observer-source/1', sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


def _json_copy(value):
    return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _history_row(row):
    """Truthful UI projection; full candidate matrices belong in offline traces."""
    result={k:deepcopy(v) for k,v in row.items() if k not in ('context','mind_after','pursuit','mind_decision')}
    result['projection']='bounded-observer-record/1'
    for key in ('stimuli','world_events'):
        if isinstance(result.get(key),list) and len(result[key])>32:
            result[key+'_total']=len(result[key]);result[key]=result[key][-32:]
    context=row.get('context',{});view=context.get('observation',{});mind=context.get('mind',{})
    if context:
        result['personal_before']=dict(actor=context.get('actor'),at=view.get('at'),self=deepcopy(view.get('self')),
            active_work=deepcopy(view.get('active_work')),inventory=deepcopy(view.get('inventory',[])[:24]),
            traits=deepcopy(mind.get('traits',{})),values=deepcopy(mind.get('values',{})),
            evidence=deepcopy(view.get('interactions',{}).get('evidence',[])[-8:]),
            scope='部分个人事实；完整输入以原始轨迹及request摘要为准')
        goal_id=row.get('goal_id',row.get('mind_decision',{}).get('goal_id'))
        result['personal_before']['goal']=deepcopy(next((g for g in mind.get('personal_goals',[]) if g['id']==goal_id),None))
        result['personal_before']['goals']=deepcopy(mind.get('personal_goals',[]))
        result['personal_before']['society']=deepcopy(view.get('society',{}))
        after=row.get('mind_after',{})
        result['goal_after']=deepcopy(next((g for g in after.get('personal_goals',[]) if g['id']==goal_id),None))
    decision=row.get('mind_decision')
    if decision:
        result['mind_decision']={k:deepcopy(v) for k,v in decision.items() if k!='trace'}
        stages=decision.get('trace',[])
        goal_stage=next((t for t in stages if t.get('stage')=='personal_goal'),{})
        result['mind_decision']['goal_selection']=deepcopy(goal_stage)
        result['mind_decision']['search_audits']=[deepcopy(t['audit']) for t in stages if 'audit' in t]
        final=next((t for t in reversed(stages) if t.get('stage')=='final'),{})
        options=final.get('options',[]);scores=final.get('scores',[]);selected=final.get('selected')
        if len(options)==len(scores):
            indices=sorted(range(len(options)),key=lambda i:-scores[i])[:8]
            if isinstance(selected,int) and 0<=selected<len(options) and selected not in indices:indices.append(selected)
            result['mind_decision']['scored_choices']=[dict(action=deepcopy(options[i].get('action')),
                goal_id=options[i].get('goal_id'),objective=options[i].get('objective'),target=options[i].get('target'),route=options[i].get('route'),
                score=scores[i],chosen=i==selected) for i in indices]
            result['mind_decision']['candidate_count']=len(options)
            result['mind_decision']['omitted_candidates']=len(options)-len(indices)
    return _json_copy(result)


class Session:
    """One lock covers observe, choose, advance, save and atomic restore."""
    def __init__(self, runtime, *, options_fn=None, manifest=None):
        self.runtime = runtime
        self.options_fn = options_fn
        self.manifest = str(manifest) if manifest is not None else None
        self.rows = []
        self._row_sizes=[]
        self._history_bytes=0
        self.revision = 0
        self.lock = RLock()
        self._binding()  # Fail closed if an unbound scorer was supplied.

    def _binding(self):
        from prototype.shared_world.mind_runtime_v55 import binding
        scorer = self.runtime.scorer
        identity, source = getattr(scorer, 'identity', None), getattr(scorer, 'source', None)
        if not isinstance(identity, str) or not identity or not isinstance(source, str) or not source:
            raise ValueError('v55 observer requires a checkpoint-bound scorer')
        return dict(identity=identity, source=source, execution_driver=binding(), observer_source=observer_binding())

    def _choices(self):
        actor = self.runtime.player
        if actor is None:
            return []
        if self.options_fn is None:
            from prototype.npc_policy.policy_v55 import options
        else:
            options = self.options_fn
        context = self._context(actor)
        mind = deepcopy(self.runtime.minds[actor])
        if hasattr(mind, 'observe'):
            mind.observe(context)
            context['mind'] = mind.dump()
        if self.options_fn is None:
            choices, _audit = options(context, mind, new_interactions=self.runtime.new_interactions)
        else:
            choices, _audit = options(context, mind)
        if not isinstance(choices, list):
            raise ValueError('policy_v55.options must return a list')
        result, actions = [], {}
        for choice in choices:
            action = choice.get('action', {})
            if action.get('verb') == 'wait':
                continue  # Time advances using the bounded step control.
            key = choice.get('key')
            if (not isinstance(key, str) or not isinstance(action.get('verb'), str)
                    or not isinstance(action.get('terms'), dict)):
                raise ValueError('invalid or duplicate v55 candidate')
            if key in actions:
                if actions[key] != action:
                    raise ValueError('ambiguous v55 candidate key')
                continue  # One executable action may support several objectives.
            actions[key] = action
            result.append(_json_copy(choice))
        return result

    def _context(self, actor):
        # world.observe refreshes K even for developer reads. Do not let selecting
        # a person change which feedback their next actual decision will see.
        person = self.runtime.world.state['actors'][actor]
        had_knowledge = 'K' in person
        knowledge = person.get('K')
        try:
            return self.runtime.context(actor)
        finally:
            if had_knowledge:
                person['K'] = knowledge
            else:
                person.pop('K', None)

    def _append(self, row):
        compact=_history_row(row)
        size=len(json.dumps(compact,ensure_ascii=False,allow_nan=False).encode('utf-8'))
        if size>MAX_HISTORY_BYTES:raise ValueError('单条观察记录超过历史容量')
        self.rows.append(compact);self._row_sizes.append(size);self._history_bytes+=size
        while len(self.rows)>MAX_ROWS or self._history_bytes>MAX_HISTORY_BYTES:
            self.rows.pop(0);self._history_bytes-=self._row_sizes.pop(0)

    def step(self, count=1, seconds=3600):
        if not _integer(count, 1, 64) or not _integer(seconds, 1, 86401):
            raise ValueError('step requires 1–64 decisions and 1–86401 simulated seconds')
        with self.lock:
            produced = []
            try:
                for row in self.runtime.iter_run(count,seconds):
                    self._append(row)
                    produced.append(deepcopy(row))
            finally:
                # A rowless advance, or a failed partial run, may change the world.
                self.revision += 1
            return produced

    def act(self, key, revision):
        with self.lock:
            if type(revision) is not int or revision != self.revision:
                raise ValueError('操作菜单已过期，请刷新后重新选择')
            if not isinstance(key, str) or self.runtime.player is None:
                raise ValueError('player choice unavailable')
            choice = next((c for c in self._choices() if c['key'] == key), None)
            if choice is None:
                raise ValueError('该操作不在玩家当前可选项中')
            action = choice['action']
            at = self.runtime.world.state['now']
            try:
                receipt = self.runtime.submit_player(action['verb'], **action['terms'])
                row = dict(actor=self.runtime.player, at=at, source='player', status='submitted',
                           selected=key, goal_id=choice.get('goal_id'), goal=choice.get('goal'),
                           route=choice.get('route'), action=action, receipt=receipt)
                self._append(row)
            finally:
                self.revision += 1
            return deepcopy(row)

    def checkpoint(self):
        with self.lock:
            return _json_copy(dict(schema=SCHEMA, model=self._binding(), manifest=self.manifest,
                                   runtime=self.runtime.checkpoint(), rows=self.rows))

    def load_checkpoint(self, saved):
        with self.lock:
            saved = _json_copy(saved)
            if (not isinstance(saved, dict) or saved.get('schema') != SCHEMA
                    or saved.get('model') != self._binding()):
                raise ValueError('存档版本或模型绑定不匹配，当前会话未替换')
            rows = saved.get('rows')
            if not isinstance(rows, list) or len(rows) > MAX_ROWS:
                raise ValueError('invalid saved history')
            row_sizes=[len(json.dumps(r,ensure_ascii=False,allow_nan=False).encode('utf-8')) for r in rows]
            if sum(row_sizes)>MAX_HISTORY_BYTES:raise ValueError('saved history byte limit')
            # Restore into a separate runtime. No live references are passed in.
            restored = type(self.runtime).restore(saved['runtime'], self.runtime.scorer)
            actors = restored.world.state['actors']
            now = restored.world.state['now']
            if (set(restored.minds) != set(actors) or restored.player not in {None, *actors}
                    or any(m.dump().get('actor') != actor for actor, m in restored.minds.items())):
                raise ValueError('invalid restored population')
            if any(not isinstance(row, dict) or row.get('actor') not in actors
                   or not _integer(row.get('at'), 0, now) for row in rows):
                raise ValueError('invalid saved history')
            self.runtime, self.rows = restored, rows
            self.manifest = saved.get('manifest')
            self._row_sizes=row_sizes;self._history_bytes=sum(row_sizes)
            self.revision += 1

    def view(self, actor=None):
        with self.lock:
            world = self.runtime.world.state
            people = world['actors']
            if actor is None:
                actor = next((a for a in people if a != self.runtime.player), next(iter(people), None))
            if actor not in people:
                raise ValueError('unknown selected actor')
            context = self._context(actor)
            mind = self.runtime.minds[actor].dump()
            actors = []
            for identifier, person in people.items():
                summary = dict(id=identifier, name=person.get('name', identifier),
                               alive=person.get('alive'), player=identifier == self.runtime.player)
                position = person.get('position')
                if isinstance(position, dict) and all(type(position.get(k)) in (int, float) for k in ('x', 'y')):
                    summary['position'] = dict(x=position['x'], y=position['y'])
                actors.append(summary)
            return _json_copy(dict(schema=SCHEMA, revision=self.revision, now=world['now'], seed=world.get('seed'),
                model=dict(self._binding(), manifest=self.manifest,
                    retention_gate_passed=getattr(self.runtime.scorer,'metadata',{}).get('catastrophic_forgetting_gate_pass')), actors=actors,
                player=dict(id=self.runtime.player, options=self._choices()),
                selected=dict(id=actor, observation=context['observation'], mind=mind),
                rows=self.rows[-200:], row_count=len(self.rows), history_limit=MAX_ROWS,
                history_bytes=self._history_bytes,history_byte_limit=MAX_HISTORY_BYTES,
                events=world.get('events', [])[-200:], private_view=True, developer_view=True, scheduler=deepcopy(getattr(self.runtime,'last_run',None))))


def create_server(session, port=6766):
    """Construct without starting; useful for integration and browser harnesses."""
    directory = Path(__file__).resolve().parent

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def _send(self, status, content, media='application/json'):
            self.send_response(status)
            self.send_header('Content-Type', media + '; charset=utf-8')
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(content)

        def _json(self, status, payload):
            content = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8')
            if status == 200 and 'checkpoint' in payload and len(content) + 1024 > MAX_BODY:
                return self._json(413, dict(error='存档超过本地请求容量（16 MiB），当前会话未改变'))
            self._send(status, content)

        def _hosts(self):
            return {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}

        def do_GET(self):
            if self.headers.get('Host') not in self._hosts():
                return self._json(403, dict(error='loopback host required'))
            url = urlsplit(self.path)
            if url.path in STATIC:
                name, media = STATIC[url.path]
                return self._send(200, (directory / name).read_bytes(), media)
            if url.path == '/api/state':
                try:
                    actor = parse_qs(url.query).get('actor', [None])[0]
                    return self._json(200, session.view(actor))
                except (ValueError, KeyError) as error:
                    return self._json(400, dict(error=str(error)))
            self._json(404, dict(error='not found'))

        def do_POST(self):
            host = self.headers.get('Host')
            if host not in self._hosts() or self.headers.get('Origin') != f'http://{host}':
                return self._json(403, dict(error='same-origin request required'))
            if self.path not in ('/api/step', '/api/action', '/api/save', '/api/load'):
                return self._json(404, dict(error='not found'))
            if self.headers.get_content_type() != 'application/json':
                return self._json(415, dict(error='JSON required'))
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= MAX_BODY:
                    raise ValueError('invalid request size')
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError('object required')
                actor = payload.get('actor')
                # Keep mutation and the returned view at the same boundary.
                with session.lock:
                    if actor is not None and actor not in session.runtime.world.state['actors']:
                        raise ValueError('unknown selected actor')
                    if self.path == '/api/save':
                        return self._json(200, dict(checkpoint=session.checkpoint()))
                    if self.path == '/api/step':
                        session.step(payload.get('count', 1), payload.get('seconds', 3600))
                    elif self.path == '/api/action':
                        if set(payload) - {'key', 'revision', 'actor'}:
                            raise ValueError('select an offered candidate key')
                        session.act(payload.get('key'), payload.get('revision'))
                    else:
                        session.load_checkpoint(payload['checkpoint'])
                        if actor not in session.runtime.world.state['actors']:
                            actor = None
                    return self._json(200, dict(state=session.view(actor)))
            except (ValueError, KeyError, TypeError, UnicodeError) as error:
                self._json(400, dict(error=str(error)))
            except Exception:
                # The runtime can fail after a partial advance. Refresh rather than
                # claiming rollback; revision was already invalidated by Session.
                self._json(500, dict(error='运行失败；请刷新查看当前边界'))

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument('--model', '--manifest', dest='manifest', required=True, type=Path)
    result.add_argument('--port', type=int, default=6766)
    result.add_argument('--seed', type=int, default=55008)
    result.add_argument('--count', type=int, default=8)
    result.add_argument('--count8', dest='count', action='store_const', const=8)
    result.add_argument('--spectate', action='store_true', help='do not reserve a player actor')
    return result


def main(argv=None):
    argument_parser = parser()
    args = argument_parser.parse_args(argv)
    if not _integer(args.count, 2, 500) or not _integer(args.port, 1, 65535):
        argument_parser.error('count must be 2–500; port must be 1–65535')
    from prototype.shared_world.social_v55 import SocialWorld
    from prototype.shared_world.mind_runtime_v55 import MindRuntime
    from prototype.npc_policy.model_v55 import Scorer
    scorer = Scorer(args.manifest)
    world = SocialWorld.fixture(count=args.count, seed=args.seed, practice_source=True, redistribute=True)
    player = None if args.spectate else sorted(world.state['actors'])[-1]
    session = Session(MindRuntime(world, scorer, player=player), manifest=args.manifest)
    server = create_server(session, args.port)
    print(f'v5.5 observer: http://127.0.0.1:{args.port} | {scorer.source} | {scorer.identity}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
