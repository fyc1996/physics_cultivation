"""Small shared world with authoritative settlement and actor-visible observations."""

from dataclasses import asdict, dataclass, field, replace
import json
from random import Random

from .decision import Candidate, MAX_CANDIDATES, Observation, clip

SAVE_VERSION = "personality-world-1"
SITES = ("Valley", "Market", "Archive")
METHODS = {
    "wait": {8: -.15, 13: .45, 14: -.25},
    "research": {0: .65, 1: .25, 2: .35, 4: .30},
    "cultivate": {4: .45, 8: .35, 13: -.30},
    "travel": {1: .65, 2: .35, 8: .30, 12: -.45},
    "investigate": {0: .35, 3: .70, 12: .50, 14: -.25},
    "loan": {2: .30, 7: .40, 11: .45},
    "trade": {3: .20, 7: .65},
    "cooperate": {6: .75, 9: .30, 10: .30, 11: .35},
    "accept": {5: .35, 6: .30, 9: .35, 11: .30},
    "counter": {2: .35, 3: .45, 7: .30, 10: .35},
    "decline": {7: .15, 10: -.30, 12: .45, 14: .50},
    "pressure": {7: .45, 9: -.50, 10: -.60, 14: .55},
    "return": {5: .75, 10: .3},
    "cancel": {5: .20, 10: .45},
}
VALUE_EFFECTS = {
    "wait": (.15, -.2, .6, -.15, 0, .2, 0, 0, 0, 0),
    "research": (.45, .35, 0, .85, .15, .1, .15, .7, .05, .25),
    "cultivate": (.3, -.05, -.05, .8, .4, .4, .1, .45, 0, 0),
    "travel": (.75, .8, .25, .1, .08, -.25, 0, .2, 0, 0),
    "investigate": (.45, .3, 0, .15, .05, .65, .4, .1, .05, .1),
    "loan": (.20, .2, 0, .65, 0, -.1, .4, .45, .3, .05),
    "trade": (.45, -.1, .15, .25, .45, .35, .35, .1, .05, .15),
    "cooperate": (-.25, .25, .1, .5, .05, .3, .35, .55, .9, .55),
    "accept": (-.25, .15, .05, .4, .25, .15, .55, .15, .75, .45),
    "counter": (.4, .2, 0, .4, .35, .5, .35, .05, .3, .45),
    "decline": (.65, -.2, .25, -.1, .05, .65, .25, 0, -.2, .05),
    "pressure": (.15, .05, -.05, .25, .95, -.4, -.75, -.1, -.3, -.8),
    "return": (.45, 0, 0, .1, 0, .7, .95, .1, .55, .35),
    "cancel": (.4, -.1, .1, -.15, -.1, .35, .25, 0, -.1, .15),
}
GOAL_EFFECTS = {
    "wait": (0, 0, 0, 0), "research": (.9, .15, -.2, 0),
    "cultivate": (.1, .95, -.15, 0), "travel": (.15, .05, .3, .15),
    "investigate": (.15, 0, .3, .25), "loan": (.8, .1, -.25, .35),
    "trade": (.15, .2, .85, .25), "cooperate": (.55, .25, .1, .85),
    "accept": (.3, .15, .4, .65), "counter": (.25, .15, .4, .45),
    "decline": (0, .1, .1, -.15), "pressure": (0, 0, .15, -.55),
    "return": (0, 0, .1, .65), "cancel": (0, 0, 0, -.08),
}


@dataclass
class Actor:
    personality: list
    values: list
    moral: str
    site: int
    wealth: int
    herbs: int
    lifespan: int
    research: int = 0
    cultivation: int = 0
    fellowship: int = 0
    faction: str = ""
    knowledge: dict = field(default_factory=dict)
    experience: dict = field(default_factory=dict)
    affinity: dict = field(default_factory=dict)
    cool_until: dict = field(default_factory=dict)
    discouragement: float = 0.
    agitation: float = 0.


@dataclass(frozen=True)
class Offer:
    kind: str
    proposer: int
    respondent: int
    fee: int
    deposit: int
    days: int
    round: int = 0
    expires: int = 0
    initiator: int | None = None


@dataclass(frozen=True)
class Loan:
    borrower: int
    lender: int
    deposit: int
    due: int
    needs_review: bool = True


@dataclass(frozen=True)
class Event:
    time: int
    kind: str
    actor: int
    target: int | None
    terms_kind: str = ""
    reason: str = ""


