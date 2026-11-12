"""P0-02 validation and reference projection for actor-visible feature inputs."""

from dataclasses import dataclass
from hashlib import sha256
import json
from math import isfinite, log1p
from pathlib import Path

from .projection import method_summary, unique_goal_refs
from .schema_rules import prepared_conditions


DIRECTORY = Path(__file__).resolve().parents[1] / "contracts"
SOURCE_ALLOWLIST = frozenset("""
self_personality self_values self_morality own_resources self_goals self_emotions
self_experience self_commitments decision_context candidate_template candidate_terms
self_relationship visible_evidence rule_prior frozen_m1 candidate_value candidate_method
candidate_goal candidate_cost derived_mask goal_kind action_subtype action_conduct forecast_confidence
""".split())
GENERATED_SOURCES = {"derived_mask", "goal_kind", "action_subtype", "action_conduct", "forecast_confidence",
                     "candidate_method"}
VALUE_COUNT = 10


@dataclass(frozen=True)
class Vector:
    values: tuple
    applicable: tuple
    known: tuple


def read_json(name):
    return json.loads((DIRECTORY / name).read_text(encoding="utf-8"))


def load_contract():
    return read_json("mind_schema.json"), read_json("feature_manifest.json")


def validate_contract(mind, manifest):
    if mind["$id"] != manifest["mind_schema_id"]:
        raise ValueError("mind and feature versions disagree")
    if mind["$schema"] != "https://json-schema.org/draft/2020-12/schema":
        raise ValueError("unexpected mind schema dialect")
    if set(manifest["sources"]) != SOURCE_ALLOWLIST:
        raise ValueError("unexpected feature source in whitelist")
    for encoding in manifest["encodings"].values():
        operation = encoding["transform"]
        if operation not in {"center_100", "value_share", "identity", "boolean",
                             "scale_clip", "log_saturate", "relative_ratio"}:
            raise ValueError("unknown encoding transform")
        lower, upper = encoding["raw_range"]
        if (type(lower) not in (int, float) or not isfinite(lower)
                or (upper is not None and (type(upper) not in (int, float)
                                           or not isfinite(upper) or upper < lower))):
            raise ValueError("invalid raw encoding bounds")
        if operation in {"scale_clip", "log_saturate"}:
            scale = encoding["divisor"]
            if type(scale) not in (int, float) or not isfinite(scale) or scale <= 0 or lower < 0:
                raise ValueError("encoding scale must be positive on a nonnegative domain")

    vectors = manifest["vectors"]
    dimensions = {name: len(rows) for name, rows in vectors.items()}
    if set(dimensions) != {"state", "candidate"} or dimensions != manifest["network"]["feature_widths"]:
        raise ValueError("unexpected vector dimensions")
    for name, rows in vectors.items():
        used = set()
        for expected_index, row in enumerate(rows):
            if type(row["index"]) is not int or row["index"] != expected_index or row["name"] in used:
                raise ValueError("feature slot indexes or names are not unique and ordered")
            if row["source"] not in SOURCE_ALLOWLIST - {"frozen_m1"}:
                raise ValueError("feature source is outside the whitelist")
            if row["encoding"] not in manifest["encodings"]:
                raise ValueError("unknown feature encoding")
            if row["encoded_fill"] != 0:
                raise ValueError("missing features must use a neutral fill")
            if row.get("m0_override") and (row["source"], row["m0_override"]) != ("rule_prior", "frozen_m1"):
                raise ValueError("an M0 override must be a frozen M1 forecast")
            missing = row["missing"]
            if missing not in {"required", "optional", "derived"}:
                raise ValueError("unknown feature availability mode")
            if (row["source"] in GENERATED_SOURCES) != (missing == "derived"):
                raise ValueError("mask sources must be derived")
            if missing == "required":
                normalize(row["raw_default"], manifest["encodings"][row["encoding"]])
            elif row["source"] == "derived_mask":
                spec = row["derive"]
                if (row["encoding"] != "bit" or not spec["slots"]
                        or spec["kind"] not in {"any_known", "any_true"}
                        or not set(spec["slots"]) <= used):
                    raise ValueError("derived slot must use earlier feature slots")
            used.add(row["name"])
        groups = manifest["one_hot"][name] + manifest["optional_one_hot"][name]
        if any(len(group) < 2 or not set(group) <= used for group in groups):
            raise ValueError("invalid one-hot group")

    state = vectors["state"]
    for source, start, end, encoding in (("personality", 0, 15, "personality"),
                                         ("values", 15, 25, "value_share")):
        fields = mind["$defs"][source]["properties"]
        if (list(fields) != [slot["field"] for slot in state[start:end]]
                or any(slot["source"] != f"self_{source}" or slot["encoding"] != encoding
                       for slot in state[start:end])
                or any(field != {"type": "integer", "minimum": 0, "maximum": 100} for field in fields.values())):
            raise ValueError(f"{source} slots do not match the mind schema")
    validate_alignment(mind, manifest, dimensions)
    return dimensions


