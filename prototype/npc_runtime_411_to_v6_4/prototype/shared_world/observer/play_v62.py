"""Experimental v6.2 local player and developer observer."""
import hashlib
import hmac
import json
import os
from pathlib import Path

if __name__ == '__main__':
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    os.environ.setdefault('OMP_NUM_THREADS', '1')

from prototype.npc_policy.planning_v58 import visible
from prototype.shared_world.cultivation_world_v57 import DEFAULT_VARIANT, VARIANTS
from .play_v55 import Session as BaseSession, observer_binding, parser
from .play_v61 import create_server as previous_server


PLAYER_SAVE = 'mind62-player-save/1'
PLAN_FIELDS = (
    'family', 'feasibility', 'reason', 'earliest_start', 'expected_finish', 'deadline',
    'steps', 'evidence', 'action', 'goal_id', 'prediction', 'score', 'selected',
)


class Session(BaseSession):
    def __init__(self, runtime, *, manifest=None, save_key=None):
        from prototype.npc_policy.policy_v62 import options
        from prototype.shared_world.cultivation_runtime_v62 import binding

        self._driver = binding()
        self._current_driver = binding
        self._observer_source = dict(base=observer_binding(), version='v6.2',
            inherited_sha256=hashlib.sha256(Path(__file__).with_name('play_v61.py').read_bytes()).hexdigest(),
            sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        self._player = runtime.player
        if self._player is not None:
            from cryptography.fernet import Fernet
            self._save_key = Fernet.generate_key() if save_key is None else save_key
            self._cipher = Fernet(self._save_key)
        super().__init__(runtime, options_fn=lambda context, mind: options(
            context, mind, new_interactions=self.runtime.new_interactions), manifest=manifest)

    def _binding(self):
        scorer = self.runtime.scorer
        if not all(isinstance(value, str) and value for value in (scorer.identity, scorer.source)):
            raise ValueError('v6.2 observer requires an identified scorer')
        return dict(identity=scorer.identity, source=scorer.source, execution_driver=self._driver,
                    observer_source=self._observer_source)

    def _append(self, row):
        decision = row.get('mind_decision')
        if decision and 'plans_compared' in decision:
            comparisons = [{key: plan[key] for key in PLAN_FIELDS if key in plan}
                           for plan in decision['plans_compared']]
            row = dict(row, mind_decision=dict(decision, plans_compared=comparisons))
        super()._append(row)

    def view(self, actor=None):
        with self.lock:
            player = self.runtime.player
            state = super().view(player if player is not None else actor)
            state['model']['training_manifest'] = getattr(self.runtime.scorer, 'training_manifest', None)
            state['mode'] = 'player' if player is not None else 'spectator'
            selected = state['selected']
            brain = self.runtime.brains[selected['id']]
            parked = self.runtime.parked[selected['id']]
            for goal in selected['mind']['personal_goals']:
                goal['plans'] = visible(brain, parked, goal['id'], selected['observation'])
            if player is not None:
                state['developer_view'] = False
                state['rows'] = [row for row in self.rows if row['actor'] == player][-200:]
                state['row_count'] = sum(row['actor'] == player for row in self.rows)
                state.pop('history_bytes')
                state['events'] = selected['observation'].get('events', [])[-200:]
                for person in state['actors']:
                    if person['id'] != player:
                        person.pop('position', None)
                        person['alive'] = None
                state['scheduler'] = dict(boundary_budget_exhausted=bool(
                    (state.get('scheduler') or {}).get('boundary_budget_exhausted')))
            return state

    def _tag(self, snapshot):
        data = json.dumps(snapshot, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                          allow_nan=False).encode('utf-8')
        return hmac.digest(self._save_key, b'mind62-checkpoint\0' + data, 'sha256').hex()

    def checkpoint(self):
        with self.lock:
            snapshot = super().checkpoint()
            if snapshot['runtime']['execution_driver'] != self._driver:
                raise ValueError('运行源码已更新，请重启观察服务')
            if self._player is None:
                return snapshot
            data = json.dumps(snapshot, separators=(',', ':'), ensure_ascii=False,
                              allow_nan=False).encode('utf-8')
            return dict(schema=PLAYER_SAVE, snapshot_tag=self._tag(snapshot),
                        sealed=self._cipher.encrypt(data).decode('ascii'))

    def load_checkpoint(self, saved):
        with self.lock:
            if self._current_driver() != self._driver:
                raise ValueError('运行源码已更新，请重启观察服务')
            if self._player is not None:
                from cryptography.fernet import InvalidToken
                try:
                    if saved['schema'] != PLAYER_SAVE:
                        raise ValueError('invalid player save schema')
                    snapshot = json.loads(self._cipher.decrypt(saved['sealed'].encode('ascii')))
                    if not hmac.compare_digest(saved['snapshot_tag'], self._tag(snapshot)):
                        raise ValueError('invalid player save tag')
                    saved = snapshot
                except (InvalidToken, ValueError, TypeError, KeyError, AttributeError) as error:
                    raise ValueError('玩家存档无效，或存档密钥与当前服务不匹配') from error
            runtime = saved['runtime']
            while 'player' not in runtime and 'runtime' in runtime:
                runtime = runtime['runtime']
            if runtime['player'] != self._player:
                raise ValueError('存档的玩家身份与当前会话不匹配')
            super().load_checkpoint(saved)


def create_server(session, port=6778):
    server = previous_server(session, port)
    player_mode = session.runtime.player is not None

    class Handler(server.RequestHandlerClass):
        def _send(self, status, content, media='application/json'):
            if media == 'text/html':
                page = content.decode('utf-8').replace('v5.5', 'v6.2')
                page = page.replace('目标 → 已知依据 → 实际方案评分 → 回应 → 结果。只显示运行记录。',
                                    '展开时间线中的方案比较，查看当时的可行性、时间与结果估计。')
                if player_mode:
                    page = page.replace('箭头为最近交互记录 · 点击人物查看本人状态', '箭头为玩家已知的交互记录')
                    page = page.replace('开发者私有观察 · 非 NPC 共享信息', '玩家本人认识')
                    page = page.replace('开发者记录 · 包括个人决策来源', '玩家行动与本人收到的事件')
                    page = page.replace('展开时间线中的方案比较，查看当时的可行性、时间与结果估计。',
                                        '个人认识与可选行动来自玩家当前所知。')
                content = page.encode('utf-8')
            if 'javascript' in media:
                script = content.decode('utf-8').replace('mind55-${state.seed}', 'mind62-${state.seed}')
                script = script.replace('    const records = [...(state.events', PLAN_RENDERER + '\n    const records = [...(state.events')
                script = script.replace('${source}${flow}<details>', '${source}${flow}${planComparison(decision.plans_compared)}<details>')
                script = script.replace('开发者记录 · 实际条款 / 收据 / 决策轨迹',
                                        "${state.developer_view ? '开发者记录 · 实际条款 / 收据 / 决策轨迹' : '本人所知的条款与收据'}")
                script = script.replace('if (target) safely(() => refresh(target.dataset.actor));',
                                        'if (target && (!state?.player.id || target.dataset.actor === state.player.id)) safely(() => refresh(target.dataset.actor));')
                script = script.replace('data-actor="${esc(a.id)}" aria-pressed=',
                                        'data-actor="${esc(a.id)}" ${next.player.id && !a.player ? "disabled" : ""} aria-pressed=')
                content = script.encode('utf-8')
            return super()._send(status, content, media)

    server.RequestHandlerClass = Handler
    return server


# The base renderer already escapes every value in factsHTML. Keep the candidate
# summary shallow so evidence and ordered steps remain expandable on mobile.
PLAN_RENDERER = """
    function planComparison(plans) {
      if (!plans?.length) return '';
      return `<details class="plans-compared"><summary>比较过的方案（${plans.length}）</summary>${plans.map(plan =>
        `<details class="compared-plan"><summary>${plan.selected ? '已选 · ' : ''}${esc(plan.family)} · ${esc(plan.action?.verb)} · ${esc(plan.feasibility)}</summary>
        ${factsHTML({原因:plan.reason,最早开始:plan.earliest_start,预计结束:plan.expected_finish,期限:plan.deadline,
          步骤:plan.steps,依据:plan.evidence,行动:plan.action,目标:plan.goal_id,
          结果估计:plan.prediction,评分:plan.score})}</details>`
      ).join('')}</details>`;
    }
"""


def main(argv=None):
    args_parser = parser()
    args_parser.description = __doc__
    args_parser.add_argument('--variant', default=DEFAULT_VARIANT, choices=VARIANTS)
    args_parser.add_argument('--weights', type=Path)
    args_parser.add_argument('--warm-start', type=Path)
    args_parser.add_argument('--save-key', type=Path,
                             help='existing Fernet key file for player saves across server restarts')
    args_parser.set_defaults(port=6778)
    args = args_parser.parse_args(argv)
    if not 2 <= args.count <= 500 or not 1 <= args.port <= 65535:
        args_parser.error('count must be 2–500 and port 1–65535')

    import torch
    from prototype.npc_policy.checkpoint_v62 import load
    from prototype.shared_world.cultivation_runtime_v62 import MindRuntime, SocialWorld

    torch.set_num_threads(1)
    if __name__ == '__main__':
        torch.set_num_interop_threads(1)
    scorer = load(args.manifest, args.weights, warm_start=args.warm_start)
    world = SocialWorld.fixture(count=args.count, seed=args.seed, variant=args.variant,
                                practice_source=True, redistribute=True)
    player = None if args.spectate else sorted(world.state['actors'])[-1]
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
