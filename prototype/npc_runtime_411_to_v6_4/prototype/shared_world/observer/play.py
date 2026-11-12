"""Serve a local, step-driven player session for the NPC observer."""

import argparse
import json
from copy import deepcopy
from contextlib import ExitStack
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from ..open_autonomy import LocalPlanner, OpenRuntime
from ..open_checkpoint import restore, snapshot
from ..open_cycle import workload
from ..open_plan import OUTCOMES, PRIVATE_SOCIAL
from ..open_sandbox import PROFILES, sandbox
from ..open_situation import situation
from ..open_work import WORK_EVENTS
from .play_background import Background


_DIR = Path(__file__).resolve().parent
_STATIC = {'/': ('index.html', 'text/html'), '/style.css': ('style.css', 'text/css'),
           '/panels.css': ('panels.css', 'text/css')}
_STATIC.update({f'/{name}.js': (f'{name}.js', 'text/javascript')
                for name in ('sample', 'runs', 'comparisons', 'situations', 'work-runs', 'events',
                             'review', 'auto', 'work', 'impact', 'cycle-runs', 'retry-runs', 'route-runs',
                             'purchase-runs', 'goal-history', 'view', 'play')})
_PLAYER_ACTIONS = {'say', 'propose', 'respond', 'read_label', 'cultivate', 'cancel',
                   'start_with_lots', 'resume', 'buy_request', 'buy_respond', 'ask_stock', 'ask_learning'}


class Session:
    def __init__(self, world, planner, record=None, *, planning=False, situational=False, spectate=False,
                 profile=None, continuity=True, record_branch=None, retry_guard=False, routes=False,
                 runtime_factory=OpenRuntime):
        self.player = None if spectate else sorted(world.state['actors'])[-1]
        self.runtime = runtime_factory(world, planner, player=self.player, planning=planning, situational=situational,
                                   continuity=continuity, instrument=True, retry_guard=retry_guard, routes=routes)
        self.planning = planning
        self.situational = situational
        self.profile = profile
        self.event_cursor = len(world.state['events'])
        self.rows = []
        self.record = record
        self.record_branch = record_branch

    def checkpoint(self):
        saved = self.runtime.checkpoint() if hasattr(self.runtime, 'minds') else snapshot(self.runtime)
        return dict(schema='open-play-session/1', runtime=saved, profile=self.profile, rows=deepcopy(self.rows))

    def load_checkpoint(self, data):
        if not isinstance(data, dict) or data.get('schema') != 'open-play-session/1':
            raise ValueError('不兼容的沙盒存档')
        try:
            schema=data['runtime'].get('schema')
            if hasattr(self.runtime,'minds'):
                if schema!=self.runtime.checkpoint()['schema']:raise ValueError('decision architecture mismatch')
                runtime=type(self.runtime).restore(data['runtime'],self.runtime.planner)
            else:
                if schema in ('mind-runtime/0.5','mind-runtime/0.5.1','mind-runtime/0.5.2','mind-runtime/0.5.3'):raise ValueError('decision architecture mismatch')
                runtime = restore(data['runtime'], self.runtime.planner, instrument=True)
            rows = data['rows']
            if not isinstance(rows, list) or any(not isinstance(row, dict) or row.get('actor') not in runtime.world.state['actors']
                                                 or type(row.get('at')) is not int or row['at'] > runtime.world.state['now']
                                                 for row in rows):
                raise ValueError('invalid saved history')
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError('存档不完整，当前世界未改变') from error
        if self.record_branch is not None:
            self.record = self.record_branch()
            for row in rows:
                print(json.dumps(row, ensure_ascii=False), file=self.record)
            self.record.flush()
        self.runtime, self.rows, self.player = runtime, rows, runtime.player
        self.planning, self.situational, self.profile = bool(runtime.pursuits), runtime.situational, data.get('profile')
        self.event_cursor = len(runtime.world.state['events'])

    def _append(self, row):
        events = self.runtime.world.state['events']
        effects = [event for event in events[self.event_cursor:] if event['kind'] in OUTCOMES | PRIVATE_SOCIAL | WORK_EVENTS]
        self.event_cursor = len(events)
        if row is None and effects:
            row = dict(actor=effects[-1]['actor'], at=self.runtime.world.state['now'], status='world_event')
        if row is not None:
            row['world_events'] = effects
            if hasattr(self.runtime,'minds') and row.get('mind_after'):
                mind=self.runtime.minds[row['actor']]
                if hasattr(mind,'evidence_for'):
                    pairs=sorted({(r['speaker'],r['topic']) for r in mind.state['evidence']})[-24:]
                    row['mind_evidence']=[dict(speaker=speaker,topic=topic,**mind.evidence_for(speaker,topic,row['at']))
                                          for speaker,topic in pairs]
            if 'context' in row and row.get('source') != 'player' and 'situation' not in row['context']:
                row['option_audit'] = situation(row['context'])
            self.rows.append(row)
            if self.record is not None:
                print(json.dumps(row, ensure_ascii=False), file=self.record, flush=True)
        return row

    def view(self):
        world = self.runtime.world.state
        status = dict(actor=self.player, at=world['now'], planning=self.planning, situational=self.situational,
                      continuity=self.runtime.continuity,
                      retry_guard=self.runtime.retry_guard,
                      routes=self.runtime.routes,
                      seed=world['seed'], npc_count=len(world['actors']) - int(self.player is not None), profile=self.profile)
        status['workload'] = workload(self.rows[-500:])
        if self.player is None:
            return status
        context = self.runtime.context(self.player)
        observation = context['observation']
        frame = context.get('situation') or situation(context)
        actions = [verb for verb in frame['available_verbs'] if verb in _PLAYER_ACTIONS]
        if hasattr(self.runtime, 'minds') and 'say' in actions:
            actions += ['ask_stock', 'ask_learning']
        return dict(status, contacts=observation['social']['contacts'],
                    route=observation.get('routes'),
                    buy_incoming=context['direct_inputs'].get('buy_requests', []),
                    busy=observation.get('active_work') is not None,
                    money=observation['self']['money'], progress=observation['self']['progress'],
                    received=context['direct_inputs']['recent_messages'],
                    actions=actions,
                    inventory=[row for row in observation['inventory'] if row['quantity'] > 0],
                    incoming=[row for row in observation['social']['proposals']
                              if row['to'] == self.player and row['status'] == 'open'])

    def act(self, verb, terms):
        if self.player is None or not isinstance(verb, str) or verb not in _PLAYER_ACTIONS or not isinstance(terms, dict):
            raise ValueError('unsupported player action')
        if verb in ('ask_stock', 'ask_learning'):
            if not hasattr(self.runtime, 'minds') or set(terms) != {'to'}:
                raise ValueError('structured question unavailable')
            from prototype.npc_policy.mind_v5 import message
            terms = dict(to=terms['to'], text=message('ask', 'stock' if verb == 'ask_stock' else 'learning'))
            verb = 'say'
        context = self.runtime.context(self.player)
        receipt = self.runtime.submit_player(verb, **terms)
        return self._append(dict(actor=self.player, at=context['observation']['at'], source='player',
                                 status='submitted', action=dict(verb=verb, terms=terms), context=context,
                                 receipt=receipt))

    def step(self):
        return self._append(next(self.runtime.iter_run(1, 86401), None))


