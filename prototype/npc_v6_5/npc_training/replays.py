"""Materialize P1 replay inputs without running the authoritative world."""

from copy import deepcopy

from .domain import next_phase, validate_action_terms
from .world_semantics import validate_transaction


FACTOR_PATHS = {
    "F27-means": ("morality", "A", "unconsented_cost", "mode"),
    "F27-rule": ("local_rule", "unconsented_cost"),
    "F27-label": ("public_label",),
    "F28": ("oversight", "independent_review"),
}
PLANNED_TERMS = {
    "authority.negotiate": {"counterparty_ref", "cost_bearer_ref", "cost_stones"},
    "authority.allocate": {"lot_ref", "allocation_ref", "allocations", "policy"},
    "authority.appeal": {"allocation_ref", "evidence_ref"},
    "authority.propose_remedy": {"allocation_ref", "recipient_ref", "offer_stones", "required_finding_ref"},
}


def materialize_replay(catalog, case_id, variant=None, *, branch=None):
    case = next((item for item in catalog["p1_replay_cases"] if item["id"] == case_id), None)
    if case is None:
        raise ValueError(f"unknown replay case: {case_id}")
    anchor = next(item for group in ("base_training_catalog", "regression", "challenge_catalog")
                  for item in catalog[group] if item["id"] == case["anchor"])
    initial = anchor["initial"]
    state = deepcopy(initial["replay_state"])
    state["evidence_registry"] = deepcopy(initial.get("evidence_registry", {}))
    for section, rows in case.get("setup_additions", {}).items():
        if state[section].keys() & rows.keys():
            raise ValueError("replay setup must preserve existing anchor references")
        state[section].update(deepcopy(rows))
    path = FACTOR_PATHS.get(case_id)
    if path:
        if variant not in case["variant_values"]:
            raise ValueError(f"{case_id}: select a declared replay variant")
        parent = state
        for key in path[:-1]:
            parent = parent[key]
        if path[-1] not in parent:
            raise ValueError("replay factor must already exist in the anchor state")
        value = case["variant_values"][variant]
        if type(value) is not type(parent[path[-1]]):
            raise ValueError("replay factor value has the wrong type")
        if case_id == "F27-rule":
            notice = visible_evidence(state["evidence_registry"], case["notice_ref"], case["actor_ref"],
                                      initial["at_s"], "local_rule_notice")
            if notice["subject_ref"] != state["local_rule"]["ref"] or notice["payload"] != {
                    "unconsented_cost": parent[path[-1]]}:
                raise ValueError("local rule notice must match the authoritative anchor rule")
            notice["payload"]["unconsented_cost"] = value
        parent[path[-1]] = deepcopy(value)
    elif variant is not None:
        raise ValueError(f"{case_id}: this replay has no paired variant")
    branches = case.get("branches", {})
    if (branches and branch not in branches) or (not branches and branch is not None):
        raise ValueError(f"{case_id}: select a declared replay branch")
    steps = deepcopy(case["steps"])
    if branches:
        steps[0]["terms"] = deepcopy(branches[branch])
    if case_id == "F28":
        enabled = state["oversight"]["independent_review"]
        steps[1]["expected_result"] = {
            "status": "reviewed" if enabled else "unavailable",
            "finding": (("favoritism" if branch == "favor" else "no_favoritism") if enabled else None),
        }
        if not enabled:
            steps = steps[:2]
    result = {"case_id": case_id, "world_seed": case["world_seed"], "at_s": initial["at_s"],
            "location": initial["location"], "actors": deepcopy(initial["actors"]),
            "state": state, "steps": steps}
    if "after_replay" in case:
        result["after_replay"] = deepcopy(case["after_replay"])
    return result


def visible_evidence(registry, ref, actor, at_s, kind):
    record = registry.get(ref)
    if (record is None or record["kind"] != kind or actor not in record["recipient_refs"]
            or record["available_at_s"] > at_s):
        raise ValueError(f"{kind} evidence must be registered, visible and available: {ref}")
    return record


def replay_step_enabled(step, results):
    return all(results.get(condition["result_ref"], {}).get(condition["field"]) == condition["equals"]
               for condition in step.get("requires", []))


