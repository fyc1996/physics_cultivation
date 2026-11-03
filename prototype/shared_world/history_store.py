"""Typed immutable history segments for the N1 vertical slice.

Single writer, atomic published head, bounded JSON. The in-memory lookup index
is derived from the manifest; a missing payload is never interpreted as absence.
This does not replace the policy checkpoint or its independent replay audit.
"""
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import uuid


MAX_BYTES=8*1024*1024
MAX_ROWS=4096
MAX_TRANSACTION_BYTES=64*1024*1024
NAMESPACES={'event','command','offer','goal','checkpoint'}


class HistoryUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class RecordKey:
    world_id:str
    namespace:str
    record_id:int

    def __post_init__(self):
        if (not isinstance(self.world_id,str) or not 0<len(self.world_id)<=128 or
            not isinstance(self.namespace,str) or self.namespace not in NAMESPACES or type(self.record_id) is not int or
            not 0<=self.record_id<2**63):
            raise ValueError('history identity')


@dataclass(frozen=True)
class SegmentRef:
    segment_digest:str
    ordinal:int


@dataclass(frozen=True)
class Lookup:
    status:str
    record:dict|None=None
    reason:str|None=None


def encoded(value):
    def check(item):
        if isinstance(item,dict):
            for key,child in item.items():
                if not isinstance(key,str):raise ValueError('history attributes require string keys')
                check(child)
        elif isinstance(item,list):
            for child in item:check(child)
        elif item is not None and type(item) not in (str,int,float,bool):
            raise ValueError('history attributes require JSON values')
    check(value)
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid_digest(value):
    return isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value) is not None


