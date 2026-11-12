"""C++ authority bridge. state() is W debug data, never a policy input."""
import ctypes as C
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class NativeWorld:
    def __init__(self, count=500, seed=1, scarcity=1, dll_path=None):
        self.dll = C.CDLL(str(dll_path or ROOT / 'build/shared_world.dll'))
        for name in ('sw_error',):
            getattr(self.dll, name).restype = C.c_char_p
        self.dll.sw_create.argtypes = [C.c_int] * 3
        self.dll.sw_create.restype = C.c_void_p
        self.dll.sw_destroy.argtypes = [C.c_void_p]
        for name in ('sw_state', 'sw_dump'):
            getattr(self.dll, name).argtypes = [C.c_void_p]
            getattr(self.dll, name).restype = C.c_char_p
        if hasattr(self.dll, 'sw_diagnostics'):
            self.dll.sw_diagnostics.argtypes = [C.c_void_p]
            self.dll.sw_diagnostics.restype = C.c_char_p
        for name in ('sw_seal_history','sw_history_counts'):
            if hasattr(self.dll,name):
                getattr(self.dll,name).argtypes=[C.c_void_p]
                getattr(self.dll,name).restype=C.c_char_p
        self.dll.sw_command.argtypes = [C.c_void_p, C.c_char_p, C.c_int, C.c_char_p,
                                        C.c_int, C.c_int, C.c_longlong, C.c_longlong]
        self.dll.sw_command.restype = C.c_char_p
        self.dll.sw_advance.argtypes = [C.c_void_p, C.c_longlong]
        self.dll.sw_restore.argtypes = [C.c_void_p, C.c_char_p]
        self.handle = self.dll.sw_create(count, seed, scarcity)
        self._check(self.handle)

    def _check(self, result):
        if not result:
            raise ValueError(self.dll.sw_error().decode('utf-8'))
        return result

    def state(self):
        return json.loads(self._check(self.dll.sw_state(self.handle)))

    def command(self, cid, actor, verb, target=-1, item=0, quantity=0, price=0):
        return json.loads(self._check(self.dll.sw_command(self.handle, cid.encode(), actor,
                          verb.encode(), target, item, quantity, price)))

    def diagnostics(self):
        if not hasattr(self.dll, 'sw_diagnostics'):
            return None  # Original frozen executors do not expose this measurement.
        return json.loads(self._check(self.dll.sw_diagnostics(self.handle)))

    def seal_history(self):
        return json.loads(self._check(self.dll.sw_seal_history(self.handle)))

    def history_counts(self):
        return json.loads(self._check(self.dll.sw_history_counts(self.handle)))

    def advance(self, seconds):
        self._check(self.dll.sw_advance(self.handle, seconds))

    def dump(self):
        return self._check(self.dll.sw_dump(self.handle)).decode('utf-8')

    def restore(self, text):
        self._check(self.dll.sw_restore(self.handle, text.encode('utf-8')))

    def close(self):
        if self.handle:
            self.dll.sw_destroy(self.handle)
            self.handle = None
