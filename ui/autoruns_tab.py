"""Sysinternals Autoruns-style Startup Manager tab."""

from __future__ import annotations

import os
import re
import subprocess
from typing import List, Optional

from PySide6.QtCore import Qt, QThread, Signal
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

from core.autoruns import AutorunEntry, AutorunsManager


class AutorunsScanWorker(QThread):
    finished_scan = Signal(list)

    def __init__(self, mgr: AutorunsManager) -> None:
        super().__init__()
        self.mgr = mgr

    def run(self) -> None:
        entries = self.mgr.list_entries(include_scheduled_tasks=True)
        self.finished_scan.emit(entries)


def _extract_exe_path(command: str) -> str:
    cmd = (command or "").strip()
    if not cmd:
        return ""
    if cmd.startswith('"'):
        m = re.match(r'^"([^"]+)"', cmd)
        if m:
            return m.group(1)
    parts = cmd.split()
    return parts[0] if parts else ""


class AutorunsTab(QWidget):
    status_message = Signal(str)

    def __init__(self, autoruns_mgr: AutorunsManager, parent=None) -> None:
        super().__init__(parent)
        self.mgr = autoruns_mgr
        self._entries: List[AutorunEntry] = []
        self._entry_map = {}
        self._worker: Optional[AutorunsScanWorker] = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)

        # Toolbar
        bar = QHBoxLayout()
        bar.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search startup entries, locations, or commands...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._render_table)
        bar.addWidget(self.search_input, 2)

        self.cat_filter = QComboBox()
        self.cat_filter.addItems([
            "All Categories",
            "Registry (Run / RunOnce)",
            "Startup Folders",
            "Scheduled Tasks",
        ])
        self.cat_filter.currentIndexChanged.connect(self._render_table)
        bar.addWidget(self.cat_filter)

        self.hide_ms_chk = QCheckBox("Hide Microsoft / Windows Entries")
        self.hide_ms_chk.setChecked(True)
        self.hide_ms_chk.stateChanged.connect(self._render_table)
        bar.addWidget(self.hide_ms_chk)

        self.count_lbl = QLabel("")
        self.count_lbl.setStyleSheet("color: #555555; font-size: 8.5pt;")
        bar.addWidget(self.count_lbl)

        bar.addStretch()

        self.refresh_btn = QPushButton("Rescan")
        self.refresh_btn.clicked.connect(self.refresh_entries)
        bar.addWidget(self.refresh_btn)

        self.toggle_btn = QPushButton("Disable / Enable")
        self.toggle_btn.clicked.connect(self._toggle_selected)
        bar.addWidget(self.toggle_btn)

        self.delete_btn = QPushButton("Delete")
        self.delete_btn.setObjectName("EndTaskButton")
        self.delete_btn.clicked.connect(self._delete_selected)
        bar.addWidget(self.delete_btn)

        layout.addLayout(bar)

        # Table
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            "State", "Entry Name", "Category", "Publisher", "Location", "Command / Image Path"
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
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 200)
        self.table.setColumnWidth(4, 240)

        layout.addWidget(self.table, 1)

    def refresh_entries(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self.refresh_btn.setEnabled(False)
        self.count_lbl.setText("Scanning autoruns...")
        self._worker = AutorunsScanWorker(self.mgr)
        self._worker.finished_scan.connect(self._on_scan_finished)
        self._worker.start()

    def _on_scan_finished(self, entries: List[AutorunEntry]) -> None:
        self._entries = entries
        self._entry_map = {e.entry_id: e for e in entries}
        self.refresh_btn.setEnabled(True)
        self._render_table()
        self.status_message.emit(f"Autoruns scan complete: {len(entries)} entries found.")

    def _filtered(self) -> List[AutorunEntry]:
        q = self.search_input.text().strip().lower()
        hide_ms = self.hide_ms_chk.isChecked()
        cat_idx = self.cat_filter.currentIndex()

        out: List[AutorunEntry] = []
        for e in self._entries:
            if hide_ms and e.is_microsoft:
                continue
            if cat_idx == 1 and not e.category.startswith("Registry"):
                continue
            if cat_idx == 2 and not e.category.startswith("Startup"):
                continue
            if cat_idx == 3 and e.category != "Scheduled Task":
                continue
            if q:
                if (
                    q not in e.name.lower()
                    and q not in e.location.lower()
                    and q not in e.command.lower()
                    and q not in e.category.lower()
                ):
                    continue
            out.append(e)
        return out

    def _render_table(self) -> None:
        rows = self._filtered()
        enabled_cnt = sum(1 for e in rows if e.enabled)
        self.count_lbl.setText(f"{len(rows)} entries ({enabled_cnt} enabled)")

        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        for r, e in enumerate(rows):
            state_item = QTableWidgetItem("Enabled" if e.enabled else "Disabled")
            state_item.setData(Qt.ItemDataRole.UserRole, e.entry_id)
            state_item.setForeground(QBrush(QColor("#137333" if e.enabled else "#999999")))
            self.table.setItem(r, 0, state_item)

            name_item = QTableWidgetItem(e.name)
            if not e.enabled:
                name_item.setForeground(QBrush(QColor("#888888")))
            self.table.setItem(r, 1, name_item)

            self.table.setItem(r, 2, QTableWidgetItem(e.category))

            pub_item = QTableWidgetItem("Microsoft" if e.is_microsoft else "Third-Party")
            pub_item.setForeground(QBrush(QColor("#666666" if e.is_microsoft else "#8B12AE")))
            self.table.setItem(r, 3, pub_item)

            loc_item = QTableWidgetItem(e.location)
            loc_item.setForeground(QBrush(QColor("#555555")))
            self.table.setItem(r, 4, loc_item)

            cmd_item = QTableWidgetItem(e.command)
            cmd_item.setToolTip(e.command)
            cmd_item.setForeground(QBrush(QColor("#444444")))
            self.table.setItem(r, 5, cmd_item)

        self.table.setSortingEnabled(True)

    def _selected_entry(self) -> Optional[AutorunEntry]:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if not item:
            return None
        return self._entry_map.get(item.data(Qt.ItemDataRole.UserRole))

    def _toggle_selected(self) -> None:
        e = self._selected_entry()
        if not e:
            return
        ok, msg = self.mgr.set_enabled(e, not e.enabled)
        self.status_message.emit(msg)
        if not ok:
            QMessageBox.warning(self, "Autoruns Action Failed", msg)
        self.refresh_entries()

    def _delete_selected(self) -> None:
        e = self._selected_entry()
        if not e:
            return
        reply = QMessageBox.warning(
            self,
            "Delete Startup Entry",
            f"Permanently delete '{e.name}' from {e.category}?\n\n"
            "Tip: Use 'Disable' instead if you may want to re-enable it later.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        ok, msg = self.mgr.delete_entry(e)
        self.status_message.emit(msg)
        if not ok:
            QMessageBox.warning(self, "Delete Failed", msg)
        self.refresh_entries()

    def _open_location(self, e: AutorunEntry) -> None:
        exe = _extract_exe_path(e.command)
        if exe and os.path.exists(exe):
            subprocess.Popen(["explorer.exe", f"/select,{exe}"])
        elif e.file_path and os.path.exists(e.file_path):
            subprocess.Popen(["explorer.exe", f"/select,{e.file_path}"])
        else:
            QMessageBox.information(self, "Location Unavailable", f"File not found:\n{exe or e.command}")

    def _open_context_menu(self, pos) -> None:
        e = self._selected_entry()
        if not e:
            return
        menu = QMenu(self)
        act_toggle = menu.addAction("Disable" if e.enabled else "Enable")
        act_del = menu.addAction("Delete Entry")
        menu.addSeparator()
        act_loc = menu.addAction("Open File Location")

        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == act_toggle:
            self._toggle_selected()
        elif chosen == act_del:
            self._delete_selected()
        elif chosen == act_loc:
            self._open_location(e)
