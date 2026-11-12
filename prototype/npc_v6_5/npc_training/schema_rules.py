"""JSON Schema conditions for the prepared feature records."""

def absent(keys):
    return {"not": {"anyOf": [{"required": [key]} for key in keys]}}


def has_value(field, value):
    return {"required": [field], "properties": {field: {"const": value}}}


def within(source, rule):
    return {"properties": {source: rule}}


def prepared_conditions(manifest, vector):
    names = {row["name"]: row for row in manifest["vectors"][vector]}
    rules = []
    for group in manifest["one_hot"][vector] + manifest["optional_one_hot"][vector]:
        rows = [names[name] for name in group]
        keys = [row["field"] for row in rows]
        alternatives = [has_value(key, True) for key in keys]
        if group in manifest["optional_one_hot"][vector]:
            alternatives.append({"properties": {key: {"type": "null"} for key in keys}})
        rules.append(within(rows[0]["source"], {"oneOf": alternatives}))
    if vector == "state":
        goal_fields = within("self_goals", {"allOf": [
            {"if": has_value(f"goal{i}.present", True), "then": {"required": [f"goal{i}.kind"]},
             "else": absent([f"goal{i}.{key}" for key in (
                 "kind", "priority", "progress", "urgency", "attainability", "reservation_fraction"
             )])} for i in range(1, 5)
        ]})
        return [*rules, goal_fields]

    prior_heads = {row["field"] for row in names.values() if row["source"] == "rule_prior"}
    for subtype, entry in manifest["action_subtypes"].items():
        unsupported = sorted(prior_heads - set(entry["outcomes"]))
        then = within("candidate_template", has_value(entry["family"], True))
        if unsupported:
            then["properties"]["rule_prior"] = absent(unsupported)
        rules.append({"if": within("candidate_template", has_value("subtype", subtype)), "then": then})
    rules.append(within("candidate_goal", {"allOf": [
        {"if": {"required": [f"goal{i}"]}, "then": {
            "required": ["goal_refs"],
            "properties": {"goal_refs": {"prefixItems": [{}] * (i - 1) + [{"type": "string"}]}},
        }} for i in range(1, 5)
    ]}))
    return rules
