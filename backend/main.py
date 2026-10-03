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
    from backend.game_state import TICK_SECONDS, game_state
except DataValidationError as exc:
    raise SystemExit(f"Cannot start game: {exc}") from exc


ROOT_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT_DIR / "frontend"
HOST = "127.0.0.1"
PORT = 8765
MAX_REQUEST_BYTES = 64 * 1024


class InvalidRequest(ValueError):
    def __init__(self, message: str, status: HTTPStatus = HTTPStatus.BAD_REQUEST) -> None:
        super().__init__(message)
        self.status = status


class GameRequestHandler(BaseHTTPRequestHandler):
    server_version = "DaoOfAI/0.1"

    def do_GET(self) -> None:
        if self.path == "/api/world":
            self._send_json(game_state.snapshot())
            return

        self._serve_static_file()

    def do_POST(self) -> None:
        routes = {"/api/player/move", "/api/player/cultivate", "/api/world/tick"}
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
                world = game_state.move_player(dx, dy)
            elif self.path == "/api/player/cultivate":
                if payload:
                    raise InvalidRequest("Cultivation does not accept request fields.")
                world = game_state.toggle_player_cultivation()
            else:
                if payload:
                    raise InvalidRequest("Tick does not accept request fields.")
                game_state.tick()
                world = game_state.snapshot()
        except InvalidRequest as exc:
            self.close_connection = True
            code = "request_too_large" if exc.status == HTTPStatus.REQUEST_ENTITY_TOO_LARGE else "invalid_request"
            self._send_json({"error": str(exc), "code": code}, status=exc.status)
            return
        self._send_json(world)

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
            payload = json.loads(raw_body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise InvalidRequest("Request body must be valid UTF-8 JSON.") from exc
        if not isinstance(payload, dict):
            raise InvalidRequest("Request JSON must be an object.")
        return payload

    def _send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run_tick_loop(stop_event: threading.Event) -> None:
    while not stop_event.wait(TICK_SECONDS):
        game_state.tick()


def main() -> None:
    stop_event = threading.Event()
    tick_thread = threading.Thread(target=run_tick_loop, args=(stop_event,), daemon=True)
    tick_thread.start()

    httpd = ThreadingHTTPServer((HOST, PORT), GameRequestHandler)
    print(f"Dao of AI local server running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        httpd.server_close()


if __name__ == "__main__":
    main()
