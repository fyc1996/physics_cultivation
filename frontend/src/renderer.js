const TILE_SIZE = 32;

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
  drawCharacter(ctx, player, startX, startY, viewportWidth, viewportHeight, COLORS.player);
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

  ctx.fillStyle = COLORS.shadow;
  ctx.fillRect(screenX + 9, screenY + 23, 14, 4);
  ctx.fillStyle = color;
  ctx.fillRect(screenX + 11, screenY + 8, 10, 17);
  ctx.fillStyle = "#2b2418";
  ctx.fillRect(screenX + 11, screenY + 6, 10, 5);
  ctx.fillStyle = "#f1dcc0";
  ctx.fillRect(screenX + 13, screenY + 11, 6, 5);
}
