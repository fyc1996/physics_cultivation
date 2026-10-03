import * as api from "./api.js";
import { bindKeys } from "./input.js";
import { renderWorld } from "./renderer.js";
const el = (id) => document.getElementById(id);
const buttons = ["interactButton", "cultivateButton", "breakthroughButton", "pauseButton", "saveButton", "loadButton"];
const ELEMENTS = { metal: "金", wood: "木", water: "水", fire: "火", earth: "土" };
let world = null;
let busy = false;
let polling = false;
let epoch = 0;
let requestSequence = 0;
let appliedSequence = 0;
let saveStatus = null;
let connected = false;
function message(text, error = false) {
  el("feedback").textContent = text;
  el("feedback").classList.toggle("error", error);
}
function applySnapshot(snapshot, requestEpoch, sequence) {
  if (requestEpoch !== epoch || sequence < appliedSequence) return;
  appliedSequence = sequence;
  world = snapshot;
  connected = true;
  render();
}
async function refresh() {
  if (polling || busy) return;
  polling = true;
  const requestEpoch = epoch;
  const sequence = ++requestSequence;
  try {
    const snapshot = await api.fetchWorld();
    if (requestEpoch === epoch && !busy) applySnapshot(snapshot, requestEpoch, sequence);
    const status = await api.fetchSaveStatus();
    if (requestEpoch === epoch && !busy) saveStatus = status;
  } catch (error) {
    if (requestEpoch === epoch && !busy) { connected = false; message(error.message, true); }
  } finally { polling = false; render(); }
}
async function command(action, successText, { loading = false } = {}) {
  if (busy || !world || !connected) return;
  busy = true;
  // Any GET begun before a mutation must not overwrite its result.
  epoch += 1;
  const requestEpoch = epoch;
  const sequence = ++requestSequence;
  render();
  try {
    const snapshot = await action();
    applySnapshot(snapshot, requestEpoch, sequence);
    message(loading && snapshot.load_result?.source === "backup" ? "主存档无法读取，已从备份恢复进度。" : successText);
    if (snapshot.save_result || snapshot.load_result) saveStatus = await api.fetchSaveStatus();
  } catch (error) { message(error.message, true); }
  finally { busy = false; render(); }
}
function distance(a, b) { return Math.abs(a.x - b.x) + Math.abs(a.y - b.y); }
function stone() { return world?.interactions?.find((item) => item.id === "root_stone_001"); }
function allowed() { return world && connected && !busy && !world.time.paused; }
function render() {
  el("connectionLabel").textContent = busy ? "正在处理操作…" : connected ? "已连接本地山谷" : "连接中断 · 将自动重连";
  if (!world) {
    buttons.forEach((id) => { el(id).disabled = true; });
    document.querySelectorAll("[data-move]").forEach((button) => { button.disabled = true; });
    return;
  }
  const player = world.player;
  const progression = world.progression;
  const target = stone();
  renderWorld(el("gameCanvas"), world);
  el("timeLabel").textContent = `${world.time.label} · ${world.time.paused ? "已暂停" : "实时推进"}`;
  el("pauseBadge").hidden = !world.time.paused;
  el("objectiveText").textContent = player.first_breakthrough
    ? "你已踏入炼气一层。可以继续吐纳，保存这一段修仙旅程；后续境界暂未开放。"
    : !player.root_revealed ? "寻找测灵石，揭晓你的灵根并学习入门吐纳法。"
      : progression.can_breakthrough ? "修为已足，点击突破，踏入炼气一层。"
        : "选择灵气充足的地点吐纳，积累 100 修为，亲手完成首次突破。";
  el("stoneHint").textContent = target ? `${target.name}（${target.x}, ${target.y}）· 距离 ${distance(target, player)} 步 · 同格或相邻时按 E` : "正在寻找测灵石…";
  const rows = [
    ["姓名", player.name], ["境界", player.realm], ["灵根", player.spiritual_root],
    ["属性", player.root_revealed ? (player.root_elements || []).map((id) => ELEMENTS[id] || id).join("、") : "检测后揭晓"],
    ["修炼效率", player.root_revealed ? `${player.root_efficiency} 倍` : "检测后揭晓"],
    ["生命", `${player.hp} / ${player.max_hp}`], ["法力", `${player.mp} / ${player.max_mp}`],
    ["功法", player.techniques?.includes("basic_breathing") ? "入门吐纳法" : "尚未学习"],
    ["状态", player.action_state], ["位置", `${player.x}, ${player.y}`],
  ];
  el("playerStats").replaceChildren();
  rows.forEach(([label, value]) => {
    const dt = document.createElement("dt"); dt.textContent = label;
    const dd = document.createElement("dd"); dd.textContent = value;
    el("playerStats").append(dt, dd);
  });
  el("cultivationBar").style.width = `${Math.max(0, Math.min(100, progression.percent))}%`;
  el("cultivationText").textContent = player.first_breakthrough ? `当前修为 ${progression.current} · 后续境界暂未开放` : `首次突破：${progression.current} / ${progression.required} 修为`;
  el("densityText").textContent = `当前地点灵气：${world.current_tile.spirit_density} · 每刻 ${world.time.seconds_per_tick} 秒`;
  el("cultivationHint").textContent = (player.cultivation_blockers || []).join("；") || "移动会停止吐纳；灵气越充足，修炼越快。";
  el("breakthroughHint").textContent = player.first_breakthrough ? "首次突破已完成。" : (progression.blockers || []).join("；") || "满足条件，首次突破必定成功。";
  el("cultivateButton").textContent = player.action_state === "吐纳" ? "停止吐纳 · C" : "开始吐纳 · C";
  el("pauseButton").textContent = world.time.paused ? "恢复世界 · P" : "暂停世界 · P";
  el("interactButton").textContent = player.root_revealed ? "再次检测 · E" : "检测灵根 · E";
  el("interactButton").disabled = !allowed() || !target || distance(target, player) > 1;
  el("cultivateButton").disabled = !allowed() || (player.action_state !== "吐纳" && !player.can_cultivate);
  el("breakthroughButton").disabled = !allowed() || !progression.can_breakthrough;
  ["pauseButton", "saveButton"].forEach((id) => { el(id).disabled = busy || !connected; });
  el("loadButton").disabled = busy || !connected || !saveStatus || (!saveStatus.exists && !saveStatus.backup_exists);
  el("saveHint").textContent = saveStatus ? (saveStatus.exists ? "本地槽位 01 已有存档。" : saveStatus.backup_exists ? "发现备份，可以尝试恢复。" : "暂无存档，请先保存。") : "正在检查本地存档…";
  document.querySelectorAll("[data-move]").forEach((button) => { button.disabled = !allowed(); });
  el("npcList").replaceChildren();
  [...world.npcs].sort((a, b) => distance(a, player) - distance(b, player)).slice(0, 6).forEach((npc) => {
    const item = document.createElement("li"); item.textContent = `${npc.name} · ${npc.action_state} · ${distance(npc, player)} 步`; el("npcList").append(item);
  });
  el("logList").replaceChildren();
  [...world.log].reverse().forEach((entry) => { const item = document.createElement("li"); item.textContent = entry; el("logList").append(item); });
}
const actions = {
  onMove: (dx, dy) => { if (allowed()) void command(() => api.movePlayer(dx, dy), "已处理移动。"); },
  onCultivate: () => { if (!el("cultivateButton").disabled) void command(() => api.setCultivation(world.player.action_state !== "吐纳"), "吐纳状态已更新。"); },
  onInteract: () => { if (!el("interactButton").disabled) void command(() => api.interact(stone().id), "测灵完成，资质与功法已显示。"); },
  onBreakthrough: () => { if (!el("breakthroughButton").disabled) void command(api.breakthrough, "突破成功！你已踏入炼气一层。"); },
  onPause: () => { if (!el("pauseButton").disabled) void command(() => api.setPaused(!world.time.paused), "世界暂停状态已更新。"); },
};
bindKeys(actions);
el("cultivateButton").addEventListener("click", actions.onCultivate);
el("interactButton").addEventListener("click", actions.onInteract);
el("breakthroughButton").addEventListener("click", actions.onBreakthrough);
el("pauseButton").addEventListener("click", actions.onPause);
el("saveButton").addEventListener("click", () => { void command(api.saveGame, "已保存到本地槽位 01。"); });
el("loadButton").addEventListener("click", () => {
  if (el("loadButton").disabled) return;
  if (window.confirm("加载将替换当前未保存的进度。确定继续吗？")) void command(api.loadGame, "存档已加载，已恢复保存时的暂停状态。", { loading: true });
});
document.querySelectorAll("[data-move]").forEach((button) => { button.addEventListener("click", () => actions.onMove(...button.dataset.move.split(",").map(Number))); });
render();
void refresh();
window.setInterval(() => { void refresh(); }, 500);
