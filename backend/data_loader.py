from __future__ import annotations

import json
import math
from pathlib import Path
import re
import sys
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "prototype" / "data"


class DataValidationError(ValueError):
    """Configuration error with a field path suitable for a startup message."""


def _fail(path: str, reason: str) -> None:
    raise DataValidationError(f"{path}: {reason}")


def _unique_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            _fail(key, "duplicate JSON key")
        result[key] = value
    return result


def load_json(name: str) -> dict[str, Any]:
    file_path = DATA_DIR / name
    try:
        return json.loads(
            file_path.read_text(encoding="utf-8"), object_pairs_hook=_unique_json_keys
        )
    except (OSError, UnicodeError, ValueError) as exc:
        raise DataValidationError(f"{name}: cannot load configuration: {exc}") from exc


def _number(row: dict[str, Any], field: str, path: str, *, positive: bool) -> None:
    value = row[field]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{path}.{field}", "must be a finite number (boolean is not a number)")
    try:
        finite = math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        _fail(f"{path}.{field}", "must be a finite number")
    if (positive and value <= 0) or (not positive and value < 0):
        _fail(f"{path}.{field}", "must be positive" if positive else "must be non-negative")


def _table(data: dict[str, Any], name: str, required: set[str]) -> dict[str, Any]:
    table = data.get(name)
    if not isinstance(table, dict) or not table:
        _fail(name, "must be a non-empty object")
    ids: set[str] = set()
    for label, row in table.items():
        path = f"{name}[{label!r}]"
        if not isinstance(label, str) or not label.strip():
            _fail(path, "display name must be a non-empty string")
        if not isinstance(row, dict):
            _fail(path, "must be an object")
        missing = required - row.keys()
        if missing:
            _fail(path, f"missing required fields: {', '.join(sorted(missing))}")
        stable_id = row["id"]
        if not isinstance(stable_id, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", stable_id):
            _fail(f"{path}.id", "must be a lowercase ASCII identifier")
        if stable_id in ids:
            _fail(f"{path}.id", f"duplicate id {stable_id!r}")
        ids.add(stable_id)
        if not isinstance(row["description"], str) or not row["description"].strip():
            _fail(f"{path}.description", "must be a non-empty string")
    return table


def validate_game_data(data: Any) -> None:
    """Validate loaded game tables without changing their display-name keys."""
    if not isinstance(data, dict):
        _fail("data", "must be an object")
    realms = _table(data, "realms", {
        "id", "order", "max_hp", "max_mp", "cultivation_required",
        "base_cultivation_rate", "next_realm", "description",
    })
    roots = _table(data, "spiritual_roots", {"id", "efficiency", "description"})
    if "凡人" not in realms:
        _fail("realms", "missing runtime fallback 凡人")
    if "未测" not in roots:
        _fail("spiritual_roots", "missing runtime fallback 未测")
    orders: set[int] = set()
    for label, row in realms.items():
        path = f"realms[{label!r}]"
        order = row["order"]
        if isinstance(order, bool) or not isinstance(order, int) or order < 0:
            _fail(f"{path}.order", "must be a non-negative integer")
        if order in orders:
            _fail(f"{path}.order", f"duplicate order {order}")
        orders.add(order)
        for field in ("max_hp", "cultivation_required"):
            _number(row, field, path, positive=True)
        for field in ("max_mp", "base_cultivation_rate"):
            _number(row, field, path, positive=False)
        target = row["next_realm"]
        if target is not None and (not isinstance(target, str) or not target.strip()):
            _fail(f"{path}.next_realm", "must be a display name or null")
        if "planned_next_realm" in row:
            planned = row["planned_next_realm"]
            if not isinstance(planned, str) or not planned.strip():
                _fail(f"{path}.planned_next_realm", "must be a non-empty display label")
            if target is not None:
                _fail(f"{path}.planned_next_realm", "allowed only when next_realm is null")
    for label, row in realms.items():
        target = row["next_realm"]
        if target is not None:
            path = f"realms[{label!r}].next_realm"
            if target not in realms:
                _fail(path, f"unknown realm {target!r}; planned labels do not create references")
            if realms[target]["order"] <= row["order"]:
                _fail(path, "must reference a realm with a higher order")
    for label, row in roots.items():
        _number(row, "efficiency", f"spiritual_roots[{label!r}]", positive=False)


def load_game_data() -> dict[str, dict[str, Any]]:
    data = {
        "realms": load_json("realms.json"),
        "spiritual_roots": load_json("spiritual_roots.json"),
    }
    validate_game_data(data)
    return data


def main() -> int:
    try:
        data = load_game_data()
    except DataValidationError as exc:
        print(f"Game data validation failed: {exc}", file=sys.stderr)
        return 1
    print(f"Game data valid: {len(data['realms'])} realms, {len(data['spiritual_roots'])} spiritual roots")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
