const assert=require('node:assert/strict');
const test=require('node:test');
const {timeline}=require('./work.js');

test('links a private message, choice and real completion to the same work',()=>{
  const work={id:'work.1',kind:'cultivate',started:0,due:20};
  const rows=[
    {actor:'actor.0',at:0,work_before:null,work_after:work,world_events:[{actor:'actor.0',at:0,kind:'PreparationStarted',verb:'cultivate',work:'work.1'}]},
    {actor:'actor.0',at:1,work_before:work,work_after:work,stimuli:[{sequence:2,at:1,actor:'actor.1',kind:'OpenMessage'}],action:{verb:'wait'}},
    {actor:'actor.1',at:20,world_events:[{actor:'actor.0',at:20,kind:'PreparationEnded',work:'work.1',outcome:'completed'}]}
  ];
  assert.equal(timeline(rows.slice(0,2))[0].end,null);
  const entry=timeline(rows)[0];
  assert.equal(entry.reviews[0].stimuli[0].kind,'OpenMessage');
  assert.equal(entry.reviews[0].verb,'wait');
  assert.equal(entry.end.outcome,'completed');
});

test('legacy rows link only delivered facts and do not guess completion from absence',()=>{
  const rows=[
    {actor:'actor.0',at:0,world_events:[{actor:'actor.0',at:0,kind:'PreparationStarted',verb:'cultivate',work:'work.1'}]},
    {actor:'actor.1',at:1,context:{observation:{ongoing:['preparation']}},stimuli:[{sequence:2,at:1,kind:'OpenMessage'}]},
    {actor:'actor.0',at:2,context:{observation:{ongoing:['preparation']}},stimuli:[{sequence:3,at:2,kind:'OpenProposal'}],
      receipt:{accepted:false,reason:'actor_busy'},action:{verb:'cultivate'}},
    {actor:'actor.0',at:3}
  ];
  const entry=timeline(rows)[0];
  assert.equal(entry.reviews.length,1);
  assert.equal(entry.reviews[0].verdict,'actor_busy');
  assert.equal(entry.end,null);
});
