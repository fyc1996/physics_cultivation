"""Build the editable three-storey scripture library exterior in an isolated Blender run."""
import bpy
import json
import math
from mathutils import Vector
from pathlib import Path
import random
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
ASSET = 'scripture_library_exterior_v1'
SOURCE = ROOT / 'blender/assets/architecture' / ASSET
EXPORT = ROOT / 'blender/exports' / ASSET
PREVIEW = ROOT / 'blender/previews' / ASSET
TEXTURES = ROOT / 'blender/textures' / ASSET
REVIEW = ROOT / 'art/validation/library_exterior_v1'
for path in (SOURCE, EXPORT, PREVIEW, TEXTURES, REVIEW):
    path.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
asset_collection = bpy.data.collections.new(ASSET)
scene.collection.children.link(asset_collection)
random.seed(1611)


def material(name, color, roughness=.8, texture=None):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = roughness
    if texture:
        original = ROOT / 'blender/textures' / texture / f'{texture}_BaseColor.png'
        destination = TEXTURES / original.name
        shutil.copyfile(original, destination)
        node = nodes.new('ShaderNodeTexImage')
        node.image = bpy.data.images.load(str(destination), check_existing=True)
        mat.node_tree.links.new(node.outputs['Color'], bsdf.inputs['Base Color'])
    return mat


WOOD = material('Weathered_dark_timber', (.20, .12, .065), texture='wood')
LIGHT_WOOD = material('Faded_wood_panels', (.27, .18, .10), texture='wood_light')
STONE = material('Blue_grey_stone', (.29, .32, .30), texture='stone')
PLASTER = material('Warm_faded_lime', (.52, .47, .37))
SHADOW = material('Recessed_window_interior', (.055, .064, .057))
BRONZE = material('Aged_bronze', (.25, .19, .10), .48)
TILES = [material('Clay_tile_' + str(i), (.11 + i*.014, .135 + i*.012, .14+i*.013))
         for i in range(5)]


class Part:
    def __init__(self, name, mats):
        self.name, self.mats = name, mats
        self.vertices, self.faces, self.indices = [], [], []

    def poly(self, vertices, faces, mat=0):
        offset = len(self.vertices)
        self.vertices.extend(vertices)
        self.faces.extend(tuple(offset+i for i in face) for face in faces)
        self.indices.extend([mat]*len(faces))

    def box(self, center, size, mat=0):
        x, y, z = center
        a, b, c = (s/2 for s in size)
        self.poly([(x-a,y-b,z-c),(x+a,y-b,z-c),(x+a,y+b,z-c),(x-a,y+b,z-c),
                   (x-a,y-b,z+c),(x+a,y-b,z+c),(x+a,y+b,z+c),(x-a,y+b,z+c)],
                  [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], mat)

    def beam(self, start, end, width, depth=None):
        start, end = Vector(start), Vector(end)
        delta = end-start
        rotation = Vector((0,0,1)).rotation_difference(delta.normalized())
        depth = depth or width
        verts = []
        for z in (-delta.length/2,delta.length/2):
            for x,y in ((-width/2,-depth/2),(width/2,-depth/2),(width/2,depth/2),(-width/2,depth/2)):
                verts.append(tuple((start+end)/2 + rotation @ Vector((x,y,z))))
        self.poly(verts, [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])

    def finish(self, bevel=0):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        asset_collection.objects.link(obj)
        for mat in self.mats:
            mesh.materials.append(mat)
        for poly, index in zip(mesh.polygons, self.indices):
            poly.material_index = index
        # Box projection per polygon keeps exportable UVs on every component.
        uv = mesh.uv_layers.new(name='UVMap')
        for face in mesh.polygons:
            axis = max(range(3), key=lambda i: abs(face.normal[i]))
            axes = [i for i in range(3) if i != axis]
            for index in face.loop_indices:
                co = mesh.vertices[mesh.loops[index].vertex_index].co
                uv.data[index].uv = (co[axes[0]]*.45, co[axes[1]]*.45)
        if bevel:
            modifier = obj.modifiers.new('Softened_craft_edges', 'BEVEL')
            modifier.width = bevel
            modifier.segments = 2
        obj['asset_id'] = ASSET
        obj['part_id'] = self.name
        return obj


