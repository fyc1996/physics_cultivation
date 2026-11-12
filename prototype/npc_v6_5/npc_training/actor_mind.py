"""P1-03 actor-local state and projection against the frozen mind contract."""

from copy import deepcopy
from math import isfinite

from .contract import read_json
from .projection import unique_goal_refs
from .world_ledger import reference, whole
from .world_semantics import BEFORE_CONFIRMATION


SCHEMA = read_json("mind_schema.json")
FIELDS = SCHEMA["properties"]
DEFINITIONS = SCHEMA["$defs"]
LIVE_PHASES = BEFORE_CONFIRMATION | {"confirmed", "executing"}
EMOTION_HALF_LIFE_S = 600
RELATION_EFFECTS = {"fulfilled": (.1, "gratitude"), "peer_breach": (-.2, "resentment")}
ACTIVITY_EXPERIENCE = {"practice": ("cultivate", "practice"), "research": ("investigate", "research"),
                       "travel": ("travel", "travel"), "cooperation": ("cooperate", "keep_commitment")}
TRANSACTION_EXPERIENCE = {"trade": ("trade", "fulfill_contract"), "borrow": ("borrow", "return_borrowed"),
                          "commission": ("commission", "deliver_goods"),
                          "cooperation": ("cooperate", "keep_commitment")}
NOTICE_FIELDS = {"ref", "subject_ref", "claim_key", "claim_value", "source_ref", "provenance", "confidence"}
DIRECT_NOTICE_PROVENANCE = {"direct_message", "public_notice"}
PERSONAL_RESOURCE_PREFIXES = ("stock:", "commitment.", "received_delivery.", "disclosed:")
METHODS = DEFINITIONS["morality"]["properties"]["principles"]["items"]["properties"]["method"]["enum"]


def _matches(value, spec):
    # These are the constraints used by the frozen mind projection and profile fields.
    if "$ref" in spec:
        return _matches(value, DEFINITIONS[spec["$ref"].split("/")[-1]])
    if "anyOf" in spec:
        return any(_matches(value, item) for item in spec["anyOf"])
    if "enum" in spec:
        return value in spec["enum"]
    if "const" in spec:
        return type(value) is type(spec["const"]) and value == spec["const"]

    kind = spec.get("type")
    if isinstance(kind, list):
        return any(_matches(value, {"type": item}) for item in kind)
    if kind == "object":
        if not isinstance(value, dict) or not set(spec.get("required", ())) <= value.keys():
            return False
        props = spec["properties"]
        if not value.keys() <= props.keys() or not all(_matches(v, props[k]) for k, v in value.items()):
            return False
        if "if" in spec:
            condition = spec["if"]["properties"]
            branch = spec["then"] if all(_matches(value[k], v) for k, v in condition.items()) else spec["else"]
            return all(_matches(value[k], {**props[k], **v}) for k, v in branch["properties"].items())
        return True
    if kind == "array":
        return (isinstance(value, list) and spec.get("minItems", 0) <= len(value) <= spec.get("maxItems", len(value))
                and all(_matches(item, spec["items"]) for item in value)
                and (not spec.get("uniqueItems") or all(item not in value[:i] for i, item in enumerate(value))))
    if kind in ("number", "integer"):
        numeric = type(value) is int or kind == "number" and type(value) is float and isfinite(value)
        return numeric and spec.get("minimum", value) <= value <= spec.get("maximum", value)
    if kind == "string":
        return isinstance(value, str) and len(value.strip()) >= spec.get("minLength", 0)
    if kind == "boolean":
        return type(value) is bool
    if kind == "null":
        return value is None
    raise ValueError("unsupported actor mind schema constraint")


def _validate(field, value):
    if not _matches(value, FIELDS[field]):
        raise ValueError(f"invalid mind field: {field}")


def _unique(rows, key):
    if len({row[key] for row in rows}) != len(rows):
        raise ValueError(f"mind records require unique {key}")


def _default_profile():
    return dict(personality=dict.fromkeys(DEFINITIONS["personality"]["required"], 50),
                values=dict.fromkeys(DEFINITIONS["values"]["required"], 50),
                morality=dict(summary=dict.fromkeys(DEFINITIONS["morality"]["properties"]["summary"]["required"], .5),
                              principles=[]),
                goals=[], emotions=dict.fromkeys(FIELDS["emotions"]["required"]), relationships=[])


