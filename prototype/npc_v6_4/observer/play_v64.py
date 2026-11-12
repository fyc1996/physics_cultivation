"""Local v6.4 observer and player entry point."""
import hashlib
import os
from pathlib import Path

if __name__ == '__main__':
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    os.environ.setdefault('OMP_NUM_THREADS', '1')

from prototype.npc_policy.policy_v64 import options
from prototype.shared_world.cultivation_runtime_v64 import MindRuntime, SocialWorld, binding, load
from prototype.shared_world.cultivation_world_v57 import DEFAULT_VARIANT, VARIANTS
from .play_v62 import Session as Previous, create_server as previous_server, parser


class Session(Previous):
    def __init__(self, runtime, *, manifest=None, save_key=None):
        super().__init__(runtime, manifest=manifest, save_key=save_key)
        self._driver = binding()
        self._current_driver = binding
        self._observer_source = dict(inherited=self._observer_source, version='v6.4',
                                     sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        self.options_fn = lambda context, mind: options(
            context, mind, new_interactions=self.runtime.new_interactions)


def create_server(session, port=6793):
    server = previous_server(session, port)

    class Handler(server.RequestHandlerClass):
        def _send(self, status, content, media='application/json'):
            if media == 'text/html':
                content = content.replace(b'v5.5', b'v6.4')
            elif 'javascript' in media:
                content = content.replace(b'mind55-${state.seed}', b'mind64-${state.seed}')
                content = content.replace('本人在途工作:society.jobs,'.encode(),
                    ('本人在途工作:society.jobs,材料委托:selected.observation?.commissions,'
                     '设施预约:selected.observation?.facility_reservations,'
                     '已知关系:selected.observation?.relationships_v64?.peers,').encode())
            return super()._send(status, content, media)

    server.RequestHandlerClass = Handler
    return server


def main(argv=None):
    args_parser = parser()
    args_parser.description = __doc__
    args_parser.add_argument('--variant', default=DEFAULT_VARIANT, choices=VARIANTS)
    args_parser.add_argument('--weights', type=Path)
    args_parser.add_argument('--save-key', type=Path)
    args_parser.add_argument('--commission-demo', action='store_true',
                             help='start with a pending commission for manual verification')
    args_parser.set_defaults(port=6793)
    args = args_parser.parse_args(argv)
    if not 2 <= args.count <= 500 or not 1 <= args.port <= 65535:
        args_parser.error('count must be 2–500 and port 1–65535')
    import torch

    torch.set_num_threads(1)
    if __name__ == '__main__':
        torch.set_num_interop_threads(1)
    scorer = load(args.manifest, args.weights)
    world = SocialWorld.fixture(count=args.count, seed=args.seed, variant=args.variant,
                                practice_source=True, redistribute=True)
    player = None if args.spectate else sorted(world.state['actors'])[-1]
    if args.commission_demo:
        from prototype.shared_world.tools.evaluate_interactions_v64 import prepare_commission
        prepare_commission(world, 'partial')
        if player is not None:
            player = 'actor.0'
    save_key = args.save_key.read_bytes().strip() if args.save_key else None
    session = Session(MindRuntime(world, scorer, player=player), manifest=args.manifest, save_key=save_key)
    with create_server(session, args.port) as server:
        print(f'http://127.0.0.1:{server.server_port} | {scorer.source} | {scorer.identity}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
