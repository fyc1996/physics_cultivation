#!/usr/bin/env python3
"""Dependency-free, append-only asset registry for the art pipeline."""
from __future__ import annotations
import argparse, json, re, sys
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REGISTRY = REPO_ROOT / "art" / "manifests" / "asset_registry.jsonl"
ASSET_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{2,63}$")
STATUSES = ("REQUESTED", "CONCEPT_READY", "CONCEPT_APPROVED", "MODEL_READY", "PROCESSING", "QA_PASSED", "HUMAN_APPROVED", "UE_IMPORTED", "IN_GAME_VERIFIED", "NEEDS_REVISION", "REJECTED", "FAILED")
TRANSITIONS = {
    "REQUESTED": {"CONCEPT_READY", "NEEDS_REVISION", "REJECTED", "FAILED"},
    "CONCEPT_READY": {"CONCEPT_APPROVED", "NEEDS_REVISION", "REJECTED", "FAILED"},
    "CONCEPT_APPROVED": {"MODEL_READY", "NEEDS_REVISION", "FAILED"},
    "MODEL_READY": {"PROCESSING", "NEEDS_REVISION", "FAILED"},
    "PROCESSING": {"QA_PASSED", "NEEDS_REVISION", "FAILED"},
    "QA_PASSED": {"HUMAN_APPROVED", "NEEDS_REVISION", "REJECTED"},
    "HUMAN_APPROVED": {"UE_IMPORTED", "IN_GAME_VERIFIED", "NEEDS_REVISION"},
    "UE_IMPORTED": {"IN_GAME_VERIFIED", "NEEDS_REVISION"},
    "IN_GAME_VERIFIED": {"NEEDS_REVISION"},
    "NEEDS_REVISION": {"CONCEPT_READY", "MODEL_READY", "PROCESSING", "REJECTED", "FAILED"},
    "FAILED": {"REQUESTED", "CONCEPT_READY", "MODEL_READY", "PROCESSING"},
    "REJECTED": set(),
}

class PipelineError(Exception):
    """Expected registry or validation error."""

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

def validate_asset_id(asset_id: str) -> str:
    if not ASSET_ID_RE.fullmatch(asset_id):
        raise PipelineError("asset_id must be 3-64 characters using uppercase letters, digits, '_' or '-'; it must start with a letter or digit")
    return asset_id

def read_snapshots(registry: Path) -> list[dict[str, Any]]:
    if not registry.exists():
        return []
    snapshots = []
    with registry.open("r", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, start=1):
            if not raw.strip():
                continue
            try:
                item = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise PipelineError(f"invalid JSONL at {registry}:{line_number}: {exc}") from exc
            if not isinstance(item, dict) or "asset_id" not in item:
                raise PipelineError(f"invalid registry record at line {line_number}: asset_id is required")
            snapshots.append(item)
    return snapshots

def latest_records(registry: Path) -> dict[str, dict[str, Any]]:
    latest = {}
    for item in read_snapshots(registry):
        latest[item["asset_id"]] = item
    return latest

def append_snapshot(registry: Path, record: dict[str, Any]) -> None:
    registry.parent.mkdir(parents=True, exist_ok=True)
    with registry.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        handle.flush()

def create_asset(args: argparse.Namespace, registry: Path) -> dict[str, Any]:
    asset_id = validate_asset_id(args.asset_id)
    if asset_id in latest_records(registry):
        raise PipelineError(f"asset already exists: {asset_id}")
    dimensions = list(args.dimensions_cm) if args.dimensions_cm else None
    if dimensions and any(value <= 0 for value in dimensions):
        raise PipelineError("dimensions must all be greater than zero")
    timestamp = utc_now()
    record = {
        "schema_version": 1, "asset_id": asset_id, "name": args.name,
        "category": args.category, "asset_type": args.asset_type,
        "style_version": args.style_version, "status": "REQUESTED", "revision": 1,
        "created_at": timestamp, "updated_at": timestamp, "dimensions_cm": dimensions,
        "references": list(args.reference or []),
        "source": {"concept": None, "model": None},
        "output": {"blend": None, "fbx": None, "preview": None, "report": None},
        "review": {"approved": False, "notes": ""},
        "history": [{"status": "REQUESTED", "at": timestamp, "note": "asset created"}],
    }
    append_snapshot(registry, record)
    return record

