#!/usr/bin/env python3
"""Run one analysis script under a memory guard.

    python3 -I <skill>/scripts/run_limited.py <script.py> [script args...]

Run from the run's folder. It starts the script as `<runtime python> -I <script> <args...>`, with
the Python of the skill's own environment, which scripts/runtime.py prepares, and checks, every
POLL_SECONDS, two rules:

  (a) the machine's free memory is below MIN_FREE_PERCENT of physical RAM;
  (b) the script and every process it started together use more than
      MAX_RAM_FRACTION of physical RAM.

When either rule trips, it writes memory_guard_<script>_<UTC>.json in the current folder, prints
one line beginning "MEMORY GUARD: stopped" on stderr, stops the script and all its processes, and
exits EXIT_MEMORY_GUARD. Where it cannot read memory, or cannot hold the script's processes, it
does not run the script: it prints a line beginning "MEMORY GUARD: cannot" and exits
EXIT_MEMORY_GUARD. Where the skill's environment cannot be prepared, it does not run the script: it
prints a line beginning "MEMORY GUARD: cannot prepare the Python environment:" followed by the
runtime's error report, and exits EXIT_MEMORY_GUARD. Otherwise it exits with the script's own exit
code.

macOS, Linux and Windows. On macOS and Linux the script leads a new process group; on Windows the
launcher and the script share a Job Object that ends everything in it if the launcher dies.
Standard library only.
"""

import contextlib
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runtime  # noqa: E402

MIN_FREE_PERCENT = 10
MAX_RAM_FRACTION = 0.5
POLL_SECONDS = 1
TERM_GRACE_SECONDS = 5
EXIT_MEMORY_GUARD = 3

GB = 2 ** 30


class Unsupported(Exception):
    pass


# ------------------------------------------------------------------ parsers


def parse_sysctl(text):
    """The integer value `sysctl -n <name>` prints."""
    return int(text.strip())


def parse_meminfo(text):
    """(total bytes, free percent) from the text of /proc/meminfo."""
    kb = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] in ("MemTotal:", "MemAvailable:"):
            kb[parts[0][:-1]] = int(parts[1])
    total, available = kb["MemTotal"], kb["MemAvailable"]
    return total * 1024, 100.0 * available / total


def parse_memory_status(status):
    """(total bytes, free percent) from a GlobalMemoryStatusEx structure."""
    return int(status.ullTotalPhys), 100.0 - int(status.dwMemoryLoad)


# ------------------------------------------------------------------ Windows

if os.name == "nt":
    import ctypes
    import ctypes.wintypes

    wintypes = ctypes.wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class _MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    class _BASIC_LIMIT(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class _IO_COUNTERS(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in ("ReadOperationCount", "WriteOperationCount",
                    "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class _EXTENDED_LIMIT(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", _BASIC_LIMIT), ("IoInfo", _IO_COUNTERS),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    _MAX_PIDS = 4096

    class _PID_LIST(ctypes.Structure):
        _fields_ = [("NumberOfAssignedProcesses", wintypes.DWORD), ("NumberOfProcessIdsInList", wintypes.DWORD),
                    ("ProcessIdList", ctypes.c_size_t * _MAX_PIDS)]

    class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                           "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                           "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]

    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _k32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                               ctypes.c_void_p]
    _k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _k32.GetCurrentProcess.restype = wintypes.HANDLE
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    _k32.GlobalMemoryStatusEx.argtypes = [ctypes.c_void_p]

    def _memory_status():
        s = _MEMORYSTATUSEX()
        s.dwLength = ctypes.sizeof(s)
        if not _k32.GlobalMemoryStatusEx(ctypes.byref(s)):
            raise OSError(ctypes.get_last_error(), "GlobalMemoryStatusEx failed")
        return s


# ------------------------------------------------------------------ readers


def _sysctl(name):
    return parse_sysctl(subprocess.run(["sysctl", "-n", name], capture_output=True, text=True, check=True).stdout)


def _platform():
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        return "linux"
    if os.name == "nt":
        return "windows"
    raise Unsupported(sys.platform)


