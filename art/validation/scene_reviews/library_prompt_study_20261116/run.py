import sys, json
from pathlib import Path
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[3]
sys.path.insert(0,str(ROOT/'art/validation/scene_reviews/library_exterior_20261116_v2'))
import run_stage2 as runner
runner.OUT=OUT
from workflow import write_json
source=ROOT/'art/validation/sdxl_library_style/20261116_133431'
api=json.loads((source/'lanchuan_explore.api.json').read_text('utf8'))
ui=json.loads((source/'lanchuan_explore.json').read_text('utf8'))
global_text=('A sunlit mountain academy courtyard, handcrafted semi-realistic 3D game environment. '
 'On the left, a tall three-storey timber scripture pavilion rises above a rocky terrace, three stacked windowed floors under sweeping charcoal tiled eaves. '
 'At center-right, an ancient pine bends sideways over winding stone steps. A modest single-storey teaching hall rests farther right. '
 'Warm brown timber against cool blue-grey cliffs, clear mountain daylight, quiet scholarly life.')
local_text=('Courtyard-height three-quarter view toward the northwest. The library is a compact rectangular wooden tower, '
 'five facade bays with deep lattice windows on each of three floors, exposed square posts and beams, thick grey tiled eaves. '
 'Foreground worn stone steps climb between planted rock terraces to the library doorway. '
 'A twisted pine trunk carries broad horizontal needle branches, a few small robed scholars establish scale. '
 'Soft warm sunlight, green shrubs and sparse flowers, distant pale mountains.')
negative=('single-storey library, sprawling main building, twin towers, repeated pagodas, distant aerial panorama, '
 'tiny main building, cropped roof, giant foreground tree hiding building, dark storm clouds, monochrome, '
 'heavy fog, anime, cartoon, flat painting, photography, plastic materials, neon, excessive gold, '
 'melted beams, text, signage, watermark, border, collage')
for nid,node in api.items():
    kind=node['class_type']; inp=node['inputs']
    un=next(n for n in ui['nodes'] if str(n['id'])==nid)
    if kind=='CLIPTextEncodeSDXL':
        positive=node['_meta']['title'].startswith('03')
        inp['text_g']=global_text if positive else negative
        inp['text_l']=local_text if positive else negative
        un['widgets_values'][-2:]=[inp['text_g'],inp['text_l']]
    if kind=='SaveImage':
        inp['filename_prefix']='PhysicsCultivation/scenes/'+OUT.name+'/prompt_v1'
        un['widgets_values'][0]=inp['filename_prefix']
write_json(OUT/'brief.json',dict(method='text-to-image; attached reference viewed only, not used as image input',seed=2026111602,global_text=global_text,local_text=local_text,negative=negative,baseline=str(source/'lanchuan_explore.api.json')))
if __name__=='__main__': runner.run(api,ui,'prompt_v1')