class ActorMinds:
    def __init__(self, actors, profiles, sources, targets, *, notices=(), initial_objects, initial_resources, registered_resources):
        self._actors, self._sources, self._targets = actors, sources, targets
        self._profiles, self._notices, self._confirmations = {}, {}, {}
        if not isinstance(notices, (list, tuple)):
            raise ValueError("initial mind notices must be a list or tuple")
        for row in notices:
            required = {"recipients", "notice"}
            if not isinstance(row, dict) or not required <= row.keys() <= required | {"available_at_s"}:
                raise ValueError("invalid initial mind notice record")
            self.publish_notice(row["recipients"], row["notice"], 0, available_at_s=row.get("available_at_s"),
                                registered_resources=registered_resources)
        if not isinstance(profiles, dict) or not profiles.keys() <= actors:
            raise ValueError("mind profiles require registered actors")
        for actor, overrides in profiles.items():
            profile = _default_profile()
            if not isinstance(overrides, dict) or not overrides.keys() <= profile.keys():
                raise ValueError("invalid mind profile fields")
            profile.update(deepcopy(overrides))
            for key, value in profile.items():
                if key != "goals":
                    _validate(key, value)
            principles = profile["morality"]["principles"]
            _unique(principles, "method")
            for rule in principles:
                for ref in rule["exception_evidence_refs"]:
                    self._require_notice(actor, ref, 0)
            _unique(profile["relationships"], "peer_ref")
            for row in profile["relationships"]:
                if row["peer_ref"] not in actors or row["peer_ref"] == actor or row["updated_at_s"] != 0:
                    raise ValueError("initial relationship requires a registered peer and time zero")
            known = initial_objects[actor] | {row["peer_ref"] for row in profile["relationships"]}
            owned = personal_resource_aliases(initial_resources[actor])
            self._validate_goals(actor, profile["goals"], 0, known, owned)
            self._profiles[actor] = profile

    def _require_actor(self, actor):
        if not reference(actor) or actor not in self._actors:
            raise ValueError("unregistered mind actor")

    def _require_notice(self, actor, ref, now):
        record = self._notices.get(ref) if reference(ref) else None
        if record is None or actor not in record[0] or record[1]["learned_at_s"] > now:
            raise ValueError("mind evidence is unavailable to this actor")
        return record[1]

    def _validate_goals(self, actor, goals, now, objects, resource_aliases):
        _validate("goals", goals)
        unique_goal_refs(row["ref"] for row in goals)
        targets = set(objects)
        targets.update(row["peer_ref"] for row in self._profiles.get(actor, {}).get("relationships", ()))
        targets.update(row["subject_ref"] for row, is_resource in self._visible_notices(actor, now)
                       if not is_resource)
        targets.update(self.resource_refs(actor, now, resource_aliases))
        for goal in goals:
            if goal["target_ref"] is not None and goal["target_ref"] not in targets:
                raise ValueError("mind goal target is unavailable to this actor")
            for ref in goal["precondition_refs"]:
                self._require_notice(actor, ref, now)

    def set_goals(self, actor, goals, now, objects, resource_aliases):
        self._require_actor(actor)
        self._validate_goals(actor, goals, now, objects, resource_aliases)
        if actor not in self._profiles:
            self._profiles[actor] = _default_profile()
        self._profiles[actor]["goals"] = deepcopy(goals)

    def publish_notice(self, recipients, notice, now, *, available_at_s=None, registered_resources=()):
        if (not isinstance(recipients, (list, tuple)) or not recipients or not all(map(reference, recipients))
                or len(set(recipients)) != len(recipients) or not set(recipients) <= self._actors):
            raise ValueError("mind notice requires unique registered recipients")
        if not isinstance(notice, dict) or notice.keys() != NOTICE_FIELDS:
            raise ValueError("invalid mind notice fields")
        learned_at = now if available_at_s is None else whole(available_at_s)
        row = dict(notice, stance="unresolved", learned_at_s=learned_at, visible_to_self=True)
        _validate("beliefs", [row])
        if row["provenance"] == "firsthand" or row["source_ref"] not in self._sources:
            raise ValueError("mind notice requires a registered source and subject")
        audiences = frozenset(recipients)
        previous = self._notices.get(row["ref"])
        if previous is not None:
            old_audience, original, _ = previous
            if available_at_s is None:
                row["learned_at_s"] = original["learned_at_s"]
            if (old_audience != audiences or original != row
                    or type(original["claim_value"]) is not type(row["claim_value"])):
                raise ValueError("mind notice id conflict")
            return
        if learned_at < now:
            raise ValueError("mind notice cannot be backdated")
        subject = row["subject_ref"]
        is_resource = subject in registered_resources
        if subject is not None and subject not in self._targets and not is_resource:
            raise ValueError("mind notice requires a registered source and subject")
        self._notices[row["ref"]] = audiences, deepcopy(row), is_resource

    def confirm_notice(self, actor, ref, corroboration_ref, now):
        self._require_actor(actor)
        claim = self._require_notice(actor, ref, now)
        corroboration = self._require_notice(actor, corroboration_ref, now)
        if (claim["source_ref"] == corroboration["source_ref"]
                or any(row["provenance"] not in DIRECT_NOTICE_PROVENANCE for row in (claim, corroboration))
                or claim["claim_value"] is None
                or type(claim["claim_value"]) is not type(corroboration["claim_value"])
                or any(claim[key] != corroboration[key] for key in ("subject_ref", "claim_key", "claim_value"))):
            raise ValueError("mind confirmation requires matching direct claims from distinct sources")
        sources = self._confirmations.setdefault((actor, ref), set())
        sources.update((claim["source_ref"], corroboration["source_ref"]))

    def method_allowed(self, actor, method, now):
        self._require_actor(actor)
        if method not in METHODS:
            raise ValueError("unknown moral method")
        profile = self._profiles.get(actor)
        rules = profile["morality"]["principles"] if profile is not None else []
        for rule in rules:
            if rule["method"] != method:
                continue
            if rule["mode"] != "conditional":
                return rule["mode"] == "permissive"
            for ref in rule["exception_evidence_refs"]:
                claim = self._require_notice(actor, ref, now)
                if claim["claim_value"] is not True or (actor, ref) not in self._confirmations:
                    return False
            return True
        return True

    def _visible_notices(self, actor, now):
        for audience, row, is_resource in self._notices.values():
            if actor in audience and row["learned_at_s"] <= now:
                yield row, is_resource

    def resource_refs(self, actor, now, resource_aliases):
        refs = {alias: raw for raw, alias in resource_aliases.items()}
        for row, is_resource in self._visible_notices(actor, now):
            if is_resource:
                raw = row["subject_ref"]
                alias = f"disclosed:{row['ref']}" if delivery_number(raw) is not None else f"stock:{raw}"
                refs.setdefault(alias, raw)
        for raw in tuple(refs.values()):
            if delivery_number(raw) is None and not raw.startswith(PERSONAL_RESOURCE_PREFIXES):
                refs.setdefault(raw, raw)
        return refs

    def visible_beliefs(self, actor, now):
        visible = []
        for row, is_resource in self._visible_notices(actor, now):
            evidence = deepcopy(row)
            if is_resource:
                evidence["subject_ref"] = _notice_subject(row)
            sources = self._confirmations.get((actor, row["ref"]))
            if sources:
                evidence.update(stance="supported", independently_confirmed=True, independent_source_refs=sorted(sources))
            visible.append(evidence)
        return visible

    def project(self, actor, now, *, state, resources, protected, records, outcomes, disclosures,
                activity_kinds, bookings, resource_aliases):
        self._require_actor(actor)
        profile = deepcopy(self._profiles.get(actor) or _default_profile())
        transactions = {row["transaction_ref"]: row for row in records}
        aliases = {ref: f"commitment.{i}" for i, ref in enumerate(transactions, 1)}
        personal_bookings = [row for row in bookings if row["status"] in {"held", "running"}]
        own = _own_resources(state, resources, protected, resource_aliases)
        commitments = [_commitment(actor, now, tx, aliases[ref], resources, personal_bookings)
                       for ref, tx in transactions.items() if tx["phase"] in LIVE_PHASES]
        visible = [row for row in disclosures if row["recipient_ref"] == actor and row["observed_at_s"] <= now]
        evidence = {row["source_event_ref"]: row for row in outcomes}
        experience, samples, effects = _outcomes(visible, transactions, activity_kinds, evidence)
        relations, emotions = _feedback(profile, effects, now)
        goals = _project_goals(actor, profile["goals"], visible, transactions, activity_kinds)
        beliefs = self.visible_beliefs(actor, now)
        return dict(profile, schema_version=FIELDS["schema_version"]["const"], observed_at_s=now,
                    own_resources=own, goals=goals, relationships=relations, emotions=emotions, beliefs=beliefs,
                    experience=experience, experience_samples=samples, commitments=commitments)