def ram_bytes():
    p = _platform()
    if p == "macos":
        return _sysctl("hw.memsize")
    if p == "linux":
        with open("/proc/meminfo", encoding="ascii") as f:
            return parse_meminfo(f.read())[0]
    return parse_memory_status(_memory_status())[0]


def free_percent():
    p = _platform()
    if p == "macos":
        return float(_sysctl("kern.memorystatus_level"))
    if p == "linux":
        with open("/proc/meminfo", encoding="ascii") as f:
            return parse_meminfo(f.read())[1]
    return parse_memory_status(_memory_status())[1]


def script_limit_bytes():
    return int(MAX_RAM_FRACTION * ram_bytes())


def script_size_bytes(holder):
    return holder.size_bytes()


def runtime_python():
    """The Python of the skill's own environment, prepared first where it is missing or stale."""
    return str(runtime.ensure())


# ------------------------------------------------------- what holds the script


class GroupHolder:
    """macOS and Linux: the script leads a new process group; the group is measured and stopped."""

    def __init__(self):
        self.pgid = os.getpgrp()
        self.size_bytes()  # ps must work before the script starts, or the guard refuses

    def start(self, cmd):
        self.proc = subprocess.Popen(cmd, preexec_fn=os.setpgrp)
        self.pgid = self.proc.pid

    def poll(self):
        return self.proc.poll()

    def size_bytes(self):
        out = subprocess.run(["ps", "-A", "-o", "pgid=,rss="], capture_output=True, text=True, check=True).stdout
        kb = 0
        for line in out.splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[0].isdigit() and int(parts[0]) == self.pgid and parts[1].isdigit():
                kb += int(parts[1])
        return kb * 1024

    def _gone(self):
        self.proc.poll()  # reap the leader, so a zombie does not count as alive
        try:
            os.killpg(self.pgid, 0)
            return False
        except ProcessLookupError:
            return True
        except PermissionError:
            return False

    def send(self, sig):
        with contextlib.suppress(ProcessLookupError):  # the group has already ended
            os.killpg(self.pgid, sig)

    def stop(self, code, first=signal.SIGTERM):
        self.send(first)
        deadline = time.time() + TERM_GRACE_SECONDS
        while time.time() < deadline and not self._gone():
            time.sleep(0.1)
        if not self._gone():
            self.send(signal.SIGKILL)
            deadline = time.time() + TERM_GRACE_SECONDS
            while time.time() < deadline and not self._gone():
                time.sleep(0.1)
        return code

    def finish(self):
        """After the script exits: stop anything it left behind in its group."""
        if not self._gone():
            self.send(signal.SIGKILL)


class JobHolder:
    """Windows: the launcher joins a Job Object first, so the script and its workers start in it."""

    def __init__(self):
        job = _k32.CreateJobObjectW(None, None)
        if not job:
            raise OSError(ctypes.get_last_error(), "CreateJobObject failed")
        info = _EXTENDED_LIMIT()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not _k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            raise OSError(ctypes.get_last_error(), "SetInformationJobObject failed")
        if not _k32.AssignProcessToJobObject(job, _k32.GetCurrentProcess()):
            raise OSError(ctypes.get_last_error(), "AssignProcessToJobObject failed")
        self.job = job

    def start(self, cmd):
        self.proc = subprocess.Popen(cmd)

    def poll(self):
        return self.proc.poll()

    def pids(self):
        lst = _PID_LIST()
        if not _k32.QueryInformationJobObject(self.job, 3, ctypes.byref(lst), ctypes.sizeof(lst), None):
            raise OSError(ctypes.get_last_error(), "QueryInformationJobObject failed")
        return [int(lst.ProcessIdList[i]) for i in range(lst.NumberOfProcessIdsInList)]

    def size_bytes(self):
        total, me = 0, os.getpid()
        for pid in self.pids():
            if pid == me:
                continue
            h = _k32.OpenProcess(0x1000 | 0x0010, False, pid)  # QUERY_LIMITED_INFORMATION | VM_READ
            if not h:
                continue
            try:
                c = _PROCESS_MEMORY_COUNTERS()
                c.cb = ctypes.sizeof(c)
                if _k32.K32GetProcessMemoryInfo(h, ctypes.byref(c), c.cb):
                    total += c.WorkingSetSize
            finally:
                _k32.CloseHandle(h)
        return total

    def stop(self, code, first=None):
        sys.stderr.flush()
        _k32.TerminateJobObject(self.job, code)  # ends the launcher too
        return code

    def finish(self):
        pass  # kill-on-close ends anything left behind when the launcher exits


