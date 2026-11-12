"""Grouped decision sets, a bounded personal route teacher and execution labels."""

from dataclasses import replace
from random import Random

from .decision import encode, rank, clip
from .world import Offer, World

DATA_VERSION = "personality-decisions-1"
TEACHER_VERSION = "personal-route-1"
FAMILIES = ("loan_terms", "market_supply", "shared_research", "evidence",
            "duty_and_lifespan", "autonomous_route")
PROPOSALS = frozenset(("loan", "trade", "cooperate", "counter"))


def sample_groups(groups):
    if groups < 10:
        raise ValueError("at least 10 world groups are needed")
    ids = list(range(groups))
    Random(20261204).shuffle(ids)
    holdout = groups // 10
    return {"train": ids[2 * holdout:], "validation": ids[:holdout],
            "test": ids[holdout:2 * holdout]}


def scenario(group, variant):
    rng = Random(group * 1009 + variant * 233 + 52)
    world = World.create(10_000 + group * 997 + variant, 4)
    actor_id = rng.choice((0, 1))
    peer = 1 - actor_id
    actor = world.actors[actor_id]
    actor.wealth = rng.randrange(5, 42)
    actor.herbs = rng.randrange(5)
    actor.research = rng.randrange(9)
    actor.cultivation = rng.randrange(11)
    family = FAMILIES[variant % len(FAMILIES)]
    alternate = (variant // len(FAMILIES)) % 2
    favor = rng.randrange(3)
    if favor == 1:
        actor.values[rng.randrange(10)] = 100
    elif favor == 2:
        actor.values = [rng.randrange(45, 65) for _ in actor.values]
    if variant % 4 == 1:
        actor.experience[str(peer)] = [rng.randrange(8), rng.randrange(4)]
        actor.affinity[str(peer)] = rng.uniform(-.45, .55)
    if family == "loan_terms":
        actor_id = 1
        world.offer = Offer("loan", 0, 1, rng.randrange(2, 9), rng.randrange(3, 12),
                            rng.randrange(3, 10), expires=5)
    elif family == "market_supply":
        if alternate:
            world.offer = Offer("trade", peer, actor_id, rng.randrange(1, 7), 0, 1, expires=5)
    elif family == "shared_research":
        if alternate:
            world.offer = Offer("cooperate", peer, actor_id, 0, 0, 2, expires=5)
    elif family == "evidence":
        if alternate:
            actor.knowledge[str(actor.site)] = rng.uniform(.25, .99)
    elif family == "duty_and_lifespan":
        actor.lifespan = rng.randrange(3, 80)
    if group >= 10_000:
        # Held-out combination: archive furnace, higher fees and polarized profiles.
        world.furnace_site = 2
        for participant in world.actors:
            participant.site = 2
        profile = world.actors[actor_id]
        profile.values = [rng.choice((0, 10, 90, 100)) for _ in profile.values]
        if world.offer and world.offer.kind == "loan":
            world.offer = replace(world.offer, fee=world.offer.fee + 4,
                                  deposit=world.offer.deposit + 3, days=world.offer.days + 2)
    return world, actor_id, family


def route_teacher(obs, anchor):
    """One bounded downstream opportunity per route, using only this observation."""
    scores = {item.id: item.score for item in rank(obs)}
    if anchor:
        return scores
    research, cultivation, supply, fellowship = obs.goal_weights
    for c in obs.candidates:
        extra = 0.
        if c.kind == "accept" and c.terms_kind == "loan":
            if obs.resources[-1]:
                # The owner may lose multiple research windows during this loan.
                extra = -.11 * research * min(c.days / 6, 1.5)
            elif obs.resources[1] > 0:
                extra = .13 * research * min(c.days / 3, 1.)
        elif c.kind == "counter" and c.terms_kind == "loan" and obs.resources[-1]:
            extra = .09 * research * clip(1 - c.days / 12)
        elif c.kind == "investigate":
            extra = .07 * supply + (.045 if c.evidence is None else 0.)
        elif c.kind == "trade" and obs.resources[1] < .2:
            extra = .09 * max(research, cultivation) * (c.prior[0] or .5)
        elif c.kind == "cooperate" or (c.kind == "accept" and c.terms_kind == "cooperate"):
            extra = .085 * fellowship
        elif c.kind == "research":
            extra = .065 * research
        if c.kind == "pressure" and c.evidence is not None:
            extra -= .07 * (1 - c.evidence)
        scores[c.id] += extra
    return scores


def trial(world, actor_id, candidate, seed):
    """Fork and execute one branch. Missing or censored outcomes have no label."""
    fork = World.loads(world.dumps())
    initial = fork.actors[actor_id]
    initial_progress = initial.research + initial.cultivation + initial.fellowship
    initial_wealth, initial_time = initial.wealth, fork.time
    event = fork.commit(actor_id, fork.revision, candidate.id)
    accepted = None
    fulfilled = None
    if candidate.kind in PROPOSALS:
        rng = Random(seed)
        for _ in range(3):
            if not fork.offer:
                break
            respondent = fork.offer.respondent
            observation = fork.observe(respondent)
            viable = {c.id for c in observation.candidates}
            responses = [item for item in rank(observation) if item.id in
                         {"accept", "decline", "counter", "counter:deposit"}]
            if not responses:
                chosen = "wait"
            elif "accept" not in viable and "decline" in viable:
                chosen = "decline"
            else:
                chosen = max(responses, key=lambda item: item.score + rng.uniform(-.09, .09)).id
            event = fork.commit(respondent, fork.revision, chosen)
        if event.kind in ("accepted", "decline", "failed", "cancel"):
            accepted = float(event.kind == "accepted") if event.kind != "failed" else None
    if event.kind == "accepted" and event.terms_kind == "loan" and fork.loan:
        borrower, lender = fork.loan.borrower, fork.loan.lender
        while fork.loan:
            fork.step(rank)
        fulfilled = float(any(returned.kind == "returned" and returned.actor == borrower
                              and returned.target == lender and returned.time >= event.time
                              for returned in fork.events))
    settled = candidate.kind not in PROPOSALS or event.kind in ("accepted", "decline", "failed", "cancel")
    progress = initial.research + initial.cultivation + initial.fellowship - initial_progress
    loss = max(0, initial_wealth - initial.wealth)
    return (accepted, fulfilled, clip(progress / 4, -1., 1.) if settled else None,
            clip(loss / max(1, initial_wealth)) if settled else None,
            clip((fork.time - initial_time) / 12) if settled else None, None)


def make_row(world, actor_id, group, variant, family, cf, run_trials=True):
    obs = world.observe(actor_id)
    candidates = list(obs.candidates)
    Random(group * 37 + variant).shuffle(candidates)
    obs = replace(obs, candidates=tuple(candidates))
    anchor = variant % 5 == 0
    scores = route_teacher(obs, anchor)
    base = {item.id: item.score for item in rank(obs)}
    state, features = encode(obs)
    traits = obs.personality + obs.values
    sample_id = f"{group}:{variant}"
    if cf:
        sample_id += f":{traits[int(cf.rsplit(':', 1)[1])]}"
    return {
        "schema": DATA_VERSION, "world_group": group, "episode": f"{group}:{variant}",
        "sample": sample_id,
        "family": family, "source": "utility_anchor" if anchor else TEACHER_VERSION,
        "active": not obs.response, "cf": cf, "raw_traits": traits,
        "candidate_ids": [c.id for c in candidates], "actions": [c.kind for c in candidates],
        "terms": [{"fee": c.fee, "deposit": c.deposit, "days": c.days, "destination": c.destination}
                  for c in candidates],
        "_observation": obs, "state": state, "features": features, "base": [base[c.id] for c in candidates],
        "teacher": [scores[c.id] for c in candidates],
        "outcomes": [trial(world, actor_id, c, group * 10007 + variant) for c in candidates] if run_trials else [],
    }


def corpus(groups, size, run_trials=True):
    for group in groups:
        for variant in range(size):
            world, actor, family = scenario(group, variant)
            index = (group * 7 + variant) % 25
            if variant < size // 4:
                profile = world.actors[actor]
                traits, slot = (profile.personality, index) if index < 15 else (profile.values, index - 15)
                for level in (20, 80):
                    traits[slot] = level
                    yield make_row(world, actor, group, variant, family, f"{group}:{variant}:{index}", run_trials)
            elif variant < size - size // 4:
                yield make_row(world, actor, group, variant, family, None, run_trials)

