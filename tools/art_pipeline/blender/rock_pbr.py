"""Portable procedural prototype PBR maps for the valley-rock pilot.

Creates six PNG maps: Stone BaseColor, Moss BaseColor, geometry-aware UV
MossMask, composited BaseColor, Roughness, and OpenGL tangent-space Normal.
Assigns one Blender PBR material that uses the composite. This is not a
high-poly bake or a production scan-quality rock surface.

Called from process_static_asset.py, inside Blender 5.0.
"""
from __future__ import annotations

from pathlib import Path

import bpy
import numpy as np


def _value_noise(size: int, cells: int, seed: int) -> np.ndarray:
    """Seamless periodic 2D value noise in [0,1]."""
    rng = np.random.default_rng(seed)
    grid = rng.random((cells, cells)).astype(np.float32)
    coordinate = np.arange(size, dtype=np.float32) * (cells / float(size))
    indices = np.floor(coordinate).astype(np.int32)
    frac = coordinate - indices
    smooth = frac * frac * (3.0 - 2.0 * frac)
    x0 = indices % cells
    x1 = (indices + 1) % cells
    y0 = x0
    y1 = x1
    a = grid[np.ix_(y0, x0)]
    b = grid[np.ix_(y0, x1)]
    c = grid[np.ix_(y1, x0)]
    d = grid[np.ix_(y1, x1)]
    u = smooth[np.newaxis, :]
    v = smooth[:, np.newaxis]
    return ((a * (1 - u) + b * u) * (1 - v) +
            (c * (1 - u) + d * u) * v).astype(np.float32)


def _rgba_from_rgb(rgb: np.ndarray) -> np.ndarray:
    h, w, channels = rgb.shape
    if channels != 3:
        raise ValueError("RGB image must have exactly three channels")
    alpha = np.ones((h, w, 1), dtype=np.float32)
    return np.concatenate((rgb, alpha), axis=-1)


def make_texture_arrays(size: int, seed: int) -> dict[str, np.ndarray]:
    """Pure NumPy deterministic arrays, suitable for Blender's Image API."""
    if size not in (256, 512, 1024):
        raise ValueError("texture size must be 256, 512 or 1024")
    large = _value_noise(size, 7, seed + 101)
    middle = _value_noise(size, 21, seed + 211)
    fine = _value_noise(size, 72, seed + 307)
    grain = _value_noise(size, 128, seed + 409)

    # Sparse dark lines follow a low-frequency irregular contour.
    # These are visual texture cracks; they do not create real mesh fractures.
    crack_line = np.exp(-((large - 0.47) / 0.035) ** 2).astype(np.float32)
    crack = crack_line * (0.42 + 0.58 * middle)
    tone = np.clip(0.60 * large + 0.28 * middle + 0.12 * grain, 0.0, 1.0)
    # Soft, warped sediment strata give direction to the stone, but do not
    # pretend to be mesh-level cracks or a high-resolution sculpt.
    v_coords = np.arange(size, dtype=np.float32)[:, np.newaxis] / float(size)
    sediment = np.sin(
        (v_coords * 9.0 + 0.32 * (large - 0.5)
         + 0.14 * (middle - 0.5)) * (2.0 * np.pi)
    ).astype(np.float32)
    variation = ((tone - 0.5) * 0.19 + sediment * 0.025
                 - crack * 0.075 + (fine - 0.5) * 0.035)

    # v1's low encoded sRGB color (~0.25) made the PBR render nearly black.
    # Brighten the exported BaseColor itself instead of only studio exposure.
    stone_rgb = np.empty((size, size, 3), dtype=np.float32)
    stone_rgb[:, :, 0] = np.clip(0.44 + variation, 0.24, 0.65)
    stone_rgb[:, :, 1] = np.clip(0.49 + variation * 1.03, 0.27, 0.68)
    stone_rgb[:, :, 2] = np.clip(0.48 + variation * 0.97, 0.26, 0.68)

    moss_variation = ((0.65 * middle + 0.35 * fine - 0.5) * 0.20
                      + sediment * 0.014)
    moss_rgb = np.empty((size, size, 3), dtype=np.float32)
    moss_rgb[:, :, 0] = np.clip(0.23 + moss_variation * 0.75, 0.12, 0.40)
    moss_rgb[:, :, 1] = np.clip(0.35 + moss_variation * 1.08, 0.19, 0.53)
    moss_rgb[:, :, 2] = np.clip(0.25 + moss_variation * 0.76, 0.13, 0.42)

    roughness = np.clip(0.83 + (middle - 0.5) * 0.15 + crack * 0.09,
                        0.66, 0.98)
    height = (0.38 * large + 0.25 * middle + 0.20 * fine + 0.17 * grain
              - crack * 0.10 + sediment * 0.018)
    # OpenGL tangent-space normal. In UE, verify whether Flip Green Channel
    # is required for the target import path; do not assume the convention.
    ddx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 4.0
    ddy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 4.0
    nx, ny, nz = -ddx, -ddy, np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    normal_rgb = np.stack(
        ((nx * inv + 1.0) * 0.5,
         (ny * inv + 1.0) * 0.5,
         (nz * inv + 1.0) * 0.5),
        axis=-1
    ).astype(np.float32)

    def gray_to_rgb(gray):
        return np.repeat(gray[:, :, np.newaxis], 3, axis=2).astype(np.float32)

    return {
        "stone_base_color": _rgba_from_rgb(stone_rgb),
        "moss_base_color": _rgba_from_rgb(moss_rgb),
        "roughness": _rgba_from_rgb(gray_to_rgb(roughness)),
        "normal_opengl": _rgba_from_rgb(normal_rgb),
    }



