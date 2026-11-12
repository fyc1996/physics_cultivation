"""Train and evaluate a source-bound v6.4 proposal checkpoint."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import random

import torch
from torch.nn import functional as F

from prototype.npc_policy.policy_v64 import candidates
from prototype.npc_policy.decoder_v64 import ParameterDecoder, build_sources, command_tensors
from prototype.npc_policy.policy_v55 import goal_features
from prototype.npc_policy.policy_v56 import action_row
from prototype.npc_policy.social_choice_v64 import relationship_input
from prototype.shared_world import cultivation_runtime_v64 as v64
from prototype.shared_world.tools import evaluate_interactions_v63 as cases
from prototype.shared_world.commission_v64 import VERBS


def sample(scorer, seeds):
    groups = []
    for seed in seeds:
        for name, (_, variant) in cases.CASES.items():
            world = cases.v62.fixture(v64.SocialWorld, 4, seed, variant)
            setup = cases.prepare(world, name)
            if name == 'evidence-loan':
                refs = setup['references']
                cases.Commands(world, 'verified').submit(cases.B, 'social_verify',
                                                          claim=refs['claim']['id'], proof=refs['disclosure']['id'])
            runtime = v64.MindRuntime(world, scorer, player=None)
            for actor in (cases.A, cases.B):
                view = world.observe(actor)
                context = runtime._context(view)
                mind, brain = runtime.minds[actor], runtime.brains[actor]
                mind.observe(context)
                rows, latent, _, _, _ = candidates(context, mind, brain, scorer)
                material = []
                for row in rows:
                    verb = row['action']['verb']
                    if verb == 'wait':
                        continue
                    branch = v64.SocialWorld(deepcopy(world.state), world.native)
                    receipt = branch.command('training.branch', actor, verb, **row['action']['terms'])
                    accepted = float(receipt['accepted'])
                    reason = row.get('reason')
                    preference = None
                    if row['family'] == 'evidence' and reason in ('snapshot_conflict', 'loan_evidence_unresolved'):
                        preference = accepted if verb == 'inquire' else 0.
                    if row['family'] == 'teaching' and name.startswith('accepted-'):
                        if verb in ('travel', 'society_work', 'society_exit'):
                            preference = accepted if verb != 'society_exit' else 0.
                    material.append(dict(action=row['action'], inputs=row['inputs'], accepted=accepted,
                                         preference=preference, receipt=receipt))
                if material:
                    groups.append(dict(seed=seed, case=name, actor=actor, world=setup['world_sha256'],
                                       context=latent.tolist(), options=material))
    return groups


def tensors(groups):
    options = [(group['context'], row) for group in groups for row in group['options']]
    if any(len(row['inputs']) != 160 for _, row in options):
        raise ValueError('dataset lacks v64 per-object memory inputs; recollect from native snapshots')
    return (torch.tensor([c for c, _ in options]), torch.tensor([r['inputs'] for _, r in options]),
            torch.tensor([r['accepted'] for _, r in options]),
            torch.tensor([r['preference'] if r['preference'] is not None else -1 for _, r in options]))


def commission_samples(scorer, seeds):
    groups = []
    buyer, seller = cases.B, cases.A
    for seed in seeds:
        for phase in ('offer', 'reply', 'delivery', 'claim', 'remedy', 'remedy-response'):
            world = cases.v62.fixture(v64.SocialWorld, 4, seed, 'herb_valley')
            commands = cases.Commands(world, f'commission.training.{phase}')
            commands.submit(seller, 'inform', to=buyer, topic='inventory')
            version = 1
            if phase != 'offer':
                lot = next(l for l in world.observe(seller)['inventory'] if l['quantity'] >= 2)
                order = commands.submit(buyer, 'commission_offer', to=seller, item=lot['item'],
                                        quantity=2, unit_price=2, seconds=900)
                if phase != 'reply':
                    commands.submit(seller, 'commission_reply', order=order, version=version, decision='accept')
                if phase in ('claim', 'remedy', 'remedy-response'):
                    commands.submit(seller, 'commission_deliver', order=order, version=version,
                                    lot=lot['id'], quantity=1)
                    world.advance(900)
                if phase in ('remedy', 'remedy-response'):
                    commands.submit(buyer, 'commission_claim', order=order, version=2)
                if phase == 'remedy-response':
                    commands.submit(buyer, 'commission_remedy', order=order, version=3,
                                    decision='extend', seconds=1800)
            actor = buyer if phase in ('offer', 'claim', 'remedy') else seller
            runtime = v64.MindRuntime(world, scorer)
            context = runtime._context(world.observe(actor))
            mind = runtime.minds[actor]
            mind.observe(context)
            rows, latent, _, _, _ = candidates(context, mind, runtime.brains[actor], scorer)
            options = []
            for row in rows:
                action = row['action']
                if action['verb'] not in VERBS:
                    continue
                branch = v64.SocialWorld(deepcopy(world.state), world.native)
                receipt = branch.command('commission-training-branch', actor, action['verb'], **action['terms'])
                accepted = float(receipt['accepted'])
                decision = action['terms'].get('decision', 'accept')
                preference = accepted if decision in ('accept', 'extend') else 0.
                options.append(dict(action=action, inputs=row['inputs'], accepted=accepted,
                                    preference=preference, receipt=receipt))
            if options:
                groups.append(dict(seed=seed, case=f'commission-{phase}', actor=actor,
                                   world=cases.digest(world.state), context=latent.tolist(), options=options))
    return groups


def loss(model, batch):
    context, inputs, receipts, preference = batch
    scores = model(context, inputs)
    selected = preference >= 0
    receipt = F.binary_cross_entropy_with_logits(scores[:, 1], receipts)
    ranking = (F.binary_cross_entropy_with_logits(scores[selected, 0], preference[selected])
               + F.binary_cross_entropy_with_logits(scores[selected, 2], preference[selected]))
    return receipt + ranking


def save(scorer, path, step):
    path.mkdir()
    filename = path / 'weights.pt'
    torch.save(scorer.proposal_model.state_dict(), filename)
    identity = dict(parent=scorer.parent_v63, driver=v64.binding()['sha256'], architecture=v64.ARCHITECTURE)
    (path / 'manifest.json').write_text(json.dumps(dict(identity=identity, updates=step, input_width=160,
         sha256=sha256(filename.read_bytes()).hexdigest()), indent=2), encoding='utf-8')


def train_decoder(scorer, roots, checkpoint):
    samples = []
    for seed in roots:
        for name in ('known-teacher', 'commission'):
            world = cases.v62.fixture(v64.SocialWorld, 4, seed, 'herb_valley')
            if name == 'commission':
                from prototype.shared_world.tools.evaluate_interactions_v64 import prepare_commission
                prepare_commission(world, 'known-stock')
                actor, verb = cases.B, 'commission_offer'
            else:
                cases.prepare(world, name)
                actor, verb = cases.A, 'society_propose'
            runtime = v64.MindRuntime(world, scorer)
            context = runtime._context(world.observe(actor))
            mind = runtime.minds[actor]
            mind.observe(context)
            view = context['observation']
            sources = [s for s in build_sources(view, mind) if s.verb == verb]
            goals = mind.state['personal_goals']
            latent, _, _ = scorer.context(view, mind, runtime.brains[actor], goals)
            for source in sources:
                action = deepcopy(source.action)
                branch = v64.SocialWorld(deepcopy(world.state), world.native)
                if not branch.command('decoder.training', actor, verb, **action['terms'])['accepted']:
                    continue
                observed = command_tensors([action], sources)
                goal = next((g for g in goals if g['objective'] == source.objective), goals[0])
                features = torch.as_tensor(goal_features(context, mind, [goal])).reshape(-1)
                samples.append((latent.detach(), F.pad(features, (0, 64)), sources, observed))
                break
    if not samples:
        raise ValueError('no accepted decoder commands')
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(64002)
        decoder = ParameterDecoder()
    optimizer = torch.optim.AdamW(decoder.parameters(), lr=.002)
    initial = sum(decoder.loss(*row).item() for row in samples)/len(samples)
    for step in range(96):
        optimizer.zero_grad()
        decoder.loss(*samples[step % len(samples)]).backward()
        torch.nn.utils.clip_grad_norm_(decoder.parameters(), 1.)
        optimizer.step()
    final = sum(decoder.loss(*row).item() for row in samples)/len(samples)
    path = checkpoint.with_name('decoder.pt')
    torch.save(decoder.state_dict(), path)
    metadata = json.loads(checkpoint.read_text(encoding='utf-8'))
    metadata['decoder_sha256'] = sha256(path.read_bytes()).hexdigest()
    checkpoint.write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    return dict(samples=len(samples), updates=96, initial_train_loss=initial, final_train_loss=final)


def social_samples(scorer, roots):
    from prototype.shared_world.cultivation_world_v57 import SCROLL
    samples = []
    for seed in roots:
        for phase in ('relationship', 'relationship-trusted', 'relationship-new', 'friendship',
                      'reserve', 'study', 'queue', 'return', 'return-fields'):
            world = cases.v62.fixture(v64.SocialWorld, 4, seed, 'market')
            commands = cases.Commands(world, f'social.training.{phase}')
            actor, peer = cases.A, cases.B
            if phase in ('relationship', 'relationship-trusted', 'relationship-new'):
                if phase == 'relationship-trusted':
                    support = commands.submit(actor, 'relationship_support', to=peer, seconds=900)
                    commands.submit(peer, 'relationship_reply', request=support, version=1, decision='accept')
                commands.submit(peer, 'relationship_invite', to=actor, kind='friendship', seconds=900)
            elif phase == 'friendship':
                request = commands.submit(actor, 'relationship_support', to=peer, seconds=900)
                commands.submit(peer, 'relationship_reply', request=request, version=1, decision='accept')
            elif phase == 'study':
                commands.submit(actor, 'facility_reserve', facility=SCROLL, seconds=1200)
            elif phase == 'queue':
                commands.move(peer, 'guild')
                commands.submit(peer, 'facility_reserve', facility=SCROLL, seconds=900)
            elif phase in ('return', 'return-fields'):
                commands.move(peer, 'guild')
                commands.submit(peer, 'facility_reserve', facility=SCROLL, seconds=1800)
                slot = commands.submit(actor, 'facility_enqueue', facility=SCROLL, seconds=1200)
                commands.move(actor, 'valley')
                if phase == 'return-fields':
                    commands.move(actor, 'fields')
                start = next(r['start'] for r in world.observe(actor)['facility_reservations'] if r['id'] == slot)
                world.advance(start-(600 if phase == 'return-fields' else 300)-world.state['now'])
            cautions = (10, 90) if phase == 'relationship' else (55,) if phase.startswith('relationship-') else (None,)
            for caution in cautions:
                state = deepcopy(world.state)
                runtime = v64.MindRuntime(v64.SocialWorld(state, world.native), scorer)
                base = runtime.world
                context = runtime._context(base.observe(actor))
                mind = runtime.minds[actor]
                if caution is not None:
                    mind.state['traits']['caution'] = caution
                mind.observe(context)
                if phase == 'queue':
                    action = dict(verb='facility_reserve', terms=dict(facility=SCROLL, seconds=1200))
                    failed = base.command('training.contention', actor, **action['terms'], verb=action['verb'])
                    if failed['accepted']:
                        raise ValueError('queue training requires real contention')
                    goal = next((g for g in mind.state['personal_goals'] if g['objective'] == 'learning.skill'),
                                mind.state['personal_goals'][0])
                    mind.record(context, action_row(goal, action, 'facility_reserve', SCROLL), failed)
                rows, latent, _, _, _ = candidates(context, mind, runtime.brains[actor], scorer)
                options = []
                family = 'relationship' if phase.startswith('relationship') or phase == 'friendship' else 'facility'
                for row in rows:
                    action = row['action']
                    if row['family'] != family:
                        continue
                    verb, terms = action['verb'], action['terms']
                    wanted = ('relationship_reply' if phase.startswith('relationship') else
                              {'friendship': 'relationship_invite', 'reserve': 'facility_reserve',
                               'study': 'cultivation_study', 'queue': 'facility_enqueue',
                               'return': 'travel', 'return-fields': 'travel'}[phase])
                    if verb != wanted:
                        continue
                    branch = v64.SocialWorld(deepcopy(base.state), base.native)
                    receipt = branch.command('preference.branch', actor, verb, **terms)
                    accepted = float(receipt['accepted'])
                    prefers_acceptance = caution is None or caution < 50 or phase == 'relationship-trusted'
                    desired = caution is None or terms.get('decision') == ('accept' if prefers_acceptance else 'decline')
                    options.append(dict(action=action, inputs=row['inputs'], accepted=accepted,
                                        preference=accepted*float(desired), receipt=receipt,
                                        relationship=relationship_input(context['observation'], mind, row)))
                if options:
                    samples.append(dict(seed=seed, case=f'social-{phase}', actor=actor, caution=caution,
                                        world=cases.digest(world.state), context=latent.tolist(), options=options))
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--dataset-run', type=Path, help='reuse the unchanged features from a previous collection')
    parser.add_argument('--commissions', action='store_true', help='append native commission branch outcomes')
    parser.add_argument('--updates', type=int, default=144)
    parser.add_argument('--decoder', action='store_true')
    parser.add_argument('--social', action='store_true', help='append controlled relationship and facility samples')
    args = parser.parse_args()
    if args.updates < 144:
        parser.error('updates must be at least 144 to retain both baseline checkpoints')
    torch.set_num_threads(1)
    scorer = v64.load(cases.MODEL)
    args.output.mkdir(parents=True)
    splits = dict(train=range(64010, 64016), dev=range(64110, 64112), holdout=range(64210, 64212))
    data = {}
    relationship_training = []
    roots_by_split = {}
    for split, seeds in splits.items():
        groups = (json.loads((args.dataset_run / f'{split}.json').read_text(encoding='utf-8'))
                  if args.dataset_run else sample(scorer, seeds))
        if {group['seed'] for group in groups} != set(seeds):
            raise ValueError(f'{split} has unexpected world roots')
        roots_by_split[split] = set(seeds)
        if args.commissions:
            groups += commission_samples(scorer, seeds)
        if args.social:
            groups += social_samples(scorer, seeds)
        if split == 'train':
            relationship_training = [row for group in groups for row in group['options']
                                     if row.get('relationship') is not None and row['accepted']
                                     and row['action']['terms']['decision'] == 'accept']
        (args.output / f'{split}.json').write_text(json.dumps(groups), encoding='utf-8')
        data[split] = tensors(groups)
        print(split, len(data[split][0]), flush=True)
    if any(roots_by_split[a] & roots_by_split[b] for a, b in
           (('train', 'dev'), ('train', 'holdout'), ('dev', 'holdout'))):
        raise ValueError('world roots overlap across data splits')
    provenance = dict(driver=v64.binding(), input_width=160,
                      inherited_model=scorer.parent_v63,
                      inherited_checkpoint=str(cases.WEIGHTS), files={})
    for name in splits:
        path = args.output / f'{name}.json'
        provenance['files'][name] = dict(sha256=sha256(path.read_bytes()).hexdigest(),
                                        roots=sorted(roots_by_split[name]))
    (args.output / 'data.manifest.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8')
    model = scorer.proposal_model.train()
    if relationship_training:
        features = torch.tensor([r['relationship'] for r in relationship_training])
        desired = torch.tensor([r['preference'] for r in relationship_training])
        optimizer = torch.optim.AdamW(model.relationship.parameters(), lr=.05)
        for _ in range(160):
            optimizer.zero_grad()
            F.binary_cross_entropy_with_logits(model.relationship(features).squeeze(-1), desired).backward()
            optimizer.step()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001)
    rng = random.Random(64001)
    train = data['train']
    labeled = [i for i, val in enumerate(train[-1]) if val >= 0]
    initial = {name: loss(model, batch).item() for name, batch in data.items()}
    metrics = {}
    for step in range(1, args.updates+1):
        index = rng.choices(range(len(train[0])), k=40) + rng.choices(labeled, k=24)
        optimizer.zero_grad()
        loss(model, [t[index] for t in train]).backward()
        optimizer.step()
        if step in (48, 144, args.updates):
            save(scorer, args.output / str(step), step)
            metrics[step] = loss(model, data['dev']).item()
            print(step, metrics[step], flush=True)
    chosen = min(metrics, key=metrics.get)
    checkpoint = args.output / str(chosen) / 'manifest.json'
    decoder = train_decoder(scorer, splits['train'], checkpoint) if args.decoder else None
    restored = v64.load(cases.MODEL, checkpoint)
    report = dict(initial=initial, dev=metrics, chosen=chosen, holdout=loss(restored.proposal_model, data['holdout']).item(),
                  rows={name: len(batch[0]) for name, batch in data.items()}, model=restored.identity,
                  decoder=decoder, relationship_pairs=len(relationship_training))
    (args.output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(report, flush=True)


if __name__ == '__main__':
    main()
