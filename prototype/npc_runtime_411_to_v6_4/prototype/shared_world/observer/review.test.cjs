const test = require('node:test');
const assert = require('node:assert/strict');
const {frames} = require('./events.js');
const {review} = require('./review.js');
const offer={id:'p1',author:'a',seller:'a',to:'b',lot:'tea',quantity:1,price:0,expires:12,status:'open'};
function row(actor,at,verb,terms,options={}) {
  return {actor,at,action:{verb,terms},context:{direct_inputs:{open_proposals:options.incoming||[],recent_messages:[]},decision_facts:{sent_open_proposals:options.sent||[],verified_labels:[],owned_stock:{}}},receipt:options.receipt};
}
const first=row('a',1,'propose',{...offer,ttl:11},{receipt:{accepted:true,reference:'p1'}});
const compare = rows => review(frames(rows));
test('pending action distinguishes unchanged terms from a new action; absence is unknown',()=>{
 const repeated=row('a',2,'propose',{...offer,ttl:99},{sent:[offer]});
 const wait=row('a',3,'wait',{seconds:1},{sent:[offer]});
 const data=compare([first,repeated,wait,{actor:'c',at:4}]);
 assert.equal(data[1].pending,'repeat');assert.equal(data[2].pending,'other');assert.equal(data[3].pending,'unknown');
});
test('new input and changed choice compare the same NPC, not its neighbor',()=>{
 const data=compare([row('b',0,'wait',{seconds:1}),first,row('b',2,'respond',{proposal:'p1',decision:'accept'},{incoming:[offer],receipt:{accepted:true,reference:'p1'}})]);
 assert.deepEqual(data[2].facts,['新收到提议 p1']);assert.equal(data[2].previous,1);assert.equal(data[2].changed,true);assert.equal(data[1].counts.open,1);assert.equal(data[2].counts.accepted,1);
});
test('failed reply is not refusal, silence stays open until expiry',()=>{
 const data=compare([first,row('b',3,'respond',{proposal:'p1',decision:'decline'},{incoming:[offer],receipt:{accepted:false}}),row('b',12,'wait',{seconds:1})]);
 assert.equal(data[1].counts.open,1);assert.equal(data[1].counts.declined,0);assert.equal(data[2].counts.expired,1);assert.equal(data[1].counts.expired,0);
});
test('counter replaces only its parent, refusal closes only the counter',()=>{
 const data=compare([first,row('b',2,'respond',{proposal:'p1',decision:'counter',price:3},{incoming:[offer],receipt:{accepted:true,reference:'p2'}}),row('a',3,'respond',{proposal:'p2',decision:'decline'},{receipt:{accepted:true,reference:'p2'}})]);
 assert.deepEqual(data[2].counts,{open:0,accepted:0,declined:1,superseded:1,expired:0});
});
