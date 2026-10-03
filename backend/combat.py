"""Deterministic facts and placement for the small combat loop."""
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from backend.game_state import World

ENEMY_ID = "redtail_001"
ENEMY_HP = 72


@dataclass
class CombatState:
    enemy_x: int
    enemy_y: int
    camp_x: int
    camp_y: int
    enemy_hp: int = ENEMY_HP
    target_id: str | None = None
    next_round_tick: int = 0
    respawn_tick: int = 0
    wins: int = 0
    herbs: int = 0
    result: str = "none"


def create_combat(world: "World") -> CombatState:
    """Place new objects without consuming RNG or modifying existing facts."""
    occupied = {(c.x, c.y) for c in [world.player, *world.npcs]}
    occupied.update((obj["x"], obj["y"]) for obj in world.interactions)
    center_x, center_y = world.width // 2, world.height // 2
    available = [(x, y) for y, row in enumerate(world.tiles)
                 for x, tile in enumerate(row) if not tile.blocked and (x, y) not in occupied]
    if len(available) < 2:
        raise ValueError("World requires two free passable tiles for combat")
    distance = lambda pos: abs(pos[0] - center_x) + abs(pos[1] - center_y)
    camp = min(available, key=lambda pos: (distance(pos), pos[1], pos[0]))
    available.remove(camp)
    enemy = min(available, key=lambda pos: (abs(distance(pos) - 3), distance(pos), pos[1], pos[0]))
    return CombatState(enemy_x=enemy[0], enemy_y=enemy[1], camp_x=camp[0], camp_y=camp[1])
