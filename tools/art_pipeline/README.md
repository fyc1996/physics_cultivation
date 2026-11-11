# AI Art Pipeline — Foundation

> **Current art direction (2026-11-11):** The user-supplied valley market A001 render is the binding target. The prior P0 40/40 batch is a technical/blockout baseline **not approved for target visual quality**. The active path is a same-camera valley Hero Shot, selective upgraded geometry for 15 existing P0 IDs, then user visual comparison. The older 31-item batch below is retained as historical evidence; no new P0 IDs, official approvals, UE integration, or NPC training are implied.


Dependency-free asset registry and Blender background processor for static game assets. AI services are optional authoring-time providers; the game remains fully offline.

## Active: Valley Market Hero Shot A001 (first scene-quality candidate)

The user's supplied square valley-market render is the current reference
for **final visual quality**. Earlier P0 40/40 results remain **technical
blockout evidence only**, not finished art.

This workflow **does not rerun the entire 40-item P0 batch**. It creates
one Blender scene containing:
- a coarse layout image at a candidate reference viewpoint;
- a second image from that exact same Blender camera, with stone paving,
  layered traditional roof tiles, timber/whitewashed shops, bridge,
  river and wet rocks, weathered cliff/cave, pines, bamboo and valley mist;
- an editable `scene_hero.blend` and separately grouped FBX geometry
  candidates with provenance matching **15 existing P0 asset IDs**.

A one-command Windows run:

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_valley_hero_shot.ps1 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

The script isolates each run under
`art/workspace/valley_hero_shot_a001/<run>/`, and opens
`review.html` after checking the output files. Upload the **single**
`valley_hero_a001_review_bundle.zip` (both PNGs + JSON and HTML)
to review overall art direction. To show the actual supplied target
beside those two images, optionally add
`-ReferenceImage 'D:\path\to\the\user_target.png'`;
the original chat attachment has not yet been copied into GitHub.

**Important:** The camera is an initial 3D approximation of the source
composition, not an exact camera reconstruction from a single picture.
The 15 FBX files are **scene-level assemblies**, not dimension-normalized
drop-in replacements for the original 40-entry asset registry;
Blender procedural shading must be baked or rebuilt for Unreal.
The script is committed but **has not been run on the user's Blender**,
so no claim of visual similarity, successful UE5 import or final
approval is made. Older individual generators/QA and all P0 asset IDs
remain intact; no new planning documents or NPC work were started.

## Scope
- cli.py: append-only JSONL asset registry and guarded state transitions.
- blender/process_static_asset.py: GLB/GLTF, FBX or OBJ static mesh import; merge, normalize, origin, normals, provisional UV/material, box collision proxy, preview, FBX, BLEND and JSON report.
- providers/README.md: provider contract; no vendor selected.
- unreal/README.md: UE boundary; no .uproject exists, so engine integration is not claimed.
- tests/: standard-library registry tests.

## Requirements
- Registry CLI: Python 3.10+, standard library only.
- Blender processor: run in Blender's bundled Python with relevant import/export operators enabled. OBJ calibration workflow validated locally on Blender 5.0.0; other import formats remain untested.
- UE integration: requires a real Unreal project and Editor Scripting/Python plugins.

## Registry quick start

```bash
python tools/art_pipeline/cli.py init
python tools/art_pipeline/cli.py create --asset-id ENV_ROCK_LARGE_A001 --name '山谷大型岩石 A' --category environment --asset-type rock --dimensions-cm 240 180 210 --reference art/references/master/overall_style.png
python tools/art_pipeline/cli.py list
python tools/art_pipeline/cli.py show ENV_ROCK_LARGE_A001
python tools/art_pipeline/cli.py transition ENV_ROCK_LARGE_A001 CONCEPT_READY --note '概念图已生成'
```

Pass `--registry <path>` before the subcommand to use a test registry. Each JSONL line is a complete snapshot; the last record per asset ID is authoritative.

## Blender quick start

```bash
blender --background --python tools/art_pipeline/blender/process_static_asset.py -- --input art/generated/raw_3d/rock.glb --asset-id ENV_ROCK_LARGE_A001 --output-dir art/export/ENV_ROCK_LARGE_A001 --target-dimensions-cm 240 180 210
```

Source coordinates are assumed to be metres. Scene units are explicitly metric with scale_length=1; FBX uses apply_unit_scale=True and global_scale=1. The --fbx-scale option is an additional geometric multiplier, not a metre-to-centimetre conversion. Verify with a 100 cm calibration cube in the actual UE project before batch export. UV and box collision are provisional. LOD and texture baking are not included in v1.

## Tests

```bash
python -m unittest discover -s tools/art_pipeline/tests -v
```

## Source control
- Never commit provider API keys or .env files.
- Keep raw meshes, .blend working files and exports out of ordinary Git history until Git LFS/external storage policy is chosen.
- Version prompts, metadata, manifests and small approved references.
- Automated QA does not replace art review or in-engine validation.

## Local validation (2026-11-06)

See [production validation and remaining gaps](../../docs/art/PIPELINE_VALIDATION.md). Registry/syntax tests: 7 passed. An OBJ 100 cm cube produced PNG, FBX, BLEND and a report in Blender 5.0.0; independent FBX reimport preserved 1 metre bounds, UV/material and matching UCX collision. This does not replace Unreal calibration or visual approval.

Recheck a produced calibration cube inside Blender:

```bash
blender --background --factory-startup --python-exit-code 3 --python tools/art_pipeline/tests/verify_calibration_export.py -- --fbx art/validation/pipeline-smoke/cube-fixed/SM_TEST_CALIBRATION_100CM.fbx
```

The example JSON is not automatically consumed by the processor: supply supported CLI arguments explicitly. Registry states are managed separately from processing and do not prove that files exist or that a person has reviewed them. AI generation, LOD/baking, and Unreal import are not implemented.

## Blender 5.0 one-command rock pilot (Windows)

The first **local procedural greybox**, not an AI 3D model or a released game asset. The pilot reuses the already tested OBJ input path: seeded rock -> OBJ/MTL -> static processor -> preview PNG, FBX, BLEND, JSON report. No paid services, GPU AI model, or UE project required.