# G01: stone plinth and a physically stepped entrance approach.
base = Part('G01_Stone_plinth', [STONE])
base.box((0,0,.40),(14.5,12.1,.8))
base.box((0,0,.89),(14.75,12.35,.18))
base.box((0,0,1.08),(14.2,11.85,.20))
base.finish(.045)
steps = Part('G01_Entrance_steps', [STONE])
for i in range(7):
    height = (i+1)*1.18/7
    steps.box((0,-8.15+i*.34,height/2),(3.4,.37,height))
steps.finish(.023)
foundation = Part('G01_Platform_courses', [STONE])
for side in (-1,1):
    for row in range(2):
        for index in range(20):
            x = -6.95 + index*.7 + (row%2)*.15
            foundation.box((x,side*6.065,.23+row*.35),(.665,.10,.32))
foundation.finish(.012)


def rail(part, start, end, z, posts=7):
    a, b = Vector(start), Vector(end)
    for k in range(posts):
        p = a.lerp(b,k/(posts-1))
        part.box((p.x,p.y,z+.48),(.115,.115,.96))
        part.box((p.x,p.y,z+.98),(.16,.16,.085))
    for height in (.22,.77):
        part.beam((a.x,a.y,z+height),(b.x,b.y,z+height),.105)


def roof(level, hx, hy, z):
    rise = 2.1 if level==3 else 1.82
    ridge = hx*.36
    def surface(side, t, u, offset=0):
        if side in (0,1):
            x = (2*u-1)*(hx*(1-t)+ridge*t)
            y = (-1 if side==0 else 1)*hy*(1-t)
        else:
            x = (-1 if side==2 else 1)*(hx*(1-t)+ridge*t)
            y = (2*u-1)*hy*(1-t)
        height = z + rise*t**1.48 + .18*(1-t)**5 + .24*abs(2*u-1)**5*(1-t)**4
        return (x,y,height+offset)
    tiles = Part(f'G04_Roof_tiles_L{level}', TILES)
    underside = Part(f'G04_Roof_underlay_L{level}', [WOOD])
    edges = Part(f'G04_Fascia_and_hips_L{level}', [WOOD])
    for side in range(4):
        rows = 13
        columns = int((hx if side<2 else hy)*2/.245)
        for row in range(rows):
            t0, t1 = row/rows, min(.997,(row+1.12)/rows)
            for col in range(columns):
                u0, u1 = col/columns, (col+.96)/columns
                vertices = []
                for t in (t0,t1):
                    for k in range(3):
                        u = u0+(u1-u0)*k/2
                        vertices.append(surface(side,t,u,.035+.025*math.sin(k*math.pi/2)))
                # Two curved quads per tile and a visible thick eave edge.
                faces = [(0,1,4,3),(1,2,5,4)]
                if side in (1,2): faces=[tuple(reversed(f)) for f in faces]
                tiles.poly(vertices,faces,random.randrange(5))
        for j in range(20):
            p0,p1=surface(side,0,j/20),surface(side,0,(j+1)/20)
            edges.beam(p0,p1,.15,.19)
        for j in range(12):
            edges.beam(surface(side,j/12,0,.07),surface(side,(j+1)/12,0,.07),.13)
        for row in range(26):
            vertices=[surface(side,t,u,-.10) for t in (row/26,min(.999,(row+1)/26)) for u in (0,1)]
            underside.poly(vertices,[(0,1,3,2)] if side in (0,3) else [(2,3,1,0)])
    tiles.finish()
    underside.finish()
    edges.beam((-ridge,0,z+rise+.09),(ridge,0,z+rise+.09),.21,.29)
    for side in (-1,1):
        edges.beam((side*ridge,0,z+rise+.08),(side*(ridge+.27),0,z+rise+.32),.18)
    edges.finish(.008)