def _smoothstep(value, low, high):
    unit = np.clip((value - low) / (high - low), 0.0, 1.0)
    return unit * unit * (3.0 - 2.0 * unit)


def _hash3d(x, y, z, seed):
    """Deterministic NumPy hash for any scalar/array of integer coordinates."""
    phase = x * 127.1 + y * 311.7 + z * 74.7 + seed * 0.137
    return np.mod(np.sin(phase) * 43758.5453, 1.0).astype(np.float32)


def _noise3d(x, y, z, seed):
    """Smooth value noise in object space, independent of polygon boundaries."""
    fx, fy, fz = np.floor(x), np.floor(y), np.floor(z)
    ax, ay, az = _smoothstep(x - fx, 0.0, 1.0), _smoothstep(y - fy, 0.0, 1.0), _smoothstep(z - fz, 0.0, 1.0)
    answer = np.zeros_like(x, dtype=np.float32)
    for i in (0, 1):
        wx = ax if i else (1.0 - ax)
        for j in (0, 1):
            wy = ay if j else (1.0 - ay)
            for k in (0, 1):
                wz = az if k else (1.0 - az)
                answer += wx * wy * wz * _hash3d(fx + i, fy + j, fz + k, seed)
    return answer


def make_surface_moss_mask(obj, size: int, seed: int, moss_strength: float = 1.0):
    """Rasterize continuous object-space moss into UV pixels.

    Surface normals are smoothed at shared vertices specifically for the moss
    placement mask; the actual faceted rock mesh and shading are unchanged.
    The world-space noise is continuous across UV seams and polygon edges
    instead of assigning moss material to whole triangles.
    """
    if not 0.0 <= moss_strength <= 1.0:
        raise ValueError("moss_strength must be between 0 and 1")
    mesh = obj.data
    active_uv = mesh.uv_layers.active
    if active_uv is None:
        raise ValueError("Cannot generate rock moss mask without active UVs")

    mesh.calc_loop_triangles()
    if not mesh.loop_triangles:
        raise ValueError("Cannot generate rock moss mask without triangles")

    coords = np.array([tuple(v.co) for v in mesh.vertices], dtype=np.float32)
    normal_sums = np.zeros_like(coords)
    for polygon in mesh.polygons:
        normal = np.asarray(polygon.normal[:], dtype=np.float32) * max(float(polygon.area), 1e-8)
        for vertex_id in polygon.vertices:
            normal_sums[vertex_id] += normal
    magnitude = np.maximum(np.linalg.norm(normal_sums, axis=1, keepdims=True), 1e-8)
    normals = normal_sums / magnitude

    bottom = float(coords[:, 2].min())
    height = max(float(np.ptp(coords[:, 2])), 1e-6)
    mask = np.zeros((size, size), dtype=np.float32)
    covered = np.zeros((size, size), dtype=np.bool_)
    for tri in mesh.loop_triangles:
        loop_ids = tuple(int(i) for i in tri.loops)
        vert_ids = [mesh.loops[i].vertex_index for i in loop_ids]
        uv = np.array([active_uv.data[i].uv[:] for i in loop_ids], dtype=np.float32)
        positions = uv * float(size)

        x0 = max(0, int(np.floor(positions[:, 0].min())))
        x1 = min(size - 1, int(np.ceil(positions[:, 0].max())))
        y0 = max(0, int(np.floor(positions[:, 1].min())))
        y1 = min(size - 1, int(np.ceil(positions[:, 1].max())))
        if x0 > x1 or y0 > y1:
            continue

        x = np.arange(x0, x1 + 1, dtype=np.float32)[np.newaxis, :] + 0.5
        y = np.arange(y0, y1 + 1, dtype=np.float32)[:, np.newaxis] + 0.5
        a, b, c = positions
        divisor = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(float(divisor)) <= 1e-6:
            continue
        wa = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / divisor
        wb = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / divisor
        wc = 1.0 - wa - wb
        inside = (wa >= -1e-5) & (wb >= -1e-5) & (wc >= -1e-5)
        if not inside.any():
            continue

        p0, p1, p2 = coords[vert_ids]
        n0, n1, n2 = normals[vert_ids]
        px = wa * p0[0] + wb * p1[0] + wc * p2[0]
        py = wa * p0[1] + wb * p1[1] + wc * p2[1]
        pz = wa * p0[2] + wb * p1[2] + wc * p2[2]
        up = wa * n0[2] + wb * n1[2] + wc * n2[2]

        patch_large = _noise3d(px * 2.5, py * 2.5, pz * 2.5, seed + 19)
        patch_small = _noise3d(px * 6.6, py * 6.6, pz * 6.6, seed + 47)
        patch = _smoothstep(0.76 * patch_large + 0.24 * patch_small, 0.45, 0.67)
        inclination = _smoothstep(up, 0.23, 0.78)
        altitude = _smoothstep((pz - bottom) / height, 0.18, 0.62)
        moss = np.clip(
            patch * inclination * (0.40 + 0.60 * altitude) * 0.76 * moss_strength,
            0, 0.76 * moss_strength,
        )

        region = mask[y0:y1 + 1, x0:x1 + 1]
        mask[y0:y1 + 1, x0:x1 + 1] = np.where(inside, moss, region)
        coverage_region = covered[y0:y1 + 1, x0:x1 + 1]
        covered[y0:y1 + 1, x0:x1 + 1] = coverage_region | inside

    if int(covered.sum()) < size:
        raise RuntimeError("UV moss rasterization covered too few pixels; check UV map")
    fraction = float((mask > 0.10).sum()) / float(covered.sum())
    return mask, fraction


