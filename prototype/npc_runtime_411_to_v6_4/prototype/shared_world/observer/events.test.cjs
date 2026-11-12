const test = require('node:test');
const assert = require('node:assert/strict');
const {frames} = require('./events.js');
const propose = {actor:'actor.0',at:10,action:{verb:'propose',terms:{to:'actor.1',lot:'focus.0',quantity:1,price:0}},receipt:{accepted:true,reference:'p1'}};
const respond = {actor:'actor.1',at:11,action:{verb:'respond',terms:{proposal:'p1',decision:'accept'}},receipt:{accepted:true,reference:'p1'}};
test('a proposal is not settlement; acceptance points back to its author', () => {
  const [first, second] = frames([propose, respond]);
  assert.equal(first.settled,0); assert.equal(second.settled,1); assert.equal(second.target,'actor.0'); assert.equal(second.terms.lot,'focus.0');
});
test('rejected actions and deferred decisions never settle', () => {
  for(const row of [{...respond,receipt:{accepted:false,reason:'actor_busy'}},{...respond,status:'deferred',receipt:null}]) assert.equal(frames([propose,row])[1].settled,0);
});
test('counterproposal is a new thread addressed to original author', () => {
  const counter={...respond,action:{verb:'respond',terms:{proposal:'p1',decision:'counter',price:2}},receipt:{accepted:true,reference:'p2'}};
  const end={...respond,actor:'actor.0',action:{verb:'respond',terms:{proposal:'p2',decision:'accept'}}};
  const trace=frames([propose,counter,end]); assert.equal(trace[1].settled,0); assert.equal(trace[2].target,'actor.1'); assert.equal(trace[2].terms.price,2);
});
