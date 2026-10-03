// Real Edge browser QA using Node 24 built-ins, no browser/test dependency install.
import { spawn } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { createServer } from "node:net";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const artifactDir = resolve(ROOT, ".backups", `browser-qa-${Date.now()}`);
const browserPath = process.env.BROWSER_PATH || "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
await mkdir(artifactDir, { recursive: true });
let backend, edge, cdp;
const errors = [];

async function until(fn, label, timeout = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    if (await fn()) return;
    await delay(100);
  }
  throw new Error(`Timed out: ${label}`);
}

async function startBackend() {
  backend = spawn(process.env.PYTHON || "python", ["-B", "scripts/browser_qa_server.py", "--save-dir", resolve(artifactDir, "saves")], { cwd: ROOT, stdio: ["ignore", "pipe", "pipe"] });
  let output = "", stderr = "";
  backend.stderr.on("data", b => { stderr += b; });
  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error(`Backend startup timeout: ${stderr}`)), 15000);
    backend.on("error", error => { clearTimeout(timeout); reject(error); });
    backend.on("exit", code => { clearTimeout(timeout); reject(new Error(`Backend stopped (${code}): ${stderr}`)); });
    backend.stdout.on("data", b => {
      output += b;
      if (output.includes("\n")) {
        clearTimeout(timeout);
        resolve(JSON.parse(output.split("\n")[0]).url);
      }
    });
  });
}

async function freePort() {
  const server = createServer();
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const port = server.address().port;
  await new Promise(resolve => server.close(resolve));
  return port;
}

async function connect(url) {
  const socket = new WebSocket(url);
  await new Promise((resolve, reject) => { socket.addEventListener("open", resolve, { once: true }); socket.addEventListener("error", reject, { once: true }); });
  let id = 0;
  const pending = new Map();
  socket.addEventListener("message", event => {
    const message = JSON.parse(event.data);
    if (message.id) {
      const request = pending.get(message.id);
      if (request) { pending.delete(message.id); clearTimeout(request.timer); message.error ? request.reject(new Error(message.error.message)) : request.resolve(message.result); }
    }
    if (message.method === "Runtime.exceptionThrown") errors.push(message.params.exceptionDetails.text);
    if (message.method === "Runtime.consoleAPICalled" && message.params.type === "error") errors.push("Browser console error");
  });
  return {
    call(method, params = {}) {
      const commandId = ++id;
      return new Promise((resolve, reject) => {
        const timer = setTimeout(() => { pending.delete(commandId); reject(new Error(`CDP timeout: ${method}`)); }, 20000);
        pending.set(commandId, { resolve, reject, timer });
        socket.send(JSON.stringify({ id: commandId, method, params }));
      });
    },
    close() { socket.close(); }
  };
}

async function evaluate(expression) {
  const result = await cdp.call("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.text);
  return result.result.value;
}

async function click(id) {
  await until(() => evaluate(`Boolean(document.querySelector('#${id}') && !document.querySelector('#${id}').disabled)`), `enabled ${id}`);
  await evaluate(`document.querySelector('#${id}').click()`);
}

async function world(url) {
  const response = await fetch(`${url}/api/world`);
  assert.equal(response.status, 200);
  return response.json();
}

async function advance(url, count) {
  let state;
  for (let n = 0; n < count; n += 1) {
    const response = await fetch(`${url}/api/world/tick`, { method: "POST" });
    assert.equal(response.status, 200);
    state = await response.json();
  }
  return state;
}

async function moveNearEnemy(url) {
  const state = await world(url);
  const enemy = state.combat.enemy;
  const occupied = new Set(state.npcs.map(n => `${n.x},${n.y}`));
  occupied.add(`${enemy.x},${enemy.y}`);
  const queue = [[state.player.x, state.player.y, []]];
  const seen = new Set();
  let path;
  for (let i = 0; i < queue.length; i += 1) {
    const [x, y, steps] = queue[i];
    if (Math.abs(x - enemy.x) + Math.abs(y - enemy.y) <= 1) { path = steps; break; }
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nx = x + dx, ny = y + dy, key = `${nx},${ny}`;
      if (nx < 0 || ny < 0 || nx >= state.map.width || ny >= state.map.height || seen.has(key) || occupied.has(key) || state.map.tiles[ny][nx].blocked) continue;
      seen.add(key); queue.push([nx, ny, [...steps, [dx, dy]]]);
    }
  }
  assert.ok(path, "route to encounter");
  for (const [dx, dy] of path) {
    const before = await world(url);
    await evaluate(`document.querySelector('[data-move="${dx},${dy}"]').click()`);
    await until(async () => { const s = await world(url); return s.player.x === before.player.x + dx && s.player.y === before.player.y + dy; }, "move toward enemy");
  }
  await until(() => evaluate("!document.querySelector('#attackButton').disabled"), "attack available");
}

