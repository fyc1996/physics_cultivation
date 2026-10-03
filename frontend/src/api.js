async function request(path, body) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store", signal: controller.signal,
    });
    const result = await response.json();
    if (!response.ok) { const error = new Error(result.error || `请求失败（${response.status}）`); error.code = result.code; throw error; }
    return result;
  } catch (error) {
    if (error.name === "AbortError") throw new Error("请求超时。操作可能已生效，请先观察状态再重试。");
    if (error instanceof TypeError) throw new Error("无法连接山谷，请检查本地服务。操作可能已生效，请先观察状态再重试。");
    throw error;
  } finally { window.clearTimeout(timeout); }
}
export const fetchWorld = () => request("/api/world");
export const fetchSaveStatus = () => request("/api/save/status");
export const movePlayer = (dx, dy) => request("/api/player/move", { dx, dy });
export const setCultivation = (active) => request("/api/player/cultivate", { active });
export const interact = (target_id) => request("/api/player/interact", { target_id });
export const breakthrough = () => request("/api/player/breakthrough", { target_realm_id: "qi_1" });
export const setPaused = (paused) => request("/api/world/pause", { paused });
export const saveGame = () => request("/api/save", { slot_id: "slot01" });
export const loadGame = () => request("/api/load", { slot_id: "slot01" });
export const attackEnemy = (target_id) => request("/api/player/attack", { target_id });
export const retreatCombat = () => request("/api/player/retreat", {});
export const setRest = (active) => request("/api/player/rest", { active });
export const useHerb = () => request("/api/player/use-herb", {});
