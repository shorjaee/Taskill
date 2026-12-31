"""Windows Services inspector and controller."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import List, Tuple

import psutil

from core.windows_filter import is_windows_service


@dataclass
class ServiceInfo:
    name: str
    display_name: str
    status: str         # running, stopped, paused, etc.
    start_type: str     # automatic, manual, disabled
    pid: int
    binpath: str
    username: str
    is_windows: bool


class ServiceManager:
    def list_services(self) -> List[ServiceInfo]:
        services: List[ServiceInfo] = []
        for svc in psutil.win_service_iter():
            try:
                d = svc.as_dict()
                name = d.get("name") or ""
                display = d.get("display_name") or name
                status = (d.get("status") or "unknown").capitalize()
                start_type = (d.get("start_type") or "unknown").capitalize()
                pid = d.get("pid") or 0
                binpath = d.get("binpath") or ""
                username = d.get("username") or ""
                win = is_windows_service(name, binpath=binpath, display_name=display)
                services.append(
                    ServiceInfo(
                        name=name,
                        display_name=display,
                        status=status,
                        start_type=start_type,
                        pid=pid,
                        binpath=binpath,
                        username=username,
                        is_windows=win,
                    )
                )
            except Exception:
                continue
        services.sort(key=lambda s: (s.status != "Running", s.is_windows, s.display_name.lower()))
        return services

    @staticmethod
    def _run_sc(args: List[str]) -> Tuple[bool, str]:
        try:
            proc = subprocess.run(
                ["sc.exe"] + args,
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            out = (proc.stdout or proc.stderr or "").strip()
            if proc.returncode == 0:
                return True, out or "Success"
            if "Access is denied" in out or proc.returncode == 5:
                return False, "Access denied. Restart TaskIill as Administrator to modify services."
            return False, out or f"sc.exe failed (exit code {proc.returncode})"
        except Exception as exc:
            return False, str(exc)

    def stop_service(self, name: str) -> Tuple[bool, str]:
        return self._run_sc(["stop", name])

    def start_service(self, name: str) -> Tuple[bool, str]:
        return self._run_sc(["start", name])

    def set_start_type(self, name: str, start_mode: str) -> Tuple[bool, str]:
        """start_mode: 'auto', 'demand' (manual), or 'disabled'."""
        return self._run_sc(["config", name, f"start= {start_mode}"])

    def stop_all_non_windows_running(self) -> Tuple[int, int, List[str]]:
        stopped = 0
        failed = 0
        errors: List[str] = []
        for svc in self.list_services():
            if not svc.is_windows and svc.status.lower() == "running":
                ok, msg = self.stop_service(svc.name)
                if ok:
                    stopped += 1
                else:
                    failed += 1
                    errors.append(f"{svc.name}: {msg}")
        return stopped, failed, errors
