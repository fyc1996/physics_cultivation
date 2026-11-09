"""Procedural stone-step prototype generator for Blender 5.0.

One walkable flat top polygon + worn bevels + eroded stone sides.
The front edge is negative Y; Blender source dimensions are metres.
This script writes OBJ, MTL and generation metadata; it does not call AI.
Run using blender --background --python <this-file> -- --help.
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


STEP_TYPES = ("flat_step", "block_step", "broken_slab")


def parse_args():
    raw = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Generate a walkable stone-step prototype")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--asset-id", required=True)
    parser.add_argument("--step-type", choices=STEP_TYPES, default="flat_step")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--checkpoint-file", type=Path, default=None)
    return parser.parse_args(raw)


def load_profile(step_type):
    config = Path(__file__).resolve().parents[1] / "config" / "stone_step_profiles.json"
    payload = json.loads(config.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1:
        raise ValueError("Unsupported stone-step profile schema")
    p = payload["step_types"][step_type]
    dimensions = p["target_dimensions_cm"]
    if len(dimensions) != 3 or any(x <= 0 for x in dimensions):
        raise ValueError("Invalid step dimensions")
    if p["top_inset_cm"] >= min(dimensions[:2]) / 4:
        raise ValueError("Top inset is too large")
    if not 0.05 <= p["corner_cut_fraction"] <= 0.40:
        raise ValueError("Invalid chamfer fraction")
    if p["top_edge_drop_cm"] >= dimensions[2] * 0.55:
        raise ValueError("Edge drop is too large for step height")
    return p


def outline(cut_fraction, broken):
    """CCW stone-step perimeter, with a distinctive chipped broken-slab variant."""
    c = 1.0 - cut_fraction
    pts = [
        (-c, -1), (-0.35, -1), (0.35, -1), (c, -1),
        (1, -c), (1, -0.35), (1, 0.35), (1, c),
        (c, 1), (0.35, 1), (-0.35, 1), (-c, 1),
        (-1, c), (-1, 0.35), (-1, -0.35), (-1, -c),
    ]
    if broken:
        # Distinct old-slab silhouette: a missing front-right corner, a shallow
        # V-shaped chip on the front tread edge, and a worn back-left corner.
        # The recess is part of the closed outline, NOT a displaced top vertex:
        # all top vertices retain the exact same Z for a stable walking plane.
        # Coordinates stay inside [-1,1], preserving the modular bounding box.
        return [
            (-0.70, -1.00), (-0.40, -1.00), (-0.29, -0.79),
            (-0.06, -1.00), (0.39, -1.00), (0.55, -0.93),
            (0.82, -0.59), (1.00, -0.35), (1.00, 0.32),
            (1.00, 0.63), (0.73, 1.00), (0.35, 1.00),
            (-0.29, 1.00), (-0.51, 0.93), (-0.76, 0.76),
            (-1.00, 0.49), (-1.00, 0.28), (-1.00, -0.31),
            (-0.90, -0.62), (-0.84, -0.84),
        ]
    return pts


def fit_mesh_dimensions(obj, dimensions_cm):
    """Fit the finished, weathered step bounding box to its modular size.

    Wear noise and chipped corners can change XY extents. Explicit per-axis
    fitting preserves the flat horizontal top, while keeping the original
    7-percent runner gate meaningful. This is step-only, not shared rock logic.
    """
    mesh = obj.data
    coords = [tuple(vertex.co) for vertex in mesh.vertices]
    if not coords:
        raise RuntimeError("Cannot dimension-fit an empty step mesh")
    minimum = [min(v[axis] for v in coords) for axis in range(3)]
    maximum = [max(v[axis] for v in coords) for axis in range(3)]
    source = [maximum[axis] - minimum[axis] for axis in range(3)]
    targets = [float(value) / 100.0 for value in dimensions_cm]
    if any(not math.isfinite(value) or value <= 1e-6 for value in source + targets):
        raise RuntimeError("Invalid source/target step bounds")
    scales = [targets[axis] / source[axis] for axis in range(3)]
    for vertex in mesh.vertices:
        vertex.co.x = (
            vertex.co.x - (minimum[0] + maximum[0]) * 0.5
        ) * scales[0]
        vertex.co.y = (
            vertex.co.y - (minimum[1] + maximum[1]) * 0.5
        ) * scales[1]
        vertex.co.z = (vertex.co.z - minimum[2]) * scales[2]
    mesh.update()
    bpy.context.view_layer.update()

    # Check the actual transformed vertex bounds rather than trusting only
    # cached object dimensions; do not weaken later output quality checks.
    updated = [tuple(vertex.co) for vertex in mesh.vertices]
    actual = [
        max(v[axis] for v in updated) - min(v[axis] for v in updated)
        for axis in range(3)
    ]
    for axis in range(3):
        if abs(actual[axis] - targets[axis]) > 0.001:
            raise RuntimeError(
                f"Stone step dimension fitting failed on axis {axis}: "
                f"expected {targets[axis]:.4f}m, got {actual[axis]:.4f}m"
            )
    return {
        "source_dimensions_cm": [round(value * 100.0, 4) for value in source],
        "fit_axis_scales": [round(value, 6) for value in scales],
        "fitted_dimensions_cm": [round(value * 100.0, 4) for value in actual],
    }


def generate_step(asset_id, step_type, p, seed, checkpoint=None):
    stamp = checkpoint if checkpoint is not None else (lambda stage: None)
    stamp('GEOMETRY_BEGIN')
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    rng = random.Random(seed)
    width, depth, height = [v / 100.0 for v in p["target_dimensions_cm"]]
    hx, hy = width / 2.0, depth / 2.0
    inset = p["top_inset_cm"] / 100.0
    edge_drop = p["top_edge_drop_cm"] / 100.0
    wear = p["wear_cm"] / 100.0
    base_inset = p["base_inset_cm"] / 100.0
    side_weather = p["side_weather_cm"] / 100.0
    perimeter = outline(p["corner_cut_fraction"], p["broken_corner"])
    n = len(perimeter)

    # Four continuous rings, from the flat top towards the flat bottom.
    # The top is a single planar polygon, rather than a noisy stepping plane.
    rings = []
    for level in range(4):
        ring = []
        for i, (u, v) in enumerate(perimeter):
            if level == 0:
                x = u * (hx - inset)
                y = v * (hy - inset)
                z = height
            elif level == 1:
                x = u * hx + rng.uniform(-wear, wear)
                y = v * hy + rng.uniform(-wear, wear)
                z = height - edge_drop * rng.uniform(0.83, 1.13)
                if p["broken_corner"] and i in (3, 4):
                    z -= 0.025
            elif level == 2:
                x = u * (hx - base_inset) + rng.uniform(-side_weather, side_weather)
                y = v * (hy - base_inset) + rng.uniform(-side_weather, side_weather)
                z = max(0.012, height * 0.12 + rng.uniform(-0.008, 0.008))
            else:
                x = u * (hx - base_inset * 1.2)
                y = v * (hy - base_inset * 1.2)
                z = 0.0
            ring.append((x, y, z))
        rings.append(ring)

    verts = [item for ring in rings for item in ring]
    faces = [tuple(range(n))]  # top CCW, normal points +Z
    for level in range(3):
        upper = level * n
        lower = (level + 1) * n
        for i in range(n):
            j = (i + 1) % n
            # Outer surface winding points outwards.
            faces.append((upper + j, upper + i, lower + i, lower + j))
    faces.append(tuple(reversed(range(3 * n, 4 * n))))  # bottom -Z

    stamp('MESH_CREATE_BEGIN')
    mesh = bpy.data.meshes.new("SRC_" + asset_id + "_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    mesh.update(calc_edges=True)
    stamp('MESH_CREATE_DONE')
    obj = bpy.data.objects.new("SRC_" + asset_id, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    stamp('DIMENSION_FIT_BEGIN')
    fit_info = fit_mesh_dimensions(obj, p["target_dimensions_cm"])
    stamp('DIMENSION_FIT_DONE')

    # Check this is a closed solid, essential for collision and dependable FBX.
    bm = bmesh.new()
    bm.from_mesh(mesh)
    non_manifold = sum(not e.is_manifold for e in bm.edges)
    bm.free()
    if non_manifold:
        raise RuntimeError(f"Stone step is not manifold: {non_manifold} edges")
    stamp('MANIFOLD_CHECK_DONE')

    top = mesh.polygons[0]
    if top.normal.z < 0.999:
        raise RuntimeError("Walkable top surface is not horizontal")
    top_area = float(top.area)
    if top_area < width * depth * 0.45:
        raise RuntimeError("Walkable top area unexpectedly small")

    for polygon in mesh.polygons:
        polygon.use_smooth = False

    # The next pipeline stage always assigns complete stone-step PBR textures.
    # Do not create a temporary shader in the generator: Blender 5.0.0 showed
    # intermittent native crashes while writing the deprecated use_nodes property.
    # Exporting geometry/UV without a placeholder material is intentional.

    # Preserve top and side UVs in OBJ so the shared PBR processor can
    # rasterize continuous moss and texture maps after re-import.
    stamp('UV_SMART_PROJECT_BEGIN')
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(island_margin=0.035)
    bpy.ops.object.mode_set(mode="OBJECT")
    if not mesh.uv_layers:
        raise RuntimeError("UV generation failed")
    stamp('UV_SMART_PROJECT_DONE')

    return obj, {
        "dimensions_cm": [round(float(v) * 100.0, 2) for v in obj.dimensions],
        "target_dimensions_cm": p["target_dimensions_cm"],
        "dimension_fit": fit_info,
        "walkable_top_normal_z": round(float(top.normal.z), 4),
        "walkable_top_area_m2": round(top_area, 4),
        "front_edge": "-Y",
        "walkable_target": p["walkable_target"],
        "mesh_face_count": len(mesh.polygons),
        "non_manifold_edges": non_manifold,
        "warnings": [
            "The top is a single flat surface; erosion is restricted to its bevel and sides.",
            "Box collision and physical step traversal must be tested in UE5.",
            "UV islands and seams require human art review.",
        ],
    }


def main():
    args = parse_args()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{2,63}", args.asset_id):
        raise ValueError("Invalid asset ID")
    output = args.output.expanduser().resolve()
    if output.suffix.lower() != ".obj":
        raise ValueError("Expected .obj output")
    if output.exists() or output.with_suffix(".generation.json").exists():
        raise FileExistsError("Refusing to overwrite existing procedural step output")
    p = load_profile(args.step_type)
    output.parent.mkdir(parents=True, exist_ok=True)

    def mark(stage):
        if args.checkpoint_file is None:
            return
        checkpoint_file = args.checkpoint_file.expanduser().resolve()
        checkpoint_file.parent.mkdir(parents=True, exist_ok=True)
        with checkpoint_file.open('a', encoding='utf-8') as stream:
            stream.write(f'{datetime.now(timezone.utc).isoformat()} {stage}\n')
            stream.flush()
            os.fsync(stream.fileno())

    mark('GENERATOR_SCRIPT_READY')
    obj, metrics = generate_step(args.asset_id, args.step_type, p, args.seed, checkpoint=mark)
    mark('OBJ_EXPORT_BEGIN')
    bpy.ops.wm.obj_export(
        filepath=str(output),
        export_selected_objects=True,
        export_materials=False,
        export_uv=True,
        export_normals=True,
    )
    mark('OBJ_EXPORT_DONE')
    if not output.is_file() or output.stat().st_size <= 0:
        raise RuntimeError("OBJ export did not produce a nonempty file")
    report = {
        "schema_version": 1,
        "generator": "blender_procedural_stone_step_v1",
        "asset_id": args.asset_id,
        "step_type": args.step_type,
        "label": p["label"],
        "seed": args.seed,
        "profile": p,
        "blender_version": bpy.app.version_string,
        "source_obj": str(output),
        "metrics": metrics,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "PROTOTYPE_PENDING_REVIEW",
    }
    meta = output.with_suffix(".generation.json")
    meta.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    mark('GENERATION_REPORT_WRITTEN')
    print(json.dumps(report, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("STONE_STEP_GENERATION_FAILED:", exc, file=sys.stderr)
        raise
