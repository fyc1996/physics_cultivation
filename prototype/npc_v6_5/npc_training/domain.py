"""P0-03 static checks for the world, actions and transaction protocol."""

from .contract import load_contract, read_json
from .versioning import frozen_contract, frozen_world_contract

PHASE_DESTINATIONS = {
    "counter": ({"offered", "negotiating"}, "negotiating"),
    "confirm": ({"offered", "negotiating"}, "confirmed"),
    "decline": ({"offered", "negotiating"}, "canceled"),
    "start": ({"confirmed"}, "executing"),
    "settle": ({"executing"}, "settled"),
    "complete_due": ({"executing"}, "settled"),
    "cancel": ({"offered", "negotiating", "confirmed", "executing"}, "canceled"),
    "expire": ({"offered", "negotiating", "confirmed", "executing"}, "failed"),
    "fail": ({"confirmed", "executing"}, "failed"),
    "breach": ({"confirmed", "executing"}, "failed"),
}
RESERVATION_RULES = {
    "borrow": ["spirit_stones", "furnace"],
    "trade": ["spirit_stones", "cultivation_material"],
    "commission": ["spirit_stones"],
    "cooperation": [],
}


def load_domain():
    return read_json("world_contract.json"), read_json("world_schema.json")


def next_phase(protocol, phase, event):
    for row in protocol["transitions"]:
        if (row["phase"], row["event"]) == (phase, event):
            return row["next_phase"]
    raise ValueError(f"no transaction transition for {phase}/{event}")


def bind_terms(registry):
    return [{
        "if": {"properties": {selector: {"const": key}}},
        "then": {"properties": {field: {"$ref": "#/$defs/" + ref}}},
    } for selector, field, key, ref in registry]


