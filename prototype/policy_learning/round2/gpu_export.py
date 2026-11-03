"""Export actual DirectML-trained weights using the frozen CPU export environment."""
import numpy as np
import torch
from learning import Scorer,NativeScorer,export_model,rows,dump
from experiment import ROOT,encode


def run():
    checkpoint=torch.load(ROOT/'gpu/selected.pt',weights_only=True)
    model=Scorer(checkpoint['hidden']).eval();model.load_state_dict(checkpoint['state_dict'])
    export_model(model,ROOT/'gpu/selected.onnx')
    error=0.;same=0;count=0
    with NativeScorer(ROOT/'gpu/selected.onnx') as native:
        for row in rows('test'):
            x=np.asarray(encode(row['view'],row['candidates']),dtype='float32')
            with torch.no_grad():a=model(torch.from_numpy(x)).numpy()
            b=native.score(x);error=max(error,float(np.abs(a-b).max()));same+=int(a.argmax()==b.argmax());count+=1
    result=dict(source='actual DirectML-trained CPU-serialized checkpoint; exported in CPU torch2.5.1 env',
                max_abs_error=error,actions_identical=same,worlds=count)
    dump(ROOT/'gpu/export.json',result);print(result)


if __name__=='__main__':run()