@dataclass
class World:
    actors: list
    site_signals: list
    time: int = 0
    revision: int = 0
    furnace_owner: int = 1
    offer: Offer | None = None
    loan: Loan | None = None
    events: list = field(default_factory=list)
    site_herbs: list = field(default_factory=lambda: [36, 36, 36])
    herbs_used: int = 0
    furnace_site: int = 0
    next_actor: int = 0

    @classmethod
    def create(cls, seed, count=20):
        if count < 2:
            raise ValueError("the shared world requires at least two actors")
        rng = Random(seed)
        actors = [
            Actor([rng.randrange(10, 91) for _ in range(15)],
                  [rng.randrange(5, 101) for _ in range(10)],
                  rng.choice(("absolute", "conditional", "permissive")),
                  i // 4 % len(SITES), rng.randrange(18, 37), rng.randrange(1, 6),
                  rng.randrange(130, 660))
            for i in range(count)
        ]
        return cls(actors, [rng.random() for _ in SITES])

    def money(self):
        return sum(a.wealth for a in self.actors) + (self.loan.deposit if self.loan else 0)

    def herbs_total(self):
        return sum(a.herbs for a in self.actors) + sum(self.site_herbs) + self.herbs_used

    def borrower(self):
        return self.loan.borrower if self.loan else self.furnace_owner

    def terms(self, offer):
        return offer.initiator if offer.initiator is not None else offer.proposer

    def observe(self, actor_id):
        """Only this actor's state, public location, addressed terms and known evidence."""
        actor = self.actors[actor_id]
        response = bool(self.offer and self.offer.respondent == actor_id)
        proposer = bool(self.offer and self.offer.proposer == actor_id)
        known = actor.knowledge.get(str(actor.site))
        has_furnace = actor_id == self.borrower() and actor.site == self.furnace_site
        remaining = max(0, actor.lifespan - self.time)
        progress = (clip(actor.research / 9), clip(actor.cultivation / 12),
                    clip(actor.herbs / 5), clip(actor.fellowship / 4))
        weights = tuple((1 - p) * urgency for p, urgency in
                        zip(progress, (.96, 1 + clip(1 - remaining / 240), .72, .65)))
        candidates = []

        def add(kind, target=None, terms="", fee=0, deposit=0, days=1, destination=None,
                id=None, inertia=0., switching=0., pays=True):
            relation = str(target)
            history = actor.experience.get(relation)
            empirical = sum(history) if history else 0
            reliability = (history[0] + 2) / (empirical + 4) if history else None
            social = kind in ("loan", "trade", "cooperate", "counter")
            acceptance = (.50 + .12 * (reliability - .5) if reliability is not None else .50) if social else None
            fulfillment = (.75 if reliability is None else reliability) if terms == "loan" and kind != "decline" else None
            resource = clip((fee + deposit * .15) / max(1, actor.wealth)) if pays else 0.
            time_cost = clip(days / 12)
            impact = GOAL_EFFECTS[kind]
            values = VALUE_EFFECTS[kind]
            if not pays and kind in ("accept", "counter") and terms in ("loan", "trade"):
                values = (*values[:4], clip(values[4] + fee / 16), *values[5:])
            candidates.append(Candidate(
                id or kind, kind, target, terms, fee, deposit, days, destination,
                int(destination is not None and destination != actor.site), known, reliability,
                actor.affinity.get(relation, 0.) if target is not None else 0.,
                (acceptance, fulfillment, None, resource, time_cost, .1 if kind == "pressure" else None),
                values, tuple(METHODS[kind].get(i, 0.) for i in range(15)),
                impact, resource, time_cost, .14 if kind == "travel" else 0.,
                .60 if kind == "pressure" else 0., inertia, switching, 0.,
                actor.agitation * (.5 if kind in ("decline", "pressure") else -.2)
                - actor.discouragement * (.4 if kind in ("research", "cultivate") else 0.),
            ))

        add("wait")
        if remaining > 0:
            if has_furnace and actor.herbs and (actor.research < 9 or actor.cultivation >= 12):
                add("research", inertia=.02 if actor.research % 3 else 0.)
            if actor.herbs and actor.cultivation < 12:
                add("cultivate", inertia=.02 if actor.cultivation % 2 else 0.)
            for site in range(len(SITES)):
                if site != actor.site and not (self.loan and self.loan.borrower == actor_id):
                    add("travel", destination=site, id=f"travel:{site}")
            if known is None or self.site_herbs[actor.site]:
                add("investigate")
            local = [i for i, other in enumerate(self.actors) if i != actor_id and other.site == actor.site]
            available = [i for i in local if self.time >= actor.cool_until.get(str(i), 0)]
            if self.offer is None and available:
                target = available[(actor_id + self.time // len(self.actors)) % len(available)]
                add("cooperate", target, "cooperate", days=2)
                if actor.herbs < 5 and actor.wealth >= 3:
                    add("trade", target, "trade", fee=3)
                if (self.furnace_owner in available and actor.site == self.furnace_site
                        and actor.wealth >= 10 and actor.research < 9):
                    for days, fee, deposit in ((3, 3, 5), (6, 4, 6), (9, 5, 7)):
                        if actor.wealth >= fee + deposit:
                            add("loan", self.furnace_owner, "loan", fee, deposit, days,
                                id="loan" if days == 6 else f"loan:{days}")
            if local and (actor.moral == "permissive" or
                          (actor.moral == "conditional" and known is not None and known >= .8)):
                add("pressure", local[0])
            if self.loan and self.loan.borrower == actor_id:
                add("return", self.loan.lender, inertia=.05 if self.loan.due - self.time <= 1 else 0.)
            if proposer:
                add("cancel", self.offer.respondent, self.offer.kind)

            if response:
                offer = self.offer
                actor_pays = actor_id == self.terms(offer)
                add("decline", offer.proposer, offer.kind)
                if self.can_confirm(actor_id, offer):
                    add("accept", offer.proposer, offer.kind, offer.fee, offer.deposit, offer.days,
                        pays=actor_pays,
                        switching=.05 if offer.kind == "loan" and actor_id == self.furnace_owner
                        and actor.research < 6 and offer.days > 3 else 0.)
                if offer.round < 2 and offer.kind in ("loan", "trade"):
                    shorter = max(2, offer.days - 2) if offer.kind == "loan" else offer.days
                    revised_fee = max(0, offer.fee - 1) if actor_pays else offer.fee + 1
                    add("counter", offer.proposer, offer.kind, revised_fee, offer.deposit,
                        shorter, id="counter", pays=actor_pays)
                    if offer.kind == "loan":
                        revised_deposit = max(0, offer.deposit - 2) if actor_pays else offer.deposit + 2
                        add("counter", offer.proposer, offer.kind, offer.fee, revised_deposit,
                            offer.days, id="counter:deposit", pays=actor_pays)

        history = list(actor.experience.values())
        successes = sum(h[0] for h in history)
        trials = sum(map(sum, history))
        return Observation(
            self.revision, tuple(actor.personality), tuple(actor.values), actor.moral,
            (clip(actor.wealth / 48), clip(actor.herbs / 10), progress[0], progress[1],
             clip(remaining / 660), float(has_furnace)),
            weights, progress, (actor.discouragement, actor.agitation),
            ((successes + 2) / (trials + 4), clip(trials / 12)),
            (float(bool(self.loan and self.loan.borrower == actor_id)),
             float(bool(self.loan and self.loan.lender == actor_id)),
             clip((self.loan.due - self.time) / 12) if self.loan and actor_id in
             (self.loan.borrower, self.loan.lender) else 0., float(proposer), float(response)),
            response, known is not None, tuple(candidates[:MAX_CANDIDATES]),
        )

    def can_confirm(self, actor_id, offer):
        """Confirmability checks here apply to the acting party's own resources."""
        initiator = self.terms(offer)
        if offer.kind == "loan":
            if actor_id == self.furnace_owner:
                return self.loan is None
            return self.actors[actor_id].wealth >= offer.fee + offer.deposit
        if offer.kind == "trade":
            actor = self.actors[actor_id]
            return actor.wealth >= offer.fee if actor_id == initiator else actor.herbs > 0
        return True

    def emit(self, kind, actor, target=None, terms="", reason=""):
        event = Event(self.time, kind, actor, target, terms, reason)
        self.events.append(event)
        return event

    def observe_result(self, actor, other, fulfilled):
        record = self.actors[actor].experience.setdefault(str(other), [0, 0])
        record[int(not fulfilled)] += 1

    def return_loan(self, reason):
        loan = self.loan
        self.actors[loan.borrower].wealth += loan.deposit
        self.loan = None
        self.observe_result(loan.lender, loan.borrower, True)
        return self.emit("returned", loan.borrower, loan.lender, "loan", reason)

    def resolve_offer(self, actor_id, offer):
        initiator = self.terms(offer)
        other = offer.respondent if offer.proposer == initiator else offer.proposer
        first, second = self.actors[initiator], self.actors[other]
        self.offer = None
        if (first.site != second.site or min(first.lifespan, second.lifespan) <= self.time
                or (offer.kind == "loan" and first.site != self.furnace_site)
                or not all(self.can_confirm(i, offer) for i in (initiator, other))):
            return self.emit("failed", actor_id, offer.proposer, offer.kind, "conditions_changed")
        if offer.kind == "loan":
            first.wealth -= offer.fee + offer.deposit
            second.wealth += offer.fee
            self.loan = Loan(initiator, other, offer.deposit, self.time + offer.days)
        elif offer.kind == "trade":
            first.wealth -= offer.fee
            second.wealth += offer.fee
            first.herbs += 1
            second.herbs -= 1
        else:
            first.fellowship += 1
            second.fellowship += 1
            first.research += 1
            second.research += 1

        for recipient, partner in ((initiator, other), (other, initiator)):
            self.actors[recipient].cool_until[str(partner)] = self.time + 6
            if offer.kind != "loan":
                self.observe_result(recipient, partner, True)
        return self.emit("accepted", actor_id, offer.proposer, offer.kind)

    def commit(self, actor_id, revision, candidate_id):
        if revision != self.revision:
            raise ValueError("observation is stale")
        candidate = next((c for c in self.observe(actor_id).candidates if c.id == candidate_id), None)
        if candidate is None:
            raise ValueError("candidate is not currently available")
        actor = self.actors[actor_id]
        kind = candidate.kind
        offer = self.offer
        if kind in ("loan", "trade", "cooperate"):
            self.offer = Offer(kind, actor_id, candidate.target, candidate.fee, candidate.deposit,
                               candidate.days, expires=self.time + 5)
            event = self.emit("proposed", actor_id, candidate.target, kind)
        elif kind == "counter":
            self.offer = Offer(offer.kind, actor_id, offer.proposer, candidate.fee, candidate.deposit,
                               candidate.days, offer.round + 1, self.time + 5, self.terms(offer))
            event = self.emit("counter", actor_id, offer.proposer, offer.kind)
        elif kind == "accept":
            event = self.resolve_offer(actor_id, offer)
        elif kind in ("decline", "cancel"):
            partner = offer.proposer if kind == "decline" else offer.respondent
            self.actors[partner].cool_until[str(actor_id)] = self.time + 8
            actor.cool_until[str(partner)] = self.time + 8
            if kind == "decline":
                self.actors[partner].discouragement = .35
            self.offer = None
            event = self.emit(kind, actor_id, partner, offer.kind)
        elif kind == "return":
            event = self.return_loan("early")
        else:
            if kind in ("research", "cultivate"):
                actor.herbs -= 1
                self.herbs_used += 1
                if kind == "research":
                    actor.research += 3
                else:
                    actor.cultivation += 2
            elif kind == "travel":
                actor.site = candidate.destination
            elif kind == "investigate":
                actor.knowledge[str(actor.site)] = self.site_signals[actor.site]
                if self.site_herbs[actor.site]:
                    actor.herbs += 1
                    self.site_herbs[actor.site] -= 1
            elif kind == "pressure":
                other = self.actors[candidate.target]
                other.affinity[str(actor_id)] = clip(other.affinity.get(str(actor_id), 0.) - .25, -1., 1.)
                other.agitation = .55
            event = self.emit(kind, actor_id, candidate.target)
        self.revision += 1
        self.time += 1
        actor.discouragement *= .88
        actor.agitation *= .88
        if self.offer and self.time >= self.offer.expires:
            expired = self.offer
            self.offer = None
            self.emit("expired", expired.proposer, expired.respondent, expired.kind)
        if self.loan and self.time >= self.loan.due:
            self.return_loan("scheduled")
        return event

    def step(self, decide):
        review_loan = self.offer is None and self.loan and self.loan.needs_review
        if self.offer:
            actor = self.offer.respondent
        elif review_loan:
            actor = self.loan.borrower
        else:
            actor = self.next_actor
        observation = self.observe(actor)
        ranking = decide(observation)
        chosen = ranking[0].id if ranking else "wait"
        advance_schedule = self.offer is None and not review_loan
        event = self.commit(actor, observation.revision, chosen)
        if review_loan and self.loan:
            self.loan = replace(self.loan, needs_review=False)
        if advance_schedule:
            self.next_actor = (self.next_actor + 1) % len(self.actors)
        return event, observation, ranking

    def dumps(self):
        return json.dumps({"schema": SAVE_VERSION, **asdict(self)}, sort_keys=True)

    @classmethod
    def loads(cls, payload):
        data = json.loads(payload)
        if data.pop("schema") != SAVE_VERSION:
            raise ValueError("incompatible world save")
        data["actors"] = [Actor(**item) for item in data["actors"]]
        data["events"] = [Event(**item) for item in data["events"]]
        if data["offer"]:
            data["offer"] = Offer(**data["offer"])
        if data["loan"]:
            data["loan"] = Loan(**data["loan"])
        return cls(**data)