def process_holder():
    p = _platform()
    return JobHolder() if p == "windows" else GroupHolder()


# ------------------------------------------------------------------ the guard


def _now():
    return datetime.now(timezone.utc)


def _gb(n):
    return n / GB


def _share():
    return "half" if MAX_RAM_FRACTION == 0.5 else f"{MAX_RAM_FRACTION:.0%}"


def _say(line):
    print(line, file=sys.stderr, flush=True)


def _record(script, args, condition, free, size, limit, ram, started):
    stopped = _now()
    name = os.path.splitext(os.path.basename(script))[0]
    path = f"memory_guard_{name}_{stopped.strftime('%Y%m%dT%H%M%SZ')}.json"
    rec = {
        "script": script, "args": args, "condition": condition,
        "free_percent": round(free, 1), "script_gb": round(_gb(size), 2),
        "limit_gb": round(_gb(limit), 2), "ram_gb": round(_gb(ram), 2),
        "platform": sys.platform,
        "started": started.strftime("%Y-%m-%dT%H:%M:%SZ"), "stopped": stopped.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=2)
        f.write("\n")
    return path


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help"):
        _say(__doc__.strip())
        return 2
    script, args = argv[0], list(argv[1:])
    shown = os.path.basename(script)

    try:
        python = runtime_python()
    except runtime.RuntimeUnavailable as e:
        _say(f"MEMORY GUARD: cannot prepare the Python environment: {json.dumps(e.report)}")
        return EXIT_MEMORY_GUARD
    try:
        ram, free, limit = ram_bytes(), free_percent(), script_limit_bytes()
    except Exception:
        _say("MEMORY GUARD: cannot read free memory on this platform; not running unguarded")
        return EXIT_MEMORY_GUARD
    try:
        holder = process_holder()
    except Exception:
        _say("MEMORY GUARD: cannot hold the script's processes on this platform; not running unguarded")
        return EXIT_MEMORY_GUARD

    _say(f"MEMORY GUARD: watching {shown}: stops it below {MIN_FREE_PERCENT}% free memory or above "
         f"{_gb(limit):.1f} GB ({_share()} of {_gb(ram):.1f} GB RAM)")
    started = _now()
    holder.start([python, "-I", script, *args])

    def interrupted(signum, frame):
        sys.exit(holder.stop(128 + signum, first=signum))

    if os.name != "nt":
        signal.signal(signal.SIGINT, interrupted)
        signal.signal(signal.SIGTERM, interrupted)

    try:
        while True:
            rc = holder.poll()
            if rc is not None:
                holder.finish()
                return rc
            free = free_percent()
            size = script_size_bytes(holder)
            if free < MIN_FREE_PERCENT:
                _record(script, args, "machine_free_memory", free, size, limit, ram, started)
                _say(f"MEMORY GUARD: stopped {shown}: machine free memory {free:.0f}% (below "
                     f"{MIN_FREE_PERCENT}%); the script and its workers were using {_gb(size):.2f} GB")
                return holder.stop(EXIT_MEMORY_GUARD)
            if size > limit:
                _record(script, args, "script_size", free, size, limit, ram, started)
                _say(f"MEMORY GUARD: stopped {shown}: the script and its workers reached {_gb(size):.2f} GB "
                     f"(limit {_gb(limit):.1f} GB, {_share()} of {_gb(ram):.1f} GB RAM)")
                return holder.stop(EXIT_MEMORY_GUARD)
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        return holder.stop(130, first=signal.SIGINT)
    except SystemExit:
        raise
    except Exception as e:
        _say(f"MEMORY GUARD: stopped {shown}: the guard could not read memory ({e}); stopped it rather than "
             f"run it unguarded")
        return holder.stop(EXIT_MEMORY_GUARD)


if __name__ == "__main__":
    sys.exit(main())
