"""Procedural multi-surface PBR for the remaining P0 scene asset prototypes.

Consumes P0_SURFACE_* material tags preserved by OBJ+MTL. Creates portable
BaseColor, Roughness and OpenGL Normal PNGs for every actually used surface;
does not silently assign a generic grey material to missing surface tags.
Uses only Blender's bundled numpy plus existing image/shader helpers.
"""
from __future__ import annotations
from pathlib import Path

import bpy
import numpy as np
from rock_pbr import _save_image, _pbr_material
from wood_pbr import make_wood_maps

PALETTES = {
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
ROUGHNESS = {
    "wood": 0.86, "bark": 0.89, "stone": 0.88, "foliage": 0.78,
    "herb": 0.74, "plaster": 0.92, "fabric": 0.94,
    "earth": 0.96, "void": 0.96, "jade": 0.62,
}


def rgba(rgb):
    rgb = np.asarray(rgb, dtype=np.float32)
    return np.concatenate(
        (rgb, np.ones((*rgb.shape[:2], 1), dtype=np.float32)), axis=-1
    )


def generate_surface_maps(surface: str, size: int, seed: int):
    if surface not in PALETTES:
        raise ValueError("Unrecognized P0 material surface: " + surface)
    if size not in (256, 512, 1024):
        raise ValueError("Unsupported P0 texture resolution")
    if surface == "wood":
        # Exact already-reviewed procedural wood texture algorithm.
        return make_wood_maps(size, seed)
    rng = np.random.default_rng(seed)
    yy, xx = np.indices((size, size), dtype=np.float32)
    x = (xx + 0.5) / size
    y = (yy + 0.5) / size
    coarse = (np.sin((x * 9.3 + y * 7.1) * np.pi * 2 + seed * .13) +
              np.sin((x * 4.7 - y * 12.9) * np.pi * 2 + 0.93)) * 0.5
    grain = (np.sin((x * 43 + y * 6.7) * np.pi * 2) if surface in ("bark", "fabric")
             else np.sin((x * 15 + y * 18) * np.pi * 2))
    fleck = rng.normal(0, .11, (size, size)).astype(np.float32)
    height = np.asarray((coarse * .37 + grain * .16 + fleck * .18), np.float32)
    if surface == "fabric":
        height = height * .25 + np.sin(x * np.pi * size / 2) * .04
    if surface in ("foliage", "herb", "jade", "void"):
        height *= .35
    tone = coarse * .043 + grain * .012 + fleck * .022
    base = np.asarray(PALETTES[surface], dtype=np.float32)
    rgb = np.clip(base.reshape(1, 1, 3) + tone[:, :, None] *
                  np.array((1.0, .92, .82), dtype=np.float32), .02, .85)
    rough = np.clip(ROUGHNESS[surface] + coarse * .028 + fleck * .012,
                    .48, .99).astype(np.float32)
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * .48
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * .48
    inv = 1.0 / np.sqrt(dx * dx + dy * dy + 1.0)
    normal = np.stack(
        ((1 - dx * inv) * .5, (1 - dy * inv) * .5, inv * .5 + .5),
        axis=-1,
    ).astype(np.float32)
    return {
        "base_color": rgba(rgb),
        "roughness": rgba(np.repeat(rough[:, :, None], 3, axis=2)),
        "normal_opengl": rgba(normal),
    }


def surface_from_material_name(name):
    prefix = "P0_SURFACE_"
    if prefix not in name:
        raise ValueError("Missing P0 material tag after OBJ import: " + name)
    value = name.split(prefix, 1)[1].split(".", 1)[0].lower()
    if value not in PALETTES:
        raise ValueError("Unknown imported P0 surface tag: " + name)
    return value


def apply_p0_multi_pbr(obj, asset_id: str, output_dir: Path,
                       seed: int, size: int):
    if not obj.data.uv_layers:
        raise RuntimeError("P0 multi-PBR requires a UV layer")
    imported = list(obj.data.materials)
    if not imported or any(mat is None for mat in imported):
        raise RuntimeError("OBJ/MTL material tags missing for multi-PBR")
    surfaces = [surface_from_material_name(mat.name) for mat in imported]
    if len(set(surfaces)) != len(surfaces):
        raise RuntimeError("Duplicate surface slots detected after OBJ import")
    for poly in obj.data.polygons:
        if poly.material_index >= len(surfaces):
            raise RuntimeError("Polygon material index out of range")
    textures = output_dir / "textures"
    textures.mkdir(parents=True, exist_ok=True)
    files = {}
    for index, surface in enumerate(surfaces):
        maps = generate_surface_maps(surface, size, seed + index * 193)
        images, names = {}, {}
        for key, suffix in (
            ("base_color", "BaseColor"),
            ("roughness", "Roughness"),
            ("normal_opengl", "Normal_OpenGL"),
        ):
            path = textures / f"T_{asset_id}_{surface}_{suffix}.png"
            image = _save_image(
                f"{asset_id}_{surface}_{suffix}", maps[key], path,
                noncolor=key != "base_color",
            )
            images[key] = image
            names[key] = str(path)
        pbr = _pbr_material(
            f"M_{asset_id}_{surface}_PBR",
            images["base_color"], images["roughness"], images["normal_opengl"],
        )
        obj.data.materials[index] = pbr
        files[surface] = names
    return {
        "generator": "p0_surface_pbr_v1",
        "size": size,
        "seed": seed,
        "surface_tags": surfaces,
        "files": files,
        "limitations": [
            "Prototype materials are procedural, not high-poly bakes or scanned materials.",
            "UVs may overlap; Unreal lightmap UV2 must be authored separately.",
            "Transparent foliage, dithered canopy and cloth simulation are not implemented.",
            "Mesh-wide box collision is a proxy, not walkable bridge/platform collision.",
        ],
    }
