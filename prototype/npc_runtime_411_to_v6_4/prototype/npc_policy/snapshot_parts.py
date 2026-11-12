"""Content-addressed complete snapshots: bounded chunks, no discarded evidence."""
import gzip
import hashlib
import json
import os
from pathlib import Path

PART_BYTES=8*1024**2
NATIVE_BYTES=32*1024**2
TOTAL_BYTES=512*1024**2
MAX_PARTS=2048


def _raw(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')


def write_parts(directory,data,part_bytes=PART_BYTES,total_bytes=TOTAL_BYTES):
    root=Path(directory);parts=[];total=0
    def put(key,kind,raw):
        nonlocal total
        total+=len(raw)
        if total>total_bytes or len(parts)>=MAX_PARTS:raise ValueError('archive total budget')
        sha=hashlib.sha256(raw).hexdigest();name=f'archive/{sha}.json.gz';file=root/name
        file.parent.mkdir(parents=True,exist_ok=True)
        if not file.exists():
            temp=file.with_suffix('.tmp')
            with temp.open('wb') as f:
                f.write(gzip.compress(raw,compresslevel=1,mtime=0));f.flush();os.fsync(f.fileno())
            os.replace(temp,file)
        parts.append({'key':key,'kind':kind,'file':name,'sha256':sha,'bytes':len(raw)})
    for key,value in data.items():
        kind='mapping' if key=='fact_pages' else 'list' if isinstance(value,list) else 'scalar'
        limit=NATIVE_BYTES if key=='native' else part_bytes
        if kind=='scalar':
            raw=_raw(value)
            if len(raw)>limit:raise ValueError('archive part size: '+key)
            put(key,kind,raw);continue
        items=value.items() if kind=='mapping' else value
        chunk=[];size=2
        for item in items:
            raw=_raw(item)
            if len(raw)+2>limit:raise ValueError('archive part row size: '+key)
            if size+len(raw)+(1 if chunk else 0)>limit:
                put(key,kind,b'['+b','.join(chunk)+b']');chunk=[];size=2
            size+=len(raw)+(1 if chunk else 0);chunk.append(raw)
        put(key,kind,b'['+b','.join(chunk)+b']')
    return {'schema':'npc-policy-snapshot-parts/0.1','parts':parts,'decoded_bytes':total}


def read_parts(directory,manifest):
    root=Path(directory).resolve();data={};seen_scalars=set();total=0
    parts=manifest.get('parts',[])
    if manifest.get('schema')!='npc-policy-snapshot-parts/0.1' or not 0<len(parts)<=MAX_PARTS:
        raise ValueError('archive part manifest')
    for part in parts:
        key,kind=part['key'],part['kind'];limit=NATIVE_BYTES if key=='native' else PART_BYTES
        file=(root/part['file']).resolve()
        if not file.is_relative_to(root/'archive') or not 0<=part['bytes']<=limit:
            raise ValueError('archive part path/size')
        try:
            with gzip.open(file,'rb') as f:raw=f.read(limit+1)
            total+=len(raw)
            if total>TOTAL_BYTES:raise ValueError('archive total budget')
            if len(raw)!=part['bytes'] or hashlib.sha256(raw).hexdigest()!=part['sha256']:
                raise ValueError('archive part digest/size')
            value=json.loads(raw)
        except (OSError,EOFError,json.JSONDecodeError) as e:raise ValueError('archive part unreadable') from e
        if kind=='scalar':
            if key in data:raise ValueError('archive part duplicate scalar')
            data[key]=value;seen_scalars.add(key)
        elif kind in ('mapping','list') and isinstance(value,list) and key not in seen_scalars:
            if kind=='list':
                target=data.setdefault(key,[])
                if not isinstance(target,list):raise ValueError('archive part conflicting kind')
                target.extend(value)
            else:
                target=data.setdefault(key,{})
                if not isinstance(target,dict):raise ValueError('archive part conflicting kind')
                for name,item in value:
                    if name in target:raise ValueError('archive part duplicate mapping key')
                    target[name]=item
        else:raise ValueError('archive part kind')
    if total!=manifest['decoded_bytes']:raise ValueError('archive total mismatch')
    return data