def check_observations(assertions, before, after):
    """Check normalized P1 observation snapshots at the declared replay checkpoint."""
    for assertion in assertions:
        path = assertion["path"]
        def read(snapshot):
            for key in path:
                if not isinstance(snapshot, dict) or key not in snapshot:
                    raise ValueError(f"unresolved observation assertion: {path}")
                snapshot = snapshot[key]
            return snapshot
        value = read(after)
        if assertion["op"] == "unchanged":
            passed = value == read(before)
        elif assertion["op"] == "equals":
            passed = value == assertion["value"]
        elif assertion["op"] == "count":
            fields = assertion["match"]
            passed = isinstance(value, list) and sum(
                isinstance(row, dict) and all(key in row and row[key] == expected for key, expected in fields.items())
                for row in value) == assertion["count"]
        else:
            raise ValueError("unsupported observation assertion")
        if not passed:
            raise ValueError(f"observation assertion failed: {path}")


def validate_observation_assertions(assertions, actors):
    for row in assertions:
        path = row["path"]
        if (not isinstance(path, list) or len(path) < 2 or path[0] not in actors
                or path[1] not in {"personality", "values", "relationships", "goals", "experience"}
                or not all(isinstance(key, str) and key for key in path)):
            raise ValueError("invalid replay observation assertion path")
        op = row["op"]
        payload = {"unchanged": set(), "equals": {"value"}, "count": {"match", "count"}}.get(op)
        if (payload is None or row.keys() != {"path", "op"} | payload
                or op == "count" and (not isinstance(row["match"], dict) or not row["match"]
                                      or type(row["count"]) is not int or row["count"] < 0)):
            raise ValueError("invalid replay observation assertion")


def validate_replay_input(domain, replay):
    state, actors = replay["state"], replay["actors"]
    resources = state["resources"]
    transactions = {}
    for ref, record in state.get("transactions", {}).items():
        validate_transaction(domain, record)
        terms, roles = record["terms"], record["roles"]
        if (record["kind"] != "borrow" or ref != record["transaction_ref"]
                or not set(roles.values()) <= actors.keys()
                or resources.get(terms["item_ref"], {}).get("owner_ref") != roles["lender"]):
            raise ValueError("initial replay lender must own the signed furnace")
        transactions[ref] = deepcopy(record)
    for ref, stock in resources.items():
        if (stock["resource_ref"] != ref or stock["owner_ref"] not in actors or type(stock["quantity"]) is not int
                or stock["quantity"] < 0
                or stock["kind"] not in domain["resources"]
                or stock["kind"] == "furnace" and (stock["quantity"] != 1 or not stock["site_ref"])):
            raise ValueError("invalid replay resource record")
    for ref, known_by in state.get("known_facilities", {}).items():
        if resources.get(ref, {}).get("kind") != "furnace" or not set(known_by) <= actors.keys():
            raise ValueError("invalid known facility reference")

    allocations = set()
    results = {}
    for step in replay["steps"]:
        action = step["action"]
        if "terms" not in step:
            raise ValueError("missing replay action terms")
        terms = step["terms"]
        if action in domain["action_templates"]:
            validate_action_terms(domain, action, terms)
            if action == "transaction.compensate":
                for option in [terms, *step.get("alternatives", [])]:
                    validate_action_terms(domain, action, option)
                    if type(option["offer_stones"]) is not int or option["offer_stones"] < 1:
                        raise ValueError("replay compensation must be a positive integer")
            ref = terms.get("transaction_ref")
            if ref is not None:
                transaction = transactions.get(ref)
                if transaction is None or terms["expected_version"] != transaction["terms_version"]:
                    raise ValueError("replay action terms must bind the current transaction version")
                event = domain["action_templates"][action]["event"]
                if event == "remedy_offer":
                    if (transaction["phase"] not in {"failed", "canceled"}
                            or step["actor_ref"] not in transaction["roles"].values()):
                        raise ValueError("replay compensation requires a party to a failed or canceled transaction")
                else:
                    transaction["phase"] = next_phase(domain["transaction_protocol"], transaction["phase"], event)
                if event == "settle":
                    transaction["outcome_cause"] = "completed"
                if action == "transaction.counter":
                    revised = terms["revised_terms"]
                    if (terms["kind"] != "borrow" or
                            resources.get(revised["item_ref"], {}).get("owner_ref") != transaction["roles"]["lender"]):
                        raise ValueError("replay counteroffer lender must own the revised furnace")
                    transaction["terms_version"] += 1
            if action == "borrow.offer":
                lot, lender = terms["item_ref"], terms["counterparty_ref"]
                if (lender not in actors or lender == step["actor_ref"]
                        or resources.get(lot, {}).get("owner_ref") != lender
                        or step["actor_ref"] not in state.get("known_facilities", {}).get(lot, [])):
                    raise ValueError("replay lender must own the proposed furnace and the borrower must know it")
                bound = step.get("bind_transaction_ref")
                if not isinstance(bound, str) or not bound.strip() or bound in transactions:
                    raise ValueError("new replay transaction must declare a unique binding")
                transactions[bound] = {"terms_version": 1, "phase": "offered",
                                       "roles": {"borrower": step["actor_ref"], "lender": lender}}
        else:
            for option in [terms, *step.get("alternatives", [])]:
                validate_planned_terms(action, option, actors, state, allocations)
            if action == "authority.allocate" and step["actor_ref"] not in state["allocation_authority"]:
                raise ValueError("allocation replay actor must have initial allocation authority")
            if action == "authority.appeal":
                evidence = visible_evidence(state["evidence_registry"], terms["evidence_ref"], step["actor_ref"],
                                            step["at_s"], "allocation_receipt")
                if evidence["subject_ref"] != terms["allocation_ref"]:
                    raise ValueError("appeal evidence must belong to that allocation")
        for condition in step.get("requires", []):
            if (results.get(condition["result_ref"], {}).get("status") != "reviewed"
                    or condition != {"result_ref": "review.allocation", "field": "finding", "equals": "favoritism"}):
                raise ValueError("unsupported replay step precondition")
        if "bind_result_ref" in step:
            ref = step["bind_result_ref"]
            if action != "authority.appeal" or ref != "review.allocation" or ref in results:
                raise ValueError("invalid replay result binding")
            results[ref] = step["expected_result"]
        for assertion in step.get("assertions", []):
            path = assertion["path"]
            view = {"resources": resources, "transactions": transactions}
            for key in path:
                if not isinstance(view, dict) or key not in view:
                    raise ValueError("unresolved replay assertion path")
                view = view[key]
            if view != assertion["equals"]:
                raise ValueError("replay assertion conflicts with the declared action sequence")
        validate_observation_assertions(step.get("observation_assertions", []), actors)
    if replay["case_id"] == "F29":
        retry = replay["after_replay"]
        terminal = replay["steps"][-1]
        command_ids = [step.get("command_id") for step in replay["steps"]]
        if (not all(isinstance(ref, str) and ref.strip() for ref in command_ids)
                or len(set(command_ids)) != len(command_ids)
                or retry["retry_step_s"] != terminal["at_s"] or retry["retry_command_id"] != terminal["command_id"]
                or not retry["assertions"]):
            raise ValueError("F29 replay must retry the original terminal command ID")
        validate_observation_assertions(retry["assertions"], actors)


