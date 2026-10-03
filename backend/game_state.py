from __future__ import annotations

from dataclasses import asdict, dataclass, field
import random
import threading
import time
from typing import Any

from backend.data_loader import load_game_data


MAP_WIDTH = 48
MAP_HEIGHT = 48
TICK_SECONDS = 0.5


TERRAIN = {
    "grass": {"blocked": False, "spirit_density": 1.0},
    "forest": {"blocked": False, "spirit_density": 1.4},
    "stone": {"blocked": True, "spirit_density": 0.8},
    "water": {"blocked": True, "spirit_density": 1.2},
}


NPC_NAMES = ["林青", "周砚", "许棠", "沈墨", "陆沉", "白芷", "韩石"]


@dataclass
class Tile:
    x: int
    y: int
    terrain: str
    spirit_density: float
    blocked: bool


@dataclass
class Character:
    id: str
    name: str
    kind: str
    race: str
    realm: str
    element: str
    spiritual_root: str
    x: int
    y: int
    hp: int = 100
    max_hp: int = 100
    mp: int = 0
    max_mp: int = 0
    cultivation: float = 0
    action_state: str = "探索"
    goal: str = "观察周围"


@dataclass
class World:
    seed: int
    width: int
    height: int
    tick: int
    started_at: float
    tiles: list[list[Tile]]
    player: Character
    npcs: list[Character] = field(default_factory=list)
    log: list[str] = field(default_factory=list)


