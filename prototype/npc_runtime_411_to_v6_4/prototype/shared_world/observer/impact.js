'use strict';
const ObserverImpact=(()=>{
  function interventions(rows){
    const results=[];
    for(const [offset,row] of rows.entries()){
      if(row.source!=='player')continue;
      const events=(row.world_events || []).filter(event=>event.actor===row.actor &&
        ['OpenMessage','OpenProposal','OpenResponse','OpenBuyRequest','OpenBuyResponse'].includes(event.kind));
      if(!events.length){
        results.push({row,offset});
        continue;
      }
      for(const event of events){
        const next=rows.findIndex((candidate,index)=>{
          if(index<=offset||candidate.actor!==event.other||candidate.source==='player')return false;
          const inputs=candidate.context?.direct_inputs;
          return (candidate.stimuli || []).some(entry=>entry.sequence===event.sequence) ||
            (inputs?.recent_messages || []).some(entry=>entry.sequence===event.sequence) ||
            (inputs?.recent_responses || []).some(entry=>entry.sequence===event.sequence) ||
            (inputs?.buy_responses || []).some(entry=>entry.sequence===event.sequence) ||
            (event.kind==='OpenBuyRequest'&&(inputs?.buy_requests || []).some(entry=>entry.id===event.request)) ||
            (event.kind==='OpenProposal'&&(inputs?.open_proposals || []).some(entry=>entry.id===event.proposal));
        });
        const reply=rows[next];
        const work=reply?.receipt?.accepted?reply.receipt.reference:null;
        const end=work?rows.slice(next).flatMap(candidate=>candidate.world_events || []).find(entry=>
          entry.actor===reply.actor && entry.work===work && entry.kind.endsWith('Ended')):null;
        results.push({row,offset,event,next:next<0?null:{offset:next,row:reply,end}});
      }
    }
    return results.reverse();
  }
  return {interventions};
})();
if(typeof module!=='undefined')module.exports=ObserverImpact;
