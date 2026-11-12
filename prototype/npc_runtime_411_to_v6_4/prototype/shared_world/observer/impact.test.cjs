const test=require('node:test');
const assert=require('node:assert/strict');
const {interventions}=require('./impact.js');

test('delivery is evidenced only in the recipient decision, and completion must share a work id',()=>{
  const message={kind:'OpenMessage',actor:'actor.3',other:'actor.0',sequence:4};
  const player={source:'player',actor:'actor.3',world_events:[message]};
  const misleading={source:'model',actor:'actor.1',stimuli:[message]};
  const response={source:'model',actor:'actor.0',context:{direct_inputs:{recent_messages:[message]}},
    receipt:{accepted:true,reference:'work.1'}};
  const terminal={world_events:[{actor:'actor.0',kind:'PreparationEnded',work:'work.1',outcome:'completed'}]};
  assert.equal(interventions([player,misleading])[0].next,null);
  assert.equal(interventions([player,misleading,response])[0].next.end,undefined);
  const [entry]=interventions([player,misleading,response,terminal]);
  assert.equal(entry.next.offset,2);
  assert.equal(entry.next.end.outcome,'completed');
});
