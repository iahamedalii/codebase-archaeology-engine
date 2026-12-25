"""The parser process (ADR-0018). Started by ``parser_process``; never imported by the app.

It reads ``{"language", "size"}`` followed by that many bytes on stdin, and writes one JSON line per
file. It runs under a hard memory limit, holds no credential, and opens no file or connection. If
the grammar runs out of memory the process dies, and the worker records that for the one file.

    python -I parser_child.py <directory that holds the app package> <memory budget in MB>
"""

import json
import os
import sys
import types
from pathlib import Path


def _current_address_space() -> int:
    if sys.platform != "linux":
        raise OSError("only Linux reports this")
    with open("/proc/self/statm", encoding="ascii") as handle:
        return int(handle.read().split()[0]) * os.sysconf("SC_PAGE_SIZE")


def _limit_windows(budget: int) -> bool:
    """A Job Object that caps this process's committed memory at what it has now plus ``budget``."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    class BasicLimits(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in ("a", "b", "c", "d", "e", "f")]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimits),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    class MemoryCounters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (name, ctypes.c_size_t)
            for name in (
                "PeakWorkingSetSize",
                "WorkingSetSize",
                "QuotaPeakPagedPoolUsage",
                "QuotaPagedPoolUsage",
                "QuotaPeakNonPagedPoolUsage",
                "QuotaNonPagedPoolUsage",
                "PagefileUsage",
                "PeakPagefileUsage",
            )
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel32.K32GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    # A crash must end the process quietly, not wait on an error dialog.
    kernel32.SetErrorMode(0x0001 | 0x0002)

    process = kernel32.GetCurrentProcess()
    counters = MemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    if not kernel32.K32GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb):
        return False
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        return False
    limits = ExtendedLimits()
    limits.BasicLimitInformation.LimitFlags = 0x00000100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
    limits.ProcessMemoryLimit = counters.PagefileUsage + budget
    extended_limit_information = 9
    if not kernel32.SetInformationJobObject(
        job, extended_limit_information, ctypes.byref(limits), ctypes.sizeof(limits)
    ):
        return False
    return bool(kernel32.AssignProcessToJobObject(job, process))


def _limit_memory(budget: int) -> bool:
    """True when the operating system now enforces the budget."""
    try:
        if sys.platform == "linux":
            import resource

            ceiling = _current_address_space() + budget
            hard = resource.getrlimit(resource.RLIMIT_AS)[1]
            if hard != resource.RLIM_INFINITY:
                ceiling = min(ceiling, hard)
            resource.setrlimit(resource.RLIMIT_AS, (ceiling, hard))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))  # never dump source to disk
            return True
        return _limit_windows(budget)
    except (OSError, ValueError, AttributeError):
        return False


def main() -> None:
    root, budget_mb = Path(sys.argv[1]), int(sys.argv[2])
    # A bare package, so loading the engine does not load the web application into this process.
    package = types.ModuleType("app")
    package.__path__ = [str(root / "app")]
    sys.modules["app"] = package

    from app.analysis import engine, ir

    engine.load_all()
    limited = _limit_memory(budget_mb * 1024 * 1024)
    incoming, outgoing = sys.stdin.buffer, sys.stdout.buffer

    def send(message: object) -> None:
        outgoing.write(json.dumps(message, separators=(",", ":")).encode("ascii") + b"\n")
        outgoing.flush()

    send({"ready": True, "memory_limited": limited})
    while True:
        header = incoming.readline()
        if not header:
            return
        request = json.loads(header)
        source = incoming.read(request["size"])
        if len(source) != request["size"]:
            return
        try:
            send({"result": ir.to_wire(engine.parse(request["language"], source))})
        except MemoryError:
            os._exit(137)  # the state after this is not worth trusting
        except Exception:
            send({"error": ir.NOTE_EXTRACTOR})


if __name__ == "__main__":
    main()