for level,(hx,hy,z) in enumerate([(6,4.8,1.18),(5.2,4.15,5.38),(4.4,3.5,9.58)],1):
    height=3.58
    floor = Part(f'G02_Floor_and_balcony_L{level}',[WOOD])
    floor.box((0,0,z+.10),(2*hx+.85,2*hy+.85,.2))
    floor.finish(.014)
    frame = Part(f'G02_Columns_and_beams_L{level}',[WOOD])
    panels = Part(f'G03_Wall_infill_L{level}',[PLASTER])
    recess = Part(f'G03_Window_recess_L{level}',[SHADOW])
    joinery = Part(f'G03_Door_window_lattice_L{level}',[LIGHT_WOOD])
    brackets = Part(f'G02_Brackets_and_rafters_L{level}',[WOOD])
    for side in range(4):
        bays=5 if side<2 else 3
        length=hx*2 if side<2 else hy*2
        def local(a,b,c):
            if side==0:return (a,-hy+b,c)
            if side==1:return (-a,hy-b,c)
            if side==2:return (-hx+b,-a,c)
            return (hx-b,a,c)
        def add_box(part,a,b,c,width,depth,tall):
            dims=(width,depth,tall) if side<2 else (depth,width,tall)
            part.box(local(a,b,c),dims)
        for i in range(bays+1):
            a=-length/2+i*length/bays
            if i<bays:
                add_box(frame,a,0,z+height/2,.25,.27,height)
                add_box(floor,a,0,z+.17,.44,.44,.32)
            for k in range(3):
                add_box(brackets,a,-.10-k*.12,z+height-.12+k*.105,.46+k*.12,.40,.13)
            brackets.beam(local(a,.08,z+height-.44),local(a,-1.14,z+height-.05),.13)
        for top in (z+.28,z+height-.25,z+height-.04):
            add_box(frame,0,0,top,length+.2,.22,.22)
        for i in range(bays):
            center=-length/2+(i+.5)*length/bays
            width=length/bays-.30
            is_door = level==1 and side==0 and i==2
            if is_door:
                # Two actual recessed leaves in a structural opening.
                for sign in (-1,1):
                    add_box(joinery,center+sign*width*.25,.09,z+1.45,width*.48,.10,2.6)
                    add_box(joinery,center+sign*.17,-.005,z+1.42,.06,.13,.12)
                continue
            add_box(panels,center,.07,z+.62,width,.16,.64)
            add_box(panels,center,.07,z+height-.53,width,.16,.48)
            add_box(recess,center,.14,z+1.92,width,.07,1.74)
            for x in (-width/2,width/2):
                add_box(joinery,center+x,-.02,z+1.92,.09,.15,1.91)
            for zoff in (1.02,2.82):
                add_box(joinery,center,-.02,z+zoff,width,.15,.10)
            for k in range(1,6):
                add_box(joinery,center-width/2+k*width/6,-.04,z+1.92,.045,.09,1.72)
            for zoff in (1.42,1.92,2.42):
                add_box(joinery,center,-.06,z+zoff,width,.085,.045)
    for part in (frame,panels,recess,joinery,brackets):part.finish(.008 if part!=recess else 0)
    if level>1:
        railing=Part(f'G05_Balustrade_L{level}',[WOOD])
        for y in (-hy-.30,hy+.30):rail(railing,(-hx-.30,y,0),(hx+.30,y,0),z+.2,13)
        for x in (-hx-.30,hx+.30):rail(railing,(x,-hy-.30,0),(x,hy+.30,0),z+.2,11)
        railing.finish(.006)
    roof(level,hx+1.4,hy+1.3,z+height)

# A restrained plaque. Individual characters are omitted to avoid an unfounded inscription.
plaque=Part('G06_Entrance_plaque',[WOOD])
plaque.box((0,-4.99,4.24),(2.0,.13,.46))
plaque.finish(.02)
border=Part('G06_Plaque_bronze_border',[BRONZE])
for x in (-.96,.96):border.box((x,-5.07,4.24),(.035,.03,.41))
for z in (4.035,4.445):border.box((0,-5.07,z),(1.94,.03,.035))
border.finish()

# Keep the building origin at the centre of the ground plane for metre-based placement.
root=bpy.data.objects.new('LIBRARY_ROOT_METRES',None)
asset_collection.objects.link(root)
for obj in list(asset_collection.objects):
    if obj!=root:obj.parent=root
root['design_dimensions_m']='14.8 x 13.0 main roof envelope, entrance approach extends south; three storeys'
root['design_source']='Project scripture-library concept; dimensions and hidden elevations are authored estimates'

