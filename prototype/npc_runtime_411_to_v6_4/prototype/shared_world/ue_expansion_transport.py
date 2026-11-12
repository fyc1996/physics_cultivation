"""Serve the same v6.4 expansion world, actions and checkpoints to UE."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import secrets

import torch

from .cultivation_runtime_v64_expansion import MindRuntime, SocialWorld, load, options
from .ue_world_transport import MAX_SNAPSHOT, _Handler, _WorldServer, _integer


class ExpansionServer(_WorldServer):
    action_fields = {'terms'}

    def clock(self):
        return self.runtime.world.state['now']

    def state(self):
        view = self.runtime.context(self.runtime.player)
        mind = deepcopy(self.runtime.minds[self.runtime.player])
        mind.observe(view)
        rows, _ = options(view, mind, new_interactions=self.runtime.new_interactions)
        return dict(epoch=self.epoch, state=dict(
            now=self.clock(), actor=self.runtime.player, observation=view['observation'],
            actions=list({row['key']: row['action'] for row in rows if row['action']['verb'] != 'wait'}.values()),
            model=self.runtime.scorer.identity))

    def apply_action(self, cid, verb, payload):
        terms = payload.get('terms', {})
        if not isinstance(terms, dict):
            raise ValueError('terms must be an object')
        request = dict(verb=verb, terms=terms)
        old = self.commands.get(cid)
        if old is not None:
            if old['request'] != request:
                raise ValueError('command id reused with different payload')
            return deepcopy(old['receipt'])
        receipt = self.runtime.submit_player(verb, **terms)
        self.commands[cid] = dict(request=deepcopy(request), receipt=deepcopy(receipt),
                                  native=f'open-decision.{self.runtime.counter}')
        return receipt

    def step(self, seconds):
        # Keep each request responsive. Return the actual reached time after
        # processing the scheduler's bounded batch; the client may step again.
        for _ in self.runtime.iter_run(60, seconds):
            pass

    def checkpoint(self):
        snapshot = json.dumps(dict(runtime=self.runtime.checkpoint(), commands=self.commands),
                              ensure_ascii=False, allow_nan=False)
        if len(snapshot.encode('utf-8')) > MAX_SNAPSHOT:
            raise ValueError('checkpoint exceeds the local transport size limit')
        return snapshot

    def load(self, checkpoint):
        if not isinstance(checkpoint, str) or len(checkpoint.encode('utf-8')) > MAX_SNAPSHOT:
            raise ValueError('invalid checkpoint')
        data = json.loads(checkpoint)
        if (not isinstance(data, dict) or set(data) != {'runtime', 'commands'}
                or not isinstance(data['commands'], dict) or not isinstance(data['runtime'], dict)):
            raise ValueError('invalid checkpoint')
        replacement = MindRuntime.restore(data['runtime'], self.runtime.scorer)
        if replacement.player != self.runtime.player or set(replacement.minds) != set(self.runtime.minds):
            raise ValueError('checkpoint player or population differs from the session')
        native_receipts = replacement.world.state['receipts']
        seen = set()
        for record in data['commands'].values():
            if not isinstance(record, dict) or set(record) != {'receipt', 'request', 'native'}:
                raise ValueError('invalid client receipts')
            native_id, request = record['native'], record['request']
            if not isinstance(native_id, str) or native_id in seen or not isinstance(request, dict):
                raise ValueError('invalid client receipt identity')
            actual = native_receipts.get(native_id)
            if actual is None or actual['receipt'] != record['receipt']:
                raise ValueError('client receipt is missing from the world journal')
            terms = request.get('terms')
            if not isinstance(terms, dict):
                raise ValueError('invalid client receipt terms')
            terms = dict(terms)
            if request.get('verb') in ('grant_access', 'post_reading'):
                ttl = terms.pop('ttl', None)
                if type(ttl) is not int:
                    raise ValueError('invalid client receipt duration')
                terms['expires'] = actual['at'] + ttl
            if actual['request'] != dict(actor=replacement.player, verb=request.get('verb'), terms=terms):
                raise ValueError('client action differs from the world journal')
            seen.add(native_id)
        self.runtime = replacement
        self.commands = data['commands']
        self.epoch = secrets.token_hex(16)


def create_server(runtime, *, token, port=6812):
    _integer(port, 'port', 0, 65535)
    if runtime.player is None or not isinstance(token, str) or not token or not token.isascii() or any(
            not ch.isprintable() or ch.isspace() for ch in token):
        raise ValueError('a player and printable local token are required')
    server = ExpansionServer(('127.0.0.1', port), _Handler)
    server.runtime = runtime
    server.authorization = b'Bearer ' + token.encode('ascii')
    server.epoch = secrets.token_hex(16)
    server.commands = {}
    return server


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--manifest', type=Path, required=True)
    for name in ('weights', 'aid-weights', 'membership-weights', 'shelter-weights'):
        cli.add_argument('--'+name, type=Path)
    cli.add_argument('--count', type=int, default=4)
    cli.add_argument('--seed', type=int, default=61)
    cli.add_argument('--port', type=int, default=6812)
    args = cli.parse_args()
    if not 2 <= args.count <= 500:
        cli.error('count must be 2–500')
    torch.set_num_threads(1)
    scorer = load(args.manifest, args.weights, aid_weights=args.aid_weights,
                  membership_weights=args.membership_weights, shelter_weights=args.shelter_weights)
    world = SocialWorld.fixture(count=args.count, seed=args.seed, practice_source=True, redistribute=True)
    runtime = MindRuntime(world, scorer, player=f'actor.{args.count-1}')
    token = secrets.token_urlsafe(32)
    with create_server(runtime, token=token, port=args.port) as server:
        print(f'UE v6.4 expansion on 127.0.0.1:{server.server_port}\nToken: {token}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