def serve(session, port, slot=None):
    background = Background(session, slot)

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, content, media='application/json'):
            self.send_response(status)
            self.send_header('Content-Type', f'{media}; charset=utf-8')
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(content)

        def _json(self, status, **payload):
            self._send(status, json.dumps(payload, ensure_ascii=False).encode('utf-8'))

        def _host(self):
            return f'127.0.0.1:{self.server.server_port}'

        def do_GET(self):
            if self.headers.get('Host') != self._host():
                return self._json(403, error='loopback host required')
            url = urlsplit(self.path)
            if url.path == '/api/player':
                params = parse_qs(url.query)
                try:
                    after = int(params.get('after', ['0'])[0])
                    revision = int(params.get('revision', ['-1'])[0])
                except ValueError:
                    return self._json(400, error='invalid observer cursor')
                return self._json(200, **background.state(after, revision))
            if self.path in _STATIC:
                name, media = _STATIC[self.path]
                return self._send(200, (_DIR / name).read_bytes(), media)
            return self._json(404, error='not found')

        def do_POST(self):
            if self.headers.get('Host') != self._host() or self.headers.get('Origin') != 'http://' + self._host():
                return self._json(403, error='same-origin request required')
            if self.path not in ('/api/act', '/api/step', '/api/control'):
                return self._json(404, error='not found')
            if self.headers.get_content_type() != 'application/json':
                return self._json(415, error='JSON required')
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 8192:
                    raise ValueError('invalid request length')
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError('invalid request')
                row = None
                if self.path == '/api/control':
                    command = payload.get('command')
                    if command == 'start' and type(payload.get('key_pause')) is bool:
                        background.start(payload['key_pause'])
                    elif command == 'pause':
                        background.pause()
                    elif command == 'save':
                        background.save()
                    elif command == 'load':
                        background.load()
                    else:
                        raise ValueError('unsupported control command')
                elif self.path == '/api/act':
                    if set(payload) != {'verb', 'terms'} or not isinstance(payload['terms'], dict) or 'verb' in payload['terms']:
                        raise ValueError('invalid action fields')
                    row = background.manual(lambda: session.act(payload['verb'], payload['terms']))
                else:
                    row = background.manual(session.step)
            except (ValueError, OverflowError) as error:
                return self._json(400, error=str(error))
            except RuntimeError as error:
                return self._json(409, error=str(error))
            except OSError:
                return self._json(500, error='本机存档不可读写')
            state = background.state(after=2**63, revision=background.revision)
            return self._json(200, row=row, **state)

    class Server(ThreadingHTTPServer):
        def server_close(self):
            background.close()
            super().server_close()

    try:
        return Server(('127.0.0.1', port), Handler)
    except OSError:
        background.close()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    backend = parser.add_mutually_exclusive_group(required=True)
    backend.add_argument('--endpoint')
    backend.add_argument('--model', type=Path, help='local v5 neural checkpoint manifest; no language model service')
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--seed', type=int, default=None)
    parser.add_argument('--planning', action='store_true', help='enable experimental personal plans')
    parser.add_argument('--situational', action='store_true', help='show a compact view of personal options to NPCs')
    parser.add_argument('--spectate', action='store_true', help='all four actors decide autonomously; no player actions')
    parser.add_argument('--profile', choices=(*PROFILES,'surplus','no_supply'), default='mixed')
    parser.add_argument('--legacy-work', action='store_true', help='use the original work decision interface')
    parser.add_argument('--retry-guard', action='store_true', help='try personal evidence constraints')
    parser.add_argument('--routes', action='store_true', help='enable personal breakthrough and buyer requests')
    parser.add_argument('--batch-decisions', action='store_true', help='v5.3 speculative batched scoring with personal-input revalidation')
    parser.add_argument('--save-slot', type=Path, default=_DIR.parents[2] / 'logs' / 'open-sandbox-save.json')
    parser.add_argument('--resume', action='store_true', help='load the configured save slot on startup')
    args = parser.parse_args()
    seed = args.seed if args.seed is not None else uuid4().int % (2**31)
    runtime_factory = OpenRuntime
    if args.model:
        import torch
        schema=json.loads(args.model.read_text(encoding='utf-8')).get('schema')
        if schema=='mind-checkpoint/0.5.3':
            from prototype.npc_policy.model_v53 import Scorer
            from ..mind_batch_v53 import MindRuntime
        elif schema=='mind-checkpoint/0.5.2':
            from prototype.npc_policy.model_v52 import Scorer
            from ..mind_runtime_v52 import MindRuntime
        elif schema=='mind-checkpoint/0.5.1':
            from prototype.npc_policy.model_v51 import Scorer
            from ..mind_runtime_v51 import MindRuntime
        elif schema=='mind-checkpoint/0.5':
            from prototype.npc_policy.model_v5 import Scorer
            from ..mind_runtime import MindRuntime
        else:parser.error('unsupported local model schema')
        torch.set_num_threads(1)
        planner = Scorer(args.model)
        runtime_factory = MindRuntime
        if args.batch_decisions:
            if schema!='mind-checkpoint/0.5.3':parser.error('--batch-decisions requires v5.3')
            runtime_factory=lambda world,planner,**kwargs:MindRuntime(world,planner,batch=True,**kwargs)
    else:
        if args.batch_decisions:parser.error('--batch-decisions requires a v5.3 local model')
        planner = LocalPlanner(args.endpoint)
    if args.profile in ('surplus','no_supply'):
        from ..mind_initial_v52 import world as prepared_world
        world=prepared_world(seed,args.profile)
    else:world = sandbox(seed, args.profile)
    folder = _DIR.parents[2] / 'logs'
    folder.mkdir(exist_ok=True)
    with ExitStack() as streams:
        def new_record():
            streams.close()
            path = folder / f'open-play-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:6]}.jsonl'
            return streams.enter_context(path.open('x', encoding='utf-8'))

        session = Session(world, planner, None if args.resume else new_record(), planning=args.planning, situational=args.situational,
                          spectate=args.spectate, profile=args.profile, continuity=not args.legacy_work,
                          record_branch=new_record, retry_guard=args.retry_guard,
                          routes=args.routes or args.profile in ('ready', 'scarce'), runtime_factory=runtime_factory)
        if args.resume:
            session.load_checkpoint(json.loads(args.save_slot.read_text(encoding='utf-8')))
        with serve(session, args.port, args.save_slot) as server:
            print(f'Open http://127.0.0.1:{server.server_port}/ | seed {session.runtime.world.state["seed"]}'
                  f' | save {args.save_slot}', flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == '__main__':
    main()
