"""Batch the 31 unreviewed P0 static assets for ONE grouped offline art review.

Standard-library Python. Blender 5.2.3 runs locally, not in GitHub or ChatGPT.
Each asset is isolated; a bad item cannot erase successful results. Pipeline
hashes guard resumability, and failed attempts are retained as evidence.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import os
import subprocess
import sys
import traceback
import zipfile
from datetime import datetime, timezone
from pathlib import Path

PIPELINE_ROOT = Path(__file__).resolve().parent
ROOT = PIPELINE_ROOT.parents[1]
MANIFEST = PIPELINE_ROOT / "config" / "p0_remaining_assets.json"
GENERATOR = PIPELINE_ROOT / "blender" / "generate_p0_remaining.py"
PROCESSOR = PIPELINE_ROOT / "blender" / "process_static_asset.py"
MULTI_PBR = PIPELINE_ROOT / "blender" / "p0_multi_pbr.py"
WOOD_PBR = PIPELINE_ROOT / "blender" / "wood_pbr.py"
STONE_PBR = PIPELINE_ROOT / "blender" / "rock_pbr.py"
CRATE_HELPER = PIPELINE_ROOT / "blender" / "generate_wood_crate.py"
REPORT_DIR = ROOT / "art" / "workspace" / "p0_remaining_batch_v1"

# The first uploaded ZIP was inspected (31/31 auto-QA, 12 visuals retained,
# 19 requiring change). Reuse only these 12 exact *old* successful artifacts
# if the material/processor dependencies are byte-identical to that run.
# The 19 visual-revision targets must regenerate with the new source.
RETAINED_V1 = frozenset({
    "ENV_WALL_A001", "ENV_WALL_A002", "ENV_WALL_A003",
    "ENV_ROOF_A002", "ENV_OPENING_A001", "ENV_OPENING_A002",
    "ENV_STRUCTURE_A001", "ENV_STRUCTURE_A002",
    "ENV_ROAD_STONE_A001", "ENV_ROAD_STONE_A002",
    "ENV_BRIDGE_WOOD_A001", "ENV_TRAINING_PLATFORM_A001",
})
BASELINE_V1_FINGERPRINT = (
    "8a07938ef5c18c69e376290aa7523c454c357f02c7b09139ac4757fced9b1730"
)
# Second uploaded V2 review archive: the original 19 edited variants passed
# Blender QA; 14 new silhouettes passed human prototype screenshot review.
# Only pine (2), bamboo (1) and herbs (2) still require a visual V3.
RETAINED_V2 = frozenset({
    "ENV_ROCK_SMALL_A001", "ENV_ROCK_SMALL_A002", "ENV_ROCK_SMALL_A003",
    "ENV_SHRUB_A001", "ENV_SHRUB_A002", "ENV_SHRUB_A003",
    "ENV_GRASS_A001", "ENV_GRASS_A002", "ENV_GRASS_A003",
    "ENV_ROOF_A001", "ENV_ROAD_STONE_A003",
    "ENV_STALL_MARKET_A002", "ENV_SIGN_MARKET_A001",
    "ENV_CAVE_ENTRANCE_A001",
})
BASELINE_V2_FINGERPRINT = (
    "74a7a982f73fe28c9320a7acce7384f48f1d6a8971cc3540359cd2b74a71c27e"
)
REVISE_V3 = frozenset({
    "ENV_PINE_A001", "ENV_PINE_A002", "ENV_BAMBOO_A001",
    "ENV_SPIRIT_HERB_A001", "ENV_SPIRIT_HERB_A002",
})
BASELINE_SUPPORT_BLOBS = {
    "process_static_asset.py": "27de7bc5377c5144935c214130ae0cf60091dfed",
    "p0_multi_pbr.py": "51b8495f362d5988e46520c597a44792305e1db5",
    "wood_pbr.py": "36beaccf524fba1dfd9d6029da938193f47349cc",
    "rock_pbr.py": "a19c0f2a963d3a54a0602509bc5c9a3a4a58853b",
    "generate_wood_crate.py": "5e7026faa9239cbb4d2d9c766adb7d9fc4cd2ee8",
}


def git_blob_sha_bytes(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") +
                        bytes([0]) + data).hexdigest()


def supports_legacy_reuse():
    # Windows Git may check out the same committed Python source with CRLF
    # (core.autocrlf=true). Compare both raw and LF-normalized bytes to
    # the exact recorded Git blobs; never relax content comparison.
    files = (PROCESSOR, MULTI_PBR, WOOD_PBR, STONE_PBR, CRATE_HELPER)
    for path in files:
        data = Path(path).read_bytes()
        candidates = (
            git_blob_sha_bytes(data),
            git_blob_sha_bytes(data.replace(bytes([13, 10]), bytes([10]))),
        )
        if BASELINE_SUPPORT_BLOBS[path.name] not in candidates:
            return False
    return True


def may_reuse_retained_v1(asset_id, saved_hash, dependency_lock):
    return (
        dependency_lock
        and asset_id in RETAINED_V1
        and saved_hash == BASELINE_V1_FINGERPRINT
    )


def may_reuse_retained_v2(asset_id, saved_hash, dependency_lock):
    return (
        dependency_lock
        and asset_id in RETAINED_V2
        and saved_hash == BASELINE_V2_FINGERPRINT
    )


LABELS = {
    "small_rock": "中小型岩石", "pine": "松树",
    "bamboo": "竹类", "shrub": "灌木", "grass": "草丛",
    "wall": "墙体模块", "roof": "屋顶模块",
    "opening": "门窗模块", "structure": "柱梁模块",
    "road": "石板路模块", "bridge": "木桥",
    "stall": "第二款摊位（布棚）", "sign": "坊市招牌",
    "cave": "洞府入口", "platform": "石质修炼平台",
    "herb": "灵草",
}


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def nonempty(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size <= 0:
        raise RuntimeError(f"Required output missing/empty: {path}")
    return path


def fingerprint(paths):
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.as_posix().encode("utf-8"))
        digest.update(nonempty(path).read_bytes())
    return digest.hexdigest()


def validate_budget(data):
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported batch manifest schema")
    frozen = data["scope"]["existing_visual_prototypes"]
    specs = data["specs"]
    if len(specs) != 31 or len(frozen) != 9 or len(specs) + len(frozen) != 40:
        raise RuntimeError("P0 budget must be exactly 9 prior + 31 new = 40")
    identifiers = [s["asset_id"] for s in specs]
    if len(set(identifiers + frozen)) != 40:
        raise RuntimeError("Duplicate asset ID or attempt to regenerate a frozen asset")
    if set(s["family"] for s in specs) != set(LABELS):
        raise RuntimeError("Unaccounted P0 family")
    tallies = {name: sum(s["family"] == name for s in specs) for name in LABELS}
    if tallies != data["counts"]:
        raise RuntimeError("P0 family budget differs from the manifest")
    if (len([s for s in specs if s.get("visual_revision") == 1]) != 12 or
            len([s for s in specs if s.get("visual_revision") == 2]) != 14 or
            len([s for s in specs if s.get("visual_revision") == 3]) != 5):
        raise RuntimeError("Reviewed P0 split must be 12 V1 + 14 V2 + 5 V3")
    if {s["asset_id"] for s in specs if s["visual_revision"] == 1} != RETAINED_V1:
        raise RuntimeError("V1 retention list differs from reviewed manifest")
    if {s["asset_id"] for s in specs if s["visual_revision"] == 2} != RETAINED_V2:
        raise RuntimeError("V2 retention list differs from reviewed manifest")
    if {s["asset_id"] for s in specs if s["visual_revision"] == 3} != REVISE_V3:
        raise RuntimeError("V3 targeted changes differ from reviewed manifest")
    for s in specs:
        if not s["enabled"] or s["preview_views"] != 2:
            raise RuntimeError("Every remaining P0 asset requires double-view review")
        if len(s["target_dimensions_cm"]) != 3 or min(s["target_dimensions_cm"]) <= 0:
            raise RuntimeError("Invalid target dimensions: " + s["asset_id"])
        if s["material_mode"] != "multi_pbr_v1":
            raise RuntimeError("Unexpected material mode")
    return specs


def log_command(executable, arguments, logfile):
    logfile.parent.mkdir(parents=True, exist_ok=True)
    with logfile.open("w", encoding="utf-8", errors="replace") as handle:
        completed = subprocess.run([str(executable), *map(str, arguments)],
                                   stdout=handle, stderr=subprocess.STDOUT,
                                   cwd=str(ROOT), check=False)
    if completed.returncode != 0:
        tail = logfile.read_text(encoding="utf-8", errors="replace").splitlines()[-16:]
        print("\n".join(tail[-7:]), flush=True)
        raise RuntimeError(
            f"Process exited {completed.returncode}; see {logfile}"
        )


def evidence_paths(attempt, asset_id, surfaces):
    raw = attempt / "raw"
    output = attempt / "processed"
    paths = [
        raw / (asset_id + ".obj"),
        raw / (asset_id + ".mtl"),
        raw / (asset_id + ".generation.json"),
        output / "previews" / (asset_id + ".png"),
        output / "previews" / (asset_id + "_Back.png"),
        output / "reports" / (asset_id + ".json"),
        output / ("SM_" + asset_id + ".fbx"),
        output / ("SM_" + asset_id + ".blend"),
    ]
    for surface in surfaces:
        for suffix in ("BaseColor", "Roughness", "Normal_OpenGL"):
            paths.append(output / "textures" /
                         (f"T_{asset_id}_{surface}_{suffix}.png"))
    return paths


def validate_visual_revision(spec, source):
    """Semantic gates for V2 geometry, independent of mesh manifold QA."""
    requested = spec.get("visual_revision", 1)
    reported = source.get("visual_revision", 1)
    if requested != reported:
        raise RuntimeError("Visual design revision does not match the manifest")
    if requested == 1:
        return
    if requested not in (2, 3):
        raise RuntimeError("Unsupported P0 visual revision")
    family, variant = spec["family"], spec["variant"]
    parts = source["metrics"].get("part_counts") or {}
    checks = source["metrics"].get("design_checks") or {}

    def require(name, at_least=1):
        if parts.get(name, 0) < at_least:
            raise RuntimeError(
                f"{spec['asset_id']} visual revision component missing: "
                f"{name} >= {at_least}"
            )

    if requested == 3:
        if spec["asset_id"] not in REVISE_V3:
            raise RuntimeError("Unreviewed asset attempted a V3 silhouette")
        if family == "pine":
            require("Pine_Lateral_Bough", 9)
            require("Pine_Secondary_Bough", 54)
            require("Flat_Pine_Needle_Spray", 54)
            require("Pine_Crown_Fan", 30)
        elif family == "bamboo":
            require("Jointed_Bamboo_Culm", 8)
            require("Bamboo_Node_Collar", 48)
            require("Lanceolate_Bamboo_Leaf", 240)
        elif family == "herb":
            require("Herb_Root_Knot", 3)
            if "Herb_Loose_Soil" in parts:
                raise RuntimeError("Old large soil display disc returned")
            if variant == "moonleaf":
                require("Moonleaf_Low_Rosette_Blade", 6)
                require("Rounded_Moonleaf", 12)
                require("Moonleaf_Jade_Bud", 3)
            elif variant == "jadefern":
                require("Jade_Fern_Arching_Rachis", 18)
                require("Jade_Fern_Pinna", 108)
            else:
                raise RuntimeError("Unknown spirit herb V3 variant")
        else:
            raise RuntimeError("V3 is restricted to pine, bamboo and herbs")
        return

    if family == "small_rock":
        require("Water_Worn_Boulder" if variant == "stream_stones"
                else "Weathered_Rock", 5 if variant == "stream_stones" else 2)
        if source["metrics"]["faces"] < 600:
            raise RuntimeError("Stone mesh V2 lacks the resolved weathered facets")
    elif family == "pine":
        require("Pine_Lateral_Bough", 10)
        require("Flat_Pine_Needle_Spray", 20)
    elif family == "bamboo":
        require("Bamboo_Node_Collar", 30)
        require("Lanceolate_Bamboo_Leaf", 90)
    elif family == "shrub":
        require("Grounded_Shrub_Branch", 8)
        require("Shrub_Individual_Leaf", 24)
    elif family == "grass":
        require("Curved_Grass_Blade", 17)
        if "Grass_Blade" in parts:
            raise RuntimeError("Old conical grass returned")
    elif family == "roof" and variant == "gable_tile":
        require("Gable_Ridge")
        pitches = checks.get("gable_side_pitch_rad")
        if (not pitches or len(pitches) != 2 or
                pitches[0][0] != -1 or pitches[0][1] <= 0 or
                pitches[1][0] != 1 or pitches[1][1] >= 0):
            raise RuntimeError("Gable roof pitch slopes toward the ridge incorrectly")
    elif family == "road" and variant == "transition":
        require("Road_Transition_Pebble", 11)
    elif family == "stall":
        require("Muted_Woven_Cloth_Panel", 4)
        require("Front_Fabric_Valance", 4)
        if "Muted_Cloth_Awning" in parts:
            raise RuntimeError("Hard-panel awning returned")
    elif family == "sign":
        require("Small_Octagonal_Seal")
        require("Sign_Panel_Trim", 2)
        if "Sign_Emblem_Cross" in parts:
            raise RuntimeError("Unreviewed cross sign returned")
    elif family == "cave":
        require("Recessed_Cave_Return", 2)
        require("Stone_Threshold")
        if "Cave_Dark_Opening" in parts:
            raise RuntimeError("Cave opening is blocked by a black plane")
    elif family == "herb":
        if variant == "moonleaf":
            require("Rounded_Moonleaf", 18)
        else:
            require("Jade_Fern_Pinna", 80)


def validate_attempt(spec, attempt):
    asset_id = spec["asset_id"]
    raw = attempt / "raw"
    output = attempt / "processed"
    source = read_json(nonempty(raw / (asset_id + ".generation.json")))
    qa = read_json(nonempty(output / "reports" / (asset_id + ".json")))
    if (source.get("asset_id") != asset_id or
            source.get("generator") != "blender_p0_remaining_v1" or
            source.get("family") != spec["family"] or
            source.get("variant") != spec["variant"] or
            source.get("seed") != spec["seed"]):
        raise RuntimeError(f"{asset_id} generation metadata or seed mismatch")
    validate_visual_revision(spec, source)
    if (source["metrics"]["non_manifold_edges"] != 0 or
            source["metrics"]["uv_layers"] < 1 or
            source["metrics"]["parts"] < 1 or
            source["metrics"]["faces"] > 50000):
        raise RuntimeError(f"{asset_id} generator topology/UV/complexity failed")
    if qa.get("asset_id") != asset_id or qa.get("quality_status") not in ("REVIEW_REQUIRED", "PASS"):
        raise RuntimeError(f"{asset_id} processing report has invalid status")
    metrics = qa["metrics"]
    if (metrics.get("non_manifold_edges") != 0 or
            metrics.get("collision_generated") is not True or
            metrics.get("uv_layers", 0) < 1 or
            metrics.get("materials", 0) < 1 or
            metrics.get("faces", 0) > 50000):
        raise RuntimeError(f"{asset_id} mesh/collision/material QA failed")
    cleanup = metrics.get("mesh_cleanup") or {}
    if (cleanup.get("merge_by_distance_applied") is not False or
            cleanup.get("non_manifold_after_cleanup") != 0):
        raise RuntimeError(f"{asset_id} processor welded or opened closed shells")
    for i, expected in enumerate(spec["target_dimensions_cm"]):
        if abs(source["metrics"]["dimensions_cm"][i] - expected) > .1:
            raise RuntimeError(f"{asset_id} raw dimension drift axis {i}")
        if abs(metrics["dimensions_cm"][i] - expected) > max(1.0, .01 * expected):
            raise RuntimeError(f"{asset_id} processed dimension drift axis {i}")
    pbr = qa.get("pbr") or {}
    if pbr.get("generator") != "p0_surface_pbr_v1":
        raise RuntimeError(f"{asset_id} unexpected multi-PBR generator")
    surfaces = source["metrics"].get("surface_tags") or []
    if (not surfaces or len(surfaces) != len(set(surfaces)) or
            set(surfaces) != set(pbr.get("surface_tags") or [])):
        raise RuntimeError(f"{asset_id} OBJ/MTL surface tags not preserved")
    if metrics["materials"] != len(surfaces):
        raise RuntimeError(f"{asset_id} lost material slots")
    files = pbr.get("files") or {}
    if set(files) != set(surfaces):
        raise RuntimeError(f"{asset_id} lacks some PBR surface maps")
    for surface in surfaces:
        if set(files[surface]) != {"base_color", "roughness", "normal_opengl"}:
            raise RuntimeError(f"{asset_id} incomplete PBR map channels for {surface}")
    for required in evidence_paths(attempt, asset_id, surfaces):
        nonempty(required)
    return {
        "asset_id": asset_id,
        "family": spec["family"],
        "variant": spec["variant"],
        "status": "READY_FOR_REVIEW",
        "auto_qa": qa["quality_status"],
        "surface_tags": surfaces,
        "dimensions_cm": metrics["dimensions_cm"],
        "parts": source["metrics"]["parts"],
        "faces": metrics["faces"],
        "warnings": qa.get("warnings", []),
    }


def next_attempt(asset_dir):
    for number in range(1, 1000):
        path = asset_dir / f"attempt_{number:03d}"
        if not path.exists():
            path.mkdir(parents=True)
            return path
    raise RuntimeError(f"Too many attempts recorded for {asset_dir.name}")


def run_one(spec, blender, output_root, pipe_hash, dependency_lock=False):
    asset_id = spec["asset_id"]
    asset_dir = output_root / "assets" / asset_id
    asset_dir.mkdir(parents=True, exist_ok=True)
    existing = asset_dir / "latest.json"
    if existing.exists():
        saved = read_json(existing)
        current = saved.get("pipeline_fingerprint") == pipe_hash
        locked_v1 = may_reuse_retained_v1(
            asset_id, saved.get("pipeline_fingerprint"), dependency_lock
        )
        locked_v2 = may_reuse_retained_v2(
            asset_id, saved.get("pipeline_fingerprint"), dependency_lock
        )
        if (current or locked_v1 or locked_v2) and saved.get("status") == "READY_FOR_REVIEW":
            attempt = asset_dir / saved["attempt"]
            try:
                validate_attempt(spec, attempt)
                tag = ("RETAINED-V1" if locked_v1 and not current else
                       "RETAINED-V2" if locked_v2 and not current else "REUSE")
                print(f"[{tag}] {asset_id} passed QA; no Blender rerun", flush=True)
                return saved
            except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
                print(f"[RECHECK] {asset_id}: previous outputs invalid: {exc}", flush=True)

    attempt = next_attempt(asset_dir)
    raw = attempt / "raw"
    output = attempt / "processed"
    raw.mkdir()
    asset_base = raw / asset_id
    gen_log = attempt / "generation.log"
    process_log = attempt / "processing.log"
    state = {
        "asset_id": asset_id,
        "family": spec["family"],
        "variant": spec["variant"],
        "target_dimensions_cm": spec["target_dimensions_cm"],
        "pipeline_fingerprint": pipe_hash,
        "attempt": attempt.name,
        "status": "FAILED",
        "error": "",
        "started_at": timestamp(),
        "finished_at": None,
    }
    try:
        print(f"[GEN] {asset_id} ({spec['family']}/{spec['variant']})", flush=True)
        log_command(blender, [
            "--background", "--factory-startup", "--python-exit-code", "3",
            "--python", GENERATOR,
            "--", "--asset-id", asset_id, "--output", asset_base.with_suffix(".obj"),
            "--seed", spec["seed"],
            "--checkpoint-file", attempt / "generation.stage.log",
        ], gen_log)
        print(f"[PBR/QA] {asset_id}", flush=True)
        log_command(blender, [
            "--background", "--factory-startup", "--python-exit-code", "3",
            "--python", PROCESSOR,
            "--", "--asset-id", asset_id,
            "--input", asset_base.with_suffix(".obj"),
            "--output-dir", output, "--preview-resolution", "512",
            "--preview-back-view", "--p0-multi-pbr",
            "--texture-size", "256", "--texture-seed", spec["seed"],
            "--checkpoint-file", attempt / "processing.stage.log",
        ], process_log)
        inspected = validate_attempt(spec, attempt)
        state.update(inspected)
        print(f"[PASS] {asset_id}: {inspected['parts']} closed parts, "
              f"{inspected['faces']} processed faces", flush=True)
    except Exception as exc:
        state["error"] = str(exc)
        last_stage = ""
        for path in (attempt / "processing.stage.log", attempt / "generation.stage.log"):
            if path.is_file():
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
                if lines:
                    last_stage = lines[-1]
                    break
        state["last_stage"] = last_stage
        print(f"[FAIL] {asset_id}: {str(exc)}", flush=True)
    finally:
        state["finished_at"] = timestamp()
        write_json(asset_dir / "latest.json", state)
    return state


def review_html(manifest, results, path):
    revisions = {spec["asset_id"]: spec.get("visual_revision", 1)
                 for spec in manifest["specs"]}
    counts = {"READY_FOR_REVIEW": 0, "FAILED": 0}
    for result in results:
        counts[result["status"]] += 1
    chunks = [
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<title>P0 Environment Assets — Batch Review</title>",
        "<style>body{margin:24px auto;max-width:1370px;padding:0 18px;"
        "background:#202521;color:#e9eee9;font-family:system-ui,sans-serif}"
        "h1{font-size:27px}h2{margin:25px 0 12px;border-bottom:1px solid #596159;padding-bottom:8px}"
        "h3{font-size:15px;margin:8px 0}.grid{display:grid;"
        "grid-template-columns:repeat(auto-fit,minmax(370px,1fr));gap:16px}"
        ".card{background:#303933;border-radius:12px;padding:14px;"
        "border:1px solid #59655b}.images{display:grid;grid-template-columns:1fr 1fr;gap:7px}"
        "img{display:block;width:100%;border-radius:5px}"
        ".meta{color:#c8d0c7;font-size:12px}.fail{color:#ffc6b6}"
        "a{color:#b6ddc1}code{font-size:12px}.tags{color:#a8c0b4}"
        "summary{cursor:pointer} .status{font-weight:700}</style></head><body>",
        "<h1>P0 山谷坊市 · 31 款环境资产 V3 集中复核</h1>",
        "<p>原有 9 款已审核视觉原型不参与生成；"
        "本轮保留 12 款 V1 和 14 款 V2 产物，仅重生成 5 款自然资产。"
        "以下展示 31 款正反视图与各自独立 QA。</p>",
        f"<p class='status'>READY_FOR_REVIEW: {counts['READY_FOR_REVIEW']} / 31　"
        f"FAILED: {counts['FAILED']} / 31</p>",
        "<p class='meta'>状态只表示自动生成/QA；还没有任何一款因此获得正式"
        " HUMAN_APPROVED 或 UE5 验收。无模型可用时请看失败日志。"
        "布棚、植被、桥梁的交互碰撞及材质仍是原型。</p>",
    ]
    for family, title in LABELS.items():
        items = [r for r in results if r["family"] == family]
        chunks.extend([f"<h2>{html.escape(title)} ({len(items)})</h2>", "<div class='grid'>"])
        for item in items:
            aid = html.escape(item["asset_id"])
            state = item["status"]
            attempt = html.escape(item["attempt"])
            root = f"assets/{aid}/{attempt}"
            revision = revisions.get(item["asset_id"], 1)
            rev_label = {1: "V1 retained", 2: "V2 retained",
                         3: "V3 targeted"}.get(revision, "Unknown revision")
            desc = f"{item['variant']} | {rev_label} | {state}"
            chunks.append("<article class='card'>")
            chunks.append(f"<h3>{aid}</h3><div class='meta'>{html.escape(desc)}</div>")
            if state == "READY_FOR_REVIEW":
                chunks.append("<div class='images'>")
                for suffix, label in (("", "正面"), ("_Back", "背面")):
                    img = f"{root}/processed/previews/{aid}{suffix}.png"
                    chunks.append(
                        f"<figure style='margin:5px 0'>"
                        f"<img loading='lazy' src='{img}' alt='{label} {aid}'>"
                        f"<figcaption class='meta'>{label}</figcaption></figure>"
                    )
                chunks.append("</div>")
                chunks.append(
                    f"<p class='meta'>构件 {item.get('parts', '?')} | "
                    f"面数 {item.get('faces', '?')} | "
                    f"材质 {html.escape(', '.join(item.get('surface_tags', [])))}</p>"
                )
                chunks.append(
                    f"<p><a href='{root}/processed/reports/{aid}.json'>QA JSON</a>"
                    f" | <a href='{root}/raw/{aid}.generation.json'>生成数据</a>"
                    f" | <a href='{root}/processed/SM_{aid}.fbx'>FBX</a>"
                    f" | <a href='{root}/processed/SM_{aid}.blend'>BLEND</a></p>"
                )
            else:
                chunks.append("<p class='fail'>生成或严格 QA 未通过，无法视觉批准。</p>")
                chunks.append(f"<pre class='meta'>{html.escape(item.get('error', 'Unknown error'))}</pre>")
                chunks.append(
                    f"<p><a href='{root}/generation.log'>生成日志</a> | "
                    f"<a href='{root}/processing.log'>加工日志</a></p>"
                )
            chunks.append("</article>")
        chunks.append("</div>")
    chunks.append(
        "<p class='meta'>请统一提交本页全局截图或将重点异常的资产卡片截图发回。"
        "未审核项目继续停留在原型候选状态。</p></body></html>"
    )
    path.write_text("\n".join(chunks), encoding="utf-8")


def build_review_bundle(output_root, results, destination):
    """Package all lightweight review evidence for one upload to ChatGPT.

    Contains previews, material PNGs, QA and generation JSON; deliberately
    excludes FBX/BLEND binaries, crashes and native logs from the art upload.
    A linked local review.html is also included for side-by-side comparison.
    """
    included = {output_root / "review.html", output_root / "run_summary.json"}
    for item in results:
        attempt = (output_root / "assets" / item["asset_id"] /
                   item["attempt"])
        if item["status"] == "READY_FOR_REVIEW":
            stem = item["asset_id"]
            included.add(attempt / "raw" / f"{stem}.generation.json")
            included.add(attempt / "processed" / "reports" / f"{stem}.json")
            included.add(attempt / "processed" / "previews" / f"{stem}.png")
            included.add(attempt / "processed" / "previews" / f"{stem}_Back.png")
            for surface in item.get("surface_tags", []):
                for channel in ("BaseColor", "Roughness", "Normal_OpenGL"):
                    included.add(attempt / "processed" / "textures" /
                                 f"T_{stem}_{surface}_{channel}.png")
        else:
            for name in ("generation.log", "processing.log",
                         "generation.stage.log", "processing.stage.log"):
                candidate = attempt / name
                if candidate.is_file() and candidate.stat().st_size > 0:
                    included.add(candidate)
    for file in included:
        nonempty(file)
    staging = destination.with_suffix(".tmp")
    with zipfile.ZipFile(staging, mode="w", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=4, allowZip64=True) as archive:
        archive.writestr(
            "README_REVIEW.txt",
            "P0 remaining 31-asset combined prototype review.\n"
            "This ZIP contains previews, JSON evidence and PBR prototype maps.\n"
            "FBX and BLEND files remain in the local art/workspace batch folder.\n"
            "The HTML's FBX/BLEND download links only work in that local folder.\n"
            "Do not assume visual, UE5 or gameplay approval from this bundle.\n"
        )
        for path in sorted(included):
            archive.write(path, arcname=path.relative_to(output_root).as_posix())
    staging.replace(destination)
    return destination


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--blender", type=Path, required=True)
    ap.add_argument("--run-tests", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-assets", type=int, default=0,
                    help="Only for local debugging; do not use for final 31-item review")
    a = ap.parse_args(argv)
    manifest = read_json(MANIFEST)
    specs = validate_budget(manifest)
    print(f"Budget: {len(manifest['scope']['existing_visual_prototypes'])} frozen + "
          f"{len(specs)} remaining = 40 P0 asset slots", flush=True)
    for family, n in manifest["counts"].items():
        print(f"  {family}: {n}", flush=True)
    if a.dry_run:
        print("Dry run only: no Blender, QA or new approval.")
        return 0
    if not a.blender.is_file():
        raise FileNotFoundError(f"Blender executable missing: {a.blender}")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    version_log = REPORT_DIR / "blender-version.log"
    log_command(a.blender, ["--version"], version_log)
    print(version_log.read_text(encoding="utf-8", errors="replace").splitlines()[0])
    if a.run_tests:
        tests_log = REPORT_DIR / "contract-tests.log"
        print("Running all art-pipeline registry/contract tests...", flush=True)
        log_command(sys.executable, [
            "-m", "unittest", "discover",
            "-s", PIPELINE_ROOT / "tests", "-v",
        ], tests_log)
        print("All standard-library tests passed.", flush=True)
    source_hash = fingerprint(
        [MANIFEST, GENERATOR, PROCESSOR, MULTI_PBR,
         WOOD_PBR, STONE_PBR, CRATE_HELPER]
    )
    selected = specs[:a.max_assets] if a.max_assets > 0 else specs
    support_lock = supports_legacy_reuse()
    print(
        f"Reviewed V1 artifact retention: {'enabled' if support_lock else 'disabled (dependency drift)'}; "
        "12 V1 + 14 V2 retained / 5 require new Blender generation.",
        flush=True,
    )
    # Existing valid successes skip all Blender subprocess calls; any stale
    # or failed item receives a new attempt directory. Never rewrite the
    # user-approved nine asset family outputs or prior successful attempts.
    results = []
    for i, spec in enumerate(selected, start=1):
        print(f"[{i}/{len(selected)}]", end=" ", flush=True)
        state = run_one(spec, a.blender, REPORT_DIR, source_hash, support_lock)
        results.append(state)
        summary = {
            "updated_at": timestamp(),
            "pipeline_fingerprint": source_hash,
            "budget": manifest["scope"],
            "attempted": len(results),
            "total_remaining": len(specs),
            "results": results,
        }
        write_json(REPORT_DIR / "run_summary.json", summary)
        review_html(manifest, results, REPORT_DIR / "review.html")
    # No false success if a single asset has a missing, malformed or
    # non-manifold mesh. The index still shows all failures with links.
    failed = [x for x in results if x["status"] != "READY_FOR_REVIEW"]
    print("\nP0 batch results:", flush=True)
    print(f"  READY_FOR_REVIEW = {len(results) - len(failed)} / {len(selected)}")
    print(f"  FAILED = {len(failed)}")
    print(f"  Offline review: {REPORT_DIR / 'review.html'}")
    print(f"  Summary JSON: {REPORT_DIR / 'run_summary.json'}")
    if len(results) == len(specs):
        bundle_path = build_review_bundle(
            REPORT_DIR, results, REPORT_DIR / "p0_remaining_review_bundle.zip"
        )
        print(f"  ONE-FILE upload for grouped review: {bundle_path}")
    else:
        print("  Debug subset only; no complete 31-asset review bundle.")
    print("  All states are PROTOTYPE ONLY; no UE5 or registry writes.")
    if failed or len(results) != len(specs):
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as err:
        print("P0_BATCH_FATAL:", err, file=sys.stderr)
        traceback.print_exc()
        sys.exit(2)