def delivery_number(ref):
    origin, _, suffix = ref.rpartition(".")
    if suffix == "delivery" and origin.startswith("tx.") and origin[3:].isascii() and origin[3:].isdigit():
        return origin[3:]
    return None


def _notice_subject(row):
    raw = row["subject_ref"]
    if delivery_number(raw) is not None:
        return f"disclosed:{row['ref']}"
    if raw.startswith(PERSONAL_RESOURCE_PREFIXES):
        return f"stock:{raw}"
    return raw


def personal_resource_aliases(acquisitions, transaction_aliases=None):
    """Assign aliases in the actor's acquisition order, keeping released aliases reserved."""
    transaction_aliases = transaction_aliases or {}
    aliases = {}
    indirect = 0
    for raw, transaction in acquisitions.items():
        if delivery_number(raw) is None:
            aliases[raw] = f"stock:{raw}"
        elif transaction is not None and transaction in transaction_aliases:
            aliases[raw] = f"{transaction_aliases[transaction]}.delivery"
        else:
            indirect += 1
            aliases[raw] = f"received_delivery.{indirect}"
    return aliases


def _own_resources(state, resources, protected, aliases):
    realm = state["extensions"].get("realm", "unknown")
    if realm not in FIELDS["own_resources"]["properties"]["realm"]["enum"]:
        realm = "unknown"
    stones = reserved_stones = 0
    materials = []
    for row in resources:
        ref, quantity = row["resource_ref"], row["quantity"]
        held = protected.get(ref, (0, None))[0]
        if row["kind"] == "spirit_stones":
            stones += quantity
            reserved_stones += held
        elif row["kind"] == "cultivation_material":
            materials.append(dict(item_ref=aliases[ref], available_quantity=quantity - held,
                                  reserved_quantity=held))
    return dict(realm=realm, lifespan_remaining_s=state["remaining_lifespan_s"], cultivation_progress=None,
                bottleneck=None, wound_fraction=None, active_energy=None, energy_capacity=None,
                spirit_stones=stones, reserved_spirit_stones=reserved_stones, materials=sorted(materials,
                key=lambda row: row["item_ref"]), available_time_s=None)