def transition_asset(asset_id: str, new_status: str, note: str, registry: Path) -> dict[str, Any]:
    validate_asset_id(asset_id)
    if new_status not in STATUSES:
        raise PipelineError(f"unknown status: {new_status}")
    current = latest_records(registry).get(asset_id)
    if current is None:
        raise PipelineError(f"asset not found: {asset_id}")
    old_status = current["status"]
    allowed = TRANSITIONS.get(old_status, set())
    if new_status not in allowed:
        choices = ", ".join(sorted(allowed)) or "(none; terminal state)"
        raise PipelineError(f"invalid transition {old_status} -> {new_status}; allowed: {choices}")
    updated = deepcopy(current)
    timestamp = utc_now()
    updated["revision"] = int(current.get("revision", 0)) + 1
    updated["updated_at"] = timestamp
    updated["status"] = new_status
    updated.setdefault("history", []).append({"status": new_status, "at": timestamp, "note": note})
    if new_status == "HUMAN_APPROVED":
        updated.setdefault("review", {})["approved"] = True
        updated["review"]["notes"] = note
    elif new_status in {"NEEDS_REVISION", "REJECTED"}:
        updated.setdefault("review", {})["approved"] = False
        updated["review"]["notes"] = note
    append_snapshot(registry, updated)
    return updated

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage AI game-art asset tasks.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="JSONL registry path")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="create the registry file if it does not exist")
    create = sub.add_parser("create", help="register a new asset")
    create.add_argument("--asset-id", required=True)
    create.add_argument("--name", required=True)
    create.add_argument("--category", required=True)
    create.add_argument("--asset-type", required=True)
    create.add_argument("--style-version", default="PC-XIANXIA-SEMI-REALISTIC-V1")
    create.add_argument("--dimensions-cm", nargs=3, type=float, metavar=("X", "Y", "Z"))
    create.add_argument("--reference", action="append", help="repository-relative reference path; repeatable")
    listing = sub.add_parser("list", help="list the latest snapshot for each asset")
    listing.add_argument("--status", choices=STATUSES)
    show = sub.add_parser("show", help="show one asset record")
    show.add_argument("asset_id")
    transition = sub.add_parser("transition", help="move an asset to an allowed next state")
    transition.add_argument("asset_id")
    transition.add_argument("status", choices=STATUSES)
    transition.add_argument("--note", default="")
    return parser

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    registry = args.registry.expanduser().resolve()
    try:
        if args.command == "init":
            registry.parent.mkdir(parents=True, exist_ok=True)
            registry.touch(exist_ok=True)
            print(f"registry ready: {registry}")
            return 0
        if args.command == "create":
            print(json.dumps(create_asset(args, registry), ensure_ascii=False, indent=2))
            return 0
        if args.command == "list":
            records = latest_records(registry)
            selected = [r for r in records.values() if not args.status or r["status"] == args.status]
            for item in sorted(selected, key=lambda row: row["asset_id"]):
                print(f"{item['asset_id']}\t{item['status']}\t{item.get('name', '')}")
            print(f"total: {len(selected)}")
            return 0
        if args.command == "show":
            record = latest_records(registry).get(args.asset_id)
            if record is None:
                raise PipelineError(f"asset not found: {args.asset_id}")
            print(json.dumps(record, ensure_ascii=False, indent=2))
            return 0
        if args.command == "transition":
            print(json.dumps(transition_asset(args.asset_id, args.status, args.note, registry), ensure_ascii=False, indent=2))
            return 0
        parser.error("unknown command")
    except PipelineError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"I/O error: {exc}", file=sys.stderr)
        return 3
    return 1

if __name__ == "__main__":
    raise SystemExit(main())
