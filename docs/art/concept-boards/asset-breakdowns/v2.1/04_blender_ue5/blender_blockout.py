"""Blender 4.x: Lanchuan sect 2800m(X/east) by 3600m(Y/north) proxy-level generator.
Run: blender -b -t 4 --python blender_blockout.py -- /absolute/path/to/atomic_asset_manifest.json
This is a layout graybox, NOT reconstructed geometry from reference images.
"""
import bpy, sys, json, pathlib
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=1.0
def box(name,x,y,z,w,d,h):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z+h/2))
    o=bpy.context.object; o.name=name; o.dimensions=(w,d,h)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return o
def polyline(name,pts,radius):
    cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.bevel_depth=radius
    sp=cu.splines.new('POLY');sp.points.add(len(pts)-1)
    for p,q in zip(sp.points,pts):p.co=(*q,1)
    o=bpy.data.objects.new(name,cu);bpy.context.collection.objects.link(o)
box('WORLD_BOUNDS_2800x3600',1400,1800,-6,2800,3600,12)
anchors={'A':(1350,290,20),'B':(1350,1940,150),'C':(890,1330,60),
'D':(220,1430,40),'E':(890,2670,260),'F':(1520,3400,380),
'G':(1840,1690,115),'H':(2380,2320,150),'I':(2300,1200,80),
'J':(2540,430,45)}
for z,p in anchors.items():
    bpy.ops.object.empty_add(type='PLAIN_AXES',location=p)
    bpy.context.object.name='ANCHOR_ZONE_'+z
    bpy.context.object.empty_display_size=25
roads={
'R1_MAIN':[(1350,290,20),(1350,850,55),(1350,1500,125),(1350,1940,150),(1190,2450,250),(890,2670,260)],
'R2_WEST':[(1350,290,20),(1010,560,40),(860,830,50),(710,1350,65),(450,1020,30),(700,740,40),(1350,290,20)],
'R3_EAST':[(1350,1720,120),(1780,1690,114),(1900,1690,114),(2380,2320,150),(2450,1510,90),(2300,1200,80),(2540,430,45)],
'R4_NORTH':[(1350,1940,150),(890,2670,260),(1140,2960,310),(1520,3400,380)]}
for name,pts in roads.items():polyline(name,pts,2.2 if name=='R1_MAIN' else 1.5)
polyline('RIVER_NE_TO_SE',[(1900,3600,420),(1970,3200,320),(1850,2800,220),(1880,2200,150),(1840,1690,100),(1970,1300,65),(2240,610,25),(2800,0,0)],8)
box('G_MAIN_BRIDGE_ONLY',1840,1690,114,100,5,2)
if '--' in sys.argv:
    p=pathlib.Path(sys.argv[sys.argv.index('--')+1])
    dat=json.loads(p.read_text(encoding='utf-8'))
    for i,a in enumerate(dat['assets']):
        x=3300+(i%18)*24;y=100+(i//18)*30
        w,d,h=[max(0.1,min(20,float(v))) for v in a['dims']]
        box('SM_'+a['id'],x,y,0,w,d,h)
out=pathlib.Path.home()/'Lanchuan_Blockout_v2_1.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(out))
print('Saved',out)
