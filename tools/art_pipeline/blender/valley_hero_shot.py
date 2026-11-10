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
    # Eight vertices with nonuniform cracks; top/bottom + sealed sides.
    count = rng.choice((7, 8, 9))
    angles = [i * math.tau / count for i in range(count)]
    outline = [(math.cos(a) * rx * rng.uniform(.77, 1.09),
                math.sin(a) * ry * rng.uniform(.76, 1.09))
               for a in angles]
    vertices = [
        (cx + dx, cy + dy, z + rng.uniform(-.020, .023))
        for dx, dy in outline
    ]
    vertices += [(cx + dx * 1.02, cy + dy * 1.02, z - thickness)
                 for dx, dy in outline]
    faces = [tuple(reversed(tuple(range(count)))),
             tuple(range(count, count * 2))]
    for i in range(count):
        j = (i + 1) % count
        faces.append((i, j, j + count, i + count))
    return surface_mesh(name, vertices, faces, surface, asset_id,
                        instance, anchor)


def build_road():
    anchor = (-2.0, -6.0, 0)
    for row in range(36):
        y = -10 + row * 1.06
        mid = -2.4 + .12 * y - .16 * math.sin(y * .19)
        width = 5.25 if y < 8 else max(3.3, 5.25 - .07 * (y - 8))
        columns = 6
        for col in range(columns):
            # Alternating stagger, irregular block sizes, visible gaps.
            x = mid + (col + .5 - columns / 2) * width / columns
            x += (.19 if row % 2 else -.16) + rng.uniform(-.10, .10)
            dx = width / columns * rng.uniform(.36, .48)
            dy = .52 * rng.uniform(.72, .98)
            zz = terrain_height(x, y) + .25 + rng.uniform(-.021, .025)
            rounded_paver(
                "Old_staggered_roadstone", x, y, zz, dx, dy,
                thickness=.15, surface="dry_stone" if rng.random() > .20
                else "wet_stone", asset_id="ENV_ROAD_STONE_A001",
                instance=0, anchor=anchor,
            )
            if rng.random() < .20:
                ico("Moss_in_stone_joint",
                    (x + dx * .86, y + dy * .76, zz - .02),
                    (.08, .16, .06), "moss", detail=1,
                    asset_id="ENV_ROAD_STONE_A003", anchor=anchor,
                    rough=.12)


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


def build_steps_and_cliff():
    # Ascending curved stair route and an unblocked cave arch carved
    # into surrounding cliff mass. No black solid plane in the passage.
    for i in range(17):
        y = 7.8 + i * 1.38
        x = 10.7 + .12 * i + math.sin(i * .34) * .31
        z = 1.18 + i * .19
        rounded_paver("Rugged_mountain_path_step", x, y, z,
                      1.04 + rng.random() * .26, .64, .24,
                      "dry_stone", "ENV_ROAD_STONE_A003", instance=1,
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
        (16, 23, 9, (12, 17, 18)),
        (18, 38, 13, (16, 17, 26)),
        (21, 48, 17, (19, 19, 34)),
        (-10, 48, 13, (15, 15, 27)),
        (0, 58, 20, (16, 20, 42)),
        (22, 64, 23, (22, 22, 46)),
    ):
        ico("Huge_stratified_valley_cliff", (x, y, z), size,
            "sky_mountain", detail=4, rough=.29)




def gable_z(x, half_width, ridge_height, pitch=.49):
    # Positive ridge and explicitly lower lateral eaves; never a valley roof.
    return ridge_height - abs(x) * pitch


def add_roof(base, width, depth, ridge, instance=0, pitch=.49):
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
                    z = top - side * xx * .49 + bump + irregular
                    tile_top.append((center_x + side * xx, y + yy, z))
                bottom = [(a, b, c - .052) for a, b, c in tile_top]
                off = len(tile_vertices)
                tile_vertices.extend(tile_top + bottom)
                tile_faces.extend(
                    tuple(off + v for v in face)
                    for face in (
                        (0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1),
                        (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0),
                    )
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
    box("Window_sunken_plaster", (x, y - .077, z),
        (w * .87, .06, h * .85), "plaster", .006, aid, instance, anchor)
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
    box("Weathered_main_facade_plaster",
        (x, y_front + .06, z0 + height * .59),
        (w * .98, .22, height * .80), "plaster", .009,
        wall_id, instance, anchor)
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
