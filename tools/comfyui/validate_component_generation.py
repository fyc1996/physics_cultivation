"""Generate one component image, then exercise the installed Hunyuan image-to-3D backend."""
import json
import argparse
from pathlib import Path
import time
import urllib.request
import urllib.parse
from workflow import ROOT, request_json, write_json, upload
from component_checks import inspect_image

BASE='http://127.0.0.1:8188'
RUN=ROOT/'art/validation/component_audit_v1'
REFERENCE=ROOT/'art/references/component_audit_v1'


def execute(api, name, ui=None):
    write_json(RUN/(name+'.api.json'),api)
    payload={'prompt':api}
    if ui:
        write_json(RUN/(name+'.json'),ui)
        payload['extra_data']={'extra_pnginfo':{'workflow':ui}}
    response=request_json(BASE,'/prompt',json.dumps(payload).encode())
    write_json(RUN/(name+'_submission.json'),response)
    print('SUBMITTED',name,response['prompt_id'],flush=True)
    while True:
        result=request_json(BASE,'/history/'+response['prompt_id']).get(response['prompt_id'])
        if result:
            write_json(RUN/(name+'_history.json'),result)
            return result
        time.sleep(5)


def download(item, destination):
    params={key:item[key] for key in ('filename','subfolder','type') if key in item}
    params.setdefault('type','output')
    with urllib.request.urlopen(BASE+'/view?'+urllib.parse.urlencode(params),timeout=40) as response:
        destination.write_bytes(response.read())


def main(correction=0, component='plinth'):
    RUN.mkdir(parents=True,exist_ok=True)
    REFERENCE.mkdir(parents=True,exist_ok=True)
    write_json(RUN/'device.json',request_json(BASE,'/system_stats'))
    request_json(BASE,'/object_info')
    request_json(BASE,'/queue')
    api=json.loads((ROOT/'tools/comfyui/workflows/lanchuan_explore.api.json').read_text(encoding='utf8'))
    prompt=('A single square carved stone column base, one standalone architectural component, '
            'a low square stepped sandstone plinth with a circular raised socket at the top, '
            'clearly visible top front and right faces, isolated centered on a plain white background, '
            'orthographic three quarter product view, complete unobstructed silhouette, '
            'weathered blue grey stone, subtle restrained Chinese traditional relief, '
            'semi realistic Chinese cultivation architecture asset, neutral even lighting, '
            'sharp readable edges and surface planes, no column attached.')
    negative='building, pillar, multiple objects, scenery, vegetation, hands, people, fog, text, collage, blur, neon, golden ornament'
    if correction:
        prompt=('One single low square grey stone block, squat rectangular solid, much wider than tall, '
                'a standalone square foundation stone, flat broad top with a shallow round indentation, '
                'one stepped bottom edge, weathered blue grey stone, minimal Chinese traditional carving, '
                'isolated entire object centered on a clean white background, three quarter product view, '
                'soft neutral light, clearly visible top and two sides, game asset reference.')
        negative+=' , tall, vertical, columns, pillars, archway, roof, cornice, wall, several objects, pair, tower'
    if correction == 2:
        prompt=('One single thin square grey stone paving slab lying flat horizontally, '
                'one low flat rectangular solid with softly bevelled edges, broad smooth flat top, '
                'very thin sides, width five times its height, isolated full object on a plain pale background, '
                'three quarter product photograph, clearly visible top and two short sides, '
                'blue grey sandstone, subtle natural grain, even studio light, a simple stone base game asset.')
        negative+=' , cube, box, tall block, maze, grooves, lettering, sculpture, pedestal stack'
    if component == 'column':
        prompt=('A single plain round dark brown wooden post standing upright, one solid cylindrical timber pole '
                'with a flat circular top and flat circular bottom, complete pole visible with generous margin, '
                'subtle old natural wood grain, no attached parts, isolated on a plain light grey studio background, '
                'three quarter product photograph, even clear lighting, one object.')
        negative='multiple posts, building, roof, capital, stone base, branches, tree, carved statue, people, text, collage, blur'
    elif component == 'beam':
        prompt=('One solitary straight rectangular timber beam, one long solid piece of brown wood lying horizontally '
                'at a slight diagonal, visible square end grain and two long faces, clean bevelled edges, '
                'subtle weathered wood grain, entire object with margin, isolated on plain light grey background, '
                'studio product photograph, simple solid geometry, one object.')
        negative='stack, pile, multiple objects, floor, wall, building, roof, branches, sculpture, people, text, collage, blur'
    for key,text in [('3',prompt),('4',negative)]:
        api[key]['inputs'].update(width=768,height=768,target_width=768,target_height=768,text_g=text,text_l=text)
    api['5']['inputs'].update(width=768,height=768)
    api['6']['inputs'].update(steps=24,seed=2026111621)
    api['8']['inputs']['filename_prefix']='PhysicsCultivation/component_audit_v1/plinth_reference'
    suffix=('_r'+str(correction)) if correction else ''
    history=execute(api,component+'_image'+suffix)
    if history['status']['status_str']!='success':
        raise RuntimeError(history['status'])
    image=REFERENCE/(component+suffix+'.png')
    download(history['outputs']['8']['images'][0],image)
    write_json(RUN/(component+'_image_check'+suffix+'.json'),inspect_image(image))
    print('IMAGE_READY',image,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--correction',type=int,choices=(0,1,2),default=0)
    parser.add_argument('--component',choices=('plinth','column','beam'),default='plinth')
    args=parser.parse_args()
    main(args.correction,args.component)