def _commitment(actor, now, transaction, alias, resources, bookings):
    from_offer = transaction["phase"] in BEFORE_CONFIRMATION
    peer = next(ref for ref in transaction["roles"].values() if ref != actor)
    owned = {row["resource_ref"]: row for row in resources}
    time_due = sum(max(0, row["end_s"] - max(now, row["start_s"])) for row in bookings
                   if row["transaction_ref"] == transaction["transaction_ref"])
    fraction = 0.0
    for row in transaction["reservations"]:
        if (row["status"] == "held" and row["controller_ref"] == actor and row["kind"] != "furnace"
                and row["resource_ref"] in owned):
            total = sum(stock["quantity"] for stock in resources if stock["kind"] == row["kind"])
            if total:
                fraction += row["quantity"] / total
    return dict(ref=alias, version=transaction["terms_version"], phase=transaction["phase"],
                own_role=("proposer" if actor == transaction["offer_author_ref"] else "respondent")
                if from_offer else "party", counterparty_ref=peer,
                due_at_s=transaction["offer_expires_at_s"] if from_offer else transaction["fulfillment_due_at_s"],
                reserved_time_s=time_due, reserved_resource_fraction=min(1.0, fraction), known_risk=None,
                related_goal_refs=[], pending_self_response=from_offer and transaction["offer_author_ref"] != actor)


def _outcomes(visible, transactions, activity_kinds, evidence):
    experience, samples, effects = {}, [], []
    event_aliases, experienced, applied = {}, set(), set()
    for disclosure in visible:
        if disclosure["kind"] not in {"activity_result", "transaction_result"}:
            continue
        event_ref = disclosure["source_event_ref"]
        local_ref = event_aliases.setdefault(event_ref, f"observation.{len(event_aliases) + 1}")
        payload = disclosure["payload"]
        subject = payload["subject_ref"]
        observed_at = disclosure["observed_at_s"]
        outcome = evidence.get(event_ref)
        peer = outcome["peer_ref"] if outcome is not None else None
        if outcome is not None and event_ref not in applied:
            signal = RELATION_EFFECTS.get(outcome["relationship_signal"])
            if signal is not None and outcome["transaction_ref"] == subject:
                effects.append((observed_at, peer, *signal))
                applied.add(event_ref)
        dedup = disclosure["experience_ref"]
        if not disclosure["experience_eligible"] or not dedup or dedup in experienced:
            continue
        experienced.add(dedup)
        if disclosure["kind"] == "activity_result":
            category, subtype = ACTIVITY_EXPERIENCE[activity_kinds[subject]]
        else:
            category, subtype = TRANSACTION_EXPERIENCE[transactions[subject]["kind"]]
        success = payload["phase"] in {"completed", "settled"}
        censored = payload["cause"] in {"no_fault", "unattributed"}
        samples.append(dict(event_ref=local_ref, occurred_at_s=observed_at, observed_at_s=observed_at,
                            category=subtype, status="censored" if censored else "success" if success else "failure",
                            peer_ref=peer,
                            observed_progress_delta=None, observed_loss=None, source_reliability=None,
                            observation_confidence=None, context_similarity=None))
        if censored:
            continue
        row = experience.setdefault((category, peer), dict(category=category, peer_ref=peer, location_ref=None,
                    samples=0, successes=0, failures=0, mean_progress_delta=None, mean_loss_fraction=None,
                    updated_at_s=0, source_event_refs=[]))
        row["samples"] += 1
        row["successes" if success else "failures"] += 1
        row["updated_at_s"] = observed_at
        if local_ref not in row["source_event_refs"]:
            row["source_event_refs"].append(local_ref)
    return list(experience.values()), samples, effects


