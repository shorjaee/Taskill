"""Windows Services tab with Hide Windows Services toggle and Stop/Start/Disable controls."""

from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.services import ServiceInfo, ServiceManager


class ServicesTab(QWidget):
    status_message = Signal(str)
    services_stopped = Signal(int)

    def __init__(self, svc_mgr: ServiceManager, parent=None) -> None:
        super().__init__(parent)
        self.svc_mgr = svc_mgr
        self._services: List[ServiceInfo] = []
        self._svc_map = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)

        # Toolbar
        bar = QHBoxLayout()
        bar.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search services by name, display name, or binary path...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._render_table)
        bar.addWidget(self.search_input, 2)

        self.status_filter = QComboBox()
        self.status_filter.addItems(["All Statuses", "Running Only", "Stopped Only"])
        self.status_filter.currentIndexChanged.connect(self._render_table)
        bar.addWidget(self.status_filter)

        self.hide_win_chk = QCheckBox("Hide Windows / Microsoft Services")
        self.hide_win_chk.setChecked(True)
        self.hide_win_chk.stateChanged.connect(self._render_table)
        bar.addWidget(self.hide_win_chk)

        self.count_lbl = QLabel("")
        self.count_lbl.setStyleSheet("color: #555555; font-size: 8.5pt;")
        bar.addWidget(self.count_lbl)

        bar.addStretch()

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.refresh_services)
        bar.addWidget(self.refresh_btn)

        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setObjectName("EndTaskButton")
        self.stop_btn.clicked.connect(self._stop_selected)
        bar.addWidget(self.stop_btn)

        self.start_btn = QPushButton("Start")
        self.start_btn.clicked.connect(self._start_selected)
        bar.addWidget(self.start_btn)

        self.stop_all_btn = QPushButton("Stop All Non-Windows")
        self.stop_all_btn.setToolTip("Stop all currently running third-party services")
        self.stop_all_btn.clicked.connect(self._stop_all_non_windows)
        bar.addWidget(self.stop_all_btn)

        layout.addLayout(bar)

        # Table
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "Service Name", "Display Name", "Status", "Startup Type", "PID", "Type", "Binary Path"
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(24)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setSortingEnabled(True)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._open_context_menu)

        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 160)
        self.table.setColumnWidth(1, 230)

        layout.addWidget(self.table, 1)

    def refresh_services(self) -> None:
        self._services = self.svc_mgr.list_services()
        self._svc_map = {s.name: s for s in self._services}
        self._render_table()
        self.status_message.emit(f"Loaded {len(self._services)} Windows services.")

    def _filtered(self) -> List[ServiceInfo]:
        q = self.search_input.text().strip().lower()
        hide_win = self.hide_win_chk.isChecked()
        st_mode = self.status_filter.currentIndex()

        out: List[ServiceInfo] = []
        for s in self._services:
            if hide_win and s.is_windows:
                continue
            if st_mode == 1 and s.status.lower() != "running":
                continue
            if st_mode == 2 and s.status.lower() != "stopped":
                continue
            if q:
                if (
                    q not in s.name.lower()
                    and q not in s.display_name.lower()
                    and q not in s.binpath.lower()
                ):
                    continue
            out.append(s)
        return out

    def _render_table(self) -> None:
        rows = self._filtered()
        running_cnt = sum(1 for s in rows if s.status.lower() == "running")
        self.count_lbl.setText(f"{len(rows)} services ({running_cnt} running)")

        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        for r, s in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(s.name))
            self.table.setItem(r, 1, QTableWidgetItem(s.display_name))

            st_item = QTableWidgetItem(s.status)
            if s.status.lower() == "running":
                st_item.setForeground(QBrush(QColor("#137333")))
            else:
                st_item.setForeground(QBrush(QColor("#777777")))
            self.table.setItem(r, 2, st_item)

            self.table.setItem(r, 3, QTableWidgetItem(s.start_type))
            self.table.setItem(r, 4, QTableWidgetItem(str(s.pid) if s.pid else ""))

            type_item = QTableWidgetItem("Windows" if s.is_windows else "Third-Party")
            type_item.setForeground(QBrush(QColor("#666666" if s.is_windows else "#8B12AE")))
            self.table.setItem(r, 5, type_item)

            path_item = QTableWidgetItem(s.binpath)
            path_item.setForeground(QBrush(QColor("#666666")))
            self.table.setItem(r, 6, path_item)

        self.table.setSortingEnabled(True)

    def _selected_service(self) -> Optional[ServiceInfo]:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return self._svc_map.get(item.text()) if item else None

    def _stop_selected(self) -> None:
        svc = self._selected_service()
        if not svc:
            return
        if svc.is_windows:
            reply = QMessageBox.warning(
                self,
                "Windows Service",
                f"'{svc.display_name}' ({svc.name}) is a Windows service.\n"
                "Stopping it may disrupt Windows features. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        ok, msg = self.svc_mgr.stop_service(svc.name)
        self.status_message.emit(msg)
        if not ok:
            QMessageBox.warning(self, "Stop Service Failed", msg)
        self.refresh_services()

    def _start_selected(self) -> None:
        svc = self._selected_service()
        if not svc:
            return
        ok, msg = self.svc_mgr.start_service(svc.name)
        self.status_message.emit(msg)
        if not ok:
            QMessageBox.warning(self, "Start Service Failed", msg)
        self.refresh_services()

    def _set_start_mode(self, mode: str) -> None:
        svc = self._selected_service()
        if not svc:
            return
        ok, msg = self.svc_mgr.set_start_type(svc.name, mode)
        self.status_message.emit(msg)
        if not ok:
            QMessageBox.warning(self, "Change Startup Type Failed", msg)
        self.refresh_services()

    def _stop_all_non_windows(self) -> None:
        running_third_party = [
            s for s in self._services if not s.is_windows and s.status.lower() == "running"
        ]
        if not running_third_party:
            QMessageBox.information(self, "Services", "No running non-Windows services found.")
            return

        reply = QMessageBox.question(
            self,
            "Stop All Non-Windows Services",
            f"Stop {len(running_third_party)} running third-party services?\n"
            "(All Windows / Microsoft services will remain untouched.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        stopped, failed, errors = self.svc_mgr.stop_all_non_windows_running()
        self.refresh_services()
        self.services_stopped.emit(stopped)
        msg = f"Stopped {stopped} third-party service(s)."
        if failed:
            msg += f" {failed} failed (Admin privileges may be required)."
        self.status_message.emit(msg)
        if failed and errors:
            QMessageBox.warning(self, "Some Services Could Not Be Stopped", "\n".join(errors[:8]))

    def _open_context_menu(self, pos) -> None:
        svc = self._selected_service()
        if not svc:
            return
        menu = QMenu(self)
        act_stop = menu.addAction("Stop Service")
        act_start = menu.addAction("Start Service")
        menu.addSeparator()
        act_auto = menu.addAction("Set Startup: Automatic")
        act_manual = menu.addAction("Set Startup: Manual")
        act_disable = menu.addAction("Set Startup: Disabled")

        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == act_stop:
            self._stop_selected()
        elif chosen == act_start:
            self._start_selected()
        elif chosen == act_auto:
            self._set_start_mode("auto")
        elif chosen == act_manual:
            self._set_start_mode("demand")
        elif chosen == act_disable:
            self._set_start_mode("disabled")
