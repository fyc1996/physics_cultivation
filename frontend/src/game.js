import { fetchWorld, movePlayer, toggleCultivation } from "./api.js";
import { bindActionKeys, bindMovement } from "./input.js";
import { renderWorld } from "./renderer.js";

const canvas = document.querySelector("#gameCanvas");
const timeLabel = document.querySelector("#timeLabel");
const playerStats = document.querySelector("#playerStats");
const cultivationBar = document.querySelector("#cultivationBar");
const cultivationText = document.querySelector("#cultivationText");
const cultivateButton = document.querySelector("#cultivateButton");
const npcList = document.querySelector("#npcList");
const logList = document.querySelector("#logList");

let currentWorld = null;

async function refreshWorld() {
  currentWorld = await fetchWorld();
  render();
}

function render() {
  if (!currentWorld) {
    return;
  }

  renderWorld(canvas, currentWorld);
  timeLabel.textContent = currentWorld.time.label;
  renderPlayerStats(currentWorld.player);
  renderCultivation(currentWorld);
  renderNpcList(currentWorld);
  renderLog(currentWorld.log);
}

function renderPlayerStats(player) {
  playerStats.innerHTML = "";
  const rows = [
    ["姓名", player.name],
    ["身份", player.realm],
    ["种族", player.race],
    ["灵根", player.spiritual_root],
    ["状态", player.action_state],
    ["位置", `${player.x}, ${player.y}`],
    ["目标", player.goal],
  ];

  for (const [label, value] of rows) {
    const dt = document.createElement("dt");
    dt.textContent = label;
    const dd = document.createElement("dd");
    dd.textContent = value;
    playerStats.append(dt, dd);
  }
}

function renderCultivation(world) {
  const progression = world.progression;
  const tile = world.current_tile;
  cultivationBar.style.width = `${progression.percent}%`;
  cultivationText.textContent =
    `${progression.current}/${progression.required}，下一境界：${progression.next_realm}，当前灵气：${tile.spirit_density}`;
  cultivateButton.textContent = world.player.action_state === "吐纳" ? "停止吐纳 / C" : "吐纳 / C";
}

function renderNpcList(world) {
  npcList.innerHTML = "";
  const sortedNpcs = [...world.npcs].sort((a, b) => distance(a, world.player) - distance(b, world.player));
  for (const npc of sortedNpcs.slice(0, 6)) {
    const item = document.createElement("li");
    item.textContent = `${npc.name}｜${npc.realm}｜${npc.action_state}｜${distance(npc, world.player)}步`;
    npcList.append(item);
  }
}

function renderLog(log) {
  logList.innerHTML = "";
  for (const entry of log.slice().reverse()) {
    const item = document.createElement("li");
    item.textContent = entry;
    logList.append(item);
  }
}

function distance(a, b) {
  return Math.abs(a.x - b.x) + Math.abs(a.y - b.y);
}

bindMovement(async (dx, dy) => {
  currentWorld = await movePlayer(dx, dy);
  render();
});

bindActionKeys({
  onCultivate: async () => {
    currentWorld = await toggleCultivation();
    render();
  },
});

cultivateButton.addEventListener("click", async () => {
  currentWorld = await toggleCultivation();
  render();
});

refreshWorld();
window.setInterval(refreshWorld, 500);
