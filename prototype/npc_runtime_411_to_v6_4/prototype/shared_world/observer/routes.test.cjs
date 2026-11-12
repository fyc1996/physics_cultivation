const assert=require('node:assert/strict');
const test=require('node:test');
const {frames}=require('./events.js');

test('buyer intent and seller counter never look like completed transfers',()=>{
  const bid={id:'open-buy.1',buyer:'actor.0',to:'actor.1',item:'res.medium_g1',quantity:1,price:4};
  const sale={id:'open-proposal.1',author:'actor.1',to:'actor.0',item:bid.item,lot:'medium.1',quantity:1,price:6};
  const traffic=frames([
    {actor:'actor.0',action:{verb:'buy_request',terms:bid},receipt:{accepted:true,reference:bid.id}},
    {actor:'actor.1',context:{direct_inputs:{buy_requests:[bid]}},action:{verb:'buy_respond',terms:{
      request:bid.id,lot:sale.lot,decision:'counter',price:6}},receipt:{accepted:true,reference:sale.id}},
    {actor:'actor.0',context:{direct_inputs:{open_proposals:[sale]}},action:{verb:'respond',terms:{
      proposal:sale.id,decision:'accept'}},receipt:{accepted:true,reference:sale.id}}
  ]);
  assert.deepEqual(traffic.map(step=>step.settled),[0,0,1]);
  assert.deepEqual(traffic.map(step=>step.target),['actor.1','actor.0','actor.1']);
});

test('starting a breakthrough does not label it as completed',()=>{
  const [step]=frames([{actor:'actor.0',action:{verb:'start_with_lots'},receipt:{accepted:true}}]);
  assert.match(step.outcome,/未完成/);
});
