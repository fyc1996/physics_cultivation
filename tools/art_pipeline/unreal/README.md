# Unreal Engine Integration Boundary

The repository's UE interaction design records that a UE project has not yet been created. v1 therefore does not include an unverified Unreal Python importer or claim an in-engine test.

After a real .uproject is created and the engine version is pinned, implement an Editor-side importer using Asset Import Task / Asset Tools APIs. It must read approved manifest records only, import FBX/textures into /Game/Art/<category>/<asset-id>, apply version-specific import options, save assets and emit a separate integration report.

Before batch import, test a calibration cube intended to be exactly 100 cm and one static mesh with a collision proxy. Check bounds, collision, materials and textures in the editor. Required prerequisites: .uproject, pinned UE version, Editor Scripting Utilities and Python Editor Script Plugin if using Python, approved FBX/texture files and category-to-folder/material mapping.

Until those prerequisites exist, Blender FBX export is the implemented pipeline boundary; Unreal integration remains documentation only.
