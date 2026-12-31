"""Process inspection, classification, and termination engine."""

from __future__ import annotations

import ctypes
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

import psutil

from core.config import AppConfig
from core.windows_filter import is_self_process, is_windows_process


@dataclass
class ProcessInfo:
    pid: int
    name: str
    status: str
    category: str  # "Windows System", "Protected", "App", "Background"
    cpu_percent: float
    memory_mb: float
    threads: int
    username: str
    exe_path: str
    is_windows: bool
    is_protected: bool
    is_self: bool
    has_window: bool

    @property
    def killable_by_kill_all(self) -> bool:
        return not (self.is_windows or self.is_protected or self.is_self)


def _get_visible_window_pids() -> Set[int]:
    """Return PIDs that currently own at least one visible top-level window."""
    pids: Set[int] = set()
    try:
        user32 = ctypes.windll.user32
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def callback(hwnd, _lparam):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    pid = ctypes.c_ulong()
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    if pid.value:
                        pids.add(pid.value)
            return True

        user32.EnumWindows(WNDENUMPROC(callback), 0)
    except Exception:
        pass
    return pids


class ProcessManager:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._cpu_count = psutil.cpu_count(logical=True) or 1
        self._proc_cache: Dict[int, psutil.Process] = {}

    def list_processes(self) -> List[ProcessInfo]:
        visible_pids = _get_visible_window_pids()
        result: List[ProcessInfo] = []
        active_pids: Set[int] = set()

        for proc in psutil.process_iter(
            ["pid", "name", "status", "memory_info", "num_threads", "username", "exe"]
        ):
            try:
                info = proc.info
                pid = info["pid"]
                active_pids.add(pid)
                name = info.get("name") or f"PID {pid}"
                exe_path = info.get("exe") or ""
                username = info.get("username") or ""
                status = info.get("status") or "running"
                mem_info = info.get("memory_info")
                mem_mb = (mem_info.rss / (1024.0 * 1024.0)) if mem_info else 0.0
                threads = info.get("num_threads") or 0

                # Reuse psutil.Process object so cpu_percent(None) gives accurate delta
                cached = self._proc_cache.get(pid)
                if cached is None:
                    self._proc_cache[pid] = proc
                    cpu_raw = proc.cpu_percent(interval=None)
                else:
                    try:
                        cpu_raw = cached.cpu_percent(interval=None)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        cpu_raw = 0.0
                cpu_pct = min(100.0, cpu_raw / self._cpu_count)

                self_proc = is_self_process(pid, exe_path)
                win_proc = is_windows_process(name, pid=pid, exe_path=exe_path, username=username)
                user_prot = self.config.is_user_protected(name)
                has_win = pid in visible_pids

                if self_proc:
                    category = "TaskIill (Self)"
                elif win_proc:
                    category = "Windows System"
                elif user_prot:
                    category = "Protected"
                elif has_win:
                    category = "App"
                else:
                    category = "Background"

                result.append(
                    ProcessInfo(
                        pid=pid,
                        name=name,
                        status=status.capitalize(),
                        category=category,
                        cpu_percent=cpu_pct,
                        memory_mb=mem_mb,
                        threads=threads,
                        username=username,
                        exe_path=exe_path,
                        is_windows=win_proc,
                        is_protected=user_prot,
                        is_self=self_proc,
                        has_window=has_win,
                    )
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        # Prune dead PIDs from cache
        for dead_pid in list(self._proc_cache.keys()):
            if dead_pid not in active_pids:
                self._proc_cache.pop(dead_pid, None)

        return result

    def kill_process(self, pid: int, include_children: bool = False) -> Tuple[bool, str]:
        if is_self_process(pid):
            return False, "Cannot terminate TaskIill itself."
        try:
            proc = psutil.Process(pid)
            targets = [proc]
            if include_children:
                try:
                    targets.extend(proc.children(recursive=True))
                except Exception:
                    pass

            for p in targets:
                if is_self_process(p.pid):
                    continue
                try:
                    p.terminate()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            gone, alive = psutil.wait_procs(targets, timeout=1.5)
            for p in alive:
                if is_self_process(p.pid):
                    continue
                try:
                    p.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            return True, f"Terminated PID {pid}."
        except psutil.NoSuchProcess:
            return True, f"Process {pid} already exited."
        except psutil.AccessDenied:
            return False, f"Access denied for PID {pid}. Try running as Administrator."
        except Exception as exc:
            return False, str(exc)

    def kill_pids(self, pids: List[int]) -> Tuple[int, int, List[str]]:
        """Terminate a batch of PIDs safely. Returns (killed_count, failed_count, errors)."""
        targets: List[psutil.Process] = []
        errors: List[str] = []
        failed = 0

        for pid in pids:
            if is_self_process(pid):
                continue
            try:
                p = psutil.Process(pid)
                p.terminate()
                targets.append(p)
            except psutil.NoSuchProcess:
                continue
            except psutil.AccessDenied:
                failed += 1
                errors.append(f"Access denied: PID {pid}")
            except Exception as exc:
                failed += 1
                errors.append(f"PID {pid}: {exc}")

        gone, alive = psutil.wait_procs(targets, timeout=1.5)
        killed = len(gone)

        for p in alive:
            try:
                p.kill()
                killed += 1
            except psutil.NoSuchProcess:
                killed += 1
            except psutil.AccessDenied:
                failed += 1
                errors.append(f"Access denied (force kill): PID {p.pid}")
            except Exception as exc:
                failed += 1
                errors.append(f"PID {p.pid}: {exc}")

        return killed, failed, errors
