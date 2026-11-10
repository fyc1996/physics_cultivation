"""Procedural three-tier wooden market display shelf for Blender 5.2.

Reuses the proven closed-timber construction and longitudinal UV helpers from
the wooden-crate generator. The shelf is an open-front display unit with
three plank decks, four corner uprights, framed shelf supports, a rear X
brace and two side diagonals. No paid services or external assets are used.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import bpy
import bmesh

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from generate_wood_crate import add_diagonal_brace, add_timber

PROFILE_PATH = SCRIPT_DIR.parent / "config" / "wood_shelf_profiles.json"


def parse_args():
    raw = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Blender wooden market shelf prototype")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--asset-id", required=True)
    parser.add_argument("--shelf-type", choices=("market_display",), default="market_display")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--checkpoint-file", type=Path)
    return parser.parse_args(raw)


def load_profile(shelf_type):
    payload = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1:
        raise ValueError("Unsupported wood shelf profile schema")
    profile = payload["profiles"][shelf_type]
    if not profile["enabled_for_pilot"]:
        raise ValueError("Wood shelf profile is disabled")
    width, depth, height = profile["target_dimensions_cm"]
    post = profile["corner_post_cm"]
    shelf_thickness = profile["shelf_thickness_cm"]
    levels = profile["shelf_levels_cm"]
    board_count = profile["boards_per_shelf"]
    gap = profile["shelf_gap_cm"]
    rail_width = profile["support_rail_width_cm"]
    rail_height = profile["support_rail_height_cm"]
    brace_width = profile["brace_width_cm"]
    brace_depth = profile["brace_depth_cm"]
    if min(width, depth, height, post, shelf_thickness, rail_width,
           rail_height, brace_width, brace_depth) <= 0:
        raise ValueError("Wood shelf dimensions must be positive")
    if len(levels) != 3 or sorted(levels) != levels:
        raise ValueError("Market display shelf requires three ascending shelf levels")
    if board_count < 2 or not (0.1 <= gap <= 2.0):
        raise ValueError("Invalid shelf board subdivisions")
    if post * 2 >= min(width, depth) * 0.5:
        raise ValueError("Shelf uprights cannot fit within the profile")
    if shelf_thickness >= rail_height or rail_width >= post:
        raise ValueError("Shelf boards or rails cannot fit the upright frame")
    if any(level <= shelf_thickness + rail_height or
           level >= height - rail_height for level in levels):
        raise ValueError("Shelf level collides with bottom or top frame")
    inner_depth = depth - 2 * post
    board_depth = (inner_depth - (board_count - 1) * gap) / board_count
    if board_depth <= shelf_thickness:
        raise ValueError("Shelf boards are too narrow for the chosen depth")
    for key in ("back_brace_bottom_cm", "side_brace_bottom_cm"):
        if profile[key] <= brace_width:
            raise ValueError("Brace bottom is too close to the floor")
    if profile["back_brace_top_cm"] >= height - brace_width:
        raise ValueError("Rear brace top collides with top frame")
    if profile["side_brace_top_cm"] <= profile["side_brace_bottom_cm"] + brace_width * 2:
        raise ValueError("Side brace is too short")
    if not (1 <= brace_depth < rail_width and 2 <= brace_width <= post):
        raise ValueError("Brace cross-section cannot fit the frame")
    if profile["edge_bevel_cm"] <= 0:
        raise ValueError("Shelf edge bevel must be positive")
    return profile


def generate_shelf(profile, seed, checkpoint):
    checkpoint("GEOMETRY_BEGIN")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    rng = random.Random(seed)

    width, depth, height = [v / 100.0 for v in profile["target_dimensions_cm"]]
    post = profile["corner_post_cm"] / 100.0
    shelf_thickness = profile["shelf_thickness_cm"] / 100.0
    levels = [v / 100.0 for v in profile["shelf_levels_cm"]]
    board_count = profile["boards_per_shelf"]
    gap = profile["shelf_gap_cm"] / 100.0
    rail_width = profile["support_rail_width_cm"] / 100.0
    rail_height = profile["support_rail_height_cm"] / 100.0
    brace_width = profile["brace_width_cm"] / 100.0
    brace_depth = profile["brace_depth_cm"] / 100.0
    bevel = profile["edge_bevel_cm"] / 100.0
    inner_width = width - 2 * post
    inner_depth = depth - 2 * post
    rail_length_x = inner_width + 0.012
    rail_length_y = inner_depth + 0.012
    rail_x = width / 2 - post - rail_width / 2
    rail_y = depth / 2 - post - rail_width / 2
    solids = []
    counts = {"uprights": 0, "shelf_support_rails": 0,
              "shelf_boards": 0, "top_frame_rails": 0, "braces": 0}

    def add_part(name, center, dimensions, grain_axis):
        obj = add_timber(name, center, dimensions, grain_axis,
                         rng.randrange(4), bevel)
        solids.append(obj)
        return obj

    # Four continuous uprights define the exact outer bounds and keep the
    # shelf open at the front for merchandise and NPC interaction.
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_part(
                "Corner_Upright",
                (sx * (width - post) / 2,
                 sy * (depth - post) / 2, height / 2),
                (post, post, height), "Z",
            )
            counts["uprights"] += 1
    checkpoint("UPRIGHTS_DONE")

    # A simple four-sided top tie frame makes the posts read as one piece
    # of traditional joinery rather than four unrelated sticks.
    top_z = height - rail_height / 2
    for sy in (-1, 1):
        add_part(
            "Top_Frame_Front_Back",
            (0, sy * rail_y, top_z),
            (rail_length_x, rail_width, rail_height), "X",
        )
        counts["top_frame_rails"] += 1
    for sx in (-1, 1):
        add_part(
            "Top_Frame_Sides",
            (sx * rail_x, 0, top_z),
            (rail_width, rail_length_y, rail_height), "Y",
        )
        counts["top_frame_rails"] += 1
    checkpoint("TOP_FRAME_DONE")

    # Each deck is three real boards laid front-to-back. Four rails under
    # each deck carry the load while keeping all timber shells closed.
    board_depth = (inner_depth - (board_count - 1) * gap) / board_count
    for shelf_index, shelf_top in enumerate(levels):
        rail_z = shelf_top - shelf_thickness - rail_height / 2
        for sy in (-1, 1):
            add_part(
                "Shelf_Support_Front_Back",
                (0, sy * rail_y, rail_z),
                (rail_length_x, rail_width, rail_height), "X",
            )
            counts["shelf_support_rails"] += 1
        for sx in (-1, 1):
            add_part(
                "Shelf_Support_Sides",
                (sx * rail_x, 0, rail_z),
                (rail_width, rail_length_y, rail_height), "Y",
            )
            counts["shelf_support_rails"] += 1
        for board_index in range(board_count):
            y = (-inner_depth / 2 + board_depth / 2
                 + board_index * (board_depth + gap))
            add_part(
                "Shelf_Deck_Board",
                (0, y, shelf_top - shelf_thickness / 2),
                (inner_width + 0.012, board_depth, shelf_thickness), "X",
            )
            counts["shelf_boards"] += 1
        checkpoint(f"SHELF_LEVEL_{shelf_index + 1}_DONE")

    # Two rear diagonals form an X behind the display area. They share the
    # rear upright plane; the front remains unobstructed for visible goods.
    back_bottom = profile["back_brace_bottom_cm"] / 100.0
    back_top = profile["back_brace_top_cm"] / 100.0
    back_span = width - post
    back_rise = back_top - back_bottom
    back_center_y = depth / 2 - brace_depth / 2
    back_center_z = (back_bottom + back_top) / 2
    for sign in (-1, 1):
        brace = add_diagonal_brace(
            "Rear_X_Brace",
            (0, back_center_y, back_center_z),
            back_span, sign * back_rise,
            brace_width, brace_depth, bevel, rng.randrange(4), "XZ",
        )
        solids.append(brace)
        counts["braces"] += 1

    # One diagonal knee brace on each side is visible from the standard
    # three-quarter preview and keeps the rack stable without blocking decks.
    side_bottom = profile["side_brace_bottom_cm"] / 100.0
    side_top = profile["side_brace_top_cm"] / 100.0
    side_span = depth - post
    side_rise = side_top - side_bottom
    side_center_z = (side_bottom + side_top) / 2
    for sx in (-1, 1):
        brace = add_diagonal_brace(
            "Side_Knee_Brace",
            (sx * (width / 2 - brace_depth / 2), 0, side_center_z),
            side_span, side_rise,
            brace_width, brace_depth, bevel, rng.randrange(4), "YZ",
        )
        solids.append(brace)
        counts["braces"] += 1
    checkpoint("BRACING_DONE")

    bpy.ops.object.select_all(action="DESELECT")
    for obj in solids:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = solids[0]
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = "SRC_" + profile["asset_id"]
    obj.data.name = obj.name + "_Mesh"
    bpy.context.view_layer.update()
    checkpoint("MESH_JOIN_DONE")

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    non_manifold = sum(not edge.is_manifold for edge in bm.edges)
    bm.free()
    if non_manifold:
        raise RuntimeError(f"Wood shelf has {non_manifold} non-manifold edges")
    if not obj.data.uv_layers:
        raise RuntimeError("Wood shelf lost its longitudinal plank UVs")
    actual = [float(v) * 100.0 for v in obj.dimensions]
    for axis, (got, expected) in enumerate(zip(actual, profile["target_dimensions_cm"])):
        if abs(got - expected) > 0.1:
            raise RuntimeError(
                f"Wood shelf axis {axis} bounds: {got:.3f} instead of {expected} cm"
            )
    checkpoint("GEOMETRY_QA_DONE")
    return obj, {
        "dimensions_cm": [round(value, 3) for value in actual],
        "parts": len(solids),
        **counts,
        "shelf_levels": len(levels),
        "boards_per_shelf": board_count,
        "non_manifold_edges": non_manifold,
        "uv_layers": len(obj.data.uv_layers),
        "faces": len(obj.data.polygons),
        "wood_grain_uv": "U axis follows each timber's longitudinal direction; 2x2 reused atlas tiles",
        "warnings": [
            "Prototype timber intersections, shelf load paths and bevel wear require visual review.",
            "Four overlapping UV material tiles are intentional; UE lightmap UVs need a separate channel.",
            "Box collision is approximate; UE5 import and play-space physics remain unverified.",
        ],
    }


def main():
    args = parse_args()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{2,63}", args.asset_id):
        raise ValueError("Invalid asset ID")
    profile = load_profile(args.shelf_type)
    if args.asset_id != profile["asset_id"]:
        raise ValueError("Asset ID must match the selected wood shelf profile")
    output = args.output.expanduser().resolve()
    if output.suffix.lower() != ".obj":
        raise ValueError("Expected OBJ output")
    report_path = output.with_suffix(".generation.json")
    if output.exists() or report_path.exists():
        raise FileExistsError("Refusing to overwrite existing wood shelf generation")
    output.parent.mkdir(parents=True, exist_ok=True)

    def mark(stage):
        if args.checkpoint_file is None:
            return
        path = args.checkpoint_file.expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as stream:
            stream.write(f"{datetime.now(timezone.utc).isoformat()} {stage}\n")
            stream.flush()
            os.fsync(stream.fileno())

    mark("GENERATOR_SCRIPT_READY")
    obj, metrics = generate_shelf(profile, args.seed, mark)
    mark("OBJ_EXPORT_BEGIN")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.obj_export(
        filepath=str(output), export_selected_objects=True,
        export_materials=False, export_uv=True, export_normals=True,
    )
    mark("OBJ_EXPORT_DONE")
    if not output.is_file() or output.stat().st_size <= 0:
        raise RuntimeError("Wood shelf OBJ export failed")
    report = {
        "schema_version": 1,
        "generator": "blender_procedural_wood_shelf_v1",
        "asset_id": args.asset_id,
        "shelf_type": args.shelf_type,
        "label": profile["label"],
        "seed": args.seed,
        "profile": profile,
        "blender_version": bpy.app.version_string,
        "source_obj": str(output),
        "metrics": metrics,
        "status": "PROTOTYPE_PENDING_REVIEW",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    mark("GENERATION_REPORT_WRITTEN")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("WOOD_SHELF_GENERATION_FAILED:", exc, file=sys.stderr)
        raise
