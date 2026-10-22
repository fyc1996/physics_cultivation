const TILE_SIZE = 32;

export function canvasMapPosition(canvas, world, clientX, clientY) {
  const rect = canvas.getBoundingClientRect();
  if (!rect.width || !rect.height || clientX < rect.left || clientX >= rect.right || clientY < rect.top || clientY >= rect.bottom) return null;
  const viewX = Math.floor((clientX - rect.left) * canvas.width / rect.width / TILE_SIZE);
  const viewY = Math.floor((clientY - rect.top) * canvas.height / rect.height / TILE_SIZE);
  return { x: world.player.x - Math.floor(world.camera.viewport_width / 2) + viewX,
    y: world.player.y - Math.floor(world.camera.viewport_height / 2) + viewY };
}

const COLORS = {
  grass: "#456b35",
  forest: "#254a2a",
  stone: "#5b5b54",
  water: "#315f72",
  grid: "rgba(0, 0, 0, 0.18)",
  player: "#e6c15c",
  npc: "#d98f64",
  shadow: "rgba(0, 0, 0, 0.3)",
};

export function renderWorld(canvas, world) {
  const ctx = canvas.getContext("2d");
  ctx.imageSmoothingEnabled = false;
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  const viewportWidth = world.camera.viewport_width;
  const viewportHeight = world.camera.viewport_height;
  const player = world.player;
  const startX = player.x - Math.floor(viewportWidth / 2);
  const startY = player.y - Math.floor(viewportHeight / 2);

  for (let viewY = 0; viewY < viewportHeight; viewY += 1) {
    for (let viewX = 0; viewX < viewportWidth; viewX += 1) {
      const mapX = startX + viewX;
      const mapY = startY + viewY;
      drawTile(ctx, world, mapX, mapY, viewX, viewY);
    }
  }

  for (const npc of world.npcs) {
    drawCharacter(ctx, npc, startX, startY, viewportWidth, viewportHeight, COLORS.npc);
  }
  for (const item of world.interactions || []) {
    drawInteraction(ctx, item, startX, startY, viewportWidth, viewportHeight);
  }
  if (world.combat) {
    drawCombatMarker(ctx, world.combat.camp, startX, startY, viewportWidth, viewportHeight, "camp", world.combat);
    drawCombatMarker(ctx, world.combat.enemy, startX, startY, viewportWidth, viewportHeight, "enemy", world.combat);
  }
  drawCharacter(ctx, player, startX, startY, viewportWidth, viewportHeight, COLORS.player);
}

function drawCombatMarker(ctx, item, startX, startY, width, height, kind, combat) {
  const viewX = item.x - startX;
  const viewY = item.y - startY;
  const color = kind === "enemy" ? "#f7977a" : "#e8d797";
  if (viewX < 0 || viewY < 0 || viewX >= width || viewY >= height) {
    const cx = width * TILE_SIZE / 2;
    const cy = height * TILE_SIZE / 2;
    const dx = (viewX + .5) * TILE_SIZE - cx;
    const dy = (viewY + .5) * TILE_SIZE - cy;
    const factor = Math.min((cx - 44) / Math.max(1, Math.abs(dx)), (cy - 44) / Math.max(1, Math.abs(dy)));
    ctx.save();
    ctx.translate(cx + dx * factor, cy + dy * factor);
    ctx.fillStyle = "#171d17ee"; ctx.fillRect(-25, -20, 50, 16);
    ctx.font = "11px Microsoft YaHei, sans-serif"; ctx.textAlign = "center";
    ctx.fillStyle = color; ctx.fillText(item.name, 0, -8);
    ctx.rotate(Math.atan2(dy, dx));
    ctx.beginPath(); ctx.moveTo(10, 0); ctx.lineTo(-7, -7); ctx.lineTo(-7, 7); ctx.closePath(); ctx.fill();
    ctx.restore();
    return;
  }
  const x = viewX * TILE_SIZE;
  const y = viewY * TILE_SIZE;
  ctx.save();
  if (kind === "camp") {
    ctx.fillStyle = "#333323"; ctx.fillRect(x + 2, y + 23, 28, 6);
    ctx.fillStyle = "#d3be7d";
    ctx.beginPath(); ctx.moveTo(x + 16, y + 4); ctx.lineTo(x + 3, y + 26); ctx.lineTo(x + 29, y + 26); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#4a3e26";
    ctx.beginPath(); ctx.moveTo(x + 16, y + 14); ctx.lineTo(x + 10, y + 26); ctx.lineTo(x + 22, y + 26); ctx.closePath(); ctx.fill();
  } else {
    ctx.globalAlpha = item.alive ? 1 : .45;
    ctx.strokeStyle = combat.active ? "#ffe1b2" : "#bf6650"; ctx.lineWidth = 2;
    ctx.strokeRect(x + 2, y + 2, 28, 28);
    ctx.fillStyle = "#9d4939"; ctx.fillRect(x + 7, y + 12, 17, 11);
    ctx.fillStyle = "#dc795b"; ctx.fillRect(x + 5, y + 9, 10, 12);
    ctx.fillStyle = "#f04d36"; ctx.fillRect(x + 24, y + 9, 5, 10); ctx.fillRect(x + 27, y + 5, 4, 7);
    ctx.fillStyle = "#653424"; ctx.fillRect(x + 8, y + 23, 4, 5); ctx.fillRect(x + 20, y + 23, 4, 5);
    ctx.fillStyle = "#ffd7a4"; ctx.fillRect(x + 6, y + 12, 3, 3);
    ctx.globalAlpha = 1;
  }
  ctx.font = "11px Microsoft YaHei, sans-serif"; ctx.textAlign = "center";
  // Keep the labels on the map even at the top edge of the viewport.
  const labelY = y < 27 ? y + 35 : y - 22;
  ctx.fillStyle = "#171d17ee"; ctx.fillRect(x - 10, labelY, 52, 16);
  ctx.fillStyle = color; ctx.fillText(item.name, x + 16, labelY + 12);
  if (kind === "enemy") {
    const barY = y < 27 ? y + 52 : y - 5;
    ctx.fillStyle = "#351f1c"; ctx.fillRect(x + 1, barY, 30, 3);
    ctx.fillStyle = "#e8846a"; ctx.fillRect(x + 1, barY, 30 * Math.max(0, Math.min(1, item.hp / item.max_hp)), 3);
  }
  ctx.restore();
}

