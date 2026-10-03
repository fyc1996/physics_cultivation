from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import threading
import unittest
from unittest.mock import patch

from backend.game_state import GameState
from backend.main import GameRequestHandler


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.game = GameState(seed=12345)
        self.state_patch = patch("backend.main.game_state", self.game)
        self.state_patch.start()
        self.addCleanup(self.state_patch.stop)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), GameRequestHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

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
        status, world = self.request_json("POST", "/api/player/cultivate")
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
        self.game.toggle_player_cultivation()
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
        for body in (b"{", b"[]", b"null", b"\xff"):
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
