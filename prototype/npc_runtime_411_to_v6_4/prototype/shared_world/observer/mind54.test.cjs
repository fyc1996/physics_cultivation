const test = require('node:test');
const assert = require('node:assert/strict');
const ui = require('./mind54.js');

const state = {
  now: 3600, revision: 7, row_count: 1,
  model: {identity: 'sha54', source: 'NEURAL_V54', manifest: 'trained.json'},
  player: {id: 'actor.1', options: [{key: 'reply', goal: '合作', objective: 'social', route: 'respond',
    target: 'actor.0', action: {verb: 'respond', terms: {decision: 'accept', to: 'actor.0'}}}]},
  actors: [{id: 'actor.0', name: '<img src=x onerror=evil()>', player: false}, {id: 'actor.1', name: '玩家', player: true}],
  selected: {id: 'actor.0', mind: {values: {honesty: 75}, goals: [{objective: 'social', status: 'active'}],
    obligations: [{id: 'debt', status: 'working'}]}, observation: {self: {name: '林青'}, knowledge: {claim: '只见本人所知'}}},
  rows: [{actor: 'actor.0', at: 3600, source: 'NEURAL_V54', status: 'submitted', decision: {model: 'sha54'}}],
  events: ['proposed', 'replied', 'working', 'completed', 'declined'].map((kind, i) => ({kind, actor: 'actor.0', at: i}))
};

test('renders one selectable map dot per actor and escapes names', () => {
  const html = ui.mapHTML(state.actors, 'actor.0');
  assert.equal((html.match(/data-actor=/g) || []).length, 2);
  assert.match(html, /&lt;img/);
  assert.doesNotMatch(html, /<img/);
  assert.match(html, /aria-pressed="true"/);
});

test('map interaction arrows come only from actual recorded participants', () => {
  const html=ui.mapHTML(state.actors,'actor.0',[
    {at:1,actor:'actor.0',other:'actor.1',kind:'SocialInquiry'},
    {at:2,actor:'actor.1',action:{verb:'wait',terms:{seconds:60}}},
    {at:3,actor:'ghost',other:'actor.0',kind:'SocialProposed'}]);
  assert.equal((html.match(/data-interaction=/g)||[]).length,1);
  assert.match(html,/actor\.0→actor\.1/);
  assert.match(html,/询问/);
  assert.doesNotMatch(html,/ghost/);
});

test('keeps personal knowledge, personality, goals and obligations distinct', () => {
  const html = ui.detailHTML(state.selected);
  for (const word of ['人格', '个人认识', '目标', '义务', 'honesty', '只见本人所知', 'debt']) assert.ok(html.includes(word), word);
  assert.doesNotMatch(html, /我想|内心独白/);
});

test('timeline shows actual lifecycle events and decision provenance', () => {
  const html = ui.timelineHTML(state);
  for (const word of ['提议', '回应', '进行中', '完成', '拒绝', 'NEURAL_V54', 'sha54']) assert.ok(html.includes(word), word);
  assert.equal(ui.phase({status: 'submitted'}).code, 'submitted');
  assert.notEqual(ui.phase({receipt: {accepted: true}, status: 'submitted'}).code, 'completed');
});

test('actual social authority events distinguish reply, refusal and service completion', () => {
  assert.equal(ui.phase({kind: 'SocialResponded', decision: 'accept'}).code, 'replied');
  assert.equal(ui.phase({kind: 'SocialResponded', decision: 'decline'}).code, 'declined');
  assert.equal(ui.phase({kind: 'SocialWorkStarted'}).code, 'working');
  assert.equal(ui.phase({kind: 'SocialWorkCompleted'}).code, 'completed');
  assert.equal(ui.phase({kind: 'SocialRefused'}).code, 'declined');
  assert.match(ui.timelineHTML({rows: [{actor: 'a', at: 0, source: 'neural', mind_decision: {model: 'actual-v54-sha'}}]}), /actual-v54-sha/);
});

