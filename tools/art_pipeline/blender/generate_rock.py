"""Deterministic, procedural valley rock for the Blender 5.0 pipeline pilot.

Run under Blender, not system Python. Writes a source OBJ+MTL and provenance JSON.
This is a *procedural greybox*, not an AI-generated or art-approved asset.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import bpy
from mathutils import Vector, noise


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Generate one typed procedural rock OBJ")
    parser.add_argument("--output", type=Path, required=True, help="New output .obj path")
    parser.add_argument("--asset-id", required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--rock-type", choices=("flat", "block", "upright"), default="flat")
    return parser.parse_args(argv)


def solid_material(name, rgb, roughness=0.9):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1.0)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def load_profile(rock_type):
    path = Path(__file__).resolve().parents[1] / "config" / "rock_profiles.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1 or rock_type not in payload.get("rock_types", {}):
        raise ValueError(f"Unknown rock profile: {rock_type}")
    profile = payload["rock_types"][rock_type]
    if len(profile["axis_scale"]) != 3 or min(profile["axis_scale"]) <= 0:
        raise ValueError(f"Invalid axis scale for profile {rock_type}")
    if not 0.4 <= profile["shape_exponent"] <= 1.0:
        raise ValueError("shape_exponent must be between 0.4 and 1.0")
    return profile


def generate(asset_id, seed, rock_type, profile):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    # About 5k triangles: a low-cost greybox, not a production textured rock.
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1.0, calc_uvs=True)
    obj = bpy.context.object
    obj.name = "SRC_" + asset_id
    mesh = obj.data

    # Type controls the primary shape. Seed only varies fractures and details.
    # A common seeded sphere must NOT stand in for three distinct asset types.
    offset = Vector((seed * 0.137 + 11.0, seed * 0.211 + 7.0, seed * 0.319 + 3.0))
    x_scale, y_scale, z_scale = profile["axis_scale"]
    exponent = profile["shape_exponent"]
    for vert in mesh.vertices:
        p = vert.co.copy()
        shaped = Vector(tuple(math.copysign(abs(v) ** exponent, v) for v in p))
        mass = noise.noise(p * 1.55 + offset)
        fracture = noise.noise(p * 4.0 + offset * 1.7)
        scale = 1.0 + profile["mass_strength"] * mass + profile["fracture_strength"] * fracture
        pos = Vector((shaped.x * x_scale, shaped.y * y_scale, shaped.z * z_scale)) * scale
        pos.x += profile["lean_x"] * shaped.z

        # Wide flat cap, blocky broken crown or tall jagged peak, respectively.
        cap = (
            profile["cap_z"]
            + profile["cap_slope_x"] * shaped.x
            + profile["cap_slope_y"] * shaped.y
            + 0.035 * mass
        )
        if pos.z > cap:
            pos.z = cap + (pos.z - cap) * profile["cap_compression"]
        if pos.z < profile["base_z"]:
            pos.z = profile["base_z"] + (pos.z - profile["base_z"]) * profile["base_compression"]
        vert.co = pos

    lowest = min(v.co.z for v in mesh.vertices)
    for vert in mesh.vertices:
        vert.co.z -= lowest
    mesh.update()

    stone = solid_material("M_Rock_Stone_Prototype", (0.23, 0.29, 0.29))
    moss = solid_material("M_Rock_Moss_Prototype", (0.13, 0.24, 0.16))
    mesh.materials.append(stone)
    mesh.materials.append(moss)

    # Sparse moss on upward-facing facets: material masks are only a greybox.
    for face in mesh.polygons:
        n = noise.noise(face.center * 3.0 + offset * 0.3)
        face.material_index = 1 if (face.normal.z > 0.35 and n > -0.08 and face.center.z > 0.3) else 0
        face.use_smooth = False

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    return obj


def main():
    args = parse_args()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{2,63}", args.asset_id):
        raise ValueError("Invalid asset ID")
    output = args.output.expanduser().resolve()
    if output.suffix.lower() != ".obj":
        raise ValueError("--output must end with .obj")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing input: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    profile = load_profile(args.rock_type)
    obj = generate(args.asset_id, args.seed, args.rock_type, profile)
    bpy.ops.wm.obj_export(
        filepath=str(output),
        export_selected_objects=True,
        export_materials=True,
        export_uv=True,
        export_normals=True,
    )
    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError(f"OBJ export failed: {output}")
    metadata = {
        "schema_version": 1,
        "asset_id": args.asset_id,
        "generator": "Blender procedural rock prototype (NOT AI)",
        "seed": args.seed,
        "rock_type": args.rock_type,
        "rock_label": profile["label"],
        "profile": profile,
        "blender_version": bpy.app.version_string,
        "source_obj": str(output),
        "dimensions_m": [round(float(v), 5) for v in obj.dimensions],
        "faces": len(obj.data.polygons),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "license_note": "Original procedural geometry; review materials before game release",
        "review_status": "UNAPPROVED_GREYBOX",
    }
    info = output.with_suffix(".generation.json")
    info.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metadata, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("ROCK_GENERATION_FAILED:", exc, file=sys.stderr)
        raise
