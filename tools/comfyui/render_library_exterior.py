"""Render a model-guided library concept and retain the complete ComfyUI run."""
import datetime
import json
from pathlib import Path
import time
import urllib.parse
import urllib.request
import uuid

from workflow import Graph, SPECS, ROOT, CHECKPOINT, VAE, upload, request_json, write_json

BASE = 'http://127.0.0.1:8188'
REVIEW = ROOT / 'art/validation/library_exterior_v1'
OUTPUT = ROOT / 'art/references/library_exterior_v1'
INPUT = ROOT / 'blender/previews/scripture_library_exterior_v1/exterior_three_quarter.png'
SPECS.update({
    'UpscaleModelLoader': ([], ['UPSCALE_MODEL'], ['model_name']),
    'ImageUpscaleWithModel': ([('upscale_model','UPSCALE_MODEL'),('image','IMAGE')], ['IMAGE'], []),
})


def main():
    info = request_json(BASE, '/object_info')
    for kind in ('UpscaleModelLoader','ImageUpscaleWithModel','KSampler'):
        if kind not in info:
            raise RuntimeError('Missing node: '+kind)
    write_json(REVIEW/'comfy_device.json', request_json(BASE, '/system_stats'))
    input_name = upload(BASE, INPUT)
    graph = Graph()
    loader = graph.add('CheckpointLoaderSimple','SDXL Base',(0,0),{'ckpt_name':CHECKPOINT})
    vae = graph.add('VAELoader','SDXL fp16 fix',(0,200),{'vae_name':VAE})
    image = graph.add('LoadImage','Actual Blender geometry reference',(0,400),{'image':input_name},size=(320,400))
    scale = graph.add('ImageScaleToTotalPixels','1.4MP refinement',(0,860),
                      dict(upscale_method='lanczos',megapixels=1.4,resolution_steps=8),{'image':(image,0)})
    size = graph.add('GetImageSize','Automatic conditioning size',(0,1080),{}, {'image':(scale,0)})
    dimensions = {key:(size,slot) for key,slot in [('width',0),('height',1),('target_width',0),('target_height',1)]}
    positive = ('A single three-storey Chinese scripture library, isolated full building exterior, '
                'same precise building silhouette and five structural bays as the input. Three inhabited floors, '
                'three charcoal grey clay tiled hip roofs with thick eaves, visible timber brackets and square columns, '
                'recessed lattice windows and a central double door, shallow stone plinth and broad entrance steps. '
                'Semi-realistic Chinese cultivation game asset, weathered dark brown timber, muted grey lime plaster, '
                'blue grey cut stone, subtle authentic wear, soft bright morning daylight, readable architectural structure, '
                'quiet dignified academy, complete unobstructed silhouette, neutral muted background.')
    negative = ('extra floors, extra towers, pagoda spire, floating architecture, castle, gold palace, '
                'red palace, trees obscuring the facade, fog, people, text, watermark, cartoon, anime, '
                'flat illustration, plastic wood, melted beams, warped windows, neon, excessive bloom, blur')
    conditioning=[]
    for title,text,y in [('Architectural style',positive,0),('Excluded defects',negative,540)]:
        conditioning.append(graph.add('CLIPTextEncodeSDXL',title,(420,y),
            dict(width=1280,height=1152,crop_w=0,crop_h=0,target_width=1280,target_height=1152,
                 text_g=text,text_l=text), {'clip':(loader,1),**dimensions},size=(550,470)))
    tile=dict(tile_size=512,overlap=64,temporal_size=64,temporal_overlap=8)
    latent=graph.add('VAEEncodeTiled','Geometry encoding',(420,1080),tile,{'pixels':(scale,0),'vae':(vae,0)})
    sampler=graph.add('KSampler','Low-denoise exterior refinement',(1060,0),
        dict(seed=2026111617,steps=24,cfg=4.5,sampler_name='dpmpp_2m',scheduler='karras',denoise=.20),
        {'model':(loader,0),'positive':(conditioning[0],0),'negative':(conditioning[1],0),
         'latent_image':(latent,0)},size=(330,330))
    decoded=graph.add('VAEDecodeTiled','Decode',(1450,0),tile,{'samples':(sampler,0),'vae':(vae,0)})
    graph.add('SaveImage','Retain diffusion output',(1810,0),
              {'filename_prefix':'PhysicsCultivation/library_exterior_v1/refined'}, {'images':(decoded,0)})
    upmodel=graph.add('UpscaleModelLoader','RealESRGAN x2',(1450,400),{'model_name':'RealESRGAN_x2.pth'})
    upimage=graph.add('ImageUpscaleWithModel','Super resolution',(1810,400),{},
                      {'upscale_model':(upmodel,0),'image':(decoded,0)})
    graph.add('SaveImage','Final high-resolution PNG',(2200,400),
              {'filename_prefix':'PhysicsCultivation/library_exterior_v1/exterior_hd'}, {'images':(upimage,0)})
    ui=graph.ui('Library exterior: actual mesh guidance, low-denoise style refinement, then learned x2 upscale. '
                'AI image and actual mesh renders are reviewed separately. Hidden structure is an authored estimate.',
                '05','library_exterior')
    write_json(REVIEW/'exterior.api.json',graph.api)
    write_json(REVIEW/'exterior.json',ui)
    payload=dict(prompt=graph.api,client_id=str(uuid.uuid4()),extra_data={'extra_pnginfo':{'workflow':ui}})
    response=request_json(BASE,'/prompt',json.dumps(payload).encode())
    write_json(REVIEW/'submission.json',response)
    pid=response['prompt_id']
    print('SUBMITTED',pid,flush=True)
    started=time.monotonic()
    while True:
        history=request_json(BASE,'/history/'+pid).get(pid)
        if history:
            write_json(REVIEW/'comfy_history.json',history)
            if history['status']['status_str']!='success':
                raise RuntimeError(history['status'])
            break
        time.sleep(5)
    OUTPUT.mkdir(parents=True,exist_ok=True)
    outputs=[]
    for node,out in history['outputs'].items():
        for im in out.get('images',[]):
            query=urllib.parse.urlencode({k:im[k] for k in ('filename','subfolder','type')})
            with urllib.request.urlopen(BASE+'/view?'+query,timeout=40) as response:
                data=response.read()
            path=OUTPUT/Path(im['filename']).name
            path.write_bytes(data)
            outputs.append(str(path.relative_to(ROOT)))
    write_json(REVIEW/'render_run.json',dict(prompt_id=pid,outputs=outputs,
        input_image=str(INPUT.relative_to(ROOT)),seconds=round(time.monotonic()-started,2),
        method='Blender geometry guidance + SDXL denoise 0.20 + RealESRGAN x2',
        reviewed=False,completed_at=datetime.datetime.now().astimezone().isoformat()))
    print('GENERATED',outputs,flush=True)


if __name__=='__main__':
    main()