class HistoryStore:
    def __init__(self,directory,world_id):
        RecordKey(world_id,'event',0)
        self.directory=Path(directory)
        self.world_id=world_id
        self.directory.mkdir(parents=True,exist_ok=True)
        self.head_digest=None
        self.manifest={'schema':'shared-history-manifest/0.1','world_id':world_id,
                       'generation':0,'parent':None,'segments':[]}
        self.locations={}
        self.cache=OrderedDict()
        head=self.directory/'head.json'
        if not head.exists() and any(self.directory.iterdir()):
            raise HistoryUnavailable('history head missing from nonempty archive; explicit recovery required')
        if head.exists():
            pointer=self._read_json(head)
            sha=pointer.get('manifest')
            if not valid_digest(sha):raise HistoryUnavailable('invalid history head')
            data=self._read_bytes(self.directory/'manifests'/(sha+'.json'))
            if digest(data)!=sha:raise HistoryUnavailable('history manifest digest')
            try:self.manifest=json.loads(data)
            except (ValueError,UnicodeError) as error:
                raise HistoryUnavailable('invalid history manifest JSON') from error
            self.head_digest=sha
        self.locations=self._index_for(self.manifest)

    @staticmethod
    def _read_bytes(path):
        try:
            with path.open('rb') as stream:
                data=stream.read(MAX_BYTES+1)
            if len(data)>MAX_BYTES:raise HistoryUnavailable('history file limit')
            return data
        except OSError as error:
            raise HistoryUnavailable('history file unavailable') from error

    @classmethod
    def _read_json(cls,path):
        try:
            value=json.loads(cls._read_bytes(path))
            if not isinstance(value,dict):raise ValueError('JSON object required')
            return value
        except (ValueError,UnicodeError) as error:raise HistoryUnavailable('invalid history JSON') from error

    def _index_for(self,m):
        locations={}
        if not isinstance(m,dict):raise HistoryUnavailable('history manifest object')
        if (m.get('schema')!='shared-history-manifest/0.1' or m.get('world_id')!=self.world_id or
            type(m.get('generation')) is not int or m['generation']<0 or
            (m.get('parent') is not None and not valid_digest(m['parent'])) or
            not isinstance(m.get('segments'),list)):
            raise HistoryUnavailable('history manifest binding')
        for segment in m['segments']:
            if (not isinstance(segment,dict) or not valid_digest(segment.get('sha256')) or type(segment.get('bytes')) is not int or
                not 0<segment['bytes']<=MAX_BYTES or not isinstance(segment.get('keys'),list) or
                not 0<len(segment['keys'])<=MAX_ROWS):
                raise HistoryUnavailable('history segment reference')
            for ordinal,pair in enumerate(segment['keys']):
                try:
                    namespace,record_id=pair
                    key=RecordKey(self.world_id,namespace,record_id)
                except (ValueError,TypeError) as error:
                    raise HistoryUnavailable('history index key') from error
                if key in locations:raise HistoryUnavailable('duplicate history key')
                locations[key]=(SegmentRef(segment['sha256'],ordinal),segment)
        return locations

    def locate(self,key):
        if key.world_id!=self.world_id:raise ValueError('cross-world history key')
        item=self.locations.get(key)
        return item[0] if item else None

    def lookup(self,key):
        locator=self.locate(key)
        if locator is None:return Lookup('not_found')
        ref=self.locations[key][1]
        try:
            # Cached decoded data never bypasses checking that authority exists.
            data=self._read_bytes(self.directory/'segments'/(locator.segment_digest+'.json'))
            if len(data)!=ref['bytes'] or digest(data)!=locator.segment_digest:
                raise HistoryUnavailable('history segment digest')
            if locator.segment_digest in self.cache:
                rows=self.cache.pop(locator.segment_digest)
            else:
                rows=json.loads(data)
                if not isinstance(rows,list) or len(rows)!=len(ref['keys']):
                    raise HistoryUnavailable('history segment shape')
                for row,pair in zip(rows,ref['keys']):
                    if not isinstance(row,dict) or row.get('key')!=pair or not isinstance(row.get('value'),dict):
                        raise HistoryUnavailable('history record binding')
            self.cache[locator.segment_digest]=rows
            while len(self.cache)>4:self.cache.popitem(last=False)
            # A caller cannot mutate authority or another reader's result.
            record=json.loads(encoded(rows[locator.ordinal]['value']))
            return Lookup('found',record)
        except (HistoryUnavailable,ValueError,UnicodeError,TypeError,KeyError,IndexError) as error:
            return Lookup('unavailable',reason=str(error))

    def verify_published_segments(self):
        """Verify each currently referenced payload once before execution."""
        for segment in self.manifest['segments']:
            namespace,record_id=segment['keys'][0]
            result=self.lookup(RecordKey(self.world_id,namespace,record_id))
            if result.status!='found':raise HistoryUnavailable('published history segment unavailable')

    @contextmanager
    def transaction(self):
        transaction=_Transaction(self)
        yield transaction
        self._publish(transaction.rows)

    def _immutable_file(self,folder,sha,data):
        directory=self.directory/folder
        directory.mkdir(exist_ok=True)
        target=directory/(sha+'.json')
        if target.exists():
            if self._read_bytes(target)!=data:raise HistoryUnavailable('immutable file conflict')
            return
        self._atomic(target,data)

    @staticmethod
    def _atomic(target,data):
        temporary=target.with_name(target.name+'.'+uuid.uuid4().hex+'.tmp')
        try:
            with temporary.open('xb') as stream:
                stream.write(data);stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,target)
        finally:
            if temporary.exists():temporary.unlink()

    def _publish(self,rows):
        if not rows:return
        head=self.directory/'head.json'
        current=self._read_json(head)['manifest'] if head.exists() else None
        if current!=self.head_digest:raise HistoryUnavailable('stale history writer; reopen before append')
        references=list(self.manifest['segments'])
        batch=[]
        batch_bytes=2
        def seal():
            if not batch:return
            data=encoded(batch);sha=digest(data)
            self._immutable_file('segments',sha,data)
            references.append(dict(sha256=sha,bytes=len(data),keys=[r['key'] for r in batch]))
        for row in rows:
            row_bytes=len(encoded(row))
            if row_bytes+2>MAX_BYTES:raise ValueError('history record limit')
            if batch and (len(batch)>=MAX_ROWS or batch_bytes+1+row_bytes>MAX_BYTES):
                seal();batch=[];batch_bytes=2
            batch_bytes+=row_bytes+(1 if batch else 0)
            batch.append(row)
        seal()
        manifest=dict(self.manifest,generation=self.manifest['generation']+1,parent=self.head_digest,segments=references)
        data=encoded(manifest)
        if len(data)>MAX_BYTES:raise ValueError('history manifest limit')
        sha=digest(data)
        locations=self._index_for(manifest)
        self._immutable_file('manifests',sha,data)
        self._atomic(head,encoded({'manifest':sha}))
        self.manifest=manifest;self.head_digest=sha;self.locations=locations


