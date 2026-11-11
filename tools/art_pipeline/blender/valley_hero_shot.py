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
import zipfile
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
STYLE_PROFILE = {
    "name": "SEMI_REALISTIC_CHINESE_FANTASY",
    "geometry": "credible_structure_art_directed_natural_silhouettes",
    "materials": "muted_palette_multiscale_pbr_surface_variation",
    "detail_hierarchy": "hero_mid_background",
    "approval": "ART_TARGET_NOT_APPROVED",
}
MATERIAL_COLORS = {
    "weathered_wood": ((.20, .135, .088, 1), (.43, .315, .205, 1)),
    "dark_wood": ((.075, .061, .047, 1), (.235, .165, .105, 1)),
    "plaster": ((.48, .455, .395, 1), (.73, .695, .615, 1)),
    "roof_tile": ((.085, .105, .105, 1), (.265, .285, .265, 1)),
    "dry_stone": ((.22, .275, .275, 1), (.46, .49, .445, 1)),
    "wet_stone": ((.105, .155, .16, 1), (.315, .365, .335, 1)),
    "moss": ((.105, .17, .085, 1), (.29, .385, .19, 1)),
    "foliage": ((.075, .145, .085, 1), (.235, .34, .175, 1)),
    "pine_needles": ((.065, .125, .068, 1), (.225, .315, .155, 1)),
    "pine_tip": ((.105, .18, .095, 1), (.30, .39, .205, 1)),
    "old_cloth": ((.30, .265, .195, 1), (.57, .49, .355, 1)),
    "earth": ((.205, .18, .135, 1), (.39, .345, .255, 1)),
    "bark": ((.115, .085, .06, 1), (.29, .205, .13, 1)),
    "sky_mountain": ((.275, .355, .36, 1), (.51, .565, .535, 1)),
    "water": ((.045, .12, .135, 1), (.17, .265, .255, 1)),
    "foam": ((.62, .70, .67, 1), (.89, .93, .88, 1)),
    "lantern": ((.42, .18, .06, 1), (.79, .49, .19, 1)),
}
SURFACE_PROFILES = {
    "weathered_wood": (.78, .10, 4.5),
    "dark_wood": (.84, .075, 5.0),
    "plaster": (.88, .055, 3.5),
    "roof_tile": (.74, .085, 4.6),
    "dry_stone": (.84, .10, 3.6),
    "wet_stone": (.43, .075, 4.4),
    "moss": (.94, .065, 5.4),
    "foliage": (.86, .045, 4.8),
    "pine_needles": (.89, .045, 4.2),
    "pine_tip": (.87, .045, 4.2),
    "old_cloth": (.94, .07, 6.0),
    "earth": (.96, .08, 3.2),
    "bark": (.91, .095, 4.1),
    "sky_mountain": (.89, .065, 2.9),
    "water": (.23, .012, 4.0),
    "foam": (.48, .0, 5.0),
    "lantern": (.52, .015, 5.5),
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


def ensure_uv(obj):
    """Conservative per-face planar UV0 for prototype FBX candidates.

    This is not a production lightmap unwrap or texture bake. It prevents
    completely missing UV0 on procedurally assembled tile/cloth meshes.
    """
    if obj.type != "MESH" or obj.data.uv_layers:
        return
    mesh = obj.data
    layer = mesh.uv_layers.new(name="UVMap")
    for polygon in mesh.polygons:
        normal = polygon.normal
        principal = max(range(3), key=lambda axis: abs(normal[axis]))
        for li in polygon.loop_indices:
            vertex = mesh.vertices[mesh.loops[li].vertex_index].co
            if principal == 0:
                uv = (vertex.y * .30, vertex.z * .30)
            elif principal == 1:
                uv = (vertex.x * .30, vertex.z * .30)
            else:
                uv = (vertex.x * .30, vertex.y * .30)
            layer.data[li].uv = uv


def tag(obj, asset_id=None, instance=0, anchor=None):
    if asset_id:
        ensure_uv(obj)
        if asset_id not in HERO_IDS:
            raise ValueError("New P0 ID not in the existing asset budget: " + asset_id)
        obj["source_asset_id"] = asset_id
        obj["hero_quality"] = "REFERENCE_LED_HERO_CANDIDATE"
        obj["hero_instance"] = instance
        groups[(asset_id, instance)].append(obj)
        if anchor is not None and instance == 0:
            anchors.setdefault(asset_id, tuple(anchor))
    return obj


def mat(name, roughness=None, bump=None, scale=None, metallic=0):
    """Art-directed semi-realistic PBR: broad hue, medium wear, fine relief."""
    if name in materials:
        return materials[name]
    if name not in MATERIAL_COLORS:
        raise KeyError("Unknown visual surface " + name)
    profile = SURFACE_PROFILES[name]
    roughness = profile[0] if roughness is None else roughness
    bump = profile[1] if bump is None else bump
    scale = profile[2] if scale is None else scale
    first, second = MATERIAL_COLORS[name]
    m = bpy.data.materials.new("HERO_" + name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    principled = nodes.get("Principled BSDF")
    principled.inputs["Roughness"].default_value = roughness
    principled.inputs["Metallic"].default_value = metallic

    coordinates = nodes.new("ShaderNodeTexCoord")
    broad = nodes.new("ShaderNodeTexNoise")
    broad.name = "Broad_color_variation"
    broad.inputs["Scale"].default_value = scale
    broad.inputs["Detail"].default_value = 3.0
    broad.inputs["Roughness"].default_value = .68
    links.new(coordinates.outputs["Generated"], broad.inputs["Vector"])

    base_ramp = nodes.new("ShaderNodeValToRGB")
    base_ramp.name = "Art_directed_base_palette"
    base_ramp.color_ramp.elements[0].position = .16
    base_ramp.color_ramp.elements[0].color = first
    middle = base_ramp.color_ramp.elements.new(.51)
    middle.color = tuple((a + b) * .5 for a, b in zip(first, second))
    base_ramp.color_ramp.elements[1].position = .86
    base_ramp.color_ramp.elements[1].color = second
    links.new(broad.outputs["Fac"], base_ramp.inputs["Fac"])

    medium = nodes.new("ShaderNodeTexNoise")
    medium.name = "Medium_scale_wear"
    medium.inputs["Scale"].default_value = scale * 5.0
    medium.inputs["Detail"].default_value = 2.2
    medium.inputs["Roughness"].default_value = .74
    links.new(coordinates.outputs["Generated"], medium.inputs["Vector"])

    wear_ramp = nodes.new("ShaderNodeValToRGB")
    wear_ramp.name = "Subtle_tonal_wear"
    wear_ramp.color_ramp.elements[0].position = .22
    wear_ramp.color_ramp.elements[0].color = (.82, .82, .78, 1)
    wear_ramp.color_ramp.elements[1].position = .78
    wear_ramp.color_ramp.elements[1].color = (1.04, 1.02, .96, 1)
    links.new(medium.outputs["Fac"], wear_ramp.inputs["Fac"])

    color_mix = nodes.new("ShaderNodeMixRGB")
    color_mix.name = "Layered_color_and_wear"
    color_mix.blend_type = "MULTIPLY"
    color_mix.inputs["Fac"].default_value = .24
    links.new(base_ramp.outputs["Color"], color_mix.inputs["Color1"])
    links.new(wear_ramp.outputs["Color"], color_mix.inputs["Color2"])
    links.new(color_mix.outputs["Color"], principled.inputs["Base Color"])

    rough_low = max(.08, roughness - .16)
    rough_high = min(.98, roughness + .12)
    rough_ramp = nodes.new("ShaderNodeValToRGB")
    rough_ramp.name = "Natural_roughness_range"
    rough_ramp.color_ramp.elements[0].position = .18
    rough_ramp.color_ramp.elements[0].color = (rough_low, rough_low, rough_low, 1)
    rough_ramp.color_ramp.elements[1].position = .84
    rough_ramp.color_ramp.elements[1].color = (rough_high, rough_high, rough_high, 1)
    links.new(medium.outputs["Fac"], rough_ramp.inputs["Fac"])
    links.new(rough_ramp.outputs["Color"], principled.inputs["Roughness"])

    if bump:
        fine = nodes.new("ShaderNodeTexNoise")
        fine.name = "Fine_surface_grain"
        fine.inputs["Scale"].default_value = scale * 15.0
        fine.inputs["Detail"].default_value = 1.8
        fine.inputs["Roughness"].default_value = .70
        links.new(coordinates.outputs["Generated"], fine.inputs["Vector"])
        bs = nodes.new("ShaderNodeBump")
        bs.name = "Restrained_micro_normal"
        bs.inputs["Strength"].default_value = min(.22, bump)
        bs.inputs["Distance"].default_value = .018
        links.new(fine.outputs["Fac"], bs.inputs["Height"])
        links.new(bs.outputs["Normal"], principled.inputs["Normal"])
    materials[name] = m
    return m


def box(name, position, scale, surface="weathered_wood", bevel=.015,
        asset_id=None, instance=0, anchor=None, rotation=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=position)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    # Bevel distance is defined in mesh-local units: bake nonuniform scale
    # first so the requested 1-3 cm worn edge remains 1-3 cm in the scene.
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if rotation:
        obj.rotation_euler = rotation
    obj.data.materials.append(mat(surface))
    if bevel:
        mod = obj.modifiers.new("Handworn_edges", "BEVEL")
        mod.width = min(bevel, min(scale) * .23)
        mod.segments = 2
        if hasattr(mod, "affect"):
            mod.affect = "EDGES"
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
        if surface in ("dry_stone", "wet_stone", "sky_mountain"):
            # Sedimentary breakup: broad planes, staggered strata and chipped edges.
            fine = noise.noise(vertex.co * 8.1 + off * 1.7)
            strata = math.sin(vertex.co.z * 18.0 +
                              vertex.co.x * 2.7 + off.z) * .032
            vertex.co.x *= 1.0 + fine * .075
            vertex.co.y *= 1.0 + n * .09
            vertex.co.z += strata + fine * .035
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
        if hasattr(scene.cycles, "use_denoising"):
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
    # A broad soft source supplies fill; a low-angle warm sun creates
    # readable form and a restrained cool/warm split across the valley.
    bpy.ops.object.light_add(type="SUN", location=(-12, -8, 18))
    key = bpy.context.object
    key.name = "Warm_morning_directional_sun"
    key.data.energy = 1.65
    key.data.angle = math.radians(13)
    key.data.color = (1.0, .88, .74)
    key.rotation_euler = (math.radians(24), math.radians(-31),
                          math.radians(-28))
    # Camera motion is locked between blockout and Hero renders.
    set_camera()
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except (TypeError, ValueError):
        pass


def blockout_scene():
    # Purely spatial placeholders: separate view uses the EXACT same lens
    # and framing as the later artistic pass.
    box("MAIN_SHOP_MASS", (-9.0, 3, 3.6), (9.2, 7.3, 7.2), "plaster", .06)
    box("MAIN_SHOP_ROOF", (-9.0, 3, 7.1), (10.1, 8.2, 1.8), "roof_tile")
    box("MID_SHOP_MASS", (-5.7, 14, 2.8), (8.0, 5.6, 5.5), "plaster")
    box("MID_SHOP_ROOF", (-5.7, 14, 5.6), (8.9, 6.6, 1.5), "roof_tile")
    box("MARKET_COUNTER_MASS", (-5.0, 9.5, .65), (3.6, 2.1, 1.3), "old_cloth")
    box("ROAD_CORRIDOR", (-1.5, 7, .035), (6.8, 36, .11), "dry_stone")
    box("WATER_CORRIDOR", (7.5, 12, -.48), (3.2, 40, .08), "water")
    box("BRIDGE_MASS", (7.2, 4.2, 1.05), (7.6, 2.3, .26), "weathered_wood")
    for x, y, z in ((13, 19, 7), (15, 30, 12), (-1, 48, 17),
                    (17, 57, 22), (-13, 59, 14)):
        ico("DISTANT_CLIFF_BLOCKOUT", (x, y, z),
            (10, 14, z * 2.15), "sky_mountain", rough=.22)
    for x, y, h in ((10, 18, 8), (14, 11, 12), (3, 27, 9)):
        rod("PINE_MASS_TRUNK", (x, y, 0), (x, y, h), .32, "bark")
        ico("PINE_MASS_CANOPY", (x + .5, y, h * .75),
            (5.4, 4.5, 3.0), "pine_needles")


def terrain_height(x, y):
    n = noise.noise(Vector((x * .15 + 3, y * .13, .8)))
    h = -.32 + .18 * n + .09 * math.sin(y * .18)
    if x > 4:
        h -= min(.9, .13 * (x - 4))
    return h


def build_ground():
    nx, ny = 105, 140
    x0, x1, y0, y1 = -22, 24, -14, 72
    verts = []
    for j in range(ny + 1):
        y = y0 + (y1 - y0) * j / ny
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            verts.append((x, y, terrain_height(x, y)))
    faces = []
    for j in range(ny):
        for i in range(nx):
            k = j * (nx + 1) + i
            faces.append((k, k + 1, k + nx + 2, k + nx + 1))
    surface_mesh("Ground_weathered_earth", verts, faces, "earth")
    # Areas of meadow overlap rather than uniformly cover the stone road.
    for n in range(110):
        x = rng.uniform(-17, 21)
        y = rng.uniform(-10, 33)
        if -5 < x < 2 or 4.5 < x < 10.5:
            continue
        clump_x = .32 + rng.random() * .65
        ico("Low_groundcover", (x, y, terrain_height(x, y) + .13),
            (clump_x, clump_x * .78, .20 + rng.random() * .28),
            "moss", detail=1, rough=.16)


def rounded_paver(name, cx, cy, z, rx, ry, thickness, surface,
                  asset_id, instance=0, anchor=None):
    # Individually chipped polygon slabs, not a regular tiled grid.
    count = rng.choice((7, 8, 9, 10))
    phase = rng.uniform(-.18, .18)
    angles = [i * math.tau / count + phase for i in range(count)]
    outline = [(math.cos(a) * rx * rng.uniform(.68, 1.12),
                math.sin(a) * ry * rng.uniform(.70, 1.10))
               for a in angles]
    vertices = [
        (cx + dx, cy + dy, z + rng.uniform(-.024, .018))
        for dx, dy in outline
    ]
    vertices += [(cx + dx * 1.035, cy + dy * 1.035, z - thickness)
                 for dx, dy in outline]
    faces = [tuple(range(count)),
             tuple(reversed(tuple(range(count, count * 2))))]
    for i in range(count):
        j = (i + 1) % count
        faces.append((i, j, j + count, i + count))
    return surface_mesh(name, vertices, faces, surface, asset_id,
                        instance, anchor)


def build_road():
    """Irregular hand-laid path: variable courses, slab sizes, offsets and joints."""
    anchor = (-2.0, -6.0, 0)
    y = -10.0
    row = 0
    while y < 27.0:
        spacing = rng.uniform(.82, 1.24)
        mid = (-2.45 + .115 * y - .20 * math.sin(y * .18)
               + rng.uniform(-.20, .20))
        width = 5.35 if y < 8 else max(3.15, 5.35 - .073 * (y - 8))
        columns = rng.choice((4, 5, 5, 6, 7))
        course_width = width * rng.uniform(.94, 1.035)
        cell_widths = [course_width / columns *
                       rng.uniform(.78, 1.24) for _ in range(columns)]
        total = sum(cell_widths)
        cursor = -total * .5
        for col, cell in enumerate(cell_widths):
            x = mid + cursor + cell * .5
            x += rng.uniform(-.16, .16) + (.14 if row % 2 else -.12)
            dx = cell * rng.uniform(.39, .54)
            dy = spacing * rng.uniform(.33, .49)
            # Stones settle into the earth rather than hovering above it.
            zz = terrain_height(x, y) + .075 + rng.uniform(-.014, .014)
            rounded_paver(
                "Old_staggered_roadstone", x, y + rng.uniform(-.08, .08),
                zz, dx, dy, thickness=.17,
                surface="dry_stone" if rng.random() > .23 else "wet_stone",
                asset_id="ENV_ROAD_STONE_A001", instance=0, anchor=anchor,
            )
            if rng.random() < .34:
                ico("Moss_in_stone_joint",
                    (x + dx * rng.uniform(.64, .96),
                     y + dy * rng.uniform(.55, .95), zz - .018),
                    (rng.uniform(.055, .12), rng.uniform(.09, .21),
                     rng.uniform(.035, .065)),
                    "moss", detail=1, rough=.12)
            cursor += cell
        y += spacing
        row += 1


def build_far_mountains():
    # True continuous high-valley ridge instead of only isolated giant
    # ico boulders. Strong asymmetric peaks and rock-frequency strata.
    columns, rows = 86, 43
    verts = []
    for j in range(rows + 1):
        depth = j / rows
        y = 44 + depth * 43
        for i in range(columns + 1):
            x = -33 + i / columns * 81
            peaks = (
                18 * math.exp(-((x + 17) / 9.5) ** 2) +
                28 * math.exp(-((x - 1.0) / 8.1) ** 2) +
                21 * math.exp(-((x - 20) / 6.8) ** 2) +
                26 * math.exp(-((x - 35) / 8.5) ** 2)
            )
            ridges = (
                2.3 * noise.noise(Vector((x * .22, y * .12, 7.3))) +
                .90 * noise.noise(Vector((x * .77, y * .32, 1.8)))
            )
            z = (2.7 + peaks + ridges) * (
                .24 + .76 * math.sin(math.pi * (depth * .63 + .11))
            )
            verts.append((x, y, z))
    faces = []
    for j in range(rows):
        for i in range(columns):
            k = j * (columns + 1) + i
            faces.append((k, k + 1, k + columns + 2, k + columns + 1))
    surface_mesh("Distant_continuous_ridged_mountain_range",
                 verts, faces, "sky_mountain")


def river_center(y):
    return 7.7 + .5 * math.sin(y * .14)


def build_river():
    vertices = []
    nx = 17
    ny = 115
    for j in range(ny + 1):
        y = -11 + 46 * j / ny
        middle = river_center(y)
        for i in range(nx + 1):
            u = i / nx
            x = middle + (u - .5) * 4.2
            ripple = .024 * math.sin(y * 2.3 + x * 2.1)
            vertices.append((x, y, -.41 + ripple))
    faces = []
    for j in range(ny):
        for i in range(nx):
            k = j * (nx + 1) + i
            faces.append((k, k + 1, k + nx + 2, k + nx + 1))
    surface_mesh("Flowing_creek_water", vertices, faces, "water")
    for n in range(48):
        y = rng.uniform(-10, 30)
        x = river_center(y) + rng.uniform(-1.5, 1.5)
        if 1.5 < y < 6.5:
            # The bridge casts the primary break in visible water.
            continue
        length = rng.uniform(.15, .70)
        box("Small_whitewater_ripple",
            (x, y, -.375), (rng.uniform(.03, .09), length, .008),
            "foam", bevel=.001)
    # Near-camera hero stones supply a usable upgraded P0 small-rock group.
    for i in range(9):
        x = 2.6 + rng.uniform(-1.5, 1.3)
        y = -8 + rng.uniform(0, 13)
        z = terrain_height(x, y) + .24
        ico("Hero_roadside_eroded_boulder",
            (x, y, z), (rng.uniform(.9, 2.0), rng.uniform(.7, 1.7),
                        rng.uniform(.55, 1.2)),
            "dry_stone", detail=3, rough=.30,
            asset_id="ENV_ROCK_SMALL_A001", anchor=(2.6, -8.0, 0))
    for y in range(-10, 32, 2):
        x = river_center(y)
        for sign in (-1, 1):
            bx = x + sign * (2.4 + rng.random() * 1.2)
            by = y + rng.uniform(-.85, .85)
            z = terrain_height(bx, by) + .32
            ico("Wet_boulders_on_creek_bank", (bx, by, z),
                (rng.uniform(.9, 2.1), rng.uniform(.75, 1.3),
                 rng.uniform(.5, 1.4)), "wet_stone" if sign > 0 else
                "dry_stone", detail=2, rough=.25,
                asset_id="ENV_ROCK_SMALL_A003",
                anchor=(7.7, 0, 0))
            if rng.random() < .68:
                ico("Creek_boulder_moss",
                    (bx + .05, by, z + .30),
                    (.47, .38, .12), "moss", detail=1, rough=.23)


def build_bridge():
    # Bridge traverses X, and the river runs along Y. Posts/rails are
    # real timber constructions instead of a single slab/box proxy.
    center = (7.6, 4.1, .93)
    aid = "ENV_BRIDGE_WOOD_A001"
    for i in range(18):
        x = center[0] + (i - 8.5) * .49
        box("Handlaid_bridge_deck", (x, center[1], 1.06),
            (.445, 3.23, .17), "weathered_wood", .021,
            asset_id=aid, anchor=center)
    for side in (-1, 1):
        y = center[1] + side * 1.58
        box("Bridge_longitudinal_truss", (center[0], y, .69),
            (9.35, .25, .26), "dark_wood", .018,
            asset_id=aid, anchor=center)
        box("Bridge_handrail", (center[0], y, 2.03),
            (9.5, .17, .14), "weathered_wood", .019,
            asset_id=aid, anchor=center)
        for i in range(6):
            x = center[0] + (i - 2.5) * 1.73
            box("Bridge_mortised_vertical_post", (x, y, 1.41),
                (.19, .22, 1.53), "dark_wood", .017,
                asset_id=aid, anchor=center)
            if i < 5:
                rod("Bridge_under_rail_diagonal",
                    (x, y, 1.01), (x + 1.5, y, 1.88), .055,
                    "weathered_wood", asset_id=aid, anchor=center)


def layered_cliff_spire(name, center, dimensions, surface="sky_mountain"):
    """Faceted stratified cliff silhouette for the valley mid/background."""
    cx, cy, base = center
    rx, ry, height = dimensions
    levels = (
        (0.00, .72), (0.12, .94), (0.27, .78), (0.43, 1.00),
        (0.59, .73), (0.75, .66), (0.89, .39), (1.00, .035),
    )
    segments = 14
    phase = rng.uniform(-.25, .25)
    vertices = []
    for level, profile in levels:
        shift_x = .11 * rx * math.sin(level * 5.2 + phase)
        shift_y = .09 * ry * math.sin(level * 4.1 - phase)
        for j in range(segments):
            angle = j * math.tau / segments + phase
            angular = (1.0 + .105 * math.sin(angle * 3.0 + level * 7.0)
                       + .065 * math.cos(angle * 5.0 - level * 9.0))
            angular += noise.noise(Vector((math.cos(angle) * 2.7,
                                           math.sin(angle) * 2.7,
                                           level * 4.0))) * .055
            ledge = .075 * math.sin(level * 24.0 + angle * 2.0)
            x = cx + shift_x + math.cos(angle) * rx * profile * angular
            y = cy + shift_y + math.sin(angle) * ry * profile * angular
            z = base + height * level + ledge * height * (1.0 - level * .35)
            vertices.append((x, y, z))
    faces = [tuple(reversed(tuple(range(segments))))]
    for ring in range(len(levels) - 1):
        for j in range(segments):
            a = ring * segments + j
            b = ring * segments + (j + 1) % segments
            c = (ring + 1) * segments + (j + 1) % segments
            d = (ring + 1) * segments + j
            faces.append((a, b, c, d))
    last = (len(levels) - 1) * segments
    faces.append(tuple(last + j for j in range(segments)))
    obj = surface_mesh(name, vertices, faces, surface)
    for polygon in obj.data.polygons:
        polygon.use_smooth = False
    return obj


def build_steps_and_cliff():
    # Ascending curved stair route and an unblocked cave arch carved
    # into surrounding cliff mass. No black solid plane in the passage.
    for i in range(17):
        y = 7.8 + i * 1.38
        x = 10.7 + .12 * i + math.sin(i * .34) * .31
        z = 1.18 + i * .19
        rounded_paver("Rugged_mountain_path_step", x, y, z,
                      1.04 + rng.random() * .26, .64, .24,
                      "dry_stone", "ENV_ROAD_STONE_A003", instance=0,
                      anchor=(11.0, 8.0, 1.0))
    aid = "ENV_CAVE_ENTRANCE_A001"
    center = (13.6, 31, 4.5)
    for side in (-1, 1):
        for k in range(10):
            x = center[0] + side * (1.55 + rng.random() * .45)
            z = 1.0 + k * .72
            ico("Cave_rugged_rock_jamb", (x, 30 + rng.uniform(-.3, .3), z),
                (1.55, 1.6, 1.45), "dry_stone", detail=3, rough=.25,
                asset_id=aid, anchor=center)
    for i in range(8):
        x = center[0] + (i - 3.5) * .61
        z = center[2] + 2.4 - .24 * abs(i - 3.5)
        ico("Cave_crown_lintel", (x, 31, z),
            (1.5, 1.95, 1.37), "dry_stone",
            detail=3, rough=.25, asset_id=aid, anchor=center)
    for x, y, z, size in (
        (23, 23, 0, (7.8, 9.5, 18)),
        (24, 39, 0, (9.4, 10.5, 26)),
        (21, 48, 0, (10.0, 11.5, 34)),
        (-10, 48, 0, (8.5, 9.0, 27)),
        (0, 58, 0, (9.0, 11.0, 42)),
        (22, 64, 0, (12.0, 12.0, 46)),
    ):
        layered_cliff_spire("Layered_faceted_valley_cliff",
                            (x, y, z), size, "sky_mountain")




def gable_z(x, half_width, ridge_height, pitch=.33):
    # Positive ridge and explicitly lower lateral eaves; never a valley roof.
    return ridge_height - abs(x) * pitch


def add_roof(base, width, depth, ridge, instance=0, pitch=.33):
    """Actual overlapping 3D tile shapes, rather than a flat painted slab.

    Gable runs along Y; both roof slopes descend toward +/-X eaves.
    Instanced tile geometry is joined in one mesh for render/export speed.
    """
    x0, y0, _ = base
    half = width / 2 + .58
    back = y0 + depth / 2 + .40
    front = y0 - depth / 2 - .72
    anchor = base
    aid = "ENV_ROOF_A001"
    for side in (-1, 1):
        # Enclosed roof slab underneath the tiles.
        inner = .045
        near, far = (side * inner, side * half)
        rz1 = gable_z(inner, half, ridge) - .06
        rz2 = gable_z(half, half, ridge) - .06
        verts = [
            (x0 + near, front, rz1), (x0 + far, front, rz2),
            (x0 + far, back, rz2), (x0 + near, back, rz1),
            (x0 + near, front, rz1 - .16), (x0 + far, front, rz2 - .16),
            (x0 + far, back, rz2 - .16), (x0 + near, back, rz1 - .16),
        ]
        faces = [(0, 1, 2, 3), (4, 7, 6, 5),
                 (0, 4, 5, 1), (1, 5, 6, 2),
                 (2, 6, 7, 3), (3, 7, 4, 0)]
        if side == -1:
            faces = [tuple(reversed(face)) for face in faces]
        surface_mesh("Timber_covered_roof_deck", verts, faces, "dark_wood",
                     aid, instance, anchor)
    tile_vertices = []
    tile_faces = []
    slope_rows = 17
    along_rows = max(14, int(depth * 4.1))
    for side in (-1, 1):
        for i in range(slope_rows):
            x = .16 + (i + .5) / slope_rows * (half - .15)
            for j in range(along_rows):
                # Slight staggering between tile courses; nonuniform ridge.
                y = front + (j + (.5 if i % 2 else .23)) / along_rows * (back - front)
                dx = half / slope_rows * .57
                dy = (back - front) / along_rows * .57
                center_x = x0 + side * x
                top = gable_z(x, half, ridge) + .055
                irregular = rng.uniform(-.014, .014)
                tile_wave = rng.uniform(.025, .060)
                tile_top = []
                for xx, yy, bump in (
                    (-dx, -dy, -.012), (dx, -dy, tile_wave),
                    (dx, dy, tile_wave), (-dx, dy, -.012)
                ):
                    z = top - xx * pitch + bump + irregular
                    tile_top.append((center_x + side * xx, y + yy, z))
                bottom = [(a, b, c - .052) for a, b, c in tile_top]
                off = len(tile_vertices)
                tile_vertices.extend(tile_top + bottom)
                faces_for_tile = (
                    (0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1),
                    (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0),
                )
                if side == -1:
                    faces_for_tile = tuple(tuple(reversed(face))
                                           for face in faces_for_tile)
                tile_faces.extend(
                    tuple(off + v for v in face) for face in faces_for_tile
                )
    surface_mesh("Hundreds_of_separate_clay_barrel_tiles",
                 tile_vertices, tile_faces, "roof_tile",
                 aid, instance, anchor)
    # Visible ridge crest, eave drip edge and timber rafter ends.
    box("Traditional_ridge_crest", (x0, (front + back) / 2, ridge + .10),
        (.23, back - front, .24), "roof_tile", .045, aid, instance, anchor)
    for side in (-1, 1):
        x = x0 + side * half
        box("Layered_hipped_eave_trim",
            (x, (front + back) / 2, gable_z(half, half, ridge) - .14),
            (.26, back - front, .27), "dark_wood", .018,
            aid, instance, anchor)
        for j in range(14):
            y = front + (j + .5) / 14 * (back - front)
            box("Exposed_eave_rafter_end",
                (x - side * .14, y,
                 gable_z(half, half, ridge) - .26),
                (.48, .11, .21), "weathered_wood",
                .012, aid, instance, anchor)


def window_lattice(x, y, z, w, h, aid="ENV_OPENING_A002",
                   instance=0, anchor=None):
    box("Lattice_outer_frame", (x, y, z), (w, .13, h),
        "dark_wood", .017, aid, instance, anchor)
    # Deep shadow behind the lattice gives the opening real visual depth;
    # the former pale panel read as a painted rectangle on top of the wall.
    box("Window_dark_recess", (x, y + .32, z),
        (w * .86, .055, h * .84), "dark_wood", .008,
        aid, instance, anchor)
    box("Window_inner_shadow_panel", (x, y + .285, z),
        (w * .70, .025, h * .68), "bark", .004,
        aid, instance, anchor)
    for i in range(6):
        ix = x - w * .41 + i * w * .82 / 5
        box("Lattice_fine_vertical", (ix, y - .137, z),
            (.047, .08, h * .82), "weathered_wood",
            .004, aid, instance, anchor)
    for i in range(5):
        iz = z - h * .37 + i * h * .74 / 4
        box("Lattice_fine_horizontal", (x, y - .145, iz),
            (w * .82, .070, .049), "dark_wood",
            .004, aid, instance, anchor)


def door_frame(x, y, h, anchor, instance=0):
    aid = "ENV_OPENING_A001"
    w = 1.75
    box("Solid_timber_door", (x, y, h * .49),
        (w * .90, .16, h * .89), "dark_wood",
        .017, aid, instance, anchor)
    for i in range(8):
        ix = x + (i - 3.5) * w * .104
        box("Individual_door_board", (ix, y - .14, h * .49),
            (w * .088, .07, h * .85), "weathered_wood",
            .006, aid, instance, anchor)
    for sx in (-1, 1):
        box("Deep_jamb", (x + sx * w / 2, y, h * .5),
            (.17, .40, h), "dark_wood", .012, aid, instance, anchor)
    box("Door_carved_lintel", (x, y, h * .99),
        (w + .32, .43, .22), "weathered_wood",
        .024, aid, instance, anchor)
    ico("Old_brass_door_pull", (x + .49, y - .19, h * .47),
        (.095, .07, .13), "lantern", detail=2,
        asset_id=aid, instance=instance, anchor=anchor)


def plaster_facade_with_openings(x_min, x_max, y, z_min, z_max,
                                   holes, wall_id, instance, anchor):
    """Build separate plaster infill panels around real door/window voids."""
    z_cuts = {z_min, z_max}
    for hx0, hx1, hz0, hz1 in holes:
        z_cuts.add(max(z_min, min(z_max, hz0)))
        z_cuts.add(max(z_min, min(z_max, hz1)))
    z_cuts = sorted(z_cuts)
    for band_index in range(len(z_cuts) - 1):
        low, high = z_cuts[band_index], z_cuts[band_index + 1]
        if high - low < .08:
            continue
        middle = (low + high) * .5
        blocked = sorted(
            (max(x_min, hx0), min(x_max, hx1))
            for hx0, hx1, hz0, hz1 in holes
            if hz0 < middle < hz1 and min(x_max, hx1) > max(x_min, hx0)
        )
        merged = []
        for left, right in blocked:
            if merged and left <= merged[-1][1] + .015:
                merged[-1] = (merged[-1][0], max(merged[-1][1], right))
            else:
                merged.append((left, right))
        cursor = x_min
        intervals = []
        for left, right in merged:
            if left - cursor > .12:
                intervals.append((cursor, left))
            cursor = max(cursor, right)
        if x_max - cursor > .12:
            intervals.append((cursor, x_max))
        for panel_index, (left, right) in enumerate(intervals):
            if right - left < .12:
                continue
            box("Plaster_facade_panel_with_real_opening",
                ((left + right) * .5, y, middle),
                (right - left, .22, high - low),
                "plaster", .009, wall_id, instance, anchor)


def shop_building(origin, width, depth, floors, instance):
    x, y, z0 = origin
    anchor = origin
    height = 6.25 if floors == 2 else 4.3
    w = width
    d = depth
    y_front = y - d / 2
    wall_id = "ENV_WALL_A001"
    frame_id = "ENV_STRUCTURE_A001"
    # Ground floor slab, plaster insets and timber posts.
    box("Stone_shop_plinth", (x, y, z0 + .13),
        (w + .28, d + .34, .28), "dry_stone", .025,
        wall_id, instance, anchor)
    for side in (-1, 1):
        box("Aged_whitewashed_side_wall",
            (x + side * w * .48, y, z0 + height / 2),
            (.27, d, height - .20), "plaster", .020,
            wall_id, instance, anchor)
    box("Plaster_rear_courtyard_wall", (x, y + d * .48, z0 + height / 2),
        (w, .28, height - .15), "plaster", .015, wall_id, instance, anchor)
    facade_x_min = x - w * .49
    facade_x_max = x + w * .49
    facade_z_min = z0 + height * .19
    facade_z_max = z0 + height * .99
    door_center = x - w * .25
    door_height = min(3.0, height * .53)
    facade_holes = [
        (door_center - 1.00, door_center + 1.00,
         facade_z_min, z0 + door_height),
        (x + w * .22 - w * .36 * .5,
         x + w * .22 + w * .36 * .5,
         z0 + 1.90 - .82, z0 + 1.90 + .82),
    ]
    if floors == 2:
        for dx in (-w * .23, w * .24):
            facade_holes.append((
                x + dx - w * .31 * .5, x + dx + w * .31 * .5,
                z0 + 4.61 - .70, z0 + 4.61 + .70,
            ))
    plaster_facade_with_openings(
        facade_x_min, facade_x_max, y_front + .06,
        facade_z_min, facade_z_max, facade_holes,
        wall_id, instance, anchor,
    )
    # Separate wood and whitewashed panels create a credible frontage.
    for xi in range(5):
        xx = x - w * .45 + xi * w * .225
        box("Old_wood_half_timber_post",
            (xx, y_front - .10, z0 + height * .50),
            (.23, .36, height), "weathered_wood", .02,
            frame_id, instance, anchor)
    for level in (z0 + .16, z0 + 3.20, z0 + height - .22):
        box("Structural_floor_plate",
            (x, y_front - .08, level),
            (w + .35, .40, .27), "dark_wood", .026,
            frame_id, instance, anchor)
    for yy in (y_front + .24, y + d * .42):
        for side in (-1, 1):
            xx = x + side * w * .47
            rod("Knee_brace_timber",
                (xx - side * .72, yy, z0 + height * .81),
                (xx, yy, z0 + height * .67),
                .10, "dark_wood", asset_id=frame_id,
                instance=instance, anchor=anchor)
    # Shop entrance and windows: front doors lower level, lattice upstairs.
    door_frame(x - w * .25, y_front - .27, min(3.0, height * .53),
               anchor, instance)
    window_lattice(x + w * .22, y_front - .28, z0 + 1.90,
                   w * .36, 1.48, instance=instance, anchor=anchor)
    if floors == 2:
        for dx in (-w * .23, w * .24):
            window_lattice(x + dx, y_front - .27, z0 + 4.61,
                           w * .31, 1.26, instance=instance, anchor=anchor)
        # Low upper-level wood balcony and roof support brackets.
        box("Upper_balcony_sill",
            (x, y_front - .50, z0 + 3.28),
            (w * .88, .70, .18), "weathered_wood",
            .022, frame_id, instance, anchor)
        for i in range(11):
            xx = x - w * .40 + i * w * .08
            box("Open_wood_balustrade",
                (xx, y_front - .82, z0 + 3.70),
                (.06, .07, .82), "dark_wood",
                .005, frame_id, instance, anchor)
    ridge = z0 + height + (1.55 if floors == 2 else 1.35)
    add_roof(origin, width, depth, ridge, instance)
    # Older shops have more deep eaves near the camera.
    for i in range(6):
        xx = x - w * .43 + i * w * .172
        rod("Scalloped_eave_bracket",
            (xx, y_front - .30, z0 + height - .18),
            (xx, y_front - .81, z0 + height + .13),
            .052, "dark_wood", asset_id=frame_id,
            instance=instance, anchor=anchor)


def lantern(pos, radius=.38):
    x, y, z = pos
    box("Lantern_eaves_rope", (x, y, z + .32),
        (.035, .035, .64), "dark_wood", .004)
    ico("Old_amber_paper_lantern", (x, y, z), (radius * 1.45,
        radius * 1.26, radius * 1.9),
        "lantern", detail=2, rough=.04)
    for ang in (0, math.pi / 2):
        rod("Lantern_fine_timber_cage",
            (x - math.cos(ang) * radius * .56,
             y - math.sin(ang) * radius * .50, z - radius * .64),
            (x - math.cos(ang) * radius * .56,
             y - math.sin(ang) * radius * .50, z + radius * .64),
            .019, "dark_wood")
    bpy.ops.object.light_add(type="POINT", location=pos)
    lamp = bpy.context.object
    lamp.name = "Warm_lantern_accent_not_neon"
    lamp.data.energy = 65
    lamp.data.color = (1.0, .66, .34)
    lamp.data.shadow_soft_size = .46


def village_props():
    # These are scene dressing, NOT silently counted as new P0 entries.
    for x, y, h in ((-11.5, -.1, 2.7), (-6.5, 11.3, 2.1),
                    (-2.0, 17.1, 2.0)):
        lantern((x, y, h))
    # Pottery/jars/crates add reference-image human scale and lived-in feel.
    for i in range(28):
        x = rng.uniform(-11.5, -4.0)
        y = rng.choice((.4, 1.3, 10.6, 12.4)) + rng.uniform(-.5, .5)
        z = .35 + rng.uniform(.05, .18)
        if rng.random() < .58:
            ico("Aged_ceramic_market_jar", (x, y, z),
                (.43, .44, .74), "wet_stone", detail=2, rough=.07)
        else:
            box("Timber_merchant_crate_stacking", (x, y, z),
                (.58, .48, .64), "weathered_wood", .027)
    for i in range(14):
        x = rng.uniform(-10, -4)
        y = rng.uniform(-2, 13)
        if -5.7 < x < -3.8:
            continue
        box("Lived_in_little_wood_shelf", (x, y, .50),
            (.7, .5, .87), "dark_wood", .016)


def cloth_stall_front():
    center = (-5.2, 8.8, 0)
    x, y, _ = center
    aid = "ENV_STALL_MARKET_A002"
    for side in (-1, 1):
        for fb in (-1, 1):
            box("Joined_market_stall_post",
                (x + side * 1.84, y + fb * 1.05, 1.35),
                (.18, .18, 2.70), "weathered_wood", .015,
                aid, 0, center)
    box("Vendor_counter_with_visible_apron",
        (x, y - .29, 1.03), (3.70, 1.82, .27),
        "dark_wood", .022, aid, 0, center)
    box("Deep_customer_fascia_board",
        (x, y - 1.09, .84), (3.59, .105, .40),
        "weathered_wood", .014, aid, 0, center)
    verts, faces = [], []
    cols, rows = 24, 19
    for j in range(rows):
        yy = y - 1.42 + j / (rows - 1) * 2.95
        for i in range(cols):
            xx = x - 2.03 + i / (cols - 1) * 4.06
            u, v = i / (cols - 1), j / (rows - 1)
            z = (3.05 - .42 * v - .11 * math.sin(math.pi * v)
                 + .034 * math.sin(u * math.tau * 6))
            verts.append((xx, yy, z))
    for j in range(rows - 1):
        for i in range(cols - 1):
            k = j * cols + i
            faces.append((k, k + 1, k + cols + 1, k + cols))
    surface_mesh("Fine_weathered_sagging_canvas_awning", verts, faces,
                 "old_cloth", aid, 0, center)
    for y_edge, z in ((y - 1.40, 3.0), (y + 1.42, 2.62)):
        box("Cross_ridge_under_canopy", (x, y_edge, z),
            (4.1, .15, .10), "dark_wood", .01, aid, 0, center)


def pine_foliage_cluster(name, center, direction, length, width, thickness,
                         surface, asset_id, instance, anchor):
    """Closed, tapered, lobed foliage mass with a natural branch direction.

    This replaces the old flattened ico-sphere pads. Cross-sections vary in
    width and thickness along the spray so each bough has a readable tapered
    silhouette rather than a stack of identical discs.
    """
    axis = Vector((direction[0], direction[1], 0))
    if axis.length < 1e-5:
        axis = Vector((1, 0, 0))
    axis.normalize()
    side = Vector((-axis.y, axis.x, 0))
    origin = Vector(center) - axis * length * .22
    profiles = (
        (0.00, .06, .05), (0.16, .40, .42), (0.38, .73, .78),
        (0.61, .78, .88), (0.82, .48, .56), (1.00, .035, .035),
    )
    segments = 12
    vertices = []
    for t, width_factor, thickness_factor in profiles:
        for j in range(segments):
            angle = j * math.tau / segments
            lobes = (1.0 + .075 * math.sin(angle * 3.0 + t * 8.0)
                     + .045 * math.cos(angle * 5.0 - t * 11.0))
            point = (
                origin + axis * (length * t)
                + side * (math.cos(angle) * width * width_factor * lobes)
                + Vector((0, 0, math.sin(angle) *
                          thickness * thickness_factor * lobes))
            )
            vertices.append(tuple(point))
    faces = [tuple(reversed(tuple(range(segments))))]
    for ring in range(len(profiles) - 1):
        for j in range(segments):
            a = ring * segments + j
            b = ring * segments + (j + 1) % segments
            c = (ring + 1) * segments + (j + 1) % segments
            d = (ring + 1) * segments + j
            faces.append((a, b, c, d))
    last = (len(profiles) - 1) * segments
    faces.append(tuple(last + j for j in range(segments)))
    obj = surface_mesh(name, vertices, faces, surface,
                       asset_id, instance, anchor)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def old_pine(location, height, asset_id, instance):
    """Curved trunk and lateral boughs with tapered, layered needle sprays.

    Branch rotation and spray spread vary by position and seed. One old pine
    and one compact tree share the same existing P0 provenance.
    """
    x, y, base = location
    anchor = location
    old = asset_id == "ENV_PINE_A001"
    trunk_points = []
    for i in range(9):
        t = i / 8
        trunk_points.append((
            x + .40 * t * t + math.sin(t * 5) * .19,
            y + .18 * t + math.sin(t * 3.2) * .17,
            base + height * (.02 + .89 * t),
        ))
    for i in range(8):
        rod("Old_pine_curved_tapered_trunk",
            trunk_points[i], trunk_points[i + 1],
            .26 * (1 - .57 * i / 8),
            "bark", verts=12,
            asset_id=asset_id, instance=instance, anchor=anchor)
    count = 15 if old else 12
    for i in range(count):
        t = .24 + .68 * (i / count)
        pivot_index = min(8, max(0, int(t * 8)))
        a = Vector(trunk_points[pivot_index])
        angle = 2.39996 * i + rng.uniform(-.20, .20)
        spread = (4.7 if old else 3.4) * (1 - .42 * t)
        spread *= rng.uniform(.78, 1.24)
        bend = Vector((
            math.cos(angle) * spread,
            math.sin(angle) * spread * .75,
            height * rng.uniform(-.06, .10),
        ))
        tip = a + bend
        rod("Long_spreading_pine_branch", a, tip,
            .12 * (1 - .4 * t), "bark", verts=9,
            asset_id=asset_id, instance=instance, anchor=anchor)
        for j, frac in enumerate((.55, .76, .93)):
            center = a.lerp(tip, frac)
            for side in (-1, 1):
                offset_angle = angle + side * rng.uniform(.35, .75)
                offset = rng.uniform(.32, .77)
                side_tip = center + Vector((
                    math.cos(offset_angle) * offset,
                    math.sin(offset_angle) * offset * .75,
                    rng.uniform(-.10, .20),
                ))
                rod("Thin_pine_needle_spray_branch", center, side_tip,
                    .031, "bark", verts=7,
                    asset_id=asset_id, instance=instance, anchor=anchor)
                size = rng.uniform(.88, 1.30)
                direction = (math.cos(offset_angle), math.sin(offset_angle))
                # A tapered, lobed bough follows its branch instead of using
                # an identical flattened sphere for every foliage pad.
                pine_foliage_cluster(
                    "Long_tapered_pine_needle_spray", side_tip, direction,
                    length=1.72 * size, width=.54 * size,
                    thickness=.24 * size,
                    surface="pine_needles" if rng.random() < .76 else "pine_tip",
                    asset_id=asset_id, instance=instance, anchor=anchor,
                )
                # Leaf tips break the spray silhouette at near-camera scales.
                if j == 2:
                    for k in range(3):
                        phi = offset_angle + (k - 1) * .40
                        end = side_tip + Vector((
                            math.cos(phi) * .75,
                            math.sin(phi) * .65, .04,
                        ))
                        rod("Pine_small_shoots", side_tip, end,
                            .026, "pine_needles", verts=5,
                            asset_id=asset_id, instance=instance, anchor=anchor)


def bamboo_grove(origin, count=17):
    aid = "ENV_BAMBOO_A001"
    x0, y0, z0 = origin
    for i in range(count):
        azimuth = 2.399963 * i
        radial = 1.15 * math.sqrt((i + .2) / count)
        x = x0 + math.cos(azimuth) * radial
        y = y0 + math.sin(azimuth) * radial * .65
        h = rng.uniform(3.6, 5.7)
        radius = rng.uniform(.048, .085)
        rod("Fine_jointed_bamboo_culm", (x, y, z0),
            (x + .04, y, z0 + h), radius,
            "foliage", verts=10, asset_id=aid,
            anchor=origin)
        for node in range(1, 8):
            zz = z0 + h * node / 8
            ico("Raised_bamboo_joint", (x, y, zz),
                (radius * 2.6, radius * 2.6, .057),
                "foliage", detail=1, rough=.02,
                asset_id=aid, anchor=origin)
        for branch in range(5):
            level = .45 + branch * .10
            theta = azimuth + branch * 1.13
            pos = Vector((x, y, z0 + h * level))
            tip = pos + Vector((
                math.cos(theta) * .63,
                math.sin(theta) * .59,
                .15,
            ))
            rod("Bamboo_leafy_fork", pos, tip,
                .018, "foliage", verts=6, asset_id=aid, anchor=origin)
            for leaf_no in range(5):
                theta2 = theta + (leaf_no - 2) * .28
                leaf_tip = tip + Vector((
                    math.cos(theta2) * rng.uniform(.5, .80),
                    math.sin(theta2) * rng.uniform(.42, .72),
                    rng.uniform(-.04, .15),
                ))
                rod("Slender_lanceolate_bamboo_leaf", tip, leaf_tip,
                    .028, "foliage", verts=5,
                    asset_id=aid, anchor=origin, taper=.04)


def scene_trees_and_dressing():
    old_pine((9.4, 23, 4.0), 8.8, "ENV_PINE_A001", 0)
    old_pine((14, 14, 1.3), 10.1, "ENV_PINE_A001", 1)
    old_pine((2.5, 32, 1.8), 7.6, "ENV_PINE_A002", 0)
    bamboo_grove((3.4, 23.0, 0.2))
    bamboo_grove((16.2, 23.7, 1.0))
    for i in range(65):
        x = rng.uniform(-12, 18)
        y = rng.uniform(5, 33)
        if abs(x + 2.1) < 2.6 or abs(x - river_center(y)) < 1.9:
            continue
        z = terrain_height(x, y) + .25
        ico("Shrub_canopy_uneven_groundcover",
            (x, y, z),
            (rng.uniform(.38, .90),
             rng.uniform(.27, .77), rng.uniform(.22, .58)),
            "foliage", detail=1, rough=.17)
    # A pale distant mountain waterfall, as scene VFX not a new static P0 ID.
    vertices = []
    for y in (52.1, 52.4):
        for z in (4, 6, 8, 10, 12, 14):
            vertices.append((-1.25 + math.sin(z * 2.0) * .18, y, z))
    faces = []
    for i in range(5):
        faces.append((i, i + 1, 7 + i, 6 + i))
    surface_mesh("Distant_faint_mountain_waterfall",
                 vertices, faces, "water")


def add_distance_mist():
    """Distance-only valley fog, never obscuring the nearest hero facade."""
    m = bpy.data.materials.new("HERO_valley_distance_mist")
    m.use_nodes = True
    nodes = m.node_tree.nodes
    nodes.clear()
    volume = nodes.new("ShaderNodeVolumePrincipled")
    volume.inputs["Density"].default_value = .012
    volume.inputs["Color"].default_value = (.73, .80, .79, 1)
    output = nodes.new("ShaderNodeOutputMaterial")
    m.node_tree.links.new(volume.outputs["Volume"], output.inputs["Volume"])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 52, 13))
    fog = bpy.context.object
    fog.name = "Misty_far_valley_depth_layer"
    fog.dimensions = (82, 56, 35)
    fog.data.materials.append(m)