function drawInteraction(ctx, item, startX, startY, width, height) {
  const viewX = item.x - startX;
  const viewY = item.y - startY;
  if (viewX < 0 || viewY < 0 || viewX >= width || viewY >= height) {
    // Point toward the stone when it is outside the player's viewport.
    const cx = width * TILE_SIZE / 2;
    const cy = height * TILE_SIZE / 2;
    const dx = (viewX + 0.5) * TILE_SIZE - cx;
    const dy = (viewY + 0.5) * TILE_SIZE - cy;
    const factor = Math.min((cx - 28) / Math.max(1, Math.abs(dx)), (cy - 28) / Math.max(1, Math.abs(dy)));
    ctx.save();
    ctx.translate(cx + dx * factor, cy + dy * factor);
    ctx.rotate(Math.atan2(dy, dx));
    ctx.fillStyle = "#96ece5";
    ctx.beginPath(); ctx.moveTo(10, 0); ctx.lineTo(-7, -7); ctx.lineTo(-7, 7); ctx.closePath(); ctx.fill();
    ctx.restore();
    return;
  }
  const x = viewX * TILE_SIZE;
  const y = viewY * TILE_SIZE;
  ctx.fillStyle = "#294a49";
  ctx.fillRect(x + 4, y + 22, 24, 6);
  ctx.fillStyle = "#80d5d2";
  ctx.fillRect(x + 10, y + 9, 12, 15);
  ctx.fillRect(x + 13, y + 5, 6, 4);
  ctx.fillStyle = "#c8fff1";
  ctx.fillRect(x + 12, y + 10, 3, 10);
  ctx.fillStyle = "#96ece5";
  ctx.beginPath(); ctx.moveTo(x + 16, y + 2); ctx.lineTo(x + 11, y - 4); ctx.lineTo(x + 21, y - 4); ctx.closePath(); ctx.fill();
  ctx.font = "12px Microsoft YaHei, sans-serif";
  ctx.textAlign = "center";
  ctx.fillStyle = "#15221f";
  ctx.fillRect(x - 12, y - 25, 56, 16);
  ctx.fillStyle = "#c8fff1";
  ctx.fillText("测灵石", x + 16, y - 13);
  ctx.textAlign = "start";
}

function drawTile(ctx, world, mapX, mapY, viewX, viewY) {
  const screenX = viewX * TILE_SIZE;
  const screenY = viewY * TILE_SIZE;

  if (mapX < 0 || mapY < 0 || mapX >= world.map.width || mapY >= world.map.height) {
    ctx.fillStyle = "#111";
    ctx.fillRect(screenX, screenY, TILE_SIZE, TILE_SIZE);
    return;
  }

  const tile = world.map.tiles[mapY][mapX];
  ctx.fillStyle = COLORS[tile.terrain] || COLORS.grass;
  ctx.fillRect(screenX, screenY, TILE_SIZE, TILE_SIZE);

  if (tile.terrain === "forest") {
    ctx.fillStyle = "#1c361f";
    ctx.fillRect(screenX + 8, screenY + 5, 16, 18);
    ctx.fillStyle = "#3b6b39";
    ctx.fillRect(screenX + 6, screenY + 3, 20, 10);
  }

  if (tile.terrain === "water") {
    ctx.fillStyle = "rgba(160, 208, 218, 0.35)";
    ctx.fillRect(screenX + 4, screenY + 13, 24, 3);
  }

  ctx.strokeStyle = COLORS.grid;
  ctx.strokeRect(screenX + 0.5, screenY + 0.5, TILE_SIZE, TILE_SIZE);
}

function drawCharacter(ctx, character, startX, startY, viewportWidth, viewportHeight, color) {
  const viewX = character.x - startX;
  const viewY = character.y - startY;
  if (viewX < 0 || viewY < 0 || viewX >= viewportWidth || viewY >= viewportHeight) {
    return;
  }

  const screenX = viewX * TILE_SIZE;
  const screenY = viewY * TILE_SIZE;

  if (character.action_state === "吐纳") {
    ctx.fillStyle = "rgba(214, 178, 94, 0.28)";
    ctx.fillRect(screenX + 5, screenY + 5, 22, 22);
  }
  if (character.action_state === "交战" || character.action_state === "休息") {
    ctx.fillStyle = character.action_state === "交战" ? "#d8614544" : "#95c99144";
    ctx.fillRect(screenX + 3, screenY + 3, 26, 26);
  }

  ctx.fillStyle = COLORS.shadow;
  ctx.fillRect(screenX + 9, screenY + 23, 14, 4);
  ctx.fillStyle = color;
  ctx.fillRect(screenX + 11, screenY + 8, 10, 17);
  ctx.fillStyle = "#2b2418";
  ctx.fillRect(screenX + 11, screenY + 6, 10, 5);
  ctx.fillStyle = "#f1dcc0";
  ctx.fillRect(screenX + 13, screenY + 11, 6, 5);
}
