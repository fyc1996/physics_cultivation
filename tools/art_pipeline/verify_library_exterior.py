"""Round-trip the delivered GLB, then render consistent views from the saved source."""
import bpy
from pathlib import Path
from mathutils import Vector
import json

ROOT=Path(__file__).resolve().parents[2]
ASSET='scripture_library_exterior_v1'
review=ROOT/'art/validation/library_exterior_v1'
exports=ROOT/'blender/exports'/ASSET
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(exports/(ASSET+'.glb')))
meshes=[obj for obj in bpy.context.scene.objects if obj.type=='MESH']
assert meshes,'GLB import contains no meshes'
points=[obj.matrix_world @ Vector(co) for obj in meshes for co in obj.bound_box]
minimum=[min(p[i] for p in points) for i in range(3)]
maximum=[max(p[i] for p in points) for i in range(3)]
report={'glb_import':'PASSED','mesh_count':len(meshes),
        'dimensions_m':[maximum[i]-minimum[i] for i in range(3)],
        'vertices':sum(len(obj.data.vertices) for obj in meshes),
        'triangles':sum(len(obj.data.polygons) for obj in meshes),
        'all_meshes_have_uv':all(len(obj.data.uv_layers)>0 for obj in meshes),
        'all_meshes_have_materials':all(len(obj.data.materials)>0 for obj in meshes),
        'files':{p.name:p.stat().st_size for p in exports.glob('*') if p.is_file()}}
assert report['all_meshes_have_uv'] and report['all_meshes_have_materials']
assert all(10<d<20 for d in report['dimensions_m']),report
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(exports/(ASSET+'.fbx')))
fbx_meshes=[obj for obj in bpy.context.scene.objects if obj.type=='MESH']
assert fbx_meshes,'FBX import contains no meshes'
fbx_points=[obj.matrix_world @ Vector(co) for obj in fbx_meshes for co in obj.bound_box]
fbx_dimensions=[max(p[i] for p in fbx_points)-min(p[i] for p in fbx_points) for i in range(3)]
assert all(abs(a-b)<.03 for a,b in zip(report['dimensions_m'],fbx_dimensions)),fbx_dimensions
report['fbx_import']='PASSED'
report['fbx_dimensions_m']=fbx_dimensions
(review/'export_check.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print('GLB_ROUND_TRIP_PASSED',report,flush=True)
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'blender/assets/architecture'/ASSET/(ASSET+'.blend')))
scene=bpy.context.scene
camera=scene.camera
preview=ROOT/'blender/previews'/ASSET
for name,location,target,scale in [
    ('front',(0,-40,8.3),(0,0,8.3),22),
    ('side',(40,0,8.3),(0,0,8.3),22),
    ('rear_three_quarter',(-24,32,20),(0,0,7.7),24),
    ('eave_detail',(14,-20,10),(1,-4.8,4.5),9),
]:
    camera.location=location
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.type='ORTHO'
    camera.data.ortho_scale=scale
    scene.render.filepath=str(preview/(name+'.png'))
    bpy.ops.render.render(write_still=True)
print('VERIFIED_AND_RENDERED',flush=True)