def feature_fields(rows):
    fields, required = {}, {}
    for row in rows:
        if row["missing"] != "derived":
            source = row["source"]
            fields.setdefault(source, {})[row["field"]] = row["encoding"]
            required.setdefault(source, [])
            if row["missing"] == "required":
                required[source].append(row["field"])
    return fields, required


def raw_field_schema(spec):
    if spec["transform"] == "boolean":
        return {"type": "boolean"}
    integer = spec["unit"] in {"trait_points", "value_points", "count", "game_seconds", "spirit_stones"}
    lower, upper = spec["raw_range"]
    schema = {"type": "integer" if integer else "number", "minimum": lower}
    if upper is not None:
        schema["maximum"] = upper
    return schema


def validate_alignment(mind, manifest, dimensions):
    metadata = mind["x-feature-contract"]
    for vector, rows in manifest["vectors"].items():
        fields, required = feature_fields(rows)
        declared = metadata["prepared_feature_sources"][vector]
        if set(fields) != set(declared):
            raise ValueError(f"{vector} sources do not match the mind schema")
        prepared = mind["$defs"][f"prepared_{vector}"]
        if prepared.get("allOf") != prepared_conditions(manifest, vector):
            raise ValueError(f"prepared {vector} conditions do not match the encoder contract")
        sources = set(declared) | ({"frozen_m1"} if vector == "candidate" else set())
        if (prepared["additionalProperties"] or set(prepared["properties"]) != sources
                or set(prepared["required"]) != {source for source in required if required[source]}):
            raise ValueError(f"prepared {vector} JSON Schema is outside the feature whitelist")
        for source, record in declared.items():
            if record["properties"] != fields[source] or record["required"] != required[source]:
                raise ValueError(f"{source} fields do not match the mind schema")
            typed = prepared["properties"][source]
            expected = {}
            for field, encoding in fields[source].items():
                shape = raw_field_schema(manifest["encodings"][encoding])
                expected[field] = shape if field in required[source] else {"anyOf": [shape, {"type": "null"}]}
            for key, ref in record.get("metadata", {}).items():
                expected[key] = ({"anyOf": [{"$ref": ref}, {"type": "null"}]} if key == "method_coefficients"
                                 else {"$ref": ref})
            expected_required = required[source] + (["subtype"] if source == "candidate_template" else [])
            if (typed["additionalProperties"] or typed["properties"] != expected
                    or typed["required"] != expected_required):
                raise ValueError(f"prepared {source} types or required fields differ")
            for ref in [*record.get("metadata", {}).values(), *([record["raw_schema_ref"]] if "raw_schema_ref" in record else [])]:
                record_type = mind
                try:
                    for part in ref.removeprefix("#/").split("/"):
                        record_type = record_type[part]
                except (KeyError, TypeError) as exc:
                    raise ValueError(f"unknown mind schema reference: {ref}") from exc

    kinds = mind["$defs"]["goal"]["properties"]["kind"]["enum"]
    goal_slots = [r for r in manifest["vectors"]["state"] if r["source"] == "goal_kind"]
    if [(r["field"], r["category"]) for r in goal_slots] != [
        (f"goal{i}.kind", kind) for i in range(1, 5) for kind in kinds
    ]:
        raise ValueError("goal types do not match the mind schema")
    methods = manifest["method_groups"]
    if mind["$defs"]["prepared_candidate_m1"] != {
        "allOf": [{"$ref": "#/$defs/prepared_candidate"}, {"not": {"required": ["frozen_m1"]}}],
    }:
        raise ValueError("M1 input schema must reject frozen forecasts")
    coefficients = mind["$defs"]["method_coefficients"]["properties"]
    personality = mind["$defs"]["personality"]["properties"]
    if (methods != metadata["method_coefficients"]
            or [trait for group in methods.values() for trait in group] != list(personality)
            or list(coefficients) != list(personality)
            or any(spec != {"type": "number", "minimum": -1, "maximum": 1} for spec in coefficients.values())
            or mind["$defs"]["method_coefficients"]["required"] != list(personality)):
        raise ValueError("full personality method coefficients do not match the mind schema")

    registry = manifest["action_subtypes"]
    candidates = manifest["vectors"]["candidate"]
    subtype = [r["category"] for r in candidates if r["source"] == "action_subtype"]
    conduct = {r["category"] for r in candidates if r["source"] == "action_conduct"}
    outcomes = {r["field"] for r in candidates if r["source"] == "rule_prior"}
    for row in candidates:
        if row["source"] == "rule_prior" and row.get("m0_override") != "frozen_m1":
            raise ValueError("rule prior must declare the M0 forecast override")
        if row["name"].startswith("estimate_known."):
            expected = "estimate." + row["name"].split(".", 1)[1]
            if row["derive"] != {"kind": "any_known", "slots": [expected]}:
                raise ValueError("outcome known mask must reference its own estimate")
    families = {r["field"] for r in candidates[:12]}
    if (subtype != list(registry) or subtype != mind["$defs"]["action_subtype"]["enum"]
            or {entry["family"] for entry in registry.values()} != families
            or any(not set(entry["conduct"]) <= conduct or not set(entry["outcomes"]) <= outcomes
                   for entry in registry.values())):
        raise ValueError("action subtype registry does not match candidate slots")
    bound_harm = next((r for r in candidates if r["name"] == "conduct.third_party_harm"), {})
    if (bound_harm.get("effect_ref") != "cost.transferred_harm"
            or any("third_party_harm" in entry["conduct"] for entry in registry.values())):
        raise ValueError("third-party harm must be bound to the specific candidate effect")
    if [r["field"] for r in candidates if r["source"] == "forecast_confidence"] != [
        r["field"] for r in candidates if r["source"] == "rule_prior"
    ]:
        raise ValueError("forecast confidence slots do not match outcome heads")
    prediction_fields = mind["$defs"]["frozen_forecast"]["properties"]["predictions"]
    if prediction_fields["additionalProperties"] or set(prediction_fields["properties"]) != outcomes:
        raise ValueError("frozen forecast JSON Schema heads do not match the feature manifest")
    for name, head in prediction_fields["properties"].items():
        shape = raw_field_schema(manifest["encodings"][metadata["prepared_feature_sources"]["candidate"]
                                                      ["rule_prior"]["properties"][name]])
        confidence = {"type": "number", "minimum": 0, "maximum": 1}
        if (head["additionalProperties"] or set(head["required"]) != {"value", "confidence"}
                or head["properties"] != {
                    "value": {"anyOf": [shape, {"type": "null"}]},
                    "confidence": {"anyOf": [confidence, {"type": "null"}]},
                }):
            raise ValueError("frozen forecast value or confidence type differs")
    if set(mind["$defs"]["frozen_forecast"]["required"]) != {
        "feature_version", "calibration_id", "checkpoint_sha256", "subtype", "as_of_s",
        "observation_id", "candidate_id", "predictions",
    }:
        raise ValueError("frozen forecast scope metadata differs")

    spec = manifest["network"]
    tensors = {name: 3 * width for name, width in dimensions.items()}
    if (spec["tensor_widths"] != tensors
            or spec["join"] != "actor,candidate,actor*candidate"
            or manifest["sidecar_masks"]["tensor_order"] != ["values", "applicable", "known"]
            or spec["heads"] != {"M0": 1, "M1": len(outcomes)}
            or spec["parameter_count"] != {
                key: parameter_count(spec, tensors, count) for key, count in spec["heads"].items()
            }):
        raise ValueError("network widths, heads or parameter counts do not match feature slots")


