"""Observe and play the v6.4 expansion on an offline local server."""
from hashlib import sha256
import json
import os
from pathlib import Path

if __name__ == '__main__':
    for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ[variable] = '1'

import torch

from prototype.shared_world import cultivation_runtime_v64_assisted_recovery as assisted_recovery
from prototype.shared_world import cultivation_runtime_v64_bound as bound
from prototype.shared_world import cultivation_runtime_v64_cash as cash
from prototype.shared_world import cultivation_runtime_v64_commitments as commitments
from prototype.shared_world import cultivation_runtime_v64_dispute as dispute
from prototype.shared_world import cultivation_runtime_v64_estate as estate
from prototype.shared_world import cultivation_runtime_v64_evacuation as evacuation
from prototype.shared_world import cultivation_runtime_v64_expansion as expansion
from prototype.shared_world import cultivation_runtime_v64_field_stewardship as field_stewardship
from prototype.shared_world import cultivation_runtime_v64_joint as joint
from prototype.shared_world import cultivation_runtime_v64_numeric as numeric
from prototype.shared_world import cultivation_runtime_v64_lesson_appointments as lesson_appointments
from prototype.shared_world import cultivation_runtime_v64_market as market
from prototype.shared_world import cultivation_runtime_v64_outposts as outposts
from prototype.shared_world import cultivation_runtime_v64_research as research
from prototype.shared_world import cultivation_runtime_v64_stations as stations
from prototype.shared_world import cultivation_runtime_v64_station_pass as station_pass
from prototype.shared_world import cultivation_runtime_v64_station_shelter as station_shelter
from prototype.shared_world.tools.collect_assisted_recovery_v64 import PATIENT, fixture as recovery_fixture
from prototype.shared_world.tools.collect_organization_aid_v64 import submit
from prototype.shared_world.tools.collect_evacuation_v64 import REQUESTER, fixture as evacuation_fixture
from prototype.shared_world.tools.collect_field_stewardship_v64 import APPLICANT, fixture as field_fixture
from prototype.shared_world.tools.collect_lesson_appointments_v64 import LEARNER, fixture as lesson_slot_fixture
from prototype.shared_world.tools.collect_research_v64 import A as RESEARCHER, fixture as research_fixture
from prototype.shared_world.tools.collect_station_v64 import FOUNDER, fixture as station_fixture
from prototype.shared_world.tools.collect_station_shelter_v64 import VISITOR, fixture as station_shelter_fixture
from prototype.shared_world.tools.train_commitments_v64 import fixture as commitment_fixture
from prototype.shared_world.tools.train_dispute_truce_v64 import fixture as dispute_fixture
from prototype.shared_world.tools.train_estate_commitments_v64 import HEIR, fixture as estate_fixture
from prototype.shared_world.tools.train_organization_shelter_v64 import fixture
from prototype.shared_world.tools.train_private_information_v64 import fixture as information_fixture
from prototype.shared_world.tools.train_regional_market_v64 import fixture as market_fixture
from .play_v64_aid import Session as ParentSession, create_server as parent_server, parser, prepare_aid_demo