def build_hero_scene():
    """Build the first semi-realistic style sample in visible-detail order."""
    stages = (
        ("01/08", "terrain and creek banks", build_ground),
        ("02/08", "water, eroded rocks and wet surfaces", build_river),
        ("03/08", "irregular hand-laid stone path", build_road),
        ("04/08", "timber bridge and structural joinery", build_bridge),
    )
    for label, description, builder in stages:
        print("[A001 STYLE " + label + "] " + description, flush=True)
        builder()
    print("[A001 STYLE 05/08] main market shop and roof details", flush=True)
    shop_building((-9.6, 2.1, 0), 9.7, 7.2, floors=2, instance=0)
    shop_building((-5.8, 14.7, .22), 8.2, 6.5, floors=1, instance=1)
    print("[A001 STYLE 06/08] market stall and lived-in dressing", flush=True)
    cloth_stall_front()
    village_props()
    print("[A001 STYLE 07/08] mountain steps, cave and layered cliffs", flush=True)
    build_steps_and_cliff()
    build_far_mountains()
    print("[A001 STYLE 08/08] pine, bamboo and valley atmosphere", flush=True)
    scene_trees_and_dressing()
    add_distance_mist()


def render_image(path):
    bpy.context.scene.render.filepath = str(path)
    print("[A001 RENDER] Starting " + path.name, flush=True)
    bpy.ops.render.render(write_still=True)
    if not path.is_file() or path.stat().st_size < 10000:
        raise RuntimeError("Blender did not create a useful scene preview: " + str(path))
    print("[A001 RENDER] Finished " + path.name +
          " (" + str(path.stat().st_size) + " bytes)", flush=True)