def _save_image(name: str, data: np.ndarray, path: Path, noncolor: bool):
    height, width, channels = data.shape
    if channels != 4:
        raise ValueError(f"{name}: expected RGBA data")
    image = bpy.data.images.new(name, width=width, height=height,
                                alpha=True, float_buffer=False)
    image.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    image.pixels.foreach_set(np.ascontiguousarray(data, dtype=np.float32).ravel())
    image.filepath_raw = str(path)
    image.file_format = "PNG"
    image.save()
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(f"Texture image was not written: {path}")
    return image


def _pbr_material(name: str, base, roughness, normal):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    links = mat.node_tree.links
    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (540, 40)
    principled = nodes.new("ShaderNodeBsdfPrincipled")
    principled.location = (260, 40)
    principled.inputs["Metallic"].default_value = 0.0
    links.new(principled.outputs["BSDF"], out.inputs["Surface"])
    for label, image, y in (
        ("BaseColor", base, 260),
        ("Roughness", roughness, 20),
        ("Normal", normal, -240),
    ):
        node = nodes.new("ShaderNodeTexImage")
        node.label = label
        node.image = image
        node.location = (-460, y)
        node.interpolation = "Linear"
        if label == "BaseColor":
            links.new(node.outputs["Color"], principled.inputs["Base Color"])
        elif label == "Roughness":
            links.new(node.outputs["Color"], principled.inputs["Roughness"])
        else:
            normal_node = nodes.new("ShaderNodeNormalMap")
            normal_node.space = "TANGENT"
            normal_node.inputs["Strength"].default_value = 0.8
            normal_node.location = (-80, -170)
            links.new(node.outputs["Color"], normal_node.inputs["Color"])
            links.new(normal_node.outputs["Normal"], principled.inputs["Normal"])
    return mat


