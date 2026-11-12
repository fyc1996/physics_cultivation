'use strict';
const ObserverWork=(()=>{
  const starts={PreparationStarted:'preparation',ReadLabelStarted:'read_label',ReadingStarted:'continuation',
    PracticeStarted:'practice',RecoveryStarted:'recovery',SettlingStarted:'attempt'};
  const ends={PreparationEnded:'preparation',ReadLabelEnded:'read_label',ReadingEnded:'continuation',
    PracticeEnded:'practice',AttemptEnded:'attempt',RecoveryCompleted:'recovery'};
  function timeline(rows){
    const work=new Map(), active=new Map();
    function entry(actor,snapshot){
      const key=`${actor}/${snapshot.id}`;
      if(!work.has(key))work.set(key,{actor,id:snapshot.id,kind:snapshot.kind,started:snapshot.started ?? null,due:null,end:null,reviews:[]});
      const own=work.get(key);
      if(snapshot.due!=null)own.due=snapshot.due;
      return own;
    }
    for(const [index,row] of rows.entries()){
      const before=row.work_before?.id?entry(row.actor,row.work_before)
        :!Object.hasOwn(row,'work_before')&&row.context?.observation?.ongoing?.length?active.get(row.actor):null;
      if(before && (row.stimuli?.length || row.action?.verb==='cancel')){
        before.reviews.push({index,at:row.at,stimuli:row.stimuli || [],verb:row.action?.verb,
          response:row.action?.terms?.decision,verdict:row.receipt?.reason || row.reason});
      }
      for(const event of row.world_events || []){
        const id=event.work || event.attempt || event.wound;
        if(!id)continue;
        if(starts[event.kind]){
          const job=entry(event.actor,{id,kind:event.verb || starts[event.kind],started:event.at,due:event.due});
          active.set(event.actor,job);
        }else if(ends[event.kind]){
          const job=entry(event.actor,{id,kind:ends[event.kind]});
          job.end={at:event.at,outcome:event.outcome || 'completed'};
          if(active.get(event.actor)===job)active.delete(event.actor);
        }
      }
      if(row.work_after?.id)active.set(row.actor,entry(row.actor,row.work_after));
    }
    return [...work.values()].reverse();
  }
  return {timeline};
})();
if(typeof module!=='undefined')module.exports=ObserverWork;
