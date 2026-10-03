"""Versioned save facts, with validation before constructing candidate state."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone, timedelta
import math
import random
import time

SAVE_VERSION = 2
ELEMENTS = {"metal", "wood", "water", "fire", "earth"}
ROOTS = {"root_poor", "root_mixed", "root_single", "root_heavenly"}


class SaveValidationError(ValueError):
    def __init__(self, message, *, unsupported=False):
        super().__init__(message)
        self.unsupported = unsupported


def _require(condition, path, reason):
    if not condition:
        raise SaveValidationError(f"{path}: {reason}")


def _integer(value, path, minimum=0):
    _require(type(value) is int and value >= minimum, path, "must be an integer within range")
    return value


def _number(value, path, maximum=None, positive=False):
    try:
        valid = type(value) in (int, float) and math.isfinite(value) and value >= 0
    except OverflowError:
        valid = False
    _require(valid and (not positive or value > 0) and (maximum is None or value <= maximum), path, "must be a finite number within range")
    return value


def _text(value, path):
    _require(isinstance(value, str) and bool(value.strip()), path, "must be a non-empty string")
    return value


def _object(value, fields, path):
    _require(isinstance(value, dict), path, "must be an object")
    _require(set(value) == set(fields), path, "missing or unknown fields")


def encode_state(world, rng, data):
    def character(value):
        facts = asdict(value)
        facts.pop("max_hp")
        facts.pop("max_mp")
        return facts
    return {
        "save_version": SAVE_VERSION,
        "metadata": {"saved_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
                     "app_version": "0.3", "data_version": 1},
        "world": {"seed": world.seed, "width": world.width, "height": world.height,
                  "tick": world.tick, "paused": world.paused, "map_id": "nameless_valley",
                  "tiles": [[asdict(tile) for tile in row] for row in world.tiles],
                  "log": list(world.log)},
        "player": character(world.player), "npcs": [character(npc) for npc in world.npcs],
        "interactions": [dict(item) for item in world.interactions], "rng_state": rng.getstate(),
        "combat": asdict(world.combat),
    }


def decode_state(document, data):
    from backend.game_state import Character, Tile, World, TERRAIN
    _require(isinstance(document, dict), "save", "must be an object")
    version = document.get("save_version")
    if type(version) is not int or version not in (1, SAVE_VERSION):
        raise SaveValidationError("save_version: unsupported or missing version", unsupported=True)
    fields = {"save_version", "metadata", "world", "player", "npcs", "interactions", "rng_state"}
    if version == 2:
        fields.add("combat")
    _object(document, fields, "save")
    metadata = document["metadata"]
    _object(metadata, {"saved_at", "app_version", "data_version"}, "metadata")
    try:
        timestamp = datetime.fromisoformat(metadata["saved_at"])
        _require(timestamp.utcoffset() is not None, "metadata.saved_at", "timezone required")
    except (TypeError, ValueError) as exc:
        raise SaveValidationError("metadata.saved_at: invalid timestamp") from exc
    _text(metadata["app_version"], "metadata.app_version")
    _require(type(metadata["data_version"]) is int and metadata["data_version"] == 1, "metadata.data_version", "unsupported data version")
    facts = document["world"]
    _object(facts, {"seed", "width", "height", "tick", "paused", "map_id", "tiles", "log"}, "world")
    _require(type(facts["seed"]) is int, "world.seed", "integer required")
    _require(type(facts["width"]) is int and facts["width"] == 48 and type(facts["height"]) is int and facts["height"] == 48, "world", "only 48 by 48 supported")
    _integer(facts["tick"], "world.tick")
    _require(type(facts["paused"]) is bool, "world.paused", "boolean required")
    _require(facts["map_id"] == "nameless_valley", "world.map_id", "unknown map")
    _require(isinstance(facts["log"], list) and len(facts["log"]) <= 8 and all(isinstance(item, str) for item in facts["log"]), "world.log", "invalid log")
    source_tiles = facts["tiles"]
    _require(isinstance(source_tiles, list) and len(source_tiles) == 48, "world.tiles", "invalid rows")
    tiles = []
    for y, row in enumerate(source_tiles):
        _require(isinstance(row, list) and len(row) == 48, f"world.tiles[{y}]", "invalid row width")
        decoded_row = []
        for x, tile in enumerate(row):
            path = f"world.tiles[{y}][{x}]"
            _object(tile, {"x", "y", "terrain", "spirit_density", "blocked"}, path)
            _require(type(tile["x"]) is int and tile["x"] == x and type(tile["y"]) is int and tile["y"] == y, path, "coordinate mismatch")
            _require(isinstance(tile["terrain"], str) and tile["terrain"] in TERRAIN, path + ".terrain", "unknown terrain")
            _require(type(tile["blocked"]) is bool and tile["blocked"] == TERRAIN[tile["terrain"]]["blocked"], path + ".blocked", "terrain mismatch")
            _number(tile["spirit_density"], path + ".spirit_density", positive=True)
            decoded_row.append(Tile(**tile))
        tiles.append(decoded_row)
    realms = {row["id"]: row for row in data["realms"].values()}
    root_ids = {row["id"] for row in data["spiritual_roots"].values()}
    ids = set()
    occupied = set()
    def position(row, path):
        x = _integer(row["x"], path + ".x")
        y = _integer(row["y"], path + ".y")
        _require(x < 48 and y < 48 and not tiles[y][x].blocked, path, "position must be passable and in bounds")
    def character(row, path, kind):
        fields = {"id", "name", "kind", "race", "realm_id", "root_id", "root_elements", "root_revealed", "x", "y", "hp", "mp", "cultivation", "action_state", "goal", "techniques", "intro_granted", "first_breakthrough"}
        _object(row, fields, path)
        identity = _text(row["id"], path + ".id")
        _require(identity not in ids and ((kind == "player" and identity == "player") or (kind == "npc" and identity in {f"npc_{n:03d}" for n in range(1, 7)})), path + ".id", "invalid or duplicate identity")
        ids.add(identity)
        for key in ("name", "goal"):
            _text(row[key], path + "." + key)
        _require(row["kind"] == kind and row["race"] == "人族", path, "kind or race mismatch")
        _require(isinstance(row["realm_id"], str) and row["realm_id"] in realms, path + ".realm_id", "unknown realm")
        _require(isinstance(row["root_id"], str) and row["root_id"] in ROOTS & root_ids, path + ".root_id", "unknown actual root")
        elements = row["root_elements"]
        _require(isinstance(elements, list) and all(isinstance(e, str) and e in ELEMENTS for e in elements) and len(set(elements)) == len(elements), path + ".root_elements", "invalid elements")
        _require((row["root_id"] == "root_mixed" and set(elements) == ELEMENTS) or (row["root_id"] != "root_mixed" and len(elements) == 1), path + ".root_elements", "root cardinality mismatch")
        for flag in ("root_revealed", "intro_granted", "first_breakthrough"):
            _require(type(row[flag]) is bool, path + "." + flag, "boolean required")
        techniques = row["techniques"]
        known_techniques = data["progression"]["techniques"]
        _require(isinstance(techniques, list) and all(isinstance(t, str) and t in known_techniques for t in techniques) and len(set(techniques)) == len(techniques), path + ".techniques", "unknown or duplicate technique")
        _require(row["intro_granted"] == ("basic_breathing" in techniques), path, "intro flag and technique disagree")
        _require(not row["intro_granted"] or row["root_revealed"], path, "technique requires revealed root")
        if kind == "player":
            _require(row["root_revealed"] == row["intro_granted"], path, "discovery and reward disagree")
        _require(row["realm_id"] in ("mortal", "qi_1") and row["first_breakthrough"] == (row["realm_id"] == "qi_1"), path, "realm and breakthrough disagree")
        _require(not row["first_breakthrough"] or row["intro_granted"], path, "breakthrough requires technique")
        actions = ("探索", "吐纳", "交战", "休息") if version == 2 and kind == "player" else ("探索", "吐纳")
        _require(row["action_state"] in actions, path + ".action_state", "unknown action")
        if kind == "player" and row["action_state"] == "吐纳":
            _require(row["intro_granted"], path, "cultivation requires technique")
        realm = realms[row["realm_id"]]
        _number(row["hp"], path + ".hp", realm["max_hp"])
        _number(row["mp"], path + ".mp", realm["max_mp"])
        _number(row["cultivation"], path + ".cultivation")
        position(row, path)
        coordinate = (row["x"], row["y"])
        _require(coordinate not in occupied, path, "character position overlaps another character")
        occupied.add(coordinate)
        return Character(**row, max_hp=realm["max_hp"], max_mp=realm["max_mp"])
    player = character(document["player"], "player", "player")
    _require(isinstance(document["npcs"], list) and len(document["npcs"]) == 6, "npcs", "six NPCs required")
    npcs = [character(row, f"npcs[{n}]", "npc") for n, row in enumerate(document["npcs"])]
    interactions = document["interactions"]
    _require(isinstance(interactions, list) and len(interactions) == 1, "interactions", "one root stone required")
    stone = interactions[0]
    _object(stone, {"id", "kind", "name", "x", "y"}, "interactions[0]")
    _require(stone["id"] == "root_stone_001" and stone["kind"] == "root_stone", "interactions[0]", "unknown interaction")
    _text(stone["name"], "interactions[0].name")
    position(stone, "interactions[0]")
    candidate_rng = random.Random()
    try:
        raw_state = document["rng_state"]
        _require(isinstance(raw_state, (list, tuple)) and len(raw_state) == 3 and type(raw_state[0]) is int and raw_state[0] == 3 and isinstance(raw_state[1], (list, tuple)) and len(raw_state[1]) == 625, "rng_state", "invalid RNG structure")
        _require(all(type(item) is int and 0 <= item <= 0xFFFFFFFF for item in raw_state[1][:-1]) and type(raw_state[1][-1]) is int and 0 <= raw_state[1][-1] <= 624, "rng_state", "invalid RNG integers")
        if raw_state[2] is not None:
            _require(type(raw_state[2]) in (int, float) and math.isfinite(raw_state[2]), "rng_state", "invalid gaussian state")
        # The RNG format has two known sequence levels, so do not traverse
        # arbitrary JSON recursively before its shape has been checked.
        state = (raw_state[0], tuple(raw_state[1]), raw_state[2])
        candidate_rng.setstate(state)
    except (ValueError, TypeError, OverflowError) as exc:
        raise SaveValidationError("rng_state: invalid random state") from exc
    world = World(seed=facts["seed"], width=48, height=48, tick=facts["tick"], paused=facts["paused"], started_at=time.time(), tiles=tiles, player=player, npcs=npcs, log=list(facts["log"]), interactions=[dict(stone)])
    from backend.combat import create_combat
    if version == 1:
        # Only add new facts after the old document has passed validation.
        # Placement is deterministic and does not consume the saved RNG.
        try:
            world.combat = create_combat(world)
        except ValueError as exc:
            raise SaveValidationError("combat: no available migration positions") from exc
    else:
        world.combat = _decode_combat(document["combat"], world)
    return world, candidate_rng


def _decode_combat(row, world):
    from backend.combat import CombatState
    fields = {"enemy_x", "enemy_y", "camp_x", "camp_y", "enemy_hp", "target_id",
              "next_round_tick", "respawn_tick", "wins", "herbs", "result"}
    _object(row, fields, "combat")
    characters = {(c.x, c.y) for c in [world.player, *world.npcs]}
    npcs = {(c.x, c.y) for c in world.npcs}
    stones = {(s["x"], s["y"]) for s in world.interactions}
    for label in ("enemy", "camp"):
        x = _integer(row[label + "_x"], "combat." + label + "_x")
        y = _integer(row[label + "_y"], "combat." + label + "_y")
        _require(x < world.width and y < world.height and not world.tiles[y][x].blocked,
                 "combat." + label, "position must be passable and in bounds")
        forbidden = characters if label == "enemy" else npcs
        _require((x, y) not in forbidden | stones, "combat." + label, "position overlaps reserved object")
    _require((row["enemy_x"], row["enemy_y"]) != (row["camp_x"], row["camp_y"]),
             "combat", "enemy and camp overlap")
    _integer(row["enemy_hp"], "combat.enemy_hp")
    _require(row["enemy_hp"] <= 72, "combat.enemy_hp", "exceeds maximum")
    for name in ("next_round_tick", "respawn_tick", "wins", "herbs"):
        _integer(row[name], "combat." + name)
    _require(row["herbs"] <= row["wins"], "combat.herbs", "resources exceed earned rewards")
    _require(row["result"] in ("none", "victory", "retreat", "defeat"), "combat.result", "unknown result")
    _require(row["target_id"] in (None, "redtail_001"), "combat.target_id", "unknown target")
    active = row["target_id"] is not None
    _require(active == (world.player.action_state == "交战"), "combat", "target and player action disagree")
    distance = abs(world.player.x - row["enemy_x"]) + abs(world.player.y - row["enemy_y"])
    if active:
        _require(row["result"] == "none", "combat.result", "active combat cannot have a finished result")
        _require(world.player.realm_id == "qi_1" and world.player.hp > 0 and distance <= 1,
                 "combat", "active combat requires living eligible player next to enemy")
        _require(row["enemy_hp"] > 0 and row["respawn_tick"] == 0,
                 "combat", "active enemy cannot be dead or cooling down")
        _require(world.tick < row["next_round_tick"] <= world.tick + 2,
                 "combat.next_round_tick", "invalid next attack time")
    else:
        _require(row["next_round_tick"] == 0, "combat.next_round_tick", "inactive combat has attack scheduled")
        _require(row["enemy_hp"] in (0, 72), "combat.enemy_hp", "inactive enemy must be dead or fully reset")
    cooldown = row["respawn_tick"]
    if cooldown:
        _require(not active and world.tick < cooldown <= world.tick + 20,
                 "combat.respawn_tick", "invalid cooldown time")
        if row["enemy_hp"] == 72:
            _require(row["result"] in ("retreat", "defeat") and cooldown <= world.tick + 12,
                     "combat", "reset cooldown requires retreat or defeat")
    if row["enemy_hp"] == 0:
        _require(cooldown > world.tick and row["result"] == "victory" and row["wins"] > 0,
                 "combat", "dead enemy requires rewarded victory and future respawn")
    if row["result"] == "victory":
        _require(row["wins"] > 0, "combat.wins", "victory requires a recorded win")
    if world.player.action_state == "休息":
        distance = abs(world.player.x - row["camp_x"]) + abs(world.player.y - row["camp_y"])
        _require(distance <= 1 and world.player.hp < world.player.max_hp,
                 "combat", "rest requires wounded player at camp")
    return CombatState(**row)
