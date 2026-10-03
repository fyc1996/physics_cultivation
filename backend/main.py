from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import threading
import time
from typing import Any
from urllib.parse import unquote

from backend.game_state import TICK_SECONDS, game_state


ROOT_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT_DIR / "frontend"
HOST = "127.0.0.1"
PORT = 8765


class GameRequestHandler(BaseHTTPRequestHandler):
    server_version = "DaoOfAI/0.1"

    def do_GET(self) -> None:
        if self.path == "/api/world":
            self._send_json(game_state.snapshot())
            return

        self._serve_static_file()

    def do_POST(self) -> None:
        if self.path == "/api/player/move":
            payload = self._read_json()
            world = game_state.move_player(int(payload.get("dx", 0)), int(payload.get("dy", 0)))
            self._send_json(world)
            return

        if self.path == "/api/player/cultivate":
            world = game_state.toggle_player_cultivation()
            self._send_json(world)
            return

        if self.path == "/api/world/tick":
            game_state.tick()
            self._send_json(game_state.snapshot())
            return

        self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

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
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            return {}
        raw_body = self.rfile.read(content_length)
        try:
            return json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError:
            return {}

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
