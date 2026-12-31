"""Sysinternals Autoruns-style startup scanner & manager.

Scans:
- Registry Run & RunOnce (HKCU, HKLM, WOW6432Node)
- User & All-Users Startup folders
- Windows Scheduled Tasks (Logon / Boot triggers)

Supports safe Enable / Disable (reversible!) and Delete.
"""

from __future__ import annotations

import json
import os
import subprocess
import winreg
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from core.windows_filter import is_microsoft_autorun


@dataclass
class AutorunEntry:
    entry_id: str
    name: str
    category: str       # "Registry (HKCU)", "Registry (HKLM)", "Startup Folder", "Scheduled Task"
    location: str       # Full registry key, folder path, or task path
    command: str        # Executable / command line
    enabled: bool
    is_microsoft: bool
    # Internal metadata for toggle/delete
    hive: Optional[int] = None
    subkey: str = ""
    disabled_subkey: str = ""
    file_path: str = ""
    task_name: str = ""


REGISTRY_LOCATIONS = [
    ("Registry (HKCU Run)", winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", r"Software\Microsoft\Windows\CurrentVersion\Run_TaskillDisabled"),
    ("Registry (HKCU RunOnce)", winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", r"Software\Microsoft\Windows\CurrentVersion\RunOnce_TaskillDisabled"),
    ("Registry (HKLM Run)", winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", r"Software\Microsoft\Windows\CurrentVersion\Run_TaskillDisabled"),
    ("Registry (HKLM RunOnce)", winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", r"Software\Microsoft\Windows\CurrentVersion\RunOnce_TaskillDisabled"),
    ("Registry (HKLM WOW64 Run)", winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run_TaskillDisabled"),
]


def _hive_prefix(hive: int) -> str:
    return "HKCU" if hive == winreg.HKEY_CURRENT_USER else "HKLM"


class AutorunsManager:
    def list_entries(self, include_scheduled_tasks: bool = True) -> List[AutorunEntry]:
        entries: List[AutorunEntry] = []
        entries.extend(self._scan_registry())
        entries.extend(self._scan_startup_folders())
        if include_scheduled_tasks:
            entries.extend(self._scan_scheduled_tasks())
        entries.sort(key=lambda e: (e.is_microsoft, not e.enabled, e.category, e.name.lower()))
        return entries

    def _scan_registry(self) -> List[AutorunEntry]:
        found: List[AutorunEntry] = []
        for category, hive, subkey, disabled_subkey in REGISTRY_LOCATIONS:
            # Active entries
            found.extend(self._read_reg_key(category, hive, subkey, disabled_subkey, enabled=True))
            # Entries previously disabled by Taskill
            found.extend(self._read_reg_key(category, hive, disabled_subkey, subkey, enabled=False))
        return found

    def _read_reg_key(
        self,
        category: str,
        hive: int,
        read_subkey: str,
        other_subkey: str,
        enabled: bool,
    ) -> List[AutorunEntry]:
        items: List[AutorunEntry] = []
        try:
            with winreg.OpenKey(hive, read_subkey, 0, winreg.KEY_READ) as key:
                idx = 0
                while True:
                    try:
                        val_name, val_data, _val_type = winreg.EnumValue(key, idx)
                        idx += 1
                        cmd = str(val_data)
                        loc = f"{_hive_prefix(hive)}\\{read_subkey}"
                        items.append(
                            AutorunEntry(
                                entry_id=f"reg:{_hive_prefix(hive)}:{read_subkey}:{val_name}",
                                name=val_name,
                                category=category,
                                location=loc,
                                command=cmd,
                                enabled=enabled,
                                is_microsoft=is_microsoft_autorun(val_name, cmd, loc),
                                hive=hive,
                                subkey=read_subkey if enabled else other_subkey,
                                disabled_subkey=other_subkey if enabled else read_subkey,
                            )
                        )
                    except OSError:
                        break
        except OSError:
            pass
        return items

    def _scan_startup_folders(self) -> List[AutorunEntry]:
        items: List[AutorunEntry] = []
        folders = []
        appdata = os.environ.get("APPDATA")
        if appdata:
            folders.append(("Startup Folder (User)", Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"))
        programdata = os.environ.get("PROGRAMDATA")
        if programdata:
            folders.append(("Startup Folder (All Users)", Path(programdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"))

        for cat, folder in folders:
            if not folder.exists():
                continue
            try:
                for p in folder.iterdir():
                    if not p.is_file() or p.name.lower() == "desktop.ini":
                        continue
                    is_disabled = p.name.lower().endswith(".taskill_disabled")
                    display_name = p.name[:-len(".taskill_disabled")] if is_disabled else p.name
                    items.append(
                        AutorunEntry(
                            entry_id=f"file:{str(p)}",
                            name=display_name,
                            category=cat,
                            location=str(folder),
                            command=str(p),
                            enabled=not is_disabled,
                            is_microsoft=is_microsoft_autorun(display_name, str(p), str(folder)),
                            file_path=str(p),
                        )
                    )
            except OSError:
                continue
        return items

    def _scan_scheduled_tasks(self) -> List[AutorunEntry]:
        items: List[AutorunEntry] = []
        ps_cmd = (
            "Get-ScheduledTask | Where-Object { $_.State -ne 'Unknown' } | "
            "ForEach-Object { "
            "$act = ($_.Actions | Select-Object -First 1); "
            "[PSCustomObject]@{ "
            "Name = $_.TaskName; "
            "Path = $_.TaskPath; "
            "State = $_.State.ToString(); "
            "Exec = if ($act.Execute) { ($act.Execute + ' ' + $act.Arguments).Trim() } else { '' } "
            "} } | ConvertTo-Json -Compress"
        )
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                timeout=12,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            raw = (proc.stdout or "").strip()
            if not raw:
                return items
            data = json.loads(raw)
            if isinstance(data, dict):
                data = [data]
            for row in data:
                tname = row.get("Name") or ""
                tpath = row.get("Path") or "\\"
                state = (row.get("State") or "").lower()
                exec_cmd = row.get("Exec") or ""
                if not exec_cmd:
                    continue
                full_task = f"{tpath}{tname}"
                is_ms = is_microsoft_autorun(tname, exec_cmd, tpath)
                items.append(
                    AutorunEntry(
                        entry_id=f"task:{full_task}",
                        name=tname,
                        category="Scheduled Task",
                        location=tpath,
                        command=exec_cmd,
                        enabled=(state != "disabled"),
                        is_microsoft=is_ms,
                        task_name=full_task,
                    )
                )
        except Exception:
            pass
        return items

    def set_enabled(self, entry: AutorunEntry, enable: bool) -> Tuple[bool, str]:
        if entry.enabled == enable:
            return True, "No change needed."

        # 1. Registry entry: move between active key and *_TaskillDisabled key
        if entry.hive is not None:
            src_key = entry.disabled_subkey if enable else entry.subkey
            dst_key = entry.subkey if enable else entry.disabled_subkey
            try:
                with winreg.OpenKey(entry.hive, src_key, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as sk:
                    val_data, val_type = winreg.QueryValueEx(sk, entry.name)
                    with winreg.CreateKeyEx(entry.hive, dst_key, 0, winreg.KEY_SET_VALUE) as dk:
                        winreg.SetValueEx(dk, entry.name, 0, val_type, val_data)
                    winreg.DeleteValue(sk, entry.name)
                return True, f"{'Enabled' if enable else 'Disabled'} {entry.name}."
            except PermissionError:
                return False, "Access denied. Restart TaskIill as Administrator to modify HKLM entries."
            except OSError as exc:
                return False, str(exc)

        # 2. Startup folder file: rename with/without .taskill_disabled
        if entry.file_path:
            p = Path(entry.file_path)
            try:
                if enable and p.name.endswith(".taskill_disabled"):
                    target = p.with_name(p.name[:-len(".taskill_disabled")])
                    p.rename(target)
                elif not enable and not p.name.endswith(".taskill_disabled"):
                    target = p.with_name(p.name + ".taskill_disabled")
                    p.rename(target)
                return True, f"{'Enabled' if enable else 'Disabled'} {entry.name}."
            except PermissionError:
                return False, "Access denied. Restart TaskIill as Administrator."
            except OSError as exc:
                return False, str(exc)

        # 3. Scheduled Task
        if entry.task_name:
            flag = "/ENABLE" if enable else "/DISABLE"
            try:
                proc = subprocess.run(
                    ["schtasks.exe", "/Change", "/TN", entry.task_name, flag],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                if proc.returncode == 0:
                    return True, f"{'Enabled' if enable else 'Disabled'} scheduled task {entry.name}."
                out = (proc.stderr or proc.stdout or "").strip()
                if "Access is denied" in out:
                    return False, "Access denied. Restart TaskIill as Administrator."
                return False, out or "Failed to update scheduled task."
            except Exception as exc:
                return False, str(exc)

        return False, "Unsupported autorun entry type."

    def delete_entry(self, entry: AutorunEntry) -> Tuple[bool, str]:
        if entry.hive is not None:
            active_key = entry.subkey if entry.enabled else entry.disabled_subkey
            try:
                with winreg.OpenKey(entry.hive, active_key, 0, winreg.KEY_SET_VALUE) as k:
                    winreg.DeleteValue(k, entry.name)
                return True, f"Deleted {entry.name}."
            except PermissionError:
                return False, "Access denied. Restart TaskIill as Administrator."
            except OSError as exc:
                return False, str(exc)

        if entry.file_path:
            try:
                Path(entry.file_path).unlink(missing_ok=True)
                return True, f"Deleted {entry.name}."
            except PermissionError:
                return False, "Access denied. Restart TaskIill as Administrator."
            except OSError as exc:
                return False, str(exc)

        if entry.task_name:
            try:
                proc = subprocess.run(
                    ["schtasks.exe", "/Delete", "/TN", entry.task_name, "/F"],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                if proc.returncode == 0:
                    return True, f"Deleted scheduled task {entry.name}."
                return False, (proc.stderr or proc.stdout or "Failed to delete task.").strip()
            except Exception as exc:
                return False, str(exc)

        return False, "Unsupported autorun entry type."
