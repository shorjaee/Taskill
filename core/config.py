"""Persistent configuration, profiles (Gaming / Work / Clean), and resource paths."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Set


def get_app_dir() -> Path:
    """Return writable directory next to the executable or project root."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_path(relative_path: str) -> Path:
    """Resolve bundled asset path for both source run and PyInstaller onefile exe."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    p = base / relative_path
    if p.exists():
        return p
    return get_app_dir() / relative_path


CONFIG_PATH = get_app_dir() / "taskiill_config.json"

# Popular game launchers & anti-cheat helpers protected when 'Protect Game Launchers' is ON
GAME_LAUNCHER_PROCESSES = {
    "steam.exe",
    "steamwebhelper.exe",
    "steamservice.exe",
    "epicgameslauncher.exe",
    "epicwebhelper.exe",
    "riotclientservices.exe",
    "riotclientux.exe",
    "vgc.exe",
    "vgtray.exe",
    "battle.net.exe",
    "agent.exe",
    "eadesktop.exe",
    "eabackgroundservice.exe",
    "upc.exe",
    "ubisoftconnect.exe",
    "galaxyclient.exe",
    "xboxpcapp.exe",
    "gamingservices.exe",
    "gamingservicesnet.exe",
    "easyanticheat.exe",
    "easyanticheat_eos.exe",
    "beservice.exe",
}

DEFAULT_WORK_APPS = [
    "chrome.exe",
    "msedge.exe",
    "firefox.exe",
    "brave.exe",
    "code.exe",
    "devenv.exe",
    "winword.exe",
    "excel.exe",
    "powerpnt.exe",
    "outlook.exe",
    "slack.exe",
    "teams.exe",
    "ms-teams.exe",
    "notepad.exe",
    "notepad++.exe",
    "antigravity.exe",
    "language_server.exe",
]

DEFAULT_CONFIG = {
    "protected_processes": [],
    "work_mode_apps": DEFAULT_WORK_APPS,
    "active_profile": "gaming",      # "gaming" | "work" | "clean"
    "protect_game_launchers": True,
    "theme": "light",                # "light" | "dark"
    "group_processes": True,
    "minimize_to_tray": True,
    "hide_windows_services": True,
    "hide_microsoft_autoruns": True,
    "refresh_interval_ms": 1000,
}


class AppConfig:
    def __init__(self, path: Path = CONFIG_PATH) -> None:
        self.path = path
        self.data = dict(DEFAULT_CONFIG)
        self.load()

    def load(self) -> None:
        # Migrate legacy taskill_config.json if present
        legacy = self.path.with_name("taskill_config.json")
        src = self.path if self.path.exists() else (legacy if legacy.exists() else None)
        if src:
            try:
                loaded = json.loads(src.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.data.update(loaded)
            except Exception:
                pass

    def save(self) -> None:
        try:
            self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        except Exception:
            pass

    @property
    def theme(self) -> str:
        return str(self.data.get("theme", "light"))

    @theme.setter
    def theme(self, value: str) -> None:
        self.data["theme"] = value
        self.save()

    @property
    def active_profile(self) -> str:
        return str(self.data.get("active_profile", "gaming"))

    @active_profile.setter
    def active_profile(self, value: str) -> None:
        self.data["active_profile"] = value
        self.save()

    @property
    def protect_game_launchers(self) -> bool:
        return bool(self.data.get("protect_game_launchers", True))

    @protect_game_launchers.setter
    def protect_game_launchers(self, value: bool) -> None:
        self.data["protect_game_launchers"] = bool(value)
        self.save()

    @property
    def group_processes(self) -> bool:
        return bool(self.data.get("group_processes", True))

    @group_processes.setter
    def group_processes(self, value: bool) -> None:
        self.data["group_processes"] = bool(value)
        self.save()

    @property
    def minimize_to_tray(self) -> bool:
        return bool(self.data.get("minimize_to_tray", True))

    @minimize_to_tray.setter
    def minimize_to_tray(self, value: bool) -> None:
        self.data["minimize_to_tray"] = bool(value)
        self.save()

    @property
    def protected_processes(self) -> Set[str]:
        return {p.lower() for p in self.data.get("protected_processes", [])}

    @property
    def work_mode_apps(self) -> Set[str]:
        return {p.lower() for p in self.data.get("work_mode_apps", DEFAULT_WORK_APPS)}

    def is_user_protected(self, proc_name: str) -> bool:
        lname = proc_name.lower()
        if lname in self.protected_processes:
            return True
        profile = self.active_profile
        if profile == "gaming" and self.protect_game_launchers and lname in GAME_LAUNCHER_PROCESSES:
            return True
        if profile == "work" and lname in self.work_mode_apps:
            return True
        return False

    def is_explicitly_protected(self, proc_name: str) -> bool:
        return proc_name.lower() in self.protected_processes

    def add_protected(self, proc_name: str) -> None:
        current = set(self.protected_processes)
        current.add(proc_name.lower())
        self.data["protected_processes"] = sorted(current)
        self.save()

    def remove_protected(self, proc_name: str) -> None:
        current = set(self.protected_processes)
        current.discard(proc_name.lower())
        self.data["protected_processes"] = sorted(current)
        self.save()

    def toggle_protected(self, proc_name: str) -> bool:
        if self.is_explicitly_protected(proc_name):
            self.remove_protected(proc_name)
            return False
        self.add_protected(proc_name)
        return True
