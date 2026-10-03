"""Single-slot storage transactions. Lock order: storage, then world."""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import threading

from backend.save_codec import SaveValidationError

MAX_SAVE_BYTES = 2 * 1024 * 1024


class SaveError(ValueError):
    def __init__(self, code, message, status):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _constant(value):
    raise ValueError("non-finite JSON number")


class SaveManager:
    def __init__(self, game_state, save_dir=None):
        self.game = game_state
        self.save_dir = Path(save_dir) if save_dir is not None else Path(__file__).resolve().parents[1] / "saves"
        self._lock = threading.Lock()

    def _paths(self, slot_id):
        if slot_id != "slot01" or not isinstance(slot_id, str):
            raise SaveError("invalid_request", "仅支持 slot01 存档槽。", 400)
        return self.save_dir / "slot01.json", self.save_dir / "slot01.json.bak"

    def status(self):
        primary, backup = self._paths("slot01")
        with self._lock:
            return {"exists": primary.is_file(), "backup_exists": backup.is_file()}

    def _validate(self, document):
        try:
            self.game.validate_save(document)
        except SaveValidationError as exc:
            code = "save_version_unsupported" if exc.unsupported else "save_invalid"
            raise SaveError(code, str(exc), 409 if exc.unsupported else 422) from exc

    def _read(self, path):
        try:
            with path.open("rb") as stream:
                raw = stream.read(MAX_SAVE_BYTES + 1)
        except FileNotFoundError as exc:
            raise SaveError("save_not_found", "尚无可加载的存档。", 404) from exc
        except OSError as exc:
            raise SaveError("save_io_error", "无法读取存档。", 500) from exc
        try:
            if len(raw) > MAX_SAVE_BYTES:
                raise ValueError("save exceeds size limit")
            document = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_constant)
        except (ValueError, UnicodeError, RecursionError) as exc:
            raise SaveError("save_invalid", "存档 JSON 无效或超过大小限制。", 422) from exc
        self._validate(document)
        return document, raw

    def _temporary(self, content, pending):
        descriptor, filename = tempfile.mkstemp(prefix=".slot01-", suffix=".tmp", dir=self.save_dir)
        path = Path(filename)
        pending.append(path)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        return path

    def save(self, slot_id="slot01"):
        primary, backup = self._paths(slot_id)
        with self._lock:
            old_raw = None
            try:
                _, old_raw = self._read(primary)
            except SaveError as exc:
                if exc.code not in ("save_invalid", "save_not_found"):
                    raise
            # Protect a future backup as well, including a missing/corrupt primary.
            try:
                self._read(backup)
            except SaveError as exc:
                if exc.code not in ("save_invalid", "save_not_found"):
                    raise
            document = self.game.export_save()
            self._validate(document)
            try:
                content = json.dumps(document, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
            except (ValueError, TypeError, OverflowError, RecursionError) as exc:
                raise SaveError("save_invalid", "当前世界无法编码为存档。", 422) from exc
            if len(content) > MAX_SAVE_BYTES:
                raise SaveError("save_invalid", "当前存档超过大小限制。", 422)
            pending = []
            try:
                self.save_dir.mkdir(parents=True, exist_ok=True)
                new_temp = self._temporary(content, pending)
                if old_raw is not None:
                    backup_temp = self._temporary(old_raw, pending)
                    os.replace(backup_temp, backup)
                os.replace(new_temp, primary)
            except OSError as exc:
                raise SaveError("save_io_error", "写入存档失败，原有可用存档已保留。", 500) from exc
            finally:
                for path in pending:
                    try:
                        path.unlink(missing_ok=True)
                    except OSError:
                        pass
            result = self.game.snapshot()
            result["save_result"] = {"slot_id": slot_id, "tick": document["world"]["tick"], "source": "primary"}
            return result

    def load(self, slot_id="slot01"):
        primary, backup = self._paths(slot_id)
        with self._lock:
            source = "primary"
            try:
                document, _ = self._read(primary)
            except SaveError as primary_error:
                if primary_error.code not in ("save_invalid", "save_not_found"):
                    raise
                try:
                    document, _ = self._read(backup)
                    source = "backup"
                except SaveError as backup_error:
                    if backup_error.code in ("save_io_error", "save_version_unsupported"):
                        raise
                    if primary_error.code == "save_invalid" or backup_error.code == "save_invalid":
                        raise SaveError("save_invalid", "主存档和备份均无法恢复。", 422) from backup_error
                    raise primary_error
            result = self.game.import_save(document)
            result["load_result"] = {"slot_id": slot_id, "source": source}
            return result
