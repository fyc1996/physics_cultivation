"""Validated immutable checkpoint generations and an atomic latest pointer."""
import hashlib
import json
import os
import gzip
from itertools import islice
from pathlib import Path


def atomic_text(path,text):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+'.tmp')
    with temp.open('w',encoding='utf-8',newline='\n') as f:
        f.write(text);f.flush();os.fsync(f.fileno())
    os.replace(temp,path)


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(row):return json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n'


def verify_prefixes(directory,meta):
    if not meta.get('evidence_sha256'):raise ValueError('evidence prefix has no committed digests; legacy checkpoint')
    for label,countkey in (('decisions','decisions'),('execution','traces'),('native_calls','calls')):
        h=hashlib.sha256();n=0
        try:
            with gzip.open(Path(directory)/(label+'.jsonl.gz'),'rt',encoding='utf-8') as f:
                for line in islice(f,meta['counts'][countkey]):
                    h.update(canonical(json.loads(line)).encode('utf-8'));n+=1
        except (OSError,EOFError,ValueError) as e:raise ValueError('evidence prefix is incomplete: '+label) from e
        if n!=meta['counts'][countkey] or h.hexdigest()!=meta['evidence_sha256'][label]:
            raise ValueError('evidence prefix digest mismatch: '+label)


def read_checkpoint(directory):
    directory=Path(directory).resolve()
    meta=json.loads((directory/'checkpoint.latest.json').read_text(encoding='utf-8'))
    if meta['schema'] not in ('npc-policy-checkpoint/0.1','npc-policy-checkpoint/0.2'):raise ValueError('checkpoint version')
    file=(directory/meta['file']).resolve()
    if not file.is_relative_to(directory) or digest(file)!=meta['sha256']:
        raise ValueError('checkpoint path/digest')
    snapshot=file.read_text(encoding='utf-8')
    if meta.get('snapshot_format')=='parts/0.1':
        from .snapshot_parts import read_parts
        snapshot=read_parts(directory,json.loads(snapshot))
    return meta,snapshot


def write_checkpoint(directory,sim,configuration,identity,counts,reevaluate_at,evidence_sha256,execution_bindings,backend_class):
    from simulation import Simulation
    from native import NativeWorld
    directory=Path(directory)
    from .snapshot_parts import write_parts,read_parts
    bundle=write_parts(directory,sim.snapshot_data(include_diagnostics=False))
    snapshot=json.dumps(bundle,ensure_ascii=False,separators=(',',':'))
    restored=read_parts(directory,bundle)
    probe=NativeWorld(2,1,1)
    try:
        check=Simulation(probe,None)
        check.load_data(restored)  # Validate every decoded binding and native readback.
        if probe.state()!=sim.world.state():raise ValueError('checkpoint native readback mismatch')
    finally:probe.close()
    sha=hashlib.sha256(snapshot.encode('utf-8')).hexdigest()
    relative=f'checkpoints/round-{sim.round}-{sha[:16]}.json'
    atomic_text(directory/relative,snapshot)
    meta={'schema':'npc-policy-checkpoint/0.2','snapshot_format':'parts/0.1','file':relative,'sha256':sha,
          'round':sim.round,'world_at':sim.world.state()['now'],
          'configuration':configuration,'backend_identity':identity,
          'counts':counts,'reevaluate_at':reevaluate_at,'evidence_sha256':evidence_sha256,
          'execution_bindings':execution_bindings,'backend_class':backend_class}
    # The pointer never references a partial generation. The public alias is
    # replaceable; recovery uses the immutable generation and verified pointer.
    atomic_text(directory/'checkpoint.latest.json',json.dumps(meta,ensure_ascii=False,indent=2))
    atomic_text(directory/'world.save.json',snapshot)
    return meta
