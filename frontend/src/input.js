const KEY_TO_DIRECTION = {
  ArrowUp: [0, -1],
  KeyW: [0, -1],
  ArrowDown: [0, 1],
  KeyS: [0, 1],
  ArrowLeft: [-1, 0],
  KeyA: [-1, 0],
  ArrowRight: [1, 0],
  KeyD: [1, 0],
};

export function bindMovement(onMove) {
  let locked = false;

  window.addEventListener("keydown", async (event) => {
    const direction = KEY_TO_DIRECTION[event.code];
    if (!direction || locked) {
      return;
    }

    event.preventDefault();
    locked = true;
    try {
      await onMove(direction[0], direction[1]);
    } finally {
      window.setTimeout(() => {
        locked = false;
      }, 90);
    }
  });
}

export function bindActionKeys({ onCultivate }) {
  window.addEventListener("keydown", async (event) => {
    if (event.code !== "KeyC") {
      return;
    }
    event.preventDefault();
    await onCultivate();
  });
}
