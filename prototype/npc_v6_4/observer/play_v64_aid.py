"""Local observer and player entry point for organization aid."""
import json
from hashlib import sha256
from pathlib import Path

from prototype.shared_world.cultivation_runtime_v64_aid import MindRuntime, SocialWorld, binding, load, options
from prototype.shared_world.cultivation_world_v57 import DEFAULT_VARIANT, HERB, SECT, VARIANTS
from .play_v64 import Session as Previous, create_server as previous_server, parser


LABELS = {
    'org_aid_fund': '确认会馆援助入账',
    'org_aid_request': '向会馆求援',
    'org_aid_offer': '提出会馆援助',
    'org_aid_decline': '拒绝会馆援助请求',
    'OrganizationAidChanged': '会馆援助进展',
    'org_membership_invite': '邀请加入会馆',
    'org_membership_reply': '回应会馆邀请',
    'OrganizationMembershipInvitation': '会馆邀请进展',
}


class Session(Previous):
    def __init__(self, runtime, *, manifest=None, save_key=None):
        super().__init__(runtime, manifest=manifest, save_key=save_key)
        self._driver = binding()
        self._current_driver = binding
        self._observer_source = dict(inherited=self._observer_source, version='v6.4-aid',
                                     sha256=sha256(Path(__file__).read_bytes()).hexdigest())
        self.options_fn = lambda context, mind: options(
            context, mind, new_interactions=self.runtime.new_interactions)


def create_server(session, port=6796):
    server = previous_server(session, port)

    class Handler(server.RequestHandlerClass):
        def _send(self, status, content, media='application/json'):
            if media == 'text/html':
                content = content.replace(b'v5.5', b'v6.4-Aid')
            elif 'javascript' in media:
                replacement = ('本人在途工作:society.jobs,会馆援助:selected.observation?.organization_aid_v64,'
                               '会馆邀请:selected.observation?.organization_membership_v64,')
                content = content.replace('本人在途工作:society.jobs,'.encode(), replacement.encode())
                labels = json.dumps(LABELS, ensure_ascii=False)
                content = content.replace(b'const PHASES = {', f'const aidLabels = {labels};\n  const PHASES = {{'.encode())
                content = content.replace(b'const links=new Map();', b'Object.assign(names, aidLabels);\n    const links=new Map();')
                content = content.replace(b'choice.action?.verb]', b'aidLabels[choice.action?.verb] || choice.action?.verb]')
                content = content.replace(b"esc(record.kind || record.action?.verb || record.domain || '')",
                    b"esc(aidLabels[record.verb || record.kind || record.action?.verb] || record.verb || record.kind || record.action?.verb || record.domain || '')")
                for version in (b'55', b'61', b'62', b'64'):
                    content = content.replace(b'mind' + version + b'-${state.seed}', b'mind64aid-${state.seed}')
            return super()._send(status, content, media)

    server.RequestHandlerClass = Handler
    return server


def prepare_aid_demo(world, *, donation=24):
    """Create membership and finite funding through ordinary commands."""
    serial = 0
    steward, donor, applicant = 'actor.0', 'actor.1', 'actor.2'

    def command(actor, verb, **terms):
        nonlocal serial
        serial += 1
        result = world.command(f'aid-demo.{serial}', actor, verb, **terms)
        if not result['accepted']:
            raise ValueError(f'aid demo setup {verb}: {result["reason"]}')
        return result['reference']

    def travel(place, *actors):
        for actor in actors:
            command(actor, 'travel', place=place)
        world.advance(300)

    travel('guild', donor, applicant)
    for actor in (steward, donor, applicant):
        command(actor, 'organization_join', organization=SECT)
    travel('valley', steward)
    travel('fields', steward)
    command(steward, 'gather', source='dew.spring_bank', quantity=10)
    world.advance(300)
    travel('valley', steward)
    travel('guild', steward)
    lot = next(row['id'] for row in world.observe(steward)['inventory'] if row['item'] == HERB)
    command(steward, 'organization_contribute', organization=SECT, lot=lot, quantity=10)
    command(steward, 'life_claim_office')
    fund = command(donor, 'social_propose', to=steward, kind='gift', terms={'amount': donation}, ttl=600)
    command(steward, 'social_respond', proposal=fund, version=1, decision='accept')
    command(steward, 'org_aid_fund', proposal=fund)


def main(argv=None):
    arguments = parser()
    arguments.description = __doc__
    arguments.add_argument('--variant', default=DEFAULT_VARIANT, choices=VARIANTS)
    arguments.add_argument('--weights', type=Path)
    arguments.add_argument('--aid-weights', type=Path)
    arguments.add_argument('--membership-weights', type=Path)
    arguments.add_argument('--save-key', type=Path)
    arguments.add_argument('--aid-demo', action='store_true')
    arguments.add_argument('--membership-demo', action='store_true')
    arguments.add_argument('--player-actor', type=int)
    arguments.set_defaults(port=6796)
    args = arguments.parse_args(argv)
    minimum = 4 if args.membership_demo else 3 if args.aid_demo else 2
    if not minimum <= args.count <= 500 or not 1 <= args.port <= 65535:
        arguments.error(f'count must be {minimum}–500 and port 1–65535')
    if args.player_actor is not None and not 0 <= args.player_actor < args.count:
        arguments.error('player-actor must be an actor index in this world')

    import torch

    torch.set_num_threads(1)
    if __name__ == '__main__':
        torch.set_num_interop_threads(1)
    scorer = load(args.manifest, args.weights, aid_weights=args.aid_weights,
                  membership_weights=args.membership_weights)
    world = SocialWorld.fixture(count=args.count, seed=args.seed, variant=args.variant,
                                practice_source=True, redistribute=True)
    if args.aid_demo or args.membership_demo:
        prepare_aid_demo(world)
    if args.membership_demo:
        receipt = world.command('membership-demo.travel', 'actor.3', 'travel', place='guild')
        if not receipt['accepted']:
            raise ValueError(receipt['reason'])
        world.advance(300)
    index = args.player_actor if args.player_actor is not None else (
        3 if args.membership_demo else 2 if args.aid_demo else args.count-1)
    player = None if args.spectate else f'actor.{index}'
    save_key = args.save_key.read_bytes().strip() if args.save_key else None
    session = Session(MindRuntime(world, scorer, player=player), manifest=args.manifest, save_key=save_key)
    with create_server(session, args.port) as server:
        print(f'http://127.0.0.1:{server.server_port} | {scorer.identity}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
