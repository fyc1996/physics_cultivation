"""Portable matte wood material: four grain-direction UV variants for crates and props.

The generator maps every visible long face so grain follows the physical
timber axis. Material UV tiles are intentionally reused across planks; this
is not a unique lightmap UV layout or a baked high-poly surface.
Only Blender-bundled NumPy and the existing rock PBR image/node utilities
are used. No network services, scanned texture licenses, or AI providers.
"""
from __future__ import annotations

from pathlib import Path

import bpy
import numpy as np

# Reuse image saving and standard Principled shader node plumbing ONLY.
# Stone coloration, moss and rock texture synthesis are not used here.
from rock_pbr import _save_image, _pbr_material


def _rgba(rgb):
    return np.concatenate(
        (rgb.astype(np.float32), np.ones((*rgb.shape[:2], 1), dtype=np.float32)),
        axis=-1,
    )


def make_wood_maps(size: int, seed: int):
    """Deterministic horizontal plank-length grain, normalized image channels."""
    if size not in (256, 512, 1024):
        raise ValueError("Wood texture size must be 256, 512 or 1024")
    rng = np.random.default_rng(seed)
    yy, xx = np.indices((size, size), dtype=np.float32)
    # The four 2x2 material atlas cells have independent, continuous-looking
    # grain phase. Generator UVs place wood length along local tile U.
    u = np.mod((xx + 0.5) * 2.0 / size, 1.0)
    v = np.mod((yy + 0.5) * 2.0 / size, 1.0)
    tile = ((yy >= size / 2).astype(np.int32) * 2 +
            (xx >= size / 2).astype(np.int32))
    phases = rng.uniform(0.0, 6.2831853, 4).astype(np.float32)
    shifts = rng.uniform(-0.06, 0.06, 4).astype(np.float32)
    phase = phases[tile]
    # v2 art review: the first render's frequent large ripples resembled
    # embossed water waves. Use restrained grain drift along plank U and
    # retain most variation in the lengthwise color rather than relief.
    warp = (
        0.010 * np.sin(2 * np.pi * (u * 1.4) + phase)
        + 0.0035 * np.sin(2 * np.pi * (u * 4.7) + phase * 1.7)
    )
    ku = np.array([0.62, 0.36, 0.69, 0.41], dtype=np.float32)[tile]
    kv = np.array([0.40, 0.67, 0.56, 0.33], dtype=np.float32)[tile]
    elliptical = ((u - ku) / 0.105) ** 2 + ((v - kv) / 0.115) ** 2
    knot = np.exp(-elliptical * 1.8).astype(np.float32) * (tile % 3 != 1)
    band_arg = v + warp + shifts[tile] + 0.014 * knot * np.sin((u - ku) * 35)
    grain = np.sin(2 * np.pi * (band_arg * 18 + 0.25 * np.sin(band_arg * 9)))
    micro = np.sin(2 * np.pi * (band_arg * 49 + np.sin(u * 9 + phase) * 0.22))
    long_tone = np.sin(2 * np.pi * (v * 3.1 + warp + phase / 6.2831853))
    faded = 0.5 * (np.sin(u * 13.0 + phase) + np.sin(v * 10 + phase * 1.2))
    fleck = rng.normal(0.0, 0.005, (size, size)).astype(np.float32)
    # Four restrained timber tone variants; no painted fake seams because
    # the same atlas tiles are legitimately reused across different timbers.
    tile_tone = np.array([-0.012, 0.007, -0.003, 0.011], dtype=np.float32)[tile]
    tone = (0.034 * grain + 0.008 * micro + 0.030 * long_tone +
            0.012 * faded + fleck - 0.055 * knot + tile_tone)
    rgb = np.empty((size, size, 3), dtype=np.float32)
    # Slightly older, darker unsaturated brown, consistent with STYLE_GUIDE.
    for channel, (base, multiplier) in enumerate(
        ((0.435, 1.00), (0.333, 0.91), (0.250, 0.78))
    ):
        rgb[:, :, channel] = np.clip(base + tone * multiplier, 0.16, 0.60)

    rough = np.clip(0.86 + 0.022 * grain + 0.018 * long_tone +
                    knot * 0.035, 0.73, 0.96).astype(np.float32)
    # Matte wood, not deeply carved relief: suppress the first preview's
    # high-frequency normal ripples while retaining gentle fiber direction.
    height = (0.085 * grain + 0.025 * micro + 0.035 * long_tone -
              0.045 * knot).astype(np.float32)
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 1.65
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 1.65
    # Do not derive a tangent discontinuity across adjacent atlas cells.
    dx[:, size // 2 - 1:size // 2 + 1] = 0
    dy[size // 2 - 1:size // 2 + 1, :] = 0
    magnitude = 1.0 / np.sqrt(dx * dx + dy * dy + 1.0)
    normal = np.stack(
        ((1.0 - dx * magnitude) * 0.5,
         (1.0 - dy * magnitude) * 0.5,
         magnitude * 0.5 + 0.5),
        axis=-1,
    ).astype(np.float32)
    return {
        "base_color": _rgba(rgb),
        "roughness": _rgba(np.repeat(rough[:, :, None], 3, axis=2)),
        "normal_opengl": _rgba(normal),
    }


def apply_wood_pbr(obj, asset_id: str, output_dir: Path, seed: int, size: int,
                   surface_preset: str = "wood_crate"):
    if surface_preset not in {"wood_crate", "wood_prop"}:
        raise ValueError(f"Unsupported wood surface preset: {surface_preset}")
    if not obj.data.uv_layers:
        raise ValueError("Wood PBR requires the generator's longitudinal UVs")
    texture_dir = output_dir / "textures"
    texture_dir.mkdir(parents=True, exist_ok=True)
    arrays = make_wood_maps(size, seed)
    names = {
        "base_color": f"T_{asset_id}_BaseColor.png",
        "roughness": f"T_{asset_id}_Roughness.png",
        "normal_opengl": f"T_{asset_id}_Normal_OpenGL.png",
    }
    files, images = {}, {}
    statistics = {}
    for key, filename in names.items():
        path = texture_dir / filename
        images[key] = _save_image(
            f"{asset_id}_Wood_{key}", arrays[key], path,
            noncolor=key != "base_color",
        )
        files[key] = str(path)
        data = arrays[key][:, :, :3]
        statistics[key] = {
            "rgb_mean": [round(float(v), 4) for v in data.mean(axis=(0, 1))],
            "rgb_min": [round(float(v), 4) for v in data.min(axis=(0, 1))],
            "rgb_max": [round(float(v), 4) for v in data.max(axis=(0, 1))],
        }

    obj.data.materials.clear()
    material = _pbr_material(
        f"M_{asset_id}_WOOD_PBR",
        images["base_color"], images["roughness"], images["normal_opengl"],
    )
    obj.data.materials.append(material)
    # Shared shader helper uses 0.8 by default for rock materials.
    # Wood fiber normals are deliberately quieter than weathered stone.
    normal_nodes = [node for node in material.node_tree.nodes
                    if node.bl_idname == "ShaderNodeNormalMap"]
    if len(normal_nodes) != 1:
        raise RuntimeError("Wood material expected one tangent-space normal node")
    normal_nodes[0].inputs["Strength"].default_value = 0.55
    for face in obj.data.polygons:
        face.material_index = 0

    return {
        "generator": "procedural_wood_uv_atlas_v2",
        "surface_preset": surface_preset,
        "size": size,
        "seed": seed,
        "material": material.name,
        "grain_direction": "longitudinal UV U; 2x2 reusable variation atlas",
        "variation_tiles": 4,
        "visual_preset": "matte_aged_wood_review_v2",
        "normal_strength": 0.55,
        "base_color_space": "sRGB",
        "data_map_color_space": "Non-Color",
        "normal_convention": "OpenGL; UE5 green channel requires verification",
        "files": files,
        "texture_channel_statistics": statistics,
        "limitations": [
            "Material-only UV atlas; overlapping tiling UVs must not be reused for lightmaps",
            "Procedural color and tangent microrelief, not high-poly wood baking",
            "No AO, displacement, LOD or automatic UE5 material graph",
            "Check UV orientation, seam padding, FBX texture connections and UE normal green channel",
        ],
    }
