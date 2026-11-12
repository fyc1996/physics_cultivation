"""Stateless native operators. Caller retains the sole authoritative state."""
import ctypes as C
import hashlib
import json
from pathlib import Path
from .g1_rules import digest
from .preparation_rules import PreparationRules

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class NativeGrowth:
    def __init__(self, directory=None):
        directory = Path(directory or ROOT/'prototype/shared_world/build_g1math')
        self.manifest = json.loads((directory/'manifest.json').read_text(encoding='utf-8-sig'))
        if self.manifest['schema'] != 'growth-math-deployment/0.1' or sha(directory/'growth_math.dll') != self.manifest['dll_sha256']:
            raise ValueError('native math deployment binding')
        if any(sha(ROOT/p) != value for p, value in self.manifest['sources'].items()):
            raise ValueError('native math source binding')
        self.dll = C.CDLL(str(directory/'growth_math.dll'))
        self.dll.gm_error.restype = C.c_char_p
        self.dll.gm_content_binding.restype = C.c_char_p
        if self.dll.gm_content_binding().decode() != digest(PreparationRules().bindings):
            raise ValueError('native math adopted content binding')
        I, P = C.c_longlong, C.POINTER(C.c_longlong)
        self.dll.gm_growth.argtypes = [C.c_char_p, C.c_char_p, C.POINTER(C.c_int), I, I, I, I, P]
        self.dll.gm_training.argtypes = [I, I, I, P]
        self.dll.gm_breath.argtypes = [I, I, I, I, I, P]
        self.binding = digest(self.manifest)

    def _call(self, name, args, size):
        out = (C.c_longlong*size)()
        if not getattr(self.dll, name)(*args, out):
            raise ValueError(self.dll.gm_error().decode('utf-8'))
        return tuple(out)

    @staticmethod
    def _integers(values):
        if any(type(x) is not int or not -2**63 <= x < 2**63 for x in values):
            raise ValueError('native integer ABI bounds')

    def growth(self, stage, method, roots, state, seconds):
        self._integers([*roots, *state, seconds])
        if len(roots) != 5 or any(not 0 <= x <= 100 for x in roots) or len(state) != 3:
            raise ValueError('growth input shape')
        return self._call('gm_growth', (stage.encode(), method.encode(), (C.c_int*5)(*roots), *state, seconds), 4)

    def training(self, score, work, seconds):
        self._integers([score, work, seconds])
        return self._call('gm_training', (score, work, seconds), 2)

    def breath(self, mana, capacity, score, remainder, seconds):
        self._integers([mana, capacity, score, remainder, seconds])
        return self._call('gm_breath', (mana, capacity, score, remainder, seconds), 2)
