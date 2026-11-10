"""Static-mesh processing entry point; usage is documented in ../README.md."""
from __future__ import annotations
import argparse, json, os, sys, traceback
from datetime import datetime, timezone
from pathlib import Path
import bpy, bmesh
from mathutils import Vector, noise

SUPPORTED = {'.glb', '.gltf', '.fbx', '.obj'}

def args_from_cli():
    raw = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True, type=Path)
    p.add_argument('--asset-id', required=True)
    p.add_argument('--output-dir', required=True, type=Path)
    p.add_argument('--checkpoint-file', type=Path)
    p.add_argument('--target-dimensions-cm', nargs=3, type=float)
    p.add_argument('--collision', choices=('box', 'none'), default='box')
    p.add_argument('--fbx-scale', type=float, default=1.0)
    p.add_argument('--preview-resolution', type=int, default=768)
    p.add_argument('--preview-back-view', action='store_true',
                   help='Render a second orthographic preview from the rear (+Y) side')
    p.add_argument('--prototype-rock-material', action='store_true',
                   help='Apply greybox rock palette after OBJ import; not for production textured meshes')
    p.add_argument('--rock-pbr', action='store_true',
                   help='Generate six standalone rock PBR PNGs (prototype only)')
    p.add_argument('--stone-step-pbr', action='store_true',
                   help='Reuse rock PBR textures with reduced moss for stone steps')
    p.add_argument('--wood-crate-pbr', '--wood-pbr', dest='wood_crate_pbr',
                   action='store_true',
                   help='Generate the portable procedural wood PBR material and texture PNGs')
    p.add_argument('--wood-surface-preset', choices=('wood_crate', 'wood_prop'),
                   default='wood_crate',
                   help='Tag the wood PBR for its intended prop family')
    p.add_argument('--p0-multi-pbr', action='store_true',
                   help='Read P0_SURFACE tags from OBJ+MTL and generate portable per-surface PBR')
    p.add_argument('--texture-size', type=int, choices=(256, 512, 1024), default=512)
    p.add_argument('--texture-seed', type=int, default=42)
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

def clean_mesh(obj, weld_shared_vertices=True):
    """Recalculate normals and inspect manifoldness without damaging crate shells.

    Generic rock/step meshes retain their existing merge-by-distance pass.
    A wood crate is an assembly of separate closed timber solids: vertices
    from neighboring planks or posts can coincide in space while belonging
    to *different* valid solid shells. Globally welding those vertices can
    join unrelated faces into non-manifold edges. Keep shells disconnected
    for that material preset; continue to enforce zero non-manifold edges.
    """
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    before_non_manifold=sum(not edge.is_manifold for edge in bm.edges)
    before_vertices=len(bm.verts)
    if weld_shared_vertices and bm.verts:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    if bm.faces:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    count=sum(not edge.is_manifold for edge in bm.edges)
    after_vertices=len(bm.verts)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return count, {
        'non_manifold_before_cleanup': before_non_manifold,
        'non_manifold_after_cleanup': count,
        'vertices_before_cleanup': before_vertices,
        'vertices_after_cleanup': after_vertices,
        'merge_by_distance_applied': bool(weld_shared_vertices),
    }

def ensure_uv_material(obj):
    made_uv=False
    if not obj.data.uv_layers:
        bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active=obj
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(island_margin=0.02); bpy.ops.object.mode_set(mode='OBJECT'); made_uv=True
    if not obj.data.materials:
        mat=bpy.data.materials.new('M_Asset_DefaultGrey'); mat.diffuse_color=(0.32,0.34,0.33,1)
        bsdf=mat.node_tree.nodes.get('Principled BSDF')
        if bsdf: bsdf.inputs['Base Color'].default_value=(0.32,0.34,0.33,1); bsdf.inputs['Roughness'].default_value=0.82
        obj.data.materials.append(mat)
    return made_uv

