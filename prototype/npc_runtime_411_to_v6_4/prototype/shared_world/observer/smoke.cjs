const {spawn} = require('node:child_process');
const {mkdtempSync, writeFileSync, readFileSync} = require('node:fs');
const {tmpdir} = require('node:os');
const {join} = require('node:path');
const {pathToFileURL} = require('node:url');
const assert = require('node:assert/strict');
const delay = ms => new Promise(resolve => setTimeout(resolve,ms));

async function main() {
  const profile = mkdtempSync(join(tmpdir(),'npc-observer-'));
  const browser = spawn(process.env.EDGE_PATH || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe', ['--headless','--disable-gpu','--disable-extensions','--no-first-run','--remote-debugging-port=0',`--user-data-dir=${profile}`,'about:blank'], {windowsHide:true,stdio:'ignore'});
  let socket;
  try {
    let port;
    for(let attempt=0;attempt<100&&!port;attempt++){await delay(100);try{port=Number(readFileSync(join(profile,'DevToolsActivePort'),'utf8').split('\n')[0]);}catch{}}
    assert.ok(port,'Browser did not start');
    const tabs=await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    socket=new WebSocket(tabs.find(tab=>tab.type==='page').webSocketDebuggerUrl);
    await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject;});
    let sequence=0;const pending=new Map();
    socket.onmessage=event=>{const message=JSON.parse(event.data);if(pending.has(message.id)){pending.get(message.id)(message);pending.delete(message.id);}};
    const send=(method,params={})=>new Promise(resolve=>{const id=++sequence;pending.set(id,resolve);socket.send(JSON.stringify({id,method,params}));});
    const evaluate=async expression=>{const reply=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});assert.ok(!reply.result.exceptionDetails,JSON.stringify(reply.result.exceptionDetails));return reply.result.result.value;};
    await send('Page.navigate',{url:pathToFileURL(join(__dirname,'index.html')).href});
    for(let attempt=0;attempt<60&&!await evaluate('typeof OBS_SAMPLE !== "undefined" && document.querySelector("#counter")?.textContent === "1/24"');attempt++)await delay(100);
    assert.equal(await evaluate('document.querySelectorAll("#stage g").length'),4);
    const step=slot=>evaluate(`ui('seek').value=${slot};ui('seek').dispatchEvent(new Event('input'));ui('receipt').textContent`);
    if(process.env.OBSERVER_REQUIRE_COMPARISONS){
      assert.deepEqual(await evaluate('Object.keys(OBS_COMPARISONS).sort()'),['1349','2087','4909','6547']);
      await evaluate("ui('compare').value='4909';ui('compare').dispatchEvent(new Event('change'))");
      assert.equal(await evaluate("ui('comparison-panel').hidden"),false);
      assert.match(await evaluate("ui('comparison-title').textContent"),/未参与开发/);
      assert.match(await evaluate("ui('comparison-metrics').textContent"),/完成交割/);
      await evaluate("ui('compare-plan').click()");
      assert.match(await evaluate("ui('source').textContent"),/跨步计划/);
      assert.match(await evaluate("ui('next-review').textContent"),/重评时点/);
      await evaluate("ui('runs').value='761';ui('runs').dispatchEvent(new Event('change'))");
    }
    assert.match(await step(4),/待对方回应/);assert.match(await step(5),/已交割/);assert.match(await evaluate("ui('headline').textContent"),/修士 02 → 修士 01/);
    assert.match(await step(9),/duplicate_open_proposal/);assert.match(await step(4),/待对方回应/);assert.match(await evaluate("ui('clock').textContent"),/已交割 0 笔/);
    await evaluate("ui('runs').value='1223';ui('runs').dispatchEvent(new Event('change'))");
    assert.equal(await evaluate("ui('counter').textContent"),'1/16');assert.match(await step(10),/duplicate_open_proposal/);
    assert.match(await evaluate("ui('pending-evidence').textContent"),/再次选择/);
    assert.match(await evaluate("ui('proposal-counts').textContent"),/等待回应 1/);
    await evaluate("ui('runs').value='761';ui('runs').dispatchEvent(new Event('change'))");await step(4);
    await evaluate("ui('speed').value='500';ui('play').click()");await delay(650);assert.equal(await evaluate("ui('counter').textContent"),'6/24');await evaluate("ui('play').click()");
    const sample=await evaluate('OBS_SAMPLE.slice(4,6)');const log=join(profile,'live.jsonl');writeFileSync(log,JSON.stringify(sample[0])+'\n');
    const tree=await send('DOM.getDocument');const input=await send('DOM.querySelector',{nodeId:tree.result.root.nodeId,selector:'#file'});
    await send('DOM.setFileInputFiles',{nodeId:input.result.nodeId,files:[log]});await delay(200);assert.equal(await evaluate("ui('counter').textContent"),'1/1');
    await evaluate(`window.testRows=[OBS_SAMPLE[4]];window.showOpenFilePicker=async()=>[{name:'follow-test',getFile:async()=>new File([testRows.map(JSON.stringify).join('\\n')+'\\n'],'trace.jsonl')}];ui('follow').click()`);await delay(150);
    await evaluate('testRows.push(OBS_SAMPLE[5])');await delay(1250);assert.equal(await evaluate("ui('counter').textContent"),'2/2');assert.match(await evaluate("ui('receipt').textContent"),/已交割/);
    console.log('Browser verified: 4 actors, 24 steps; proposed, settled, rejected, rewind, playback, import, appended-row follow.');
    if(process.env.OBSERVER_LIVE_URL){
      const url=process.env.OBSERVER_LIVE_URL;
      const denied=await fetch(new URL('/api/step',url),{method:'POST',headers:{Origin:'http://outside.test','Content-Type':'application/json'},body:'{}'});
      assert.equal(denied.status,403);
      await send('Page.navigate',{url});
      for(let attempt=0;attempt<80&&!await evaluate('document.getElementById("player-panel")?.hidden === false');attempt++)await delay(100);
      assert.equal(await evaluate("ui('counter').textContent"),'0/0');
      await evaluate("ui('player-fields').querySelector('[name=text]').value='Are you interested in discussing trade?';ui('player-form').requestSubmit()");
      for(let attempt=0;attempt<80&&await evaluate("ui('counter').textContent")!=='1/1';attempt++)await delay(100);
      assert.match(await evaluate("ui('actor').textContent"),/玩家操作/);assert.match(await evaluate("ui('receipt').textContent"),/已发出/);
      await evaluate("ui('player-fields').querySelector('[name=text]').value='unsent draft';ui('auto-npc').click()");
      if(process.env.OBSERVER_CONTROLLED){
        for(let attempt=0;attempt<80&&!await evaluate("ui('auto-status').textContent.includes('提议')");attempt++)await delay(100);
        assert.match(await evaluate("ui('auto-status').textContent"),/提议/);
        await delay(1000);
      }else{
        await evaluate("ui('auto-npc').click()");
      }
      for(let attempt=0;attempt<450&&await evaluate("ui('counter').textContent")!=='2/2';attempt++)await delay(100);
      const decision=await evaluate("JSON.parse(ui('raw').textContent)");
      assert.equal(decision.actor,'actor.0');assert.notEqual(decision.status,'planner_error');
      if(!process.env.OBSERVER_CONTROLLED)assert.equal(decision.source,'local_language_model');
      assert.equal(decision.context.direct_inputs.recent_messages[0].text,'Are you interested in discussing trade?');
      assert.equal(await evaluate("ui('player-fields').querySelector('[name=text]').value"),'unsent draft');
      console.log(`Local player session verified: same-origin enforced, auto-step pauses, preserves unsent text, and recipient received player speech; ${decision.action.verb}.`);
    }
    if(process.env.OBSERVER_SPECTATE_URL){
      const url=process.env.OBSERVER_SPECTATE_URL;
      await send('Page.navigate',{url});
      for(let attempt=0;attempt<80&&!await evaluate("document.querySelector('#player-name')?.textContent.includes('纯旁观')");attempt++)await delay(100);
      assert.match(await evaluate("ui('player-name').textContent"),/纯旁观.*4 名 NPC/);
      assert.equal(await evaluate("getComputedStyle(ui('player-form')).display"),'none');
      const blocked=await fetch(new URL('/api/act',url),{method:'POST',headers:{Origin:new URL(url).origin,'Content-Type':'application/json'},
        body:JSON.stringify({verb:'say',terms:{to:'actor.0',text:'hello'}})});
      assert.equal(blocked.status,400);
      await evaluate("ui('auto-npc').click()");
      for(let attempt=0;attempt<100&&!await evaluate("ui('auto-status').textContent.includes('提议')");attempt++)await delay(100);
      assert.match(await evaluate("ui('auto-status').textContent"),/提议/);
      assert.match(await evaluate("ui('situation').textContent"),/已送入模型/);
      assert.equal(await evaluate("ui('counter').textContent"),'1/1');
      console.log('Spectator browser verified: all four roles are NPCs, actions are not accepted from spectators, and the situation is visible.');
    }
    if(process.env.OBSERVER_SITUATION_PAIR){
      await send('Page.navigate',{url:pathToFileURL(join(__dirname,'index.html')).href});
      for(let attempt=0;attempt<60&&!await evaluate('typeof OBS_SITUATIONS !== "undefined" && document.querySelector("#counter")?.textContent === "1/24"');attempt++)await delay(100);
      const key=JSON.stringify(process.env.OBSERVER_SITUATION_PAIR);
      await evaluate(`ui('compare').value=${key};ui('compare').dispatchEvent(new Event('change'))`);
      assert.match(await evaluate("ui('situation').textContent"),/复算/);
      if(process.env.OBSERVER_SITUATION_PAIR==='situation-8171'){
        assert.equal(await evaluate("OBS_SITUATIONS['situation-8171'].baseline.summary.outcomes.cultivation"),6);
        await step(8);
        assert.match(await evaluate("ui('world-results').textContent"),/修士 03.*已完成/);
      }
      await evaluate("ui('compare-plan').click()");
      assert.match(await evaluate("ui('situation').textContent"),/已送入模型/);
      assert.match(await evaluate("ui('comparison-metrics').textContent"),/可回应但没选/);
      console.log('Paired situation comparison verified in the offline browser.');
    }
    if(process.env.OBSERVER_WORK_LIVE_URL){
      await send('Page.navigate',{url:process.env.OBSERVER_WORK_LIVE_URL});
      for(let attempt=0;attempt<80&&!await evaluate("document.querySelector('#player-panel')?.hidden===false");attempt++)await delay(100);
      async function advance(target){
        await evaluate("ui('step-npc').click()");
        for(let attempt=0;attempt<80&&await evaluate("ui('counter').textContent")!==`${target}/${target}`;attempt++)await delay(100);
        assert.equal(await evaluate("ui('counter').textContent"),`${target}/${target}`);
      }
      await advance(1);
      assert.match(await evaluate("ui('work-timeline').textContent"),/修炼.*work.1.*未见结束/);
      await evaluate("ui('player-fields').querySelector('[name=text]').value='Do you have time to talk?';ui('player-form').requestSubmit()");
      for(let attempt=0;attempt<80&&await evaluate("ui('counter').textContent")!=='2/2';attempt++)await delay(100);
      for(const target of [3,4,5,6])await advance(target);
      assert.match(await evaluate("ui('work-timeline').textContent"),/work.1.*世界确认完成.*收到传话.*本次选择：等待/);
      console.log('Work browser verified with a controlled planner: work started, message delivered, chose waiting, world confirmed completion.');
    }
    if(process.env.OBSERVER_WORK_PAIR){
      await send('Page.navigate',{url:pathToFileURL(join(__dirname,'index.html')).href});
      for(let attempt=0;attempt<60&&!await evaluate('typeof OBS_WORK_RUNS !== "undefined" && document.querySelector("#counter")?.textContent === "1/24"');attempt++)await delay(100);
      const key=JSON.stringify(process.env.OBSERVER_WORK_PAIR);
      await evaluate(`ui('compare').value=${key};ui('compare').dispatchEvent(new Event('change'))`);
      assert.match(await evaluate("ui('comparison-title').textContent"),/工作连续性/);
      assert.match(await evaluate("ui('comparison-metrics').textContent"),/共同检查点/);
      await evaluate("ui('compare-plan').click()");
      assert.match(await evaluate("ui('source').textContent"),/工作连续性/);
      if(process.env.OBSERVER_WORK_PAIR==='work-10531'){
        await step(5);
        assert.match(await evaluate("ui('work-timeline').textContent"),/修士 02.*work.1.*未见结束.*收到提议.*本次选择：等待/);
      }
      console.log('Actual work-continuity pair verified in the offline browser.');
    }
    if(process.env.OBSERVER_CYCLE_LIVE_URL){
      const url=process.env.OBSERVER_CYCLE_LIVE_URL;
      async function until(expression){
        for(let attempt=0;attempt<100;attempt++){
          if(await evaluate(expression))return;
          await delay(100);
        }
        throw Error(`State did not arrive: ${expression}`);
      }
      await send('Page.navigate',{url});
      await until("document.querySelector('#background-panel')?.hidden===false");
      await evaluate("ui('player-fields').querySelector('[name=text]').value='Can we talk after work?';ui('player-form').requestSubmit()");
      await until("ui('counter').textContent==='1/1'");
      assert.match(await evaluate("ui('player-impact').textContent"),/尚未在对方决策输入中确认收到/);
      await evaluate("ui('step-npc').click()");
      await until("ui('counter').textContent==='2/2'");
      assert.match(await evaluate("ui('player-impact').textContent"),/决策输入确认收到.*传话.*已发出/);
      await evaluate("ui('save-world').click()");
      await until("!ui('load-world').disabled");
      await evaluate("ui('pause-key').checked=false;ui('auto-npc').click()");
      await until("ui('auto-npc').textContent.includes('暂停')");
      await send('Page.navigate',{url:'about:blank'});
      await delay(900);
      const away=await (await fetch(new URL('/api/player',url))).json();
      assert.ok(away.background.running);
      assert.ok(away.background.count>2,'Background must advance without the browser');
      await send('Page.navigate',{url});
      await until("document.querySelector('#auto-npc')?.textContent.includes('暂停')");
      await evaluate("ui('auto-npc').click()");
      await until("!ui('load-world').disabled");
      await evaluate("ui('load-world').click()");
      await until("ui('counter').textContent==='2/2' && ui('auto-status').textContent.includes('载入')");
      assert.match(await evaluate("ui('player-impact').textContent"),/决策输入确认收到/);
      await send('Page.navigate',{url:pathToFileURL(join(__dirname,'index.html')).href});
      await until('typeof OBS_CYCLE_RUNS !== "undefined" && document.querySelector("#counter")?.textContent === "1/24"');
      assert.equal(await evaluate("Object.keys(OBS_CYCLE_RUNS).filter(key=>!key.includes('extended')).length"),3);
      await evaluate("ui('runs').value='cycle-13127';ui('runs').dispatchEvent(new Event('change'))");
      assert.match(await evaluate("ui('source').textContent"),/1800\/1800/);
      console.log('Cycle browser verified: intervention evidence, view-independent progress, save, load, and offline natural replay.');
    }
    if(process.env.OBSERVER_CYCLE_EXTENSION){
      await send('Page.navigate',{url:pathToFileURL(join(__dirname,'index.html')).href});
      for(let attempt=0;attempt<60&&!await evaluate('typeof OBS_CYCLE_RUNS !== "undefined" && document.querySelector("#counter")?.textContent === "1/24"');attempt++)await delay(100);
      await evaluate("ui('runs').value='cycle-extended-14929';ui('runs').dispatchEvent(new Event('change'))");
      const completion=await evaluate("trace.findIndex(frame=>frame.row.world_events?.some(event=>event.kind==='PreparationEnded' && event.outcome==='completed'))");
      assert.ok(completion>=0);
      await step(completion);
      assert.match(await evaluate("ui('work-timeline').textContent"),/修士 04.*世界确认完成/);
      assert.match(await evaluate("ui('cycle-summary').textContent"),/已达目标时点/);
      console.log('Real resumed run shows the authoritative work completion in the offline browser.');
    }
    if(process.env.OBSERVER_RETRY_PAIR){
      await send('Page.navigate',{url:pathToFileURL(join(__dirname,'index.html')).href});
      for(let attempt=0;attempt<60&&!await evaluate('typeof OBS_RETRY_RUNS !== "undefined" && document.querySelector("#counter")?.textContent === "1/24"');attempt++)await delay(100);
      const key=JSON.stringify(process.env.OBSERVER_RETRY_PAIR);
      assert.deepEqual(await evaluate('Object.keys(OBS_RETRY_RUNS).sort()'),
        ['retry-13127','retry-16921','retry-18583','retry-8171']);
      await evaluate(`ui('compare').value=${key};ui('compare').dispatchEvent(new Event('change'))`);
      assert.match(await evaluate("ui('comparison-title').textContent"),/按新依据重试/);
      assert.match(await evaluate("ui('comparison-metrics').textContent"),/共同检查点.*重复选择的推理耗时/);
      await evaluate("ui('compare-plan').click()");
      assert.equal(await evaluate("ui('retry-panel').hidden"),false);
      if(process.env.OBSERVER_RETRY_PAIR==='retry-13127'){
        assert.match(await evaluate("ui('retry-evidence').textContent"),/medium.3 已核验标记.*不重复读/);
        assert.match(await evaluate("ui('headline').textContent"),/查看物品标签/);
      }
      console.log('Browser shows retry restrictions and common-time evidence in the real paired replay.');
    }
    if(process.env.OBSERVER_ROUTES_LIVE){
      await send('Page.navigate',{url:process.env.OBSERVER_ROUTES_LIVE});
      async function until(expression){
        for(let attempt=0;attempt<100;attempt++){
          if(await evaluate(expression))return;
          await delay(100);
        }
        throw Error(`State did not arrive: ${expression}`);
      }
      const choose=verb=>evaluate(`ui('player-verb').value=${JSON.stringify(verb)};ui('player-verb').dispatchEvent(new Event('change'))`);
      await until("document.querySelector('#player-panel')?.hidden===false");
      await choose('buy_request');
      assert.equal(await evaluate("ui('player-fields').querySelector('[name=lot]')===null"),true);
      await evaluate("ui('player-fields').querySelector('[name=price]').value=5;ui('player-form').requestSubmit()");
      await until("ui('counter').textContent==='1/1'");
      assert.match(await evaluate("ui('receipt').textContent"),/未成交/);
      assert.match(await evaluate("ui('player-known').textContent"),/资金 40/);
      await evaluate("ui('step-npc').click()");
      await until("ui('counter').textContent==='2/2'");
      assert.match(await evaluate("ui('player-known').textContent"),/资金 40/);
      await choose('respond');
      await evaluate("ui('player-form').requestSubmit()");
      await until("ui('counter').textContent==='3/3'");
      assert.match(await evaluate("ui('world-results').textContent"),/交割完成.*价 12/);
      assert.match(await evaluate("ui('player-known').textContent"),/资金 28/);
      await choose('start_with_lots');
      await evaluate("for(const field of ui('player-fields').querySelectorAll('[name^=medium]'))field.value=field.name.includes('split')?1:3;ui('player-form').requestSubmit()");
      await until("ui('counter').textContent==='4/4'");
      assert.match(await evaluate("ui('world-results').textContent"),/扣除材料 4 份/);
      assert.match(await evaluate("ui('world-results').textContent"),/lot.split.offer.1/);
      assert.match(await evaluate("ui('receipt').textContent"),/未完成突破/);
      console.log('Controlled browser verified buyer request, counter, second consent, transferred funds and selected material consumption.');
    }
    if(process.env.OBSERVER_ROUTE_SELLER){
      await send('Page.navigate',{url:process.env.OBSERVER_ROUTE_SELLER});
      async function until(expression){
        for(let attempt=0;attempt<100;attempt++){
          if(await evaluate(expression))return;
          await delay(100);
        }
        throw Error(`State did not arrive: ${expression}`);
      }
      await until("document.querySelector('#player-panel')?.hidden===false");
      await evaluate("ui('step-npc').click()");
      await until("ui('counter').textContent==='1/1'");
      await evaluate("ui('player-verb').value='buy_respond';ui('player-verb').dispatchEvent(new Event('change'))");
      assert.equal(await evaluate("ui('player-fields').querySelector('[name=lot]').value"),'medium.3');
      assert.equal(await evaluate("ui('player-fields').querySelector('[name=decision]').value"),'accept');
      await evaluate("ui('player-form').requestSubmit()");
      await until("ui('counter').textContent==='2/2'");
      assert.match(await evaluate("ui('player-known').textContent"),/资金 46/);
      assert.match(await evaluate("ui('world-results').textContent"),/交割完成.*价 6/);
      console.log('Controlled seller UI bound its own lot when accepting an NPC buyer request.');
    }
    if(process.env.OBSERVER_ROUTE_REPLAY){
      await send('Page.navigate',{url:pathToFileURL(join(__dirname,'index.html')).href});
      for(let attempt=0;attempt<60&&!await evaluate('typeof OBS_ROUTE_RUNS !== "undefined" && document.querySelector("#counter")?.textContent === "1/24"');attempt++)await delay(100);
      assert.deepEqual(await evaluate('Object.keys(OBS_ROUTE_RUNS).sort()'),['route-20341','route-20719']);
      await evaluate("ui('runs').value='route-20341';ui('runs').dispatchEvent(new Event('change'))");
      assert.match(await evaluate("ui('source').textContent"),/两条开放路线/);
      assert.match(await evaluate("ui('cycle-summary').textContent"),/开始筑基/);
      assert.equal(await evaluate("ui('route-panel').hidden"),false);
      assert.match(await evaluate("ui('world-results').textContent"),/扣除材料 4 份/);
      await evaluate("ui('runs').value='route-20719';ui('runs').dispatchEvent(new Event('change'))");
      const phase=await evaluate("trace.findIndex(frame=>frame.row.world_events.some(event=>event.kind==='CondensingStarted'))");
      assert.ok(phase>=0);
      await step(phase);
      assert.match(await evaluate("ui('world-results').textContent"),/开始凝结/);
      console.log('Both natural route playbacks are available offline.');
    }
    if(process.env.OBSERVER_PURCHASE_REPLAY){
      await send('Page.navigate',{url:pathToFileURL(join(__dirname,'index.html')).href});
      for(let attempt=0;attempt<60&&!await evaluate('typeof OBS_PURCHASE_RUNS !== "undefined" && document.querySelector("#counter")?.textContent === "1/24"');attempt++)await delay(100);
      assert.deepEqual(await evaluate('Object.keys(OBS_PURCHASE_RUNS).sort()'),
        ['purchase-20341','purchase-20719','purchase-23141','purchase-23609']);
      await evaluate("ui('runs').value='purchase-23141';ui('runs').dispatchEvent(new Event('change'))");
      assert.match(await evaluate("ui('source').textContent"),/求购机会新局/);
      assert.equal(await evaluate("Object.values(OBS_PURCHASE_RUNS).some(run=>run.rows.some(row=>Object.hasOwn(row,'diagnostic_market_truth')))"),false);
      await evaluate("ui('runs').value='purchase-20719';ui('runs').dispatchEvent(new Event('change'))");
      assert.match(await evaluate("ui('source').textContent"),/沿旧档续行/);
      const phase=await evaluate("trace.findIndex(frame=>frame.row.world_events.some(event=>event.kind==='ProvisionalFoundation'))");
      assert.ok(phase>=0);
      await step(phase);
      assert.match(await evaluate("ui('world-results').textContent"),/进入待稳定阶段/);
      const stable=await evaluate("trace.findIndex(frame=>frame.row.world_events.some(event=>event.kind==='FoundationStable'))");
      assert.ok(stable>phase);
      await step(stable);
      assert.match(await evaluate("ui('world-results').textContent"),/筑基稳定/);
      console.log('Natural opportunity and exact-checkpoint continuation are available without exposing diagnostic stock.');
    }
    if(process.env.OBSERVER_MIND_URL){
      const url=process.env.OBSERVER_MIND_URL;
      const reachable=await fetch(url);assert.equal(reachable.status,200,'local observer HTTP unavailable');
      const before=await (await fetch(new URL('/api/player',url))).json(),initialCount=before.background.count;
      const navigation=await send('Page.navigate',{url});assert.ok(!navigation.result.errorText,JSON.stringify(navigation.result));
      const ready='typeof ui === "function" && document.getElementById("player-panel")?.hidden === false';
      for(let attempt=0;attempt<80&&!await evaluate(ready);attempt++)await delay(100);
      assert.ok(await evaluate(ready),await evaluate('location.href+" "+document.body.innerText.slice(0,500)'));
      const askedTo=await evaluate("ui('player-fields').querySelector('[name=to]').value");
      await evaluate("ui('player-verb').value='ask_stock';ui('player-verb').dispatchEvent(new Event('change'));ui('player-form').requestSubmit()");
      for(let attempt=0;attempt<80&&await evaluate("ui('counter').textContent")!==`${initialCount+1}/${initialCount+1}`;attempt++)await delay(100);
      const call=async(path,body)=>{const response=await fetch(new URL(path,url),{method:'POST',headers:{Origin:new URL(url).origin,'Content-Type':'application/json'},body:JSON.stringify(body)});assert.equal(response.status,200,await response.clone().text());return response.json();};
      let payload;
      for(let i=0;i<4;i++)payload=await call('/api/step',{});
      for(let attempt=0;attempt<80&&await evaluate("ui('counter').textContent")!==`${initialCount+5}/${initialCount+5}`;attempt++)await delay(100);
      assert.equal(await evaluate("ui('mind-panel').hidden"),false);
      assert.match(await evaluate("ui('mind-personality').textContent"),/谨慎.*修行/);
      assert.match(await evaluate("ui('mind-choice').textContent"),/本步目标.*毫秒/);
      const state=await (await fetch(new URL('/api/player',url))).json();
      const decisions=state.rows.slice(initialCount).filter(row=>row.mind_decision);
      assert.equal(decisions.length,4);
      assert.ok(decisions.every(row=>['NEURAL_INDIVIDUAL_MIND_V5','NEURAL_INDIVIDUAL_MIND_V51','NEURAL_INDIVIDUAL_MIND_V52','NEURAL_INDIVIDUAL_MIND_V53'].includes(row.source)&&row.mind_decision.model));
      if(['NEURAL_INDIVIDUAL_MIND_V51','NEURAL_INDIVIDUAL_MIND_V52','NEURAL_INDIVIDUAL_MIND_V53'].includes(decisions[0].source)){
        assert.match(await evaluate("ui('mind-agenda').textContent"),/目标议程/);
        assert.match(await evaluate("ui('mind-coverage').textContent"),/进入完整比较/);
      }
      if(['NEURAL_INDIVIDUAL_MIND_V52','NEURAL_INDIVIDUAL_MIND_V53'].includes(decisions[0].source)){
        assert.match(await evaluate("ui('mind-transactions').textContent"),/待处理事务/);
        assert.match(await evaluate("ui('mind-forecast').textContent"),/个人后果估计/);
        if(['buy_request','propose'].includes(decisions.at(-1).action.verb)&&decisions.at(-1).receipt?.accepted){
          assert.doesNotMatch(await evaluate("ui('mind-transactions').textContent"),/当前没有已知往来事务/);
        }
      }
      if(decisions[0].source==='NEURAL_INDIVIDUAL_MIND_V53'){await evaluate("ui('mind-trajectory').parentElement.open=true");assert.match(await evaluate("ui('mind-trajectory').textContent"),/goal\./);assert.match(await evaluate("ui('mind-forecast').textContent"),/后续目标价值/);}
      assert.ok(decisions.some(row=>row.actor===askedTo&&Object.keys(row.context.mind.questions).length>0));
      assert.equal(decisions[0].mind_decision.trace.at(-1).stage,'final');
      await call('/api/control',{command:'save'});
      await call('/api/step',{});
      await call('/api/control',{command:'load'});
      const restored=await (await fetch(new URL('/api/player',url))).json();
      assert.deepEqual(restored.rows,state.rows);
      if(process.env.OBSERVER_SCREENSHOT){const capture=await send('Page.captureScreenshot',{captureBeyondViewport:true});writeFileSync(process.env.OBSERVER_SCREENSHOT,Buffer.from(capture.result.data,'base64'));}
      if(process.env.OBSERVER_MIND_REPORT){
        const hash=path=>require('node:crypto').createHash('sha256').update(readFileSync(path)).digest('hex');
        const sources=Object.fromEntries(['index.html','events.js','goal-history.js','view.js','play.js','smoke.cjs'].map(name=>[name,hash(join(__dirname,name))]));
        writeFileSync(process.env.OBSERVER_MIND_REPORT,JSON.stringify({schema:decisions[0].source==='NEURAL_INDIVIDUAL_MIND_V53'?'mind-browser/0.5.3':decisions[0].source==='NEURAL_INDIVIDUAL_MIND_V52'?'mind-browser/0.5.2':'mind-browser/0.5.1',url,model_manifest_sha256:decisions[0].mind_decision.model,
          source:decisions[0].source,initialCount,new_neural_decisions:decisions.length,structured_inquiry_delivered:true,exact_save_load:true,sources,
          screenshot:process.env.OBSERVER_SCREENSHOT,screenshot_sha256:process.env.OBSERVER_SCREENSHOT?hash(process.env.OBSERVER_SCREENSHOT):null},null,2));
      }
      console.log('Individual mind browser verified: structured inquiry, actual neural decisions, personality, stage trace and exact save/load.');
    }
  } finally {if(socket?.readyState===1){socket.send(JSON.stringify({id:9999,method:'Browser.close'}));socket.close();}else browser.kill();}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
