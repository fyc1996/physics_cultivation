/* Real Edge checks against an already running experimental v6.2 service. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {isDeepStrictEqual} = require('node:util');
const {parseArgs} = require('./validate_v55_browser.cjs');

async function run(args, spectate, deep, version, commission) {
  for (const file of [args.evidence, args.checkpoint, args.screenshot, args.mobile, args.failure]) {
    assert(args.overwrite || !fs.existsSync(file), 'output already exists: ' + file);
    fs.mkdirSync(path.dirname(file), {recursive: true});
  }
  assert.equal(path.basename(args.edge).toLowerCase(), 'msedge.exe');
  const {chromium} = require(args.playwright);
  const evidence = {passed: false, version, mode: spectate ? 'spectator' : 'player', url: args.baseURL,
    javascript_errors: [], request_failures: []};
  let browser, page, identity;
  try {
    browser = await chromium.launch({executablePath: args.edge, headless: true, timeout: args.timeout});
    evidence.edge = browser.version();
    page = await browser.newPage({viewport: {width: 1440, height: 1000}, acceptDownloads: true});
    page.setDefaultTimeout(args.timeout);
    page.on('pageerror', error => evidence.javascript_errors.push(error.message));
    page.on('requestfailed', request => evidence.request_failures.push(request.url()));
    const request = async (route, body) => {
      const response = await page.evaluate(async ({route, body}) => {
        const response = await fetch(route, body === undefined ? {cache: 'no-store'} : {
          method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
        });
        return {status: response.status, payload: await response.json()};
      }, {route, body});
      assert.equal(response.status, 200, JSON.stringify(response));
      return response.payload;
    };
    function validate(state) {
      assert.equal(state.mode, evidence.mode);
      assert.equal(state.model.observer_source.version, version);
      if (version === 'v6.4') {
        assert.equal(state.model.source, 'TRAINED_PROPOSAL_BRAIN_V64');
      } else if (version === 'v6.3') {
        assert.equal(state.model.source, 'INHERITED_FOLLOWTHROUGH_BRAIN_V63');
      } else {
        assert.match(state.model.source, /^(WARM_STARTED|TRAINED)_PLAN_BRAIN_V62$/);
      }
      assert.match(state.model.identity, /^[a-f0-9]{64}$/);
      if (identity) assert.equal(state.model.identity, identity);
      if (!spectate) {
        assert.equal(state.developer_view, false);
        assert.equal(state.selected.id, state.player.id);
        assert(state.rows.every(row => row.actor === state.player.id && !row.mind_decision));
        assert(state.actors.filter(actor => !actor.player).every(actor => actor.position === undefined));
      }
      return state;
    }
    const read = async (actor) => validate(await request('/api/state' + (actor ? '?actor=' + encodeURIComponent(actor) : '')));
    const idle = () => page.waitForFunction(() => !document.getElementById('step').disabled);
    const post = async (route, action) => {
      const [response] = await Promise.all([
        page.waitForResponse(r => new URL(r.url()).pathname === route && r.request().method() === 'POST'),
        action(),
      ]);
      const result = await response.json();
      assert.equal(response.status(), 200, JSON.stringify(result));
      await idle();
      if (result.state) validate(result.state);
      return result;
    };
    const step = async () => (await post('/api/step', () => page.locator('#step').click())).state;

    await page.goto(args.baseURL);
    await page.locator('#roster button').first().waitFor();
    let state = await read();
    identity = state.model.identity;
    evidence.model = state.model;
    assert((await page.locator('#provenance').textContent()).includes(identity));
    const npc = state.actors.find(actor => !actor.player);
    assert(npc);
    await page.selectOption('#steps', '8');
    if (spectate) {
      assert.equal(state.player.id, null);
      assert.equal(state.developer_view, true);
      state = await step();
      const row = state.rows.find(row => row.mind_decision?.plans_compared?.length > 1);
      assert(row, 'no recorded choice among multiple plans');
      assert.equal(row.mind_decision.model, identity);
      const chosen = row.mind_decision.plans_compared.filter(plan => plan.selected);
      assert.equal(chosen.length, 1);
      assert.deepEqual(chosen[0].action, row.action);
      assert.equal(chosen[0].goal_id, row.goal_id);
      for (const key of ['family', 'feasibility', 'reason', 'earliest_start', 'expected_finish',
        'deadline', 'steps', 'evidence', 'prediction']) assert(Object.hasOwn(chosen[0], key), key);
      assert(Object.values(chosen[0].prediction).every(Number.isFinite));
      const plan = page.locator('.plans-compared').first();
      await plan.locator(':scope > summary').click();
      const selected = plan.locator('.compared-plan').filter({hasText: '已选'}).first();
      await selected.locator(':scope > summary').click();
      assert(await selected.getByText('结果估计', {exact: true}).isVisible());
      evidence.plan_comparison = {actor: row.actor, chosen: chosen[0], alternatives: row.mind_decision.plans_compared.length};
      if (deep) {
        const replies = {
          journey_respond: ['journey_propose', 'proposal'],
          society_respond: ['society_propose', 'proposal'],
          news_answer: ['news_ask', 'inquiry'],
          news_decline: ['news_ask', 'inquiry'],
          refuse: ['inquire', 'inquiry'],
          inform: ['inquire', 'inquiry'],
        };
        const decisions = new Map();
        let exchange;
        for (let i = 0; i < 45 && !exchange; i++) {
          for (const action of state.rows) {
            const ref = action.receipt?.reference;
            if (ref && action.receipt.accepted) decisions.set(ref, action);
            const pair = replies[action.action.verb];
            const opening = pair && decisions.get(action.action.terms[pair[1]]);
            if (opening && action.receipt?.accepted && opening.action.verb === pair[0]
                && opening.actor !== action.actor && opening.action.terms.to === action.actor) {
              exchange = {opening: opening.action, opening_actor: opening.actor, reference: opening.receipt.reference,
                          reply: action.action, replying_actor: action.actor, at: action.at};
              break;
            }
          }
          if (!exchange) state = await step();
        }
        assert(exchange, 'no autonomous proposal and independent reply in the observed window');
        evidence.autonomous_exchange = exchange;

        let snapshot;
        const activeJobs = (checkpoint) => {
          let runtime = checkpoint.runtime;
          while (runtime && !runtime.world) runtime = runtime.runtime;
          return Object.values(runtime?.world.social_v55?.jobs || {});
        };
        for (let i = 0; i < 8; i++) {
          snapshot = (await request('/api/save', {})).checkpoint;
          if (activeJobs(snapshot).length) break;
          await step();
        }
        assert(activeJobs(snapshot).length, 'no active work at the save boundary');
        fs.writeFileSync(args.checkpoint, JSON.stringify(snapshot), {flag: args.overwrite ? 'w' : 'wx'});
        await step();
        const changed = (await request('/api/save', {})).checkpoint;
        assert(!isDeepStrictEqual(changed.runtime, snapshot.runtime));
        await post('/api/load', () => page.locator('#load').setInputFiles(args.checkpoint));
        const restored = (await request('/api/save', {})).checkpoint;
        assert(isDeepStrictEqual(restored.runtime, snapshot.runtime));
        evidence.in_flight_restore = {active_jobs: activeJobs(restored).length, exact_runtime: true};
      }
    } else {
      assert(state.player.id);
      await read(npc.id);
      assert(await page.locator('#roster button[data-actor="' + npc.id + '"]').isDisabled());
      const preferred = commission ? ['commission_deliver'] : ['inquire', 'news_ask', 'thanks', 'travel', 'organization_join'];
      const choices = preferred.flatMap(verb => state.player.options.filter(choice => choice.action.verb === verb));
      let accepted;
      for (const choice of choices) {
        if (!state.player.options.some(current => current.key === choice.key)) continue;
        await page.selectOption('#choice', choice.key);
        state = (await post('/api/action', () => page.locator('#act').click())).state;
        const row = state.rows.at(-1);
        assert.equal(row.source, 'player');
        assert.deepEqual(row.action, choice.action);
        if (row.receipt.accepted) { accepted = row; break; }
      }
      assert(accepted, 'no offered player action received an accepted world receipt');
      if (commission) {
        const order = state.selected.observation.commissions.find(row => row.id === accepted.action.terms.order);
        assert(order && order.delivered >= 3 && order.paid === order.delivered * order.unit_price);
      }
      assert(await page.getByText('实际命令收据', {exact: true}).isVisible());
      evidence.player_action = accepted;
      const revision = state.revision;
      state = await step();
      assert(state.revision > revision);
      await read(npc.id);

      const [download, response] = await Promise.all([
        page.waitForEvent('download'), post('/api/save', () => page.locator('#save').click()),
      ]);
      assert.match(download.suggestedFilename(), new RegExp('^mind' + version.slice(1).replace('.', '') + '-'));
      assert.equal(await download.failure(), null);
      await download.saveAs(args.checkpoint);
      const downloaded = JSON.parse(fs.readFileSync(args.checkpoint, 'utf8'));
      assert.deepEqual(downloaded, response.checkpoint);
      assert.deepEqual(Object.keys(downloaded).sort(), ['schema', 'sealed', 'snapshot_tag']);
      assert.equal(downloaded.schema, 'mind62-player-save/1');
      assert.match(downloaded.snapshot_tag, /^[a-f0-9]{64}$/);
      const before = await read();
      await step();
      const changed = (await request('/api/save', {})).checkpoint;
      assert.notEqual(changed.snapshot_tag, downloaded.snapshot_tag);
      await post('/api/load', () => page.locator('#load').setInputFiles(args.checkpoint));
      const restored = (await request('/api/save', {})).checkpoint;
      assert.equal(restored.snapshot_tag, downloaded.snapshot_tag, 'full save state differs after upload');
      const after = await read();
      for (const key of ['now', 'rows', 'selected', 'player', 'events']) {
        assert(isDeepStrictEqual(after[key], before[key]), key + ' changed across restore');
      }
      evidence.player_scope_and_exact_restore = {snapshot_tag: restored.snapshot_tag, at: after.now};
    }
    await page.screenshot({path: args.screenshot, animations: 'disabled', fullPage: true});
    await page.setViewportSize({width: 390, height: 844});
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2));
    await page.screenshot({path: args.mobile, animations: 'disabled', fullPage: true});
    assert.deepEqual(evidence.javascript_errors, []);
    assert.deepEqual(evidence.request_failures, []);
    evidence.passed = true;
  } catch (error) {
    evidence.failure = error.stack;
    if (page) await page.screenshot({path: args.failure, timeout: 5000}).catch(() => {});
    throw error;
  } finally {
    if (browser) await browser.close();
    fs.writeFileSync(args.evidence, JSON.stringify(evidence, null, 2) + '\n',
      {flag: args.overwrite ? 'w' : 'wx'});
  }
  console.log(JSON.stringify({passed: true, mode: evidence.mode, report: args.evidence}));
}

const argv = process.argv.slice(2);
if (argv.includes('--help')) {
  console.log('node validate_v62_browser.cjs --screenshot PATH.png [--base-url URL] [--spectate] [--deep] [--v63|--v64]');
} else {
  const version = argv.includes('--v64') ? 'v6.4' : argv.includes('--v63') ? 'v6.3' : 'v6.2';
  const options = argv.filter(arg => !['--spectate', '--deep', '--v63', '--v64', '--commission'].includes(arg));
  if (!options.includes('--base-url') && !options.some(arg => arg.startsWith('http://'))) {
    const port = {'v6.2': 6778, 'v6.3': 6791, 'v6.4': 6793}[version];
    options.unshift('--base-url', 'http://127.0.0.1:' + port);
  }
  Promise.resolve().then(() => run(parseArgs(options), argv.includes('--spectate'), argv.includes('--deep'),
    version, argv.includes('--commission'))).catch(error => {
    console.error(error.stack);
    process.exitCode = 1;
  });
}
