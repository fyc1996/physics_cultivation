from __future__ import annotations

import json
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"


def load_json(name: str) -> dict[str, Any]:
    file_path = DATA_DIR / name
    return json.loads(file_path.read_text(encoding="utf-8"))


def load_game_data() -> dict[str, dict[str, Any]]:
    return {
        "realms": load_json("realms.json"),
        "spiritual_roots": load_json("spiritual_roots.json"),
    }