From the local repository in PowerShell (do not run `git pull` with uncommitted work without checking it first):

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\run_rock_pilot.ps1 -Count 1
```

For the three large-rock variants and optional local registry tests:

```powershell
.\tools\art_pipeline\run_rock_pilot.ps1 -Count 3 -Seed 42 -RunTests
```

The runner finds Blender 5.0 via `blender.exe` in PATH, `BLENDER_EXE` environment variable, the default installation directory, or explicit `-BlenderPath 'C:\...\blender.exe'`. It runs Blender headlessly, records a separate log for each stage, keeps going after an individual asset failure, and writes `run_summary.json` for the batch.

Outputs go under a uniquely named `art/workspace/rock_pilot_...` folder; this directory is gitignored, so large generated assets are **not pushed to GitHub**. Open each `processed/previews/*.png` to review and inspect the corresponding `processed/reports/*.json`. The scripts do not change the official asset registry or mark anything `HUMAN_APPROVED` automatically.

**Validation boundary:** the repository contains an earlier Blender 5.0.0 OBJ calibration-cube pass. The user reported a successful Blender 5.0.0 Windows PowerShell run on 2026-11-09: 1/1 rock asset, 0 failures, and the runner found all expected output files. This confirms process-level smoke testing only; PNG appearance, QA report contents, FBX correctness, and UE integration still require review. The material is only a muted greybox (stone/moss flat colors), not final PBR texture; UE in-game checks remain pending.

### Rock pilot v2 preview adjustments (2026-11-09)

The first user-submitted preview was too pale, small in frame, and visually soft/crumpled; its art review **failed** while the process-level smoke test succeeded. The generator now emphasizes broad fractured masses instead of high-frequency noise. The rock pilot explicitly applies muted blue-grey/moss flat-color materials using `--prototype-rock-material`, and the static processor uses lower key-light intensity, tighter framing, and a preview-only ground plane. The material flag is opt-in and must **not** be used for ordinary textured production models.

A new run is required: existing images do not change after `git pull`. The v2 preview appearance, FBX, and report have not yet been verified on the user's Blender 5.0 installation. Do not assume flat-color greybox material is game-ready PBR.

### Rock generator v3: three explicit types (2026-11-09)

The three user-submitted v2 previews were extremely similar despite different seeds. v3 therefore separates the **primary silhouette** from the random seed. The shared config file `config/rock_profiles.json` defines each type's bounding proportions, angularity, cap/bottom deformation, and requested target size:

| Asset ID | `rock_type` | Intended silhouette | Typical placement |
|---|---|---|---|
| ENV_ROCK_LARGE_A001 | `flat` | low broad slab (卧石) | stream and roadside |
| ENV_ROCK_LARGE_A002 | `block` | thick angular mass (块石) | slopes and piled boulders |
| ENV_ROCK_LARGE_A003 | `upright` | tall narrow standing rock (立石) | cave approaches and mountain paths |

To run one example of each, open PowerShell in the local repository:

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\run_rock_pilot.ps1 -Count 3 -Seed 42 -RunTests
```

The runner automatically maps A001/A002/A003 to flat/block/upright, reads the **same profile JSON** as the Blender generator, and opens a new output folder for each run. After completion, open `art/workspace/rock_pilot_<timestamp>_<id>/review.html` to compare every image in one offline browser page. All raw models, reports, and previews remain local; no automatic approval, cloud request, or UE import is performed.

For an individual generator invocation, append `--rock-type flat|block|upright` after the existing `--seed` argument (use exactly one of the three values). The batch runner already sets this automatically.

The earlier v2 full-batch screenshots were reviewed and considered **technically useful but insufficiently diverse**. The v3 morphology profile checks pass on the committed configuration; actual Blender 5.0 mesh generation, preview appearance, and FBX export have **not** yet been revalidated for v3. These are provisional flat-color greybox assets, not formal P0 art approvals.

### Rock v3 screenshot review: silhouette accepted, art not yet final

The user shared one complete local `review.html` screenshot showing all three types. Their **shape distinction is accepted** (low flat slab, thick block, tall upright); the `REVIEW_REQUIRED` labels remain, and no per-asset QA JSON or UE import verification was supplied. These are still greybox assets, not approved PBR art.

A follow-up source-only fix enlarged the studio preview ground to avoid visible black triangular boundaries on tall assets and replaced non-ASCII literals in the Windows PowerShell review page with HTML entities for reliable Chinese labels. These small display fixes are pending a future local run; do not rerun solely for them.

Next production milestone: exportable/portable rock PBR textures, not just Blender-only shader colors. Validate Base Color/Roughness/Normal maps with an FBX reimport and later a real UE5 project; preserve the three accepted silhouette profiles as the baseline.

## Rock PBR v1 pilot: offline portable texture PNGs (2026-11-09)

Rock silhouettes `flat`, `block`, and `upright` were accepted as **distinct greybox shapes** based on the user's v3 review-page screenshot. This next stage addresses appearance, not shape. It does not require a cloud AI provider or CUDA; uses NumPy included with Blender 5.0 and the Blender Image API.

The previous flat-color `--prototype-rock-material` switch remains supported for older greybox tests. The **Windows pilot now uses `--rock-pbr`** to generate, save and verify four standalone 512x512 PNGs per asset: `Stone_BaseColor`, `Moss_BaseColor`, `Roughness`, `Normal_OpenGL`. It creates two Blender materials that share roughness/normal textures; sparse upward-facing moss patches are assigned by geometry. These are authored in **UV space** using tiled procedural patterns. It is *not* a bake of high-poly geometry and does **not** produce AO/displacement.

Use the established batch runner in Windows PowerShell, starting with one asset to inspect the texture quality before running all three:

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\run_rock_pilot.ps1 -Count 1 -RunTests
```

Afterwards, open the newly printed `art/workspace/rock_pilot_.../review.html` in a browser. Its asset card links to the four texture files and the JSON QA report. After the first model's PBR shading looks right, run `-Count 3` to rebuild all three types.

The Blender processor's PBR-specific flags are `--rock-pbr --texture-size 512 --texture-seed 42`. Allowed texture sizes: 256/512/1024; `--rock-pbr` and `--prototype-rock-material` are intentionally mutually exclusive. Only activate PBR generation when processing a rock mesh. A separate `output/textures/` folder is mandatory for FBX/UE import. The script checks that each PNG exists and has nonzero size and includes the four paths in its JSON report.

### UE5 transfer precautions

- Import the mesh FBX **and** PNG textures. Do not assume FBX automatically reconstructs Blender shader node graphs in Unreal.
- In Unreal create a material (or material instances) explicitly connecting Base Color, Roughness and Normal. For the Normal map, import it as a normal-map texture and verify **OpenGL vs DirectX green-channel orientation** with a lit test mesh before deciding whether to flip the green channel.
- Roughness/Normal are data textures (Non-Color in Blender); Base Color uses sRGB. Do not treat roughness as a color image.
- AO is **not** baked; final color/normal/roughness quality, UV seams, texel density, material slots, mesh collision, and in-engine lighting still require review.
- The normal map represents UV-space procedurally synthesized microrelief, **not physical cracks or higher-resolution sculpt detail**. The underlying rock silhouettes remain comparatively faceted.

**Verification boundary:** code and static contract tests have been added, but a Blender 5.0 PBR texture run and Unreal FBX+texture import have **not** been completed in this conversation. A successful PNG file check alone does not mean the PBR material has passed visual acceptance.

### Rock PBR appearance v2 — after first visual review

The user submitted a PBR render of `ENV_ROCK_LARGE_A001`. The automated renderer worked, but **the appearance did not pass review**: the stone was nearly black, the grain looked muddy and moss patches were very dark. The three distinct rock silhouettes remain unchanged.

The second revision brightens **the exported Base Color maps themselves** (not merely studio lights), slightly increases fine relief and restrained sediment striation, brightens moss, and adds an optional PBR-only soft fill and tighter camera framing. Four output names and the existing one-command Windows runner remain unchanged. New QA JSON includes `pbr.texture_channel_statistics` and `pbr.generator = "procedural_uv_maps_v2"`; the runner and static tests expect this version.

Run the same one-asset pilot after syncing the repository:

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\run_rock_pilot.ps1 -Count 1 -RunTests
```

Open the **newly created** offline review page; older run folders retain the previous dark textures. Review the stone's hue, texture contrast and moss visibility. This revision has **not yet been executed or visually accepted** on the user's Blender 5.0 installation. A good preview still does not establish FBX/UE5 material compatibility.

### Rock PBR v3: continuous moss coverage (after screenshot review)

The latest one-asset screenshot proved v2's stone color had become readable, **but moss still appeared as flat green triangles** because the Blender processor painted whole polygons via `material_index`. This is a source-level problem, not a problem a lighter color or stronger render can solve.

v3 rasterizes a geometry-aware moss mask into UV space. It combines **smoothed shared-vertex normals**, relative height, and object-space 3D noise to produce soft continuous moss patches instead of assigning moss to whole polygons. The normal map and stone strata remain provisional, and UV seam dilation is still a known limitation. The three previously accepted rock silhouette profiles are unchanged.

Each run now saves **six portable textures per asset** under `processed/textures/`:

| PNG suffix | Purpose |
|---|---|
| `_BaseColor.png` | Final stone+moss BaseColor for the simple one-material UE workflow |
| `_Stone_BaseColor.png` | Stone-only base color |
| `_Moss_BaseColor.png` | Moss-only base color |
| `_MossMask.png` | Soft grayscale moss placement mask for later authoring |
| `_Roughness.png` | Non-color roughness |
| `_Normal_OpenGL.png` | Tangent-space normal map; check UE green-channel orientation |

The runner now requires all six PNGs to be present and nonempty, plus a JSON report with `pbr.generator = "procedural_uv_maps_v3"`. `moss_uv_pixel_fraction` reports UV-area coverage at a low mask threshold, **not percentage of true world surface area**. The Blender FBX is given **one PBR material** referencing the combined BaseColor, Roughness and Normal; the game engine still must reconstruct and verify material connections.

Local one-asset test:

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\run_rock_pilot.ps1 -Count 1 -RunTests
```

Then open the new `review.html` and inspect the composite BaseColor and MossMask links as well as the model preview. Do not regenerate all three before the single updated moss mask passes visual review.

**Verification status:** v3 code committed; Blender execution, PNG visual QA, exported FBX and UE material checks still pending.

## Second asset class: procedural stone steps v1 (2026-11-09)

The first three rock prototypes passed **shape distinction and PBR consistency review** using the user's three-column screenshots. They are still prototype art, not approved UE5 assets. This second pilot tests **functional modular surfaces**, not arbitrary boulders.

### Supported step types

| Asset ID | Generator type | Target dimensions (cm) | Purpose |
|---|---|---|---|
| `ENV_STEP_STONE_A001` | `flat_step` | 140 × 80 × 22 | Walkable basic step for market paths |
| `ENV_STEP_STONE_A002` | `block_step` | 160 × 90 × 38 | Thick threshold/raised path element |
| `ENV_STEP_STONE_A003` | `broken_slab` | 150 × 85 × 18 | Old-weathered broken slab, experimental |

The **existing P0 inventory specifies only TWO stone-step variants**, out of 40 total models in `docs/art/ENVIRONMENT_ASSETS.md`. A003 is an **experimental alternative**, not a third approved P0 slot. Do not amend that 40-count without a separate asset-plan review.

### First Windows / Blender 5.0 local run

From the repository root, run:

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\run_step_pilot.ps1 -Count 1 -Seed 42 -RunTests
```

This creates a new uniquely named folder under `art/workspace/step_pilot_...`, and prints a `review.html` path. A001 is the default first test. **Do not run `-Count 3` until the first step is reviewed.** A later `-Count 3` runs A001/A002/A003 in order.

The worker calls `blender/generate_stone_step.py` to build a **closed stone step**: horizontal top cap, worn perimeter bevel, irregular eroded sides and stable base. It exports OBJ/MTL and a generation JSON report, then invokes the existing `process_static_asset.py` with `--stone-step-pbr` (shared 6-map rock PBR with **reduced moss**). It exports FBX, BLEND, preview PNG, six texture PNGs, QA JSON, log files and a single offline review page.

The Windows runner checks generated file presence, the horizontal top normal, nonmanifold edge count, UV layer, collision proxy, and per-axis dimensions within 7% of the requested target. **These are preflight checks, not a game-physics or art acceptance test.** The flat top is preserved by geometry; no stairs are automatically assembled and no UE5 collision/navmesh traversal has been demonstrated.

File entry points:

- `config/stone_step_profiles.json` — three functional dimensions and stone-weathering settings.
- `blender/generate_stone_step.py` — prototype geometry and top-surface checks.
- `run_step_pilot.ps1` — Windows one-command production trial and offline review.
- `tests/test_stone_step_profiles.py` — Blender-independent profile and contract tests.

**Current verification boundary:** source added and file integration verified in GitHub; the new step generator and PowerShell runner have not been executed on the user's Windows Blender 5.0 installation yet. Start with one A001 screenshot and its QA report. UE5 import, collision response and player traversal remain pending.

### Blender 5.0.0 native crash in three-step batch: compatibility fix (2026-11-09)

First 3-step run: Python registry tests passed; A002 `block_step` succeeded; A001 and A003 crashed natively in Blender 5.0.0 with `EXCEPTION_ACCESS_VIOLATION` near the deprecated `mat.use_nodes = True` statement (exit code 11). The Blender 5.0 API deprecates material.use_nodes; new material node trees exist automatically, and assigning the flag has no effect. We removed these deprecated writes across the asset pipeline and eliminated the generator's unnecessary placeholder material. **This is a targeted compatibility mitigation, not proven root-cause analysis of the native crash.**

To rerun *only* failed types while keeping the same IDs and seeds (A001 seed 42, A003 seed 44):

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\run_step_pilot.ps1 -Count 3 -Seed 42 -OnlyTypes flat_step,broken_slab -RunTests
```

The new batch output folder contains only the attempted items. **Do not rerun or overwrite previously successful A002**; it remains in its earlier `step_pilot_20261109_232250_fdcb3d` folder. The review page for the retry contains only A001/A003. Keep both review pages or screenshots together for final three-type visual review.

If the rerun still crashes, collect `generation.log` and the Blender native `blender.crash.txt` referred to in the terminal, then verify with a patched Blender release. Blender 5.0.1 is the final 5.0 maintenance release according to Blender's official release page; the user is currently running 5.0.0. **The patch has not yet passed a local Blender retest.**

### Diagnose step failure without launching Blender (2026-11-09)

A second targeted run of A001/A003 on Blender **5.0.0** still failed (0/2), even after the deprecated material setting was removed. A001 clearly showed a native `EXCEPTION_ACCESS_VIOLATION`; the terminal log **does not establish the cause for A003**. Do not guess whether it was another crash or a QA gate.

Inspect the **existing run directory** first (no new Blender jobs):

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\diagnose_step_failure.ps1 -RunDir "D:\AI\physics_cultivation\art\workspace\step_pilot_20261109_233945_efe578"
```

The diagnostic prints asset-level `run_summary.json.error`, presence of raw geometry and processed reports, plus the tails of `generation.log` and `processing.log`. A matching `diagnostic_summary.txt` is written next to the old run's summary, **not committed to GitHub**. Share its text to isolate the root cause before rerunning anything.

Future step runs now create separate, immediately flushed `generation.stage.log` and `processing.stage.log` files, and on a failure save the most recent stage to `run_summary.json`. If Blender writes a fresh `blender.crash.txt` under the Windows Temp folder, the runner tries to copy it into the failed asset's output folder before running another asset (avoids later reports overwriting earlier ones).

For ongoing use, prefer a patched Blender over the initial 5.0.0 build. Blender **5.0.1** is the later maintenance release, and Blender **5.2 LTS** is another officially maintained line as of Nov 2026. Retest on the chosen release; no particular version is proven to solve this project-specific crash. Preserve the old A002 result for separate art review.

### Local Blender upgraded to 5.2.3 — verify with one stone step (2026-11-09)

The user reported upgrading their Windows installation from Blender 5.0.0 to **5.2.3** following repeated native step-generation crashes. Both `run_step_pilot.ps1` and `run_rock_pilot.ps1` now prefer the standard `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe` location ahead of any stale `blender.exe` on PATH. Explicit `-BlenderPath` or `BLENDER_EXE` still takes precedence. The console now prints the selected executable path and Blender's reported version.

Start with **only A001** on the new version; do not rerun the entire batch until the native crash is gone:

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\run_step_pilot.ps1 -Count 1 -Seed 42 -OnlyTypes flat_step -RunTests
```

The first two console lines must show the **actual 5.2 executable** and `Blender 5.2.3`. If they do not, pass the installed executable explicitly, e.g. `-BlenderPath 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'`, or use the user's actual path. Output folders remain unique; the earlier successful A002 is preserved.

**Validation boundary:** the above 5.2.3 test has **not yet run**. Updating Blender is not proof the 5.0.0 crash is fixed. If it fails, inspect `generation.stage.log`, `processing.stage.log`, and any copied `blender.crash.txt`, or run `diagnose_step_failure.ps1 -RunDir '<new batch directory>'` without launching Blender.

### Nonstandard Blender installation path confirmed (2026-11-09)

The user clarified their new Blender 5.2 install is at `D:\Blender Foundation\Blender 5.2`; earlier scripts selected `D:\Blender Foundation\Blender 5.0\blender.exe` through PATH, so that successful A001 run was performed using **5.0.0**, not 5.2.3. Both Windows pilot runners now prefer `D:\Blender Foundation\Blender 5.2\blender.exe` ahead of the default C drive installation and legacy PATH. Explicit `-BlenderPath` or `BLENDER_EXE` still has higher priority. The selected executable and `--version` are printed before asset creation. Actual executable existence/version must be confirmed by the user on their PC; GitHub code alone cannot verify their installation.

### Blender 5.2.3 A003 dimensions: geometry sizing fix (2026-11-09)

The user explicitly ran `D:\Blender Foundation\Blender 5.2\blender.exe` and confirmed **Blender 5.2.3 LTS**. In the first A003 `broken_slab` test, processing reached `QA_REPORT_WRITTEN` with no native crash, but the runner failed the final Y-axis dimension check (greater than 7% drift). This is a **quality-gate failure**, not a crash or final asset approval.

Cause visible in code: the stone-step generator warps its outer edges but does not force the finished mesh bounds to match the configured size. The generic processor was deliberately called without target-dimension scaling. `generate_stone_step.py` now fits all three final mesh axes to the profile's requested dimensions **after edge wear**, preserving a flat top and stable zero-height bottom. The original mesh dimensions and per-axis fitting coefficients are saved in `raw/<asset>.generation.json` under `metrics.dimension_fit`. The Windows runner checks generator dimensions within 0.1 cm and retains the existing **7% processed-output dimension gate**, now including expected and actual values when it fails. Rock morphology and rock pipeline scaling remain unchanged.

Retest **A003 only** (keep A001/A002):

```powershell
cd D:\AI\physics_cultivation
git pull --ff-only
.\tools\art_pipeline\run_step_pilot.ps1 -Count 3 -Seed 42 -OnlyTypes broken_slab -RunTests -BlenderPath "D:\Blender Foundation\Blender 5.2\blender.exe"
```

This patch has **not** yet been validated on the local Blender executable. Review new source dimensions in the generator JSON, final dimensions in QA JSON, the PNG preview, and later FBX/UE5 imports. Do not lower QA thresholds to make the test pass.


## Third asset class: wooden market crates — ordinary A001 pilot (2026-11-10)

The P0 plan still contains **two wooden-crate models out of 40**. Only
`ENV_CRATE_WOOD_A001` (ordinary market cargo crate, **92 x 68 x 72 cm**)
is enabled for the first local visual checkpoint. The provisional A002 reinforced
crate profile is reserved but intentionally **not generated yet**.

Entry points:

- `config/wood_crate_profiles.json` — dimensions, real board/post thickness,
  row counts, lid/bottom subdivisions, visible seams and small edge bevels.
- `blender/generate_wood_crate.py` — independent closed timber solids, hand-aligned
  longitudinal UVs, seeded 2x2 grain variation atlas, geometry/OBJ report.
- `blender/wood_pbr.py` — muted grey-brown **wood-specific** PBR; three portable
  512-pixel PNGs: `BaseColor`, `Roughness`, `Normal_OpenGL`. Uses the existing
  stone module's generic Blender image/shader helpers, **not** its stone textures.
- `blender/process_static_asset.py --wood-crate-pbr` — existing OBJ processing,
  Eevee studio preview, coarse UCX box, FBX/BLEND, QA report and phase markers.
- `run_crate_pilot.ps1` — local one-asset runner, error/stage/crash logs,
  dimensions and file gates, `run_summary.json`, self-contained `review.html`.
- `tests/test_wood_crate_profiles.py` — standard-library source/config/UV
  orientation contracts that run without Blender.

From **Windows PowerShell** after syncing `main`:

```powershell
.\tools\art_pipeline\run_crate_pilot.ps1 -Seed 42 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

The runner writes uniquely named
`art/workspace/crate_pilot_<timestamp>_<suffix>/review.html` and a per-asset
`processed/previews/ENV_CRATE_WOOD_A001.png`, `reports/*.json`, three
`textures/T_*.png`, FBX, BLEND, logs, and `run_summary.json` to the
**gitignored** local workspace. Share one full `review.html` screenshot to
inspect plank direction, joints, board gap visibility, age, dimensions and
tonal compatibility with the stone assets. Keep the reports if the local
quality gate fails.

**Acceptance boundary:** Code has been added to GitHub but this ordinary
crate has **not** been run on the user's local Blender 5.2.3 installation,
no screenshot/technical report has been supplied, and neither wooden
crate is HUMAN_APPROVED, UE_IMPORTED or IN_GAME_VERIFIED. UV atlas
overlaps are intentional for a material and require *separate* lightmap UVs
later. The box collision is provisional; normal-map green direction and
FBX material channels still need a real UE5 import test. Do not run
A002 or resume NPC training as part of this pilot.


### A001 first local run failed a post-processing QA gate (2026-11-10)

The first real Windows Blender 5.2.3 local run reached `QA_REPORT_WRITTEN`
and the contract tests passed, but the runner marked **FAILED** with a
combined topology/collision/UV/material gate error. This is **not** a
successful A001 pilot yet. The user has not supplied the corresponding QA
JSON values, so the culprit is not established.

To inspect the saved batch **without launching Blender** or altering existing
files, sync main and call:

```powershell
.\tools\art_pipeline\diagnose_crate_failure.ps1 -RunDir 'D:\AI\physics_cultivation\art\workspace\crate_pilot_20261110_132306_c3fbb3'
```

This prints per-gate values and saves `diagnostic_summary.txt` in the batch
folder. The runner now also names the exact failed field in future batches,
without reducing validation thresholds. Use the diagnosis to target a source
fix before spending another Blender run.


### Wood-crate topology follow-up: reprocess the first OBJ without regenerating timber (2026-11-10)

The user's saved diagnostic confirms: generator mesh non-manifold edges **0**,
processed mesh **12**; all three dimensions, UV, material and box collision
checks passed, and PNG/FBX/BLEND/three wood PBR files were nonempty.

Probable culprit: generic `clean_mesh` welded all co-located vertices,
including **distinct touching timber shells**. For `--wood-crate-pbr` only,
the processor now leaves those independent shells unwelded, still recalculates
face normals, still requires zero non-manifold edges, and records before/after
mesh counts in `metrics.mesh_cleanup`. Rock/step cleanup remains unchanged.
This fix is **not yet Blender-verified**.

The existing source OBJ can be reused with one processor invocation:

```powershell
.\tools\art_pipeline\run_crate_pilot.ps1 -Seed 42 -RunTests -ReuseRawRunDir 'D:\AI\physics_cultivation\art\workspace\crate_pilot_20261110_132306_c3fbb3' -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

`-ReuseRawRunDir` checks the original asset/seed/topology/UV/dimensions,
copies the OBJ and generation JSON into **a new output directory**, verifies
the copied OBJ SHA256, skips generator Blender completely and runs only the
shared processor with the standard PBR, preview/FBX/BLEND/report gates.
The old run folder is never overwritten. Successful `READY_FOR_REVIEW`
is still just a technical preflight, not art or UE5 approval. If the new
processed edge count remains nonzero, inspect `metrics.mesh_cleanup` for
the pre-cleanup count before modifying OBJ import handling.


### A001 wood texture v2 review loop (2026-11-10)

The first approved-for-technical-review A001 preview shows a readable
box silhouette, but the first wood texture reads as dense regular ripples:
grain competes with actual plank seams and the brown is too new/pale for
the project's rustic semi-realistic style. The geometry is retained:
**no regeneration** of the 25 original timber pieces.

The `wood_pbr.py` atlas now uses subtler longitudinal grain warp,
reduced fine waves and normal relief, a muted darker wood brown, minor
four-tile variation, and a crate-only normal-map strength of 0.55.
Report provenance is `procedural_wood_uv_atlas_v2` with
`visual_preset: matte_aged_wood_review_v2` and the batch QA verifies it.

The user can run one follow-up process-only batch:

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_crate_pilot.ps1 -Seed 42 -RunTests -ReuseRawRunDir 'D:\AI\physics_cultivation\art\workspace\crate_pilot_20261110_133959_a08f43' -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

Recheck the new `review.html` visually; do not equate the code change or
previous technical QA pass with v2 successful execution or final art/UE approval.


### P0 second wood crate A002: reinforced market storage box (2026-11-10)

The second **distinct** P0 wood model `ENV_CRATE_WOOD_A002` is enabled for
its first visual/technical pilot after the user's A001 wood-v2 screenshot
passed *visual prototype* review. A001 remains an ordinary 92×68×72 cm
crate, whose material and geometry are now frozen for this prototype phase.

A002 is 110×76×83 cm with **39 separate closed wooden shells**: four thick
corner posts, 20 wall planks (five rows), four lid planks, three bottom
planks, four crossed front/back X braces, two side diagonal braces, and
two top cross cleats. Bracing is recessed into the same original post
bounds by setting the walls back 2 cm and the lid down 2.4 cm. All wood
continues to use the v2 grain/PBR atlas; there are **no metal shaders**
or extra paid resources in this prototype. The basic box collider and
UE material/lightmap cautions remain.

Run only A002 for the first Windows Blender 5.2.3 check:

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_crate_pilot.ps1 -CrateType reinforced -Seed 42 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

The default `-CrateType ordinary` preserves the A001 invocation.
The runner validates the selected asset ID and variant, the generator's
independent reinforcement part count (A002=8, A001=0), total timber
parts (A002=39, A001=25), topology, collision, dimensions, the wood v2
PBR and all required previews/exports/textures. Output is again in a
new, gitignored `art/workspace/crate_pilot_*/review.html` directory,
with its own per-phase logs and QA reports. If using `-ReuseRawRunDir`,
the source variant and seed must match, preventing A001/A002 mixing.

**Verification boundary (updated after the user's screenshot):** A002's
visual prototype has passed screenshot review. No matching terminal output or
QA JSON was supplied, so automated Blender QA is not independently confirmed;
UE5 import/gameplay approval is still pending. Do not resume NPC experiments.



### P0 market display shelf A001 (2026-11-10)

The P0 list already includes one wooden goods shelf. The first prototype is
ENV_SHELF_MARKET_A001, a 120×45×165 cm three-tier open-front display rack.
Its 33 closed timber shells comprise four uprights, twelve shelf support
rails, nine deck boards, four top-frame rails, two rear X braces and two
side diagonal braces. The front remains open for merchandise and access.
The generator reuses the crate timber bevel/longitudinal-UV helpers rather
than introducing a second wood construction system.

The shared processor accepts --wood-pbr as a generic alias while retaining
--wood-crate-pbr for existing crate scripts. --wood-surface-preset
wood_prop tags the same portable v2 matte wood atlas for non-crate props;
the default remains wood_crate, so A001/A002 crate processing is unchanged.
Each shelf run creates an isolated shelf_pilot_* directory with raw OBJ,
generation and processing logs/checkpoints, a strict JSON QA report, two
orthographic 512 previews (front and rear), FBX, BLEND, three standalone
wood maps and an offline review.html.

Run one local Blender 5.2.3 pilot:

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_shelf_pilot.ps1 -Seed 42 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

A successful runner result means automated gates passed and the model is
ready for human screenshot review; it is not HUMAN_APPROVED, UE-imported,
or gameplay-verified. The runner only reads a matching local registry row
when present and does not mutate the registry. The shelf has not yet been
executed on the user's machine; submit its new review screenshot before
starting the next market prop.



### Recover a passed shelf batch when Windows PowerShell 5.1 fails while formatting review HTML

The first local `ENV_SHELF_MARKET_A001` Blender 5.2.3 run
(`shelf_pilot_20261110_203118_e13b6d`) **passed all automated QA
gates**, but Windows PowerShell 5.1 mis-decoded a Chinese closing
punctuation mark placed after `$dimensionText` inside an expandable
HTML here-string and raised `VariableIsUndefined` after the summary
had been saved.

The pilot runner is now **ASCII-only** (Chinese HTML displayed using
browser numeric entities), and variables that meet punctuation are
explicitly delimited with `$($dimensionText)`. This avoids Windows
PowerShell 5.1's ANSI fallback for unmarked UTF-8 script files.

Repair the **existing** batch; do not rerun Blender:

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\repair_shelf_review.ps1 -RunDir 'D:\AI\physics_cultivation\art\workspace\shelf_pilot_20261110_203118_e13b6d'
```

