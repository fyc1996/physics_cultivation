"""Procedural single-slope wooden market stall A001 for Blender 5.2 LTS.

Assemble 37 independent watertight timbers: four posts, a serving counter,
a lower storage shelf, front fascia, top headers and sloped wooden canopy.
Uses the approved crate's timber bevel and longitudinal UV helper, and
the proven shared processor/wood PBR v2. A002 is a reserved budget slot.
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
from generate_wood_crate import add_timber

PROFILE_PATH = SCRIPT_DIR.parent / "config" / "wood_stall_profiles.json"


def parse_args():
    raw = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Blender market stall A001 pilot")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--asset-id", required=True)
    parser.add_argument("--stall-type", choices=("wooden_counter",), default="wooden_counter")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--checkpoint-file", type=Path)
    return parser.parse_args(raw)


def load_profile(stall_type):
    data = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported stall profile schema")
    profile = data["profiles"][stall_type]
    if not profile["enabled_for_pilot"]:
        raise ValueError("Stall type is disabled for this single-asset pilot")
    w, d, h = profile["target_dimensions_cm"]
    post = profile["corner_post_cm"]
    drop = profile["roof_drop_cm"]
    deck = profile["deck_thickness_cm"]
    rail_w = profile["rail_width_cm"]
    rail_h = profile["rail_height_cm"]
    roof_t = profile["roof_thickness_cm"]
    header_h = profile["header_height_cm"]
    counter = profile["counter_top_cm"]
    lower = profile["lower_shelf_top_cm"]
    gap = profile["deck_gap_cm"]
    if min(w, d, h, post, drop, deck, rail_w, rail_h, roof_t,
           header_h, counter, lower) <= 0:
        raise ValueError("All structural measurements must be positive")
    if post * 2 >= min(w, d) * 0.4:
        raise ValueError("Posts leave insufficient usable shelf or canopy area")
    if not (0.1 <= gap <= 1.5) or not (0 < profile["edge_bevel_cm"] < 1.0):
        raise ValueError("Invalid timber seam or edge bevel")
    if not (0 < rail_w < post and 0 < deck < rail_h and
            0 < roof_t < header_h < post * 1.5):
        raise ValueError("Timber headers, rails or deck exceed post constraints")
    if not (lower > deck + rail_h + 4 and
            counter > lower + deck + rail_h + 20 and
            h - drop > counter + 90):
        raise ValueError("Counter, storage and awning must have usable spacing")
    if not (5 <= drop <= 0.18 * (d - 2 * post)):
        raise ValueError("Roof pitch must be modest and avoid disproportionate overhang")
    if not (3 <= profile["counter_board_count"] <= 12 and
            2 <= profile["lower_board_count"] <= 8 and
            5 <= profile["roof_board_count"] <= 16):
        raise ValueError("Invalid plank counts")
    if not (0 < profile["fascia_thickness_cm"] < post and
            5 <= profile["fascia_height_cm"] <= 2 * rail_h):
        raise ValueError("Invalid front serving fascia")
    inner_d = d - 2 * post
    inner_w = w - 2 * post
    for count, breadth in (
        (profile["counter_board_count"], inner_d),
        (profile["lower_board_count"], inner_d),
        (profile["roof_board_count"], inner_w),
    ):
        if (breadth - (count - 1) * gap) / count <= deck:
            raise ValueError("Plank segment too thin for this profile")
    return profile


def canopy_geometry(width, depth, height, post, drop, thickness):
    """Purely calculate a roof plane within the original post footprint.

    Roof U grain runs from front to back along local Y. A rotation about X
    tips the front (+Z) upward and the back downward, with corners inside
    the frame's Y bounds. Front roof upper face meets the front post tops.
    """
    depth_between_posts = depth - 2 * post
    angle = -math.atan2(drop, depth_between_posts)
    sloped_span = math.hypot(depth_between_posts, drop)
    # A rotated board adds thickness to both Y and Z bounds; post insets
    # guarantee the Y overhang stays inside the configured target depth.
    y_extent = depth_between_posts / 2 + thickness * abs(math.sin(angle)) / 2
    roof_center_z = height - drop / 2 - thickness * math.cos(angle) / 2
    roof_z_max = roof_center_z + (
        sloped_span * abs(math.sin(angle)) / 2
        + thickness * math.cos(angle) / 2
    )
    return angle, sloped_span, roof_center_z, y_extent, roof_z_max


def generate_stall(profile, seed, checkpoint):
    checkpoint("GEOMETRY_BEGIN")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    rng = random.Random(seed)

    width, depth, height = [v / 100.0 for v in profile["target_dimensions_cm"]]
    post = profile["corner_post_cm"] / 100.0
    drop = profile["roof_drop_cm"] / 100.0
    deck_t = profile["deck_thickness_cm"] / 100.0
    gap = profile["deck_gap_cm"] / 100.0
    rail_w = profile["rail_width_cm"] / 100.0
    rail_h = profile["rail_height_cm"] / 100.0
    header_h = profile["header_height_cm"] / 100.0
    roof_t = profile["roof_thickness_cm"] / 100.0
    bevel = profile["edge_bevel_cm"] / 100.0
    counter_top = profile["counter_top_cm"] / 100.0
    storage_top = profile["lower_shelf_top_cm"] / 100.0
    inner_w = width - 2 * post
    inner_d = depth - 2 * post
    rail_len_x = inner_w + 0.012
    rail_len_y = inner_d + 0.012
    rail_x = width / 2 - post - rail_w / 2
    rail_y = depth / 2 - post - rail_w / 2

    solids = []
    parts = {"uprights": 0, "deck_support_rails": 0,
             "counter_boards": 0, "lower_storage_boards": 0,
             "fascia": 0, "roof_headers": 0,
             "roof_side_rafters": 0, "roof_boards": 0}

    def timber(name, center, dims, grain):
        obj = add_timber(name, center, dims, grain, rng.randrange(4), bevel)
        solids.append(obj)
        return obj

    for sx in (-1, 1):
        for sy in (-1, 1):
            upright_h = height if sy == -1 else height - drop
            timber(
                "Front_Upright" if sy == -1 else "Rear_Upright",
                (sx * (width - post) / 2,
                 sy * (depth - post) / 2,
                 upright_h / 2),
                (post, post, upright_h), "Z",
            )
            parts["uprights"] += 1
    checkpoint("UPRIGHTS_DONE")

    # Keep both merchandise surfaces accessible from the -Y storefront.
    for level_name, level_top, count, key in (
        ("Counter", counter_top, profile["counter_board_count"], "counter_boards"),
        ("Lower_Storage", storage_top, profile["lower_board_count"], "lower_storage_boards"),
    ):
        support_z = level_top - deck_t - rail_h / 2
        for sy in (-1, 1):
            timber(
                level_name + "_Front_Back_Rail",
                (0, sy * rail_y, support_z),
                (rail_len_x, rail_w, rail_h), "X",
            )
            parts["deck_support_rails"] += 1
        for sx in (-1, 1):
            timber(
                level_name + "_Side_Rail",
                (sx * rail_x, 0, support_z),
                (rail_w, rail_len_y, rail_h), "Y",
            )
            parts["deck_support_rails"] += 1

        board_d = (inner_d - (count - 1) * gap) / count
        for index in range(count):
            y = -inner_d / 2 + board_d / 2 + index * (board_d + gap)
            timber(
                level_name + "_Board",
                (0, y, level_top - deck_t / 2),
                (inner_w + 0.012, board_d, deck_t), "X",
            )
            parts[key] += 1
        checkpoint(level_name.upper() + "_DECK_DONE")

    # Broad front fascia below the countertop reads as a real merchant
    # counter, not merely another open three-tier display shelf.
    fascia_t = profile["fascia_thickness_cm"] / 100.0
    fascia_h = profile["fascia_height_cm"] / 100.0
    timber(
        "Front_Counter_Fascia",
        (0, -depth / 2 + post + fascia_t / 2,
         counter_top - deck_t - fascia_h / 2),
        (inner_w + 0.012, fascia_t, fascia_h), "X",
    )
    parts["fascia"] += 1
    checkpoint("SERVING_COUNTER_DONE")

    # Two headers connect the higher front posts and lower rear posts.
    for sy in (-1, 1):
        end_h = height if sy == -1 else height - drop
        timber(
            "Canopy_Front_Header" if sy == -1 else "Canopy_Rear_Header",
            (0, sy * (depth - post) / 2, end_h - header_h / 2),
            (inner_w + 0.012, post, header_h), "X",
        )
        parts["roof_headers"] += 1

    angle, roof_slope_len, roof_center_z, roof_y_extent, roof_z_max = canopy_geometry(
        width, depth, height, post, drop, roof_t
    )
    # Side rafters follow the same modest roof pitch and remain below the
    # canopy top. Their local long Y axis also aligns wood grain.
    for sx in (-1, 1):
        rafter = timber(
            "Canopy_Side_Rafter",
            (sx * rail_x, 0, height - drop / 2 - header_h / 2),
            (rail_w, roof_slope_len, rail_h), "Y",
        )
        rafter.rotation_euler.x = angle
        parts["roof_side_rafters"] += 1
    checkpoint("CANOPY_FRAME_DONE")

    # A set of front-to-back roof planks, sloping from the raised storefront
    # toward the rear. These are closed solids, not single-sided card planes.
    roof_count = profile["roof_board_count"]
    plank_w = (inner_w - (roof_count - 1) * gap) / roof_count
    for index in range(roof_count):
        x = -inner_w / 2 + plank_w / 2 + index * (plank_w + gap)
        plank = timber(
            "Sloped_Canopy_Plank",
            (x, 0, roof_center_z),
            (plank_w, roof_slope_len, roof_t), "Y",
        )
        plank.rotation_euler.x = angle
        parts["roof_boards"] += 1
    checkpoint("ROOF_PLANKS_DONE")

    # Each timber remains an independent manifold shell after joining; do
    # not weld neighboring parts by position in the shared wood processor.
    bpy.ops.object.select_all(action="DESELECT")
    for solid in solids:
        solid.select_set(True)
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
        raise RuntimeError(f"Market stall has {non_manifold} non-manifold edges")
    if not obj.data.uv_layers:
        raise RuntimeError("Market stall lost its longitudinal timber UVs")
    dims = [float(v) * 100.0 for v in obj.dimensions]
    for axis, (got, expected) in enumerate(zip(dims, profile["target_dimensions_cm"])):
        if abs(got - expected) > 0.1:
            raise RuntimeError(
                f"Market stall axis {axis} bounds {got:.3f} vs expected {expected} cm"
            )
    checkpoint("GEOMETRY_QA_DONE")
    return obj, {
        "dimensions_cm": [round(v, 3) for v in dims],
        "parts": len(solids),
        **parts,
        "non_manifold_edges": non_manifold,
        "uv_layers": len(obj.data.uv_layers),
        "faces": len(obj.data.polygons),
        "roof_drop_cm": profile["roof_drop_cm"],
        "roof_y_extent_cm": round(roof_y_extent * 100, 3),
        "roof_upper_z_cm": round(roof_z_max * 100, 3),
        "wood_grain_uv": "U follows each timber long axis including sloped canopy planks",
        "warnings": [
            "Timber lap joints and intersections are prototype geometry; visually inspect canopy and counter.",
            "Material UV atlas repeats intentionally and is not suitable for UE5 lightmaps.",
            "Simple box collision is a coarse proxy; UE5 collision and FBX materials are not yet validated.",
        ],
    }


def main():
    args = parse_args()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{2,63}", args.asset_id):
        raise ValueError("Invalid asset ID")
    profile = load_profile(args.stall_type)
    if args.asset_id != profile["asset_id"]:
        raise ValueError("Asset ID must match the selected stall profile")
    output = args.output.expanduser().resolve()
    if output.suffix.lower() != ".obj":
        raise ValueError("Market stall source must be an OBJ")
    report_path = output.with_suffix(".generation.json")
    if output.exists() or report_path.exists():
        raise FileExistsError("Refusing to overwrite an existing market stall source")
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
    obj, metrics = generate_stall(profile, args.seed, mark)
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
        raise RuntimeError("Market stall OBJ export failed")
    report = {
        "schema_version": 1,
        "generator": "blender_procedural_wood_stall_v1",
        "asset_id": args.asset_id,
        "stall_type": args.stall_type,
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
        print("WOOD_STALL_GENERATION_FAILED:", exc, file=sys.stderr)
        raise