def export_replacement_candidates(folder):
    """Exports existing P0 IDs under a separate, non-destructive candidate tree.

    Blender procedural shader nodes may not survive FBX import into Unreal.
    Therefore these exports are GEOMETRY CANDIDATES, never engine-ready PBR.
    """
    folder.mkdir(parents=True, exist_ok=True)
    export_qa = {}
    for export_index, aid in enumerate(HERO_IDS, start=1):
        print("[A001 EXPORT {0:02d}/{1:02d}] {2}".format(
            export_index, len(HERO_IDS), aid), flush=True)
        originals = [obj for obj in groups.get((aid, 0), ())
                     if obj.type == "MESH"]
        if not originals:
            continue
        if any(not obj.data.uv_layers or not obj.data.materials
               for obj in originals):
            raise RuntimeError("HERO candidate missing UV0/material: " + aid)
        pivot = Vector(anchors.get(aid, (0, 0, 0)))
        duplicates = []
        for source in originals:
            duplicate = source.copy()
            duplicate.data = source.data.copy()
            bpy.context.collection.objects.link(duplicate)
            duplicate.name = "SM_" + aid + "_" + source.name
            duplicate.matrix_world = source.matrix_world.copy()
            duplicate.location -= pivot
            duplicates.append(duplicate)
        bpy.ops.object.select_all(action="DESELECT")
        for duplicate in duplicates:
            duplicate.select_set(True)
        bpy.context.view_layer.objects.active = duplicates[0]
        fbx = folder / ("SM_" + aid + "_HERO_CANDIDATE.fbx")
        try:
            bpy.ops.export_scene.fbx(
                filepath=str(fbx), use_selection=True,
                axis_forward="-Y", axis_up="Z", apply_unit_scale=True,
                use_mesh_modifiers=True, path_mode="AUTO",
                add_leaf_bones=False,
            )
            if not fbx.is_file() or fbx.stat().st_size < 1000:
                raise RuntimeError("Candidate FBX not written: " + str(fbx))
            # First-level exports capture the on-screen assembly grouped
            # by old P0 provenance. They are NOT size-normalized drop-in
            # replacements for the originally budgeted single modules.
            coords = [
                duplicate.matrix_world @ Vector(corner)
                for duplicate in duplicates for corner in duplicate.bound_box
            ]
            extent = [round(max(v[axis] for v in coords) -
                            min(v[axis] for v in coords), 4)
                      for axis in range(3)]
            export_qa[aid] = {
                "object_count": len(duplicates),
                "scene_assembly_dimensions_m": extent,
                "fbx": str(fbx),
                "fbx_bytes": fbx.stat().st_size,
                "original_p0_id_provenance": aid,
                "dimension_matched_drop_in": False,
                "target_status": "ART_TARGET_NOT_APPROVED",
                "shader_limit": "Procedural Blender node PBR not baked for UE5",
            }
        finally:
            bpy.ops.object.select_all(action="DESELECT")
            for duplicate in duplicates:
                bpy.data.objects.remove(duplicate, do_unlink=True)
    expected = set(HERO_IDS)
    if set(export_qa) != expected:
        raise RuntimeError(
            "Missing upgraded P0 geometry groups: " +
            str(sorted(expected - set(export_qa)))
        )
    return export_qa


