"""Dependency-free authoring CLI; it never loads data into the game runtime."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
from . import store,render,compare

DEFAULT=Path(__file__).resolve().parents[1]/'content/catalog.sqlite3'


def main(argv=None):
    parser=argparse.ArgumentParser(description='具体设计内容库维护（规则基线独立）')
    parser.add_argument('--db',type=Path,default=DEFAULT)
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('check');sub.add_parser('export')
    listing=sub.add_parser('list');listing.add_argument('--kind',choices=store.KINDS);listing.add_argument('--status',choices=['working','adopted','rejected']);listing.add_argument('--source')
    show=sub.add_parser('show');show.add_argument('id');view=show.add_mutually_exclusive_group();view.add_argument('--adopted',action='store_true');view.add_argument('--snapshot')
    diff=sub.add_parser('diff',help='只读比较内容修订（默认采用版到工作版）');diff.add_argument('id');diff.add_argument('--from',dest='before',default='adopted',help='working / adopted / snapshot:ID');diff.add_argument('--to',dest='after',default='working',help='working / adopted / snapshot:ID')
    source=sub.add_parser('source');source.add_argument('id')
    for cmd in ('history','dependents'):
        p=sub.add_parser(cmd);p.add_argument('id')
    edit=sub.add_parser('edit');edit.add_argument('id');edit.add_argument('--patch',type=Path,required=True);edit.add_argument('--reason',required=True)
    adopt=sub.add_parser('adopt');adopt.add_argument('id');adopt.add_argument('--milestone',required=True);adopt.add_argument('--reason',required=True)
    link=sub.add_parser('link');link.add_argument('id');link.add_argument('role',choices=store.RELATIONS);link.add_argument('target');link.add_argument('--conditions',required=True);link.add_argument('--reason',required=True)
    add=sub.add_parser('add');add.add_argument('id');add.add_argument('kind',choices=store.KINDS);add.add_argument('--name',required=True);add.add_argument('--summary',required=True);add.add_argument('--profile',type=Path,required=True);add.add_argument('--rules',required=True)
    for cmd in ('backup','restore'):
        p=sub.add_parser(cmd);p.add_argument('path',type=Path)
    args=parser.parse_args(argv)
    try:
        if args.command=='export':render.export(args.db)
        elif args.command=='check':
            errors=render.check_outputs(args.db)
            if errors:raise ValueError('; '.join(errors))
            print('Content catalog and exports: OK')
        elif args.command=='backup':render.backup(args.db,args.path)
        elif args.command=='restore':render.restore(args.path,args.db)
        else:
            writing=args.command in {'edit','adopt','link','add'}
            with store.connect(args.db,readonly=not writing) as db:
                if args.command=='list':
                    for row in db.execute('SELECT id FROM entry ORDER BY kind,id'):
                        e=store.get_entry(db,row[0])
                        if args.source and not db.execute('SELECT 1 FROM source_map WHERE entry_id=? AND fragment_id=? UNION SELECT 1 FROM entry_source WHERE revision_id=? AND source_id=?',(e['id'],args.source,e['revision_id'],args.source)).fetchone():continue
                        if (not args.kind or e['kind']==args.kind) and (not args.status or e['status']==args.status):print(e['id'],e['kind'],e['status'],e['name'],sep='\t')
                elif args.command=='show':print(json.dumps(store.get_entry(db,args.id,adopted=args.adopted,snapshot=args.snapshot),ensure_ascii=False,indent=2))
                elif args.command=='diff':print(json.dumps(compare.diff_entry(db,args.id,args.before,args.after),ensure_ascii=False,indent=2))
                elif args.command=='history':print(json.dumps([dict(r) for r in db.execute('SELECT * FROM entry_revision WHERE entry_id=? ORDER BY created_at,id',(args.id,))],ensure_ascii=False,indent=2))
                elif args.command=='dependents':print(json.dumps(store.dependents(db,args.id),ensure_ascii=False,indent=2))
                elif args.command=='source':
                    row=db.execute('SELECT body FROM source_document WHERE id=?',(args.id,)).fetchone() or db.execute('SELECT body FROM source_fragment WHERE id=?',(args.id,)).fetchone()
                    if row is None:raise KeyError(args.id)
                    print(row[0])
                elif args.command=='edit':print(store.edit(db,args.id,json.loads(args.patch.read_text(encoding='utf-8')),args.reason))
                elif args.command=='adopt':print(store.adopt(db,args.id,args.milestone,args.reason))
                elif args.command=='link':print(store.link(db,args.id,args.role,args.target,args.conditions,args.reason))
                elif args.command=='add':
                    values=json.loads(args.profile.read_text(encoding='utf-8'))
                    if not isinstance(values,dict):raise ValueError('profile must be an object')
                    with store.transaction(db):
                        rid=store.add_entry(db,args.id,args.kind,args.name,args.summary,values,args.rules)
                        errors=store.validate(db)
                        if errors:raise ValueError('; '.join(errors))
                    print(rid)
            if writing:render.export(args.db)
        return 0
    except (ValueError,KeyError,OSError,sqlite3.Error) as error:
        print(str(error),file=sys.stderr)
        return 2


if __name__=='__main__':raise SystemExit(main())
