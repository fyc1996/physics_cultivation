export async function fetchWorld() {
  const response = await fetch("/api/world");
  if (!response.ok) {
    throw new Error("无法获取世界状态");
  }
  return response.json();
}

export async function movePlayer(dx, dy) {
  const response = await fetch("/api/player/move", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ dx, dy }),
  });
  if (!response.ok) {
    throw new Error("移动失败");
  }
  return response.json();
}

export async function toggleCultivation() {
  const response = await fetch("/api/player/cultivate", {
    method: "POST",
  });
  if (!response.ok) {
    throw new Error("切换吐纳失败");
  }
  return response.json();
}
