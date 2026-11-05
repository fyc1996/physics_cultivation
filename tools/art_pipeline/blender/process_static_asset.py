# Blender 静态资产处理器

运行示例：

```bash
blender --background --python tools/art_pipeline/blender/process_static_asset.py -- \
  --input art/generated/raw_3d/rock.glb \
  --asset-id ENV_ROCK_LARGE_A001 \
  --output-dir art/export/ENV_ROCK_LARGE_A001 \
  --target-dimensions-cm 240 180 210
```

脚本支持 GLB/GLTF、FBX、OBJ 静态网格。它会导入并合并网格、应用旋转缩放、按最长轴等比归一化、设置底面中心原点、合并极近顶点、重算法线、在缺少 UV 时生成 Smart UV、在缺少材质时创建中性占位材质、可选生成包围盒碰撞、渲染预览、导出 FBX、保存 BLEND 和 JSON 检查报告。

源坐标按米解释，默认 FBX 几何缩放 100 倍。必须先在目标 UE 工程导入 100 cm 校准立方体验证单位，再批量导出。自动 UV、包围盒碰撞均为初稿；不支持骨骼/动画，不生成 LOD，不烘焙贴图。脚本需在确定的 Blender 版本实机验证。

```python
from __future__ import annotations
import argparse, json, sys, traceback
from datetime import datetime, timezone
from pathlib import Path
import bpy, bmesh
from mathutils import Vector

SUPPORTED = {'.glb', '.gltf', '.fbx', '.obj'}

def args_from_cli():
    raw = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True, type=Path)
    p.add_argument('--asset-id', required=True)
    p.add_argument('--output-dir', required=True, type=Path)
    p.add_argument('--target-dimensions-cm', nargs=3, type=float)
    p.add_argument('--collision', choices=('box', 'none'), default='box')
    p.add_argument('--fbx-scale', type=float, default=100.0)
    p.add_argument('--preview-resolution', type=int, default=768)
    return p.parse_args(raw)

def import_source(path):
    ext = path.suffix.lower()
    if ext in {'.glb', '.gltf'}: bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == '.fbx': bpy.ops.import_scene.fbx(filepath=str(path))
    elif ext == '.obj' and hasattr(bpy.ops.wm, 'obj_import'): bpy.ops.wm.obj_import(filepath=str(path))
    elif ext == '.obj': bpy.ops.import_scene.obj(filepath=str(path))
    else: raise RuntimeError(f'unsupported input: {ext}')

def join_meshes():
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    others = [o.name for o in bpy.context.scene.objects if o.type in {'ARMATURE','CURVE','FONT'}]
    if not meshes: raise RuntimeError('input contains no mesh objects')
    if others: raise RuntimeError(f'static processor cannot accept rigged/non-mesh objects: {others}')
    for obj in meshes:
        bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in meshes: obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1: bpy.ops.object.join()
    obj = bpy.context.object; obj.name = 'SM_ASSET'; obj.data.name = 'SM_ASSET_Mesh'
    return obj

def normalize(obj, target):
    warnings=[]; dims=list(obj.dimensions)
    if min(dims) <= 1e-8: raise RuntimeError(f'zero-sized mesh bounds: {dims}')
    if target:
        if min(target) <= 0: raise RuntimeError('target dimensions must be positive')
        factor=(max(target)/100.0)/max(dims)
        obj.scale=(factor, factor, factor)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        actual=list(obj.dimensions); expected=[v/100.0 for v in target]
        ratios=[actual[i]/expected[i] for i in range(3)]
        if max(ratios)-min(ratios)>0.15: warnings.append('target aspect ratio differs; source proportions preserved')
    return warnings

def set_origin_bottom_center(obj):
    corners=[obj.matrix_world @ Vector(c) for c in obj.bound_box]
    point=Vector(((min(v.x for v in corners)+max(v.x for v in corners))/2,
                  (min(v.y for v in corners)+max(v.y for v in corners))/2, min(v.z for v in corners)))
    cursor=bpy.context.scene.cursor.location.copy(); bpy.context.scene.cursor.location=point
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active=obj
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR'); obj.location=(0,0,0)
    bpy.context.scene.cursor.location=cursor

def clean_mesh(obj):
    bm=bmesh.new(); bm.from_mesh(obj.data)
    if bm.verts: bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    if bm.faces: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    count=sum(not edge.is_manifold for edge in bm.edges)
    bm.to_mesh(obj.data); bm.free(); obj.data.update(); return count

def ensure_uv_material(obj):
    made_uv=False
    if not obj.data.uv_layers:
        bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active=obj
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(island_margin=0.02); bpy.ops.object.mode_set(mode='OBJECT'); made_uv=True
    if not obj.data.materials:
        mat=bpy.data.materials.new('M_Asset_DefaultGrey'); mat.diffuse_color=(0.32,0.34,0.33,1); mat.use_nodes=True
        bsdf=mat.node_tree.nodes.get('Principled BSDF')
        if bsdf: bsdf.inputs['Base Color'].default_value=(0.32,0.34,0.33,1); bsdf.inputs['Roughness'].default_value=0.82
        obj.data.materials.append(mat)
    return made_uv

def make_box_collision(obj):
    bounds=[Vector(c) for c in obj.bound_box]
    lo=[min(v[i] for v in bounds) for i in range(3)]; hi=[max(v[i] for v in bounds) for i in range(3)]
    x0,y0,z0=lo; x1,y1,z1=hi
    verts=[(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    mesh=bpy.data.meshes.new('UCX_SM_ASSET_Mesh'); mesh.from_pydata(verts,[],faces); mesh.update()
    collision=bpy.data.objects.new('UCX_SM_ASSET_00',mesh); bpy.context.collection.objects.link(collision)
    collision.matrix_world=obj.matrix_world.copy(); collision.hide_render=True; collision.display_type='WIRE'
    return collision

def render_preview(obj, path, resolution):
    scene=bpy.context.scene; dims=[max(float(v),0.01) for v in obj.dimensions]; longest=max(dims); target=Vector((0,0,dims[2]/2))
    cd=bpy.data.cameras.new('PIPELINE_Camera'); cam=bpy.data.objects.new('PIPELINE_Camera',cd); scene.collection.objects.link(cam)
    cam.location=(longest*2.4,-longest*2.4,longest*1.8); cam.data.type='ORTHO'; cam.data.ortho_scale=longest*3
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler(); scene.camera=cam
    ld=bpy.data.lights.new('PIPELINE_Area','AREA'); light=bpy.data.objects.new('PIPELINE_Area',ld); scene.collection.objects.link(light)
    light.location=(longest*1.5,-longest*1.8,longest*2.4); light.data.energy=max(800,longest*longest*1200); light.data.size=longest*1.8
    light.rotation_euler=(target-light.location).to_track_quat('-Z','Y').to_euler()
    scene.render.engine='BLENDER_EEVEE_NEXT' if bpy.app.version >= (4,2,0) else 'BLENDER_EEVEE'
    scene.render.resolution_x=resolution; scene.render.resolution_y=resolution; scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'; scene.render.filepath=str(path); bpy.ops.render.render(write_still=True)

def main():
    a=args_from_cli(); src=a.input.resolve(); out=a.output_dir.resolve()
    if not src.is_file() or src.suffix.lower() not in SUPPORTED: raise RuntimeError(f'missing or unsupported input: {src}')
    if a.fbx_scale<=0 or not 128<=a.preview_resolution<=4096: raise RuntimeError('invalid FBX scale or preview resolution')
    (out/'previews').mkdir(parents=True,exist_ok=True); (out/'reports').mkdir(exist_ok=True)
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    import_source(src); obj=join_meshes(); obj.name=f'SM_{a.asset_id}'; obj.data.name=f'{obj.name}_Mesh'
    warnings=normalize(obj,a.target_dimensions_cm); set_origin_bottom_center(obj)
    non_manifold=clean_mesh(obj); uv_generated=ensure_uv_material(obj)
    if uv_generated: warnings.append('UV Smart Project generated; inspect seams and texel density')
    if non_manifold: warnings.append(f'{non_manifold} non-manifold edges detected')
    collision=make_box_collision(obj) if a.collision=='box' else None
    preview=out/'previews'/f'{a.asset_id}.png'; fbx=out/f'{obj.name}.fbx'; blend=out/f'{obj.name}.blend'; report_path=out/'reports'/f'{a.asset_id}.json'
    render_preview(obj,preview,a.preview_resolution)
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True)
    if collision: collision.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},global_scale=a.fbx_scale,
        apply_unit_scale=False,axis_forward='-Z',axis_up='Y',use_mesh_modifiers=True,add_leaf_bones=False,path_mode='AUTO')
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    report={'schema_version':1,'asset_id':a.asset_id,'processed_at':datetime.now(timezone.utc).isoformat(),
      'source_file':str(src),'blender_version':bpy.app.version_string,
      'outputs':{'blend':str(blend),'fbx':str(fbx),'preview':str(preview)},
      'metrics':{'dimensions_cm':[round(float(v)*a.fbx_scale,2) for v in obj.dimensions],
        'vertices':len(obj.data.vertices),'edges':len(obj.data.edges),'faces':len(obj.data.polygons),
        'uv_layers':len(obj.data.uv_layers),'materials':len(obj.data.materials),'non_manifold_edges':non_manifold,
        'collision_generated':collision is not None},'warnings':warnings,
      'quality_status':'REVIEW_REQUIRED' if warnings else 'PASS',
      'limitations':['Static meshes only; no skeletal animation support.','UV generation is provisional and requires review.',
        'Box collision is a coarse proxy and must be checked in Unreal.','Confirm FBX units with a 100 cm calibration cube.',
        'LOD generation and texture baking are not included in v1.']}
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print(f'ASSET_PROCESSING_FAILED: {exc}',file=sys.stderr); traceback.print_exc(); raise SystemExit(2)
