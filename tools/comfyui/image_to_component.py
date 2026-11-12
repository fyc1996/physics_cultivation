"""Exercise the installed native Hunyuan graph on an approved single-component image."""
import argparse
import json
from pathlib import Path
import urllib.parse
import urllib.request
from workflow import ROOT, write_json, upload, request_json
from validate_component_generation import execute, RUN, BASE


def main(image, identifier):
    if not identifier.replace('_','').isalnum():
        raise ValueError('Identifier must contain letters, digits or underscores')
    name=upload(BASE,image)
    api={
        '54':{'class_type':'ImageOnlyCheckpointLoader','inputs':{'ckpt_name':'hunyuan_3d_v2.1.safetensors'}},
        '56':{'class_type':'LoadImage','inputs':{'image':name}},
        '51':{'class_type':'CLIPVisionEncode','inputs':{'clip_vision':['54',1],'image':['56',0],'crop':'none'}},
        '80':{'class_type':'Hunyuan3Dv2Conditioning','inputs':{'clip_vision_output':['51',0]}},
        '66':{'class_type':'EmptyLatentHunyuan3Dv2','inputs':{'resolution':1024,'batch_size':1}},
        '70':{'class_type':'ModelSamplingAuraFlow','inputs':{'model':['54',0],'shift':1.0}},
        '3':{'class_type':'KSampler','inputs':{'model':['70',0],'positive':['80',0],'negative':['80',1],
             'latent_image':['66',0],'seed':2026111621,'steps':20,'cfg':5.0,'sampler_name':'euler','scheduler':'normal','denoise':1.0}},
        '61':{'class_type':'VAEDecodeHunyuan3D','inputs':{'samples':['3',0],'vae':['54',2],'num_chunks':8000,'octree_resolution':128}},
        '81':{'class_type':'VoxelToMesh','inputs':{'voxel':['61',0],'algorithm':'surface net','threshold':.6}},
        '82':{'class_type':'SaveGLB','inputs':{'mesh':['81',0],'filename_prefix':'PhysicsCultivation/component_audit_v1/'+identifier}},
    }
    template=Path('D:/AI/ComfyUI-aki-v1.4/user/default/workflows/3d_hunyuan3d_image_to_model.json')
    ui=json.loads(template.read_text(encoding='utf8'))
    values={54:['hunyuan_3d_v2.1.safetensors'],56:[name,'image'],51:['none'],66:[1024,1],
            70:[1.0],3:[2026111621,'fixed',20,5.0,'euler','normal',1.0],61:[8000,128],
            81:['surface net',.6],82:['PhysicsCultivation/component_audit_v1/'+identifier,'']}
    for node in ui['nodes']:
        if node['id'] in values:node['widgets_values']=values[node['id']]
    history=execute(api,identifier+'_hunyuan',ui)
    if history['status']['status_str']!='success':
        print(json.dumps(history['status'],ensure_ascii=False,indent=2),flush=True)
        return False
    outputs=[]
    for output in history['outputs'].values():
        for value in output.values():
            if isinstance(value,list):
                outputs.extend(item for item in value if isinstance(item,dict) and str(item.get('filename','')).lower().endswith('.glb'))
    if not outputs:
        raise RuntimeError('Successful job has no recorded GLB output')
    directory=ROOT/'blender/exports/component_audit_v1/raw'
    directory.mkdir(parents=True,exist_ok=True)
    for index,item in enumerate(outputs):
        params={k:item[k] for k in ('filename','subfolder','type') if k in item}
        params.setdefault('type','output')
        with urllib.request.urlopen(BASE+'/view?'+urllib.parse.urlencode(params),timeout=60) as response:
            data=response.read()
        if data[:4]!=b'glTF':raise RuntimeError('Output is not a binary glTF file')
        path=directory/(identifier+f'_{index}.glb');path.write_bytes(data)
        print('ACTUAL_GLB',path,flush=True)
    return True


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image',type=Path)
    parser.add_argument('identifier')
    args=parser.parse_args()
    raise SystemExit(0 if main(args.image,args.identifier) else 1)
