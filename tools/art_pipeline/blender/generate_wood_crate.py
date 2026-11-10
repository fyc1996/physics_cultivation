"""Closed-plank ordinary/reinforced wooden crate prototype generator for Blender 5.2.

Independent beveled timber solids: corner posts, four plank walls, a boarded
lid and bottom. All pieces carry hand-aligned UVs: U follows each timber's
length. Four deliberately reused UV atlas tiles give inexpensive material
variation; lightmap UVs must be authored later in UE. No AI or paid services.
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


PROFILE_PATH = Path(__file__).resolve().parents[1] / "config" / "wood_crate_profiles.json"


def parse_args():
    raw = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Blender wooden-crate prototype")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--asset-id", required=True)
    p.add_argument("--crate-type", choices=("ordinary", "reinforced"), default="ordinary")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--checkpoint-file", type=Path)
    return p.parse_args(raw)


def load_profile(crate_type):
    payload = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1:
        raise ValueError("Unsupported wood crate profile schema")
    p = payload["crate_types"][crate_type]
    if not p["enabled_for_pilot"]:
        raise ValueError("Crate type not yet enabled for the prototype pilot")
    w, d, h = p["target_dimensions_cm"]
    post, wall = p["corner_post_cm"], p["wall_thickness_cm"]
    bottom, lid = p["bottom_thickness_cm"], p["lid_thickness_cm"]
    gap = p["seam_gap_cm"]
    rows = p["wall_rows"]
    if min(w, d, h, post, wall, bottom, lid) <= 0 or rows < 2:
        raise ValueError("Invalid crate measurements")
    if not (0.1 <= gap <= 1.5) or p["edge_bevel_cm"] <= 0:
        raise ValueError("Invalid plank seam or bevel")
    if post * 2 >= min(w, d) * 0.7 or wall >= post or lid + bottom >= h * 0.3:
        raise ValueError("Crate timbers cannot fit within outer dimensions")
    if (h - lid - bottom - (rows - 1) * gap) / rows <= wall:
        raise ValueError("Not enough height for rows of solid planks")
    for key, span in (("lid_planks", d), ("bottom_planks", d)):
        if p[key] < 2 or (span - (p[key] - 1) * gap) / p[key] < wall:
            raise ValueError("Invalid plank subdivisions")
    reinforcement = p.get("reinforcement")
    if reinforcement:
        if not (reinforcement["front_back_x_braces"] and
                reinforcement["side_diagonal_braces"] and
                reinforcement["lid_cross_cleats"] == 2):
            raise ValueError("Reinforced prototype requires two face X pairs, side braces and two lid cleats")
        brace_width = reinforcement["brace_width_cm"]
        brace_depth = reinforcement["brace_depth_cm"]
        cleat_width = reinforcement["lid_cleat_width_cm"]
        cleat_height = reinforcement["lid_cleat_height_cm"]
        brace_inset = reinforcement["brace_inset_cm"]
        if not (2 <= brace_width <= post and 0.8 <= brace_depth < wall and
                3 <= cleat_width <= post and 1 <= cleat_height < lid and
                2 <= brace_inset < min(w, d) / 6):
            raise ValueError("Reinforced timbers cannot fit the chosen profile")
    return p


def uv_for_face(position, dimensions, grain_axis, face_axis, tile):
    """Pure mapping: U along the longitudinal axis when visible.

    Each full face lives within its assigned 2x2 atlas tile, with a small
    inset that avoids bilinear texture bleed. Inputs are in local coordinates.
    """
    length_axis = "XYZ".index(grain_axis)
    if length_axis == face_axis:
        axes = [axis for axis in range(3) if axis != face_axis]
        u_axis, v_axis = axes
    else:
        u_axis = length_axis
        v_axis = next(axis for axis in range(3) if axis not in (u_axis, face_axis))
    u = position[u_axis] / dimensions[u_axis] + 0.5
    v = position[v_axis] / dimensions[v_axis] + 0.5
    margin = 0.028
    return (
        (tile % 2 + margin + (1 - 2 * margin) * u) / 2,
        (tile // 2 + margin + (1 - 2 * margin) * v) / 2,
    )


def add_timber(name, center, dimensions, grain_axis, tile, bevel):
    """Make a separate watertight solid and keep its longitudinal face UVs."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mesh = obj.data
    layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    for face in mesh.polygons:
        normal = face.normal
        axis = max(range(3), key=lambda n: abs(normal[n]))
        for loop_index in face.loop_indices:
            pos = mesh.vertices[mesh.loops[loop_index].vertex_index].co
            layer.data[loop_index].uv = uv_for_face(pos, dimensions, grain_axis, axis, tile)
        face.use_smooth = False
    modifier = obj.modifiers.new("Subtle_Worn_Timber_Edges", "BEVEL")
    modifier.width = min(bevel, min(dimensions) * 0.12)
    modifier.segments = 1
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    return obj


