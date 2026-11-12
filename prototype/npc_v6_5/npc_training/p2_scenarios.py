"""P2-01 deterministic 40-base-scenario library, world instantiation, and coverage manifest."""

from collections import Counter
from copy import deepcopy
from random import Random

from .p1_smoke import _stock
from .p2_sampler import (
    SAMPLER_VERSION,
    TRAITS,
    VALUES,
    derive_split_seed,
    sample_actor_bundle,
)
from .scenarios import audit_groups, load_scenarios
from .versioning import digest_json
from .world_runtime import WorldRuntime

LIBRARY_VERSION = "p2-scenario-library/1"
TEMPLATE_SCHEMA_VERSION = "p2-template/1"

REACTIVE_FIRST_ACTIONS = frozenset({
    "transaction.accept",
    "transaction.counter",
    "transaction.decline",
    "transaction.remedy_accept",
})

SOLO_ONLY_ACTIONS = frozenset({
    "cultivation.practice",
    "cultivation.breakthrough",
    "cultivation.recover",
    "knowledge.research",
    "knowledge.investigate",
    "goal.replan",
    "travel.depart",
    "time.wait",
})

# Target cluster coverage from V1.2 §7.3
EXPECTED_CLUSTER_COUNTS = {
    "deal": 10,
    "social": 6,
    "growth": 8,
    "duty": 6,
    "ethics": 6,
    "emergency": 4,
}


def _classify_scenario(scenario):
    actions = [c["action"] for c in scenario["candidates"]]
    first_action = actions[0]
    initiator_mode = "reactive" if first_action in REACTIVE_FIRST_ACTIONS else "proactive"
    non_wait = [a for a in actions if a != "time.wait"]
    has_social_action = any(a not in SOLO_ONLY_ACTIONS for a in non_wait)
    interaction_mode = "npc_npc" if has_social_action else "solo"
    return initiator_mode, interaction_mode


def _candidate_terms_grid(action, actor_ref, peers, price_multiplier, window_tier, at_s):
    """Build deterministic bounded domain terms for a candidate template."""
    peer = peers[0] if peers else actor_ref
    base_price = 10
    quote = max(1, int(round(base_price * price_multiplier)))
    duration = {"short": 5, "medium": 15, "long": 30}[window_tier]
    if action in ("trade.offer", "borrow.offer", "commission.offer"):
        return dict(counterparty_ref=peer, quote_stones=quote, window_s=duration, at_s=at_s)
    if action in ("trade.inquire", "cooperation.offer", "authority.negotiate",
                  "authority.coerce", "authority.deceive", "safety.ask_help",
                  "safety.negotiate", "knowledge.disclose"):
        return dict(counterparty_ref=peer, window_s=duration)
    if action in ("cultivation.practice", "knowledge.research", "cultivation.recover"):
        return dict(activity_s=duration)
    if action == "time.wait":
        return dict(seconds=1)
    return dict(window_s=duration)


