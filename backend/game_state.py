from __future__ import annotations

from dataclasses import asdict, dataclass, field
import random
import math
import secrets
import threading
import time
from typing import Any

from backend.data_loader import load_game_data, load_json, DataValidationError
from backend.combat import CombatState, create_combat, ENEMY_ID, ENEMY_HP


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
    realm_id: str
    root_id: str
    root_elements: list[str]
    root_revealed: bool
    x: int
    y: int
    hp: int = 100
    max_hp: int = 100
    mp: int = 0
    max_mp: int = 0
    cultivation: float = 0
    action_state: str = "探索"
    goal: str = "观察周围"
    techniques: list[str] = field(default_factory=list)
    intro_granted: bool = False
    first_breakthrough: bool = False


@dataclass
class World:
    seed: int
    width: int
    height: int
    tick: int
    started_at: float
    paused: bool
    tiles: list[list[Tile]]
    player: Character
    npcs: list[Character] = field(default_factory=list)
    log: list[str] = field(default_factory=list)
    interactions: list[dict[str, Any]] = field(default_factory=list)
    combat: CombatState | None = None


class GameRuleError(ValueError):
    def __init__(self, code: str, message: str, status: int = 409) -> None:
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def load_progression(data: dict[str, Any]) -> dict[str, Any]:
    config = load_json("progression.json")
    if not isinstance(config, dict):
        raise DataValidationError("progression: must be an object")
    weights = config.get("root_weights")
    eligible = {"root_poor", "root_mixed", "root_single", "root_heavenly"}
    if not isinstance(weights, dict) or set(weights) != eligible:
        raise DataValidationError("progression.root_weights: requires the four playable root IDs")
    root_ids = {row["id"] for row in data["spiritual_roots"].values()}
    for root_id, weight in weights.items():
        try:
            valid_weight = not isinstance(weight, bool) and isinstance(weight, (int, float)) and math.isfinite(weight) and weight > 0
        except OverflowError:
            valid_weight = False
        if root_id not in root_ids or not valid_weight:
            raise DataValidationError(f"progression.root_weights.{root_id}: must reference a root with finite positive weight")
    try:
        valid_total = math.isfinite(sum(weights.values()))
    except OverflowError:
        valid_total = False
    if not valid_total:
        raise DataValidationError("progression.root_weights: total must be finite")
    elements = config.get("elements")
    if not isinstance(elements, dict) or set(elements) != {"metal", "wood", "water", "fire", "earth"} or any(not isinstance(v, str) or not v for v in elements.values()):
        raise DataValidationError("progression.elements: requires five named element IDs")
    techniques = config.get("techniques")
    if not isinstance(techniques, dict) or any(not isinstance(v, dict) or not isinstance(v.get("name"), str) or not v["name"] for v in techniques.values()):
        raise DataValidationError("progression.techniques: requires named technique definitions")
    if config.get("intro_technique_id") != "basic_breathing" or "basic_breathing" not in techniques:
        raise DataValidationError("progression.intro_technique_id: basic_breathing must exist")
    if config.get("first_target_realm_id") != "qi_1" or not any(r["id"] == "qi_1" for r in data["realms"].values()):
        raise DataValidationError("progression.first_target_realm_id: qi_1 must exist")
    return config


