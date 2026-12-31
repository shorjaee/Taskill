"""Multi-layered Windows OS / System process, service, and autorun classifier.

Ensures 'Kill All Non-Windows' NEVER terminates critical Windows kernel,
shell, security, audio, display, or system processes, nor Taskill itself.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Optional

# Critical Windows OS & driver processes that must NEVER be killed by Kill All
PROTECTED_WINDOWS_PROCESS_NAMES = {
    "system",
    "system idle process",
    "idle",
    "registry",
    "memory compression",
    "memcompression",
    "system interrupts",
    "secure system",
    "ntoskrnl.exe",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "winlogon.exe",
    "services.exe",
    "lsass.exe",
    "lsaiso.exe",
    "svchost.exe",
    "fontdrvhost.exe",
    "dwm.exe",
    "explorer.exe",
    "sihost.exe",
    "taskhostw.exe",
    "taskhost.exe",
    "ctfmon.exe",
    "conhost.exe",
    "openconsole.exe",
    "runtimebroker.exe",
    "shellexperiencehost.exe",
    "startmenuexperiencehost.exe",
    "searchhost.exe",
    "searchapp.exe",
    "searchui.exe",
    "searchindexer.exe",
    "searchprotocolhost.exe",
    "searchfilterhost.exe",
    "textinputhost.exe",
    "applicationframehost.exe",
    "systemsettings.exe",
    "lockapp.exe",
    "logonui.exe",
    "securityhealthservice.exe",
    "securityhealthsystray.exe",
    "msmpeng.exe",
    "nissrv.exe",
    "mpdefendercoreService.exe".lower(),
    "mpcmdrun.exe",
    "smartscreen.exe",
    "audiodg.exe",
    "spoolsv.exe",
    "wmiprvse.exe",
    "wmiapsrv.exe",
    "dllhost.exe",
    "dashost.exe",
    "wlanext.exe",
    "wudfhost.exe",
    "unsecapp.exe",
    "aggregatorhost.exe",
    "mousocoreworker.exe",
    "tiworker.exe",
    "trustedinstaller.exe",
    "wuauclt.exe",
    "usocoreworker.exe",
    "backgroundtaskhost.exe",
    "werfault.exe",
    "wermgr.exe",
    "useroobebroker.exe",
    "widgets.exe",
    "widgetservice.exe",
    "phoneexperiencehost.exe",
    "crossdeviceresume.exe",
    "vmmem",
    "vmmemwsl",
    "wslservice.exe",
    # Core display / audio driver helpers (killing them can black-screen or kill audio)
    "nvdisplay.container.exe",
    "nvcontainer.exe",
    "igfxem.exe",
    "igfxhk.exe",
    "igfxtray.exe",
    "igfxcuiservice.exe",
    "igfxcuiservice64.exe",
    "oneapp.igcc.winservice.exe",
    "intelgraphicscontrolpanel.exe",
    "rtkauduservice64.exe",
    "ravbg64.exe",
    "realtekaudio.exe",
    "amdow.exe",
    "amdrsserv.exe",
    "atiesrxx.exe",
    "atieclxx.exe",
    "etdctrl.exe",
    "syntpenh.exe",
    "touchpad.exe",
}

WINDIR = os.environ.get("WINDIR", r"C:\Windows").lower().rstrip("\\")

PROTECTED_WINDOWS_PATH_PREFIXES = (
    WINDIR + "\\system32\\",
    WINDIR + "\\syswow64\\",
    WINDIR + "\\winsxs\\",
    WINDIR + "\\systemapps\\",
    WINDIR + "\\servicing\\",
    WINDIR + "\\immersivecontrolpanel\\",
    WINDIR + "\\microsoft.net\\",
    WINDIR + "\\explorer.exe",
    "c:\\programdata\\microsoft\\windows defender\\",
    "c:\\program files\\windowsapps\\microsoft.",
    "c:\\program files\\windows defender\\",
    "c:\\program files\\windows security\\",
    "c:\\program files\\common files\\microsoft shared\\",
)

SYSTEM_ACCOUNTS = (
    "nt authority\\system",
    "nt authority\\local service",
    "nt authority\\network service",
    "font driver host\\",
    "window manager\\",
)

# Current process and its immediate parent (e.g. launcher) are always protected
SELF_PIDS = {os.getpid()}
try:
    SELF_PIDS.add(os.getppid())
except Exception:
    pass


def is_self_process(pid: int, exe_path: Optional[str] = None) -> bool:
    if pid in SELF_PIDS:
        return True
    if exe_path:
        norm = exe_path.lower().replace("/", "\\")
        if "\\taskill\\.venv\\" in norm:
            return True
    return False


def is_windows_process(
    name: str,
    pid: int = -1,
    exe_path: Optional[str] = None,
    username: Optional[str] = None,
) -> bool:
    """Return True if the process belongs to Windows OS or core system."""
    if pid in (0, 4):
        return True

    lname = (name or "").strip().lower()
    if lname in PROTECTED_WINDOWS_PROCESS_NAMES:
        return True

    if exe_path:
        norm_path = exe_path.strip().lower().replace("/", "\\")
        if norm_path == WINDIR + "\\explorer.exe":
            return True
        for prefix in PROTECTED_WINDOWS_PATH_PREFIXES:
            if norm_path.startswith(prefix):
                return True
        # Also protect any direct binary inside C:\Windows\
        if os.path.dirname(norm_path) == WINDIR:
            return True

    if username:
        luser = username.strip().lower()
        for acct in SYSTEM_ACCOUNTS:
            if luser.startswith(acct):
                return True

    return False


def is_windows_service(service_name: str, binpath: Optional[str] = None, display_name: Optional[str] = None) -> bool:
    """Classify whether a Windows Service belongs to Windows/Microsoft."""
    path = (binpath or "").strip().lower().replace('"', "").replace("/", "\\")
    if not path:
        return True  # Unknown/inaccessible system service — err on safe side

    # System32 / SysWOW64 / Windows / svchost / Microsoft Defender
    if (
        path.startswith(WINDIR + "\\")
        or "\\windows\\system32\\" in path
        or "\\windows\\syswow64\\" in path
        or "\\windows\\servicing\\" in path
        or "svchost.exe" in path
        or "\\microsoft\\windows defender\\" in path
        or "\\program files\\windows defender\\" in path
        or "\\program files\\windowsapps\\microsoft." in path
    ):
        return True

    # Well-known Microsoft / core Windows service prefixes
    sname = (service_name or "").lower()
    dname = (display_name or "").lower()
    if dname.startswith("windows ") or dname.startswith("microsoft "):
        return True
    if sname in {
        "wuauserv", "bits", "cryptsvc", "dhcp", "dnscache", "eventlog",
        "lanmanserver", "lanmanworkstation", "mpssvc", "nsi", "plugplay",
        "power", "profsvc", "rpcss", "samss", "schedule", "spooler",
        "themes", "w32time", "windefend", "winmgmt", "wlansvc", "wsearch",
        "audiosrv", "audioendpointbuilder", "bfe", "brokerinfrastructure",
        "cdpusersvc", "coremessagingregistrar", "dcomlaunch", "defragsvc",
        "dps", "eventSystem".lower(), "fdphost", "fdrespub", "gpsvc",
        "hidserv", "ikeext", "iphlpsvc", "keyiso", "lsm", "netman",
        "netprofm", "nlasvc", "pcasvc", "policymgr", "rpceptmapper",
        "seclogon", "sens", "shellhwdetection", "sppsvc", "ssdpsrv",
        "staterepository", "stisvc", "storSvc".lower(), "sysmain",
        "systemeventsbroker", "tabletinputservice", "trkwks", "trustedinstaller",
        "usosvc", "uxsms", "vaultsvc", "vds", "wdiServiceHost".lower(),
        "wdisystemhost", "webclient", "wecsvc", "winhttpautoproxysvc",
        "winrm", "wmiapsrv", "wpnservice", "wscsvc",
    }:
        return True

    return False


def is_microsoft_autorun(name: str, command: Optional[str] = None, location: Optional[str] = None) -> bool:
    """Classify whether a startup / autorun entry belongs to Microsoft/Windows."""
    cmd = (command or "").strip().lower().replace('"', "").replace("/", "\\")
    lname = (name or "").strip().lower()
    loc = (location or "").strip().lower()

    if loc.startswith("\\microsoft\\windows"):
        return True

    if (
        cmd.startswith(WINDIR + "\\")
        or "\\windows\\system32\\" in cmd
        or "\\windows\\syswow64\\" in cmd
        or "securityhealthsystray" in cmd
        or "onedrive" in lname
        or "windowsdefender" in lname
        or "microsoftedge" in lname
    ):
        return True

    return False
