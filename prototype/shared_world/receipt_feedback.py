"""Bounded personal native-rejection receipts. No World or policy import."""
import copy

SCHEMA='personal-receipt-feedback/0.1'
LIMIT=64
VERBS={'cultivate','process','gather','sell','teach','commission','accept','decline',
       'withdraw','wait','continue','cancel'}


def integer(value,low=0):
    if type(value) is not int or not low<=value<2**63:raise ValueError('feedback integer')


def text(value):
    if not isinstance(value,str) or not value.strip() or len(value)>256:raise ValueError('feedback identifier')


def create(actor,world_id,at):
    integer(actor);integer(at);text(world_id)
    return dict(schema=SCHEMA,actor_id=actor,world_id=world_id,covered_since=at,
                history_before='unknown',cursor=0,pruned_through_at=None,records=[])


def validate(ledger,actor,world_id,at):
    integer(actor);integer(at);text(world_id)
    if (not isinstance(ledger,dict) or set(ledger)!= {'schema','actor_id','world_id','covered_since',
        'history_before','cursor','pruned_through_at','records'} or ledger['schema']!=SCHEMA or
        ledger['actor_id']!=actor or ledger['world_id']!=world_id or ledger['history_before']!='unknown'):
        raise ValueError('feedback ledger binding')
    integer(ledger['actor_id']);integer(ledger['covered_since']);integer(ledger['cursor'])
    if ledger['covered_since']>at:raise ValueError('feedback future coverage')
    records=ledger['records']
    if not isinstance(records,list) or len(records)>LIMIT or len(records)!=min(ledger['cursor'],LIMIT):
        raise ValueError('feedback retention/cursor')
    pruned=ledger['pruned_through_at']
    if ledger['cursor']<=LIMIT:
        if pruned is not None:raise ValueError('feedback false truncation')
    else:
        integer(pruned)
        if not ledger['covered_since']<=pruned<=at:raise ValueError('feedback truncation time')
    seen=set();last_at=ledger['covered_since'];last_version=0
    for index,row in enumerate(records,ledger['cursor']-len(records)+1):
        if not isinstance(row,dict) or set(row)!= {'cursor','actor_id','at','known_at','received_after_k_version',
                'reason','verb','target','partner','source_ref'}:raise ValueError('feedback record schema')
        for key in ('cursor','actor_id','at','known_at'):integer(row[key])
        integer(row['received_after_k_version'],1);text(row['reason'])
        if (row['cursor']!=index or row['actor_id']!=actor or
            not ledger['covered_since']<=row['at']<=row['known_at']<=at or
            row['known_at']<last_at or row['received_after_k_version']<last_version or row['verb'] not in VERBS):
            raise ValueError('feedback record chronology/actor')
        for key in ('target','partner'):
            if row[key] is not None:integer(row[key],-1 if key=='target' else 0)
        ref=row['source_ref']
        if (not isinstance(ref,dict) or set(ref)!= {'world_id','namespace','command_id'} or
            ref['world_id']!=world_id or ref['namespace']!='command_receipt'):
            raise ValueError('feedback source binding')
        text(ref['command_id'])
        if ref['command_id'] in seen:raise ValueError('duplicate feedback receipt')
        seen.add(ref['command_id']);last_at=row['known_at'];last_version=row['received_after_k_version']
    if records and pruned is not None and pruned>records[0]['known_at']:raise ValueError('feedback truncation order')
    return ledger


def receive(ledger,actor,command_id,at,k_version,step,receipt,*,partner=None):
    validate(ledger,actor,ledger['world_id'],at);text(command_id);integer(k_version,1)
    if receipt.get('accepted') is not False:raise ValueError('feedback requires actual rejected receipt')
    row=dict(cursor=ledger['cursor']+1,actor_id=actor,at=at,known_at=at,received_after_k_version=k_version,
             reason=receipt['reason'],verb=step['verb'],target=step.get('target'),partner=partner,
             source_ref=dict(world_id=ledger['world_id'],namespace='command_receipt',command_id=command_id))
    for old in ledger['records']:
        if old['source_ref']['command_id']==command_id:
            if {k:v for k,v in row.items() if k!='cursor'}!={k:v for k,v in old.items() if k!='cursor'}:
                raise ValueError('feedback changed receipt')
            return copy.deepcopy(old)
    candidate=copy.deepcopy(ledger);candidate['cursor']+=1;candidate['records'].append(row)
    if len(candidate['records'])>LIMIT:candidate['pruned_through_at']=candidate['records'].pop(0)['known_at']
    validate(candidate,actor,ledger['world_id'],at)
    ledger.clear();ledger.update(candidate)
    return copy.deepcopy(row)