The recovery script validates the existing run summary and all required
QA evidence and exported artifacts, then writes **only the missing**
`review.html`. It will refuse a failed/incomplete run or existing page;
it never launches Blender or modifies the registry, 3D assets, textures
or original QA JSON. Submit a screenshot of the recovered front/back
review for visual prototype evaluation (not formal or UE approval).

### P0 wooden market stall A001 (after accepted shelf preview, 2026-11-10)

The first of two already-budgeted stalls is ENV_STALL_MARKET_A001,
a rustic 230 x 140 x 230 cm serving counter with a 96 cm countertop,
lower storage deck, front fascia, four posts and a slightly pitched
all-wood canopy (18 cm front-to-rear drop). A002's cloth-awning profile
is intentionally reserved and disabled; there is no new P0 budget.

Generator: blender/generate_wood_stall.py; config:
config/wood_stall_profiles.json. 37 independent bevelled timber solids
(4 posts + 8 deck support rails + 6 counter boards + 4 lower boards +
1 fascia + 2 canopy cross headers + 2 pitched side rafters + 10 canopy
planks). Grain U follows each piece's longitudinal axis using the
existing add_timber UV helper. Sloped canopy upper bounds and original
footprint are checked without resizing to an incorrect aspect ratio.

The runner run_stall_pilot.ps1 repeats the proven generator -> OBJ ->
generic processor (--wood-pbr --wood-surface-preset wood_prop) ->
strict QA -> FBX/BLEND/textures/preview workflow. It requires zero
non-manifold edges after cleanup, UV, box collider, dimensions,
37-piece provenance, the v2 wood material and all files. It produces
front and rear 512 px previews and an offline review.html. The script
is fully ASCII to avoid the previous PowerShell 5.1 here-string
encoding failure; Unicode Chinese labels use HTML numeric entities.
The local JSONL asset registry is read-only for this pilot.