def apply_prototype_rock_material(obj):
    """Deterministic flat-color stone/moss palette, exported with the pilot FBX.

    OBJ/MTL roundtrips can lose shader node colors. This explicit opt-in is a
    temporary greybox guarantee, never applied to other asset types.
    """
    palette = (
        ('M_ProtoRock_BlueGrey', (0.22, 0.28, 0.28)),
        ('M_ProtoRock_DarkGrey', (0.15, 0.20, 0.21)),
        ('M_ProtoRock_MossGreen', (0.12, 0.23, 0.15)),
    )
    obj.data.materials.clear()
    for name, rgb in palette:
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = (*rgb, 1.0)
        bsdf = mat.node_tree.nodes.get('Principled BSDF')
        if bsdf:
            bsdf.inputs['Base Color'].default_value = (*rgb, 1.0)
            bsdf.inputs['Roughness'].default_value = 0.90
        obj.data.materials.append(mat)
    for face in obj.data.polygons:
        centre = face.center
        moss_value = noise.noise(centre * 2.5 + Vector((6.3, 7.2, 1.4)))
        stone_value = noise.noise(centre * 1.2 + Vector((3.1, 9.2, 2.6)))
        # Sparse patches on upward/moist surfaces, not a green blanket.
        if face.normal.z > 0.45 and centre.z > obj.dimensions.z * 0.30 and moss_value > 0.34:
            face.material_index = 2
        elif stone_value < -0.12:
            face.material_index = 1
        else:
            face.material_index = 0
    return 'Prototype rock colors are flat placeholders; final PBR stone/moss textures not supplied'

