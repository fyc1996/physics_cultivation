"""Small deterministic, playerless experiment. All times/behaviors are test inputs, not game rules."""
from dataclasses import dataclass, field
from collections import defaultdict
import json


@dataclass
class NPC:
    name: str
    place: str
    target: str = "valley"
    belief_resource: bool = True
    carrying: int = 0
    goal: int = 1
    state: str = "decide"
    arrival: int | None = None


@dataclass
class World:
    agents: dict[str, NPC]
    resource: int = 1
    time: int = 0
    events: list[dict] = field(default_factory=list)
    travel: dict[str, int] = field(default_factory=lambda: {"village": 2, "road": 1, "valley": 0})

    def log(self, actor, kind, **details):
        self.events.append({"time": self.time, "actor": actor, "kind": kind, **details})

    def tick(self):
        """Resolve same-time intentions from one world snapshot; no player or scripted story."""
        intentions = defaultdict(list)
        for name in sorted(self.agents):
            a = self.agents[name]
            if a.state == "travel":
                if a.arrival == self.time:
                    intentions["arrive"].append(name)
            elif a.state == "decide":
                if a.carrying >= a.goal:
                    intentions["done"].append(name)
                elif a.place != a.target and a.belief_resource:
                    intentions["depart"].append(name)
                elif a.place == a.target:
                    intentions["observe"].append(name)
                else:
                    intentions["wait"].append(name)

        for name in intentions["arrive"]:
            a = self.agents[name]
            a.place = a.target
            a.arrival = None
            a.state = "decide"
            self.log(name, "arrive", place=a.place)
        for name in intentions["depart"]:
            a = self.agents[name]
            distance = self.travel[a.place]
            if distance <= 0:
                raise ValueError("invalid travel origin")
            a.state = "travel"
            a.arrival = self.time + distance
            self.log(name, "depart", from_place=a.place, to=a.target, arrival=a.arrival)
        for name in intentions["done"]:
            self.agents[name].state = "done"
            self.log(name, "goal_met")
        for name in intentions["observe"]:
            a = self.agents[name]
            a.belief_resource = self.resource > 0
            self.log(name, "observe", available=a.belief_resource)
            if a.belief_resource:
                intentions["collect"].append(name)
            else:
                a.state = "blocked"
                self.log(name, "blocked", reason="observed_empty")
        # Equal-time claims for a single indivisible resource cannot both succeed.
        claims = intentions["collect"]
        if claims and self.resource > 0:
            if len(claims) > self.resource:
                for name in claims:
                    self.agents[name].state = "blocked"
                    self.log(name, "contested", reason="simultaneous_claims_unresolved")
            else:
                for name in claims:
                    self.resource -= 1
                    self.agents[name].carrying += 1
                    self.agents[name].state = "done"
                    self.log(name, "collect", remaining=self.resource)
        for name in intentions["wait"]:
            self.agents[name].state = "blocked"
            self.log(name, "blocked", reason="no_known_option")
        self.time += 1

    def run(self, ticks=8):
        for _ in range(ticks):
            self.tick()
        return self


def scenario_one():
    return World(agents={"A": NPC("A", "road")})


def scenario_two():
    return World(agents={"A": NPC("A", "village"), "B": NPC("B", "road")})


def main():
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scenario", choices=["A", "B"], default="B")
    p.add_argument("--ticks", type=int, default=8)
    args = p.parse_args()
    if args.ticks < 1:
        p.error("--ticks must be positive")
    world = (scenario_one() if args.scenario == "A" else scenario_two()).run(args.ticks)
    for event in world.events:
        print(json.dumps(event, ensure_ascii=False, sort_keys=True))
    print(json.dumps({"time": world.time, "resource": world.resource,
                      "agents": {name: {"place": a.place, "carrying": a.carrying,
                                        "belief_resource": a.belief_resource, "state": a.state}
                                 for name, a in world.agents.items()}}, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
