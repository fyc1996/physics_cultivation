from pathlib import Path
import json
from PIL import Image,ImageDraw
out=Path(__file__).resolve().parent;root=out.parents[3]
reference=root/'art/references/lanchuan/sdxl_library_style/20261116_133431/reference.png'
paths=[reference,root/'art/references/lanchuan/sdxl_library_style/20261116_133431/explore.png']
paths += [root/p[0] for p in [json.loads((out/f'prompt_v{i}_outputs.json').read_text('utf8')) for i in (1,2)]]
labels=['TARGET: historical image-guided result','BASELINE: historical text-to-image','PROMPT V1: text-to-image','PROMPT V2: text-to-image, weighted subject']
board=Image.new('RGB',(1344,832),'#202621');draw=ImageDraw.Draw(board);cards=[]
for i,(path,label) in enumerate(zip(paths,labels)):
    x=(i%2)*672;y=(i//2)*416
    with Image.open(path) as im:board.paste(im.convert('RGB').resize((672,384)),(x,y+32))
    draw.text((x+10,y+9),label,fill='white')
    link='../../../../'+path.relative_to(root).as_posix()
    cards.append(f'<figure><figcaption>{label}</figcaption><a href="{link}"><img src="{link}"></a></figure>')
board.save(out/'comparison.jpg',quality=94)
(out/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>藏书阁提示词对照</title><style>body{background:#202621;color:#eee;font:17px/1.7 system-ui;margin:30px}a{color:#edca89}.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}figure{margin:0}img{width:100%}</style><h1>藏书阁提示词修改试验</h1><p>本轮两张均为纯文生图，未使用图片输入。SDXL Base、种子2026111602、1344×768、30步、CFG5.5、DPM++ 2M/Karras、denoise=1。目标图为历史参考重绘，不能视为纯文生图基准。点击图片打开PNG原图。</p><div class="grid">'+''.join(cards)+'</div><p><a href="prompt_v1.json">V1实际工作流</a> · <a href="prompt_v2.json">V2实际工作流</a> · <a href="prompt_v1.api.json">V1提示词/API</a> · <a href="prompt_v2.api.json">V2提示词/API</a></p><p>未进行高清处理，未进入拆件或建模，待用户审核。</p>',encoding='utf8')
print(out/'index.html')
