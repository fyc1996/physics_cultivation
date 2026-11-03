"""Windows process/system memory and optional GPU performance counters, no packages."""
import ctypes as C
import os
import threading
import time
from ctypes import wintypes as W


class Memory(C.Structure):
    _fields_ = [('cb', W.DWORD), ('PageFaultCount', W.DWORD)] + [(n, C.c_size_t) for n in
               ('PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage',
                'QuotaPeakNonPagedPoolUsage', 'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage', 'PrivateUsage')]


class SystemMemory(C.Structure):
    _fields_ = [('length', W.DWORD), ('load', W.DWORD)] + [(n, C.c_ulonglong) for n in
               ('total_physical', 'available_physical', 'total_pagefile', 'available_pagefile',
                'total_virtual', 'available_virtual', 'available_extended')]


class CounterValue(C.Structure):
    _fields_ = [('status', W.DWORD), ('value', C.c_longlong)]


class CounterItem(C.Structure):
    _fields_ = [('name', W.LPWSTR), ('counter', CounterValue)]


class ProcessEntry(C.Structure):
    _fields_ = [('size', W.DWORD), ('usage', W.DWORD), ('pid', W.DWORD),
                ('heap', C.c_size_t), ('module', W.DWORD), ('threads', W.DWORD),
                ('parent', W.DWORD), ('priority', W.LONG), ('flags', W.DWORD),
                ('executable', W.WCHAR * 260)]


def process_tree(parents, roots):
    """Select descendants, deduplicating nested explicitly supplied roots."""
    children = {}
    for pid, parent in parents:
        children.setdefault(parent, []).append(pid)
    selected = set(roots)
    pending = list(selected)
    while pending:
        for pid in children.get(pending.pop(), ()):
            if pid not in selected:
                selected.add(pid)
                pending.append(pid)
    return selected


class Sampler:
    def __init__(self, model_pid=None):
        self.pids = sorted(set([os.getpid()] + ([model_pid] if model_pid else [])))
        self.samples = []
        self.stop_event = threading.Event()
        self.kernel = C.WinDLL('kernel32', use_last_error=True)
        self.kernel.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
        self.kernel.OpenProcess.restype = W.HANDLE
        self.kernel.CloseHandle.argtypes = [W.HANDLE]
        self.kernel.CreateToolhelp32Snapshot.argtypes = [W.DWORD, W.DWORD]
        self.kernel.CreateToolhelp32Snapshot.restype = W.HANDLE
        for name in ('Process32FirstW', 'Process32NextW'):
            getattr(self.kernel,name).argtypes = [W.HANDLE, C.POINTER(ProcessEntry)]
        self.psapi = C.WinDLL('psapi')
        self.psapi.GetProcessMemoryInfo.argtypes = [W.HANDLE, C.POINTER(Memory), W.DWORD]
        self.pdh = C.WinDLL('pdh')
        self.query, self.counter = W.HANDLE(), W.HANDLE()
        self.gpu_error = None
        self.pdh.PdhOpenQueryW.argtypes = [W.LPCWSTR, C.c_size_t, C.POINTER(W.HANDLE)]
        self.pdh.PdhAddEnglishCounterW.argtypes = [W.HANDLE, W.LPCWSTR, C.c_size_t, C.POINTER(W.HANDLE)]
        self.pdh.PdhCollectQueryData.argtypes = [W.HANDLE]
        self.pdh.PdhGetFormattedCounterArrayW.argtypes = [W.HANDLE, W.DWORD, C.POINTER(W.DWORD), C.POINTER(W.DWORD), C.c_void_p]
        self.pdh.PdhCloseQuery.argtypes = [W.HANDLE]
        status = self.pdh.PdhOpenQueryW(None, 0, C.byref(self.query))
        if status == 0:
            status = self.pdh.PdhAddEnglishCounterW(self.query, r'\GPU Adapter Memory(*)\Dedicated Usage', 0, C.byref(self.counter))
        if status:
            self.gpu_error = f'PDH status {status & 0xffffffff:x}'

    def sample(self):
        row = {'wall_time': time.time(), 'processes': {}}
        snapshot = self.kernel.CreateToolhelp32Snapshot(2, 0)
        parents = []
        if snapshot not in (None, C.c_void_p(-1).value):
            try:
                entry = ProcessEntry(); entry.size = C.sizeof(entry)
                more = self.kernel.Process32FirstW(snapshot, C.byref(entry))
                while more:
                    parents.append((entry.pid,entry.parent))
                    more = self.kernel.Process32NextW(snapshot, C.byref(entry))
            finally:
                self.kernel.CloseHandle(snapshot)
        else:
            row['process_enumeration_error'] = C.get_last_error()
        selected = process_tree(parents,self.pids)
        for pid in selected:
            handle = self.kernel.OpenProcess(0x1000 | 0x10, False, pid)
            if handle:
                mem = Memory()
                mem.cb = C.sizeof(mem)
                if self.psapi.GetProcessMemoryInfo(handle, C.byref(mem), mem.cb):
                    row['processes'][str(pid)] = {'rss_bytes': mem.WorkingSetSize, 'private_bytes': mem.PrivateUsage,
                                                 'rss_highwater_bytes':mem.PeakWorkingSetSize}
                self.kernel.CloseHandle(handle)
        row['unmeasured_pids'] = sorted(selected - {int(pid) for pid in row['processes']})
        mem = SystemMemory()
        mem.length = C.sizeof(mem)
        if self.kernel.GlobalMemoryStatusEx(C.byref(mem)):
            row['machine_used_ram_bytes'] = mem.total_physical - mem.available_physical
            row['machine_total_ram_bytes'] = mem.total_physical
        if not self.gpu_error:
            self.pdh.PdhCollectQueryData(self.query)
            size, count = W.DWORD(), W.DWORD()
            self.pdh.PdhGetFormattedCounterArrayW(self.counter, 0x400, C.byref(size), C.byref(count), None)
            if size.value:
                data = C.create_string_buffer(size.value)
                status = self.pdh.PdhGetFormattedCounterArrayW(self.counter, 0x400, C.byref(size), C.byref(count), data)
                if status == 0:
                    items = C.cast(data, C.POINTER(CounterItem))
                    row['adapter_dedicated_bytes'] = {items[i].name: items[i].counter.value for i in range(count.value) if items[i].counter.status in (0, 1)}
        self.samples.append(row)

    def start(self):
        def work():
            while not self.stop_event.is_set():
                self.sample()
                self.stop_event.wait(1)
        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.thread.join()
        self.sample()
        if self.query:
            self.pdh.PdhCloseQuery(self.query)
        return {'samples': self.samples, 'gpu_counter_error': self.gpu_error,
                'process_scope':'roots_and_descendants',
                'scope': 'explicit runner/model roots and observed descendants RSS; '
                         'machine RAM; whole-adapter GPU dedicated memory including other processes; '
                         '1s polling may miss short-lived child peaks'}
