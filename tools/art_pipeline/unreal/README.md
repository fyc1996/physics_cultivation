# Unreal Engine Integration Boundary

The repository's UE interaction design explicitly records that a UE project has not yet been created. Therefore v1 does not include an unverified Unreal Python importer or claim an in-engine test.

When the .uproject is created and the engine version is pinned, implement an Editor-side importer using Unreal's Asset Import Task / Asset Tools APIs. It should:

1. Read approved manifest records only (HUMAN_APPROVED or a later explicitly approved state).
2. Import the FBX and textures into /Game/Art/<category>/<asset-id>.
3. Configure static-mesh import options, material/texture import policy, collision import and lightmap settings for the pinned engine version.
4. Save assets and write the Unreal object paths back to a separate integration report (do not silently rewrite source provenance).
5. Run an editor validation pass for scale, collision, material slots, Nanite eligibility and LOD policy.

Do not infer engine defaults across versions. The first integration test must import a calibration cube whose intended size is exactly 100 cm, plus one static-mesh asset with a collision proxy. Compare its in-editor bounds and collision before enabling batch imports.

## Required inputs

- A real .uproject and pinned UE version.
- Editor Scripting Utilities and Python Editor Script Plugin enabled, if using the Python route.
- An approved FBX, its textures, and the matching registry record.
- A declared mapping from asset categories to Unreal content folders and master materials.

Until these prerequisites exist, Blender FBX export is the end of the implemented pipeline; Unreal integration remains a documented interface.