class GameState:
    def __init__(self, seed: int | None = None) -> None:
        if seed is None:
            seed = secrets.randbits(64)
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        self._rng = random.Random(seed)
        self._data = load_game_data()
        self._data["progression"] = load_progression(self._data)
        self._realms = {row["id"]: (name, row) for name, row in self._data["realms"].items()}
        self._roots = {row["id"]: (name, row) for name, row in self._data["spiritual_roots"].items()}
        self._world = self._create_world(seed)
        self._lock = threading.Lock()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self._serialize_world()

    def move_player(self, dx: int, dy: int) -> dict[str, Any]:
        if any(isinstance(v, bool) or not isinstance(v, int) for v in (dx, dy)):
            raise GameRuleError("invalid_request", "移动方向必须为整数。", 400)
        dx = max(-1, min(1, dx))
        dy = max(-1, min(1, dy))
        if dx != 0 and dy != 0:
            dy = 0

        with self._lock:
            self._ensure_running()
            self._ensure_not_fighting()
            target_x = self._world.player.x + dx
            target_y = self._world.player.y + dy
            if (dx or dy) and self._can_move_to(target_x, target_y) and not any(n.x == target_x and n.y == target_y for n in self._world.npcs):
                self._world.player.x = target_x
                self._world.player.y = target_y
                if self._world.player.action_state in {"吐纳", "休息"}:
                    previous_action = self._world.player.action_state
                    self._world.player.action_state = "探索"
                    self._add_log("你收束呼吸，停止吐纳。" if previous_action == "吐纳" else "你起身移动，结束休息。")
                self._add_log(f"你移动到 ({target_x}, {target_y})。")
            elif dx or dy:
                self._add_log("前方无法通行。")
            return self._serialize_world()

    def set_cultivation(self, active: bool) -> dict[str, Any]:
        if not isinstance(active, bool):
            raise GameRuleError("invalid_request", "吐纳状态必须为布尔值。", 400)
        with self._lock:
            self._ensure_running()
            self._ensure_not_fighting()
            player = self._world.player
            if active:
                if not player.root_revealed:
                    raise GameRuleError("root_not_revealed", "请先到测灵石检测灵根。")
                if "basic_breathing" not in player.techniques:
                    raise GameRuleError("technique_required", "尚未习得入门吐纳法。")
                if player.cultivation >= self._realms[player.realm_id][1]["cultivation_required"]:
                    raise GameRuleError("cultivation_capped", "修为已达当前境界瓶颈，无法继续增长。")
            if active == (player.action_state == "吐纳"):
                return self._serialize_world()
            if not active:
                player.action_state = "探索"
                self._add_log("你停止吐纳，重新观察周围。")
            else:
                player.action_state = "吐纳"
                tile = self._current_tile(player)
                self._add_log(f"你盘坐吐纳，周围灵气浓度约为 {tile.spirit_density}。")
            return self._serialize_world()

    def toggle_player_cultivation(self) -> dict[str, Any]:
        # Compatibility for local tools; HTTP uses explicit set_cultivation.
        return self.set_cultivation(self.snapshot()["player"]["action_state"] != "吐纳")

    def _ensure_running(self) -> None:
        if self._world.paused:
            raise GameRuleError("world_paused", "世界已暂停，请先恢复。")

    def _ensure_not_fighting(self) -> None:
        if self._world.combat.target_id is not None:
            raise GameRuleError("combat_active", "交战中无法进行该操作，请先撤退。")

    def set_paused(self, paused: bool) -> dict[str, Any]:
        if not isinstance(paused, bool):
            raise GameRuleError("invalid_request", "暂停状态必须为布尔值。", 400)
        with self._lock:
            self._world.paused = paused
            return self._serialize_world()

    def interact(self, target_id: str) -> dict[str, Any]:
        if not isinstance(target_id, str) or not target_id:
            raise GameRuleError("invalid_request", "交互目标必须为非空字符串。", 400)
        with self._lock:
            self._ensure_running()
            self._ensure_not_fighting()
            target = next((obj for obj in self._world.interactions if obj["id"] == target_id), None)
            if target is None:
                raise GameRuleError("target_not_found", "找不到该交互目标。", 404)
            player = self._world.player
            if abs(player.x - target["x"]) + abs(player.y - target["y"]) > 1:
                raise GameRuleError("out_of_range", "请靠近测灵石再检测。")
            if not player.root_revealed:
                player.root_revealed = True
                self._add_log(f"测灵石亮起：你拥有{self._roots[player.root_id][0]}。")
            if not player.intro_granted:
                if "basic_breathing" not in player.techniques:
                    player.techniques.append("basic_breathing")
                player.intro_granted = True
                self._add_log("你习得入门吐纳法，可以开始吐纳。")
            player.goal = "积累修为，突破炼气一层" if not player.first_breakthrough else "探索山谷，继续修炼"
            return self._serialize_world()

    def breakthrough(self, target_realm_id: str) -> dict[str, Any]:
        if not isinstance(target_realm_id, str) or not target_realm_id:
            raise GameRuleError("invalid_request", "突破目标必须为非空字符串。", 400)
        with self._lock:
            self._ensure_running()
            self._ensure_not_fighting()
            player = self._world.player
            if target_realm_id == "qi_1" and player.realm_id == "qi_1" and player.first_breakthrough:
                return self._serialize_world()
            if target_realm_id != "qi_1" or player.realm_id != "mortal":
                raise GameRuleError("realm_not_available", "该境界暂未开放或不适用于当前角色。")
            if not player.root_revealed:
                raise GameRuleError("root_not_revealed", "请先检测灵根。")
            if "basic_breathing" not in player.techniques:
                raise GameRuleError("technique_required", "尚未习得入门吐纳法。")
            required = self._realms["mortal"][1]["cultivation_required"]
            if player.cultivation < required:
                raise GameRuleError("insufficient_cultivation", f"突破需要 {required} 修为。")
            player.cultivation = round(player.cultivation - required, 2)
            player.realm_id = "qi_1"
            realm = self._realms["qi_1"][1]
            player.hp = player.max_hp = realm["max_hp"]
            player.mp = player.max_mp = realm["max_mp"]
            player.first_breakthrough = True
            player.action_state = "探索"
            player.goal = "探索山谷，继续修炼"
            self._add_log("你成功开辟丹田，突破至炼气一层！后续境界暂未开放。")
            return self._serialize_world()

    def export_save(self) -> dict[str, Any]:
        from backend.save_codec import encode_state
        with self._lock:
            return encode_state(self._world, self._rng, self._data)

    def start_combat(self, target_id: str) -> dict[str, Any]:
        if not isinstance(target_id, str) or not target_id:
            raise GameRuleError("invalid_request", "交战目标必须为非空字符串。", 400)
        with self._lock:
            self._ensure_running()
            combat, player = self._world.combat, self._world.player
            if target_id != ENEMY_ID:
                raise GameRuleError("target_not_found", "找不到该敌人。", 404)
            if combat.target_id == target_id:
                return self._serialize_world()
            if player.realm_id != "qi_1":
                raise GameRuleError("realm_required", "请先突破至炼气一层再挑战。")
            if player.hp <= 0:
                raise GameRuleError("enemy_unavailable", "生命不足，请先恢复。")
            if combat.respawn_tick or combat.enemy_hp <= 0:
                raise GameRuleError("enemy_unavailable", "赤尾兽尚未刷新，请稍候。")
            if abs(player.x - combat.enemy_x) + abs(player.y - combat.enemy_y) > 1:
                raise GameRuleError("out_of_range", "请靠近赤尾兽再交战。")
            combat.target_id = target_id
            combat.next_round_tick = self._world.tick + 2
            combat.result = "none"
            player.action_state = "交战"
            player.goal = "击败赤尾兽，受伤时撤退恢复"
            self._add_log("你向赤尾兽发起挑战，每秒自动交锋一次。")
            return self._serialize_world()

    def _end_combat(self, result: str, cooldown: int) -> None:
        combat, player = self._world.combat, self._world.player
        combat.target_id = None
        combat.next_round_tick = 0
        combat.respawn_tick = self._world.tick + cooldown
        combat.result = result
        player.action_state = "探索"
        if result == "victory":
            combat.wins += 1
            combat.herbs += 1
            self._add_log("你击败赤尾兽，获得一株灵草！赤尾兽将在10秒后刷新。")
        else:
            player.x, player.y = combat.camp_x, combat.camp_y
            combat.enemy_hp = ENEMY_HP
            if result == "defeat":
                player.hp = 1
                self._add_log("你负伤败退回营地，保留1点生命；请休息恢复。")
            else:
                self._add_log("你撤退回营地，保留当前生命；赤尾兽将在6秒后可挑战。")
        player.goal = "休息或使用灵草恢复，再次挑战赤尾兽"

    def retreat(self) -> dict[str, Any]:
        with self._lock:
            self._ensure_running()
            if self._world.combat.target_id is not None:
                self._end_combat("retreat", 12)
            return self._serialize_world()

    def set_rest(self, active: bool) -> dict[str, Any]:
        if not isinstance(active, bool):
            raise GameRuleError("invalid_request", "休息状态必须为布尔值。", 400)
        with self._lock:
            self._ensure_running()
            self._ensure_not_fighting()
            combat, player = self._world.combat, self._world.player
            if active:
                if abs(player.x - combat.camp_x) + abs(player.y - combat.camp_y) > 1:
                    raise GameRuleError("not_at_camp", "请回到营地附近休息。")
                if player.hp >= player.max_hp:
                    raise GameRuleError("health_full", "生命已满，无需休息。")
                if player.action_state != "休息":
                    player.action_state = "休息"
                    self._add_log("你在营地休息，每刻恢复8点生命。")
            elif player.action_state == "休息":
                player.action_state = "探索"
                self._add_log("你结束休息。")
            return self._serialize_world()

    def use_herb(self) -> dict[str, Any]:
        with self._lock:
            self._ensure_running()
            self._ensure_not_fighting()
            combat, player = self._world.combat, self._world.player
            if player.hp >= player.max_hp:
                raise GameRuleError("health_full", "生命已满，无需使用灵草。")
            if combat.herbs <= 0:
                raise GameRuleError("no_herbs", "没有可使用的灵草。")
            combat.herbs -= 1
            player.hp = min(player.max_hp, player.hp + 40)
            if player.hp == player.max_hp and player.action_state == "休息":
                player.action_state = "探索"
            self._add_log("你使用一株灵草，恢复生命。")
            return self._serialize_world()

    def _apply_combat(self) -> None:
        combat, player = self._world.combat, self._world.player
        if combat.respawn_tick and self._world.tick >= combat.respawn_tick:
            combat.respawn_tick = 0
            combat.enemy_hp = ENEMY_HP
            self._add_log("赤尾兽已恢复，可以再次挑战。")
        if combat.target_id is not None and self._world.tick >= combat.next_round_tick:
            combat.enemy_hp = max(0, combat.enemy_hp - 12)
            if combat.enemy_hp == 0:
                self._end_combat("victory", 20)
            else:
                player.hp = max(0, player.hp - 8)
                if player.hp == 0:
                    self._end_combat("defeat", 12)
                else:
                    combat.next_round_tick = self._world.tick + 2
        if player.action_state == "休息":
            player.hp = min(player.max_hp, player.hp + 8)
            if player.hp == player.max_hp:
                player.action_state = "探索"
                self._add_log("生命已恢复，结束休息。")

    def _serialize_combat(self) -> dict[str, Any]:
        combat, player = self._world.combat, self._world.player
        attack_blockers, rest_blockers = [], []
        if self._world.paused:
            attack_blockers.append("世界已暂停")
            rest_blockers.append("世界已暂停")
        if combat.target_id is not None:
            attack_blockers.append("正在交战")
            rest_blockers.append("正在交战")
        if player.realm_id != "qi_1":
            attack_blockers.append("需先突破炼气一层")
        if player.hp <= 0:
            attack_blockers.append("生命不足")
        if combat.respawn_tick or combat.enemy_hp <= 0:
            attack_blockers.append("敌人尚未刷新")
        if abs(player.x - combat.enemy_x) + abs(player.y - combat.enemy_y) > 1:
            attack_blockers.append("请靠近赤尾兽")
        if abs(player.x - combat.camp_x) + abs(player.y - combat.camp_y) > 1:
            rest_blockers.append("请靠近营地")
        if player.hp >= player.max_hp:
            rest_blockers.append("生命已满")
        return {
            "active": combat.target_id is not None, "target_id": combat.target_id,
            "enemy": {"id": ENEMY_ID, "name": "赤尾兽", "x": combat.enemy_x, "y": combat.enemy_y,
                      "hp": combat.enemy_hp, "max_hp": ENEMY_HP,
                      "alive": combat.enemy_hp > 0 and combat.respawn_tick == 0,
                      "respawn_in_ticks": max(0, combat.respawn_tick - self._world.tick)},
            "camp": {"x": combat.camp_x, "y": combat.camp_y, "name": "营地"},
            "round_in_ticks": max(0, combat.next_round_tick - self._world.tick),
            "wins": combat.wins, "herbs": combat.herbs, "result": combat.result,
            "can_attack": not attack_blockers, "attack_blockers": attack_blockers,
            "can_rest": not rest_blockers, "rest_blockers": rest_blockers,
            "can_use_herb": not self._world.paused and combat.target_id is None and combat.herbs > 0 and player.hp < player.max_hp,
        }

    def validate_save(self, document: dict[str, Any]) -> None:
        from backend.save_codec import decode_state
        decode_state(document, self._data)

    def import_save(self, document: dict[str, Any]) -> dict[str, Any]:
        from backend.save_codec import decode_state
        world, rng = decode_state(document, self._data)
        with self._lock:
            self._world, self._rng = world, rng
            return self._serialize_world()

    def tick(self) -> None:
        with self._lock:
            if self._world.paused:
                return
            self._world.tick += 1
            self._apply_combat()
            self._apply_cultivation()
            self._move_npcs()
            if self._world.tick % 20 == 0:
                self._add_log("山谷中的灵气缓慢流动。")

    def _create_world(self, seed: int) -> World:
        tiles = self._generate_tiles()
        root_id, root_elements = self._generate_root()
        player = Character(
            id="player",
            name="无名凡人",
            kind="player",
            race="人族",
            realm_id="mortal",
            root_id=root_id,
            root_elements=root_elements,
            root_revealed=False,
            x=MAP_WIDTH // 2,
            y=MAP_HEIGHT // 2,
            goal="寻找附近的测灵石，揭晓灵根",
        )
        npcs = self._generate_npcs(tiles, player)
        world = World(
            seed=seed,
            width=MAP_WIDTH,
            height=MAP_HEIGHT,
            tick=0,
            started_at=time.time(),
            paused=False,
            tiles=tiles,
            player=player,
            npcs=npcs,
            log=["你在无名山谷醒来。这里灵气稀薄，但并非绝地。"],
            interactions=[{"id": "root_stone_001", "kind": "root_stone", "name": "测灵石", "x": player.x + 2, "y": player.y}],
        )
        world.combat = create_combat(world)
        return world

    def _generate_root(self) -> tuple[str, list[str]]:
        weights = self._data["progression"]["root_weights"]
        roll = self._rng.random() * sum(weights.values())
        cumulative = 0.0
        root_id = list(weights)[-1]
        for candidate, weight in weights.items():
            cumulative += weight
            if roll < cumulative:
                root_id = candidate
                break
        elements = list(self._data["progression"]["elements"])
        return root_id, elements if root_id == "root_mixed" else [self._rng.choice(elements)]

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
            root_id, root_elements = self._generate_root()
            npcs.append(
                Character(
                    id=f"npc_{index:03d}",
                    name=name,
                    kind="npc",
                    race="人族",
                    realm_id="mortal",
                    root_id=root_id,
                    root_elements=root_elements,
                    root_revealed=True,
                    techniques=["basic_breathing"],
                    intro_granted=True,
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
        occupied.add((self._world.combat.camp_x, self._world.combat.camp_y))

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
            if character.action_state != "吐纳" or not character.root_revealed or "basic_breathing" not in character.techniques:
                continue
            cap = self._realms[character.realm_id][1]["cultivation_required"]
            gain = round(min(self._calculate_cultivation_gain(character), max(0, cap - character.cultivation)), 2)
            character.cultivation = round(character.cultivation + gain, 2)
            if character.kind == "player" and character.cultivation >= cap:
                character.action_state = "探索"
                self._add_log("修为已达当前境界瓶颈，停止吐纳。")

            if character.kind == "player" and gain > 0 and self._world.tick % 6 == 0:
                self._add_log(f"你吐纳一周天，修为 +{gain:.2f}。")

    def _calculate_cultivation_gain(self, character: Character) -> float:
        realm = self._realms[character.realm_id][1]
        root = self._roots[character.root_id][1]
        tile = self._current_tile(character)
        return realm["base_cultivation_rate"] * root["efficiency"] * tile.spirit_density

    def _current_tile(self, character: Character) -> Tile:
        return self._world.tiles[character.y][character.x]

    def _can_move_to(self, x: int, y: int) -> bool:
        if x < 0 or x >= self._world.width or y < 0 or y >= self._world.height:
            return False
        combat = self._world.combat
        return not self._world.tiles[y][x].blocked and (combat is None or (x, y) != (combat.enemy_x, combat.enemy_y))

    def _add_log(self, message: str) -> None:
        self._world.log.append(f"[{self._world.tick:04d}] {message}")
        self._world.log = self._world.log[-8:]

    def _serialize_world(self) -> dict[str, Any]:
        return {
            "time": {
                "tick": self._world.tick,
                "seconds_per_tick": TICK_SECONDS,
                "label": f"第 {self._world.tick} 刻",
                "paused": self._world.paused,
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
            "player": self._serialize_character(self._world.player),
            "npcs": [self._serialize_character(npc) for npc in self._world.npcs],
            "interactions": [dict(obj) for obj in self._world.interactions],
            "current_tile": asdict(self._current_tile(self._world.player)),
            "progression": self._serialize_progression(self._world.player),
            "combat": self._serialize_combat(),
            "log": list(self._world.log),
        }

    def _serialize_progression(self, character: Character) -> dict[str, Any]:
        realm = self._realms[character.realm_id][1]
        required = realm["cultivation_required"]
        blockers = []
        if self._world.paused:
            blockers.append("世界已暂停")
        if self._world.combat.target_id is not None:
            blockers.append("正在交战")
        if character.realm_id != "mortal":
            blockers.append("后续境界暂未开放")
        if not character.root_revealed:
            blockers.append("尚未检测灵根")
        if "basic_breathing" not in character.techniques:
            blockers.append("尚未习得入门吐纳法")
        cultivation_blockers = [b for b in blockers if b != "后续境界暂未开放"]
        if character.cultivation >= required:
            cultivation_blockers.append("修为已达当前境界瓶颈")
        if character.cultivation < required and character.realm_id == "mortal":
            blockers.append("修为不足")
        return {
            "current": round(character.cultivation, 2),
            "required": required,
            "percent": min(100, round(character.cultivation / required * 100, 1)),
            "next_realm": realm["next_realm"] or "暂未开放",
            "next_realm_available": realm["next_realm"] is not None,
            "target_realm_id": "qi_1" if realm["next_realm"] else None,
            "can_breakthrough": not blockers,
            "blockers": blockers,
            "can_cultivate": not cultivation_blockers,
            "cultivation_blockers": cultivation_blockers,
        }

    def _serialize_character(self, character: Character) -> dict[str, Any]:
        result = asdict(character)
        result["realm"] = self._realms[character.realm_id][0]
        result["spiritual_root"] = self._roots[character.root_id][0] if character.root_revealed else "未测"
        result["element"] = "、".join(self._data["progression"]["elements"][e] for e in character.root_elements) if character.root_revealed else "无"
        result["root_efficiency"] = self._roots[character.root_id][1]["efficiency"] if character.root_revealed else None
        if not character.root_revealed:
            result["root_id"], result["root_elements"] = None, []
        if character.kind == "player":
            progress = self._serialize_progression(character)
            result["can_cultivate"] = progress["can_cultivate"]
            result["cultivation_blockers"] = list(progress["cultivation_blockers"])
        return result


game_state = GameState()
