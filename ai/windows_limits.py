"""Bound the private committed memory of the single CPU inference process."""

import ctypes
from ctypes import wintypes as wt

DEFAULT_BYTES = 1536 * 1024 * 1024


class Basic(ctypes.Structure):
    _fields_ = [
        ("perProcess", ctypes.c_int64),
        ("perJob", ctypes.c_int64),
        ("flags", wt.DWORD),
        ("minimum", ctypes.c_size_t),
        ("maximum", ctypes.c_size_t),
        ("active", wt.DWORD),
        ("affinity", ctypes.c_size_t),
        ("priority", wt.DWORD),
        ("scheduling", wt.DWORD),
    ]


class Extended(ctypes.Structure):
    _fields_ = [
        ("basic", Basic),
        ("io", ctypes.c_uint64 * 6),
        ("processMemory", ctypes.c_size_t),
        ("jobMemory", ctypes.c_size_t),
        ("peakProcess", ctypes.c_size_t),
        ("peakJob", ctypes.c_size_t),
    ]


def apply(limit=DEFAULT_BYTES):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wt.HANDLE
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    cfg = Extended()
    cfg.basic.flags = 0x100
    cfg.processMemory = limit
    handle = wt.HANDLE(job)
    if not kernel.SetInformationJobObject(
        handle, 9, ctypes.byref(cfg), ctypes.sizeof(cfg)
    ) or not kernel.AssignProcessToJobObject(handle, wt.HANDLE(-1)):
        err = ctypes.get_last_error()
        kernel.CloseHandle(handle)
        raise ctypes.WinError(err)
    # The OS closes this handle on worker exit.
    return job
