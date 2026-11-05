# AI Art Pipeline — Foundation

A dependency-free task registry plus a Blender background processor for static game assets. The game itself remains fully offline; AI services are optional authoring-time providers only.

## Current scope

- cli.py: append-only JSONL asset registry and guarded workflow transitions.
- blender/process_static_asset.py: imports GLB/GLTF, FBX or OBJ; joins static meshes; normalizes scale when requested; sets a bottom-center origin; recalculates normals; creates UVs only when absent; creates an optional box collision proxy; renders a preview; exports FBX and saves a BLEND source plus a JSON report.
- providers/README.md: provider adapter contract; no vendor is selected or called yet.
- unreal/README.md: UE import boundary; no .uproject currently exists in the repository, so engine-side import is not claimed as implemented.
- tests/: standard-library unit tests for the registry.

## Requirements

- Registry CLI: Python 3.10+; standard library only.
- Blender processor: run inside Blender's bundled Python, with the glTF/FBX/OBJ importers available. It has not yet been validated against a specific Blender release in this repository.
- UE integration: requires a real Unreal project and the Editor Scripting/Python plugins; see unreal/README.md.

## Registry quick start

From the repository root:

    python tools/art_pipeline/cli.py init
    python tools/art_pipeline/cli.py create \
      --asset-id ENV_ROCK_LARGE_A001 \
      --name "山谷大型岩石 A" \
      --category environment \
      --asset-type rock \
      --dimensions-cm 240 180 210 \
      --reference art/references/master/overall_style.png
    python tools/art_pipeline/cli.py list
    python tools/art_pipeline/cli.py show ENV_ROCK_LARGE_A001
    python tools/art_pipeline/cli.py transition ENV_ROCK_LARGE_A001 CONCEPT_READY --note "概念图已生成"

Use --registry <path> before the subcommand to work with a separate test registry. The JSONL file stores complete snapshots; the last record for each asset ID is authoritative. Every transition is checked against the state machine.

## Blender processing quick start

    blender --background --python tools/art_pipeline/blender/process_static_asset.py -- \
      --input art/generated/raw_3d/rock.glb \
      --asset-id ENV_ROCK_LARGE_A001 \
      --output-dir art/export/ENV_ROCK_LARGE_A001 \
      --target-dimensions-cm 240 180 210

The processor assumes source coordinates are metres and defaults to a 100x FBX export scale so Unreal receives centimetres. If target dimensions are supplied, it preserves proportions and fits the longest axis to the longest requested dimension. Verify this convention with a 100 cm calibration cube in the actual UE project before batch export.

Outputs are written beneath the chosen output directory: .blend, .fbx, previews/*.png, and reports/*.json. The processor intentionally does not generate LODs, bake textures, or claim that a coarse box collision is production-ready.

## Tests

    python -m unittest discover -s tools/art_pipeline/tests -v

## Safety and source control

- Never commit provider API keys or .env files.
- Keep raw/generated meshes, .blend working files and exports out of ordinary Git history until Git LFS/storage policy is selected.
- Keep prompts, metadata, manifests, reports intended for review, and small approved reference images in version control.
- AI-generated geometry and automated QA are provisional; human art review and in-engine validation remain required.