def validate_domain(mind, features, domain, schema):
    if domain["feature_version"] != features["schema_version"]:
        raise ValueError("world contract does not bind the frozen feature version")
    definitions = schema["$defs"]
    ownership = domain["resource_ownership"]
    if ownership != {
        "actor_registry": "actor_refs", "collective_registry": "collective_owners",
        "collective_kinds": ["sect", "organization"], "account_ref": "registered_owner_ref",
        "resource_ref": "distinct_resource_record", "wallets_per_owner": 1,
    } or definitions["collective_owner"]["properties"]["kind"]["enum"] != ownership["collective_kinds"] or (
        definitions["world_state"]["properties"][ownership["collective_registry"]]["items"]
        != {"$ref": "#/$defs/collective_owner"}
    ):
        raise ValueError("world resource ownership registry does not match the schema")
    actions = domain["action_templates"]
    protocol = domain["transaction_protocol"]
    phases = mind["$defs"]["commitment"]["properties"]["phase"]["enum"]
    terminal = set(protocol["terminal"])
    if (protocol["initial"] not in phases or protocol["initial"] in terminal
            or not terminal <= set(phases)
            or definitions["transaction"]["properties"]["phase"]["enum"] != phases):
        raise ValueError("transaction phases do not match the mind projection")
    if (definitions["action"]["properties"]["template"]["enum"] != list(actions)
            or definitions["transaction"]["properties"]["kind"]["enum"] != list(protocol["kinds"])
            or definitions["reservation"]["properties"]["kind"]["enum"] != list(domain["resources"])):
        raise ValueError("domain registries differ from world schema enums")
    if protocol["reservation_rules"] != RESERVATION_RULES:
        raise ValueError("reservation resource kinds do not match transaction rules")
    if protocol["reservation_history"] != "retain_signed_allocations_after_confirmation":
        raise ValueError("transaction reservation history must retain signed allocations")
    disposition = protocol["terminal_reservation_disposition"]
    completed_disposition = {
        kind: {resource: "released" if kind == "borrow" else "consumed" for resource in resources}
        for kind, resources in RESERVATION_RULES.items()
    }
    if disposition != {"completed": completed_disposition, "other_outcomes": "released"}:
        raise ValueError("terminal asset disposition does not match signed settlement rules")
    person_time = domain["person_time"]
    if (person_time["transactions_requiring_time"] != {"cooperation": ["lead", "partner"]}
            or person_time["activity_kind_by_transaction"] != {"cooperation": "cooperation"}
            or person_time["transaction_reserved_at_s"] != "confirmation_tick"):
        raise ValueError("cooperation time must bind both roles, the activity kind and the confirmation tick")
    if person_time["cooperation_fulfillment"] != {
        "criterion": "goal_completed_by_fulfillment_deadline",
        "activity_phase_by_terminal_transaction": {"settled": "completed", "failed": "failed",
                                                   "canceled": "canceled"},
    }:
        raise ValueError("cooperation contract requires goal completion and matching outcomes")
    role_terms = []
    for name, ref in protocol["kinds"].items():
        allowed = protocol["reservation_rules"][name]
        reservation_rule = {"items": {"properties": {"kind": {"enum": allowed}}}} if allowed else {"maxItems": 0}
        role_terms.append({
            "if": {"properties": {"kind": {"const": name}}},
            "then": {"properties": {"terms": {"$ref": f"#/$defs/{ref}"},
                                   "roles": {"$ref": f"#/$defs/roles_{name}"},
                                   "reservations": reservation_rule}},
        })
    terminal_condition = {
        "if": {"properties": {"phase": {"enum": protocol["terminal"]}}},
        "then": {"properties": {"outcome_cause": {"enum": protocol["outcome_causes"]},
                               "terminal_at_s": {"type": "integer", "minimum": 0, "maximum": 2**63 - 1}}},
        "else": {"properties": {"outcome_cause": {"type": "null"}, "terminal_at_s": {"type": "null"}}},
    }
    if definitions["action"]["allOf"] != bind_terms(
        ("template", "terms", name, action["terms"]) for name, action in actions.items()
    ) or definitions["transaction"]["allOf"] != [*role_terms, terminal_condition]:
        raise ValueError("world schema does not bind declared action or transaction terms")

    transitions = {}
    for row in protocol["transitions"]:
        phase, event, after = row["phase"], row["event"], row["next_phase"]
        if (phase, event) in transitions or phase not in phases or after not in phases or phase in terminal:
            raise ValueError("invalid or repeated transaction transition")
        transitions[phase, event] = after
    if transitions != {(phase, event): target for event, (allowed, target) in PHASE_DESTINATIONS.items()
                       for phase in allowed}:
        raise ValueError("transaction transition source or destination does not match the lifecycle")
    reachable = {protocol["initial"]}
    for _ in phases:
        reachable.update(after for (phase, _), after in transitions.items() if phase in reachable)
    if reachable != set(phases):
        raise ValueError("unreachable transaction phase")
    for kind, ref in protocol["kinds"].items():
        if ref not in definitions or f"{kind}.offer" not in actions:
            raise ValueError("transaction kind lacks terms or initiation template")
        spec = protocol["kind_roles"][kind]
        if (set(definitions[f"roles_{kind}"]["required"]) != {spec["originator"], spec["counterparty"]}
                or spec["duration_field"] not in definitions[ref]["required"]):
            raise ValueError("transaction roles or deadline duration outside schema")
        offer = definitions[actions[f"{kind}.offer"]["terms"]]
        if (set(offer["required"]) != set(definitions[ref]["required"]) |
                {"counterparty_ref", "offer_valid_for_s", "start_not_before_s", "start_before_s"}):
            raise ValueError("offer timing and terms do not match stored terms")
    events = {event for _, event in transitions} | set(protocol["separate_events"])
    if (set(definitions["transaction_event"]["properties"]["event"]["enum"]) != events
            or definitions["world_event"]["properties"]["action_template"]["anyOf"] != [
                {"enum": list(actions)}, {"type": "null"}
            ]):
        raise ValueError("authority event schema does not bind the command and transition registries")
    effects = set(definitions["world_event"]["properties"]["effect"]["enum"])
    boundary = domain["event_boundary"]
    if set(boundary["resource_delta_effects"]) != {
        "atomic_reserve", "atomic_settle", "release_remaining"
    } or not set(boundary["resource_delta_effects"]) <= effects:
        raise ValueError("resource delta effects do not match the authority registry")
    if definitions["world_event"]["allOf"] != [{
        "if": {"properties": {"effect": {"not": {"enum": boundary["resource_delta_effects"]}}}},
        "then": {"properties": {"resource_deltas": {"maxItems": 0}}},
    }]:
        raise ValueError("authority resource delta effects do not match the world schema")
    result_effects = boundary["transaction_result_effect"]
    ledger = protocol["ledger_posting"]
    posting_effects = ledger["transition_effects"]
    if (posting_effects != {"confirm": "atomic_reserve", **result_effects}
            or any(row["effects"] != [posting_effects[row["event"]]] for row in protocol["transitions"]
                   if row["event"] in posting_effects)):
        raise ValueError("ledger posting and terminal disclosure must use the canonical transition effects")
    expected_settlement = {
        "borrow": (None, "lender", None, None, None),
        "trade": ("seller", None, "seller", "buyer", "reserved"),
        "commission": ("contractor", None, "contractor", "client", "owned"),
        "cooperation": (None, None, None, None, None),
    }
    settlement_fields = ("funds_recipient_role", "facility_owner_role", "material_source_role",
                         "material_recipient_role", "material_source_bucket")
    if ledger["settlement_by_kind"] != {
        kind: dict(zip(settlement_fields, fields)) for kind, fields in expected_settlement.items()
    }:
        raise ValueError("resource settlement matrix must correspond to signed transaction roles")
    if (set(result_effects) != set(protocol["terminal_event_causes"])
            or boundary["activity_result_effect"] not in effects
            or any(not all(result_effects[row["event"]] in row["effects"] for row in protocol["transitions"]
                           if row["event"] == event) for event in result_effects)):
        raise ValueError("personal results must bind registered terminal effects")
    if any(not set(row["effects"]) <= effects for row in protocol["transitions"]):
        raise ValueError("transaction effects are outside the event registry")
    event_bindings = {}
    for name, action in actions.items():
        if action["subtype"] not in features["action_subtypes"]:
            raise ValueError("action subtype is outside the feature registry")
        kind = action["transaction_kind"]
        if (action["terms"] not in definitions or not action["may_propose"] or not action["may_execute"]
                or not set(action["may_propose"] + action["may_execute"]) <= domain["guards"].keys()
                or not action["effect"] or not set(action["effect"]) <= effects
                or (kind is None and action["event"] is not None)
                or (kind is not None and (kind not in {*protocol["kinds"], "*"} or action["event"] not in events))):
            raise ValueError("action terms, guards or event binding are invalid")
        if action["event"] is not None:
            event_bindings.setdefault(action["event"], []).append(name)
    if event_bindings != protocol["command_events"] or set(event_bindings) & set(protocol["system_events"]):
        raise ValueError("action event binding does not match the command registry")
    allowed = protocol["accepted_source_phases"]
    for row in protocol["transitions"]:
        event = row["event"]
        if (row["next_phase"] in terminal) != (event in protocol["terminal_event_causes"]):
            raise ValueError("terminal transition has invalid cause binding")
    for name, phases_allowed in allowed.items():
        event = actions[name]["event"]
        if event not in protocol["separate_events"] and set(phases_allowed) != {
            before for before, key in transitions if key == event
        }:
            raise ValueError("template phases do not match the transition registry")
        if any(not set(actions[name]["effect"]) <= set(row["effects"]) for row in protocol["transitions"]
               if row["event"] == event):
            raise ValueError("template effects must match its transaction transitions")
    if set(allowed) != {name for names in event_bindings.values() for name in names}:
        raise ValueError("phase binding missing for command")
    if definitions["disclosure"]["allOf"] != bind_terms(
        ("kind", "payload", kind, "payload_" + kind) for kind in domain["event_boundary"]["personal_payloads"]
    ) or definitions["personal_observation"]["allOf"] != definitions["disclosure"]["allOf"]:
        raise ValueError("event disclosure payload schemas do not agree")
    return {"domain_schema": domain["schema_version"], "action_templates": len(actions),
            "transaction_kinds": len(protocol["kinds"]), "transitions": len(transitions)}


