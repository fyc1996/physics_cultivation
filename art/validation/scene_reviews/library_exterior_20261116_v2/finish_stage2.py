from run_stage2 import *
from PIL import Image, ImageDraw
names=['scene_00001_.png','candidate_b_00001_.png','candidate_c_00001_.png']
notes=['A: 单层横向院落；三层楼面与古松缺失。', 'B: 多余侧翼、楼层不明确；古松和缓坡未落实。', 'C: 多楼组合、轮廓裁切，光照过暗；古松缺失。']
board=Image.new('RGB',(1008,3*608),'#202621');d=ImageDraw.Draw(board)
cards=[];sizes=[]
for i,(name,note) in enumerate(zip(names,notes)):
    path=ROOT/'art/references'/OUT.name/name
    with Image.open(path) as im:
        sizes.append(dict(file=str(path.relative_to(ROOT)),size=im.size))
        board.paste(im.convert('RGB').resize((1008,576)),(0,i*608+32))
    d.text((12,i*608+8),f'Candidate {chr(65+i)} | 1344 x 768 | NOT APPROVED',fill='white')
    link='../../../../art/references/'+OUT.name+'/'+name
    cards.append(f'<section><h2>候选 {chr(65+i)} · 未通过</h2><a href="{link}"><img src="{link}"></a><p>{note}</p><a href="candidate_{chr(97+i)}.json">实际UI工作流</a> · <a href="candidate_{chr(97+i)}.api.json">实际API工作流</a> · <a href="candidate_{chr(97+i)}_history.json">执行历史</a></section>')
board.save(OUT/'stage2_comparison.jpg',quality=93)
write_json(OUT/'stage2_review.json',dict(status='NEEDS_REVISION',human_approved=False,method='SDXL Base text-to-image',dimensions=sizes,seeds=[2026111621,2026111622,2026111623],steps=30,cfg=5.5,sampler='dpmpp_2m',scheduler='karras',denoise=1.0,notes=notes,hd_executed=False,next_condition='需要更强结构约束的二维引导或另一个实际可用的二维模型，再生成独栋三层外景。'))
(OUT/'stage2_review.html').write_text('<!doctype html><meta charset="utf-8"><title>藏书阁第二阶段审核</title><style>body{background:#202621;color:#eee;font:17px/1.7 system-ui;max-width:1200px;margin:30px auto}img{width:100%}section{margin:35px 0}a{color:#e9c582}</style><h1>藏书阁第二阶段：三次文生图，均未通过</h1><p>依据第一阶段文字方案生成；无图像输入。三张均为1344×768原始PNG，未进行高清放大。已执行初次生成和两轮纠正；未进入拆件、图生3D或Blender制作。</p><p>目标：独栋三层、五开间、完整轮廓，东南古松，柔和晨光。当前SDXL纯文字未能稳定落实结构。后续需二维构图或立面约束，或验证其他二维模型；不能直接用当前图继续细化。</p>'+''.join(cards),encoding='utf8')
write_json(OUT/'review.json',dict(scene=OUT.name,scene_image='自动视觉检查未通过，待用户审核',asset_breakdown='未开始',model='未制作',assembly='未制作',notes='三次实际文生图见stage2_review.html；没有获批候选。'))
print(OUT/'stage2_review.html')