# Neutral presentation stage is excluded from asset exports.
stage=bpy.data.collections.new('PRESENTATION_ONLY')
scene.collection.children.link(stage)
def stage_object(obj):
    for collection in list(obj.users_collection):collection.objects.unlink(obj)
    stage.objects.link(obj)
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.04))
ground=bpy.context.object
ground.name='Presentation_ground'
ground.data.materials.append(material('Neutral_ground',(.24,.27,.245)))
stage_object(ground)
scene.world=bpy.data.worlds.new('Soft_daylight')
scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.55,.66,.76,1)
scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.55
for name,location,energy,size in [('Softbox',(8,-14,25),2600,15),('Fill',(-12,-3,15),1800,12)]:
    data=bpy.data.lights.new(name,'AREA');data.energy=energy;data.shape='DISK';data.size=size
    obj=bpy.data.objects.new(name,data);stage.objects.link(obj);obj.location=location
    obj.rotation_euler=(Vector((0,0,7))-obj.location).to_track_quat('-Z','Y').to_euler()
sun=bpy.data.lights.new('Morning_sun','SUN');sun.energy=2.2;sun.angle=.18
obj=bpy.data.objects.new('Morning_sun',sun);stage.objects.link(obj)
obj.rotation_euler=(math.radians(28),math.radians(-18),math.radians(-28))
camera_data=bpy.data.cameras.new('Exterior_camera')
camera=bpy.data.objects.new('Exterior_camera',camera_data);stage.objects.link(camera);scene.camera=camera
scene.render.engine='CYCLES'
scene.cycles.device='CPU'
scene.cycles.samples=24
scene.cycles.use_denoising=True
scene.render.resolution_x=2000;scene.render.resolution_y=1800;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.view_settings.view_transform='AgX'

def view(name,location,target,ortho=24):
    camera.location=location
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()
    camera_data.type='ORTHO';camera_data.ortho_scale=ortho
    scene.render.filepath=str(PREVIEW/(name+'.png'))
    bpy.ops.render.render(write_still=True)

# Export the editable components with their own UVs, materials and stable group names.
bpy.ops.object.select_all(action='DESELECT')
for obj in asset_collection.objects:obj.select_set(True)
bpy.context.view_layer.objects.active=root
bpy.ops.export_scene.gltf(filepath=str(EXPORT/(ASSET+'.glb')),export_format='GLB',
                          use_selection=True,export_apply=True)
bpy.ops.export_scene.fbx(filepath=str(EXPORT/(ASSET+'.fbx')),use_selection=True,
                        apply_unit_scale=True,mesh_smooth_type='FACE',add_leaf_bones=False,
                        axis_forward='-Y',axis_up='Z',path_mode='COPY',embed_textures=True)
camera.location=(24,-32,21)
camera.rotation_euler=(Vector((0,-.3,7.7))-camera.location).to_track_quat('-Z','Y').to_euler()
camera_data.type='ORTHO';camera_data.ortho_scale=24
bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE/(ASSET+'.blend')))
manifest={'asset_id':ASSET,'units':'metres','storeys':3,'front_bays':5,'side_bays':3,
          'floor_base_z_m':[1.18,5.38,9.58],'roof_rise_m':[1.82,1.82,2.1],
          'design_decisions':['Dimensions estimated for this exterior asset','Hidden elevations authored consistently',
                              'Doors closed; upper interior circulation not modeled'],
          'parts':[{'name':obj.name,'vertices':len(obj.data.vertices),'polygons':len(obj.data.polygons),
                    'uv_layers':len(obj.data.uv_layers)} for obj in asset_collection.objects if obj.type=='MESH']}
(REVIEW/'model_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
print('ASSET_SAVED',flush=True)
view('exterior_three_quarter',(24,-32,21),(0,-.3,7.7),24)
if '--hero-only' in sys.argv:
    print('HERO_PREVIEW_RENDERED',flush=True)
    sys.exit(0)
view('front',(0,-40,8.3),(0,0,8.3),22)
view('side',(40,0,8.3),(0,0,8.3),22)
view('rear_three_quarter',(-24,32,20),(0,0,7.7),24)
view('eave_detail',(14,-20,10),(1,-4.8,4.5),9)
print('ALL_PREVIEWS_RENDERED',flush=True)