LABELS = {
    'org_shelter_contribute': '捐赠庇护物资',
    'org_shelter_request': '请求会馆庇护',
    'org_shelter_assign': '委派守卫',
    'org_shelter_reply': '回应值守委派',
    'org_shelter_end': '结束庇护',
    'OrganizationShelter': '会馆庇护',
    'social_relay': '转述证据',
    'social_report': '告知保密证据',
    'social_expose': '揭示说法矛盾',
    'PrivateInformationChanged': '收到私下消息',
    'org_cash_deposit': '向会馆出资',
    'org_cash_offer': '从会馆现金账户拨款',
    'OrganizationCash': '会馆现金账户',
    'local_pass': '申领地方通行凭证',
    'dispute_offer_truce': '提出暂缓争端',
    'dispute_reply_truce': '回应暂缓提议',
    'dispute_end_truce': '结束暂缓约定',
    'DisputeTruceChanged': '争端约定变化',
    'estate_read_commitments': '查阅前人旧约',
    'estate_reply_commitment': '回应前人旧约',
    'EstateCommitmentsChanged': '继承档案变化',
    'research_propose': '提出研究假设',
    'research_reply': '回应研究提议',
    'research_review': '核对研究结果',
    'ResearchTrialChanged': '共同研究进展',
    'evacuation_request': '请求协助撤离',
    'evacuation_reply': '回应撤离请求',
    'evacuation_meet': '确认会合',
    'evacuation_finish': '核对抵达与补给',
    'evacuation_exit': '退出撤离约定',
    'evacuation_report_recovery': '告知疗伤结果',
    'care_request': '请求协助疗伤',
    'care_reply': '回应疗伤请求',
    'care_begin': '同意开始疗伤',
    'care_stop': '停止互助疗伤',
    'RecoveryStarted': '开始疗伤',
    'RecoveryPaused': '暂停疗伤',
    'RecoveryCompleted': '伤势恢复',
    'EvacuationChanged': '撤离进展',
    'station_propose': '提议创立互助站',
    'station_reply': '回应创立提议',
    'station_fund': '向互助站注资',
    'station_invite': '邀请加入互助站',
    'station_answer_invite': '回应入站邀请',
    'station_nominate': '提名继任掌事者',
    'station_take_office': '接受掌事交接',
    'station_leave': '退出互助站',
    'station_close': '关闭互助站',
    'station_offer': '提出互助金援',
    'station_request_pact': '提出站际金援协议',
    'station_reply_pact': '回应站际金援协议',
    'station_counter_pact': '改提站际金援条款',
    'station_end_pact': '终止站际金援协议',
    'station_refer': '为本站成员申请协作金援',
    'station_shelter_request': '请求互助站庇护',
    'station_shelter_assign': '邀请成员值守',
    'station_shelter_reply': '回应值守邀请',
    'station_shelter_end': '结束互助站庇护',
    'StationShelterChanged': '互助站庇护进展',
    'field_propose': '提议管辖田地采集区',
    'field_reply': '回应田地管辖提议',
    'field_end': '终止田地管辖',
    'field_request_pass': '申请田地通行证',
    'field_answer_pass': '回应田地通行申请',
    'field_offer_transfer': '提出片区移交',
    'field_answer_transfer': '回应片区移交',
    'field_ratify_transfer': '独立复核片区移交',
    'field_cancel_transfer': '撤回片区移交提议',
    'field_appeal_pass': '就通行被拒提出申诉',
    'field_explain_denial': '说明拒绝理由',
    'field_rule_appeal': '独立裁定通行申诉',
    'field_withdraw_appeal': '撤回通行申诉',
    'lesson_propose_slot': '提出上课时段',
    'lesson_reply_slot': '回应上课时段',
    'lesson_counter_slot': '另提上课时段',
    'lesson_check_in': '确认到达上课地点',
    'lesson_cancel_slot': '取消约定时段',
    'LessonAppointmentChanged': '上课预约变化',
    'LessonAppointmentWindow': '上课时段提醒',
    'FieldStewardshipChanged': '田地管辖进展',
    'station_pass_seek': '请求本站支持通行申请',
    'station_pass_sponsor': '回应通行协商请求',
    'station_pass_review': '独立复核通行协商',
    'station_pass_withdraw': '撤回通行协商',
    'StationPassResolved': '管辖站处理了通行申请',
    'outpost_deploy': '提出补给点派驻',
    'outpost_reply': '回应补给点派驻',
    'outpost_request': '在补给点请求清水',
    'outpost_offer': '提出交付清水',
    'outpost_close_request': '结束补给请求',
    'outpost_end': '结束派驻',
    'OutpostHandoverResolved': '补给交付结果',
    'fields_entrance': '田地入口',
    'rice_fields': '稻田',
    'dew.spring_bank': '泉畔药圃',
    'dew.dry_slope': '坡地药圃',
    'AidStationChanged': '互助站进展',
}

PERSONAL_INTERACTIONS = '''
  function recentPersonalInteractions(selected) {
    const observation = selected.observation;
    const events = [...(observation?.dispute_truce_v64?.events || []),
                    ...(observation?.estate_commitments_v64?.events || []),
                    ...(observation?.research_v64?.events || []),
                    ...(observation?.evacuation_v64?.events || []),
                    ...(observation?.local_station_v64?.events || []),
                    ...(observation?.station_shelter_v64?.events || []),
                    ...(observation?.field_stewardship_v64?.events || []),
                    ...(observation?.lesson_appointments_v64?.events || []),
                    ...(observation?.assisted_recovery_v64?.events || []),
                    ...(observation?.assisted_recovery_v64?.milestones || []),
                    ...(observation?.station_pass_v64?.events || []),
                    ...(observation?.station_pass_v64?.outcomes || []),
                    ...(observation?.outposts_v64?.events || []),
                    ...(observation?.outposts_v64?.outcomes || [])]
      .sort((a, b) => a.sequence - b.sequence).slice(-5);
    if (!events.length) return '';
    const responses = {accept: '接受', decline: '拒绝', acknowledge: '承认旧约',
                       supported: '支持假设', refuted: '推翻假设', inconclusive: '结果未定',
                       uphold: '维持原决定', grant: '批准通行'};
    const rows = events.map(event => {
      const people = event.other ? `${event.actor} → ${event.other}` : event.actor;
      const phase = {opened: '时段已开始', missed: '错过约定时段', stopped: '参与者主动停止',
                     time_elapsed: '援手约定时长到期', helper_unavailable: '援手无法继续',
                     patient_unavailable: '伤者无法继续', granted: '签发通行证', denied: '拒发通行证',
                     delivered: '清水已转移', ended: '交付已结束'};
      const response = responses[event.terms?.decision || event.result?.outcome] || phase[event.phase];
      const action = expansionLabels[event.verb || event.kind] || event.verb || event.kind;
      return `<li>${esc(timeLabel(event.at))} · ${esc(people)} · ${esc(action)}${response ? ` · ${esc(response)}` : ''}</li>`;
    });
    return `<h3>本人最近交互</h3><ol class="fact-list">${rows.join('')}</ol>`;
  }
'''