def validate_terms(record, specification, definitions):
    if (not isinstance(record, dict) or not set(specification["required"]) <= record.keys()
            or not record.keys() <= specification["properties"].keys()):
        raise ValueError("action terms do not match their template")
    for key, value in record.items():
        rule = specification["properties"][key]
        if "enum" in rule:
            valid = value in rule["enum"]
        elif rule["type"] == "string":
            valid = isinstance(value, str) and len(value) >= rule.get("minLength", 0)
        elif rule["type"] in {"integer", "number"}:
            valid = (type(value) in (float, int)
                     and rule["minimum"] <= value <= rule["maximum"]
                     and (rule["type"] == "number" or type(value) is int or value.is_integer()))
        else:
            valid = rule["type"] == "object" and isinstance(value, dict)
        if not valid:
            raise ValueError(f"invalid action term: {key}")
    for condition in specification.get("allOf", ()):
        if all(record.get(key) == rule["const"] for key, rule in condition["if"]["properties"].items()):
            for key, rule in condition["then"]["properties"].items():
                validate_terms(record[key], definitions[rule["$ref"].rsplit("/", 1)[-1]], definitions)


def validate_action_terms(domain, template, terms, schema=None):
    if template not in domain["action_templates"]:
        raise ValueError("unknown action template")
    definitions = (schema if schema is not None else read_json("world_schema.json"))["$defs"]
    validate_terms(terms, definitions[domain["action_templates"][template]["terms"]], definitions)
    if "start_before_s" in terms and terms["start_not_before_s"] >= terms["start_before_s"]:
        raise ValueError("transaction start window must be nonempty")


def verification():
    mind, features = load_contract()
    frozen = frozen_contract()
    if frozen["feature_version"] != features["schema_version"]:
        raise ValueError("validated world requires the frozen P0-02 contract")
    result = validate_domain(mind, features, *load_domain())
    world = frozen_world_contract()
    if (world["domain_schema"] != result["domain_schema"] or
            world["feature_contract_sha256"] != frozen["fingerprint"]["sha256"]):
        raise ValueError("world freeze does not bind the validated contract versions")
    return {**result, "feature_contract_sha256": frozen["fingerprint"]["sha256"],
            "world_contract_sha256": world["fingerprint"]["sha256"]}
