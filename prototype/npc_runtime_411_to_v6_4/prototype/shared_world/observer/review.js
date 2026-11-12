'use strict';
const ObserverReview = (() => {
  const bargain = ['to','lot','quantity','price'];
  function fingerprint(action) {
    if (!action) return null;
    const terms = Object.entries(action.terms || {}).filter(([key]) => action.verb !== 'propose' || key !== 'ttl');
    return JSON.stringify([action.verb, terms.sort(([left],[right]) => left.localeCompare(right))]);
  }
  function changes(before,after) {
    const facts=[];
    let comparable=false;
    const add=(oldRows,newRows,key,describe)=>{
      if (!Array.isArray(oldRows) || !Array.isArray(newRows)) return;
      comparable=true;
      const seen=new Set(oldRows.map(key));
      for (const row of newRows) if (!seen.has(key(row))) facts.push(describe(row));
    };
    const old=before?.direct_inputs, next=after?.direct_inputs;
    add(old?.open_proposals,next?.open_proposals,row=>row.id,row=>`新收到提议 ${row.id}`);
    add(old?.recent_messages,next?.recent_messages,row=>row.sequence ?? JSON.stringify(row),row=>`新收到传话：${row.text}`);
    add(old?.recent_responses,next?.recent_responses,row=>row.sequence ?? JSON.stringify(row),row=>`新收到回应：${row.proposal} / ${row.decision}`);
    const oldFacts=before?.decision_facts, newFacts=after?.decision_facts;
    add(oldFacts?.verified_labels,newFacts?.verified_labels,id=>id,id=>`新读过标签 ${id}`);
    if (oldFacts?.owned_stock && newFacts?.owned_stock) {
      comparable=true;
      for (const id of new Set([...Object.keys(oldFacts.owned_stock),...Object.keys(newFacts.owned_stock)])) {
        const oldQty=oldFacts.owned_stock[id] ?? 0, qty=newFacts.owned_stock[id] ?? 0;
        if(oldQty!==qty) facts.push(`库存 ${id}：${oldQty} → ${qty}`);
      }
    }
    return comparable ? facts : null;
  }
  function review(frames) {
    const personal=new Map(), ledger=new Map();
    return frames.map(({row},index)=>{
      const {verb,terms={}}=row.action || {}, context=row.context;
      const sent=context?.decision_facts?.sent_open_proposals;
      const pending=!Array.isArray(sent)?'unknown':!sent.length?'none':!verb?'no_action':
        verb==='propose' && sent.some(entry=>bargain.every(key=>entry[key]===terms[key]))?'repeat':'other';
      const previous=personal.get(row.actor);
      const facts=changes(previous?.row.context,context);
      const before=fingerprint(previous?.row.action), after=fingerprint(row.action);
      if(row.status!=='world_event')personal.set(row.actor,{row,index});
      const visible=context?.observation?.social?.proposals || context?.direct_inputs?.open_proposals || [];
      for (const entry of visible) ledger.set(entry.id,{...ledger.get(entry.id),...entry});
      for (const entry of context?.direct_inputs?.open_proposals || []) if (!ledger.has(entry.id)) ledger.set(entry.id,entry);
      const receipt=row.receipt;
      if (receipt?.accepted===true && receipt.reference) {
        if (verb==='propose') ledger.set(receipt.reference,{id:receipt.reference,author:row.actor,...terms,status:'open',expires:Number.isFinite(terms.ttl)?row.at+terms.ttl:null});
        if (verb==='respond') {
          const prior=ledger.get(terms.proposal) || {id:terms.proposal,to:row.actor};
          const status={accept:'accepted',decline:'declined',counter:'superseded'}[terms.decision];
          if (status) ledger.set(prior.id,{...prior,status});
          if (terms.decision==='counter') ledger.set(receipt.reference,{...prior,...terms,id:receipt.reference,author:row.actor,to:prior.author,status:'open'});
        }
      }
      const counts={open:0,accepted:0,declined:0,superseded:0,expired:0};
      const proposals=[...ledger.values()].map(entry=>({...entry,status:entry.status==='open' && Number.isFinite(entry.expires) && entry.expires<=row.at?'expired':entry.status}));
      for (const entry of proposals) if (Object.hasOwn(counts,entry.status)) counts[entry.status]++;
      return {pending,facts,previous:previous?previous.index+1:null,changed:before && after ? before!==after : null,counts,proposals};
    });
  }
  return {review};
})();
if (typeof module !== 'undefined') module.exports=ObserverReview;
