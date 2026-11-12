"""Create the inspectable image/asset review for this library exterior delivery."""
from pathlib import Path
import hashlib
import html
import json
import os
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT=Path(__file__).resolve().parents[2]
ASSET='scripture_library_exterior_v1'
REVIEW=ROOT/'art/validation/library_exterior_v1'
PREVIEWS=ROOT/'blender/previews'/ASSET
SOURCE=ROOT/'blender/assets/architecture'/ASSET/(ASSET+'.blend')
EXPORTS=ROOT/'blender/exports'/ASSET
AI=ROOT/'art/references/library_exterior_v1/exterior_hd_00001_.png'
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',24)
small=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',19)


def save_json(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def link(path):
    return Path(os.path.relpath(path,REVIEW)).as_posix()


for name in ('exterior_three_quarter','front','side','rear_three_quarter','eave_detail'):
    path=PREVIEWS/(name+'.png')
    assert path.stat().st_mtime>=SOURCE.stat().st_mtime,'Old preview: '+name

with Image.open(AI) as im:
    im.load()
    assert im.size==(2560,2304),im.size
    ai=im.convert('RGB')
with Image.open(PREVIEWS/'exterior_three_quarter.png') as im:
    model=im.convert('RGB')

sheet=Image.new('RGB',(1600,780),'#202823')
draw=ImageDraw.Draw(sheet)
for x,image,label in [(0,model,'实际模型渲染 · 2000×1800'),(800,ai,'SDXL 重绘与超分 · 2560×2304')]:
    thumb=ImageOps.contain(image,(790,720))
    sheet.paste(thumb,(x+(790-thumb.width)//2,42))
    draw.text((x+18,8),label,font=font,fill='#eee5d1')
sheet.save(REVIEW/'model_ai_comparison.jpg',quality=94)

asset_boxes=[
    ('G01','石台基与入口阶梯',(.11,.84,.90,.98),'石台高约1.18m，正面7级踏步，建筑基座与石阶独立编辑。'),
    ('G02','柱梁与承檐构件',(.27,.32,.54,.42),'三层木框架与承檐支撑，正面5开间、侧面3开间；开间尺寸为本次估算。'),
    ('G03','门窗与灰泥墙片',(.53,.57,.78,.70),'窗框、窗棂、内凹暗面和墙片分组，中央双扇门位于南立面。'),
    ('G04','三层瓦屋顶',(.19,.14,.82,.34),'瓦片曲面、屋面基底、檐边与屋脊分组；几何瓦片保持可编辑。'),
    ('G05','上层栏杆',(.49,.45,.72,.51),'栏杆与上下层楼板分组，栏杆约1m高，连接位置可在Blender调整。'),
]
annotated=ai.copy()
draw=ImageDraw.Draw(annotated)
inventory=[]
for identifier,name,box,notes in asset_boxes:
    pixels=tuple(round(v*ai.size[i%2]) for i,v in enumerate(box))
    draw.rectangle(pixels,outline='#f6c166',width=5)
    draw.text((pixels[0]+8,pixels[1]+5),identifier,font=font,fill='#fff4cf',stroke_width=2,stroke_fill='#252525')
    crop=REVIEW/(identifier+'_detail.png')
    ai.crop(pixels).save(crop)
    inventory.append({'id':identifier,'name':name,'notes':notes,'source_image':AI.relative_to(ROOT).as_posix(),
                      'normalized_box':box,'detail_image':crop.name,'status':'外观初版待用户评估'})
annotated.save(REVIEW/'numbered_building.png')
save_json(REVIEW/'asset_inventory.json',inventory)

# Preserve full-size samples for judging AI changes against the actual mesh render.
for identifier,box in [('roof',(.38,.23,.61,.36)),('windows',(.52,.57,.75,.70)),('entrance',(.40,.78,.57,.94))]:
    for label,image in [('model',model),('ai',ai)]:
        pixels=tuple(round(v*image.size[i%2]) for i,v in enumerate(box))
        image.crop(pixels).save(REVIEW/(identifier+'_'+label+'_100pct.png'))

views=Image.new('RGB',(1600,1000),'#202823')
draw=ImageDraw.Draw(views)
for index,(name,label) in enumerate([('front','正面'),('side','侧面'),('rear_three_quarter','背面斜视'),('eave_detail','檐口与窗格近景')]):
    with Image.open(PREVIEWS/(name+'.png')) as image:
        thumb=ImageOps.contain(image.convert('RGB'),(790,450))
    x,y=(index%2)*800,(index//2)*500
    views.paste(thumb,(x+(790-thumb.width)//2,y+42))
    draw.text((x+15,y+5),label,font=font,fill='#eee5d1')
views.save(REVIEW/'model_views.jpg',quality=94)

export_check=json.loads((REVIEW/'export_check.json').read_text(encoding='utf8'))
assessment={'status':'READY_FOR_USER_REVIEW','human_approved':False,
    'ai_image_size':list(ai.size),'glb_fbx_round_trip':export_check,
    'visual_review':['三层屋顶、台基、阶梯及门窗在整体视图中可辨认',
                     'SDXL重绘引入了局部瓦片与窗格变化，精确几何以实际模型多视图为准',
                     '材质仍为统一木石的外观初版，木纹频率和屋脊细节可继续美术打磨'],
    'design_choices':['采用三层、正面五开间、侧面三开间','建筑尺寸与不可见立面为制作者设计估算',
                      '交付外部建筑，室内楼梯与陈设未制作','当前约21.3万三角面，尚未制作LOD与UE碰撞'],
    'files':[]}
for path in [SOURCE,EXPORTS/(ASSET+'.glb'),EXPORTS/(ASSET+'.fbx'),AI]:
    assessment['files'].append({'path':path.relative_to(ROOT).as_posix(),'bytes':path.stat().st_size,
                                'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
save_json(REVIEW/'delivery_check.json',assessment)
run=json.loads((REVIEW/'render_run.json').read_text(encoding='utf8'))
run['reviewed']=True
run['visual_assessment']='delivery_check.json'
save_json(REVIEW/'render_run.json',run)

def image_card(path,label):
    url=html.escape(link(path),quote=True)
    return '<figure><figcaption>'+html.escape(label)+'</figcaption><a href="'+url+'"><img src="'+url+'"></a></figure>'

cards=image_card(AI,'ComfyUI 高清外观参考')+image_card(PREVIEWS/'exterior_three_quarter.png','实际 Blender 模型')
views_cards=''.join(image_card(PREVIEWS/(name+'.png'),label) for name,label in
                   [('front','正面'),('side','侧面'),('rear_three_quarter','背面斜视'),('eave_detail','檐口近景')])
downloads=' · '.join('<a href="'+html.escape(link(path),quote=True)+'">'+label+'</a>' for path,label in
                     [(SOURCE,'Blender源文件'),(EXPORTS/(ASSET+'.glb'),'GLB模型'),
                      (EXPORTS/(ASSET+'.fbx'),'FBX模型'),(REVIEW/'exterior.json','实际ComfyUI工作流')])
details=''.join(image_card(REVIEW/a['detail_image'],a['id']+' '+a['name'])+'<p>'+html.escape(a['notes'])+'</p>' for a in inventory)
notes=''.join('<li>'+html.escape(note)+'</li>' for note in assessment['visual_review']+assessment['design_choices'])
page='''<!doctype html><meta charset="utf-8"><title>藏书阁外部视角与建筑模型</title>
<style>body{margin:28px;background:#19231e;color:#efe7d5;font:16px/1.6 system-ui}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:18px}figure{margin:0;padding:14px;background:#29352e}img{width:100%}a{color:#e8c781}figcaption{font-weight:600}h1{font-size:28px}</style>
<h1>藏书阁 · 外部视角与建筑模型</h1><p>点击图片可查看原尺寸。模型为三层木构外观初版，待用户评估。</p><p>'''+downloads+'</p><div class="grid">'+cards+'</div><h2>实际模型多视图</h2><div class="grid">'+views_cards+'</div><h2>构件编号与结构细节</h2>'+image_card(REVIEW/'numbered_building.png','按编号评估构件')+'<div class="grid">'+details+'</div><h2>检查与设计判断</h2><ul>'+notes+'</ul><h2>100% 局部对照</h2><div class="grid">'
for identifier,label in [('roof','瓦檐'),('windows','窗格'),('entrance','入口')]:
    page+=image_card(REVIEW/(identifier+'_model_100pct.png'),label+' · 实际模型原像素裁图')
    page+=image_card(REVIEW/(identifier+'_ai_100pct.png'),label+' · AI图原像素裁图')
page+='</div>'
(REVIEW/'index.html').write_text(page,encoding='utf8')
print('REVIEW_READY',REVIEW/'index.html')
