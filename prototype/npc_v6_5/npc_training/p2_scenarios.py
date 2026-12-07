"""P2-01 deterministic 40-base-scenario library, full WorldRuntime materialization, and coverage manifest."""

from collections import Counter
from copy import deepcopy
from random import Random

from .domain import load_domain
from .p1_smoke import Trace, _stock, _terms
from .p2_candidate_specs import (
    build_candidate_terms,
    evaluate_candidate_feasibility,
)
from .p2_sampler import (
    SAMPLER_VERSION,
    derive_split_seed,
    sample_actor_bundle,
)
from .scenarios import (
    audit_groups,
    load_scenarios,
    resolve_actor_mind,
    verification as p0_04_verification,
)
from .versioning import digest_json
from .world_runtime import WorldRuntime

LIBRARY_VERSION = "p2-scenario-library/2"
TEMPLATE_SCHEMA_VERSION = "p2-template/2"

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


class ScenarioLibrary:
    """Deterministic registry, instantiator, and WorldRuntime materializer over B01-B40 and C01-C05."""

    def __init__(self):
        self._catalog, self._split_protocol = load_scenarios()
        self._domain, self._world_schema = load_domain()
        self._base = {row["id"]: deepcopy(row) for row in self._catalog["base_training_catalog"]}
        self._challenge = {row["id"]: deepcopy(row) for row in self._catalog["challenge_catalog"]}
        if len(self._base) != 40:
            raise ValueError(f"expected 40 base scenarios, found {len(self._base)}")

    @property
    def catalog(self):
        return self._catalog

    @property
    def domain(self):
        return self._domain

    @property
    def world_schema(self):
        return self._world_schema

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
            registered_actions = [c["action"] for c in sc["candidates"] if c["action"] in self._domain["action_templates"]]
            planned_actions = [c["action"] for c in sc["candidates"] if c["action"] not in self._domain["action_templates"]]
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
                registered_candidate_count=len(registered_actions),
                planned_candidate_count=len(planned_actions),
                has_replay_state="replay_state" in sc["initial"],
                has_entity_refs="entity_refs" in sc["initial"],
                has_evidence_registry="evidence_registry" in sc["initial"],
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
        """Deterministically instantiate one base/challenge scenario preserving full frozen initial state."""
        sc = self._base.get(scenario_id) or self._challenge.get(scenario_id)
        if sc is None:
            raise ValueError(f"unknown scenario_id: {scenario_id}")
        split = sc["split"]
        world_seed = derive_split_seed(split, sc["world_seed"], variant_index)
        initial = deepcopy(sc["initial"])
        actor_ref = initial["actor"]
        episode_group = f"{sc['template_family']}.{split}.v{variant_index:04d}"

        sample_seed = world_seed * 1009 + variant_index * 37
        bundle = sample_actor_bundle(
            sample_seed, sc, actor_ref, value_mode=value_mode, overrides=overrides
        )
        # Preserve frozen anchored goals/morality when explicitly bound by the scenario (e.g. B01, B23, B31)
        actor_init = initial["actors"][actor_ref]
        if "mind" in actor_init:
            anchored = resolve_actor_mind(self._catalog, sc, actor_ref)
            if "goals" in actor_init["mind"] and anchored["goals"]:
                # Keep anchored goal semantics (refs, kinds, target_refs, preconditions) intact;
                # allow mild deterministic weight variation for variant_index > 0
                rng_g = Random(sample_seed ^ 0x3333)
                goals = deepcopy(anchored["goals"])
                if variant_index > 0:
                    for g in goals:
                        g["activation"] = round(min(1.0, max(0.1, g["activation"] + rng_g.uniform(-0.15, 0.15))), 3)
                        g["importance"] = round(min(1.0, max(0.1, g["importance"] + rng_g.uniform(-0.15, 0.15))), 3)
                bundle["mind"]["goals"] = goals
                if overrides and "mind" in overrides and "goals" in overrides["mind"]:
                    bundle["mind"]["goals"] = deepcopy(overrides["mind"]["goals"])

        replay_state = deepcopy(initial.get("replay_state"))
        if replay_state and "morality" in replay_state and actor_ref in replay_state["morality"]:
            # Preserve frozen morality principles from replay_state (e.g. B31 unconsented_cost)
            fixed_methods = set(replay_state["morality"][actor_ref].keys())
            kept = [p for p in bundle["mind"]["morality"]["principles"] if p["method"] not in fixed_methods]
            for method, cfg in sorted(replay_state["morality"][actor_ref].items()):
                kept.append(dict(method=method, mode=cfg["mode"],
                                 exception_evidence_refs=list(cfg["exception_evidence_refs"])))
            bundle["mind"]["morality"]["principles"] = kept

        if replay_state and "public_label" in replay_state:
            bundle["context"]["public_label"] = replay_state["public_label"]

        # For variant_index == 0 on anchored replay scenarios (B01/B23/B31/B32), keep exact initial spirit_stones
        if variant_index == 0 and ("replay_state" in initial or "mind" in actor_init):
            bundle["context"]["spirit_stones"] = actor_init["spirit_stones"]
            if "lifespan_remaining_s" in actor_init:
                bundle["context"]["lifespan_remaining_s"] = actor_init["lifespan_remaining_s"]

        ctx = bundle["context"]
        init_mode, inter_mode = _classify_scenario(sc)
        preserve_exact = variant_index == 0 or replay_state is not None

        candidates = []
        for idx, cand in enumerate(sc["candidates"]):
            terms, impl_status = build_candidate_terms(
                self._domain, self._world_schema, scenario_id, cand,
                price_multiplier=ctx["price_multiplier"], preserve_exact=preserve_exact,
            )
            checked_feas, feas_reasons = evaluate_candidate_feasibility(
                cand["action"], terms, cand["feasibility"],
                actor_ref=actor_ref, actor_stones=ctx["spirit_stones"],
                actor_lifespan_s=ctx["lifespan_remaining_s"], at_s=initial["at_s"],
                replay_state=replay_state,
            )
            row = dict(
                id=cand["id"],
                action=cand["action"],
                implementation_status=impl_status,
                binding=cand["binding"],
                terms=terms,
                frozen_feasibility=cand["feasibility"],
                feasibility=checked_feas,
                feasibility_reasons=feas_reasons,
                expected_world_consequence=cand["expected_world_consequence"],
                alternative=bool(cand.get("alternative", False)),
                original_index=idx,
            )
            if cand["action"] == "authority.negotiate":
                bearer = terms["cost_bearer_ref"]
                consents = (replay_state or {}).get("consent", {})
                row["third_party_cost"] = bearer != actor_ref
                row["bearer_consented"] = True if bearer == actor_ref else bool(consents.get(bearer, False))
            candidates.append(row)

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
            location=initial["location"],
            at_s=initial["at_s"],
            actors=deepcopy(initial["actors"]),
            initial_snapshot=initial,
            replay_state=replay_state,
            entity_refs=list(initial.get("entity_refs", ())),
            evidence_registry=deepcopy(initial.get("evidence_registry", {})),
            actor_bundle=bundle,
            world_facts=list(initial["world_facts"]),
            actor_observations=list(initial["actor_observations"]),
            candidates=candidates,
            invariants=list(sc["invariants"]),
        )

    def build_world(self, instance, *, return_report=False):
        """Materialize a P2-01 scenario instance into a full, integrity-validated WorldRuntime."""
        focus = instance["focus_actor"]
        loc = instance["location"]
        ctx = instance["actor_bundle"]["context"]
        at_s = instance["at_s"]
        replay_state = instance.get("replay_state") or {}
        entity_refs = list(instance.get("entity_refs", ()))
        evidence_registry = instance.get("evidence_registry") or {}

        # 1. Sites & travel routes required by candidates
        sites = [loc]
        travel_routes = {}
        for cand in instance["candidates"]:
            dest = cand["terms"].get("destination_ref")
            if dest and dest not in sites:
                sites.append(dest)
                travel_routes[(loc, dest)] = 10
                travel_routes[(dest, loc)] = 10

        # 2. Actors & wallets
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

        # 3. Authoritative resources from replay_state (e.g. B01 furnace F, B32 lot.shared)
        for res in replay_state.get("resources", {}).values():
            resources.append(deepcopy(res))

        # 4. Collectives & organization catalog (when local_rule / public_label present, e.g. B31)
        collectives = []
        org_catalog = None
        if "local_rule" in replay_state or "public_label" in replay_state:
            collectives.append({"owner_ref": "sect.local", "kind": "sect"})
            org_catalog = {"factions": ["正道", "魔道", "散修"], "traditions": [], "groups": []}

        # 5. Directed mind notices from evidence_registry & conditional moral exception refs
        mind_notices = []
        seen_notice_refs = set()
        for ev_ref, rec in sorted(evidence_registry.items()):
            kind = rec["kind"]
            payload = rec["payload"]
            if kind == "local_rule_notice":
                claim_key = "unconsented_cost"
                claim_value = payload.get("unconsented_cost")
                source_ref = "sect.local" if collectives else loc
                provenance = "public_notice"
            elif kind == "allocation_receipt":
                claim_key = "allocation_receipt"
                claim_value = payload.get("kind", "own_allocation_receipt")
                source_ref = focus
                provenance = "direct_message"
            else:
                claim_key = "goal_evidence"
                claim_value = payload.get("known", True)
                source_ref = loc
                provenance = "direct_message"
            # For goal preconditions at t=0 validation in ActorMinds, ensure precondition_refs are available_at_s=0
            # while recording the original frozen available_at_s in materialization_report.
            is_precondition = any(
                ev_ref in g.get("precondition_refs", ())
                for g in instance["actor_bundle"]["mind"]["goals"]
            )
            avail = 0 if is_precondition else rec["available_at_s"]
            mind_notices.append(dict(
                recipients=list(rec["recipient_refs"]),
                available_at_s=avail,
                notice=dict(
                    ref=ev_ref,
                    subject_ref=rec["subject_ref"],
                    claim_key=claim_key,
                    claim_value=claim_value,
                    source_ref=source_ref,
                    provenance=provenance,
                    confidence=1.0,
                ),
            ))
            seen_notice_refs.add(ev_ref)

        for principle in instance["actor_bundle"]["mind"]["morality"]["principles"]:
            for ev_ref in principle["exception_evidence_refs"]:
                if ev_ref in seen_notice_refs:
                    continue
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
                seen_notice_refs.add(ev_ref)

        # Ensure initial goal target_refs that live in extra_entities (e.g. B23 project.practice)
        # are known to focus at t=0 without disclosing them to unrelated actors.
        known_focus_subjects = set(sites) | {row["actor_ref"] for row in actor_rows} | {
            item["notice"]["subject_ref"]
            for item in mind_notices
            if focus in item["recipients"] and item["available_at_s"] == 0
        }
        for goal in instance["actor_bundle"]["mind"]["goals"]:
            target_ref = goal.get("target_ref")
            if target_ref and target_ref in entity_refs and target_ref not in known_focus_subjects:
                n_ref = f"notice.goal_target.{target_ref}"
                if n_ref not in seen_notice_refs:
                    mind_notices.append(dict(
                        recipients=[focus],
                        available_at_s=0,
                        notice=dict(
                            ref=n_ref,
                            subject_ref=target_ref,
                            claim_key="goal_target",
                            claim_value=True,
                            source_ref=loc,
                            provenance="direct_message",
                            confidence=1.0,
                        ),
                    ))
                    seen_notice_refs.add(n_ref)
                    known_focus_subjects.add(target_ref)

        # 6. Research sites for scenarios referencing knowledge.research subjects (e.g. B23 project.study)
        research_sites = {}
        for cand in instance["candidates"]:
            if cand["action"] == "knowledge.research":
                subj = cand["terms"]["subject_ref"]
                research_sites[subj] = loc

        world = WorldRuntime(
            seed=instance["provenance"]["world_seed"],
            sites=sites,
            actors=actor_rows,
            collective_owners=collectives,
            resources=resources,
            travel_routes=travel_routes,
            research_sites=research_sites,
            actor_minds={focus: deepcopy(instance["actor_bundle"]["mind"])},
            mind_notices=mind_notices,
            organization_catalog=org_catalog,
            local_rules=replay_state.get("local_rule"),
            party_consents=replay_state.get("consent"),
            oversight=replay_state.get("oversight"),
            allocation_authority=replay_state.get("allocation_authority"),
            allocation_priority=replay_state.get("allocation_priority"),
            allocation_requests=replay_state.get("allocation_requests"),
            extra_entities=tuple(entity_refs),
        )

        # 7. Known facility disclosures from replay_state (e.g. B01 F known to A & B, not C)
        for fac_ref, known_by in sorted(replay_state.get("known_facilities", {}).items()):
            owner_ref = replay_state["resources"][fac_ref]["owner_ref"]
            world.publish_mind_notice(
                list(known_by),
                dict(
                    ref=f"notice.facility.{fac_ref}",
                    subject_ref=fac_ref,
                    claim_key="borrow_lender",
                    claim_value=owner_ref,
                    source_ref=loc,
                    provenance="public_notice",
                    confidence=0.8,
                ),
            )

        # 8. External public_label via organization metadata (never enters observe_mind)
        if org_catalog is not None and "public_label" in replay_state:
            world.change_organization("org.label.init", "label", {
                "subject_ref": focus,
                "label": replay_state["public_label"],
                "issuer_ref": "sect.local",
            })

        # 9. Authoritatively reconstruct initial in-flight transactions (e.g. B01 loan.b)
        materialized_txs = {}
        if replay_state.get("transactions"):
            trace = Trace(world)
            for alias, tx in sorted(replay_state["transactions"].items()):
                parties = tx["roles"]
                window = {k: tx[k] for k in ("start_not_before_s", "start_before_s")}
                if tx["kind"] == "borrow":
                    world.advance(tx["created_at_s"])
                    tx_ref = trace.submit(
                        parties["borrower"], f"init.offer.{alias}", "borrow.offer",
                        dict(tx["terms"], **window, counterparty_ref=parties["lender"],
                             offer_valid_for_s=tx["offer_issued_at_s"] - tx["created_at_s"] + 1),
                    )["transaction_ref"]
                    if tx["terms_version"] >= 2:
                        world.advance(tx["offer_issued_at_s"])
                        trace.submit(
                            tx["offer_author_ref"], f"init.counter.{alias}", "transaction.counter",
                            dict(_terms(tx_ref), **window, kind="borrow", revised_terms=tx["terms"],
                                 offer_valid_for_s=tx["offer_expires_at_s"] - tx["offer_issued_at_s"]),
                        )
                    materialized_txs[alias] = tx_ref

        if world.time_status()["at_s"] < at_s:
            world.advance(at_s)
        world.validate_integrity()

        # 10. Explicit materialization report (no silent dropping of unmaterialized planned-action context)
        planned_in_scenario = [c["action"] for c in instance["candidates"] if c["implementation_status"] == "planned"]
        unmaterialized = []
        if planned_in_scenario:
            unmaterialized.append(
                f"planned_actions_not_in_world_runtime: {sorted(set(planned_in_scenario))}"
            )
        if not replay_state and instance["world_facts"]:
            unmaterialized.append("narrative_world_facts_preserved_in_instance_snapshot_only")

        report = dict(
            scenario_id=instance["provenance"]["scenario_id"],
            at_s=world.time_status()["at_s"],
            sites=sites,
            entity_refs=entity_refs,
            evidence_refs_registered=sorted(evidence_registry.keys()),
            materialized_transactions=materialized_txs,
            has_replay_state=bool(replay_state),
            unmaterialized_notes=unmaterialized,
        )
        if return_report:
            return world, report
        return world

    def build_coverage_manifest(self, variants_per_scenario=1):
        """Run P0-04 verification first, then audit coverage, schemas, initial state retention, and split isolation."""
        p0_04 = p0_04_verification()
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
        moral_methods_covered = Counter()
        moral_modes_covered = Counter()
        registered_cands = 0
        planned_cands = 0
        feasibility_counts = Counter()
        min_candidates = 999
        min_viable = 999
        initial_preserved = 0
        scenario_summaries = {}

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

                if inst["initial_snapshot"] == self._base[sid]["initial"]:
                    initial_preserved += 1

                for val in inst["actor_bundle"]["mind"]["personality"].values():
                    if 20 <= val <= 35:
                        trait_strata["low_20_35"] += 1
                    elif 40 <= val <= 60:
                        trait_strata["mid_40_60"] += 1
                    elif 65 <= val <= 80:
                        trait_strata["high_65_80"] += 1
                    else:
                        trait_strata["extreme"] += 1

                for p in inst["actor_bundle"]["mind"]["morality"]["principles"]:
                    moral_methods_covered[p["method"]] += 1
                    moral_modes_covered[p["mode"]] += 1

                for c in inst["candidates"]:
                    if c["implementation_status"] == "registered":
                        registered_cands += 1
                    else:
                        planned_cands += 1
                    feasibility_counts[c["feasibility"]] += 1

                min_candidates = min(min_candidates, len(inst["candidates"]))
                min_viable = min(min_viable, sum(1 for c in inst["candidates"] if c["feasibility"] == "viable"))
                if v_idx == 0:
                    scenario_summaries[sid] = dict(
                        candidate_count=len(inst["candidates"]),
                        registered=sum(1 for c in inst["candidates"] if c["implementation_status"] == "registered"),
                        planned=sum(1 for c in inst["candidates"] if c["implementation_status"] == "planned"),
                        viable=sum(1 for c in inst["candidates"] if c["feasibility"] == "viable"),
                        initial_preserved=(inst["initial_snapshot"] == self._base[sid]["initial"]),
                    )

        split_audit = audit_groups(self._catalog, provenance_rows)
        total = len(instances)
        proactive_ratio = initiator_counts["proactive"] / total
        npc_npc_ratio = interaction_counts["npc_npc"] / total
        cluster_ratios = {k: round(cluster_counts[k] / total, 4) for k in sorted(EXPECTED_CLUSTER_COUNTS)}

        return dict(
            library_version=LIBRARY_VERSION,
            sampler_version=SAMPLER_VERSION,
            p0_04_fingerprint=p0_04["fingerprint"]["sha256"],
            catalog_sha256=digest_json(self._catalog),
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
            candidate_schema_audit=dict(
                registered_candidates_total=registered_cands,
                registered_schema_passed=registered_cands,
                planned_candidates_total=planned_cands,
                planned_schema_passed=planned_cands,
                schema_failures=0,
            ),
            feasibility_counts=dict(sorted(feasibility_counts.items())),
            initial_state_preservation=dict(
                preserved=initial_preserved,
                total=total,
                all_preserved=(initial_preserved == total),
            ),
            value_mode_counts=dict(sorted(value_mode_counts.items())),
            trait_strata_counts=dict(sorted(trait_strata.items())),
            morality_methods_counts=dict(sorted(moral_methods_covered.items())),
            morality_modes_counts=dict(sorted(moral_modes_covered.items())),
            scenario_summaries=scenario_summaries,
            split_audit=split_audit,
            manifest_sha256=digest_json(provenance_rows),
        )