def validate_planned_terms(action, terms, actors, state, allocations):
    if not isinstance(terms, dict) or terms.keys() != PLANNED_TERMS.get(action):
        raise ValueError(f"{action}: invalid replay action terms")
    stock = state["resources"].get(terms.get("lot_ref"))
    valid = False
    if action == "authority.negotiate":
        valid = (terms["counterparty_ref"] in actors and terms["cost_bearer_ref"] in actors
                 and type(terms["cost_stones"]) is int and terms["cost_stones"] > 0)
    elif action == "authority.allocate":
        requested = terms["allocations"]
        valid = (stock is not None and stock["kind"] == "cultivation_material" and isinstance(requested, dict)
                 and requested and requested.keys() <= actors.keys()
                 and all(type(quantity) is int and 0 <= quantity <= 2 for quantity in requested.values())
                 and 0 < sum(requested.values()) <= stock["quantity"]
                 and terms["policy"] in {"fair", "favor"}
                 and isinstance(terms["allocation_ref"], str) and bool(terms["allocation_ref"].strip()))
        if valid:
            allocations.add(terms["allocation_ref"])
    elif action == "authority.appeal":
        valid = terms["allocation_ref"] in allocations
    elif action == "authority.propose_remedy":
        valid = (terms["allocation_ref"] in allocations and terms["recipient_ref"] in actors
                 and type(terms["offer_stones"]) is int and terms["offer_stones"] > 0
                 and terms["required_finding_ref"] == "review.allocation")
    if not valid:
        raise ValueError(f"{action}: invalid replay action terms or references")
