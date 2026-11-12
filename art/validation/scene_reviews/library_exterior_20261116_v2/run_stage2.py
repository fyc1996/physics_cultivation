import sys, json, time, uuid, urllib.request, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT/'tools/comfyui'))
from workflow import request_json, write_json
from prepare_scene import prepare
OUT = Path(__file__).resolve().parent
BASE = 'http://127.0.0.1:8188'
PROMPT = ('One complete three-storey Chinese timber scripture library on a quiet mountain teaching terrace. '
 'Exactly three occupied floors, three clear rows of recessed lattice windows. Five bays on the south front, three bays deep. '
 'View northwest from southeast, showing south entrance facade and east side, eye-level mild perspective. '
 'Full building fills left central sixty percent, roof ridge and stone base entirely in frame. '
 'Simple grey tiled hip-and-gable top roof, shallow continuous waist eaves over lower floors, substantial tile thickness. '
 'Dark brown timber columns and beams, pale grey plaster recessed behind framing, central double entrance door. '
 'Blue-grey stone plinth, short front stairs and side access ramp, open worn stone-paved forecourt. '
 'One bent ancient pine on the right southeast edge, branches clear of the building silhouette and doorway. '
 'Sparse bamboo on terrace edge, distant cool rocky mountains, very light distant haze. '
 'Soft bright morning daylight reveals structural connections and material boundaries, restrained scholarly atmosphere, no people.')
config = dict(scene_id=OUT.name,preset='05',seed=2026111621,comfy_reference_name='',reference_image='',render_image='',model_preview='',assembly_preview='',assets=[],
 scene=dict(name='藏书阁外景 · 第二阶段文生场景图',camera='E 东南侧向西北，南正门与东立面',width=1344,height=768,prompt=PROMPT,
 review=['三层实际楼面及五开间是否清晰','整栋轮廓、腰檐和歇山顶是否完整','古松在东南且不遮挡主体','柱梁、门窗、台基和通路是否可信']))

def run(api, ui, stem):
    write_json(OUT/(stem+'.api.json'),api)
    write_json(OUT/(stem+'.json'),ui)
    response=request_json(BASE,'/prompt',json.dumps(dict(prompt=api,client_id=str(uuid.uuid4()),extra_data={'extra_pnginfo':{'workflow':ui}})).encode())
    write_json(OUT/(stem+'_submission.json'),response)
    pid=response['prompt_id']; print('SUBMITTED',pid,flush=True)
    while True:
        history=request_json(BASE,'/history/'+pid).get(pid)
        if history:
            write_json(OUT/(stem+'_history.json'),history)
            if history['status']['status_str']!='success': raise RuntimeError(history['status'])
            break
        time.sleep(5)
    paths=[]
    for value in history['outputs'].values():
        for im in value.get('images',[]):
            query=urllib.parse.urlencode({k:im[k] for k in ('filename','subfolder','type')})
            path=ROOT/'art/references'/OUT.name/im['filename']; path.parent.mkdir(parents=True,exist_ok=True)
            with urllib.request.urlopen(BASE+'/view?'+query,timeout=60) as r: path.write_bytes(r.read())
            paths.append(str(path.relative_to(ROOT)))
    write_json(OUT/(stem+'_outputs.json'),paths)
    print('OUTPUTS',paths,flush=True)
    return paths

if __name__=='__main__':
    configpath=OUT/'stage2_config.json';write_json(configpath,config);prepare(configpath)
    write_json(OUT/'device.json',request_json(BASE,'/system_stats'))
    api=json.loads((OUT/'workflows/lanchuan_explore.api.json').read_text('utf8'))
    ui=json.loads((OUT/'workflows/lanchuan_explore.json').read_text('utf8'))
    paths=run(api,ui,'candidate_a')
    config['render_image']=paths[0];write_json(configpath,config);prepare(configpath)
