'use strict';
const ObserverEvents = (() => {
  function speech(value){
    let row;try{row=JSON.parse(value);}catch{return value;}
    if(!row||row.mind_v5!==1||!['stock','learning'].includes(row.topic))return value;
    if(row.kind==='ask')return row.topic==='stock'?'你现在持有多少一品介质？':'你知道哪些可供研读的书卷？';
    if(row.kind==='decline')return '我暂时不提供这方面的信息。';
    if(row.kind==='inform'&&Number.isInteger(row.value)&&row.value>=0)return row.topic==='stock'?`我现在持有 ${row.value} 份一品介质。`:`我目前知道 ${row.value} 份相关书卷。`;
    return value;
  }
  const verbs = {say:'传话',propose:'提出条件',respond:'回应',read_label:'查看物品标签',self_study:'自行研读',accept_reading:'接受借阅',use_access:'使用阅读许可',grant_access:'发布阅读许可',post_reading:'发布借阅机会',cultivate:'修炼',cancel:'中止工作',wait:'等待',start_with_lots:'选材尝试筑基',resume:'恢复稳定阶段',buy_request:'主动求购',buy_respond:'回应求购'};
  function frames(rows) {
    const proposals = new Map();
    let settled = 0;
    return rows.map(row => {
      const {verb='',terms:requested={}} = row.action || {};
      if(row.status==='world_event'){
        return {row,terms:{},label:'世界事件（无模型决策）',outcome:'世界记录',settled,error:false};
      }
      const response = ['respond','buy_respond'].includes(verb);
      const known = verb==='buy_respond'?(row.context?.direct_inputs?.buy_requests || []).find(entry=>entry.id===requested.request)
        :(row.context?.direct_inputs?.open_proposals || []).find(entry => entry.id === requested.proposal) || proposals.get(requested.proposal);
      const terms = response ? {...known,...requested} : requested;
      const target = response ? known?.author || known?.buyer : requested.to;
      const ok = row.receipt?.accepted === true;
      const label = response ? ({accept:'同意提议',decline:'婉拒提议',counter:'提出新条件'}[requested.decision] || '回应') : verbs[verb] || verb || '未形成行动';
      let outcome = row.status === 'planner_error' ? '决策出错' : row.status === 'deferred' ? '暂缓提交' : row.status === 'waiting' ? '自主等待' : '无回执';
      if (ok) {
        outcome = '已受理';
        if (verb === 'say') outcome = '已发出';
        if (verb === 'buy_request') outcome = '待对方回应，未成交';
        if (verb === 'start_with_lots') outcome = '已开始，未完成突破';
        if (verb === 'propose' || (response && requested.decision === 'counter')) {
          proposals.set(row.receipt.reference,{...terms,author:row.actor,to:target});
          outcome = '待对方回应';
        } else if (response && requested.decision === 'accept') { settled++; outcome = '已交割'; }
        else if (response && requested.decision === 'decline') outcome = '对方已拒绝';
      } else if (row.receipt?.accepted === false) outcome = '世界拒绝';
      return {row, target, terms, label, outcome, settled, error:row.receipt?.accepted === false || row.status === 'planner_error'};
    });
  }
  return {frames,verbs,speech};
})();
if (typeof module !== 'undefined') module.exports = ObserverEvents;