def parameter_count(spec, tensors, outputs):
    a1, a2 = spec["actor_hidden"]
    c1, c2 = spec["candidate_hidden"]
    j1, j2 = spec["joint_hidden"]
    if a2 != c2:
        raise ValueError("tower output widths must match for elementwise interaction")
    layers = ((tensors["state"], a1), (a1, a2), (tensors["candidate"], c1), (c1, c2),
              (a2 + c2 + a2, j1), (j1, j2), (j2, outputs))
    return sum((width + 1) * height for width, height in layers)


def normalize(value, encoding, value_total=0):
    operation = encoding["transform"]
    if operation == "boolean":
        if type(value) is not bool:
            raise ValueError("boolean feature requires true or false")
        return float(value)

    if type(value) not in (int, float) or (type(value) is float and not isfinite(value)):
        raise ValueError("feature must be a finite number")
    lower, upper = encoding["raw_range"]
    if value < lower or (upper is not None and value > upper):
        raise ValueError("feature outside the declared range")
    if (encoding["unit"] in {"trait_points", "value_points", "count", "game_seconds", "spirit_stones"}
            and type(value) is float and not value.is_integer()):
        raise ValueError("feature requires an integer in its declared unit")
    if operation == "center_100":
        return (value - 50) / 50
    if operation == "value_share":
        return value / value_total if value_total else 1 / VALUE_COUNT
    if operation == "scale_clip":
        return min(value, encoding["divisor"]) / encoding["divisor"]
    if operation == "log_saturate":
        distance = log1p(value / encoding["divisor"])
        return distance / (1 + distance)
    if operation == "relative_ratio":
        return value / (1 + value)
    if operation == "identity":
        return float(value)
    raise ValueError("unknown encoding transform")


