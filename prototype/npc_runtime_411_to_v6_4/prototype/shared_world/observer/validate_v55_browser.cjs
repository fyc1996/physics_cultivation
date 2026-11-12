/* Real Edge acceptance sidecar. Importing or --self-test never launches a browser. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

const ROOT = path.resolve(__dirname, '../../..');
const DEFAULT_PLAYWRIGHT = 'C:/Users/23124/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright';
const DEFAULT_EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const HELP = `Real v55 Edge acceptance (requires an already running trained-model service).
Usage: node validate_v55_browser.cjs [BASE_URL] SCREENSHOT.png
   or: node validate_v55_browser.cjs --base-url http://127.0.0.1:6766 --screenshot PATH.png
Optional: --evidence PATH.json --edge PATH --playwright PATH --timeout-ms 60000 --overwrite
Outputs: desktop PNG, .mobile.png, JSON evidence and the actual .checkpoint.json download.
Failure: nonzero exit, JSON failure details and a .failure.png when possible.
--self-test performs offline checks only. --help does not launch anything.
The harness advances the live session and leaves it paused at its downloaded save boundary.`;

function parseArgs(argv) {
  const values = {}, positional = [];
  for (let i=0;i<argv.length;i++) {
    const token = argv[i];
    if (token === '--overwrite') { values.overwrite = true; continue; }
    if (token.startsWith('--')) {
      assert(['--base-url','--screenshot','--evidence','--edge','--playwright','--timeout-ms'].includes(token), 'unknown argument: '+token);
      assert(i+1<argv.length && !argv[i+1].startsWith('--'), 'missing value: '+token);
      values[token.slice(2)] = argv[++i];
    } else positional.push(token);
  }
  if (positional[0]?.startsWith('http')) {
    assert(!values['base-url'], 'base URL specified twice');
    values['base-url'] = positional.shift();
  }
  if (positional.length) {
    assert(!values.screenshot, 'screenshot specified twice');
    values.screenshot = positional.shift();
  }
  assert(!positional.length, 'unexpected positional arguments');
  const url = new URL(values['base-url'] || 'http://127.0.0.1:6766');
  assert(url.protocol === 'http:' && ['127.0.0.1','localhost'].includes(url.hostname) &&
    !url.username && !url.password && url.pathname === '/' && !url.search && !url.hash,
    'base URL must be a loopback HTTP origin');
  assert(!['6764','6765'].includes(url.port), '6764/6765 are preserved services; use v55');
  assert(values.screenshot && /\.png$/i.test(values.screenshot), 'screenshot PATH.png is required');
  const screenshot = path.resolve(values.screenshot), stem = screenshot.slice(0,-4);
  const result = {baseURL:url.origin, screenshot, mobile:stem+'.mobile.png',
    evidence:path.resolve(values.evidence || stem+'.json'), checkpoint:stem+'.checkpoint.json',
    failure:stem+'.failure.png', edge:values.edge || process.env.EDGE_PATH || DEFAULT_EDGE,
    playwright:values.playwright || process.env.PLAYWRIGHT_PATH || DEFAULT_PLAYWRIGHT,
    timeout:Number(values['timeout-ms'] || 60000), overwrite:Boolean(values.overwrite)};
  assert(Number.isInteger(result.timeout) && result.timeout>=1000 && result.timeout<=300000, 'timeout must be 1000–300000 ms');
  const outputs = [result.screenshot,result.mobile,result.evidence,result.checkpoint,result.failure];
  assert(new Set(outputs.map(p=>p.toLowerCase())).size===outputs.length, 'output paths must differ');
  return result;
}

function canonical(value) {
  if (Array.isArray(value)) return '['+value.map(canonical).join(',')+']';
  if (value && typeof value === 'object') return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+canonical(value[k])).join(',')+'}';
  return JSON.stringify(value);
}
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const stateHash = value => sha(canonical(value));

function validateState(state, expectedIdentity) {
  assert.equal(state?.schema,'mind55-observer/1','actual v55 observer required');
  assert.equal(state.model?.source,'NEURAL_INDIVIDUAL_MIND_V55','actual neural v55 source required; Teacher is not accepted');
  assert(/^[a-f0-9]{64}$/i.test(state.model.identity || ''),'SHA256 model identity required');
  assert(typeof state.model.manifest==='string' && state.model.manifest,'model manifest path required');
  if (expectedIdentity) assert.equal(state.model.identity,expectedIdentity,'model changed during browser test');
  assert(Number.isInteger(state.revision) && Number.isInteger(state.now),'actual revision/clock required');
  assert(Array.isArray(state.actors) && state.actors.some(a=>!a.player && a.alive),'live NPC required');
  assert(state.player?.id && Array.isArray(state.player.options),'player mode required for action acceptance');
  return state;
}

function selectChoice(options) {
  const rank = ['inquire','thanks','apology','inform','travel','organization_join'];
  const choices = options.filter(c=>c && typeof c.key==='string' && c.action?.verb &&
    c.action.verb!=='wait' && c.action.terms && typeof c.action.terms==='object');
  assert(choices.length,'no current player candidate; acceptance cannot be skipped');
  return [...choices].sort((a,b)=>{
    const order = c => rank.includes(c.action.verb) ? rank.indexOf(c.action.verb) : rank.length;
    return order(a)-order(b);
  })[0];
}

function verifyManifest(state) {
  const manifest = path.resolve(ROOT,state.model.manifest);
  const bytes = fs.readFileSync(manifest), meta = JSON.parse(bytes);
  assert.equal(sha(bytes),state.model.identity,'served identity must match actual manifest bytes');
  assert.equal(meta.schema,'mind-checkpoint/0.5.5'); assert.equal(meta.width,504);
  assert(Number.isInteger(meta.updates) && meta.updates>0,'manifest must record actual training updates');
  assert(meta.checkpoint && path.basename(meta.checkpoint)===meta.checkpoint,'checkpoint basename required');
  const weights = path.resolve(path.dirname(manifest),meta.checkpoint);
  assert.equal(sha(fs.readFileSync(weights)),meta.checkpoint_sha256,'actual trained weight hash');
  assert(meta.sources && Object.keys(meta.sources).length,'model source binding required');
  for (const [file,hash] of Object.entries(meta.sources)) {
    assert.equal(sha(fs.readFileSync(path.resolve(ROOT,file))),hash,'bound source changed: '+file);
  }
  return {manifest,manifest_sha256:state.model.identity,checkpoint:weights,
    checkpoint_sha256:meta.checkpoint_sha256,updates:meta.updates,device:meta.device,
    sources_sha256:meta.sources_sha256,accepted:meta.accepted};
}

async function run(args) {
  const outputs = [args.screenshot,args.mobile,args.evidence,args.checkpoint,args.failure];
  for (const file of outputs) {
    assert(args.overwrite || !fs.existsSync(file),'refusing to overwrite existing output: '+file);
  }
  for (const file of outputs) fs.mkdirSync(path.dirname(file),{recursive:true});
  const evidence = {schema:'mind55-browser-acceptance/1',url:args.baseURL,
    started_at:new Date().toISOString(),passed:false,actual_edge:false,
    harness:__filename,harness_sha256:sha(fs.readFileSync(__filename)),checks:[],
    javascript_errors:[],unhandled_rejections:[],console_errors:[],http_errors:[],request_failures:[],artifacts:[]};
  let browser, page, context, identity;
  const checked = (name,details={}) => evidence.checks.push({name,passed:true,...details});
  try {
    assert.equal(path.basename(args.edge).toLowerCase(),'msedge.exe','explicit Microsoft Edge executable required');
    assert(fs.existsSync(args.edge),'existing Edge executable not found');
    const {chromium} = require(args.playwright);
    evidence.playwright = require(path.join(args.playwright,'package.json')).version;
    browser = await chromium.launch({executablePath:args.edge,headless:true,timeout:args.timeout});
    evidence.actual_edge = true; evidence.edge = args.edge; evidence.browser_version = browser.version();
    context = await browser.newContext({viewport:{width:1440,height:1000},acceptDownloads:true});
    page = await context.newPage(); page.setDefaultTimeout(args.timeout);
    page.setDefaultNavigationTimeout(args.timeout);
    page.on('pageerror',error=>evidence.javascript_errors.push(String(error.stack || error)));
    page.on('console',message=>{if(message.type()==='error') evidence.console_errors.push({text:message.text(),location:message.location()});});
    page.on('requestfailed',request=>evidence.request_failures.push({url:request.url(),error:request.failure()?.errorText}));
    page.on('response',response=>{if(response.status()>=400) evidence.http_errors.push({url:response.url(),status:response.status()});});
    await page.addInitScript(()=>{
      window.__v55AcceptanceRejections=[];
      window.addEventListener('unhandledrejection',event=>window.__v55AcceptanceRejections.push(String(event.reason?.stack || event.reason)));
    });
    const api = async (route,body) => {
      const result = await page.evaluate(async ({route,body})=>{
        const response=await fetch(route,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
        return {status:response.status,payload:await response.json()};
      },{route,body});
      assert.equal(result.status,200,route+': '+JSON.stringify(result.payload));
      return result.payload;
    };
    const read = async () => validateState(await api('/api/state'),identity);
    const idle = () => page.waitForFunction(()=>!document.getElementById('step')?.disabled);
    const uiPost = async (route,trigger,status=200) => {
      const [response] = await Promise.all([
        page.waitForResponse(r=>new URL(r.url()).pathname===route && r.request().method()==='POST'), trigger()
      ]);
      const payload = await response.json();
      assert.equal(response.status(),status,route+': '+JSON.stringify(payload));
      await idle();
      if (payload.state) validateState(payload.state,identity);
      return payload;
    };
    const step = async () => (await uiPost('/api/step',()=>page.locator('#step').click())).state;
    const screenshot = async (file,label) => {
      await page.screenshot({path:file,fullPage:true,animations:'disabled',timeout:args.timeout});
      evidence.artifacts.push({kind:label,path:file,sha256:sha(fs.readFileSync(file))});
    };

    await page.goto(args.baseURL,{waitUntil:'domcontentloaded'});
    await page.locator('#roster button').first().waitFor(); await idle();
    let state = await read(); identity=state.model.identity;
    evidence.model = {source:state.model.source,identity,execution_driver:state.model.execution_driver,
      observer_source:state.model.observer_source,...verifyManifest(state)};
    checked('actual_trained_model_and_bound_sources',{identity,updates:evidence.model.updates});
    assert((await page.locator('#provenance').innerText()).includes(identity),'rendered model identity');
    assert((await page.locator('#provenance').innerText()).includes(state.model.source),'rendered neural source');

    const npc = state.actors.filter(a=>!a.player && a.alive).at(-1);
    const selectedResponse = page.waitForResponse(r=>new URL(r.url()).pathname==='/api/state' && new URL(r.url()).searchParams.get('actor')===npc.id);
    const [selected] = await Promise.all([selectedResponse,page.locator('#roster button').filter({has:page.locator(':scope')}).evaluateAll((buttons,id)=>{
      const button=buttons.find(b=>b.dataset.actor===id); if(!button) throw new Error('NPC roster button absent'); button.click();
    },npc.id)]);
    const selectedState=validateState(await selected.json(),identity);
    assert.equal(selectedState.selected.id,npc.id);
    await page.waitForFunction(id=>[...document.querySelectorAll('#roster button')].some(b=>b.dataset.actor===id&&b.getAttribute('aria-pressed')==='true'),npc.id);
    assert((await page.locator('#detail').innerText()).includes('个人目标'),'goal panel present');
    checked('select_npc_and_personal_goals',{actor:npc.id});

    await page.selectOption('#steps','1'); await page.selectOption('#seconds','86400');
    const priorRevision=state.revision, priorNow=state.now;
    let neuralRow;
    for(let attempt=0;attempt<4 && !neuralRow;attempt++) {
      const before=new Set((state.rows||[]).map(r=>stateHash(r)));
      state=await step();
      neuralRow=state.rows.find(r=>!before.has(stateHash(r)) && r.source==='NEURAL_INDIVIDUAL_MIND_V55' && r.mind_decision);
    }
    assert(state.revision>priorRevision && state.now>=priorNow,'step must reach an actual new boundary');
    assert(neuralRow,'bounded steps produced no actual neural decision');
    assert.equal(neuralRow.mind_decision.model,identity);
    assert(neuralRow.goal_id && neuralRow.personal_before?.goals.some(g=>g.id===neuralRow.goal_id),'selected goal existed before action');
    const scored=neuralRow.mind_decision.scored_choices;
    const chosen=scored.filter(c=>c.chosen);
    assert.equal(chosen.length,1); assert(Number.isFinite(chosen[0].score));
    assert.deepEqual(chosen[0].action,neuralRow.action);
    checked('step_real_goal_route_scores_receipt',{actor:neuralRow.actor,goal_id:neuralRow.goal_id,
      selected:chosen[0],receipt:neuralRow.receipt || null,work_after:neuralRow.work_after || null});

    const autoResponse=page.waitForResponse(r=>new URL(r.url()).pathname==='/api/step' && r.request().method()==='POST');
    const [autoReply] = await Promise.all([autoResponse,(async()=>{
      await page.locator('#auto').click();
      assert.equal(await page.locator('#auto').getAttribute('aria-pressed'),'true');
      await page.locator('#auto').click();
    })()]);
    assert.equal(autoReply.status(),200); await idle();
    assert.equal(await page.locator('#auto').getAttribute('aria-pressed'),'false');
    const paused=await read(); await page.waitForTimeout(1100); state=await read();
    assert.equal(state.revision,paused.revision,'pause must stop future requests after in-flight decision');
    assert.equal(state.now,paused.now);
    checked('auto_start_pause_and_settle',{revision:state.revision,now:state.now});

    const attempted=[]; let accepted;
    for(let attempt=0;attempt<4 && !accepted;attempt++) {
      state=await read();
      const choice=selectChoice(state.player.options.filter(c=>!attempted.some(a=>a.key===c.key)));
      await page.selectOption('#choice',choice.key);
      const result=await uiPost('/api/action',()=>page.locator('#act').click());
      const row=result.state.rows.at(-1);
      assert.equal(row.source,'player'); assert.deepEqual(row.action,choice.action);
      assert.equal(typeof row.receipt?.accepted,'boolean');
      attempted.push({key:choice.key,action:choice.action,receipt:row.receipt});
      if(row.receipt.accepted) accepted=row;
    }
    assert(accepted,'no offered player action was accepted; do not report only submission as success');
    checked('dynamic_player_candidate_submission',{attempts:attempted,accepted_receipt:accepted.receipt});

    // Make the visible menu stale through a real independent same-origin request.
    // No route interception, synthetic server response or runtime state injection.
    const menu=await read(), staleChoice=selectChoice(menu.player.options);
    await page.selectOption('#choice',staleChoice.key);
    const invalidator=await api('/api/step',{count:1,seconds:1});
    assert(invalidator.state.revision>menu.revision);
    const beforeStale=(await api('/api/save',{})).checkpoint;
    const stale=await uiPost('/api/action',()=>page.locator('#act').click(),400);
    assert.match(stale.error,/过期|stale/i);
    await page.waitForFunction(()=>document.getElementById('status').classList.contains('error') && /过期|stale/i.test(document.getElementById('status').textContent));
    const afterStale=(await api('/api/save',{})).checkpoint;
    assert.deepEqual(afterStale,beforeStale,'rejected stale menu must not mutate saved session');
    state=await read();
    const renderedKeys=await page.locator('#choice option').evaluateAll(options=>options.map(o=>o.value).filter(Boolean));
    assert.deepEqual(renderedKeys,state.player.options.map(c=>c.key),'stale handling must refresh real menu');
    checked('real_stale_menu_rejected_and_ui_recovers',{status:400,error:stale.error,
      before_sha256:stateHash(beforeStale),after_sha256:stateHash(afterStale)});

    const downloadPromise=page.waitForEvent('download');
    const [download,saveReply]=await Promise.all([downloadPromise,uiPost('/api/save',()=>page.locator('#save').click())]);
    assert.equal(await download.failure(),null);
    await download.saveAs(args.checkpoint);
    const saved=JSON.parse(fs.readFileSync(args.checkpoint,'utf8'));
    assert.deepEqual(saved,saveReply.checkpoint,'downloaded bytes must describe actual server save');
    assert.equal(saved.schema,'mind55-observer/1'); assert.equal(saved.runtime.schema,'mind-runtime/0.5.5');
    assert.equal(saved.model.identity,identity); assert.equal(saved.runtime.model,identity);
    assert.equal(saved.runtime.source,'NEURAL_INDIVIDUAL_MIND_V55');
    evidence.artifacts.push({kind:'actual_ui_checkpoint_download',path:args.checkpoint,
      sha256:sha(fs.readFileSync(args.checkpoint)),suggested_filename:download.suggestedFilename()});
    await step();
    const changed=(await api('/api/save',{})).checkpoint;
    assert.notEqual(stateHash(changed),stateHash(saved),'world must change before restore assertion');
    await uiPost('/api/load',()=>page.locator('#load').setInputFiles(args.checkpoint));
    const restored=(await api('/api/save',{})).checkpoint;
    assert.deepEqual(restored,saved,'same-model UI upload must restore exact checkpoint including history');
    state=await read();
    checked('actual_download_change_upload_exact_same_model_restore',{
      saved_sha256:stateHash(saved),changed_sha256:stateHash(changed),restored_sha256:stateHash(restored)});

    const inspectReply=page.waitForResponse(r=>new URL(r.url()).pathname==='/api/state' && new URL(r.url()).searchParams.get('actor')===neuralRow.actor);
    await page.locator('#roster button').evaluateAll((buttons,id)=>buttons.find(b=>b.dataset.actor===id).click(),neuralRow.actor);
    const inspected=validateState(await (await inspectReply).json(),identity);
    assert(inspected.selected.mind.personal_goals.some(g=>g.id===neuralRow.goal_id),'inspect actual pre-existing neural goal');
    await page.waitForFunction(()=>document.querySelector('#detail .goal-card'));
    checked('inspect_executed_npc_goal_on_screen',{actor:neuralRow.actor,goal:neuralRow.goal_id});

    for(const [label,viewport,file] of [['desktop',{width:1440,height:1000},args.screenshot],
                                      ['mobile',{width:390,height:844},args.mobile]]) {
      await page.setViewportSize(viewport); await idle();
      const geometry=await page.evaluate(()=>({innerWidth,scrollWidth:document.documentElement.scrollWidth,
        mapCount:document.querySelectorAll('#map svg').length,goalText:document.getElementById('detail').textContent.includes('个人目标')}));
      assert(geometry.scrollWidth<=viewport.width+2,label+' has horizontal page overflow');
      assert.equal(geometry.mapCount,1); assert(geometry.goalText);
      assert(await page.locator('#step').isVisible()); assert(await page.locator('#save').isVisible());
      assert.equal(await page.locator('#auto').getAttribute('aria-pressed'),'false');
      await screenshot(file,label+'_screenshot'); checked(label+'_layout_and_controls',{viewport,geometry});
    }
    evidence.unhandled_rejections=await page.evaluate(()=>window.__v55AcceptanceRejections);
    assert.deepEqual(evidence.javascript_errors,[],'uncaught browser JavaScript errors');
    assert.deepEqual(evidence.unhandled_rejections,[],'unhandled browser promise rejection');
    assert.deepEqual(evidence.request_failures,[],'browser request failed');
    const badHTTP=evidence.http_errors.filter(r=>!(r.status===400 && new URL(r.url).pathname==='/api/action') &&
      !(r.status===404 && new URL(r.url).pathname==='/favicon.ico'));
    assert.deepEqual(badHTTP,[],'unexpected HTTP failures');
    assert.equal(evidence.http_errors.filter(r=>r.status===400 && new URL(r.url).pathname==='/api/action').length,1,'exactly one expected stale rejection');
    const badConsole=evidence.console_errors.filter(r=>!r.text.startsWith('Failed to load resource:'));
    assert.deepEqual(badConsole,[],'unexpected console errors');
    checked('no_uncaught_js_or_unexpected_network_errors',{expected_stale_status:400});
    evidence.final={model:state.model.identity,revision:state.revision,now:state.now,paused:true};
    evidence.passed=true;
  } catch(error) {
    evidence.failure={message:String(error.message || error),stack:String(error.stack || error)};
    if(page) {
      try {
        evidence.unhandled_rejections=await page.evaluate(()=>window.__v55AcceptanceRejections || []);
        await page.screenshot({path:args.failure,fullPage:true,timeout:Math.min(args.timeout,10000)});
        evidence.artifacts.push({kind:'failure_screenshot',path:args.failure,sha256:sha(fs.readFileSync(args.failure))});
      } catch(captureError) {evidence.failure.capture_error=String(captureError);}
    }
  } finally {
    // Close only the browser created here; the live Python server is untouched.
    if(browser) {
      try {await browser.close();} catch(error) {evidence.passed=false;evidence.close_error=String(error);}
    }
    evidence.finished_at=new Date().toISOString();
    fs.writeFileSync(args.evidence,JSON.stringify(evidence,null,2)+'\n',{flag:args.overwrite?'w':'wx'});
  }
  console.log(JSON.stringify({passed:evidence.passed,evidence:args.evidence,artifacts:evidence.artifacts}));
  if(!evidence.passed) throw new Error(evidence.failure?.message || evidence.close_error || 'browser acceptance failed');
  return evidence;
}

function selfTest() {
  assert.throws(() => parseArgs(['--base-url', 'https://example.com', '--screenshot', 'x.png']), /loopback/);
  assert.throws(() => parseArgs(['http://127.0.0.1:6765', 'x.png']), /preserved/);
  const args = parseArgs(['http://127.0.0.1:6766', 'capture.png']);
  assert.equal(args.baseURL, 'http://127.0.0.1:6766');
  assert.match(args.mobile, /capture\.mobile\.png$/);
  assert.notEqual(args.evidence, args.screenshot);
  assert.throws(() => parseArgs(['--screenshot', 'x.jpg']), /\.png/);
  const state = {schema:'mind55-observer/1', revision:1, now:10,
    model:{source:'NEURAL_INDIVIDUAL_MIND_V55',identity:'a'.repeat(64),manifest:'real.json'},
    player:{id:'p',options:[]},actors:[{id:'n',player:false,alive:true},{id:'p',player:true,alive:true}]};
  assert.equal(validateState(state).model.identity, 'a'.repeat(64));
  assert.throws(() => validateState({...state,model:{...state.model,source:'BOOTSTRAP_GOAL_PREFERENCE_V55'}}), /neural/);
  assert.throws(() => validateState({...state,model:{...state.model,identity:'test-teacher'}}), /identity/);
  assert.equal(selectChoice([{key:'travel',action:{verb:'travel',terms:{place:'fields'}}},
    {key:'ask',action:{verb:'inquire',terms:{to:'n',topic:'money'}}}]).key, 'ask');
  assert.throws(() => selectChoice([]), /candidate/);
  assert.equal(canonical({b:2,a:[{d:4,c:3}]}),canonical({a:[{c:3,d:4}],b:2}));
  console.log('Offline harness checks passed; no browser, server, HTTP or artifacts used.');
}

module.exports={parseArgs,canonical,validateState,selectChoice,verifyManifest,run,selfTest};
if (require.main === module) {
  if(process.argv.includes('--help')) console.log(HELP);
  else if(process.argv.includes('--self-test')) selfTest();
  else {
    try {run(parseArgs(process.argv.slice(2))).catch(error=>{console.error(error.stack || error);process.exitCode=1;});}
    catch(error) {console.error(error.message);process.exitCode=1;}
  }
}
