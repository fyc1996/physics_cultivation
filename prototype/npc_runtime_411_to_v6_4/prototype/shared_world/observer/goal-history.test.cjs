const {test}=require('node:test');const assert=require('node:assert/strict');const {lines}=require('./goal-history.js');
test('goal identity and actual observed progress survive display',()=>{
  const rows=lines({trajectory:[{goal:'a.goal.1',objective:'learning.practice',kind:'proposed',at:1,progress:0},
    {goal:'a.goal.1',objective:'learning.practice',kind:'observed_progress',at:2,progress:.6,reason:'personally_observed_predicate',predicate_schema:'npc-goals/0.5.3'}]});
  assert.equal(rows[0].id,rows[1].id);assert.match(rows[1].text,/亲眼确认进展.*60%/);assert.equal(rows[1].schema,'npc-goals/0.5.3');
  assert.deepEqual(lines({}),[]);
});