def write_review(output, args, evidence):
    reference_html = ""
    if args.reference_image:
        reference = args.reference_image.expanduser().resolve()
        if not reference.is_file() or reference.suffix.lower() not in (
            ".png", ".jpg", ".jpeg", ".webp",
        ):
            raise RuntimeError("Expected an existing reference PNG/JPEG/WebP: " +
                               str(reference))
        copied = output / ("reference_A001" + reference.suffix.lower())
        shutil.copy2(reference, copied)
        reference_html = (
            "<figure><img src='" + copied.name + "' alt='User target A001'>"
            "<figcaption>Target A001 (user supplied)</figcaption></figure>"
        )
    cards = [
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<title>Valley market A001 Hero Shot — art comparison</title>",
        "<style>body{background:#20241f;color:#e6e9e5;"
        "font:15px system-ui;margin:28px auto;max-width:1400px;padding:0 24px}"
        "h1{font-size:24px}.images{display:grid;"
        "grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:12px}"
        "figure{margin:0}img{width:100%;border:1px solid #565e54}"
        "figcaption{color:#c2c9c1;margin:9px 0}a{color:#b3d9c4}"
        "code{font-size:13px}</style></head><body>",
        "<h1>山谷坊市 · A001 半写实国风样板 v1</h1>",
        "<p>风格定位：SEMI_REALISTIC_CHINESE_FANTASY。以可信结构、"
        "艺术化自然剪影、多尺度 PBR 和柔和自然光实现半写实表现。"
        "同一相机、同一画幅：先空间白盒，再将既有 P0 ID 替换成"
        "候选几何。若目标图尚未在本机指定，直接拿你最初"
        "上传的参考图与右侧新版渲染并排查看。</p>",
        "<div class='images'>",
        reference_html,
        "<figure><img src='01_blockout.png'>"
        "<figcaption>01 同镜头空间白盒（构图与尺度）</figcaption></figure>",
        "<figure><img src='02_hero.png'>"
        "<figcaption>02 升级后：建筑叠瓦、石路、桥、溪、松树与岩体</figcaption></figure>",
        "</div>",
        "<p><a href='scene_hero.blend'>编辑 Blender 场景</a> "
        "| <a href='run_summary.json'>输出报告</a></p>",
        "<p>FBX 是按旧 P0 ID 标记的场景装配几何候选，"
        "尚未按原模块尺寸归一，不能直接覆盖正式资产。"
        "程序材质尚未烘焙为 UE5 PBR。"
        "此图为第一轮需人工对标的场景，并非声称已经复刻参考渲染。</p>",
        "<p><strong>待审核重点：</strong>相机角度与近景商铺比例、"
        "屋檐与瓦片真实度、石板路错缝、溪水湿石、"
        "远山与雾气层级、树冠形态。请集中指出差距最大的区域。</p>",
        "</body></html>",
    ]
    (output / "review.html").write_text("\n".join(cards), encoding="utf-8")