def add_diagonal_brace(name, center, horizontal_span, vertical_span,
                       width, depth, bevel, tile, plane):
    """A closed timber brace with grain UV along its length, held in the
    front/back XZ or left/right YZ plane. Its depth stays face-normal.
    It is deliberately *not* welded into other closed timber shells.
    """
    length = math.hypot(horizontal_span, vertical_span)
    obj = add_timber(
        name, center, (length, depth, width), "X", tile, bevel
    )
    angle = math.atan2(vertical_span, horizontal_span)
    if plane == "XZ":
        obj.rotation_euler = (0.0, -angle, 0.0)
    elif plane == "YZ":
        obj.rotation_euler = (0.0, -angle, math.pi / 2)
    else:
        raise ValueError("Brace plane must be XZ or YZ")
    return obj


def generate_crate(p, seed, checkpoint):
    checkpoint("GEOMETRY_BEGIN")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    rng = random.Random(seed)
    w, d, h = [value / 100.0 for value in p["target_dimensions_cm"]]
    post = p["corner_post_cm"] / 100.0
    wall = p["wall_thickness_cm"] / 100.0
    bottom = p["bottom_thickness_cm"] / 100.0
    lid = p["lid_thickness_cm"] / 100.0
    gap = p["seam_gap_cm"] / 100.0
    bevel = p["edge_bevel_cm"] / 100.0
    rows = p["wall_rows"]
    wall_height = (h - lid - bottom - (rows - 1) * gap) / rows
    rein = p.get("reinforcement")
    face_recess = rein["brace_depth_cm"] / 100.0 if rein else 0.0
    lid_recess = rein["lid_cleat_height_cm"] / 100.0 if rein else 0.0
    solids = []
    reinforcement_parts = 0

    def timber(name, center, dims, grain):
        solids.append(add_timber(name, center, dims, grain, rng.randrange(4), bevel))

    # Outer posts supply a readable handmade frame; side boards tuck 6 mm
    # into them, rather than floating as detached flat cards.
    for sx in (-1, 1):
        for sy in (-1, 1):
            timber(
                "Corner_Post", (sx * (w - post) / 2, sy * (d - post) / 2, (h - lid) / 2),
                (post, post, h - lid), "Z"
            )
    checkpoint("CORNER_POSTS_DONE")
    for row in range(rows):
        z = bottom + wall_height * (row + 0.5) + gap * row
        for side in (-1, 1):
            timber(
                "Front_Back_Board", (0, side * ((d - wall) / 2 - face_recess), z),
                (w - 2 * post + 0.012, wall, wall_height), "X"
            )
            timber(
                "Side_Board", (side * ((w - wall) / 2 - face_recess), 0, z),
                (wall, d - 2 * post + 0.012, wall_height), "Y"
            )
    checkpoint("WALL_BOARDS_DONE")

    # A plank-separated but closed-surface lid sits directly on the posts.
    for key, count, height, thickness in (
        ("Lid", p["lid_planks"], h - lid / 2 - lid_recess, lid),
        ("Bottom", p["bottom_planks"], bottom / 2, bottom),
    ):
        breadth = (d - (count - 1) * gap) / count
        for index in range(count):
            y = -d / 2 + breadth / 2 + index * (breadth + gap)
            timber(key + "_Board", (0, y, height), (w, breadth, thickness), "X")
    checkpoint("LID_BOTTOM_DONE")

    if rein:
        # All bracing stays inside the corner-post and lid extremities:
        # exact target dimensions remain 110 x 76 x 83 cm. Recess the wall
        # planks by 2 cm so the 2 cm-deep braces genuinely stand forward
        # of the wall surface, while the posts define the overall bounds.
        brace_width = rein["brace_width_cm"] / 100.0
        brace_depth = face_recess
        edge_inset = rein["brace_inset_cm"] / 100.0
        z_lo = bottom + 0.09
        z_hi = h - lid - 0.07
        rise = z_hi - z_lo
        z_middle = 0.5 * (z_hi + z_lo)
        if rise <= brace_width * 4:
            raise ValueError("Reinforced crate too short for diagonal brace")

        x_halfspan = w / 2 - post - edge_inset
        y_halfspan = d / 2 - post - edge_inset
        if min(x_halfspan, y_halfspan) <= brace_width * 2:
            raise ValueError("Reinforced crate too narrow for side braces")

        # A pair of crossed X braces is visible on the front in the
        # default preview (camera looks at the -Y and +X faces).
        for side in (-1, 1):
            for diagonal in (-1, 1):
                obj = add_diagonal_brace(
                    "Front_Back_X_Brace", (0, side * (d - brace_depth) / 2, z_middle),
                    2 * x_halfspan, diagonal * rise,
                    brace_width, brace_depth, bevel, rng.randrange(4), "XZ",
                )
                solids.append(obj)
                reinforcement_parts += 1
        # One slanted support on either side keeps the model distinct from
        # A001 without turning an ordinary market crate into metal armor.
        for side in (-1, 1):
            obj = add_diagonal_brace(
                "Side_Diagonal_Brace", (side * (w - brace_depth) / 2, 0, z_middle),
                2 * y_halfspan, side * rise,
                brace_width, brace_depth, bevel, rng.randrange(4), "YZ",
            )
            solids.append(obj)
            reinforcement_parts += 1

        # Cross-grain lid clamps sit atop the recessed lid planks and meet
        # the original configured height without stretching the box.
        cleat_width = rein["lid_cleat_width_cm"] / 100.0
        cleat_height = lid_recess
        for side in (-1, 1):
            timber(
                "Lid_Cross_Cleat",
                (side * (w / 2 - post - edge_inset), 0, h - cleat_height / 2),
                (cleat_width, d - 2 * post + 0.015, cleat_height), "Y",
            )
            reinforcement_parts += 1
        checkpoint("REINFORCEMENT_DONE")

    bpy.ops.object.select_all(action="DESELECT")
    for obj in solids:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = solids[0]
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = "SRC_" + p["asset_id"]
    obj.data.name = obj.name + "_Mesh"
    bpy.context.view_layer.update()
    checkpoint("MESH_JOIN_DONE")

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    non_manifold = sum(not edge.is_manifold for edge in bm.edges)
    bm.free()
    if non_manifold:
        raise RuntimeError(f"Wood crate has {non_manifold} non-manifold edges")
    if not obj.data.uv_layers:
        raise RuntimeError("Wood crate lost its longitudinal plank UVs")
    actual = [float(v) * 100.0 for v in obj.dimensions]
    for axis, (got, expected) in enumerate(zip(actual, p["target_dimensions_cm"])):
        if abs(got - expected) > 0.1:
            raise RuntimeError(f"Wood crate axis {axis} bounds: {got:.3f} instead of {expected} cm")
    checkpoint("GEOMETRY_QA_DONE")
    return obj, {
        "dimensions_cm": [round(value, 3) for value in actual],
        "parts": len(solids),
        "reinforcement_parts": reinforcement_parts,
        "reinforcement_layout": (
            "four face X braces; two side diagonal braces; two lid cross cleats"
            if rein else "none"
        ),
        "wall_rows": rows,
        "non_manifold_edges": non_manifold,
        "uv_layers": len(obj.data.uv_layers),
        "faces": len(obj.data.polygons),
        "wood_grain_uv": "U axis follows each board's longitudinal direction; 2x2 reused atlas tiles",
        "top_z_cm": round(h * 100, 2),
        "warnings": [
            "Prototype: plank intersections, timber seams and bevels require visual review.",
            "Four overlapping UV material tiles are intentional; UE lightmap UVs need a separate channel.",
            "Box collision is approximate; UE5 import and play-space physics unverified.",
        ],
    }


def main():
    args = parse_args()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{2,63}", args.asset_id):
        raise ValueError("Invalid asset ID")
    p = load_profile(args.crate_type)
    if args.asset_id != p["asset_id"]:
        raise ValueError("Asset ID must match the selected profile")
    output = args.output.expanduser().resolve()
    if output.suffix.lower() != ".obj":
        raise ValueError("Expected OBJ output")
    meta = output.with_suffix(".generation.json")
    if output.exists() or meta.exists():
        raise FileExistsError("Refusing to overwrite existing crate generation")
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
    obj, metrics = generate_crate(p, args.seed, mark)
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
        raise RuntimeError("OBJ export failed")
    report = {
        "schema_version": 1,
        "generator": "blender_procedural_wood_crate_v1",
        "asset_id": args.asset_id,
        "crate_type": args.crate_type,
        "label": p["label"],
        "seed": args.seed,
        "profile": p,
        "blender_version": bpy.app.version_string,
        "source_obj": str(output),
        "metrics": metrics,
        "status": "PROTOTYPE_PENDING_REVIEW",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    meta.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    mark("GENERATION_REPORT_WRITTEN")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("WOOD_CRATE_GENERATION_FAILED:", exc, file=sys.stderr)
        raise
