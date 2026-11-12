"""Immediate own-action observations and separately masked future state values.

Future values are on-policy associations, never counterfactual causal labels.
"""
import numpy as np
from . import goals_v53 as goals

NAMES=('cash','materials','theory','growth','resolution','delay','progress','failure',
       'practice','control','future_progress','future_practice','future_control')


def immediate(row,post):
    y=np.zeros(len(NAMES),np.float32);mask=np.zeros(len(NAMES),bool)
    if post is None:return y,mask
    before=row['context']['observation'];after=post['observation']
    if post['actor']!=row['actor'] or after['at']<before['at']:raise ValueError('personal outcome mismatch')
    mask[:10]=True
    if row['action']['verb']=='wait':return y,mask
    y[0]=np.clip((after['self']['money']-before['self']['money'])/40,-2,2)
    y[1]=np.clip((goals.stock(after)-goals.stock(before))/4,-2,2)
    y[2]=np.clip((after['continuation']['theory_seconds']-before['continuation']['theory_seconds'])/28800,0,2)
    y[3]=max(0,goals.measure('growth.advance',after)-goals.measure('growth.advance',before))
    y[4]=min(1,max(0,goals.resolved(after)-goals.resolved(before)))
    y[5]=min(2,(after['at']-before['at'])/(7*86400))
    objective=row.get('objective',row.get('mind_decision',{}).get('objective'))
    if objective:
        b=goals.origin_for(objective,before,row['context'].get('mind',{}));y[6]=max(0,goals.measure(objective,after,b)-goals.measure(objective,before,b))
    y[7]=float(bool(row.get('receipt') and not row['receipt']['accepted']))
    y[8]=max(0,goals.measure('learning.practice',after)-goals.measure('learning.practice',before))
    y[9]=max(0,(after['self']['control']-before['self']['control'])/100)
    return y,mask


def targets(row,post,future):
    y,mask=immediate(row,post)
    if future is None:return y,mask
    before=row['context']['observation'];after=future['observation']
    if future['actor']!=row['actor'] or after['at']<before['at']:raise ValueError('future outcome mismatch')
    objective=row['objective'];b=goals.origin_for(objective,before,row['context'].get('mind',{}))
    y[10]=np.clip(goals.measure(objective,after,b)-goals.measure(objective,before,b),-1,1)
    y[11]=np.clip(goals.measure('learning.practice',after)-goals.measure('learning.practice',before),0,1)
    y[12]=np.clip((after['self']['control']-before['self']['control'])/100,0,1);mask[10:]=True
    return y,mask
