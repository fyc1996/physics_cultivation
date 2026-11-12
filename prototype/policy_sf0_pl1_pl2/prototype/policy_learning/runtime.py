"""Inference-only native ONNX adapter; no PyTorch runtime dependency."""
import ctypes as ct
import importlib.util
from pathlib import Path
import numpy as np
from policy import ROOT, DIM, library
ART = ROOT / "artifacts"

class NativeScorer:
    def __init__(self, path=ART / 'scorer.onnx'):
        self.dll = library()
        self.dll.pl_model_load.argtypes = [ct.c_wchar_p, ct.c_wchar_p]
        self.dll.pl_model_load.restype = ct.c_void_p
        self.dll.pl_model_destroy.argtypes = [ct.c_void_p]
        ptr = ct.POINTER(ct.c_float)
        self.dll.pl_score.argtypes = [ct.c_void_p, ptr, ct.c_longlong, ct.c_longlong, ptr]
        # Locate the wheel without loading its Python binding/runtime into this process.
        spec = importlib.util.find_spec('onnxruntime')
        if spec is None:
            raise RuntimeError('onnxruntime wheel not installed')
        ort_dll = Path(spec.origin).parent / 'capi/onnxruntime.dll'
        self.handle = self.dll.pl_model_load(str(Path(path).resolve()), str(ort_dll))
        if not self.handle:
            raise RuntimeError('native ONNX Runtime load failed')

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        if self.handle:
            self.dll.pl_model_destroy(self.handle)
            self.handle = None

    def score(self, x):
        x = np.ascontiguousarray(x, dtype=np.float32)
        if x.ndim != 2 or x.shape[1] != DIM:
            raise ValueError('wrong tensor shape')
        out = np.empty(x.shape[0], dtype=np.float32)
        ptr = ct.POINTER(ct.c_float)
        if not self.dll.pl_score(self.handle, x.ctypes.data_as(ptr), *x.shape, out.ctypes.data_as(ptr)):
            raise RuntimeError('native ONNX inference failed')
        return out