test('new social agenda and personal authority obligations appear in inspector', () => {
  const html = ui.detailHTML({mind: {social_agenda: [{objective: 'new-social-goal'}]},
    observation: {interactions: {obligations: [{id: 'personal-service-obligation'}]}}});
  assert.match(html, /new-social-goal/);
  assert.match(html, /personal-service-obligation/);
});

test('player flow offers structured choices without a raw JSON editor', () => {
  const html = ui.choicesHTML(state.player);
  assert.match(html, /value="reply"/);
  assert.match(html, /合作/);
  assert.doesNotMatch(html, /textarea|contenteditable|\{"/);
});

test('legacy structured questions display fields instead of encoded JSON text', () => {
  const html = ui.choiceTermsHTML({action: {terms: {to: 'actor.0', text: '{"mind_v5":1,"kind":"ask","topic":"stock"}'}}});
  assert.match(html, /stock/);
  assert.doesNotMatch(html, /mind_v5|&quot;|\{"/);
});

test('real coordinates are used when present; missing positions are explicitly schematic', () => {
  assert.match(ui.mapHTML([{id: 'a', name: 'A', position: {x: 25, y: 50}}], 'a'), /cx="25" cy="50"/);
  assert.match(ui.mapHTML(state.actors, 'actor.0'), /排布非坐标/);
});

test('busy client rejects overlapping mutations and resets after errors', async () => {
  let release;
  const first = new Promise(resolve => { release = resolve; });
  let calls = 0;
  const client = ui.createClient(async () => {
    calls++;
    await first;
    return {ok: true, json: async () => ({state})};
  });
  const pending = client.post('/api/step', {});
  await assert.rejects(client.post('/api/step', {}), /忙|busy/);
  release();
  await pending;
  assert.equal(calls, 1);
  const failed = ui.createClient(async () => ({ok: false, json: async () => ({error: 'expired'})}));
  await assert.rejects(failed.post('/api/action', {}), /expired/);
  assert.equal(failed.busy, false);
});

// Optional real-browser harness. Run against a dedicated live session:
// $env:MIND54_BROWSER_URL='http://127.0.0.1:6764'; node --test <this file>
// Optional EDGE_PATH and MIND54_SCREENSHOT (absolute PNG destination).
test('Edge CDP: map, selection, player action, step, download and file restore',
  {skip: !process.env.MIND54_BROWSER_URL, timeout: 90000}, async () => {
    const {spawn} = require('node:child_process');
    const fs = require('node:fs');
    const {join} = require('node:path');
    const {tmpdir} = require('node:os');
    const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
    const profile = fs.mkdtempSync(join(tmpdir(), 'mind54-edge-'));
    const downloads = join(profile, 'downloads');
    fs.mkdirSync(downloads);
    const browser = spawn(process.env.EDGE_PATH || 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
      ['--headless', '--disable-gpu', '--disable-extensions', '--no-first-run', '--remote-debugging-port=0',
        `--user-data-dir=${profile}`, 'about:blank'], {windowsHide: true, stdio: 'ignore'});
    let socket;
    const pending = new Map();
    try {
      let port;
      for (let i = 0; i < 100 && !port; i++) {
        await delay(100);
        try { port = Number(fs.readFileSync(join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0]); } catch (_) {}
      }
      assert.ok(port, 'Edge debugging port did not become available');
      const tabs = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
      socket = new WebSocket(tabs.find(t => t.type === 'page').webSocketDebuggerUrl);
      await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
      let serial = 0;
      const errors = [];
      socket.onmessage = event => {
        const message = JSON.parse(event.data);
        if (message.method === 'Runtime.exceptionThrown') errors.push(message.params.exceptionDetails);
        const handler = pending.get(message.id);
        if (handler) {
          pending.delete(message.id); clearTimeout(handler.timer);
          if (message.error) handler.reject(new Error(JSON.stringify(message.error)));
          else handler.resolve(message.result);
        }
      };
      const send = (method, params = {}) => new Promise((resolve, reject) => {
        const id = ++serial;
        const timer = setTimeout(() => { pending.delete(id); reject(new Error(`CDP timeout: ${method}`)); }, 15000);
        pending.set(id, {resolve, reject, timer});
        socket.send(JSON.stringify({id, method, params}));
      });
      const evaluate = async expression => {
        const result = await send('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
        assert.ok(!result.exceptionDetails, JSON.stringify(result.exceptionDetails));
        return result.result.value;
      };
      const waitFor = async expression => {
        for (let i = 0; i < 120; i++) {
          if (await evaluate(expression)) return;
          await delay(150);
        }
        assert.fail(`Browser condition timed out: ${expression}`);
      };
      await send('Runtime.enable');
      await send('Page.enable');
      await send('Browser.setDownloadBehavior', {behavior: 'allow', downloadPath: downloads});
      await send('Page.navigate', {url: process.env.MIND54_BROWSER_URL});
      await waitFor('document.querySelectorAll("#map circle[data-actor]").length > 0 && !document.querySelector("#step").disabled');
      const initial = await evaluate('fetch("/api/state").then(r=>r.json())');
      assert.equal(await evaluate('document.querySelectorAll("#map circle[data-actor]").length'), initial.actors.length);
      assert.equal(await evaluate('document.querySelectorAll("textarea,[contenteditable=true]").length'), 0);
      assert.match(await evaluate('document.querySelector(".private-label").textContent'), /开发者私有/);
      await evaluate('document.querySelector("#roster button:last-child").click()');
      await waitFor(`document.querySelector('#detail-heading').textContent === ${JSON.stringify(initial.actors.at(-1).name)}`);
      if (initial.player.id && initial.player.options.length) {
        await evaluate('document.querySelector("#action-form").requestSubmit()');
        await waitFor('document.querySelector("#receipt").textContent.includes("实际命令收据")');
      }
      await evaluate('document.querySelector("#save").click()');
      let savePath;
      for (let i = 0; i < 120 && !savePath; i++) {
        await delay(150);
        const name = fs.readdirSync(downloads).find(n => n.endsWith('.json'));
        if (name) savePath = join(downloads, name);
      }
      assert.ok(savePath, 'Save download did not complete');
      const checkpoint = JSON.parse(fs.readFileSync(savePath, 'utf8'));
      assert.equal(checkpoint.schema, 'mind54-observer/1');
      assert.equal(checkpoint.model.identity, initial.model.identity);
      const savedState = await evaluate('fetch("/api/state").then(r=>r.json())');
      await waitFor('!document.querySelector("#step").disabled');
      await evaluate('document.querySelector("#step").click()');
      await waitFor(`!document.querySelector('#step').disabled && document.querySelector('#status').textContent.includes('新')`);
      const stepped = await evaluate('fetch("/api/state").then(r=>r.json())');
      assert.ok(stepped.revision > savedState.revision);
      const tree = await send('DOM.getDocument');
      const input = await send('DOM.querySelector', {nodeId: tree.root.nodeId, selector: '#load'});
      await send('DOM.setFileInputFiles', {nodeId: input.nodeId, files: [savePath]});
      await waitFor('document.querySelector("#receipt").textContent.includes("已恢复存档边界")');
      const restored = await evaluate('fetch("/api/save",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"}).then(r=>r.json())');
      assert.deepEqual(restored.checkpoint, checkpoint);
      assert.deepEqual(errors, [], 'Browser JavaScript errors');
      assert.equal(await evaluate('document.documentElement.scrollWidth <= window.innerWidth'), true);
      if (process.env.MIND54_SCREENSHOT) {
        const screenshot = await send('Page.captureScreenshot', {format: 'png', captureBeyondViewport: true});
        fs.writeFileSync(process.env.MIND54_SCREENSHOT, Buffer.from(screenshot.data, 'base64'));
      }
    } finally {
      for (const handler of pending.values()) { clearTimeout(handler.timer); handler.reject(new Error('CDP closed')); }
      if (socket) socket.close();
      browser.kill(); // Only the headless process started by this test.
      // Keep this test's temporary profile and download for inspection.
    }
  });