def package_review_evidence(output):
    """One small ZIP for a single consolidated art-direction review."""
    review_files = [
        output / "review.html", output / "run_summary.json",
        output / "01_blockout.png", output / "02_hero.png",
    ]
    review_files += list(output.glob("reference_A001.*"))
    for path in review_files:
        if not path.is_file() or path.stat().st_size < 100:
            raise RuntimeError("Review evidence missing or empty: " + str(path))
    archive_path = output / "valley_hero_a001_review_bundle.zip"
    with zipfile.ZipFile(archive_path, "w",
                         compression=zipfile.ZIP_DEFLATED,
                         compresslevel=5) as bundle:
        bundle.writestr(
            "REVIEW_SCOPE.txt",
            "Target: user supplied valley-market scene reference A001.\n"
            "Style: SEMI_REALISTIC_CHINESE_FANTASY, art-directed game assets.\n"
            "01_blockout.png and 02_hero.png use the same camera.\n"
            "Optional reference_A001 image is the actual user-supplied target.\n"
            "This is a FIRST reference-led scene candidate, not a matching-quality claim.\n"
            "Full editable scene and geometry-only FBX candidates are in the local folder.\n"
            "Blender procedural materials need baking/rebuild for UE5.\n"
            "No P0 inventory or official approval status was modified.\n",
        )
        for file in sorted(review_files):
            bundle.write(file, arcname=file.name)
    return archive_path