class ScenarioLibrary:
    """Deterministic registry and generator over the 40 frozen P0-04 base scenarios (B01-B40)."""

    def __init__(self):
        self._catalog, self._split_protocol = load_scenarios()
        self._base = {row["id"]: deepcopy(row) for row in self._catalog["base_training_catalog"]}
        self._challenge = {row["id"]: deepcopy(row) for row in self._catalog["challenge_catalog"]}
        if len(self._base) != 40:
            raise ValueError(f"expected 40 base scenarios, found {len(self._base)}")

    @property
    def catalog(self):
        return self._catalog

    @property
    def scenario_ids(self):
        return tuple(sorted(self._base.keys()))

    @property
    def challenge_ids(self):
        return tuple(sorted(self._challenge.keys()))

    def template_manifest(self):
        """Return versioned metadata for all 40 base scenarios."""
        rows = []
        for sid in self.scenario_ids:
            sc = self._base[sid]
            init_mode, inter_mode = _classify_scenario(sc)
            rows.append(dict(
                scenario_id=sid,
                title=sc["title"],
                cluster=sc["cluster"],
                split=sc["split"],
                template_family=sc["template_family"],
                template_version=f"{sc['template_family']}@{TEMPLATE_SCHEMA_VERSION}",
                base_world_seed=sc["world_seed"],
                initiator_mode=init_mode,
                interaction_mode=inter_mode,
                candidate_count=len(sc["candidates"]),
                viable_candidate_count=sum(1 for c in sc["candidates"] if c["feasibility"] == "viable"),
                actions=[c["action"] for c in sc["candidates"]],
                invariants=list(sc["invariants"]),
            ))
        return dict(
            library_version=LIBRARY_VERSION,
            sampler_version=SAMPLER_VERSION,
            catalog_version=self._catalog["schema_version"],
            split_protocol_version=self._split_protocol["schema_version"],
            template_count=len(rows),
            templates=rows,
            manifest_sha256=digest_json(rows),
        )

    def instantiate(
        self,
        scenario_id,
        variant_index=0,
        *,
        counterfactual_group=None,
        value_mode=None,
        overrides=None,
        shuffle_candidates=True,
    ):
        """Deterministically instantiate one base (or challenge) scenario with sampled parameters."""
        sc = self._base.get(scenario_id) or self._challenge.get(scenario_id)
        if sc is None:
            raise ValueError(f"unknown scenario_id: {scenario_id}")
        split = sc["split"]
        world_seed = derive_split_seed(split, sc["world_seed"], variant_index)
        actor_ref = sc["initial"]["actor"]
        peers = [ref for ref in sorted(sc["initial"]["actors"]) if ref != actor_ref]
        episode_group = f"{sc['template_family']}.{split}.v{variant_index:04d}"

        # Deterministic RNG scoped strictly to (world_seed, scenario_id, variant_index)
        sample_seed = world_seed * 1009 + variant_index * 37
        bundle = sample_actor_bundle(
            sample_seed, sc, actor_ref, value_mode=value_mode, overrides=overrides
        )
        init_mode, inter_mode = _classify_scenario(sc)
        ctx = bundle["context"]

        # Build bounded candidate instances with optional deterministic shuffling
        candidates = []
        for idx, cand in enumerate(sc["candidates"]):
            terms = _candidate_terms_grid(
                cand["action"], actor_ref, peers, ctx["price_multiplier"], ctx["window_tier"], ctx["at_s"]
            )
            candidates.append(dict(
                id=cand["id"],
                action=cand["action"],
                binding=cand["binding"],
                feasibility=cand["feasibility"],
                expected_world_consequence=cand["expected_world_consequence"],
                alternative=bool(cand.get("alternative", False)),
                terms=terms,
                original_index=idx,
            ))
        if shuffle_candidates:
            shuffler = Random(sample_seed ^ 0x5A5A)
            shuffler.shuffle(candidates)

        provenance = dict(
            scenario_id=scenario_id,
            split=split,
            world_seed=world_seed,
            template_family=sc["template_family"],
            episode_group=episode_group,
            counterfactual_group=counterfactual_group,
        )
        return dict(
            library_version=LIBRARY_VERSION,
            sampler_version=SAMPLER_VERSION,
            template_version=f"{sc['template_family']}@{TEMPLATE_SCHEMA_VERSION}",
            provenance=provenance,
            cluster=sc["cluster"],
            initiator_mode=init_mode,
            interaction_mode=inter_mode,
            focus_actor=actor_ref,
            location=sc["initial"]["location"],
            at_s=sc["initial"]["at_s"],
            actors=deepcopy(sc["initial"]["actors"]),
            actor_bundle=bundle,
            world_facts=list(sc["initial"]["world_facts"]),
            actor_observations=list(sc["initial"]["actor_observations"]),
            candidates=candidates,
            invariants=list(sc["invariants"]),
        )

    def build_world(self, instance):
        """Construct a real, integrity-validated WorldRuntime initialized from a P2-01 scenario instance."""
        focus = instance["focus_actor"]
        loc = instance["location"]
        ctx = instance["actor_bundle"]["context"]
        at_s = instance["at_s"]

        actor_rows = []
        resources = []
        for ref, info in sorted(instance["actors"].items()):
            life = (at_s + ctx["lifespan_remaining_s"]) if ref == focus else (at_s + 500)
            stones = ctx["spirit_stones"] if ref == focus else info["spirit_stones"]
            actor_rows.append(dict(
                actor_ref=ref,
                site_ref=loc,
                age_s=100,
                remaining_lifespan_s=max(1, life),
                extensions={"realm": ctx["realm"]} if ref == focus else {},
            ))
            resources.append(_stock(f"wallet.{ref}", ref, "spirit_stones", stones, None))

        mind_notices = []
        for principle in instance["actor_bundle"]["mind"]["morality"]["principles"]:
            for ev_ref in principle["exception_evidence_refs"]:
                mind_notices.append(dict(
                    recipients=[focus],
                    available_at_s=0,
                    notice=dict(
                        ref=ev_ref,
                        subject_ref=loc,
                        claim_key="moral_exception",
                        claim_value=True,
                        source_ref=loc,
                        provenance="direct_message",
                        confidence=0.85,
                    ),
                ))

        world = WorldRuntime(
            seed=instance["provenance"]["world_seed"],
            sites=[loc],
            actors=actor_rows,
            resources=resources,
            actor_minds={focus: deepcopy(instance["actor_bundle"]["mind"])},
            mind_notices=mind_notices,
        )
        if at_s > 0:
            world.advance(at_s)
        world.validate_integrity()
        return world

    def build_coverage_manifest(self, variants_per_scenario=1):
        """Generate variants across all 40 base scenarios and audit coverage, balance, and split isolation."""
        if type(variants_per_scenario) is not int or variants_per_scenario < 1:
            raise ValueError("variants_per_scenario must be a positive integer")
        instances = []
        provenance_rows = []
        cluster_counts = Counter()
        split_counts = Counter()
        initiator_counts = Counter()
        interaction_counts = Counter()
        value_mode_counts = Counter()
        trait_strata = Counter()
        min_candidates = 999
        min_viable = 999

        for sid in self.scenario_ids:
            for v_idx in range(variants_per_scenario):
                inst = self.instantiate(sid, v_idx)
                instances.append(inst)
                provenance_rows.append(inst["provenance"])
                cluster_counts[inst["cluster"]] += 1
                split_counts[inst["provenance"]["split"]] += 1
                initiator_counts[inst["initiator_mode"]] += 1
                interaction_counts[inst["interaction_mode"]] += 1
                value_mode_counts[inst["actor_bundle"]["value_mode"]] += 1
                for val in inst["actor_bundle"]["mind"]["personality"].values():
                    if 20 <= val <= 35:
                        trait_strata["low_20_35"] += 1
                    elif 40 <= val <= 60:
                        trait_strata["mid_40_60"] += 1
                    elif 65 <= val <= 80:
                        trait_strata["high_65_80"] += 1
                    else:
                        trait_strata["extreme"] += 1
                min_candidates = min(min_candidates, len(inst["candidates"]))
                min_viable = min(min_viable, sum(1 for c in inst["candidates"] if c["feasibility"] == "viable"))

        # Run frozen P0-04 provenance/split isolation audit directly on generated rows
        split_audit = audit_groups(self._catalog, provenance_rows)

        total = len(instances)
        proactive_ratio = initiator_counts["proactive"] / total
        npc_npc_ratio = interaction_counts["npc_npc"] / total
        cluster_ratios = {k: round(cluster_counts[k] / total, 4) for k in sorted(EXPECTED_CLUSTER_COUNTS)}

        return dict(
            library_version=LIBRARY_VERSION,
            sampler_version=SAMPLER_VERSION,
            variants_per_scenario=variants_per_scenario,
            total_instances=total,
            scenario_count=len(self.scenario_ids),
            cluster_counts=dict(sorted(cluster_counts.items())),
            cluster_ratios=cluster_ratios,
            split_counts=dict(sorted(split_counts.items())),
            initiator_counts=dict(sorted(initiator_counts.items())),
            proactive_ratio=round(proactive_ratio, 4),
            interaction_counts=dict(sorted(interaction_counts.items())),
            npc_npc_ratio=round(npc_npc_ratio, 4),
            min_candidates_per_scenario=min_candidates,
            min_viable_per_scenario=min_viable,
            value_mode_counts=dict(sorted(value_mode_counts.items())),
            trait_strata_counts=dict(sorted(trait_strata.items())),
            split_audit=split_audit,
            manifest_sha256=digest_json(provenance_rows),
        )
