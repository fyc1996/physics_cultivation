"""Bounded, per-backend memoization of the audited native training operator.

``gm_training`` in cpp/growth_math.cpp reads only (score, work, seconds)
and writes two integers. NativeGrowth checks its deployed DLL/source binding.
Only that exact Python adapter is eligible: unknown adapters, overrides and
all other methods pass through. No world state, observation or K is cached.
Wrap a world's native AFTER construction: world.native = CachedNative(world.native).
"""

from collections import OrderedDict
import ctypes

from .native_growth import NativeGrowth


_TRAINING = NativeGrowth.training
_CALL = NativeGrowth._call
_INTEGERS = NativeGrowth._integers
_TRAINING_ABI = [ctypes.c_longlong] * 3 + [ctypes.POINTER(ctypes.c_longlong)]


class CachedNative:
    """An LRU owned by one proxy; hits/misses count training calls only.

    Only exact positional integer triples are cached. Keywords and invalid
    argument types keep the native adapter's own call/validation behavior.
    Entries retain the DLL object as well as its binding, so backend replacement
    cannot reuse an old result (including through recycled object identities).
    Replacing the DLL/operator or its ABI switches to pass-through; construct a
    fresh proxy for a newly validated NativeGrowth backend.
    The native result is an immutable tuple of ints; mutable/unknown results
    never enter the cache. Exceptions are never cached. maxsize=0 disables it.
    """

    def __init__(self, native, *, maxsize=4096):
        if type(maxsize) is not int or maxsize < 0:
            raise ValueError('native cache maxsize must be a nonnegative integer')
        self._native = native
        self._dll = native.dll if type(native) is NativeGrowth else None
        self._operator = self._dll.gm_training if type(self._dll) is ctypes.CDLL else None
        self._maxsize = maxsize
        self._cache = OrderedDict()
        self.hits = 0
        self.misses = 0

    @property
    def cache_size(self):
        return len(self._cache)

    def training(self, *args, **kwargs):
        native = self._native
        training = native.training
        eligible = (
            self._maxsize > 0
            and type(native) is NativeGrowth
            and getattr(training, '__func__', None) is _TRAINING
            and getattr(native._call, '__func__', None) is _CALL
            and native._integers is _INTEGERS
            and native.dll is self._dll
            and isinstance(self._operator, ctypes._CFuncPtr)
            and native.dll.gm_training is self._operator
            and self._operator.argtypes == _TRAINING_ABI
            and self._operator.restype is ctypes.c_int
            and getattr(self._operator, 'errcheck', None) is None
            and not kwargs and len(args) == 3
            and all(type(value) is int for value in args)
        )
        key = None
        if eligible:
            key = (native.dll, native.binding, args)
            if key in self._cache:
                self.hits += 1
                self._cache.move_to_end(key)
                return self._cache[key]
        self.misses += 1
        result = training(*args, **kwargs)
        if eligible and type(result) is tuple and len(result) == 2 and all(type(v) is int for v in result):
            self._cache[key] = result
            if len(self._cache) > self._maxsize:
                self._cache.popitem(last=False)
        return result

    def __getattr__(self, name):
        return getattr(self._native, name)
