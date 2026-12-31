"""Win32 Working Set RAM Cleaner ('Trim RAM').

Calls EmptyWorkingSet / SetProcessWorkingSetSizeEx on accessible processes to
release unused physical RAM pages back to Windows WITHOUT closing any apps.
"""

from __future__ import annotations

import ctypes
from dataclasses import dataclass

import psutil

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_SET_QUOTA = 0x0100


@dataclass
class TrimResult:
    trimmed_processes: int
    ram_before_mb: float
    ram_after_mb: float
    freed_mb: float


def trim_ram_working_sets() -> TrimResult:
    """Trim unused working-set RAM across all accessible running processes."""
    vm_before = psutil.virtual_memory()
    before_mb = (vm_before.total - vm_before.available) / (1024.0 * 1024.0)

    kernel32 = ctypes.windll.kernel32
    psapi = ctypes.windll.psapi
    trimmed = 0

    for pid in psutil.pids():
        if pid in (0, 4):
            continue
        handle = kernel32.OpenProcess(
            PROCESS_QUERY_INFORMATION | PROCESS_SET_QUOTA,
            False,
            pid,
        )
        if not handle:
            continue
        try:
            ok = psapi.EmptyWorkingSet(handle)
            if ok:
                trimmed += 1
        except Exception:
            pass
        finally:
            kernel32.CloseHandle(handle)

    vm_after = psutil.virtual_memory()
    after_mb = (vm_after.total - vm_after.available) / (1024.0 * 1024.0)
    freed = max(0.0, before_mb - after_mb)

    return TrimResult(
        trimmed_processes=trimmed,
        ram_before_mb=before_mb,
        ram_after_mb=after_mb,
        freed_mb=freed,
    )
