"""Isolated browser QA server; saves and accelerated test ticks never touch real play."""
from pathlib import Path
import argparse
import json
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.game_state import GameState
from backend.main import create_server, run_tick_loop


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save-dir", type=Path, required=True)
    args = parser.parse_args()
    game = GameState(seed=42)
    server = create_server(game, save_dir=args.save_dir, port=0, debug_tick=True)
    stop = threading.Event()
    timer = threading.Thread(target=run_tick_loop, args=(stop, game), daemon=True)
    timer.start()
    print(json.dumps({"url": f"http://127.0.0.1:{server.server_port}"}), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        timer.join(timeout=2)
        server.server_close()


if __name__ == "__main__":
    main()
