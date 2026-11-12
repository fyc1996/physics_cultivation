"""Local 2D observer for the open cultivation world."""
import hashlib
import json
from pathlib import Path

import torch

from prototype.npc_policy.checkpoint_v61 import load
from prototype.npc_policy.policy_v61 import options
from prototype.npc_policy.planning_v58 import visible
from prototype.shared_world.cultivation_runtime_v61 import MindRuntime, SocialWorld, binding
from prototype.shared_world.cultivation_world_v57 import DEFAULT_VARIANT, VARIANTS
from prototype.shared_world.interaction_world_v61 import EVENTS
from .play_v55 import Session as BaseSession, create_server as base_server, parser


LABELS = {
    'journey_propose': '邀请同行', 'journey_respond': '回应同行', 'journey_withdraw': '撤回邀请',
    'journey_check_in': '已会合', 'journey_contribute': '提交采集成果', 'journey_pause': '暂停同行',
    'journey_resume': '继续同行', 'journey_exit': '退出同行',
    'news_ask': '询问见闻', 'news_answer': '分享见闻', 'news_decline': '拒绝分享',
    'life_invite_contest': '邀请切磋', 'life_accept_contest': '接受切磋',
    'life_decline_contest': '拒绝切磋', 'life_retreat_contest': '退出切磋', 'life_play_contest': '选择本回合行动',
    'life_offer_handover': '提议交接', 'life_accept_handover': '接受交接',
    'life_grant_access': '授予查阅权限', 'life_revoke_access': '收回查阅权限',
    'life_claim_office': '接任会馆职务', 'life_read_archive': '查阅档案', 'life_retreat': '闭关',
    'life_set_heir': '指定继承人', 'life_revoke_heir': '撤回遗嘱',
    'LifeContestResolved': '切磋回合结算', 'LifeEstateSettled': '遗产结算',
    'SocialRuleMediated': '调停核验', 'social_request_mediation': '申请调停',
    'social_consent_mediation': '回应调停', 'social_mediate': '核验案件',
    'local_charter': '宣布地方通行规则', 'local_support': '提供通行担保物资',
    'local_pass': '取得通行证书', 'local_read_archive': '查阅地方记录',
    'LocalCharterAnnounced': '通行规则已公布', 'LocalSupplyContributed': '担保物资已入账',
    'LocalPassGranted': '通行证书已签发', 'LocalNoticeDelivered': '收到地方公告',
    'LocalPassExpired': '通行证书到期', 'LocalCharterExpired': '地方通行规则到期',
}
LABELS.update({event: LABELS[verb] for verb, event in EVENTS.items()})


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
            result['model']['training_manifest'] = getattr(self.runtime.scorer, 'training_manifest', None)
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
                    '本人观察到的在途事项变化': row.get('affair_changes', []),
                    '本人已知条件与即时结果': row.get('observable_outcome', {}),
                    '当时的个人成本与收益估计': row['mind_decision'].get('personal_estimate', {}),
                }
            return result


def create_server(session, port=6775):
    server = base_server(session, port)

    class Handler(server.RequestHandlerClass):
        def _send(self, status, content, media='application/json'):
            if media == 'text/html':
                page = content.decode('utf-8').replace('v5.5', 'v6.1')
                page = page.replace('目标 → 已知依据 → 实际方案评分 → 回应 → 结果。只显示运行记录。',
                                    '展开个人认识查看已知修仙条件，展开时间线查看选择、消耗及实际结果。')
                content = page.encode('utf-8')
            if 'javascript' in media:
                script = content.decode('utf-8')
                labels = json.dumps(LABELS, ensure_ascii=False)
                script = script.replace('  const PHASES = {', f'  const v61Labels = {labels};\n  const PHASES = {{')
                script = script.replace('const names={SocialInquiry:', 'const names={...v61Labels,SocialInquiry:')
                script = script.replace(
                    'to=record.other||record.action?.terms?.to,verb=record.kind||record.action?.verb',
                    'to=record.other||record.action?.terms?.to||'
                    '(record.audience?.length===2 && record.audience.includes(from) && record.audience.find(p=>p!==from)),'
                    'verb=record.verb||record.kind||record.action?.verb',
                )
                script = script.replace('choice.action?.verb]', 'v61Labels[choice.action?.verb] || choice.action?.verb]')
                script = script.replace('next.model.manifest ||', 'next.model.training_manifest || next.model.manifest ||')
                script = script.replace(
                    "esc(record.kind || record.action?.verb || record.domain || '')",
                    "esc(v61Labels[record.verb || record.kind || record.action?.verb] || record.kind || record.action?.verb || record.domain || '')",
                )
                script = script.replace("mind55-${state.seed}", "mind61-${state.seed}")
                script = script.replace('<h3>人格</h3>', '<details><summary>本人收到的证据、责任与庇护</summary>${factsHTML(selected.observation?.social_rules || {})}</details><details><summary>在途事项、工作与地方变化</summary>${factsHTML({事项:selected.observation?.affairs,合作:selected.observation?.interaction_v60,处境:selected.observation?.life_v60,地方:selected.observation?.local_v61})}</details><h3>人格</h3>')
                content = script.encode('utf-8')
            return super()._send(status, content, media)

    server.RequestHandlerClass = Handler
    return server


def main(argv=None):
    args_parser = parser()
    args_parser.description = __doc__
    args_parser.add_argument('--variant', default=DEFAULT_VARIANT, choices=VARIANTS)
    args_parser.add_argument('--weights', type=Path)
    args_parser.add_argument('--warm-start', type=Path)
    args_parser.set_defaults(port=6775)
    args = args_parser.parse_args(argv)
    if not 2 <= args.count <= 500 or not 1 <= args.port <= 65535:
        args_parser.error('count must be 2–500 and port 1–65535')
    torch.set_num_threads(1)
    scorer = load(args.manifest, args.weights, warm_start=args.warm_start)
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