async function clickEnemy(url) {
  const state = await world(url);
  const rect = await evaluate("(() => { const r = document.querySelector('#gameCanvas').getBoundingClientRect(); return {x:r.x,y:r.y,width:r.width,height:r.height}; })()");
  const vx = state.combat.enemy.x - state.player.x + Math.floor(state.camera.viewport_width / 2);
  const vy = state.combat.enemy.y - state.player.y + Math.floor(state.camera.viewport_height / 2);
  const x = rect.x + (vx + 0.5) / state.camera.viewport_width * rect.width;
  const y = rect.y + (vy + 0.5) / state.camera.viewport_height * rect.height;
  await cdp.call("Input.dispatchMouseEvent", { type: "mousePressed", x, y, button: "left", clickCount: 1 });
  await cdp.call("Input.dispatchMouseEvent", { type: "mouseReleased", x, y, button: "left", clickCount: 1 });
  await until(async () => (await world(url)).combat.active, "canvas enemy click starts combat");
}

try {
  let url = await startBackend();
  const port = await freePort();
  edge = spawn(browserPath, ["--headless=new", "--disable-gpu", "--no-first-run", `--remote-debugging-port=${port}`, `--user-data-dir=${resolve(artifactDir, "edge-profile")}`, "about:blank"], { stdio: "ignore" });
  let edgeError;
  edge.on("error", e => { edgeError = e; });
  let page;
  await until(async () => {
    if (edgeError) throw edgeError;
    try { page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(p => p.type === "page"); return !!page; } catch { return false; }
  }, "Edge debugging connection");
  cdp = await connect(page.webSocketDebuggerUrl);
  await cdp.call("Page.enable");
  await cdp.call("Runtime.enable");
  await cdp.call("Emulation.setDeviceMetricsOverride", { width: 1280, height: 1000, deviceScaleFactor: 1, mobile: false });
  await cdp.call("Page.navigate", { url });
  await until(() => evaluate("Boolean(document.querySelector('#playerStats')?.textContent.includes('未测'))"), "new character panel");
  let state = await world(url);
  assert.equal(state.player.root_id, null);
  assert.deepEqual(state.player.root_elements, []);
  assert.equal(await evaluate("document.querySelector('#cultivateButton').disabled"), true);

  // Keyboard navigation to the stone; actual browser key event, real command API.
  await cdp.call("Input.dispatchKeyEvent", { type: "keyDown", code: "KeyD", key: "d" });
  await cdp.call("Input.dispatchKeyEvent", { type: "keyUp", code: "KeyD", key: "d" });
  await until(async () => (await world(url)).player.x === 25, "movement");
  await click("interactButton");
  await until(async () => (await world(url)).player.root_revealed, "root discovery");
  state = await world(url);
  assert.deepEqual(state.player.techniques, ["basic_breathing"]);
  await click("cultivateButton");
  await until(async () => (await world(url)).player.action_state === "吐纳", "cultivation");
  await click("pauseButton");
  await until(async () => (await world(url)).time.paused, "pause");
  const paused = await world(url);
  await delay(1700);
  assert.deepEqual(await world(url), paused);
  assert.equal(await evaluate("document.querySelector('#cultivateButton').disabled"), true);
  await click("saveButton");
  await until(async () => (await (await fetch(`${url}/api/save/status`)).json()).exists, "save file");

  // Save/load UI confirm and full state recovery after a real change.
  await click("pauseButton");
  await until(async () => !(await world(url)).time.paused, "resume");
  await cdp.call("Input.dispatchKeyEvent", { type: "keyDown", code: "KeyD", key: "d" });
  await cdp.call("Input.dispatchKeyEvent", { type: "keyUp", code: "KeyD", key: "d" });
  await until(async () => (await world(url)).player.x === 26, "change state before load");
  // Handle the native dialog via CDP without blocking the click evaluation.
  const loading = click("loadButton");
  await delay(300);
  await cdp.call("Page.handleJavaScriptDialog", { accept: true });
  await loading;
  await until(async () => { const s = await world(url); return s.time.paused && s.player.x === 25; }, "load paused save");
  assert.deepEqual((await world(url)).player, paused.player);

  // Speed only this explicitly isolated debug server; production disables manual tick.
  await click("pauseButton");
  await until(async () => !(await world(url)).time.paused, "resume saved cultivation");
  for (let count = 0; count < 1500; count += 1) {
    const response = await fetch(`${url}/api/world/tick`, { method: "POST" });
    assert.equal(response.status, 200);
    state = await response.json();
    if (state.progression.can_breakthrough) break;
  }
  assert.equal(state.progression.can_breakthrough, true);
  assert.equal(state.player.cultivation, 100);
  for (let count = 0; count < 10; count += 1) {
    const response = await fetch(`${url}/api/world/tick`, { method: "POST" });
    assert.equal(response.status, 200);
    assert.equal((await response.json()).player.cultivation, 100);
  }
  await until(() => evaluate("document.querySelector('#cultivateButton').disabled && document.querySelector('#cultivationHint').textContent.includes('瓶颈')"), "cultivation cap feedback");
  await click("breakthroughButton");
  await until(async () => (await world(url)).player.realm_id === "qi_1", "first breakthrough");
  state = await world(url);
  assert.equal(state.player.hp, 130);
  assert.equal(state.player.mp, 50);
  assert.equal(state.player.first_breakthrough, true);
  await click("pauseButton");
  await until(async () => (await world(url)).time.paused, "final pause");
  await click("saveButton");
  await until(() => evaluate("document.querySelector('#saveButton').disabled === false"), "final save completed");
  const savedFinal = await world(url);
  // Stop the page polling before restarting the service with the same isolated slot.
  await cdp.call("Page.navigate", { url: "about:blank" });
  const previousBackend = backend;
  await new Promise(resolve => { previousBackend.once("exit", resolve); previousBackend.kill(); });
  url = await startBackend();
  await cdp.call("Page.navigate", { url });
  await until(() => evaluate("Boolean(document.querySelector('#playerStats')?.textContent.includes('未测'))"), "restart new world");
  const restartLoading = click("loadButton");
  await delay(300);
  await cdp.call("Page.handleJavaScriptDialog", { accept: true });
  await restartLoading;
  await until(async () => { const s = await world(url); return s.time.paused && s.player.realm_id === "qi_1"; }, "restart load");
  assert.deepEqual(await world(url), savedFinal);
  await until(() => evaluate("document.querySelector('#playerStats').textContent.includes('炼气一层')"), "breakthrough panel");

  // Exercise combat on the real UI, including paused save and process restart.
  await click("pauseButton");
  await until(async () => !(await world(url)).time.paused, "resume for combat");
  await moveNearEnemy(url);
  await clickEnemy(url);
  await until(() => evaluate("document.querySelector('#cultivateButton').disabled && !document.querySelector('#retreatButton').disabled"), "combat controls");
  await click("pauseButton");
  await until(async () => (await world(url)).time.paused, "pause combat");
  const frozen = await world(url);
  await advance(url, 4);
  assert.deepEqual(await world(url), frozen);
  await click("saveButton");
  await until(() => evaluate("!document.querySelector('#saveButton').disabled"), "combat save");
  const savedCombat = await world(url);
  await cdp.call("Page.navigate", { url: "about:blank" });
  const combatBackend = backend;
  await new Promise(resolve => { combatBackend.once("exit", resolve); combatBackend.kill(); });
  url = await startBackend();
  await cdp.call("Page.navigate", { url });
  await until(() => evaluate("Boolean(document.querySelector('#playerStats')?.textContent.includes('未测'))"), "combat restart new world");
  const combatLoading = click("loadButton");
  await delay(300);
  await cdp.call("Page.handleJavaScriptDialog", { accept: true });
  await combatLoading;
  await until(async () => (await world(url)).combat.active && (await world(url)).time.paused, "combat restart load");
  assert.deepEqual(await world(url), savedCombat);
  await click("pauseButton");
  await until(async () => !(await world(url)).time.paused, "resume battle");
  await advance(url, 12);
  state = await world(url);
  assert.equal(state.combat.result, "victory");
  assert.equal(state.combat.wins, 1);
  assert.equal(state.combat.herbs, 1);
  await click("herbButton");
  await until(async () => (await world(url)).combat.herbs === 0, "use victory herb");
  assert.equal((await world(url)).player.hp, 130);
  await advance(url, 20);
  await click("attackButton");
  await until(async () => (await world(url)).combat.active, "rechallenge");
  await advance(url, 2);
  const beforeRetreat = await world(url);
  await click("retreatButton");
  await until(async () => (await world(url)).combat.result === "retreat", "retreat");
  state = await world(url);
  assert.equal(state.player.hp, beforeRetreat.player.hp);
  assert.equal(state.combat.wins, 1);
  assert.deepEqual([state.player.x, state.player.y], [state.combat.camp.x, state.combat.camp.y]);
  await click("restButton");
  await advance(url, 18);
  assert.equal((await world(url)).player.hp, 130);
  // Repeated challenges without healing eventually exercise defeat recovery.
  for (let attempt = 0; attempt < 4; attempt += 1) {
    await advance(url, 20);
    await moveNearEnemy(url);
    await click("attackButton");
    await until(async () => (await world(url)).combat.active, "next battle");
    await advance(url, 12);
  }
  state = await world(url);
  assert.equal(state.combat.result, "defeat");
  assert.equal(state.player.hp, 1);
  assert.equal(state.combat.wins, 4);
  assert.equal(state.combat.herbs, 3);
  await click("restButton");
  await advance(url, 18);
  assert.equal((await world(url)).player.hp, 130);
  await click("pauseButton");
  await until(async () => (await world(url)).time.paused, "pause completed combat loop");
  await click("saveButton");
  await until(() => evaluate("!document.querySelector('#saveButton').disabled"), "save completed combat loop");
  const desktop = await cdp.call("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
  await writeFile(resolve(artifactDir, "desktop.png"), Buffer.from(desktop.data, "base64"));
  await cdp.call("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
  await delay(400);
  assert.equal(await evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), true);
  const mobile = await cdp.call("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
  await writeFile(resolve(artifactDir, "mobile.png"), Buffer.from(mobile.data, "base64"));
  await click("pauseButton");
  await until(async () => !(await world(url)).time.paused, "mobile resume");
  await moveNearEnemy(url);
  await clickEnemy(url);
  await click("pauseButton");
  await until(async () => (await world(url)).combat.active && (await world(url)).time.paused, "mobile scaled canvas combat");
  assert.equal(await evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), true);
  const mobileCombat = await cdp.call("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
  await writeFile(resolve(artifactDir, "mobile-combat.png"), Buffer.from(mobileCombat.data, "base64"));
  assert.deepEqual(errors, []);
  await writeFile(resolve(artifactDir, "result.json"), JSON.stringify({ passed: true, flow: ["move", "discover", "cultivate", "cultivation_cap", "pause", "save", "load", "breakthrough", "process_restart_load", "canvas_attack", "combat_pause", "combat_process_restart_load", "victory", "herb", "retreat", "rest", "rechallenge", "defeat", "recovery", "mobile_canvas_attack"], screenshots: ["desktop.png", "mobile.png", "mobile-combat.png"] }, null, 2));
  console.log(`Browser flow passed; artifacts: ${artifactDir}`);
} finally {
  if (cdp) cdp.close();
  if (edge) edge.kill();
  if (backend) backend.kill();
}