One-command first run on the user's Blender 5.2.3:
```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_stall_pilot.ps1 -Seed 42 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```
Code/math checked, but **no real stall Blender QA or screenshot yet**.
Submit the new review.html screenshot before starting A002 or signage.
Shelf A001 already passed both automated QA and front/rear visual
prototype inspection; neither it nor prior crates are formally UE5-approved.

### A001 stall v2 visual correction (2026-11-10)

The user's first two-view A001 screenshot was useful, but the prototype
read too much like an ordinary two-tier shelf with a roof: the front
counter fascia was almost entirely concealed behind the front support
rail, and the roof did not visibly overhang the frame. These are
**visual prototype corrections**, not a wholesale new stall design.

Only A001's profile, generator, runner and tests changed. The wood PBR v2,
FBX/BLEND processor, previously reviewed shelf/crates/stone assets and
NPC training remain unchanged. The 230 x 140 x 230 cm outer bounds and
96 cm transaction counter are retained. The v2 timber frame is inset
9 cm in X and Y, producing a real 9 cm eave on each side; the 24 cm
counter front apron is moved ahead of its support rail. Two unobtrusive
roof-edge timbers are added (front 14 cm valance, rear 6 cm drip board),
raising the part count from 37 to **39 independent closed timbers**.
The sloped roof geometry compensates for roof thickness/rotation and
keeps exact target outer bounds; front/rear post heights track its
underside. The strict QA now checks the new parts and provenance.

