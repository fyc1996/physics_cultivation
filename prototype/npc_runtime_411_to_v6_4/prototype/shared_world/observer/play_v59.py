"""Local 2D observer for the open cultivation world."""
import hashlib
from pathlib import Path

from prototype.npc_policy.checkpoint_v59 import load
import torch
from prototype.npc_policy.policy_v59 import options
from prototype.npc_policy.planning_v58 import visible
from prototype.shared_world.cultivation_runtime_v59 import MindRuntime, SocialWorld, binding
from prototype.shared_world.cultivation_world_v57 import DEFAULT_VARIANT, VARIANTS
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
            parked = self.runtime.parked[selected['id']]
            for goal in selected['mind']['personal_goals']:
                goal['plans'] = visible(brain, parked, goal['id'], selected['observation'])
            for row in result['rows']:
                if not row.get('goal_after') or 'personal_plan' not in row:
                    continue
                stages = row['mind_decision'].get('stages', [])
                row['goal_after']['decision_evidence'] = {
                    '个人目标与本步条件': row.get('goal_accounting'),
                    '本人后来观察到的目标变化': row.get('observed_goal_changes', []),
                    '分步选择': stages,
                    '计划变化': row['personal_plan'],
                    '下次定时复查': row.get('scheduled_review_at'),
                    '本人已知条件与即时结果': row.get('observable_outcome', {}),
                }
            return result


def create_server(session, port=6772):
    server = base_server(session, port)

    class Handler(server.RequestHandlerClass):
        def _send(self, status, content, media='application/json'):
            if media == 'text/html':
                page = content.decode('utf-8').replace('v5.5', 'v5.9')
                page = page.replace('目标 → 已知依据 → 实际方案评分 → 回应 → 结果。只显示运行记录。',
                                    '展开个人认识查看已知修仙条件，展开时间线查看选择、消耗及实际结果。')
                content = page.encode('utf-8')
            if 'javascript' in media:
                script = content.decode('utf-8')
                script = script.replace('<h3>人格</h3>', '<details><summary>本人收到的证据、责任与庇护</summary>${factsHTML(selected.observation?.social_rules || {})}</details><h3>人格</h3>')
                content = script.encode('utf-8')
            return super()._send(status, content, media)

    server.RequestHandlerClass = Handler
    return server


def main(argv=None):
    args_parser = parser()
    args_parser.description = __doc__
    args_parser.add_argument('--variant', default=DEFAULT_VARIANT, choices=VARIANTS)
    args_parser.add_argument('--weights', type=Path)
    args_parser.set_defaults(port=6772)
    args = args_parser.parse_args(argv)
    if not 2 <= args.count <= 500 or not 1 <= args.port <= 65535:
        args_parser.error('count must be 2–500 and port 1–65535')
    torch.set_num_threads(1)
    scorer = load(args.manifest, args.weights)
    world = SocialWorld.fixture(count=args.count, seed=args.seed, variant=args.variant,
                                practice_source=True, redistribute=True)
    player = None if args.spectate else sorted(world.state['actors'])[-1]
    session = Session(MindRuntime(world, scorer, player=player), manifest=args.manifest)
    with create_server(session, args.port) as server:
        print(f'http://127.0.0.1:{server.server_port} | {scorer.source} | {scorer.identity}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
