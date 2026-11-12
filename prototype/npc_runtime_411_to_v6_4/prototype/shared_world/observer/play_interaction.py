"""Run the existing 2D observer with the conditional-consent interaction driver."""
from pathlib import Path

from prototype.npc_policy.policy_interaction import options
from prototype.shared_world.interaction_runtime import MindRuntime, binding
from prototype.shared_world.interaction_world import SocialWorld
from .play_v55 import Session as BaseSession, create_server, parser


class Session(BaseSession):
    def __init__(self, runtime, *, manifest=None):
        super().__init__(runtime, options_fn=lambda context, mind: options(
            context, mind, new_interactions=self.runtime.new_interactions), manifest=manifest)

    def _binding(self):
        result = super()._binding()
        result['execution_driver'] = binding()
        return result


def main(argv=None):
    arguments = parser()
    arguments.description = __doc__
    arguments.set_defaults(port=6767)
    args = arguments.parse_args(argv)
    if not 2 <= args.count <= 500 or not 1 <= args.port <= 65535:
        arguments.error('count must be 2–500; port must be 1–65535')
    from prototype.npc_policy.model_v55 import Scorer

    manifest = Path(args.manifest)
    scorer = Scorer(manifest, device='cpu')
    world = SocialWorld.fixture(count=args.count, seed=args.seed,
                                practice_source=True, redistribute=True)
    player = None if args.spectate else sorted(world.state['actors'])[-1]
    session = Session(MindRuntime(world, scorer, player=player), manifest=manifest)
    with create_server(session, args.port) as server:
        print(f'http://127.0.0.1:{server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