Re-run A001 only (the geometry itself changed, so old v1 OBJ cannot be
reused):

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_stall_pilot.ps1 -Seed 42 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

This v2 is **not yet verified by the user's Blender** and is neither
visually approved nor UE5 approved. Submit the new review.html front
and rear screenshots. Do not start reserved A002 before that review.


### A001 stall v2 screenshot review accepted (2026-11-10)

The user's follow-up front/rear renders
`ENV_STALL_MARKET_A001(2).png` and
`ENV_STALL_MARKET_A001_Back(2).png` show the revised 9 cm roof eave
and the deeper, visible merchant-facing apron. The stall now reads
as a rustic serving counter rather than a two-tier shelf with a roof.
**Visual prototype: passed.** Freeze geometry and wood PBR v2 for
the prototype phase.

Only screenshots were provided in this step, not the corresponding
Windows `run_summary.json`, QA JSON or full terminal transcript.
Do not infer a fresh automated QA success from those images or mark
`HUMAN_APPROVED`, `UE_IMPORTED` or `IN_GAME_VERIFIED`.
Reserved P0 stall A002 remains disabled and has not been generated.


## P0 one-shot remaining-assets batch (31 / 40) — 2026-11-10

The owner requested **one coding pass followed by a single consolidated
review**, instead of repeated Blender runs and individual screenshots.
Nine earlier P0 prototypes already have visual review evidence and are
**not regenerated**. The remaining 31 assets across 16 categories are
driven by `config/p0_remaining_assets.json` using
`blender/generate_p0_remaining.py` (watertight closed timber, stone,
vegetation and other primitive meshes) and
`blender/p0_multi_pbr.py` (separate color/roughness/OpenGL normal maps
for each explicit OBJ/MTL surface tag). This is a prototype system; the
wood map generator stays compatible with the reviewed v2 wood algorithm.

