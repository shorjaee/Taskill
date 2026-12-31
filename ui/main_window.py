"""Main Window for TaskIill — Gaming RAM Booster, Task Manager & Autoruns.

Features:
- Always-visible Task Manager Performance Header at the top
- Gaming Boost (1-click Kill + Trim RAM) & Kill All Non-Windows
- Trim RAM (Win32 EmptyWorkingSet)
- Profiles: Gaming Mode (protects Steam/Epic/Riot/etc.), Work Mode, Clean Mode
- Light / Dark Theme Toggle
- System Tray with live RAM tooltip & Quick Boost menu
- Global Hotkey: Ctrl+Shift+K (Quick Trim RAM / Gaming Boost)
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QAbstractNativeEventFilter, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.autoruns import AutorunsManager
from core.config import AppConfig, resource_path
from core.metrics import MetricsCollector
from core.processes import ProcessManager
from core.ram_cleaner import trim_ram_working_sets
from core.services import ServiceManager
from ui.autoruns_tab import AutorunsTab
from ui.kill_all_dialog import KillAllDialog
from ui.performance_header import PerformanceHeader
from ui.processes_tab import ProcessesTab
from ui.services_tab import ServicesTab
from ui.styles import DARK_STYLESHEET, LIGHT_STYLESHEET

WM_HOTKEY = 0x0312
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
VK_K = 0x4B
HOTKEY_ID_BOOST = 1001


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def restart_as_admin() -> None:
    if getattr(sys, "frozen", False):
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, "", None, 1)
    else:
        script = str(Path(__file__).resolve().parent.parent / "main.py")
        exe = sys.executable
        pythonw = Path(exe).with_name("pythonw.exe")
        if pythonw.exists():
            exe = str(pythonw)
        ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, f'"{script}"', None, 1)


def load_app_icon() -> QIcon:
    ico = resource_path("assets/taskiill.ico")
    if ico.exists():
        return QIcon(str(ico))
    png = resource_path("assets/taskiill_logo.png")
    if png.exists():
        return QIcon(str(png))
    return QIcon()


class GlobalHotkeyFilter(QAbstractNativeEventFilter):
    """Captures Windows WM_HOTKEY (Ctrl+Shift+K) even when minimized to tray."""

    def __init__(self, callback) -> None:
        super().__init__()
        self._callback = callback

    def nativeEventFilter(self, event_type, message):
        if event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            try:
                msg = ctypes.wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID_BOOST:
                    self._callback()
                    return True, 0
            except Exception:
                pass
        return False, 0


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("TaskIill — Gaming RAM Booster, Task Manager & Autoruns")
        self.resize(1280, 840)
        self.setMinimumSize(1020, 680)

        self.app_icon = load_app_icon()
        if not self.app_icon.isNull():
            self.setWindowIcon(self.app_icon)

        self.config = AppConfig()
        self.metrics = MetricsCollector()
        self.proc_mgr = ProcessManager(self.config)
        self.svc_mgr = ServiceManager()
        self.autoruns_mgr = AutorunsManager()
        self._paused = False
        self._force_quit = False
        self._last_mem_used_mb: Optional[float] = None
        self._hotkey_registered = False

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 1. TOP ACTION TOOLBAR
        toolbar = QFrame()
        toolbar.setObjectName("TopToolbar")
        toolbar.setFixedHeight(50)
        tb = QHBoxLayout(toolbar)
        tb.setContentsMargins(12, 6, 12, 6)
        tb.setSpacing(8)

        # Brand Logo + Name
        logo_lbl = QLabel()
        logo_path = resource_path("assets/taskiill_logo.png")
        if logo_path.exists():
            pm = QPixmap(str(logo_path)).scaled(
                28, 28, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            logo_lbl.setPixmap(pm)
            tb.addWidget(logo_lbl)

        self.app_title = QLabel("TaskIill")
        self.app_title.setStyleSheet("font-size: 12.5pt; font-weight: 700;")
        tb.addWidget(self.app_title)

        # Profile selector (Gaming Mode / Work Mode / Clean Mode)
        self.profile_combo = QComboBox()
        self.profile_combo.addItems(["Gaming Mode", "Work Mode", "Clean Mode"])
        prof_idx = {"gaming": 0, "work": 1, "clean": 2}.get(self.config.active_profile, 0)
        self.profile_combo.setCurrentIndex(prof_idx)
        self.profile_combo.setToolTip(
            "Gaming Mode: Protects Steam/Epic/Riot/Xbox launchers while killing background bloat\n"
            "Work Mode: Keeps browsers, IDE & Office apps open\n"
            "Clean Mode: Kills all non-Windows apps except manually Protected ones"
        )
        self.profile_combo.currentIndexChanged.connect(self._on_profile_changed)
        tb.addWidget(self.profile_combo)

        self.protect_launchers_chk = QCheckBox("Keep Game Launchers")
        self.protect_launchers_chk.setChecked(self.config.protect_game_launchers)
        self.protect_launchers_chk.setToolTip("Keep Steam, Epic, Riot, Battle.net, Xbox & Anti-Cheat running in Gaming Mode")
        self.protect_launchers_chk.setVisible(prof_idx == 0)
        self.protect_launchers_chk.stateChanged.connect(self._on_launchers_toggled)
        tb.addWidget(self.protect_launchers_chk)

        tb.addStretch()

        # Gaming Boost (1-click Kill + Trim RAM)
        self.boost_btn = QPushButton("Gaming Boost")
        self.boost_btn.setObjectName("GamingBoostButton")
        self.boost_btn.setToolTip("One-click: Kill non-Windows bloat + Trim RAM for maximum FPS (Hotkey: Ctrl+Shift+K)")
        self.boost_btn.clicked.connect(self._on_gaming_boost_clicked)
        tb.addWidget(self.boost_btn)

        # Trim RAM button (without closing apps)
        self.trim_btn = QPushButton("Trim RAM")
        self.trim_btn.setObjectName("TrimRamButton")
        self.trim_btn.setToolTip("Flush unused cached RAM from running apps without closing them")
        self.trim_btn.clicked.connect(self._on_trim_ram_clicked)
        tb.addWidget(self.trim_btn)

        # Kill All Non-Windows button
        self.kill_all_btn = QPushButton("Kill All Non-Windows")
        self.kill_all_btn.setObjectName("KillAllButton")
        self.kill_all_btn.setToolTip("Review and kill all non-Windows processes (Windows OS is always protected)")
        self.kill_all_btn.clicked.connect(self._on_kill_all_clicked)
        tb.addWidget(self.kill_all_btn)

        # Theme toggle (Light / Dark)
        self.theme_btn = QPushButton("Dark" if self.config.theme == "light" else "Light")
        self.theme_btn.setToolTip("Switch between Light and Dark theme")
        self.theme_btn.clicked.connect(self._toggle_theme)
        tb.addWidget(self.theme_btn)

        # Pause toggle
        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setCheckable(True)
        self.pause_btn.clicked.connect(self._toggle_pause)
        tb.addWidget(self.pause_btn)

        # Admin status
        admin = is_admin()
        self.admin_badge = QLabel("Admin" if admin else "Standard")
        self.admin_badge.setObjectName("AdminBadgeOk" if admin else "AdminBadgeWarn")
        tb.addWidget(self.admin_badge)

        if not admin:
            elevate_btn = QPushButton("Run as Admin")
            elevate_btn.setToolTip("Restart TaskIill with Administrator privileges")
            elevate_btn.clicked.connect(self._elevate)
            tb.addWidget(elevate_btn)

        root.addWidget(toolbar)

        # 2. ALWAYS-VISIBLE PERFORMANCE HEADER (TOP OF WINDOW)
        self.perf_header = PerformanceHeader()
        root.addWidget(self.perf_header)

        # 3. MAIN TABS (Processes | Services | Autoruns)
        self.tabs = QTabWidget()
        self.processes_tab = ProcessesTab(self.proc_mgr, self.config)
        self.services_tab = ServicesTab(self.svc_mgr)
        self.autoruns_tab = AutorunsTab(self.autoruns_mgr)

        self.tabs.addTab(self.processes_tab, "Processes")
        self.tabs.addTab(self.services_tab, "Services")
        self.tabs.addTab(self.autoruns_tab, "Autoruns (Startup)")

        self.processes_tab.process_killed.connect(self._on_single_process_killed)
        self.processes_tab.status_message.connect(self._set_status)
        self.services_tab.status_message.connect(self._set_status)
        self.services_tab.services_stopped.connect(self._on_services_stopped)
        self.autoruns_tab.status_message.connect(self._set_status)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        root.addWidget(self.tabs, 1)

        # 4. STATUS BAR
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        self._services_loaded = False
        self._autoruns_loaded = False

        # Apply saved theme
        self._apply_theme(self.config.theme == "dark")

        # 5. SYSTEM TRAY + GLOBAL HOTKEY
        self._setup_tray()
        self._setup_global_hotkey()

        # Live timers
        self.metrics_timer = QTimer(self)
        self.metrics_timer.timeout.connect(self._tick_metrics)
        self.metrics_timer.start(1000)

        self.proc_timer = QTimer(self)
        self.proc_timer.timeout.connect(self._tick_processes)
        self.proc_timer.start(2000)

        self._tick_metrics()
        self._tick_processes()
        self._set_status("Ready — Press Ctrl+Shift+K anytime for instant Gaming Boost & RAM Trim.")

    # ---------------- Theme ----------------
    def _toggle_theme(self) -> None:
        new_dark = self.config.theme != "dark"
        self.config.theme = "dark" if new_dark else "light"
        self._apply_theme(new_dark)

    def _apply_theme(self, dark: bool) -> None:
        app = QApplication.instance()
        if app:
            app.setStyleSheet(DARK_STYLESHEET if dark else LIGHT_STYLESHEET)
        self.theme_btn.setText("Light" if dark else "Dark")
        self.perf_header.set_dark_mode(dark)
        self.processes_tab.set_dark_mode(dark)

    # ---------------- Profiles ----------------
    def _profile_display_name(self) -> str:
        return {
            "gaming": "Gaming Mode",
            "work": "Work Mode",
            "clean": "Clean Mode",
        }.get(self.config.active_profile, "Gaming Mode")

    def _on_profile_changed(self, idx: int) -> None:
        key = {0: "gaming", 1: "work", 2: "clean"}.get(idx, "gaming")
        self.config.active_profile = key
        self.protect_launchers_chk.setVisible(key == "gaming")
        self._force_refresh_now()
        self._set_status(f"Switched to {self._profile_display_name()}.")

    def _on_launchers_toggled(self) -> None:
        self.config.protect_game_launchers = self.protect_launchers_chk.isChecked()
        self._force_refresh_now()

    # ---------------- System Tray & Global Hotkey ----------------
    def _setup_tray(self) -> None:
        self.tray: Optional[QSystemTrayIcon] = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(self.app_icon, self)
        self.tray.setToolTip("TaskIill — Gaming RAM Booster")

        menu = QMenu()
        act_show = QAction("Open TaskIill", self)
        act_boost = QAction("Gaming Boost (Kill + Trim RAM)", self)
        act_trim = QAction("Trim RAM Now", self)
        act_quit = QAction("Exit TaskIill", self)

        act_show.triggered.connect(self._restore_from_tray)
        act_boost.triggered.connect(self._on_gaming_boost_clicked)
        act_trim.triggered.connect(self._on_trim_ram_clicked)
        act_quit.triggered.connect(self._quit_app)

        menu.addAction(act_show)
        menu.addSeparator()
        menu.addAction(act_boost)
        menu.addAction(act_trim)
        menu.addSeparator()
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            self._restore_from_tray()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _setup_global_hotkey(self) -> None:
        try:
            hwnd = int(self.winId())
            ok = ctypes.windll.user32.RegisterHotKey(hwnd, HOTKEY_ID_BOOST, MOD_CONTROL | MOD_SHIFT, VK_K)
            if ok:
                self._hotkey_registered = True
                self._hotkey_filter = GlobalHotkeyFilter(self._on_global_hotkey_triggered)
                app = QApplication.instance()
                if app:
                    app.installNativeEventFilter(self._hotkey_filter)
        except Exception:
            pass

    def _on_global_hotkey_triggered(self) -> None:
        # Instant non-blocking Trim RAM + notification when triggered via Ctrl+Shift+K
        self._on_trim_ram_clicked(from_hotkey=True)

    def closeEvent(self, event) -> None:
        if not self._force_quit and self.tray and self.tray.isVisible() and self.config.minimize_to_tray:
            event.ignore()
            self.hide()
            self.tray.showMessage(
                "TaskIill Running in Background",
                "Press Ctrl+Shift+K anytime to Trim RAM, or right-click the tray icon to Exit.",
                QSystemTrayIcon.MessageIcon.Information,
                2500,
            )
            return
        self._cleanup_before_quit()
        event.accept()

    def _cleanup_before_quit(self) -> None:
        if self._hotkey_registered:
            try:
                ctypes.windll.user32.UnregisterHotKey(int(self.winId()), HOTKEY_ID_BOOST)
            except Exception:
                pass
            self._hotkey_registered = False
        if self.tray:
            self.tray.hide()

    def _quit_app(self) -> None:
        self._force_quit = True
        self._cleanup_before_quit()
        QApplication.instance().quit()

    # ---------------- Core Actions ----------------
    def _set_status(self, msg: str) -> None:
        self.status_bar.showMessage(msg, 7000)

    def _toggle_pause(self, checked: bool) -> None:
        self._paused = checked
        self.pause_btn.setText("Resume" if checked else "Pause")
        self._set_status("Updates paused." if checked else "Live updates resumed.")

    def _elevate(self) -> None:
        try:
            self._force_quit = True
            self._cleanup_before_quit()
            restart_as_admin()
            QApplication.instance().quit()
        except Exception as exc:
            QMessageBox.warning(self, "Elevation Failed", str(exc))

    def _on_tab_changed(self, idx: int) -> None:
        if idx == 1 and not self._services_loaded:
            self._services_loaded = True
            self.services_tab.refresh_services()
        elif idx == 2 and not self._autoruns_loaded:
            self._autoruns_loaded = True
            self.autoruns_tab.refresh_entries()

    def _tick_metrics(self) -> None:
        if self._paused:
            return
        snap = self.metrics.sample()
        self._last_mem_used_mb = snap.mem_used_gb * 1024.0
        self.perf_header.update_metrics(snap, self.metrics)
        if self.tray:
            self.tray.setToolTip(
                f"TaskIill — RAM: {snap.mem_used_gb:.1f}/{snap.mem_total_gb:.1f} GB ({snap.mem_percent:.0f}%) | CPU: {snap.cpu_percent:.0f}%"
            )

    def _tick_processes(self) -> None:
        if self._paused:
            return
        procs = self.proc_mgr.list_processes()
        self.processes_tab.update_processes(procs)
        killable = [p for p in procs if p.killable_by_kill_all]
        total_mb = sum(p.memory_mb for p in killable)
        ram_str = f"{total_mb / 1024.0:.2f} GB" if total_mb >= 1024 else f"{total_mb:.0f} MB"
        self.kill_all_btn.setText(f"Kill All ({len(killable)} • {ram_str})")

    def _on_single_process_killed(self, est_mb: float, count: int) -> None:
        self.perf_header.show_ram_freed(est_mb, count, action="killed")
        QTimer.singleShot(350, self._force_refresh_now)

    def _on_services_stopped(self, count: int) -> None:
        if count > 0:
            QTimer.singleShot(500, self._force_refresh_now)

    def _force_refresh_now(self) -> None:
        was_paused = self._paused
        self._paused = False
        self._tick_metrics()
        self._tick_processes()
        self._paused = was_paused

    def _on_trim_ram_clicked(self, from_hotkey: bool = False) -> None:
        res = trim_ram_working_sets()
        self._force_refresh_now()
        self.perf_header.show_ram_freed(res.freed_mb, res.trimmed_processes, action="trimmed")
        ram_txt = f"{res.freed_mb / 1024.0:.2f} GB" if res.freed_mb >= 1024 else f"{res.freed_mb:.0f} MB"
        msg = f"Trimmed RAM across {res.trimmed_processes} processes — Freed {ram_txt}!"
        self._set_status(msg)
        if from_hotkey and self.tray:
            self.tray.showMessage("TaskIill — RAM Trimmed", msg, QSystemTrayIcon.MessageIcon.Information, 2500)

    def _on_gaming_boost_clicked(self) -> None:
        # Ensure Gaming Mode is active or confirm quick boost
        targets = self.processes_tab.get_killable_processes()
        dlg = KillAllDialog(
            targets,
            profile_label=self._profile_display_name(),
            trim_default=True,
            parent=self,
        )
        dlg.stop_services_chk.setChecked(is_admin())
        if dlg.exec() != KillAllDialog.DialogCode.Accepted:
            return
        self._execute_kill_and_trim(*dlg.selected_options(), is_boost=True)

    def _on_kill_all_clicked(self) -> None:
        targets = self.processes_tab.get_killable_processes()
        if not targets:
            QMessageBox.information(
                self,
                "Kill All Non-Windows",
                "No killable non-Windows processes are currently running.",
            )
            return

        dlg = KillAllDialog(
            targets,
            profile_label=self._profile_display_name(),
            trim_default=True,
            parent=self,
        )
        if dlg.exec() != KillAllDialog.DialogCode.Accepted:
            return
        self._execute_kill_and_trim(*dlg.selected_options(), is_boost=False)

    def _execute_kill_and_trim(
        self,
        pids: list[int],
        est_mb: float,
        stop_svcs: bool,
        do_trim: bool,
        is_boost: bool,
    ) -> None:
        mem_before_mb = self._last_mem_used_mb
        killed = 0
        failed = 0
        errors: list[str] = []

        if pids:
            killed, failed, errors = self.proc_mgr.kill_pids(pids)

        svc_stopped = 0
        svc_failed = 0
        if stop_svcs:
            svc_stopped, svc_failed, svc_errs = self.svc_mgr.stop_all_non_windows_running()
            errors.extend(svc_errs)
            if self._services_loaded:
                self.services_tab.refresh_services()

        if do_trim:
            trim_ram_working_sets()

        self._force_refresh_now()
        actual_freed = 0.0
        if mem_before_mb is not None and self._last_mem_used_mb is not None:
            actual_freed = max(0.0, mem_before_mb - self._last_mem_used_mb)
        display_freed = actual_freed if actual_freed > 10.0 else est_mb

        self.perf_header.show_ram_freed(display_freed, killed, action="boost" if is_boost else "killed")

        ram_txt = f"{display_freed / 1024.0:.2f} GB" if display_freed >= 1024 else f"{display_freed:.0f} MB"
        summary = f"Killed {killed} process(es) — Freed ~{ram_txt} RAM"
        if do_trim:
            summary += " (+ RAM Trimmed)"
        if stop_svcs:
            summary += f", stopped {svc_stopped} service(s)"
        if failed or svc_failed:
            summary += f" ({failed + svc_failed} skipped/denied)"
        self._set_status(summary + ".")

        if failed and errors and not is_boost:
            QMessageBox.warning(
                self,
                "Completed with Some Access Denied",
                summary + "\n\nDetails:\n" + "\n".join(errors[:10]),
            )