def make_box_collision(obj):
    bounds=[Vector(c) for c in obj.bound_box]
    lo=[min(v[i] for v in bounds) for i in range(3)]; hi=[max(v[i] for v in bounds) for i in range(3)]
    x0,y0,z0=lo; x1,y1,z1=hi
    verts=[(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    mesh=bpy.data.meshes.new(f'UCX_{obj.name}_Mesh'); mesh.from_pydata(verts,[],faces); mesh.update()
    collision=bpy.data.objects.new(f'UCX_{obj.name}_00',mesh); bpy.context.collection.objects.link(collision)
    collision.matrix_world=obj.matrix_world.copy(); collision.hide_render=True; collision.display_type='WIRE'
    return collision

def render_preview(obj, path, resolution, pbr_preview=False, back_view=False):
    scene=bpy.context.scene
    # Remove the previous preview rig before a second angle so duplicate
    # coplanar floors and lights cannot contaminate the rear render.
    for name in ("PIPELINE_Camera", "PIPELINE_Area",
                 "PIPELINE_PBR_Fill", "PIPELINE_Ground_NotForExport"):
        existing = bpy.data.objects.get(name)
        if existing:
            bpy.data.objects.remove(existing, do_unlink=True)
    dims=[max(float(v),0.01) for v in obj.dimensions]; longest=max(dims)
    target=Vector((0,0,dims[2]*(0.42 if pbr_preview else 0.50)))
    cd=bpy.data.cameras.new('PIPELINE_Camera'); cam=bpy.data.objects.new('PIPELINE_Camera',cd); scene.collection.objects.link(cam)
    view_y = longest * (2.4 if back_view else -2.4)
    cam.location=(longest*2.4,view_y,longest*1.8); cam.data.type='ORTHO'
    cam.data.ortho_scale=longest*(1.66 if pbr_preview else 1.85)
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler(); scene.camera=cam
    ld=bpy.data.lights.new('PIPELINE_Area','AREA'); light=bpy.data.objects.new('PIPELINE_Area',ld); scene.collection.objects.link(light)
    light_y = longest * (1.8 if back_view else -1.8)
    light.location=(longest*1.5,light_y,longest*2.4)
    # Earlier pilot clipped muted rock colors to chalky white due to excessive key energy.
    light.data.energy=max(200, longest*longest*105)
    light.data.size=longest*1.8
    light.rotation_euler=(target-light.location).to_track_quat('-Z','Y').to_euler()
    if pbr_preview:
        # Gentle fill opens the shadow side without turning dark stone white.
        fill_data=bpy.data.lights.new('PIPELINE_PBR_Fill','AREA')
        fill=bpy.data.objects.new('PIPELINE_PBR_Fill',fill_data)
        scene.collection.objects.link(fill)
        fill_y = longest * (-1.7 if back_view else 1.7)
        fill.location=(-longest*1.5,fill_y,longest*1.6)
        fill.data.energy=max(90,longest*longest*48)
        fill.data.size=longest*2.3
        fill.rotation_euler=(target-fill.location).to_track_quat('-Z','Y').to_euler()
    engines = {item.identifier for item in scene.render.bl_rna.properties['engine'].enum_items}
    engine = next((name for name in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE') if name in engines), None)
    if engine is None: raise RuntimeError(f'no supported Eevee preview engine: {sorted(engines)}')
    scene.render.engine = engine
    # Neutral studio floor gives the greybox a readable contact shadow.
    bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0, -0.035))
    ground = bpy.context.object
    ground.name = 'PIPELINE_Ground_NotForExport'
    # Cover the complete camera view on tall/bulky assets; the earlier
    # small plane showed diagonal black "horizon" edges in review renders.
    ground.scale = (longest * 24.0, longest * 24.0, 1)
    ground_mat = bpy.data.materials.new('M_PIPELINE_PreviewGround')
    ground_mat.diffuse_color = (0.11, 0.12, 0.12, 1)
    ground_bsdf = ground_mat.node_tree.nodes.get('Principled BSDF')
    if ground_bsdf:
        ground_bsdf.inputs['Base Color'].default_value = (0.11, 0.12, 0.12, 1)
        ground_bsdf.inputs['Roughness'].default_value = 0.95
    ground.data.materials.append(ground_mat)
    scene.render.resolution_x=resolution; scene.render.resolution_y=resolution; scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'; scene.render.filepath=str(path); bpy.ops.render.render(write_still=True)

def main():
    a=args_from_cli(); src=a.input.resolve(); out=a.output_dir.resolve()
    def checkpoint(stage):
        if a.checkpoint_file is None:
            return
        path = a.checkpoint_file.expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as handle:
            handle.write(f'{datetime.now(timezone.utc).isoformat()} {stage}\n')
            handle.flush()
            os.fsync(handle.fileno())
    checkpoint('PROCESSOR_SCRIPT_READY')
    if not src.is_file() or src.suffix.lower() not in SUPPORTED: raise RuntimeError(f'missing or unsupported input: {src}')
    if a.fbx_scale<=0 or not 128<=a.preview_resolution<=4096: raise RuntimeError('invalid FBX scale or preview resolution')
    if sum((a.rock_pbr, a.stone_step_pbr, a.wood_crate_pbr, a.prototype_rock_material, a.p0_multi_pbr)) > 1:
        raise RuntimeError('Select only one PBR or prototype material preset')
    (out/'previews').mkdir(parents=True,exist_ok=True); (out/'reports').mkdir(exist_ok=True)
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1.0
    checkpoint('SOURCE_IMPORT_BEGIN')
    import_source(src)
    checkpoint('SOURCE_IMPORT_DONE')
    obj=join_meshes(); obj.name=f'SM_{a.asset_id}'; obj.data.name=f'{obj.name}_Mesh'
    checkpoint('SOURCE_MERGE_DONE')
    warnings=normalize(obj,a.target_dimensions_cm); set_origin_bottom_center(obj)
    checkpoint('SOURCE_NORMALIZED')
    checkpoint('MESH_QA_UV_BEGIN')
    non_manifold, mesh_cleanup = clean_mesh(
        obj, weld_shared_vertices=not (a.wood_crate_pbr or a.p0_multi_pbr)
    )
    uv_generated=ensure_uv_material(obj)
    checkpoint('MESH_QA_UV_DONE')
    if a.prototype_rock_material:
        warnings.append(apply_prototype_rock_material(obj))
    pbr_info = None
    checkpoint('PBR_BEGIN')
    if a.rock_pbr or a.stone_step_pbr:
        # Blender --python does not universally add the script's directory
        # to sys.path; use a local import to keep normal processing isolated.
        script_dir = str(Path(__file__).resolve().parent)
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        from rock_pbr import apply_rock_pbr
        pbr_info = apply_rock_pbr(
            obj, a.asset_id, out, seed=a.texture_seed, size=a.texture_size,
            surface_preset='stone_step' if a.stone_step_pbr else 'rock'
        )
        warnings.append('Procedural PBR textures require art review and UE material-channel verification')
    if a.wood_crate_pbr:
        script_dir = str(Path(__file__).resolve().parent)
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        from wood_pbr import apply_wood_pbr
        pbr_info = apply_wood_pbr(
            obj, a.asset_id, out, seed=a.texture_seed, size=a.texture_size,
            surface_preset=a.wood_surface_preset
        )
        warnings.append('Wood atlas UVs overlap by design; UE lightmap UVs must be authored separately')
        warnings.append('Wood PBR is a prototype; review grain direction and UE material channels')
    if a.p0_multi_pbr:
        # This path is strictly opt-in for the 31 remaining P0 prototypes;
        # existing wood/crate/rock/step shaders are untouched.
        script_dir = str(Path(__file__).resolve().parent)
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        from p0_multi_pbr import apply_p0_multi_pbr
        pbr_info = apply_p0_multi_pbr(
            obj, a.asset_id, out, seed=a.texture_seed, size=a.texture_size
        )
        warnings.append('P0 surfaces are procedural prototypes; UE UV2 and material channels need review')
    checkpoint('PBR_DONE')
    if uv_generated: warnings.append('UV Smart Project generated; inspect seams and texel density')
    if non_manifold: warnings.append(f'{non_manifold} non-manifold edges detected')
    collision=make_box_collision(obj) if a.collision=='box' else None
    preview=out/'previews'/f'{a.asset_id}.png'
    preview_back=out/'previews'/f'{a.asset_id}_Back.png' if a.preview_back_view else None
    fbx=out/f'{obj.name}.fbx'; blend=out/f'{obj.name}.blend'; report_path=out/'reports'/f'{a.asset_id}.json'
    checkpoint('PREVIEW_RENDER_BEGIN')
    render_preview(obj,preview,a.preview_resolution,
                   pbr_preview=(a.rock_pbr or a.stone_step_pbr or a.wood_crate_pbr or a.p0_multi_pbr))
    checkpoint('PREVIEW_RENDER_DONE')
    if preview_back:
        checkpoint('BACK_PREVIEW_RENDER_BEGIN')
        render_preview(obj,preview_back,a.preview_resolution,
                       pbr_preview=(a.rock_pbr or a.stone_step_pbr or a.wood_crate_pbr or a.p0_multi_pbr),
                       back_view=True)
        checkpoint('BACK_PREVIEW_RENDER_DONE')
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True)
    if collision: collision.select_set(True)
    bpy.context.view_layer.objects.active=obj
    checkpoint('FBX_EXPORT_BEGIN')
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},global_scale=a.fbx_scale,
        apply_unit_scale=True,axis_forward='-Z',axis_up='Y',use_mesh_modifiers=True,add_leaf_bones=False,path_mode='AUTO')
    checkpoint('FBX_EXPORT_DONE')
    checkpoint('BLEND_SAVE_BEGIN')
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    checkpoint('BLEND_SAVE_DONE')
    report={'schema_version':1,'asset_id':a.asset_id,'processed_at':datetime.now(timezone.utc).isoformat(),
      'source_file':str(src),'blender_version':bpy.app.version_string,
      'outputs':{'blend':str(blend),'fbx':str(fbx),'preview':str(preview),
                 'preview_back':str(preview_back) if preview_back else None,
                 'textures':pbr_info['files'] if pbr_info else {}},
      'pbr':pbr_info,
      'metrics':{'dimensions_cm':[round(float(v)*100.0*a.fbx_scale,2) for v in obj.dimensions],
        'vertices':len(obj.data.vertices),'edges':len(obj.data.edges),'faces':len(obj.data.polygons),
        'uv_layers':len(obj.data.uv_layers),'materials':len(obj.data.materials),
        'material_slots':[mat.name for mat in obj.data.materials if mat],
        'non_manifold_edges':non_manifold,
        'mesh_cleanup':mesh_cleanup,
        'collision_generated':collision is not None},'warnings':warnings,
      'quality_status':'REVIEW_REQUIRED' if warnings else 'PASS',
      'limitations':['Static meshes only; no skeletal animation support.','UV generation is provisional and requires review.',
        'Box collision is a coarse proxy and must be checked in Unreal.','Confirm FBX units with a 100 cm calibration cube.',
        'LOD generation, AO baking, and geometry-derived PBR baking are not included in v1.',
        'Blender material nodes are not a substitute for UE5 material setup.']}
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    checkpoint('QA_REPORT_WRITTEN')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print(f'ASSET_PROCESSING_FAILED: {exc}',file=sys.stderr); traceback.print_exc(); raise SystemExit(2)