The shared processor accepts **opt-in `--p0-multi-pbr`** for this batch.
Historic rock/step/wood PBR paths, generators and prior art-review
states are not changed. A P0 generator/processor failure is isolated to
one attempt folder and does not abort the rest of the batch.

**Run once on Windows with Blender 5.2.3:**

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_p0_remaining_batch.ps1 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

Results are written to the ignored
`art/workspace/p0_remaining_batch_v1/`: `run_summary.json`,
`review.html` (front/back grouped cards), and
**`p0_remaining_review_bundle.zip`** (one file for ChatGPT upload,
containing review previews, JSON QA and material maps but excluding
larger FBX/BLEND). Raw OBJ/MTL, FBX/BLEND, logs and images remain
under per-asset `assets/<asset_id>/attempt_NNN/`. The launcher opens
the local HTML page automatically. On rerun, existing assets are
reused **only when the pipeline SHA256 fingerprint matches and real
saved QA/evidence still passes**; new failed/stale runs get a new
attempt folder without overwriting prior evidence.

The full standard-library art pipeline test suite is run once up front
when `-RunTests` is set. If any asset fails, the grouped review still
lists the failure and links to logs; the process exits nonzero
rather than claiming 31/31 success.

Read [P0 batch review plan](../../docs/art/P0_BATCH_REVIEW.md) for
the 31-asset roster, limits, and one-file submission workflow.
This is code only until the user's local Blender has actually run;
no final visual approval, lightmap UV2, tailored bridge collision,
cloth simulation, wind animation, LOD or UE5 import is implied.


