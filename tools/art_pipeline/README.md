# AI Art Pipeline — Foundation

Dependency-free asset registry and Blender background processor for static game assets. AI services are optional authoring-time providers; the game remains fully offline.

## Scope
- cli.py: append-only JSONL asset registry and guarded state transitions.
- blender/process_static_asset.py: GLB/GLTF, FBX or OBJ static mesh import; merge, normalize, origin, normals, provisional UV/material, box collision proxy, preview, FBX, BLEND and JSON report.
- providers/README.md: provider contract; no vendor selected.
- unreal/README.md: UE boundary; no .uproject exists, so engine integration is not claimed.
- tests/: standard-library registry tests.

## Requirements
- Registry CLI: Python 3.10+, standard library only.
- Blender processor: run in Blender's bundled Python with relevant import/export operators enabled. Not yet validated against a pinned Blender release.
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

Source coordinates are assumed to be metres; default FBX geometry scale is 100x for Unreal centimetres. Verify with a 100 cm calibration cube in the actual UE project before batch export. UV and box collision are provisional. LOD and texture baking are not included in v1.

## Tests

```bash
python -m unittest discover -s tools/art_pipeline/tests -v
```

## Source control
- Never commit provider API keys or .env files.
- Keep raw meshes, .blend working files and exports out of ordinary Git history until Git LFS/external storage policy is chosen.
- Version prompts, metadata, manifests and small approved references.
- Automated QA does not replace art review or in-engine validation.
