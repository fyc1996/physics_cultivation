"""Generate any one of the 31 remaining P0 environment props (Blender 5.2).

Data-driven, bounded primitive composition; no network or external assets.
Each component is a closed mesh shell with an explicit surface tag. The OBJ
and companion MTL preserve those tags for the shared multi-surface PBR pass.
The model deliberately remains an ART PROTOTYPE; Blender/UE QA is separate.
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
from mathutils import Vector, noise

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from generate_wood_crate import add_timber

MANIFEST = HERE.parent / "config" / "p0_remaining_assets.json"
SURFACE_COLORS = {
    "wood": (0.435, 0.333, 0.250),
    "bark": (0.285, 0.225, 0.185),
    "stone": (0.34, 0.40, 0.40),
    "foliage": (0.18, 0.29, 0.20),
    "herb": (0.30, 0.44, 0.31),
    "plaster": (0.66, 0.64, 0.58),
    "fabric": (0.48, 0.37, 0.32),
    "earth": (0.35, 0.28, 0.22),
    "void": (0.064, 0.072, 0.070),
    "jade": (0.34, 0.51, 0.46),
}
MAX_POLYGONS = 50000


def arguments():
    raw = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset-id", required=True)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--checkpoint-file", type=Path)
    return ap.parse_args(raw)


def lookup(asset_id):
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if data["schema_version"] != 1 or data["scope"]["remaining_count"] != 31:
        raise RuntimeError("Unsupported or incomplete P0 manifest")
    matches = [p for p in data["specs"] if p["asset_id"] == asset_id]
    if len(matches) != 1 or not matches[0]["enabled"]:
        raise ValueError("Unknown/disabled P0 remaining asset: " + asset_id)
    if asset_id in data["scope"]["existing_visual_prototypes"]:
        raise RuntimeError("Refusing to regenerate a frozen visual prototype")
    return matches[0]


def closed_ring_faces(section_count):
    """Pure manifold faces for four-vertex loft rings, including both caps."""
    if section_count < 2:
        raise ValueError("A leaf loft needs at least two sections")
    faces = [(3, 2, 1, 0)]
    for k in range(section_count - 1):
        for edge in range(4):
            nxt = (edge + 1) % 4
            faces.append((
                k * 4 + edge, k * 4 + nxt,
                (k + 1) * 4 + nxt, (k + 1) * 4 + edge,
            ))
    end_base = (section_count - 1) * 4
    faces.append(tuple(end_base + x for x in range(4)))
    return faces


def closed_sheet_faces(cols, rows):
    """Pure closed top+bottom grid and four sewn sides for rigid fabric."""
    if cols < 2 or rows < 2:
        raise ValueError("Fabric sheet needs a two-dimensional grid")
    stride = rows * cols
    faces = []
    for j in range(rows - 1):
        for i in range(cols - 1):
            v = j * cols + i
            faces.append((v, v + 1, v + cols + 1, v + cols))
            faces.append((
                stride + v + cols, stride + v + cols + 1,
                stride + v + 1, stride + v,
            ))
    for i in range(cols - 1):
        faces.append((i + 1, i, stride + i, stride + i + 1))
        v = (rows - 1) * cols + i
        faces.append((v, v + 1, stride + v + 1, stride + v))
    for j in range(rows - 1):
        v = j * cols
        faces.append((v, v + cols, stride + v + cols, stride + v))
        v = j * cols + cols - 1
        faces.append((v + cols, v, stride + v, stride + v + cols))
    return faces


class Builder:
    def __init__(self, spec, seed):
        self.spec = spec
        self.w, self.d, self.h = (v / 100 for v in spec["target_dimensions_cm"])
        self.rng = random.Random(seed)
        self.parts = []
        self.surfaces = {}
        self.part_counts = {}
        self.design_checks = {}

    def material(self, surface):
        if surface not in SURFACE_COLORS:
            raise ValueError("Unexpected procedural material: " + surface)
        if surface not in self.surfaces:
            mat = bpy.data.materials.new("P0_SURFACE_" + surface)
            mat.diffuse_color = (*SURFACE_COLORS[surface], 1)
            self.surfaces[surface] = mat
        return self.surfaces[surface]

    def track(self, obj, name, surface):
        obj.name = name
        obj.data.materials.clear()
        obj.data.materials.append(self.material(surface))
        self.parts.append(obj)
        self.part_counts[name] = self.part_counts.get(name, 0) + 1
        return obj

    def box(self, name, center, size, surface="wood", grain="X", bevel=0.002):
        if min(size) <= 0:
            raise RuntimeError("Box has nonpositive dimensions: " + name)
        obj = add_timber(name, center, size, grain, self.rng.randrange(4), bevel)
        return self.track(obj, name, surface)

    def tube(self, name, center, radius, height, surface="bark",
             top_radius=None, vertices=12, rot=None):
        bpy.ops.mesh.primitive_cone_add(
            vertices=vertices, radius1=radius,
            radius2=(radius if top_radius is None else top_radius),
            depth=height, end_fill_type="NGON", location=center,
        )
        obj = bpy.context.object
        if rot is not None:
            obj.rotation_euler = rot
        return self.track(obj, name, surface)

    def oval(self, name, center, size, surface="foliage", rough=0.0,
             rot=None, subdivisions=2):
        bpy.ops.mesh.primitive_ico_sphere_add(
            subdivisions=subdivisions, radius=1, location=center
        )
        obj = bpy.context.object
        if rough:
            # Coherent low-frequency surface deformation, not independent
            # per-vertex spikes that turn small natural rocks into gemstones.
            offset = Vector((self.rng.random() * 7, self.rng.random() * 7, 1.3))
            for vert in obj.data.vertices:
                n = noise.noise(vert.co * 2.15 + offset)
                j = 1 + rough * (0.72 * n + 0.10 *
                                (self.rng.random() - 0.5))
                vert.co *= j
        obj.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
        if rot:
            obj.rotation_euler = rot
        return self.track(obj, name, surface)

    def branch(self, name, root, tip, radius, surface="bark"):
        """Low-polygon closed tapered branch aimed between two 3D points."""
        start = Vector(root)
        end = Vector(tip)
        direction = end - start
        if direction.length < 0.001:
            raise ValueError("Zero-length plant branch")
        obj = self.tube(
            name, tuple((start + end) * .5), radius, direction.length,
            surface, top_radius=max(radius * .49, .001), vertices=8
        )
        obj.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
        return obj

    def leaf(self, name, start, end, width, surface="foliage",
             thickness=0.002, bend=0.12):
        """Closed tapered curved blade with aligned lengthwise UVs.

        Four cross-sections make a real blade silhouette and modest bend.
        No degenerate tip vertices, single-sided cards or alpha clip needed.
        The meshes remain separate watertight solids in the shared processor.
        """
        a = Vector(start)
        b = Vector(end)
        direction = b - a
        if direction.length < .006 or width <= .001 or thickness <= 0:
            raise ValueError("Degenerate plant leaf")
        direction.normalize()
        side = direction.cross(Vector((0, 0, 1)))
        if side.length < .05:
            side = direction.cross(Vector((0, 1, 0)))
        side.normalize()
        up = side.cross(direction).normalized()
        sections = (0.0, .28, .65, 1.0)
        breadths = (.25, 1.0, .84, .10)
        vertices = []
        for fraction, breadth in zip(sections, breadths):
            centre = a.lerp(b, fraction) + up * (
                bend * width * math.sin(math.pi * fraction)
            )
            lateral = side * (width * breadth * .5)
            thick = up * (thickness * .5)
            vertices.extend((
                tuple(centre - lateral + thick),
                tuple(centre + lateral + thick),
                tuple(centre + lateral - thick),
                tuple(centre - lateral - thick),
            ))
        faces = closed_ring_faces(len(sections))
        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        uv = mesh.uv_layers.new(name="UVMap")
        for polygon in mesh.polygons:
            for li in polygon.loop_indices:
                idx = mesh.loops[li].vertex_index
                uv.data[li].uv = (
                    sections[idx // 4] * .94 + .03,
                    (.03 if idx % 4 in (0, 3) else .97),
                )
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        return self.track(obj, name, surface)

    def cloth_panel(self, name, x_mid, width, depth, front_height,
                    rear_height, sag, surface="fabric"):
        """Closed shallow folded cloth sheet: U across and V front-to-back.

        Fabric is a watertight *static* mesh, not a cloth simulator. Sags
        between timber supports, has a pitched eave and small stitched folds.
        """
        cols, rows = 4, 13
        thick = .009
        vertices = []
        for layer in (0, 1):
            for j in range(rows):
                v = j / (rows - 1)
                y = (v - .5) * depth
                for i in range(cols):
                    u = i / (cols - 1)
                    x = x_mid + (u - .5) * width
                    z = (front_height * (1 - v) + rear_height * v
                         - sag * math.sin(math.pi * v)
                         + .009 * math.cos(math.pi * u * 3))
                    if layer == 1:
                        z -= thick
                    vertices.append((x, y, z))
        stride = rows * cols
        faces = closed_sheet_faces(cols, rows)
        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        uv = mesh.uv_layers.new(name="UVMap")
        for polygon in mesh.polygons:
            for li in polygon.loop_indices:
                idx = mesh.loops[li].vertex_index % stride
                uv.data[li].uv = (
                    .02 + .96 * ((idx % cols) / (cols - 1)),
                    .02 + .96 * ((idx // cols) / (rows - 1)),
                )
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        return self.track(obj, name, surface)

    def plank_line(self, name, total, count, mid, along="X", surface="wood", thickness=0.035):
        gap = 0.006
        size = (total - gap * (count - 1)) / count
        for i in range(count):
            offset = -total / 2 + size / 2 + (size + gap) * i
            c = list(mid)
            axis = "XYZ".index(along)
            c[axis] += offset
            dims = [total, total, thickness]
            dims[0 if along == "X" else 1] = size
            if along == "X":
                dims[1] = self.d * 0.65
            else:
                dims[0] = self.w * 0.7
            self.box(name, c, dims, surface, "Y" if along == "X" else "X")

    def finalise(self):
        if not self.parts:
            raise RuntimeError("Generator created no parts")
        # Bake object rotations AND translations into vertex positions so
        # joined mesh local coordinates and bounding-box calculations align.
        for part in self.parts:
            bpy.ops.object.select_all(action="DESELECT")
            part.select_set(True)
            bpy.context.view_layer.objects.active = part
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            if not part.data.uv_layers:
                layer = part.data.uv_layers.new(name="UVMap")
                for polygon in part.data.polygons:
                    for li in polygon.loop_indices:
                        co = part.data.vertices[part.data.loops[li].vertex_index].co
                        layer.data[li].uv = (co.x * 0.3 + 0.5, co.z * 0.3 + 0.5)
        bpy.ops.object.select_all(action="DESELECT")
        for part in self.parts:
            part.select_set(True)
        bpy.context.view_layer.objects.active = self.parts[0]
        bpy.ops.object.join()
        obj = bpy.context.object
        obj.name = "SRC_" + self.spec["asset_id"]
        obj.data.name = obj.name + "_Mesh"
        # Fit target asset dimensions exactly, preserve occupied fraction
        # within the geometry, and put bottom center at world Z=0.
        verts = obj.data.vertices
        lo = [min(v.co[i] for v in verts) for i in range(3)]
        hi = [max(v.co[i] for v in verts) for i in range(3)]
        spans = [hi[i] - lo[i] for i in range(3)]
        if min(spans) <= 1e-5:
            raise RuntimeError("Degenerate generated asset bounding box")
        targets = (self.w, self.d, self.h)
        for v in verts:
            for i in range(3):
                v.co[i] = (v.co[i] - lo[i]) * targets[i] / spans[i] - (
                    targets[i] * 0.5 if i < 2 else 0
                )
        obj.data.update()
        bpy.context.view_layer.update()
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        non_manifold = sum(not e.is_manifold for e in bm.edges)
        bm.free()
        if non_manifold:
            raise RuntimeError(f"Generated asset has {non_manifold} non-manifold edges")
        if not obj.data.uv_layers:
            raise RuntimeError("No UV layers on generated asset")
        if len(obj.data.polygons) > MAX_POLYGONS:
            raise RuntimeError("Generated asset exceeds the polygon budget")
        if not all(mat and mat.name.startswith("P0_SURFACE_") for mat in obj.data.materials):
            raise RuntimeError("Surface material tags lost during mesh join")
        metrics = {
            "dimensions_cm": [round(float(v) * 100, 3) for v in obj.dimensions],
            "parts": len(self.parts),
            "part_counts": self.part_counts,
            "design_checks": self.design_checks,
            "non_manifold_edges": non_manifold,
            "uv_layers": len(obj.data.uv_layers),
            "faces": len(obj.data.polygons),
            "surface_tags": sorted(self.surfaces),
        }
        for actual, target in zip(metrics["dimensions_cm"], self.spec["target_dimensions_cm"]):
            if abs(actual - target) > 0.1:
                raise RuntimeError(f"Failed exact dimensions {metrics['dimensions_cm']}")
        return obj, metrics


def rocks(b, kind):
    count = {"low_boulder": 2, "upright_boulder": 2, "stream_stones": 5}[kind]
    for i in range(count):
        x = (i / max(count - 1, 1) - .5) * b.w * (
            .48 if count <= 2 else .73
        )
        shape = 1.0 + .11 * math.sin(i * 2.27 + .4)
        if kind == "low_boulder":
            dims = (b.w * .76 * shape, b.d * .73, b.h * .73)
        elif kind == "upright_boulder":
            dims = (b.w * .68 * shape, b.d * .78, b.h * .90)
        else:
            dims = (b.w * .39 * shape, b.d * .53, b.h * (.49 + .06 * (i % 3)))
        height = dims[2]
        stone = b.oval(
            "Water_Worn_Boulder" if kind == "stream_stones" else "Weathered_Rock",
            (x, b.rng.uniform(-.12, .12) * b.d, height * .48),
            dims, "stone", rough=.35, subdivisions=3,
        )
        stone.rotation_euler = (
            b.rng.uniform(-.12, .12),
            b.rng.uniform(-.14, .14),
            b.rng.uniform(-.40, .40),
        )


def tree(b, kind):
    """Offset, broad pine crowns: asymmetrical old pine vs compact younger pine.

    Needle pads follow irregular primary/secondary branches rather than a
    repeated radial tier. The old pine has long, open lateral cloud crowns;
    the compact one has more clustered foliage lower on the stem.
    """
    h = b.h
    old = kind == "lean_pine"
    lean = .075 if old else -.035
    trunk = b.tube(
        "Irregular_Pine_Trunk", (0, 0, h * .475),
        b.w * (.050 if old else .044), h * .94, "bark",
        top_radius=b.w * .021, vertices=12,
    )
    trunk.rotation_euler.y = lean
    # Level offsets are deliberately nonlinear; do not return to evenly
    # spaced crown tiers. Main spread is larger than the screenshot V2.
    boughs = 9 if old else 11
    for index in range(boughs):
        fraction = (index + .45) / boughs
        phi = index * 2.399963 + b.rng.uniform(-.18, .18)
        anchor_z = h * (
            (.39 if old else .32) +
            (.43 if old else .50) * fraction +
            b.rng.uniform(-.048, .048)
        )
        anchor = (
            math.sin(lean) * anchor_z * .55,
            0,
            anchor_z,
        )
        spread = (.46 if old else .39) * (
            1.0 - .26 * fraction
        ) * b.rng.uniform(.84, 1.14)
        end = (
            anchor[0] + math.cos(phi) * b.w * spread,
            math.sin(phi) * b.d * spread,
            anchor_z + h * b.rng.uniform(-.025, .065),
        )
        b.branch("Pine_Lateral_Bough", anchor, end,
                 b.w * (.010 if old else .009), "bark")
        # Two short offsets give side branches and broad cloud-like
        # needle pads. Vary height/width/heading per pad to break symmetry.
        for pad_index, portion in enumerate((.57, .77, 1.0)):
            centre = (
                anchor[0] + (end[0] - anchor[0]) * portion,
                anchor[1] + (end[1] - anchor[1]) * portion,
                anchor[2] + (end[2] - anchor[2]) * portion,
            )
            for side in (-1, 1):
                pad_phi = phi + side * (.48 + .21 * (pad_index % 2))
                offset = b.w * (.075 + .024 * (index % 3))
                pad_centre = (
                    centre[0] + math.cos(pad_phi) * offset,
                    centre[1] + math.sin(pad_phi) * offset * b.d / b.w,
                    centre[2] + h * (
                        .015 * side + .009 * (pad_index % 2)
                    ),
                )
                b.branch("Pine_Secondary_Bough", centre, pad_centre,
                         b.w * .0045, "bark")
                size = (1.0 - .13 * fraction) * b.rng.uniform(.86, 1.18)
                b.oval(
                    "Flat_Pine_Needle_Spray", pad_centre,
                    (b.w * .27 * size,
                     b.d * .20 * size,
                     h * (.042 if old else .050)),
                    "foliage", rough=.09, rot=(
                        b.rng.uniform(-.11, .11),
                        b.rng.uniform(-.11, .11),
                        pad_phi,
                    ), subdivisions=2,
                )
                # A few little sprays at the rim soften geometric pad edges.
                if pad_index == 2:
                    for ray in (-1, 1):
                        theta = pad_phi + ray * .50
                        root = pad_centre
                        tip = (
                            root[0] + math.cos(theta) * b.w * .14,
                            root[1] + math.sin(theta) * b.d * .11,
                            root[2] + h * .020,
                        )
                        b.leaf("Pine_Crown_Fan", root, tip,
                               b.w * .035, "foliage", bend=.065)
    for i in range(3 if old else 5):
        phi = i * math.tau / (3 if old else 5) + .22
        base = (math.sin(lean) * h * .43, 0, h * .87)
        tip = (base[0] + math.cos(phi) * b.w * .17,
               math.sin(phi) * b.d * .16, h * (.94 + .02 * (i % 2)))
        b.leaf("Pine_Apex_Spray", base, tip,
               b.w * .05, "foliage", bend=.12)


def bamboo(b):
    """Dense clumps of thick jointed culms and staggered leafy shoots."""
    count = 8
    for i in range(count):
        phi = i * 2.399963
        radial = .30 + .06 * (i % 3)
        x = math.cos(phi) * b.w * radial
        y = math.sin(phi) * b.d * radial
        height = b.h * (.74 + .045 * (i % 5))
        radius = b.w * (.012 + .002 * (i % 3))
        b.tube("Jointed_Bamboo_Culm", (x, y, height / 2),
               radius, height, "herb", top_radius=radius * .73,
               vertices=12)
        for node in range(1, 7):
            z = height * node / 7
            b.tube("Bamboo_Node_Collar", (x, y, z),
                   radius * 1.18, b.h * .006,
                   "herb", top_radius=radius * 1.18, vertices=12)
        for branch_index in range(5):
            z = height * (.43 + .115 * branch_index)
            azimuth = phi + branch_index * .84 + .38
            root = (x, y, z)
            end = (
                x + math.cos(azimuth) * b.w * .12,
                y + math.sin(azimuth) * b.d * .13,
                z + height * .047,
            )
            b.branch("Bamboo_Side_Twig", root, end,
                     radius * .38, "herb")
            for leaf_index in range(6):
                theta = azimuth + (leaf_index - 2.5) * .26
                length = b.w * (.16 + .05 * (leaf_index % 3))
                stem = (
                    end[0] + math.cos(theta) * b.w * .012,
                    end[1] + math.sin(theta) * b.d * .010,
                    end[2] + height * .009 * (leaf_index % 3),
                )
                tip = (
                    stem[0] + math.cos(theta) * length,
                    stem[1] + math.sin(theta) * length * b.d / b.w,
                    stem[2] + height * (.032 + .009 * (leaf_index % 4)),
                )
                b.leaf("Lanceolate_Bamboo_Leaf", stem, tip,
                       b.w * .044, "foliage", bend=.15)


def shrub(b, kind):
    branch_count = {"broad_shrub": 13, "sparse_shrub": 8,
                    "creeping_shrub": 17}[kind]
    horizontal = .36 if kind != "creeping_shrub" else .43
    tallness = (.75 if kind == "broad_shrub" else
                .86 if kind == "sparse_shrub" else .42)
    for i in range(branch_count):
        phi = i * 2.39996
        radial = math.sqrt((i + .48) / branch_count)
        z = b.h * (.22 + .48 * (1 - .37 * radial) *
                   (i % 4 + 1) / 4) * tallness / .75
        root = (
            math.cos(phi) * b.w * .025,
            math.sin(phi) * b.d * .025,
            b.h * .06,
        )
        end = (
            math.cos(phi) * b.w * horizontal * (.58 + .40 * radial),
            math.sin(phi) * b.d * horizontal * (.58 + .40 * radial),
            min(z, b.h * .83),
        )
        b.branch("Grounded_Shrub_Branch", root, end,
                 b.w * (.006 + .003 * (i % 3)), "bark")
        for j in range(5 if kind != "sparse_shrub" else 3):
            t = .47 + .13 * j
            cx = root[0] + (end[0] - root[0]) * t
            cy = root[1] + (end[1] - root[1]) * t
            cz = root[2] + (end[2] - root[2]) * t
            direction = phi + ((j % 2) * 2 - 1) * .85
            tip = (
                cx + math.cos(direction) * b.w * .18,
                cy + math.sin(direction) * b.d * .16,
                cz + b.h * (.06 + .025 * (j % 2)),
            )
            b.leaf("Shrub_Individual_Leaf", (cx, cy, cz), tip,
                   b.w * (.045 + .012 * (j % 3)),
                   "foliage", bend=.11)


def grass(b, kind):
    count = {"meadow_tuft": 17, "tall_grass": 22,
             "riverbank_grass": 28}[kind]
    for i in range(count):
        theta = i * 2.399963
        radial = math.sqrt((i + .4) / count)
        group = i % (3 if kind == "riverbank_grass" else 2)
        x = (math.cos(theta) * b.w * .27 * radial +
             (group - .8) * b.w * .085)
        y = math.sin(theta) * b.d * .30 * radial
        zlen = b.h * (.55 + .36 * (i % 5) / 4)
        lean = .12 + .10 * (i % 3) / 2
        if kind == "riverbank_grass":
            lean += .065
        tip = (
            x + math.cos(theta) * b.w * lean,
            y + math.sin(theta) * b.d * lean,
            zlen,
        )
        b.leaf(
            "Curved_Grass_Blade", (x, y, .006), tip,
            b.w * (.026 + .008 * (i % 3)),
            "foliage" if i % 5 else "herb",
            thickness=.0018, bend=.21,
        )


def wall(b, kind):
    w, d, h = b.w, b.d, b.h
    if kind == "plastered_frame":
        b.box("Plastered_Wall", (0, 0, h / 2), (w * .90, d * .42, h * .90), "plaster")
        for x in (-w * .45, w * .45):
            b.box("Timber_Jamb", (x, 0, h / 2), (w * .05, d * .8, h), "wood", "Z")
        for z in (h * .08, h * .92):
            b.box("Timber_Frame_Beam", (0, 0, z), (w, d * .75, h * .05), "wood")
    elif kind == "stone_masonry":
        rows, cols = 6, 7
        for row in range(rows):
            for col in range(cols):
                x = ((col + .5 + (row % 2) * .18) / cols - .5) * w * .98
                z = (row + .5) / rows * h
                b.box("Masonry_Stone", (x, 0, z),
                      (w / cols * .92, d * (.7 + .08 * (col % 3)), h / rows * .91),
                      "stone")
    else:
        for i in range(16):
            x = (i / 15 - .5) * (w - w / 16)
            b.box("Wood_Palisade_Slat", (x, 0, h * .50),
                  (w / 17, d * .74, h * (0.94 + .045 * (i % 3) / 3)),
                  "wood", "Z")
        for z in (h * .22, h * .78):
            b.box("Palisade_Cross_Rail", (0, -d * .20, z),
                  (w, d * .24, h * .065), "wood")


def roof(b, kind):
    w, d, h = b.w, b.d, b.h
    if kind == "gable_tile":
        side_pitch = []
        # The original sign was reversed, creating a butterfly/valley roof.
        # With negative side*angle, each outer eave slopes DOWN away from
        # the central raised ridge at Y=0 (traditional gable silhouette).
        for side in (-1, 1):
            deck = b.box("Gable_Tiled_Roof",
                         (0, side * d * .22, h * .62),
                         (w, d * .59, h * .075), "stone")
            deck.rotation_euler.x = -side * .36
            side_pitch.append([side, round(float(deck.rotation_euler.x), 4)])
            for i in range(10):
                x = (i / 9 - .5) * w * .92
                trim = b.box("Roof_Tile_Rib",
                             (x, side * d * .22, h * .66),
                             (w * .031, d * .64, h * .035), "stone", "Y")
                trim.rotation_euler.x = -side * .36
        b.design_checks["gable_side_pitch_rad"] = side_pitch
        b.box("Gable_Ridge", (0, 0, h * .90),
              (w, d * .085, h * .10), "stone")
        for x in (-w * .45, w * .45):
            b.box("Gable_Timber_End", (x, 0, h * .26),
                  (w * .06, d * .80, h * .09), "wood", "Y")
    else:
        deck = b.box("Mono_Pitched_Roof", (0, 0, h * .70),
                     (w, d * .95, h * .08), "stone")
        deck.rotation_euler.x = .25
        for i in range(9):
            x = (i / 8 - .5) * w * .9
            rib = b.box("Roof_Rib", (x, 0, h * .73),
                        (w * .032, d, h * .055), "stone", "Y")
            rib.rotation_euler.x = .25
        for y in (-d * .38, d * .38):
            b.box("Wood_Roof_Purlin", (0, y, h * .26),
                  (w * .88, d * .055, h * .10), "wood")


def opening(b, kind):
    w, d, h = b.w, b.d, b.h
    if kind == "timber_door":
        for x in (-w * .46, w * .46):
            b.box("Door_Frame_Post", (x, 0, h / 2),
                  (w * .08, d, h), "wood", "Z")
        b.box("Door_Lintel", (0, 0, h * .97), (w, d, h * .065), "wood")
        for i in range(6):
            x = (i / 5 - .5) * w * .75
            b.box("Door_Panel", (x, d * .025, h * .45),
                  (w * .13, d * .48, h * .80), "wood", "Z")
        for z in (h * .24, h * .68):
            b.box("Door_Crossbar", (0, -d * .18, z),
                  (w * .84, d * .14, h * .05), "wood")
        b.box("Door_Latch", (w * .25, -d * .25, h * .48),
              (w * .06, d * .11, h * .05), "stone")
    else:
        for x in (-w * .46, w * .46):
            b.box("Window_Side_Frame", (x, 0, h / 2),
                  (w * .08, d, h), "wood", "Z")
        for z in (h * .05, h * .95):
            b.box("Window_Frame_Header", (0, 0, z),
                  (w, d, h * .095), "wood")
        for i in range(5):
            x = (i / 4 - .5) * w * .74
            b.box("Window_Lattice_Vertical", (x, 0, h / 2),
                  (w * .023, d * .35, h * .82), "wood", "Z")
        for i in range(4):
            z = (i + 1) / 5 * h
            b.box("Window_Lattice_Horizontal", (0, 0, z),
                  (w * .80, d * .34, h * .026), "wood")


def structure(b, kind):
    w, d, h = b.w, b.d, b.h
    if kind == "post_capital":
        b.box("Stone_Foundation", (0, 0, h * .035), (w, d, h * .07), "stone")
        b.box("Timber_Upright", (0, 0, h * .51),
              (w * .53, d * .54, h * .9), "wood", "Z")
        for z, frac in ((h * .92, .73), (h * .975, .93)):
            b.box("Capital_Block", (0, 0, z), (w * frac, d * frac, h * .05), "wood")
    else:
        b.box("Main_Beam", (0, 0, h * .77), (w, d * .4, h * .24), "wood")
        for sx in (-1, 1):
            brace = b.box("Diagonal_Knee_Brace",
                          (sx * w * .34, 0, h * .46),
                          (w * .37, d * .20, h * .08), "wood")
            brace.rotation_euler.y = sx * .60
        for sx in (-1, 1):
            b.box("End_Block", (sx * w * .46, 0, h * .77),
                  (w * .075, d * .62, h * .35), "wood", "Z")


def road(b, kind):
    w, d, h = b.w, b.d, b.h
    for iy in range(4):
        for ix in range(5):
            if kind == "corner" and iy > 1 and ix > 1:
                continue
            # A003 should visibly taper from a broad paved way toward a
            # looser soil/pebble path instead of duplicating A001's grid.
            if kind == "transition":
                if iy == 0 and ix != 2:
                    continue
                if iy == 1 and ix in (0, 4):
                    continue
            x = (ix / 4 - .5) * w * .82
            y = (iy / 3 - .5) * d * .81
            if kind == "transition":
                x += .025 * w * math.sin(ix * 1.9 + iy * 2.1)
            zw = h * (.43 + .055 * (ix + 2 * iy) % 3)
            stone = b.box("Rough_Stone_Paving", (x, y, zw * .48),
                          (w * .18, d * .22, zw), "stone")
            if kind == "transition":
                stone.rotation_euler.z = .015 * math.sin(ix * 2.2 + iy)
    if kind == "transition":
        for i in range(11):
            theta = i * 2.399
            radius = math.sqrt((i + .3) / 11)
            x = math.cos(theta) * w * .34 * radius
            y = -d * (.40 + .07 * ((i % 3) / 2))
            b.oval("Road_Transition_Pebble",
                   (x, y, h * .13),
                   (w * (.085 + .025 * (i % 3)),
                    d * (.075 + .02 * (i % 2)), h * .21),
                   "stone", rough=.12, subdivisions=3)


def bridge(b):
    w, d, h = b.w, b.d, b.h
    for i in range(16):
        x = (i / 15 - .5) * w * .93
        b.box("Bridge_Deck_Plank", (x, 0, h * .38),
              (w * .055, d * .76, h * .075), "wood", "Y")
    for y in (-d * .41, d * .41):
        b.box("Bridge_Long_Beam", (0, y, h * .31),
              (w * .93, d * .085, h * .14), "wood")
        b.box("Bridge_Handrail", (0, y, h * .90),
              (w * .97, d * .06, h * .075), "wood")
        for x in (-w * .43, -w * .02, w * .43):
            b.box("Bridge_Rail_Post", (x, y, h * .59),
                  (w * .035, d * .075, h * .60), "wood", "Z")
    for x in (-w * .42, w * .42):
        b.box("Bridge_Sill", (x, 0, h * .14),
              (w * .04, d * .9, h * .22), "wood", "Y")


def cloth_stall(b):
    w, d, h = b.w, b.d, b.h
    # A002 is visually distinct from the approved all-wood A001:
    # the canopy has a pitched, sagging closed cloth surface, hems and
    # visible fold lines rather than twelve hard timber-like strips.
    for sx in (-1, 1):
        for sy in (-1, 1):
            post_height = h * (.925 if sy == -1 else .855)
            b.box("Stall_Post",
                  (sx * w * .40, sy * d * .37, post_height / 2),
                  (w * .043, d * .06, post_height), "wood", "Z")
    for y in (-d * .27, d * .27):
        b.box("Market_Counter_Rail", (0, y, h * .38),
              (w * .80, d * .044, h * .052), "wood")
    for i in range(6):
        y = (i / 5 - .5) * d * .60
        b.box("Counter_Deck", (0, y, h * .43),
              (w * .81, d * .098, h * .025), "wood")
    b.box("Customer_Fascia", (0, -d * .30, h * .335),
          (w * .82, d * .023, h * .15), "wood")
    for y, z in ((-d * .39, h * .916), (d * .39, h * .846)):
        b.box("Awning_Edge_Beam", (0, y, z),
              (w * .88, d * .041, h * .04), "wood")
    panel_count = 4
    panel_w = (w * .98 - (panel_count - 1) * .009) / panel_count
    for i in range(panel_count):
        x = -w * .49 + panel_w * .5 + i * (panel_w + .009)
        b.cloth_panel(
            "Muted_Woven_Cloth_Panel", x, panel_w, d * .98,
            front_height=h * .960,
            rear_height=h * .868,
            sag=h * .028,
            surface="fabric",
        )
    # Slightly softer hanging textile front valance, above the open counter.
    for i in range(panel_count):
        x = -w * .49 + panel_w * .5 + i * (panel_w + .009)
        b.box("Front_Fabric_Valance", (x, -d * .483, h * .885),
              (panel_w, d * .013, h * .12), "fabric", "X", bevel=.0005)


def sign(b):
    w, d, h = b.w, b.d, b.h
    for x in (-w * .36, w * .36):
        b.box("Sign_Support", (x, 0, h * .58),
              (w * .052, d * .32, h * .75), "wood", "Z")
    b.box("Sign_Header", (0, 0, h * .91),
          (w, d * .40, h * .065), "wood")
    b.box("Sign_Panel", (0, 0, h * .49),
          (w * .80, d * .65, h * .48), "wood")
    for x in (-w * .38, w * .38):
        b.box("Sign_Lateral_Border", (x, -d * .36, h * .49),
              (w * .040, d * .13, h * .49), "wood", "Z")
    # No cross symbol, fabricated unreadable characters or neon rune.
    # The blank dark timber plaque can receive properly authored Chinese
    # text/decal once the game's in-engine signage system is available.
    for z in (h * .305, h * .675):
        b.box("Sign_Panel_Trim", (0, -d * .365, z),
              (w * .75, d * .07, h * .025), "wood")
    b.tube("Small_Octagonal_Seal", (0, -d * .382, h * .49),
           w * .043, d * .05, "jade", vertices=8,
           rot=(math.pi / 2, 0, 0))


def cave(b):
    w, d, h = b.w, b.d, b.h
    # True unoccluded passage: never place a dark plane across the portal.
    # Unreal collision for a traversable tunnel still requires custom
    # concave/compound collision; generic box UCX is only a proxy.
    b.box("Stone_Threshold", (0, 0, h * .025),
          (w * .80, d * .65, h * .05), "stone")
    for side in (-1, 1):
        # Recessed short interior jambs suggest depth, without a back wall.
        b.box("Recessed_Cave_Return", (side * w * .365, d * .18, h * .43),
              (w * .145, d * .57, h * .82), "stone", "Z")
        for i in range(4):
            x = side * w * (.31 + .06 * (i % 2))
            z = h * (.20 + .18 * i)
            b.oval("Portal_Rugged_Jamb", (x, 0, z),
                   (w * .27, d * .74, h * .28),
                   "stone", rough=.15, subdivisions=3)
    for i in range(7):
        x = (i / 6 - .5) * w * .75
        b.oval("Cave_Rock_Lintel", (x, 0, h * .87),
               (w * .24, d * .75, h * .24),
               "stone", rough=.15, subdivisions=3)


def platform(b):
    w, d, h = b.w, b.d, b.h
    for z, scale in ((.18, .98), (.53, .90), (.83, .82)):
        b.tube("Stone_Circular_Tier", (0, 0, h * z),
               min(w, d) * .48 * scale, h * .22,
               "stone", vertices=32)
    for i in range(12):
        angle = i * math.tau / 12
        x = math.cos(angle) * w * .31
        y = math.sin(angle) * d * .31
        obj = b.box("Jade_Carved_Radial_Mark",
                    (x, y, h * .95), (w * .080, d * .017, h * .018),
                    "jade", "X", bevel=.0005)
        obj.rotation_euler.z = angle
    b.tube("Jade_Center_Disc", (0, 0, h * .96),
           w * .09, h * .025, "jade", vertices=24)


def herb(b, kind):
    """Two readable ground-growing herbs, never upright stems in a soil tray."""
    w, d, h = b.w, b.d, b.h
    # Small fibrous root knots below the foliage. No dish, display platform
    # or large flat brown disc - plants are embedded directly in the scene.
    for i in range(3):
        phi = i * math.tau / 3
        b.oval(
            "Herb_Root_Knot",
            (math.cos(phi) * w * .032, math.sin(phi) * d * .032,
             h * .013),
            (w * .075, d * .070, h * .025),
            "bark", rough=.24, subdivisions=2,
        )

    if kind == "moonleaf":
        # A basal rosette of wide ovate leaves spreads out and bends up,
        # enclosing three shorter jade buds. No parallel green rods.
        for i in range(12):
            phi = i * 2.399963
            length_scale = .69 + .065 * (i % 4)
            base = (
                math.cos(phi) * w * .04,
                math.sin(phi) * d * .04,
                h * .023,
            )
            tip = (
                math.cos(phi) * w * (.31 + .045 * (i % 3)),
                math.sin(phi) * d * (.30 + .035 * (i % 2)),
                h * (.34 + .13 * (i % 4)),
            )
            b.branch("Moonleaf_Curved_Petiole", base, tip,
                     w * .008, "herb")
            b.leaf("Rounded_Moonleaf", base, tip,
                   w * .19 * length_scale, "herb",
                   thickness=.003, bend=.27)
            # Softer outer leaves near the ground widen the silhouette.
            if i % 2 == 0:
                root = (
                    math.cos(phi) * w * .06,
                    math.sin(phi) * d * .06,
                    h * .04,
                )
                outer = (
                    math.cos(phi) * w * .40,
                    math.sin(phi) * d * .40,
                    h * (.16 + .04 * (i % 3)),
                )
                b.leaf("Moonleaf_Low_Rosette_Blade", root, outer,
                       w * .16, "herb", bend=.20)
        for i in range(3):
            phi = i * math.tau / 3 + .28
            base = (math.cos(phi) * w * .04,
                    math.sin(phi) * d * .04, h * .04)
            top = (math.cos(phi) * w * .12,
                   math.sin(phi) * d * .11,
                   h * (.70 + .13 * (i % 2)))
            b.branch("Moonleaf_Flower_Stem", base, top,
                     w * .006, "herb")
            b.oval("Moonleaf_Jade_Bud", top,
                   (w * .072, d * .062, h * .095),
                   "jade", rough=.10, subdivisions=2)
    else:
        # Fern fronds open like an umbrella from the central root crown.
        # Two connected rachis segments give a visible mid-leaf arch.
        for i in range(9):
            phi = i * math.tau / 9 + .12 * (i % 2)
            base = (
                math.cos(phi) * w * .030,
                math.sin(phi) * d * .030,
                h * .023,
            )
            middle = (
                math.cos(phi) * w * .14,
                math.sin(phi) * d * .14,
                h * (.50 + .025 * (i % 3)),
            )
            end = (
                math.cos(phi) * w * (.38 + .03 * (i % 3)),
                math.sin(phi) * d * (.35 + .03 * (i % 2)),
                h * (.61 + .14 * (i % 3) / 2),
            )
            b.branch("Jade_Fern_Arching_Rachis", base, middle,
                     w * .006, "herb")
            b.branch("Jade_Fern_Arching_Rachis", middle, end,
                     w * .0045, "herb")
            # Distinctly paired, tapered pinnae with shorter outer tips.
            for j in range(6):
                t = .15 + j * .13
                root = tuple(
                    middle[k] + (end[k] - middle[k]) * t
                    for k in range(3)
                )
                scale = 1.0 - .105 * j
                for side in (-1, 1):
                    heading = phi + side * math.pi / 2
                    leaf_end = (
                        root[0] + math.cos(heading) * w * .20 * scale,
                        root[1] + math.sin(heading) * d * .19 * scale,
                        root[2] + h * .026,
                    )
                    b.leaf("Jade_Fern_Pinna", root, leaf_end,
                           w * .053 * scale, "jade",
                           thickness=.0022, bend=.12)


BUILDERS = {
    "small_rock": lambda b, v: rocks(b, v),
    "pine": lambda b, v: tree(b, v),
    "bamboo": lambda b, v: bamboo(b),
    "shrub": lambda b, v: shrub(b, v),
    "grass": lambda b, v: grass(b, v),
    "wall": lambda b, v: wall(b, v),
    "roof": lambda b, v: roof(b, v),
    "opening": lambda b, v: opening(b, v),
    "structure": lambda b, v: structure(b, v),
    "road": lambda b, v: road(b, v),
    "bridge": lambda b, v: bridge(b),
    "stall": lambda b, v: cloth_stall(b),
    "sign": lambda b, v: sign(b),
    "cave": lambda b, v: cave(b),
    "platform": lambda b, v: platform(b),
    "herb": lambda b, v: herb(b, v),
}


def main():
    args = arguments()
    if not re.fullmatch(r"[A-Z][A-Z0-9_]{4,79}", args.asset_id):
        raise ValueError("Invalid asset ID")
    spec = lookup(args.asset_id)
    source = args.output.expanduser().resolve()
    report_path = source.with_suffix(".generation.json")
    if source.suffix.lower() != ".obj":
        raise ValueError("Output must be an OBJ")
    if source.exists() or report_path.exists():
        raise FileExistsError("Do not overwrite an already generated asset")
    source.parent.mkdir(parents=True, exist_ok=True)

    def mark(stage):
        if not args.checkpoint_file:
            return
        f = args.checkpoint_file.expanduser().resolve()
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("a", encoding="utf-8") as handle:
            handle.write(datetime.now(timezone.utc).isoformat() + " " + stage + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    mark("GENERATOR_STARTED")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    b = Builder(spec, args.seed)
    BUILDERS[spec["family"]](b, spec["variant"])
    mark("GEOMETRY_COMPONENTS_DONE")
    obj, metrics = b.finalise()
    mark("GEOMETRY_QA_PASSED")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.obj_export(
        filepath=str(source), export_selected_objects=True,
        export_materials=True, export_uv=True, export_normals=True,
    )
    mark("OBJ_EXPORT_DONE")
    if not source.is_file() or source.stat().st_size == 0:
        raise RuntimeError("OBJ not saved")
    mtl = source.with_suffix(".mtl")
    if not mtl.is_file() or mtl.stat().st_size == 0:
        raise RuntimeError("MTL with surface tags not saved")
    result = {
        "schema_version": 1,
        "generator": "blender_p0_remaining_v1",
        "asset_id": spec["asset_id"],
        "family": spec["family"],
        "variant": spec["variant"],
        "visual_revision": spec.get("visual_revision", 1),
        "seed": args.seed,
        "blender_version": bpy.app.version_string,
        "source_obj": str(source),
        "source_mtl": str(mtl),
        "metrics": metrics,
        "status": "PROTOTYPE_PENDING_BATCH_REVIEW",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    report_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    mark("GENERATION_REPORT_WRITTEN")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("P0_GENERATION_FAILED:", e, file=sys.stderr)
        raise