### First 31-asset bundle inspected; review-aware V2 correction (2026-11-10)

The user's first consolidated `p0_remaining_review_bundle.zip` contained
31/31 READY_FOR_REVIEW results, 0 failed, 62 front/back images and one
generator + processor QA JSON per item. All 31 processed reports had
zero non-manifold edges, one UV layer and preserved material slots;
`quality_status=REVIEW_REQUIRED` remains accurate.

Full per-asset visual findings are in
[the P0 batch visual report](../../docs/art/P0_BATCH_VISUAL_REVIEW_2026-11-10.md):
**12 retained** as visually useful prototypes and **19 needing one
consolidated geometry revision**. New code addresses V2 foliage shape,
organic stone forms, gable ridge pitch, a truly open cave arch, tapered
road transition, cloth awning and neutral market sign. Closed leaf and
cloth primitive faces are tested in Blender-free topology checks, and
semantic QA rejects old inverted roofs, closed cave portals, rigid awning
slats and insufficient plant leaf structures.

The 12 retained V1 assets are allowed to reuse their old results only
when the first ZIP's SHA256 pipeline fingerprint, the unchanged five
supporting Git blobs and existing on-disk QA evidence all match.
The changed 19 variants must run Blender again. Both groups will be
combined automatically in the same `review.html` and regenerated
`p0_remaining_review_bundle.zip` on the original command.
**V2 has not yet run on the user's Windows Blender**, and is not final
visual or UE5/gameplay approval.


