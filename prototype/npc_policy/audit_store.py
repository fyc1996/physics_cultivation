"""Disposable SQLite indexes over original evidence; bounded row caches."""
import json
from pathlib import Path
import re
import sqlite3
import tempfile
import time
from functools import lru_cache


class AuditBudget(RuntimeError):pass


def name(value):
    if not re.fullmatch('[a-z_]+',value):raise ValueError('internal audit table')
    return value


class DiskRows:
    def __init__(self,store,table):self.store,self.table=store,name(table)
    def __len__(self):return self.store.db.execute(f'SELECT count(*) FROM {self.table}').fetchone()[0]
    @lru_cache(maxsize=32)
    def __getitem__(self,index):
        self.store.tick()
        if index<0:index+=len(self)
        row=self.store.db.execute(f'SELECT payload FROM {self.table} WHERE idx=?',(int(index),)).fetchone()
        if row is None:raise IndexError(index)
        return json.loads(row[0])
    def __iter__(self):
        cursor=self.store.db.execute(f'SELECT payload FROM {self.table} ORDER BY idx')
        while True:
            batch=cursor.fetchmany(32)
            if not batch:return
            for (payload,) in batch:
                self.store.tick();yield json.loads(payload)


class RequestIndex:
    def __init__(self,store,rows):self.store,self.rows=store,rows
    def __len__(self):return self.store.db.execute('SELECT count(DISTINCT request_id) FROM decisions').fetchone()[0]
    def get(self,key,default=None):
        row=self.store.db.execute('SELECT idx FROM decisions WHERE request_id=? ORDER BY idx DESC LIMIT 1',(key,)).fetchone()
        return self.rows[row[0]] if row else default
    def __getitem__(self,key):
        value=self.get(key)
        if value is None:raise KeyError(key)
        return value


class DiskMap:
    def __init__(self,store,table,keys_only=False):
        self.store,self.table,self.keys_only=store,name(table),keys_only
        store.db.execute(f'CREATE TABLE {self.table} (key TEXT PRIMARY KEY,payload TEXT)')
    def __contains__(self,key):
        self.store.tick()
        return self.store.db.execute(f'SELECT 1 FROM {self.table} WHERE key=?',(json.dumps(key),)).fetchone() is not None
    def __setitem__(self,key,value):
        self.store.db.execute(f'INSERT OR REPLACE INTO {self.table} VALUES (?,?)',
                              (json.dumps(key),'null' if self.keys_only else json.dumps(value,separators=(',',':'))))
    def get(self,key,default=None):
        self.store.tick()
        row=self.store.db.execute(f'SELECT payload FROM {self.table} WHERE key=?',(json.dumps(key),)).fetchone()
        return json.loads(row[0]) if row else default


class DiskReceiptIndex:
    """Disposable actor/index references; decoded trace payloads stay in DiskRows."""
    def __init__(self,store,rows):
        self.store,self.rows=store,rows
        store.db.execute('CREATE TABLE receipt_references (actor INTEGER,idx INTEGER PRIMARY KEY,partner INTEGER)')
        store.db.execute('CREATE INDEX receipt_actor ON receipt_references(actor,idx)')
    def add(self,actor,index,partner):
        self.store.tick()
        self.store.db.execute('INSERT INTO receipt_references VALUES (?,?,?)',(actor,index,partner))
    def __getitem__(self,actor):
        cursor=self.store.db.execute('SELECT idx,partner FROM receipt_references WHERE actor=? ORDER BY idx',(actor,))
        while True:
            batch=cursor.fetchmany(32)
            if not batch:return
            for index,partner in batch:
                self.store.tick();yield index,self.rows[index],partner


class DiskStore:
    def __init__(self,directory,wall_seconds=1800,rss_check=None,rss_limit=8192*1024**2):
        self.root=Path(directory).resolve();self.temp=tempfile.TemporaryDirectory(prefix='.audit-index-',dir=self.root)
        self.db=sqlite3.connect(str(Path(self.temp.name)/'evidence.sqlite'))
        self.db.execute('PRAGMA cache_size=-8192');self.db.execute('PRAGMA mmap_size=0')
        self.db.execute('PRAGMA synchronous=OFF')  # Rebuildable index, never the evidence authority.
        self.started=time.perf_counter();self.wall_seconds=wall_seconds
        self.rss_check,self.rss_limit=rss_check,rss_limit;self.operations=0
    def tick(self):
        self.operations+=1
        if self.operations%100!=1:return
        if time.perf_counter()-self.started>self.wall_seconds:raise AuditBudget('audit_wall_budget')
        if self.rss_check and self.rss_check()>self.rss_limit:raise AuditBudget('audit_rss_budget')
    def sequence(self,table,rows):
        table=name(table)
        self.db.execute(f'CREATE TABLE {table} (idx INTEGER PRIMARY KEY,request_id TEXT,payload TEXT)')
        def values():
            for i,row in enumerate(rows):
                self.tick();yield i,row.get('request',{}).get('request_id'),json.dumps(row,separators=(',',':'))
        self.db.executemany(f'INSERT INTO {table} VALUES (?,?,?)',values())
        self.db.execute(f'CREATE INDEX {table}_request ON {table}(request_id,idx)');self.db.commit()
        result=DiskRows(self,table)
        if table=='decisions':self.requests=RequestIndex(self,result)
        return result
    def mapping(self,table,keys_only=False):return DiskMap(self,table,keys_only)
    def receipt_index(self,rows):return DiskReceiptIndex(self,rows)
    def __enter__(self):return self
    def __exit__(self,*args):
        self.db.close()
        target=Path(self.temp.name).resolve()
        if not target.is_relative_to(self.root):raise ValueError('audit cleanup outside run')
        self.temp.cleanup()
