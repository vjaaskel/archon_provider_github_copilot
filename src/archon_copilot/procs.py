# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Find and terminate the descendant processes of the Copilot runtime.

Aborting a turn stops the model, but shells that tools spawned keep running, so
cancellation also terminates every descendant of the runtime process. The
runtime itself is left alone so the session stays usable.
"""

import contextlib
import os
import signal
import subprocess
import sys
from pathlib import Path
from typing import Any

_PROC_DIR = Path("/proc")


def runtime_pid(client: object) -> int | None:
    """Return the Copilot runtime's process id, or None when it has no child process.

    The SDK keeps the spawned runtime in a private attribute; nothing public
    exposes its pid in 1.0.35.
    """
    process: Any = getattr(client, "_cli_process", None)
    pid = getattr(process, "pid", None)
    return pid if isinstance(pid, int) else None


def _parent_map_windows() -> dict[int, int]:
    import ctypes  # noqa: PLC0415
    from ctypes import wintypes  # noqa: PLC0415

    class ProcessEntry(ctypes.Structure):
        _fields_ = (
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        )

    # WinDLL only exists on Windows; resolving it via Any keeps mypy quiet on Linux.
    win_dll: Any = getattr(ctypes, "WinDLL")  # noqa: B009
    kernel32 = win_dll("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    kernel32.Process32FirstW.argtypes = (wintypes.HANDLE, ctypes.POINTER(ProcessEntry))
    kernel32.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(ProcessEntry))
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)

    snapshot_processes = 0x2
    snapshot = kernel32.CreateToolhelp32Snapshot(snapshot_processes, 0)
    parents: dict[int, int] = {}
    entry = ProcessEntry()
    entry.dwSize = ctypes.sizeof(ProcessEntry)
    try:
        more = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            parents[entry.th32ProcessID] = entry.th32ParentProcessID
            more = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return parents


def _parent_map_proc() -> dict[int, int]:
    parents: dict[int, int] = {}
    for entry in _PROC_DIR.iterdir():
        if not entry.name.isdigit():
            continue
        with contextlib.suppress(OSError, ValueError, IndexError):
            # The command name may contain spaces; fields follow its last ")".
            stat = (entry / "stat").read_text(encoding="utf-8", errors="replace")
            parents[int(entry.name)] = int(stat.rsplit(")", 1)[1].split()[1])
    return parents


def _parent_map_ps() -> dict[int, int]:
    output = subprocess.run(
        ["ps", "-A", "-o", "pid=,ppid="],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    ).stdout
    parents: dict[int, int] = {}
    for line in output.splitlines():
        fields = line.split()
        if len(fields) == 2:  # noqa: PLR2004
            parents[int(fields[0])] = int(fields[1])
    return parents


def _parent_map() -> dict[int, int]:
    if sys.platform == "win32":
        return _parent_map_windows()
    if _PROC_DIR.is_dir():
        return _parent_map_proc()
    return _parent_map_ps()


def find_descendants(pid: int) -> list[int]:
    """Return every descendant process id of ``pid`` (not ``pid`` itself)."""
    children: dict[int, list[int]] = {}
    for child, parent in _parent_map().items():
        children.setdefault(parent, []).append(child)
    found: list[int] = []
    pending = [pid]
    while pending:
        for child in children.get(pending.pop(), []):
            if child != pid and child not in found:
                found.append(child)
                pending.append(child)
    return found


def _kill(pid: int) -> None:
    if sys.platform == "win32":
        import ctypes  # noqa: PLC0415
        from ctypes import wintypes  # noqa: PLC0415

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel32.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = kernel32.OpenProcess(0x1, False, pid)  # noqa: FBT003
        if handle:
            try:
                kernel32.TerminateProcess(handle, 1)
            finally:
                kernel32.CloseHandle(handle)
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.kill(pid, signal.SIGKILL)


def terminate_descendants(pid: int) -> int:
    """Kill every descendant of ``pid`` and return how many were found.

    The tree is snapshotted first so that killing a parent cannot hide its
    children by re-parenting them.
    """
    descendants = find_descendants(pid)
    for victim in descendants:
        _kill(victim)
    return len(descendants)