def apply_rock_pbr(obj, asset_id: str, output_dir: Path, seed: int, size: int,
                   surface_preset: str = "rock"):
    if surface_preset not in ("rock", "stone_step"):
        raise ValueError("Unsupported PBR surface preset")
    if not obj.data.uv_layers:
        raise ValueError("Stone PBR requires a UV layer")
    texture_dir = output_dir / "textures"
    texture_dir.mkdir(parents=True, exist_ok=True)
    names = {
        "stone_base_color": f"T_{asset_id}_Stone_BaseColor.png",
        "moss_base_color": f"T_{asset_id}_Moss_BaseColor.png",
        "roughness": f"T_{asset_id}_Roughness.png",
        "normal_opengl": f"T_{asset_id}_Normal_OpenGL.png",
        "moss_mask": f"T_{asset_id}_MossMask.png",
        "combined_base_color": f"T_{asset_id}_BaseColor.png",
    }
    arrays = make_texture_arrays(size, seed)
    moss_strength = 0.28 if surface_preset == "stone_step" else 1.0
    moss_mask, moss_fraction = make_surface_moss_mask(
        obj, size, seed, moss_strength=moss_strength
    )
    arrays["moss_mask"] = _rgba_from_rgb(
        np.repeat(moss_mask[:, :, np.newaxis], 3, axis=2)
    )
    stone = arrays["stone_base_color"][:, :, :3]
    moss = arrays["moss_base_color"][:, :, :3]
    combined = stone * (1.0 - moss_mask[:, :, np.newaxis]) + moss * moss_mask[:, :, np.newaxis]
    arrays["combined_base_color"] = _rgba_from_rgb(combined.astype(np.float32))
    # Record exported-map color statistics to distinguish underexposed image
    # content from purely studio-lighting problems during subsequent review.
    statistics = {}
    for key, array in arrays.items():
        rgb = array[:, :, :3]
        statistics[key] = {
            "rgb_mean": [round(float(v), 4) for v in rgb.mean(axis=(0, 1))],
            "rgb_min": [round(float(v), 4) for v in rgb.min(axis=(0, 1))],
            "rgb_max": [round(float(v), 4) for v in rgb.max(axis=(0, 1))],
        }
    images = {}
    files = {}
    for key, filename in names.items():
        destination = texture_dir / filename
        images[key] = _save_image(
            f"{asset_id}_{key}", arrays[key], destination,
            noncolor=key in ("roughness", "normal_opengl")
        )
        files[key] = str(destination)

    # One portable material: combined BaseColor already includes feathered
    # moss, so no polygon-wide green patches or UE-specific mixing is needed.
    obj.data.materials.clear()
    obj.data.materials.append(
        _pbr_material(
            f"M_{asset_id}_{surface_preset.upper()}_PBR", images["combined_base_color"],
            images["roughness"], images["normal_opengl"]
        )
    )
    for face in obj.data.polygons:
        face.material_index = 0

    return {
        "generator": "procedural_uv_maps_v3",
        "size": size,
        "seed": seed,
        "appearance_revision": "rock_pbr_continuous_moss_v3",
        "surface_preset": surface_preset,
        "moss_strength": moss_strength,
        "base_color_space": "sRGB",
        "data_map_color_space": "Non-Color",
        "normal_convention": "OpenGL (UE normal map green channel requires verification)",
        "files": files,
        "texture_channel_statistics": statistics,
        "rock_material": obj.data.materials[0].name,
        "moss_uv_pixel_fraction": round(moss_fraction, 4),
        "moss_method": "continuous_object_space_noise_baked_to_uv",
        "limitations": [
            "UV-space procedural textures; not a geometry bake or scan-quality PBR asset",
            "No AO/displacement map in this pilot",
            "No automatic Unreal master-material construction",
            "FBX material texture connections must be verified on reimport",
            "MossMask is UV-rasterized from smoothed normals; image seam padding is provisional",
        ],
    }
