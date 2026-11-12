"""Run with python -B -m prototype.shared_world.ue_world_transport.

Offline UE development contract, ue-world/1, over UTF-8 JSON on IPv4 loopback.
Use Authorization: Bearer <printed token>. All responses carry schema.

GET  /api/state  -> epoch, state (personal-view/0.2 for the configured actor)
GET  /api/save   -> epoch, checkpoint (opaque native snapshot string)
POST /api/action {epoch, cid, verb, target?, item?, quantity?, price?}
                 -> epoch, state, receipt (including native domain rejection)
POST /api/step   {epoch, at, seconds} -> epoch, state
POST /api/load   {epoch, checkpoint} -> new epoch, state

Error responses carry error. A stale epoch or step timestamp returns 409.
Use a stable cid when retrying the same action. After an ambiguous response,
read state before issuing any new mutation. Checkpoints contain the full world
and are intended for the trusted local client.
"""
import argparse
import hmac
import json
import secrets
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .knowledge import ObservationIndex, observe
from .native import NativeWorld


SCHEMA = 'ue-world/1'
PORT = 6798
MAX_SNAPSHOT = 32 * 1024 * 1024
ACTION_FIELDS = {'target': (-1, 32), 'item': (0, 32), 'quantity': (0, 64), 'price': (0, 64)}
POST_FIELDS = {
    '/api/action': {'epoch', 'cid', 'verb'},
    '/api/step': {'epoch', 'at', 'seconds'},
    '/api/load': {'epoch', 'checkpoint'},
}


def _integer(value, field, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'invalid {field}')
    return value


def _command_text(value, field):
    if not isinstance(value, str) or not value.isprintable() or len(value.encode('utf-8')) > 128:
        raise ValueError(f'invalid {field}')
    return value


def _reject_json_constant(value):
    raise ValueError(f'invalid JSON constant: {value}')


