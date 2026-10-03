from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import threading
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from backend.game_state import GameState
from backend.main import create_server


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.game = GameState(seed=12345)
        self.save_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.save_directory.cleanup)
        self.server = create_server(self.game, save_dir=Path(self.save_directory.name), port=0, debug_tick=True)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def discover(self):
        self.game.move_player(1, 0)
        return self.game.interact("root_stone_001")

    def close_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.assertFalse(self.thread.is_alive())

    def request(self, method, path, body=None):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request(method, path, body=body,
                               headers={"Content-Type": "application/json"})
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def request_json(self, method, path, payload=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        status, headers, content = self.request(method, path, body)
        self.assertIn("application/json", headers["Content-Type"])
        self.assertEqual(int(headers["Content-Length"]), len(content))
        return status, json.loads(content)

    def test_page_and_static_assets(self):
        for path, content_type in (("/", "text/html"), ("/src/game.js", "javascript"),
                                   ("/styles.css", "text/css")):
            with self.subTest(path=path):
                status, headers, content = self.request("GET", path)
                self.assertEqual(status, 200)
                self.assertIn(content_type, headers["Content-Type"])
                self.assertGreater(len(content), 0)
                self.assertEqual(int(headers["Content-Length"]), len(content))

    def test_world_move_cultivate_and_development_tick(self):
        status, world = self.request_json("GET", "/api/world")
        self.assertEqual(status, 200)
        self.assertEqual(world, self.game.snapshot())
        status, world = self.request_json("POST", "/api/player/move", {"dx": 1, "dy": 0})
        self.assertEqual(status, 200)
        self.assertEqual((world["player"]["x"], world["player"]["y"]), (25, 24))
        status, world = self.request_json("POST", "/api/player/interact", {"target_id": "root_stone_001"})
        self.assertEqual(status, 200)
        self.assertTrue(world["player"]["root_revealed"])
        status, world = self.request_json("POST", "/api/player/cultivate", {"active": True})
        self.assertEqual(status, 200)
        self.assertEqual(world["player"]["action_state"], "吐纳")
        status, world = self.request_json("POST", "/api/world/tick")
        self.assertEqual(status, 200)
        self.assertEqual(world["time"]["tick"], 1)
        self.assertGreater(world["player"]["cultivation"], 0)

    def test_unknown_and_static_traversal_return_404(self):
        original = self.game.snapshot()
        for method, path, body in (("GET", "/missing-file", None),
                                   ("GET", "/../PROJECT_LOG.md", None),
                                   ("GET", "/%2e%2e/PROJECT_LOG.md", None),
                                   ("POST", "/api/missing", b"not-json")):
            with self.subTest(method=method, path=path):
                status, _, content = self.request(method, path, body)
                self.assertEqual(status, 404)
                self.assertIsInstance(json.loads(content)["error"], str)
                self.assertEqual(self.game.snapshot(), original)

    def test_invalid_movement_is_400_and_never_changes_state(self):
        bodies = [b"", b"{", b"[]", b"null", b'"text"', b'{}',
                  b'{"dx": 1}', b'{"dy": 1}',
                  b'{"dx": "1", "dy": 0}', b'{"dx": 1.0, "dy": 0}',
                  b'{"dx": true, "dy": 0}', b'{"dx": 0, "dy": false}',
                  b'{"dx": 2, "dy": 0}', b'{"dx": 0, "dy": -2}',
                  b'{"dx": 1, "dy": 1}', b'{"dx": null, "dy": 0}', b"\xff"]
        self.discover()
        self.game.set_cultivation(True)
        original = self.game.snapshot()
        for body in bodies:
            with self.subTest(body=body):
                for _ in range(2):
                    status, _, content = self.request("POST", "/api/player/move", body)
                    self.assertEqual(status, 400)
                    error = json.loads(content)
                    self.assertIsInstance(error["error"], str)
                    self.assertIsInstance(error["code"], str)
                    self.assertEqual(self.game.snapshot(), original)

    def test_invalid_cultivate_body_does_not_toggle_state(self):
        original = self.game.snapshot()
        for body in (b"{", b"[]", b"null", b"\xff", b"{}", b'{"active":1}',
                     b'{"active":true,"active":false}', b'{"active":true,"extra":0}'):
            with self.subTest(body=body):
                for _ in range(2):
                    status, _, content = self.request("POST", "/api/player/cultivate", body)
                    self.assertEqual(status, 400)
                    self.assertIsInstance(json.loads(content)["code"], str)
                    self.assertEqual(self.game.snapshot(), original)

    def test_oversized_known_body_is_413_unknown_route_is_404(self):
        original = self.game.snapshot()
        body = b" " * (64 * 1024 + 1)
        for path, expected in (("/api/player/move", 413), ("/api/player/cultivate", 413),
                               ("/api/missing", 404)):
            with self.subTest(path=path):
                status, _, content = self.request("POST", path, body)
                self.assertEqual(status, expected)
                self.assertIsInstance(json.loads(content)["error"], str)
                self.assertEqual(self.game.snapshot(), original)

    def test_new_world_hides_root_and_rejects_cultivation(self):
        status, world = self.request_json("GET", "/api/world")
        self.assertEqual(status, 200)
        self.assertIsNone(world["player"]["root_id"])
        self.assertEqual(world["player"]["root_elements"], [])
        self.assertIsNone(world["player"]["root_efficiency"])
        before = self.game.snapshot()
        status, error = self.request_json("POST", "/api/player/cultivate", {"active": True})
        self.assertEqual(status, 409)
        self.assertEqual(error["code"], "root_not_revealed")
        self.assertEqual(self.game.snapshot(), before)

    def test_pause_rejects_actions_but_allows_storage_and_query(self):
        self.discover()
        self.game.set_cultivation(True)
        status, paused = self.request_json("POST", "/api/world/pause", {"paused": True})
        self.assertEqual(status, 200)
        self.assertTrue(paused["time"]["paused"])
        for path, payload in (("/api/player/move", {"dx": 1, "dy": 0}),
                              ("/api/player/interact", {"target_id": "root_stone_001"}),
                              ("/api/player/cultivate", {"active": False}),
                              ("/api/player/breakthrough", {"target_realm_id": "qi_1"})):
            with self.subTest(path=path):
                status, error = self.request_json("POST", path, payload)
                self.assertEqual(status, 409)
                self.assertEqual(error["code"], "world_paused")
                self.assertEqual(self.game.snapshot(), paused)
        status, saved = self.request_json("POST", "/api/save", {"slot_id": "slot01"})
        self.assertEqual(status, 200)
        status, save_status = self.request_json("GET", "/api/save/status")
        self.assertEqual(status, 200)
        self.assertTrue(save_status["exists"])
        status, loaded = self.request_json("POST", "/api/load", {"slot_id": "slot01"})
        self.assertEqual(status, 200)
        self.assertTrue(loaded["time"]["paused"])
        self.assertEqual(loaded["player"], paused["player"])

    def test_missing_and_invalid_slot_error_never_writes_files(self):
        status, error = self.request_json("POST", "/api/load", {"slot_id": "slot01"})
        self.assertEqual(status, 404)
        self.assertEqual(error["code"], "save_not_found")
        for slot in ("../other", "", "slot02"):
            for path in ("/api/save", "/api/load"):
                status, _ = self.request_json("POST", path, {"slot_id": slot})
                self.assertEqual(status, 400)
        self.assertEqual(list(Path(self.save_directory.name).iterdir()), [])

    def test_breakthrough_is_manual_and_idempotent_over_http(self):
        self.discover()
        self.game._world.player.cultivation = 123.45
        payload = {"target_realm_id": "qi_1"}
        status, first = self.request_json("POST", "/api/player/breakthrough", payload)
        self.assertEqual(status, 200)
        self.assertEqual(first["player"]["realm_id"], "qi_1")
        self.assertAlmostEqual(first["player"]["cultivation"], 23.45)
        status, again = self.request_json("POST", "/api/player/breakthrough", payload)
        self.assertEqual(status, 200)
        self.assertEqual(first, again)

    def test_default_server_disables_manual_tick(self):
        self.server.enable_debug_tick = False
        before = self.game.snapshot()
        status, _ = self.request_json("POST", "/api/world/tick")
        self.assertEqual(status, 404)
        self.assertEqual(self.game.snapshot(), before)

    def test_combat_http_invalid_fields_and_pause_do_not_mutate(self):
        before = self.game.snapshot()
        for path, payload in (("/api/player/attack", {}),
                              ("/api/player/attack", {"target_id": True}),
                              ("/api/player/attack", {"target_id": "redtail_001", "extra": 0}),
                              ("/api/player/rest", {"active": 1}),
                              ("/api/player/retreat", {"target_id": "redtail_001"}),
                              ("/api/player/use-herb", {"amount": 1})):
            status, error = self.request_json("POST", path, payload)
            self.assertEqual((status, error["code"]), (400, "invalid_request"))
            self.assertEqual(self.game.snapshot(), before)
        paused = self.game.set_paused(True)
        for path, payload in (("/api/player/attack", {"target_id": "redtail_001"}),
                              ("/api/player/rest", {"active": True}),
                              ("/api/player/retreat", {}), ("/api/player/use-herb", {})):
            status, error = self.request_json("POST", path, payload)
            self.assertEqual((status, error["code"]), (409, "world_paused"))
            self.assertEqual(self.game.snapshot(), paused)

    def test_combat_http_victory_reward_and_recovery(self):
        self.discover()
        self.game._world.player.cultivation = 100
        self.game.breakthrough("qi_1")
        enemy = self.game.snapshot()["combat"]["enemy"]
        # Position a test player next to the encounter without changing normal APIs.
        player = self.game._world.player
        candidates = [(enemy["x"] - 1, enemy["y"]), (enemy["x"] + 1, enemy["y"]),
                      (enemy["x"], enemy["y"] - 1), (enemy["x"], enemy["y"] + 1)]
        player.x, player.y = next((x, y) for x, y in candidates
                                 if self.game._can_move_to(x, y)
                                 and not any(n.x == x and n.y == y for n in self.game._world.npcs))
        status, started = self.request_json("POST", "/api/player/attack", {"target_id": enemy["id"]})
        self.assertEqual(status, 200)
        status, repeated = self.request_json("POST", "/api/player/attack", {"target_id": enemy["id"]})
        self.assertEqual((status, repeated), (200, started))
        status, error = self.request_json("POST", "/api/player/move", {"dx": 1, "dy": 0})
        self.assertEqual((status, error["code"]), (409, "combat_active"))
        for _ in range(12):
            status, state = self.request_json("POST", "/api/world/tick", {})
            self.assertEqual(status, 200)
        self.assertEqual((state["combat"]["wins"], state["combat"]["herbs"]), (1, 1))
        status, recovered = self.request_json("POST", "/api/player/use-herb", {})
        self.assertEqual(status, 200)
        self.assertEqual(recovered["player"]["hp"], 130)
        self.assertEqual(recovered["combat"]["herbs"], 0)
        before = self.game.snapshot()
        status, _ = self.request_json("POST", "/api/player/use-herb", {})
        self.assertEqual(status, 409)
        self.assertEqual(self.game.snapshot(), before)

    def test_new_endpoints_reject_missing_or_wrong_fields(self):
        before = self.game.snapshot()
        for path, bad in (("/api/player/interact", {"target_id": 1}),
                          ("/api/player/breakthrough", {"target_realm_id": []}),
                          ("/api/world/pause", {"paused": 1}),
                          ("/api/save", {"slot_id": None}),
                          ("/api/load", {"slot_id": True})):
            with self.subTest(path=path):
                for payload in ({}, bad):
                    status, error = self.request_json("POST", path, payload)
                    self.assertEqual(status, 400)
                    self.assertEqual(error["code"], "invalid_request")
                    self.assertEqual(self.game.snapshot(), before)