def main():
    settings = args_parse()
    if settings.resolution < 512 or settings.resolution > 2048:
        raise ValueError("Output resolution must be 512..2048 pixels")
    output = settings.output.expanduser().resolve()
    # The PowerShell launcher creates the folder and opens blender.log
    # before Blender starts. Those log files are not existing art outputs.
    # Refuse only when a previous scene/render/asset is actually present.
    if output.exists() and any(
        p.name not in (
            "contracts.log", "contracts.stdout.log", "contracts.stderr.log",
            "blender.log", "blender.stdout.log", "blender.stderr.log",
        )
        for p in output.iterdir()
    ):
        raise FileExistsError("Never overwrite a previous Hero Shot review: " +
                              str(output))
    output.mkdir(parents=True, exist_ok=True)
    report = {
        "style_profile": STYLE_PROFILE,
        "reference": "User-supplied valley market A001 target; "
                     "local reference file optional",
        "stage": "REFERENCE_LED_HERO_CANDIDATE_NOT_APPROVED",
        "existing_p0_ids": HERO_IDS,
        "added_new_p0_ids": [],
        "geometry_export_scope": "SCENE_ASSEMBLY_WITH_P0_PROVENANCE_NOT_DROP_IN",
        "npc_training_started": False,
        "ue5_import_verified": False,
        "render_resolution": settings.resolution,
        "output": str(output),
    }
    # First build camera-correct layout blockout and render it separately.
    print("[A001] Preparing locked-camera blockout", flush=True)
    reset()
    render_setup(settings.resolution, settings.cycles)
    blockout_scene()
    block_camera = bpy.context.scene.camera
    block_pose = (
        tuple(block_camera.location),
        tuple(block_camera.rotation_euler),
        block_camera.data.lens,
    )
    render_image(output / "01_blockout.png")
    # Clear only the in-memory scene; blockout PNG remains as evidence.
    print("[A001] Blockout complete; preparing semi-realistic style pass", flush=True)
    reset()
    rng.seed(20261110)  # Keep Hero assets stable if blockout geometry changes.
    render_setup(settings.resolution, settings.cycles)
    hero_camera = bpy.context.scene.camera
    hero_pose = (
        tuple(hero_camera.location),
        tuple(hero_camera.rotation_euler),
        hero_camera.data.lens,
    )
    if any(abs(x - y) > 1e-6 for a, b in zip(block_pose[:2], hero_pose[:2])
           for x, y in zip(a, b)) or abs(block_pose[2] - hero_pose[2]) > 1e-6:
        raise RuntimeError("Reference camera drift between blockout and Hero")
    report["same_camera_verified"] = True
    build_hero_scene()
    report["hero_meshes"] = sum(o.type == "MESH" for o in bpy.data.objects)
    report["scene_camera"] = list(bpy.context.scene.camera.location)
    report["camera_lens_mm"] = bpy.context.scene.camera.data.lens
    report["geometry_groups"] = {
        aid: len(groups.get((aid, 0), ())) for aid in HERO_IDS
    }
    if any(count < 1 for count in report["geometry_groups"].values()):
        raise RuntimeError("A required existing P0 ID lacks hero geometry")
    print("[A001] Saving editable Blender scene", flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "scene_hero.blend"))
    render_image(output / "02_hero.png")
    if not settings.skip_export:
        report["replacement_candidate_exports"] = export_replacement_candidates(
            output / "hero_replacements"
        )
    else:
        report["replacement_candidate_exports"] = "SKIPPED_BY_REQUEST"
    (output / "run_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("[A001] Writing offline review page and evidence bundle", flush=True)
    write_review(output, settings, report)
    archive_path = package_review_evidence(output)
    print("One-file art review:", archive_path, flush=True)
    print("Hero Shot A001 stage outputs:", output, flush=True)
    print("Offline review:", output / "review.html", flush=True)
    print("STATUS: reference-driven first scene; not target-art approved", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(3)