class _Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def log_message(self, *_):
        pass

    def _reply(self, status, **payload):
        body = json.dumps(dict(schema=SCHEMA, **payload), ensure_ascii=False,
                          allow_nan=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def _authorize(self):
        host = f'127.0.0.1:{self.server.server_port}'
        authorization = self.headers.get('Authorization', '').encode('latin-1')
        if (self.headers.get_all('Host') != [host] or self.headers.get_all('Origin') or
                not hmac.compare_digest(authorization, self.server.authorization)):
            self._reply(403, error='local client authorization required')
            return False
        return True

    def do_GET(self):
        if not self._authorize():
            return
        if self.path not in ('/api/state', '/api/save'):
            return self._reply(404, error='unknown route')
        try:
            if self.path == '/api/save':
                return self._reply(200, epoch=self.server.epoch, checkpoint=self.server.checkpoint())
            self._reply(200, **self.server.state())
        except ValueError as error:
            self._reply(400, error=str(error))

    def do_POST(self):
        if not self._authorize():
            return
        required = POST_FIELDS.get(self.path)
        if required is None:
            return self._reply(404, error='unknown route')
        if self.headers.get_content_type() != 'application/json':
            return self._reply(415, error='application/json required')
        lengths = self.headers.get_all('Content-Length', [])
        if (self.headers.get_all('Transfer-Encoding') or len(lengths) != 1 or
                not lengths[0].isascii() or not lengths[0].isdecimal() or len(lengths[0]) > 10):
            return self._reply(400, error='invalid Content-Length')
        length = int(lengths[0])
        limit = 2 * MAX_SNAPSHOT + 4096 if self.path == '/api/load' else 4096
        if length > limit:
            return self._reply(413, error='request too large')
        try:
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError('incomplete request body')
            payload = json.loads(body.decode('utf-8'), parse_constant=_reject_json_constant)
            allowed = required | self.server.action_fields if self.path == '/api/action' else required
            if not isinstance(payload, dict) or not required <= payload.keys() <= allowed:
                raise ValueError('invalid request fields')
            server = self.server
            if payload['epoch'] != server.epoch:
                return self._reply(409, error='stale epoch')
            if self.path == '/api/action':
                cid = _command_text(payload['cid'], 'cid')
                verb = _command_text(payload['verb'], 'verb')
                receipt = server.apply_action(cid, verb, payload)
                return self._reply(200, receipt=receipt, **server.state())
            if self.path == '/api/step':
                at = _integer(payload['at'], 'at', 0, 2**63 - 1)
                seconds = _integer(payload['seconds'], 'seconds', 1, 360 * 86400)
                if at != server.clock():
                    return self._reply(409, error='stale simulation time')
                server.step(seconds)
            else:
                server.load(payload['checkpoint'])
            self._reply(200, **server.state())
        except TimeoutError:
            self._reply(408, error='request body timed out')
        except (ValueError, RecursionError) as error:
            self._reply(400, error=str(error))


class _WorldServer(HTTPServer):
    """One request at a time owns the native world and its response boundary."""

    world = None
    action_fields = ACTION_FIELDS.keys()

    def apply_action(self, cid, verb, payload):
        args = {field: _integer(payload.get(field, default), field,
                                -(2 ** (bits - 1)), 2 ** (bits - 1) - 1)
                for field, (default, bits) in ACTION_FIELDS.items()}
        return self.world.command(cid, self.actor, verb, **args)

    def clock(self):
        return self.world.state()['now']

    def step(self, seconds):
        self.world.advance(seconds)

    def checkpoint(self):
        return self.world.dump()

    def state(self):
        native_state = self.world.state()
        view = observe(native_state, self.actor, index=ObservationIndex(native_state), compact=True)
        return dict(epoch=self.epoch, state=view)

    def load(self, checkpoint):
        if (not isinstance(checkpoint, str) or '\x00' in checkpoint or
                len(checkpoint.encode('utf-8')) > MAX_SNAPSHOT):
            raise ValueError('invalid checkpoint')
        replacement = NativeWorld(**self.world_args)
        try:
            replacement.restore(checkpoint)
            if len(replacement.state()['actors']) != self.world_args['count']:
                raise ValueError('checkpoint population differs from the session')
        except BaseException:
            replacement.close()
            raise
        self.world.close()
        self.world = replacement
        self.epoch = secrets.token_hex(16)

    def server_close(self):
        try:
            if self.world is not None:
                self.world.close()
        finally:
            super().server_close()


def create_server(*, port=PORT, token, count=4, seed=1, scarcity=1, actor=0, dll_path=None):
    _integer(port, 'port', 0, 65535)
    _integer(count, 'count', 2, 2000)
    _integer(actor, 'actor', 0, count - 1)
    _integer(seed, 'seed', -(2**31), 2**31 - 1)
    _integer(scarcity, 'scarcity', 1, 20)
    if (not isinstance(token, str) or not token or not token.isascii() or
            not token.isprintable() or ' ' in token):
        raise ValueError('invalid token')
    server = _WorldServer(('127.0.0.1', port), _Handler)
    try:
        server.authorization = b'Bearer ' + token.encode('ascii')
        server.actor = actor
        server.epoch = secrets.token_hex(16)
        server.world_args = dict(count=count, seed=seed, scarcity=scarcity, dll_path=dll_path)
        server.world = NativeWorld(**server.world_args)
    except BaseException:
        server.server_close()
        raise
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=PORT)
    parser.add_argument('--count', type=int, default=4)
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--scarcity', type=int, default=1)
    parser.add_argument('--actor', type=int, default=0)
    parser.add_argument('--dll', type=Path)
    args = parser.parse_args()
    token = secrets.token_urlsafe(32)
    with create_server(port=args.port, token=token, count=args.count, seed=args.seed,
                       scarcity=args.scarcity, actor=args.actor, dll_path=args.dll) as server:
        print(f'UE world transport on 127.0.0.1:{server.server_port}\nToken: {token}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
