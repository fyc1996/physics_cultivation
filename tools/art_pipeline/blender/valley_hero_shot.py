"""Valley market Hero Shot A001 — reference-led offline Blender scene builder.

This is a NEW QUALITY VARIANT of existing P0 IDs, never an automatic approval
or a destructive rewrite of the previously QA-validated blockout sources.
Stage 1 renders a common-camera blockout; stage 2 rebuilds selected existing
assets as higher-detail architectural, stone, wood, pine and river assemblies.
The .blend is the authoritative editable scene, and per-ID FBX candidates
are exported for later UE5 import/material rebuilding. Blender 5.2.x only.
The provided user image is a target, not a texture source or generated mesh.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import sys
import traceback
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector, noise

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUTPUT = ROOT / "art" / "workspace" / "valley_hero_shot_a001"
rng = random.Random(20261110)
groups = defaultdict(list)
anchors = {}
materials = {}

# Existing P0 identifiers only. Larger shops are assemblies of these modules,
# not silently added as new P0 asset IDs.
HERO_IDS = (
    "ENV_WALL_A001", "ENV_ROOF_A001", "ENV_OPENING_A001",
    "ENV_OPENING_A002", "ENV_STRUCTURE_A001", "ENV_ROAD_STONE_A001",
    "ENV_ROAD_STONE_A003", "ENV_BRIDGE_WOOD_A001",
    "ENV_ROCK_SMALL_A001", "ENV_ROCK_SMALL_A003",
    "ENV_PINE_A001", "ENV_PINE_A002", "ENV_BAMBOO_A001",
    "ENV_CAVE_ENTRANCE_A001", "ENV_STALL_MARKET_A002",
)
MATERIAL_COLORS = {
    "weathered_wood": ((.18, .125, .085, 1), (.37, .275, .19, 1)),
    "dark_wood": ((.093, .073, .057, 1), (.24, .175, .12, 1)),
    "plaster": ((.42, .40, .34, 1), (.68, .66, .59, 1)),
    "roof_tile": ((.075, .085, .080, 1), (.22, .24, .23, 1)),
    "dry_stone": ((.24, .285, .285, 1), (.44, .475, .44, 1)),
    "wet_stone": ((.105, .15, .15, 1), (.29, .33, .30, 1)),
    "moss": ((.10, .16, .08, 1), (.25, .34, .16, 1)),
    "foliage": ((.073, .15, .085, 1), (.20, .29, .15, 1)),
    "pine_needles": ((.085, .145, .077, 1), (.24, .28, .15, 1)),
    "old_cloth": ((.27, .24, .18, 1), (.52, .46, .36, 1)),
    "earth": ((.20, .18, .145, 1), (.34, .315, .25, 1)),
    "bark": ((.12, .095, .075, 1), (.245, .185, .125, 1)),
    "sky_mountain": ((.30, .37, .36, 1), (.48, .52, .51, 1)),
    "water": ((.055, .12, .11, 1), (.14, .21, .18, 1)),
    "lantern": ((.42, .18, .06, 1), (.79, .49, .19, 1)),
}


def args_parse():
    values = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    ap.add_argument("--resolution", type=int, default=960)
    ap.add_argument("--cycles", action="store_true",
                    help="Use slow Cycles rendering instead of fast Eevee")
    ap.add_argument("--reference-image", type=Path,
                    help="Optional local copy of the user-supplied A001 reference")
    ap.add_argument("--skip-export", action="store_true")
    return ap.parse_args(values)


def reset():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for mat in list(bpy.data.materials):
        if mat.users == 0:
            bpy.data.materials.remove(mat)
    groups.clear()
    anchors.clear()
    materials.clear()


def tag(obj, asset_id=None, instance=0, anchor=None):
    if asset_id:
        if asset_id not in HERO_IDS:
            raise ValueError("New P0 ID not in the existing asset budget: " + asset_id)
        obj["source_asset_id"] = asset_id
        obj["hero_quality"] = "REFERENCE_LED_HERO_CANDIDATE"
        obj["hero_instance"] = instance
        groups[(asset_id, instance)].append(obj)
        if anchor is not None and instance == 0:
            anchors.setdefault(asset_id, tuple(anchor))
    return obj


def mat(name, roughness=.78, bump=.18, scale=7, metallic=0):
    if name in materials:
        return materials[name]
    if name not in MATERIAL_COLORS:
        raise KeyError("Unknown visual surface " + name)
    first, second = MATERIAL_COLORS[name]
    m = bpy.data.materials.new("HERO_" + name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    principled = nodes.get("Principled BSDF")
    principled.inputs["Roughness"].default_value = roughness
    principled.inputs["Metallic"].default_value = metallic
    tex = nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = scale
    tex.inputs["Detail"].default_value = 4
    tex.inputs["Roughness"].default_value = .72
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = .23
    ramp.color_ramp.elements[0].color = first
    ramp.color_ramp.elements[1].position = .77
    ramp.color_ramp.elements[1].color = second
    links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], principled.inputs["Base Color"])
    if bump:
        bs = nodes.new("ShaderNodeBump")
        bs.inputs["Strength"].default_value = bump
        bs.inputs["Distance"].default_value = .042
        links.new(tex.outputs["Fac"], bs.inputs["Height"])
        links.new(bs.outputs["Normal"], principled.inputs["Normal"])
    materials[name] = m
    return m


def box(name, position, scale, surface="weathered_wood", bevel=.015,
        asset_id=None, instance=0, anchor=None, rotation=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=position)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    if rotation:
        obj.rotation_euler = rotation
    obj.data.materials.append(mat(surface))
    if bevel:
        mod = obj.modifiers.new("Handworn_edges", "BEVEL")
        mod.width = min(bevel, min(scale) * .23)
        mod.segments = 2
        mod.affect = "EDGES" if hasattr(mod, "affect") else None
        obj.modifiers.new("Weighted_normals", "WEIGHTED_NORMAL")
    return tag(obj, asset_id, instance, anchor)


def rod(name, begin, end, radius, surface="dark_wood", verts=10,
        asset_id=None, instance=0, anchor=None, taper=.8):
    a, b = Vector(begin), Vector(end)
    delta = b - a
    bpy.ops.mesh.primitive_cone_add(
        vertices=verts, radius1=radius, radius2=radius * taper,
        depth=delta.length, location=(a + b) / 2,
    )
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = delta.to_track_quat("Z", "Y").to_euler()
    obj.data.materials.append(mat(surface))
    return tag(obj, asset_id, instance, anchor)


def ico(name, position, scale, surface="dry_stone", detail=2,
        asset_id=None, instance=0, anchor=None, rough=.16):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=detail, radius=1,
                                          location=position)
    obj = bpy.context.object
    obj.name = name
    off = Vector((rng.random() * 3, rng.random() * 3, rng.random() * 3))
    for vertex in obj.data.vertices:
        n = noise.noise(vertex.co * 2.6 + off)
        vertex.co *= 1 + n * rough
    obj.scale = tuple(v / 2 for v in scale)
    obj.data.materials.append(mat(surface))
    return tag(obj, asset_id, instance, anchor)


def surface_mesh(name, verts, faces, surface, asset_id=None,
                 instance=0, anchor=None):
    mesh = bpy.data.meshes.new(name + "_Geometry")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat(surface))
    return tag(obj, asset_id, instance, anchor)


def set_camera():
    # The source is a 512x512 portrait-square scene. X left/right, Y depth.
    bpy.ops.object.camera_add(location=(10.2, -23.5, 9.0))
    camera = bpy.context.object
    camera.name = "A001_REFERENCE_CAMERA_LOCKED"
    aim = Vector((-.35, 13.6, 4.0))
    camera.rotation_euler = (aim - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "PERSP"
    camera.data.lens = 32
    bpy.context.scene.camera = camera
    return camera


def render_setup(resolution, cycles):
    scene = bpy.context.scene
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    if cycles:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 28
        scene.cycles.use_denoising = True
    else:
        # Blender 5.2 uses BLENDER_EEVEE; avoid hard-coded obsolete
        # BLENDER_EEVEE_NEXT for version-specific builds.
        try:
            scene.render.engine = "BLENDER_EEVEE"
        except TypeError:
            scene.render.engine = "CYCLES"
            scene.cycles.samples = 20
    world = bpy.data.worlds.new("Overcast_mountain_world")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (.62, .71, .73, 1)
    background.inputs["Strength"].default_value = .68
    bpy.ops.object.light_add(type="AREA", location=(-13, -8, 22))
    sun = bpy.context.object
    sun.name = "Soft_daylight_large_source"
    sun.data.energy = 2800
    sun.data.shape = "DISK"
    sun.data.size = 16
    # Camera motion is locked between blockout and Hero renders.
    set_camera()
    scene.view_settings.view_transform = "AgX"
