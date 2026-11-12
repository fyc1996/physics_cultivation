"""Observe the v5.6 controller using the existing local 2D interface."""
import hashlib
from copy import deepcopy
from pathlib import Path

from prototype.npc_policy.brain_v56 import Scorer
from prototype.npc_policy.policy_v56 import options
from prototype.shared_world.brain_runtime_v56 import MindRuntime, SocialWorld, binding
from .play_v55 import Session as BaseSession, create_server as base_server, parser


class Session(BaseSession):
    def __init__(self, runtime, *, manifest=None):
        super().__init__(runtime, options_fn=lambda context, mind: options(
            context, mind, new_interactions=self.runtime.new_interactions), manifest=manifest)

    def _binding(self):
        result = super()._binding()
        result['execution_driver'] = binding()
        result['observer_source'] = dict(base=result['observer_source'],
            sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        return result

    def view(self, actor=None):
        with self.lock:
            result = super().view(actor)
            selected = result['selected']
            brain = self.runtime.brains[selected['id']]
            for goal in selected['mind']['personal_goals']:
                plan = brain['plans'].get(goal['id'])
                goal['plans'] = [deepcopy(plan)] if plan else []
            for row in result['rows']:
                if row.get('goal_after') and 'personal_plan' in row:
                    row['goal_after']['plan_transition'] = row['personal_plan']
                    row['goal_after']['decision_stages'] = row['mind_decision'].get('stages', [])
            return result


def create_server(session, port=6768):
    server = base_server(session, port)

    class Handler(server.RequestHandlerClass):
        def _send(self, status, content, media='application/json'):
            if media == 'text/html':
                page = content.decode('utf-8').replace('v5.5', 'v5.6')
                page = page.replace('目标 → 已知依据 → 实际方案评分 → 回应 → 结果。只显示运行记录。',
                                    '展开目标查看个人计划，展开时间线中的结果查看分步选择。')
                content = page.encode('utf-8')
            return super()._send(status, content, media)

    server.RequestHandlerClass = Handler
    return server


def main(argv=None):
    arguments = parser()
    arguments.description = __doc__
    arguments.set_defaults(port=6768)
    arguments.add_argument('--width', type=int, default=96)
    args = arguments.parse_args(argv)
    if not 2 <= args.count <= 500 or not 1 <= args.port <= 65535:
        arguments.error('count must be 2–500 and port 1–65535')
    scorer = Scorer(args.manifest, width=args.width)
    world = SocialWorld.fixture(count=args.count, seed=args.seed,
                                practice_source=True, redistribute=True)
    player = None if args.spectate else sorted(world.state['actors'])[-1]
    session = Session(MindRuntime(world, scorer, player=player), manifest=args.manifest)
    with create_server(session, args.port) as server:
        print(f'http://127.0.0.1:{server.server_port} | {scorer.source}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
