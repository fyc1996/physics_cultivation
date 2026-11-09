"""Portable procedural prototype PBR maps for the valley-rock pilot.

Creates four PNG maps (Stone BaseColor, Moss BaseColor, Roughness, OpenGL
tangent-space Normal), assigns them to two Blender materials and returns
their filesystem paths. This is UV-based procedural texturing, NOT a bake
of mesh-derived AO or a production scan-quality rock surface.

Called from process_static_asset.py, inside Blender 5.0.
"""
from __future__ import annotations

from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector, noise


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
    variation = (tone - 0.5) * 0.24 - crack * 0.20

    stone_rgb = np.empty((size, size, 3), dtype=np.float32)
    stone_rgb[:, :, 0] = np.clip(0.25 + variation, 0.07, 0.55)
    stone_rgb[:, :, 1] = np.clip(0.29 + variation * 1.02, 0.09, 0.58)
    stone_rgb[:, :, 2] = np.clip(0.29 + variation * 0.98, 0.09, 0.58)

    moss_variation = (0.65 * middle + 0.35 * fine - 0.5) * 0.19
    moss_rgb = np.empty((size, size, 3), dtype=np.float32)
    moss_rgb[:, :, 0] = np.clip(0.11 + moss_variation * 0.75, 0.03, 0.30)
    moss_rgb[:, :, 1] = np.clip(0.21 + moss_variation * 1.10, 0.06, 0.44)
    moss_rgb[:, :, 2] = np.clip(0.14 + moss_variation * 0.76, 0.04, 0.32)

    roughness = np.clip(0.82 + (middle - 0.5) * 0.17 + crack * 0.10, 0.62, 0.98)
    height = 0.44 * large + 0.27 * middle + 0.18 * fine + 0.11 * grain - crack * 0.09
    # OpenGL tangent-space normal. In UE, verify whether Flip Green Channel
    # is required for the target import path; do not assume the convention.
    ddx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 3.0
    ddy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 3.0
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


def apply_rock_pbr(obj, asset_id: str, output_dir: Path, seed: int, size: int):
    if not obj.data.uv_layers:
        raise ValueError("Rock PBR requires a UV layer")
    texture_dir = output_dir / "textures"
    texture_dir.mkdir(parents=True, exist_ok=True)
    names = {
        "stone_base_color": f"T_{asset_id}_Stone_BaseColor.png",
        "moss_base_color": f"T_{asset_id}_Moss_BaseColor.png",
        "roughness": f"T_{asset_id}_Roughness.png",
        "normal_opengl": f"T_{asset_id}_Normal_OpenGL.png",
    }
    arrays = make_texture_arrays(size, seed)
    images = {}
    files = {}
    for key, filename in names.items():
        destination = texture_dir / filename
        images[key] = _save_image(
            f"{asset_id}_{key}", arrays[key], destination,
            noncolor=key in ("roughness", "normal_opengl")
        )
        files[key] = str(destination)

    obj.data.materials.clear()
    obj.data.materials.append(
        _pbr_material(
            f"M_{asset_id}_Stone_PBR", images["stone_base_color"],
            images["roughness"], images["normal_opengl"]
        )
    )
    obj.data.materials.append(
        _pbr_material(
            f"M_{asset_id}_Moss_PBR", images["moss_base_color"],
            images["roughness"], images["normal_opengl"]
        )
    )

    moss_faces = 0
    for face in obj.data.polygons:
        centre = face.center
        moss_noise = noise.noise(centre * 2.4 + Vector((seed * 0.03, 5.6, 7.3)))
        is_moss = (
            face.normal.z > 0.50
            and centre.z > obj.dimensions.z * 0.30
            and moss_noise > 0.37
        )
        face.material_index = 1 if is_moss else 0
        moss_faces += int(is_moss)

    return {
        "generator": "procedural_uv_maps_v1",
        "size": size,
        "seed": seed,
        "normal_convention": "OpenGL (UE normal map green channel requires verification)",
        "files": files,
        "stone_material": obj.data.materials[0].name,
        "moss_material": obj.data.materials[1].name,
        "moss_face_fraction": round(moss_faces / max(1, len(obj.data.polygons)), 4),
        "limitations": [
            "UV-space procedural textures; not a geometry bake or scan-quality PBR asset",
            "No AO/displacement map in this pilot",
            "No automatic Unreal master-material construction",
            "FBX material texture connections must be verified on reimport",
        ],
    }