class Session(ParentSession):
    def __init__(self, runtime, *, driver=expansion, focus_actor=None, **terms):
        super().__init__(runtime, **terms)
        self._focus_actor = focus_actor
        self._driver = driver.binding()
        self._current_driver = driver.binding
        self._observer_source = dict(inherited=self._observer_source, version='v6.4-expansion',
                                     sha256=sha256(Path(__file__).read_bytes()).hexdigest())
        self.options_fn = lambda context, mind: driver.options(
            context, mind, new_interactions=self.runtime.new_interactions)

    def view(self, actor=None):
        return super().view(self._focus_actor if actor is None else actor)


def create_server(session, port):
    server = parent_server(session, port)

    class Handler(server.RequestHandlerClass):
        def _send(self, status, content, media='application/json'):
            if media == 'text/html':
                content = content.replace(b'v5.5', b'v6.4 Expansion')
            elif 'javascript' in media:
                additions = ('本人在途工作:society.jobs,庇护:selected.observation?.organization_shelter_v64,'
                             '私下消息:selected.observation?.private_information,'
                             '会馆现金:selected.observation?.organization_cash_v64,'
                             '地方交易:selected.observation?.regional_trade_v64,'
                             '争端约定:selected.observation?.dispute_truce_v64,'
                             '前人旧约:selected.observation?.estate_commitments_v64,'
                             '共同研究:selected.observation?.research_v64?.trials,'
                             '撤离约定:selected.observation?.evacuation_v64?.cases,'
                             '互助站:selected.observation?.local_station_v64,'
                             '互助站庇护:selected.observation?.station_shelter_v64?.requests,'
                             '田地管辖:selected.observation?.field_stewardship_v64,'
                             '上课预约:selected.observation?.lesson_appointments_v64?.slots,'
                             '互助疗伤:selected.observation?.assisted_recovery_v64?.cases,'
                             '站际通行协商:selected.observation?.station_pass_v64?.cases,'
                             '附近补给点:selected.observation?.outposts_v64?.directory,'
                             '补给点派驻:selected.observation?.outposts_v64?.assignments,'
                             '清水请求:selected.observation?.outposts_v64?.requests,')
                content = content.replace('本人在途工作:society.jobs,'.encode(), additions.encode())
                labels = json.dumps(LABELS, ensure_ascii=False)
                content = content.replace(b'const PHASES = {',
                    f'const expansionLabels = {labels};\n  const PHASES = {{'.encode())
                content = content.replace(b'function detailHTML(selected) {',
                    f'{PERSONAL_INTERACTIONS}\n  function detailHTML(selected) {{'.encode())
                content = content.replace('return `<h3>个人目标与已知依据'.encode(),
                    'return `${recentPersonalInteractions(selected)}<h3>个人目标与已知依据'.encode())
                content = content.replace(b"esc(record.kind || record.action?.verb || record.domain || '')",
                    b"esc(expansionLabels[record.verb || record.action?.['verb']] || "
                    b"aidLabels[record.verb || record.kind || record.action?.['verb']] || "
                    b"v61Labels[record.verb || record.kind || record.action?.['verb']] || "
                    b"record.verb || record.kind || record.action?.['verb'] || record.domain || '')")
                content = content.replace(b'const links=new Map();',
                    b'Object.assign(names, expansionLabels);\n    const links=new Map();')
                content = content.replace(b"const chosen = decision.scored_choices?.find(c => c.chosen), receipt = record.receipt;",
                    b"const jointStep = decision.trace?.find(c => c.stage === 'joint_policy');\n"
                    b"      const move = jointStep?.candidates?.[jointStep?.selected_index];\n"
                    b"      const chosen = decision.scored_choices?.find(c => c.chosen) || (move && {"
                    b"route: expansionLabels[move.verb] || move.verb, score: jointStep.scores[jointStep.selected_index]});\n"
                    b"      const receipt = record.receipt;")
                content = content.replace(b'choice.action?.verb]',
                    b"expansionLabels[choice.action?.['verb']] || aidLabels[choice.action?.['verb']] || "
                    b"v61Labels[choice.action?.['verb']] || choice.action?.['verb'], "
                    b"...(choice.districts || []).map(district => expansionLabels[district] || district)]")
            return super()._send(status, content, media)

    server.RequestHandlerClass = Handler
    return server