class _Transaction:
    def __init__(self,store):
        self.store=store
        self.rows=[]
        self.pending={}
        self.bytes=0

    def append(self,key,record):
        if not isinstance(record,dict):raise ValueError('history record must be object')
        data=encoded(record)
        if self.bytes+len(data)>MAX_TRANSACTION_BYTES:raise ValueError('history transaction limit')
        locator=self.store.locate(key)
        if key in self.pending:
            if self.pending[key]!=data:raise ValueError('history identity reused')
            return key
        if locator:
            old=self.store.lookup(key)
            if old.status!='found':raise HistoryUnavailable('old record unavailable; cannot reuse identity')
            if encoded(old.record)!=data:raise ValueError('history identity reused')
            return key
        self.rows.append({'key':[key.namespace,key.record_id],'value':json.loads(data)})
        self.pending[key]=data
        self.bytes+=len(data)
        return key


class JournaledWorld:
    """Small N1 crash-boundary adapter around the real native authority.

    It intentionally retains SHARED 3 full checkpoints per step for a bounded
    vertical example. It is not the large-world runner or the N2 delta format.
    """
    def __init__(self,directory,world_id,*,native_dll,count=8,seed=37,scarcity=1):
        from native import NativeWorld
        self.store=HistoryStore(directory,world_id)
        self.store.verify_published_segments()
        self.world=NativeWorld(count,seed,scarcity,dll_path=native_dll)
        self.commands={}
        try:
            checkpoints=sorted((k for k in self.store.locations if k.namespace=='checkpoint'),key=lambda k:k.record_id)
            self.checkpoint_next=checkpoints[-1].record_id+1 if checkpoints else 0
            self.command_next=0
            self.event_cursor=0
            if checkpoints:
                record=self._require(checkpoints[-1])
                self.world.restore(record['native'])
                self.event_cursor=record['events_up_to']
                for key in self.store.locations:
                    if key.namespace=='command':
                        command=self._require(key)
                        if command['native_id'] in self.commands:raise HistoryUnavailable('duplicate native command identity')
                        self.commands[command['native_id']]=key
                        self.command_next=max(self.command_next,key.record_id+1)
                self.world.seal_history()
            elif self.store.locations:
                raise HistoryUnavailable('world journal checkpoint missing')
            else:
                self._commit(self.world.dump())
        except BaseException:
            self.world.close()
            raise

    def _require(self,key):
        result=self.store.lookup(key)
        if result.status!='found':raise HistoryUnavailable('required journal reference unavailable')
        return result.record

    def _commit(self,before,command=None):
        try:
            state=self.world.state()
            snapshot=self.world.dump()
            cursor=state['events'][-1]['sequence'] if state['events'] else 0
            key=RecordKey(self.store.world_id,'checkpoint',self.checkpoint_next)
            with self.store.transaction() as tx:
                for event in state['events']:
                    if event['sequence']>self.event_cursor:
                        tx.append(RecordKey(self.store.world_id,'event',event['sequence']),event)
                if command:
                    command_key=RecordKey(self.store.world_id,'command',self.command_next)
                    tx.append(command_key,command)
                tx.append(key,{'native':snapshot,'events_up_to':cursor})
        except BaseException:
            self.world.restore(before)
            raise
        self.event_cursor=cursor
        self.checkpoint_next+=1
        if command:
            self.commands[command['native_id']]=command_key
            self.command_next+=1

    def command(self,cid,actor,verb,**kwargs):
        before=self.world.dump()
        receipt=self.world.command(cid,actor,verb,**kwargs)
        if cid not in self.commands:
            self._commit(before,dict(native_id=cid,actor=actor,verb=verb,arguments=kwargs,receipt=receipt))
        return receipt

    def advance(self,seconds):
        before=self.world.dump()
        self.world.advance(seconds)
        self._commit(before)

    def close(self):
        self.world.close()
