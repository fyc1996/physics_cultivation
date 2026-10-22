from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import threading
from typing import Any
from urllib.parse import unquote

from backend.data_loader import DataValidationError

try:
    from backend.game_state import GameState, GameRuleError, TICK_SECONDS, game_state
except DataValidationError as exc:
    raise SystemExit(f"Cannot start game: {exc}") from exc

from backend.save_manager import SaveError, SaveManager


ROOT_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT_DIR / "prototype" / "frontend"
HOST = "127.0.0.1"
PORT = 8765
MAX_REQUEST_BYTES = 64 * 1024


class InvalidRequest(ValueError):
    def __init__(self, message: str, status: HTTPStatus = HTTPStatus.BAD_REQUEST) -> None:
        super().__init__(message)
        self.status = status


class GameRequestHandler(BaseHTTPRequestHandler):
    server_version = "DaoOfAI/0.3"

    @property
    def game(self) -> GameState:
        return getattr(self.server, "game_state", game_state)

    @property
    def saves(self) -> SaveManager:
        return self.server.save_manager

    def do_GET(self) -> None:
        if self.path == "/api/world":
            self._send_json(self.game.snapshot())
            return
        if self.path == "/api/save/status":
            self._send_json(self.saves.status())
            return

        self._serve_static_file()

    def do_POST(self) -> None:
        routes = {
            "/api/player/move", "/api/player/cultivate", "/api/player/interact",
            "/api/player/breakthrough", "/api/world/pause", "/api/save", "/api/load",
            "/api/player/attack", "/api/player/retreat", "/api/player/rest", "/api/player/use-herb",
        }
        if getattr(self.server, "enable_debug_tick", False):
            routes.add("/api/world/tick")
        if self.path not in routes:
            self._send_json({"error": "Not found", "code": "not_found"}, status=HTTPStatus.NOT_FOUND)
            return

        try:
            payload = self._read_json()
            if self.path == "/api/player/move":
                if set(payload) != {"dx", "dy"}:
                    raise InvalidRequest("Movement requires exactly dx and dy.")
                dx, dy = payload["dx"], payload["dy"]
                if any(type(value) is not int or value not in (-1, 0, 1) for value in (dx, dy)):
                    raise InvalidRequest("dx and dy must be integers between -1 and 1.")
                if dx and dy:
                    raise InvalidRequest("Diagonal movement is not supported.")
                world = self.game.move_player(dx, dy)
            elif self.path == "/api/player/cultivate":
                active = self._field(payload, "active", bool)
                world = self.game.set_cultivation(active)
            elif self.path == "/api/player/interact":
                target_id = self._field(payload, "target_id", str)
                world = self.game.interact(target_id)
            elif self.path == "/api/player/breakthrough":
                target_id = self._field(payload, "target_realm_id", str)
                world = self.game.breakthrough(target_id)
            elif self.path == "/api/world/pause":
                paused = self._field(payload, "paused", bool)
                world = self.game.set_paused(paused)
            elif self.path == "/api/player/attack":
                target_id = self._field(payload, "target_id", str)
                world = self.game.start_combat(target_id)
            elif self.path == "/api/player/rest":
                active = self._field(payload, "active", bool)
                world = self.game.set_rest(active)
            elif self.path in {"/api/player/retreat", "/api/player/use-herb"}:
                if payload:
                    raise InvalidRequest("This action does not accept request fields.")
                world = self.game.retreat() if self.path.endswith("retreat") else self.game.use_herb()
            elif self.path == "/api/save":
                slot_id = self._field(payload, "slot_id", str)
                world = self.saves.save(slot_id)
            elif self.path == "/api/load":
                slot_id = self._field(payload, "slot_id", str)
                world = self.saves.load(slot_id)
            else:
                if payload:
                    raise InvalidRequest("Tick does not accept request fields.")
                self.game.tick()
                world = self.game.snapshot()
        except InvalidRequest as exc:
            self.close_connection = True
            code = "request_too_large" if exc.status == HTTPStatus.REQUEST_ENTITY_TOO_LARGE else "invalid_request"
            self._send_json({"error": str(exc), "code": code}, status=exc.status)
            return
        except (GameRuleError, SaveError) as exc:
            self._send_json({"error": str(exc), "code": exc.code}, status=exc.status)
            return
        self._send_json(world)

    @staticmethod
    def _field(payload: dict[str, Any], field: str, value_type: type) -> Any:
        if set(payload) != {field} or type(payload[field]) is not value_type:
            raise InvalidRequest(f"Request requires exactly {field} as {value_type.__name__}.")
        if value_type is str and not payload[field]:
            raise InvalidRequest(f"{field} cannot be empty.")
        return payload[field]

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _serve_static_file(self) -> None:
        requested_path = self.path.split("?", 1)[0]
        if requested_path == "/":
            requested_path = "/index.html"

        relative_path = Path(unquote(requested_path.lstrip("/")))
        file_path = (FRONTEND_DIR / relative_path).resolve()

        if not self._is_inside_frontend(file_path) or not file_path.is_file():
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return

        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        data = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _is_inside_frontend(self, file_path: Path) -> bool:
        try:
            file_path.relative_to(FRONTEND_DIR.resolve())
            return True
        except ValueError:
            return False

    def _read_json(self) -> dict[str, Any]:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise InvalidRequest("Invalid Content-Length.") from exc
        if content_length < 0:
            raise InvalidRequest("Content-Length cannot be negative.")
        if content_length > MAX_REQUEST_BYTES:
            raise InvalidRequest("Request body exceeds 64 KiB.", HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        if content_length == 0:
            return {}
        raw_body = self.rfile.read(content_length)
        try:
            payload = json.loads(raw_body.decode("utf-8"), object_pairs_hook=self._unique_keys)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise InvalidRequest("Request body must be valid UTF-8 JSON.") from exc
        if not isinstance(payload, dict):
            raise InvalidRequest("Request JSON must be an object.")
        return payload

    @staticmethod
    def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result = {}
        for key, value in pairs:
            if key in result:
                raise InvalidRequest("Request JSON contains duplicate fields.")
            result[key] = value
        return result

    def _send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def create_server(game: GameState | None = None, *, save_dir: Path | None = None,
                  port: int = PORT, debug_tick: bool = False) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer((HOST, port), GameRequestHandler)
    httpd.game_state = game if game is not None else game_state
    httpd.save_manager = SaveManager(httpd.game_state, save_dir=save_dir)
    httpd.enable_debug_tick = debug_tick
    return httpd


def run_tick_loop(stop_event: threading.Event, game: GameState | None = None) -> None:
    game = game if game is not None else game_state
    while not stop_event.wait(TICK_SECONDS):
        game.tick()


def main() -> None:
    httpd = create_server()
    stop_event = threading.Event()
    tick_thread = threading.Thread(target=run_tick_loop, args=(stop_event, httpd.game_state), daemon=True)
    tick_thread.start()

    print(f"Dao of AI local server running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        tick_thread.join(timeout=2)
        httpd.server_close()


if __name__ == "__main__":
    main()
