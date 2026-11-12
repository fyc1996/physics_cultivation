"""Formally registered P1 transaction extensions to the frozen P0 action vocabulary."""

from .contract import read_json
from .domain import validate_action_terms


CONTRACT = read_json("p1_transaction_actions.schema.json")
ACTION_TERMS = {key: spec for key, spec in CONTRACT["$defs"].items() if key.startswith("transaction.")}
REMEDY_VALID_FOR_S = CONTRACT["x-npc-remedy-valid-for-s"]
COOPERATION_SCOPE = CONTRACT["x-npc-cooperation"]


def is_transaction_action(domain, template):
    return isinstance(template, str) and (
        template in ACTION_TERMS or domain["action_templates"].get(template, {}).get("transaction_kind") is not None)


def validate_transaction_action(domain, template, terms, schema=None):
    if template not in ACTION_TERMS:
        validate_action_terms(domain, template, terms, schema)
        return
    rule = ACTION_TERMS[template]
    if not isinstance(terms, dict) or terms.keys() != rule["properties"].keys():
        raise ValueError("action terms do not match their template")
    for key, spec in rule["properties"].items():
        value = terms[key]
        kind = spec["type"]
        if kind == "boolean":
            valid = type(value) is bool
        elif kind == "integer":
            valid = type(value) is int and spec["minimum"] <= value <= spec["maximum"]
        else:
            valid = isinstance(value, str) and bool(value.strip())
        if not valid or "enum" in spec and value not in spec["enum"]:
            raise ValueError(f"invalid action term: {key}")