def forecast_values(envelope, manifest, subtype, applicable, prior_encodings, calibrations,
                    observed_at_s, observation_id, candidate_id):
    fields = {"feature_version", "calibration_id", "checkpoint_sha256", "subtype", "as_of_s",
              "observation_id", "candidate_id", "predictions"}
    if not isinstance(envelope, dict) or set(envelope) != fields:
        raise ValueError("input outside frozen forecast whitelist")
    if (any(type(envelope[key]) is not str or not envelope[key] for key in fields - {"predictions", "as_of_s"})
            or type(envelope["as_of_s"]) not in (int, float) or not 0 <= envelope["as_of_s"] <= 2**63 - 1
            or (type(envelope["as_of_s"]) is float and not envelope["as_of_s"].is_integer())
            or not isinstance(envelope["predictions"], dict)
            or len(envelope["checkpoint_sha256"]) != 64
            or any(c not in "0123456789abcdef" for c in envelope["checkpoint_sha256"])):
        raise ValueError("invalid frozen forecast metadata")
    for head, cell in envelope["predictions"].items():
        if head not in prior_encodings or not isinstance(cell, dict) or set(cell) != {"value", "confidence"}:
            raise ValueError("input outside frozen forecast whitelist")
        if cell["value"] is not None:
            normalize(cell["value"], prior_encodings[head])
        if cell["confidence"] is not None:
            normalize(cell["confidence"], manifest["encodings"]["unit"])
    if (envelope["feature_version"] != manifest["schema_version"] or envelope["subtype"] != subtype
            or type(observed_at_s) is not int or envelope["as_of_s"] != observed_at_s
            or envelope["observation_id"] != observation_id or envelope["candidate_id"] != candidate_id):
        return {}

    calibration = calibrations.get(envelope["calibration_id"], {})
    if calibration.get("checkpoint_sha256") != envelope["checkpoint_sha256"]:
        return {}
    thresholds = calibration.get("thresholds", {}).get(subtype, {})
    approved = {}
    for head, cell in envelope["predictions"].items():
        if head in applicable and head in thresholds and cell["value"] is not None and cell["confidence"] is not None:
            threshold = normalize(thresholds[head], manifest["encodings"]["unit"])
            if cell["confidence"] >= threshold:
                approved[head] = cell
    return approved


