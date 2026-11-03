"""Export actual trained checkpoints, binding exact model/features/data versions."""
import argparse
import json
from pathlib import Path

import numpy as np
import torch

from .model import CandidateScorer
from .contracts import PolicyManifest
from .dataset import dump,sha
from .feature_registry import spec_for,FEEDBACK_SCHEMA
from .feedback import CONTEXT_SCHEMA


def export_checkpoint(checkpoint_path,dataset,output):
    checkpoint_path=Path(checkpoint_path);dataset=Path(dataset);output=Path(output)
    if output.exists() and any(output.iterdir()):raise ValueError('export output exists')
    output.mkdir(parents=True,exist_ok=True)
    checkpoint=torch.load(checkpoint_path,map_location='cpu',weights_only=True)
    run=json.loads((checkpoint_path.parent/'run.json').read_text(encoding='utf-8'))
    experiments=json.loads((checkpoint_path.parent/'experiments.json').read_text(encoding='utf-8'))
    if not any(e['checkpoint_sha256']==sha(checkpoint_path) for e in experiments):
        raise ValueError('checkpoint not in recorded experiments')
    spec=spec_for(checkpoint['feature_schema'])
    if checkpoint['feature_sha256']!=spec['sha256']:raise ValueError('checkpoint feature digest')
    if checkpoint['dataset_manifest_sha256']!=sha(dataset/'manifest.json'):raise ValueError('checkpoint dataset digest')
    model=CandidateScorer(checkpoint['width'],checkpoint['hidden']).eval()
    model.load_state_dict(checkpoint['state_dict'])
    sample=torch.zeros((3,checkpoint['width']),dtype=torch.float32)
    torch.onnx.export(model,sample,str(output/'policy.onnx'),input_names=['features'],output_names=['scores'],
                      dynamic_axes={'features':{0:'rows'},'scores':{0:'rows'}},opset_version=17,dynamo=False)
    raw=json.loads((dataset/'manifest.json').read_text(encoding='utf-8'))
    base=PolicyManifest.from_dict(raw['policy_manifest']).to_dict()
    base.update(model_id=checkpoint_path.stem,model_sha256=sha(output/'policy.onnx'))
    metadata={'schema':'npc-policy-deployment/0.1','policy_manifest':base,'feature_sha256':spec['sha256'],
              'model_file':'policy.onnx','checkpoint_sha256':sha(checkpoint_path),
              'dataset_manifest_sha256':sha(dataset/'manifest.json'),'trained_device':run['actual_device'],
              'training_fallback':run['fallback'],
              'training_run_manifest':str(checkpoint_path.parent/'run.json')}
    if checkpoint['feature_schema']==FEEDBACK_SCHEMA:metadata['feedback_context_schema']=CONTEXT_SCHEMA
    dump(output/'manifest.json',metadata)
    with np.load(dataset/'validation.npz') as cache:
        x=cache['x'][:32].reshape((-1,checkpoint['width']))
    with torch.no_grad():scores=model(torch.from_numpy(x)).numpy()
    np.savez_compressed(output/'parity.npz',x=x,scores=scores)
    return metadata


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--checkpoint',required=True);p.add_argument('--dataset',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();export_checkpoint(a.checkpoint,a.dataset,a.output)