class GameState:
    def __init__(self, seed: int = 20260721) -> None:
        self._rng = random.Random(seed)
        self._data = load_game_data()
        self._world = self._create_world(seed)
        self._lock = threading.Lock()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self._serialize_world()

    def move_player(self, dx: int, dy: int) -> dict[str, Any]:
        dx = max(-1, min(1, dx))
        dy = max(-1, min(1, dy))
        if dx != 0 and dy != 0:
            dy = 0

        with self._lock:
            target_x = self._world.player.x + dx
            target_y = self._world.player.y + dy
            if self._can_move_to(target_x, target_y):
                self._world.player.x = target_x
                self._world.player.y = target_y
                if self._world.player.action_state == "吐纳":
                    self._world.player.action_state = "探索"
                    self._add_log("你收束呼吸，停止吐纳。")
                self._add_log(f"你移动到 ({target_x}, {target_y})。")
            else:
                self._add_log("前方无法通行。")
            return self._serialize_world()

    def toggle_player_cultivation(self) -> dict[str, Any]:
        with self._lock:
            player = self._world.player
            if player.action_state == "吐纳":
                player.action_state = "探索"
                self._add_log("你停止吐纳，重新观察周围。")
            else:
                player.action_state = "吐纳"
                tile = self._current_tile(player)
                self._add_log(f"你盘坐吐纳，周围灵气浓度约为 {tile.spirit_density}。")
            return self._serialize_world()

    def tick(self) -> None:
        with self._lock:
            self._world.tick += 1
            self._apply_cultivation()
            self._move_npcs()
            if self._world.tick % 20 == 0:
                self._add_log("山谷中的灵气缓慢流动。")

    def _create_world(self, seed: int) -> World:
        tiles = self._generate_tiles()
        player = Character(
            id="player",
            name="无名凡人",
            kind="player",
            race="人族",
            realm="凡人",
            element="无",
            spiritual_root="未测",
            x=MAP_WIDTH // 2,
            y=MAP_HEIGHT // 2,
            goal="活下去，寻找修仙机缘",
        )
        npcs = self._generate_npcs(tiles, player)
        return World(
            seed=seed,
            width=MAP_WIDTH,
            height=MAP_HEIGHT,
            tick=0,
            started_at=time.time(),
            tiles=tiles,
            player=player,
            npcs=npcs,
            log=["你在无名山谷醒来。这里灵气稀薄，但并非绝地。"],
        )

    def _generate_tiles(self) -> list[list[Tile]]:
        tiles: list[list[Tile]] = []
        center_x = MAP_WIDTH // 2
        center_y = MAP_HEIGHT // 2

        for y in range(MAP_HEIGHT):
            row: list[Tile] = []
            for x in range(MAP_WIDTH):
                terrain = "grass"
                if x in (0, MAP_WIDTH - 1) or y in (0, MAP_HEIGHT - 1):
                    terrain = "stone"
                else:
                    roll = self._rng.random()
                    if roll < 0.10:
                        terrain = "forest"
                    elif roll < 0.15:
                        terrain = "stone"
                    elif roll < 0.19:
                        terrain = "water"

                # Keep the starting area readable and passable.
                if abs(x - center_x) <= 3 and abs(y - center_y) <= 3:
                    terrain = "grass"

                data = TERRAIN[terrain]
                spirit_density = data["spirit_density"] + self._rng.uniform(-0.15, 0.2)
                row.append(
                    Tile(
                        x=x,
                        y=y,
                        terrain=terrain,
                        spirit_density=round(max(0.1, spirit_density), 2),
                        blocked=data["blocked"],
                    )
                )
            tiles.append(row)
        return tiles

    def _generate_npcs(self, tiles: list[list[Tile]], player: Character) -> list[Character]:
        npcs: list[Character] = []
        for index, name in enumerate(NPC_NAMES[:6], start=1):
            x, y = self._find_spawn_tile(tiles, player, npcs)
            npcs.append(
                Character(
                    id=f"npc_{index:03d}",
                    name=name,
                    kind="npc",
                    race="人族",
                    realm="凡人",
                    element="无",
                    spiritual_root="未知",
                    x=x,
                    y=y,
                    hp=100,
                    max_hp=100,
                    mp=0,
                    max_mp=0,
                    goal=self._rng.choice(["寻找出路", "采集草药", "观察地形", "避开危险"]),
                )
            )
        return npcs

    def _find_spawn_tile(
        self, tiles: list[list[Tile]], player: Character, npcs: list[Character]
    ) -> tuple[int, int]:
        occupied = {(player.x, player.y)}
        occupied.update((npc.x, npc.y) for npc in npcs)
        for _ in range(200):
            x = self._rng.randint(2, MAP_WIDTH - 3)
            y = self._rng.randint(2, MAP_HEIGHT - 3)
            if not tiles[y][x].blocked and (x, y) not in occupied:
                return x, y
        return 2, 2

    def _move_npcs(self) -> None:
        occupied = {(self._world.player.x, self._world.player.y)}
        occupied.update((npc.x, npc.y) for npc in self._world.npcs)

        for npc in self._world.npcs:
            self._update_npc_state(npc)
            if npc.action_state == "吐纳":
                continue
            if self._rng.random() > 0.45:
                continue
            dx, dy = self._rng.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
            target_x = npc.x + dx
            target_y = npc.y + dy
            if self._can_move_to(target_x, target_y) and (target_x, target_y) not in occupied:
                occupied.discard((npc.x, npc.y))
                npc.x = target_x
                npc.y = target_y
                occupied.add((npc.x, npc.y))

    def _update_npc_state(self, npc: Character) -> None:
        tile = self._current_tile(npc)
        if npc.action_state == "吐纳":
            if self._rng.random() < 0.06:
                npc.action_state = "探索"
                npc.goal = self._rng.choice(["寻找出路", "采集草药", "观察地形", "避开危险"])
            return
        if tile.spirit_density >= 1.25 and self._rng.random() < 0.10:
            npc.action_state = "吐纳"
            npc.goal = "就地吐纳"

    def _apply_cultivation(self) -> None:
        for character in [self._world.player, *self._world.npcs]:
            if character.action_state != "吐纳":
                continue
            gain = self._calculate_cultivation_gain(character)
            character.cultivation = round(character.cultivation + gain, 2)

            if character.kind == "player" and self._world.tick % 6 == 0:
                self._add_log(f"你吐纳一周天，修为 +{gain:.2f}。")

    def _calculate_cultivation_gain(self, character: Character) -> float:
        realm = self._data["realms"].get(character.realm, self._data["realms"]["凡人"])
        root = self._data["spiritual_roots"].get(
            character.spiritual_root, self._data["spiritual_roots"]["未测"]
        )
        tile = self._current_tile(character)
        return realm["base_cultivation_rate"] * root["efficiency"] * tile.spirit_density

    def _current_tile(self, character: Character) -> Tile:
        return self._world.tiles[character.y][character.x]

    def _can_move_to(self, x: int, y: int) -> bool:
        if x < 0 or x >= self._world.width or y < 0 or y >= self._world.height:
            return False
        return not self._world.tiles[y][x].blocked

    def _add_log(self, message: str) -> None:
        self._world.log.append(f"[{self._world.tick:04d}] {message}")
        self._world.log = self._world.log[-8:]

    def _serialize_world(self) -> dict[str, Any]:
        return {
            "time": {
                "tick": self._world.tick,
                "seconds_per_tick": TICK_SECONDS,
                "label": f"第 {self._world.tick} 刻",
            },
            "map": {
                "name": "无名山谷",
                "width": self._world.width,
                "height": self._world.height,
                "tiles": [[asdict(tile) for tile in row] for row in self._world.tiles],
            },
            "camera": {
                "mode": "player_centered",
                "viewport_width": 25,
                "viewport_height": 17,
            },
            "player": asdict(self._world.player),
            "npcs": [asdict(npc) for npc in self._world.npcs],
            "current_tile": asdict(self._current_tile(self._world.player)),
            "progression": self._serialize_progression(self._world.player),
            "log": list(self._world.log),
        }

    def _serialize_progression(self, character: Character) -> dict[str, Any]:
        realm = self._data["realms"].get(character.realm, self._data["realms"]["凡人"])
        required = realm["cultivation_required"]
        return {
            "current": round(character.cultivation, 2),
            "required": required,
            "percent": min(100, round(character.cultivation / required * 100, 1)),
            "next_realm": realm["next_realm"] or "暂未开放",
            "next_realm_available": realm["next_realm"] is not None,
        }


game_state = GameState()