def encode(manifest, vector, inputs, *, model="M0", calibrations=None,
           observed_at_s=None, observation_id=None, candidate_id=None, goal_slot_refs=None):
    """Project one prepared actor-visible record. Collection of these facts belongs to P1."""
    if model not in {"M0", "M1"}:
        raise ValueError("model must be M0 or M1")
    rows = manifest["vectors"][vector]
    encodings = manifest["encodings"]
    whitelist, _ = feature_fields(rows)
    supplied = dict(inputs)
    forecast = supplied.pop("frozen_m1", None)
    registry = manifest["action_subtypes"]
    subtype = None
    applicable_heads = set()
    method = {}
    method_applicable = False
    if vector == "candidate":
        template = supplied.get("candidate_template")
        subtype = template.get("subtype") if isinstance(template, dict) else None
        if not isinstance(subtype, str) or subtype not in registry:
            raise ValueError("candidate subtype must be registered")
        method_applicable = "method_coefficients" in template
        if template.get("method_coefficients") is not None:
            if not isinstance(template["method_coefficients"], dict):
                raise ValueError("method coefficients must be a named record")
            method = method_summary(manifest["method_groups"], template["method_coefficients"])
        supplied["candidate_template"] = {
            key: value for key, value in template.items() if key not in {"subtype", "method_coefficients"}
        }
        applicable_heads = set(registry[subtype]["outcomes"])
        candidate_goals = supplied.get("candidate_goal")
        if isinstance(candidate_goals, dict):
            impacts = set(candidate_goals) & {"goal1", "goal2", "goal3", "goal4"}
            if impacts or "goal_refs" in candidate_goals:
                refs = candidate_goals.get("goal_refs")
                if (not isinstance(refs, (list, tuple)) or goal_slot_refs is None
                        or len(refs) != 4 or tuple(refs) != tuple(goal_slot_refs)
                        or any(ref is not None and (type(ref) is not str or not ref) for ref in refs)
                        or any(refs[int(field[-1]) - 1] is None for field in impacts)):
                    raise ValueError("candidate goal effects do not match the current actor goal slots")
                unique_goal_refs(refs)
            supplied["candidate_goal"] = {key: value for key, value in candidate_goals.items() if key != "goal_refs"}
    if "frozen_m1" in inputs and (vector != "candidate" or model != "M0" or forecast is None):
        raise ValueError(f"input outside {model} feature whitelist: frozen_m1")

    goal_kinds = {}
    if vector == "state" and isinstance(supplied.get("self_goals"), dict):
        goals = supplied["self_goals"]
        supported = {row["category"] for row in rows if row["source"] == "goal_kind"}
        for i in range(1, 5):
            field = f"goal{i}.kind"
            present = goals.get(f"goal{i}.present")
            members = {key for key in goals if key.startswith(f"goal{i}.") and key != f"goal{i}.present"}
            kind = goals.get(field)
            if present is True:
                if not isinstance(kind, str) or kind not in supported:
                    raise ValueError(f"required goal kind missing or invalid: {field}")
                goal_kinds[field] = kind
            elif members:
                raise ValueError(f"goal fields are inapplicable: {field}")
        supplied["self_goals"] = {key: value for key, value in goals.items() if key not in goal_kinds}

    for source, fields in supplied.items():
        if not isinstance(fields, dict) or source not in whitelist or not fields.keys() <= whitelist[source].keys():
            raise ValueError(f"input outside {model} feature whitelist: {source}")
        for field, value in fields.items():
            if value is not None:
                normalize(value, encodings[whitelist[source][field]])
    if not supplied.get("rule_prior", {}).keys() <= applicable_heads:
        raise ValueError("rule prior head is not applicable to candidate subtype")

    forecasts = {}
    if forecast is not None:
        forecasts = forecast_values(
            forecast, manifest, subtype, applicable_heads,
            {key: encodings[value] for key, value in whitelist["rule_prior"].items()},
            calibrations or {}, observed_at_s, observation_id, candidate_id,
        )
    value_total = sum(v for v in supplied.get("self_values", {}).values() if v is not None)
    names = {}
    for row in rows:
        source, field = row["source"], row["field"]
        if source == "derived_mask":
            dependencies = [names[key] for key in row["derive"]["slots"]]
            active = (any(entry[2] for entry in dependencies) if row["derive"]["kind"] == "any_known"
                      else any(entry[2] and entry[0] == 1 for entry in dependencies))
            names[row["name"]] = (float(active), True, True)
            continue
        if source == "goal_kind":
            kind = goal_kinds.get(field)
            names[row["name"]] = (float(kind == row["category"]), kind is not None, kind is not None)
            continue
        if source == "action_subtype":
            names[row["name"]] = (float(subtype == row["category"]), True, True)
            continue
        if source == "action_conduct":
            if "effect_ref" in row:
                value, applicable, known = names[row["effect_ref"]]
                names[row["name"]] = (float(known and value > 0), applicable, known)
            else:
                names[row["name"]] = (float(row["category"] in registry[subtype]["conduct"]), True, True)
            continue
        if source == "candidate_method":
            names[row["name"]] = (method.get(field, 0.), method_applicable, field in method)
            continue
        if source == "forecast_confidence":
            known = field in forecasts
            names[row["name"]] = (
                forecasts[field]["confidence"] if known else 0., model == "M0" and field in applicable_heads, known,
            )
            continue

        fields = supplied.get(source, {})
        raw = fields.get(field)
        applicable = field in applicable_heads if source == "rule_prior" else field in fields
        if row.get("m0_override") == "frozen_m1" and field in forecasts:
            raw = forecasts[field]["value"]
        if row["missing"] == "required" and raw is None:
            raise ValueError(f"required feature missing: {row['name']}")
        value = row["encoded_fill"] if raw is None else normalize(raw, encodings[row["encoding"]], value_total)
        names[row["name"]] = (value, applicable, raw is not None)

    for group in manifest["one_hot"][vector]:
        if sum(names[name][0] for name in group) != 1:
            raise ValueError(f"expected exactly one active flag in {group}")
    if subtype is not None and not names["action." + registry[subtype]["family"]][0]:
        raise ValueError("candidate family does not match its subtype")
    for group in manifest["optional_one_hot"][vector]:
        if any(names[name][2] for name in group):
            if sum(names[name][0] for name in group) != 1:
                raise ValueError(f"expected exactly one active flag when known in {group}")
            for name in group:
                names[name] = (names[name][0], True, True)
    columns = zip(*names.values(), strict=True)
    return Vector(*(tuple(column) for column in columns))


def verification():
    mind, manifest = load_contract()
    return {
        "mind_schema": mind["$id"],
        "feature_schema": manifest["schema_version"],
        "dimensions": validate_contract(mind, manifest),
        "sha256": {name: sha256((DIRECTORY / name).read_bytes()).hexdigest()
                   for name in ("mind_schema.json", "feature_manifest.json")},
    }
