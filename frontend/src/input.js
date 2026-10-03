const DIRECTIONS = {
  ArrowUp: [0, -1], KeyW: [0, -1], ArrowDown: [0, 1], KeyS: [0, 1],
  ArrowLeft: [-1, 0], KeyA: [-1, 0], ArrowRight: [1, 0], KeyD: [1, 0],
};
export function bindKeys({ onMove, onCultivate, onInteract, onBreakthrough, onPause, onAttack, onRetreat, onRest, onHerb }) {
  const actions = { KeyC: onCultivate, KeyE: onInteract, KeyB: onBreakthrough, KeyP: onPause,
    KeyF: onAttack, KeyR: onRetreat, KeyT: onRest, KeyH: onHerb };
  window.addEventListener("keydown", (event) => {
    if (event.repeat || event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.target.closest?.("input, textarea, select, [contenteditable='true']")) return;
    const direction = DIRECTIONS[event.code];
    const action = actions[event.code];
    if (!direction && !action) return;
    event.preventDefault();
    if (direction) onMove(...direction); else action();
  });
}