def main(argv=None):
    cli = parser()
    for name in ('weights', 'aid-weights', 'membership-weights', 'shelter-weights', 'information-weights',
                 'cash-weights', 'market-weights', 'dispute-weights', 'estate-weights', 'commitment-weights'):
        cli.add_argument('--'+name, type=Path)
    cli.add_argument('--player-actor', type=int)
    cli.add_argument('--research', action='store_true', help='enable the research authority in an ordinary world')
    cli.add_argument('--evacuation', action='store_true', help='enable escorted evacuation in an ordinary world')
    cli.add_argument('--stations', action='store_true', help='enable local aid stations in an ordinary world')
    cli.add_argument('--station-shelter', action='store_true', help='enable station shelter in an ordinary world')
    cli.add_argument('--field-stewardship', action='store_true', help='enable negotiated field stewardship')
    cli.add_argument('--lesson-appointments', action='store_true', help='enable negotiated class schedules')
    cli.add_argument('--assisted-recovery', action='store_true', help='enable consented help with native wounds')
    cli.add_argument('--station-pass', action='store_true', help='enable station sponsorship of field applications')
    cli.add_argument('--outposts', action='store_true', help='enable station water outposts')
    cli.add_argument('--bound-policy', action='store_true', help='score personally bound candidates before acting')
    cli.add_argument('--bound-weights', type=Path)
    cli.add_argument('--joint-weights', type=Path, help='load an experimental recurrent joint policy')
    cli.add_argument('--numeric-weights', type=Path, help='generate bounded numeric terms before joint scoring')
    demos = cli.add_mutually_exclusive_group()
    for kind in ('shelter', 'information', 'cash', 'market', 'dispute', 'estate', 'commitment', 'research',
                 'evacuation', 'station', 'station-pact', 'station-shelter', 'field-stewardship', 'field-districts',
                 'field-transfer', 'field-appeal', 'lesson-appointments', 'assisted-recovery', 'station-pass', 'outpost'):
        demos.add_argument('--'+kind+'-demo', action='store_true')
    cli.set_defaults(port=6811)
    args = cli.parse_args(argv)
    if not 2 <= args.count <= 500 or not 1 <= args.port <= 65535:
        cli.error('count must be 2–500 and port 1–65535')
    if any((args.shelter_demo, args.information_demo, args.cash_demo, args.dispute_demo,
            args.estate_demo, args.commitment_demo, args.research_demo, args.evacuation_demo,
            args.station_demo, args.station_pact_demo, args.station_shelter_demo,
            args.field_stewardship_demo, args.field_districts_demo, args.lesson_appointments_demo,
            args.assisted_recovery_demo, args.outpost_demo)) and args.count != 4:
        cli.error('diagnostic demos require count 4')
    if args.market_demo and args.count != 5:
        cli.error('market demo requires count 5')
    if args.field_transfer_demo and args.count != 6:
        cli.error('field transfer demo requires count 6')
    if args.field_appeal_demo and args.count != 6:
        cli.error('field appeal demo requires count 6')
    if args.station_pass_demo and args.count != 6:
        cli.error('station pass demo requires count 6')
    if args.player_actor is not None and not 0 <= args.player_actor < args.count:
        cli.error('player-actor must be an actor index in this world')
    torch.set_num_threads(1)
    driver = expansion
    for name, available_driver in (('cash', cash), ('market', market), ('dispute', dispute), ('estate', estate),
                                   ('commitment', commitments)):
        if getattr(args, name+'_demo') or getattr(args, name+'_weights'):
            driver = available_driver
    if args.research or args.research_demo:
        driver = research
    if args.evacuation or args.evacuation_demo:
        driver = evacuation
    if args.stations or args.station_demo or args.station_pact_demo:
        driver = stations
    if args.station_shelter or args.station_shelter_demo:
        driver = station_shelter
    if (args.field_stewardship or args.field_stewardship_demo or args.field_districts_demo
            or args.field_transfer_demo or args.field_appeal_demo):
        driver = field_stewardship
    if args.lesson_appointments or args.lesson_appointments_demo:
        driver = lesson_appointments
    if args.assisted_recovery or args.assisted_recovery_demo:
        driver = assisted_recovery
    if args.station_pass or args.station_pass_demo:
        driver = station_pass
    if args.outposts or args.outpost_demo:
        driver = outposts
    if args.bound_policy or args.bound_weights is not None:
        driver = bound
    if args.joint_weights is not None:
        driver = joint
    if args.numeric_weights is not None:
        driver = numeric
    extra = {name: getattr(args, name) for name in ('cash_weights', 'market_weights', 'dispute_weights',
                                                    'estate_weights', 'commitment_weights', 'bound_weights',
                                                    'joint_weights', 'numeric_weights')
             if getattr(args, name) is not None}
    scorer = driver.load(args.manifest, args.weights, aid_weights=args.aid_weights,
                         membership_weights=args.membership_weights, shelter_weights=args.shelter_weights,
                         information_weights=args.information_weights, **extra)
    actor = f'actor.{args.count-1}'
    if args.shelter_demo:
        world, actor = fixture(args.seed, stocked=True, pressure=True), 'actor.2'
    elif args.information_demo:
        world, actor = information_fixture(args.seed)[0], 'actor.1'
    elif args.market_demo:
        world, actor = market_fixture(args.seed, restricted=args.seed % 2 == 0)[0], 'actor.2'
    elif args.dispute_demo:
        world, actor = dispute_fixture(args.seed, tension=True)[0], 'actor.0'
    elif args.estate_demo:
        world, actor = estate_fixture(args.seed)[0], HEIR
    elif args.commitment_demo:
        world, actor = commitment_fixture(args.seed)[0], 'actor.0'
    elif args.research_demo:
        world, actor = research_fixture(args.seed)[0], RESEARCHER
    elif args.evacuation_demo:
        world, actor = evacuation_fixture(args.seed), REQUESTER
    elif args.station_demo or args.station_pact_demo:
        world, actor = station_fixture(args.seed, pair=args.station_pact_demo), FOUNDER
    elif args.station_shelter_demo:
        world, actor = station_shelter_fixture(args.seed), VISITOR
    elif args.field_stewardship_demo or args.field_districts_demo or args.field_transfer_demo or args.field_appeal_demo:
        world = field_fixture(args.seed, divided=args.field_districts_demo, transfer=args.field_transfer_demo,
                              appeal=args.field_appeal_demo)
        actor = APPLICANT if args.field_appeal_demo else FOUNDER
    elif args.lesson_appointments_demo:
        world, actor = lesson_slot_fixture(args.seed), LEARNER
    elif args.assisted_recovery_demo:
        world, actor = recovery_fixture(args.seed), PATIENT
    elif args.station_pass_demo:
        world, actor = field_fixture(args.seed, transfer=True), 'actor.3'
        charter = world.observe(FOUNDER)['field_stewardship_v64']['charters'][0]['id']
        submit(world, actor, 'field_request_pass', charter=charter)
    elif args.outpost_demo:
        base = station_shelter_fixture(args.seed)
        world, actor = driver.SocialWorld(base.state, base.native), 'actor.1'
        station = world.observe(FOUNDER)['local_station_v64']['groups'][0]['id']
        submit(world, FOUNDER, 'outpost_deploy', station=station, to=actor, place='fields', seconds=3600)
    else:
        fixture_terms = {'plants': 0} if args.cash_demo else {'practice_source': True, 'redistribute': True}
        world = driver.SocialWorld.fixture(count=args.count, seed=args.seed, **fixture_terms)
        if args.cash_demo:
            prepare_aid_demo(world)
            submit(world, 'actor.1', 'org_cash_deposit', amount=12)
            if args.spectate and args.cash_weights:
                submit(world, 'actor.2', 'org_aid_request', amount=12, seconds=1800)
            actor = 'actor.0'
    if not isinstance(world, driver.SocialWorld):
        world = driver.SocialWorld(world.state, world.native)
        world.validate()
    if args.player_actor is not None:
        actor = f'actor.{args.player_actor}'
    focus = actor if any((args.estate_demo, args.assisted_recovery_demo, args.station_pass_demo,
                         args.outpost_demo)) else None
    session = Session(driver.MindRuntime(world, scorer, player=None if args.spectate else actor),
                      manifest=args.manifest, driver=driver, focus_actor=focus)
    with create_server(session, args.port) as server:
        print(f'http://127.0.0.1:{server.server_port} | {scorer.source} | {scorer.identity}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