### Second grouped P0 review: retain 26, regenerate only five natural assets (2026-11-10)

The second user-provided `p0_remaining_review_bundle(1).zip`
contained **31/31 READY_FOR_REVIEW** assets, **0 failures**,
12 previous V1 attempts and 19 V2 rebuilt models. All 31 saved
processed QA JSONs report zero non-manifold edges, one UV layer,
generated collision proxies and `quality_status=REVIEW_REQUIRED`.
After front/back visual inspection, **26 models are acceptable
prototype shapes**; the remaining five are two pines, the bamboo
cluster, and two spirit herbs. The full review is at
[the V2 visual audit](../../docs/art/P0_BATCH_VISUAL_REVIEW_V2_2026-11-10.md).

Only three generator functions changed for V3:
`tree` uses asymmetrical wider side branches and cloud needle pads;
`bamboo` uses denser jointed culms and leaf clusters;
`herb` uses a broad ground rosette vs arching fern pinnae without
a large floating soil disc. The manifest now explicitly records
**12 V1 retained + 14 V2 retained + 5 V3 targeted**.
The batch runner pins both previous pipeline fingerprints and the
five stable processor/PBR helper Git blobs; saved QA is re-validated
before any reuse. The five changed models must run Blender again,
and only they need another visual inspection.

Re-run the existing single Windows command; do not regenerate old
wood/stone/NPC visuals:

```powershell
Set-Location 'D:\AI\physics_cultivation'; git pull --ff-only; if ($LASTEXITCODE -ne 0) { throw 'git pull failed' }; .\tools\art_pipeline\run_p0_remaining_batch.ps1 -RunTests -BlenderPath 'D:\Blender Foundation\Blender 5.2\blender.exe'
```

Upload the one renewed `p0_remaining_review_bundle.zip` for
a targeted five-asset V3 review. V3 Blender/QA results are **pending**;
no automatic registry or UE5 approval is implied.


### Consolidated V3 review completed; freeze P0 geometry prototypes

Third user-provided archive `p0_remaining_review_bundle(2).zip`
confirmed **31/31 READY_FOR_REVIEW, 0 failed**. Exactly twelve
V1, fourteen V2 and five V3 attempts are represented; all 31
processing QA reports retain zero non-manifold edges, valid UV,
surface-tagged prototype PBR channels, collision proxies and two
rendered views. Last five assets (two pine trees, one bamboo cluster,
two spirit herbs) now meet the current **visual prototype** threshold,
though they remain deliberately stylized and should not be treated
as final near-field vegetation.

**Visual prototype coverage is 31/31 new + 9 older = 40 P0 items.**
Full evidence: [third grouped review report](../../docs/art/P0_BATCH_VISUAL_REVIEW_V3_2026-11-10.md).

Stop additional Blender-shape iteration for these prototypes.
No new local execution is required solely for visual review.
The output ZIP cannot prove native FBX/BLEND import into UE5,
lightmap UV2, LODs, proper foliage materials/wind,
or bridge/cave traversable collisions. The QA JSONs remain
`REVIEW_REQUIRED`, and there are **no registry transitions**
to HUMAN_APPROVED, UE_IMPORTED or IN_GAME_VERIFIED.
Focus subsequent work on engine-side import and level assembly.

### PowerShell 5.1 unittest stderr fix (2026-11-11)

The Hero Shot runner no longer invokes `python -m unittest` as a native
PowerShell pipeline command. Windows PowerShell 5.1 can treat unittest's
normal verbose stderr output as a terminating `NativeCommandError` when
`$ErrorActionPreference = "Stop"`, even if the tests pass.
The runner now uses `Start-Process` with separate
`contracts.stdout.log` / `contracts.stderr.log` files and checks the
process `ExitCode`. A static regression contract protects this behavior.
No user-side source editing is required; pull the latest `main` and rerun
the same one-command Hero Shot invocation.

### Blender stderr capture and clean-run log allowlist (2026-11-11)

The Hero Shot runner now starts Blender with `Start-Process`, redirects
stdout and stderr to `blender.stdout.log` and `blender.stderr.log`,
merges them into `blender.log`, and checks the real child-process
`ExitCode`. This prevents Windows PowerShell 5.1 from interrupting on a
normal native stderr traceback before the full Python exception is shown.
The scene builder explicitly permits all six launcher-owned log files in a
fresh run folder; they are not treated as previous art outputs.
A regression contract protects the capture paths and output-folder guard.

### Semi-realistic Chinese-fantasy Hero Shot style pass (2026-11-11)

The existing Hero Shot A001 builder now has a first art-directed style pass:
per-surface roughness/bump profiles, broad/medium/fine PBR variation,
tapered 3D pine-needle sprays, faceted layered cliff silhouettes,
irregular settled paving stones, recessed window shadows and warm directional
daylight. The PowerShell runner streams new Blender log lines and prints a
15-second CPU/RAM heartbeat while Blender runs.

This is a source-level iteration only. Run the existing one-command Hero Shot
pilot and review the actual 01/02 renders before approving or extending the
method to the rest of the P0 assets.

The shop facade now builds separate plaster infill panels around actual
door/window openings, with the dark recess placed behind the timber lattice.
Candidate export prints per-ID progress. These changes remain unrendered on
the user's Blender host until the next pilot run.
