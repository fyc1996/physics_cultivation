"""Masked on-policy outcomes from a character's later personal observations."""

import numpy as np

from .mind_v5 import read_message
from .mind_v51 import Mind

NAMES=('cash','materials','theory','growth','resolution','delay','progress','failure')


def stock(view):return sum(r['quantity'] for r in view['inventory'] if r['item']=='res.medium_g1')


def resolution(row,social,maps=None):
    proposals,children=maps if maps is not None else (
        {p['id']:p for p in social['proposals']},{p['parent']:p for p in social['proposals'] if p.get('parent')})
    current=row
    if current['status']=='countered' and current.get('proposal') in proposals:current=proposals[current['proposal']]
    while current['status']=='superseded' and current['id'] in children:current=children[current['id']]
    return current


def targets(row,future):
    y=np.zeros(len(NAMES),np.float32);mask=np.zeros(len(NAMES),bool)
    if future is None:return y,mask
    before=row['context']['observation'];after=future['observation']
    if after['at']<before['at'] or future['actor']!=row['actor']:raise ValueError('outcome observation mismatch')
    y[0]=np.clip((after['self']['money']-before['self']['money'])/40,-2,2)
    y[1]=np.clip((stock(after)-stock(before))/4,-2,2)
    y[2]=np.clip((after['continuation']['theory_seconds']-before['continuation']['theory_seconds'])/28800,0,2)
    y[3]=max(0,Mind.progress(after,'growth')-Mind.progress(before,'growth'))
    y[5]=min(2,(after['at']-before['at'])/(7*86400));mask[:]=True
    action=row['action'];verb=action['verb'];receipt=row.get('receipt')
    payload=read_message(action['terms'].get('text')) or {}
    if receipt and receipt['accepted']:
        y[4]=float(verb in ('respond','buy_respond') or payload.get('reply_to') is not None)
        if verb in ('respond','buy_respond') and action['terms'].get('decision')=='counter':y[4]=.25
    objective=row.get('objective') or row.get('mind_decision',{}).get('objective','')
    if objective=='resources.money':y[6]=max(0,min(1,y[0]*4))
    elif objective=='resources.materials':y[6]=max(0,min(1,y[1]))
    elif objective.startswith('learning'):y[6]=min(1,y[2])
    elif objective.startswith('growth'):y[6]=y[3]
    elif objective.startswith('relationships'):y[6]=y[4]
    elif objective.startswith('recovery'):
        y[6]=max(0,(after['self']['mana']-before['self']['mana'])/max(1,before['self']['mana_capacity']))
    y[7]=float(bool(receipt and not receipt['accepted']))
    if receipt and receipt['accepted'] and verb in ('buy_request','propose'):
        rows=after['social']['buy_requests'] if verb=='buy_request' else after['social']['proposals']
        result=next((r for r in rows if r['id']==receipt['reference']),None)
        if result:result=resolution(result,after['social'])
        if result and result['status'] in ('declined','expired'):y[7]=1.
        elif result and result['status']=='accepted':y[7]=0.;y[4]=1.
        else:mask[[0,1,6,7]]=False
    return y,mask