def _decay(value, elapsed):
    return value * 2.0 ** (-elapsed / EMOTION_HALF_LIFE_S)


def _feedback(profile, effects, now):
    relations = {row["peer_ref"]: row for row in profile["relationships"]}
    emotions = profile["emotions"]
    latest = dict.fromkeys(emotions, 0)
    for at_s, peer, trust, emotion in effects:
        row = relations.setdefault(peer, dict(peer_ref=peer, trust=None, affinity=None, respect=None,
                                               favor=None, obligation=None, hostility=None, updated_at_s=0))
        row["trust"] = max(-1.0, min(1.0, (row["trust"] or 0.0) + trust))
        row["updated_at_s"] = at_s
        emotions[emotion] = min(1.0, _decay(emotions[emotion] or 0.0, at_s - latest[emotion]) + abs(trust))
        latest[emotion] = at_s
    for key, value in emotions.items():
        if value is not None:
            emotions[key] = _decay(value, now - latest[key])
    return list(relations.values()), emotions


def _target_matches(target, subjects):
    if target is None:
        return True
    for subject in subjects:
        if subject is None:
            continue
        if target == subject or target == f"stock:{subject}" or f"stock:{target}" == subject:
            return True
    return False


def _project_goals(actor, goals, visible, transactions, activity_kinds):
    if not goals:
        return []
    completed_matches = []
    for disclosure in visible:
        kind = disclosure["kind"]
        payload = disclosure["payload"]
        if kind == "transaction_result":
            if payload.get("phase") != "settled" or payload.get("cause") != "completed":
                continue
            tx = transactions.get(payload.get("subject_ref"))
            if tx is None:
                continue
            tx_kind = tx["kind"]
            roles = tx["roles"]
            terms = tx.get("terms", {})
            if tx_kind == "borrow":
                if actor == roles.get("borrower"):
                    completed_matches.append(({"duty", "resources", "cultivation"},
                                              (terms.get("item_ref"), roles.get("lender")), True))
                elif actor == roles.get("lender"):
                    completed_matches.append(({"duty"}, (terms.get("item_ref"), roles.get("borrower")), False))
            elif tx_kind == "trade":
                if actor == roles.get("buyer"):
                    completed_matches.append(({"resources"}, (terms.get("item_ref"), roles.get("seller")), True))
            elif tx_kind == "commission":
                if actor == roles.get("client"):
                    completed_matches.append(({"resources", "duty"}, (terms.get("item_ref"), roles.get("worker")), True))
                elif actor == roles.get("worker"):
                    completed_matches.append(({"duty"}, (terms.get("item_ref"), roles.get("client")), True))
            elif tx_kind == "cooperation":
                peer = next((ref for ref in roles.values() if ref != actor), None)
                completed_matches.append(({"relationships", "duty", "status"}, (terms.get("goal_ref"), peer), True))
        elif kind == "activity_result":
            if payload.get("phase") != "completed" or payload.get("cause") != "completed":
                continue
            act_kind = activity_kinds.get(payload.get("subject_ref"))
            if act_kind == "practice":
                completed_matches.append(({"cultivation"}, (payload.get("site_ref"),), True))
            elif act_kind == "research":
                completed_matches.append(({"knowledge"}, (payload.get("topic"), payload.get("site_ref")), True))
            elif act_kind == "cooperation":
                completed_matches.append(({"relationships", "duty", "status"}, (), True))
    if not completed_matches:
        return goals
    projected = []
    for goal in goals:
        if goal["status"] != "active":
            projected.append(goal)
            continue
        done = False
        for kinds, subjects, allow_untargeted in completed_matches:
            if goal["kind"] not in kinds:
                continue
            if goal["target_ref"] is None and not allow_untargeted:
                continue
            if _target_matches(goal["target_ref"], subjects):
                done = True
                break
        if done:
            projected.append(dict(goal, status="completed", progress=1.0))
        else:
            projected.append(goal)
    return projected
