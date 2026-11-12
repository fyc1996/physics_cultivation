const test = require('node:test');
const assert = require('node:assert/strict');
const {keyEvent, createStepper} = require('./auto.js');

test('pause on social outcomes, blocked attempts and confirmed progress, not words', () => {
  assert.equal(keyEvent({action:{verb:'say'},receipt:{accepted:true}}), '');
  assert.equal(keyEvent({action:{verb:'cultivate'},receipt:{accepted:true}}), '');
  assert.match(keyEvent({action:{verb:'propose'},receipt:{accepted:true}}), /提议/);
  assert.match(keyEvent({receipt:{accepted:false}}), /拒绝/);
  assert.match(keyEvent({world_events:[{kind:'PracticeEnded'}]}), /确认结果/);
});

test('one request at a time; pausing in flight prevents a follow-up', async () => {
  let resolve, calls=0;
  const scheduled=[], status=[];
  const runner=createStepper(()=>{calls++;return new Promise(done=>{resolve=done;});},()=>false,
    (active,reason)=>status.push([active,reason]),callback=>scheduled.push(callback));
  runner.start();runner.start();runner.pause('手动暂停');runner.start();
  assert.equal(calls,1);
  resolve({status:'waiting'});
  await Promise.resolve();
  assert.deepEqual(scheduled,[]);
  assert.deepEqual(status.at(-1),[false,'手动暂停']);
});

test('key event pauses; malformed output and no available NPC always stop', async () => {
  const status=[];
  let row={action:{verb:'propose'},receipt:{accepted:true}};
  const runner=createStepper(async()=>row,()=>true,(active,reason)=>status.push([active,reason]));
  runner.start();await Promise.resolve();
  assert.match(status.at(-1)[1],/提议/);
  row={status:'planner_error'};runner.start();await Promise.resolve();
  assert.match(status.at(-1)[1],/未能/);
  row=null;runner.start();await Promise.resolve();
  assert.match(status.at(-1)[1],/没有/);
});
