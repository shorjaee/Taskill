"""Confirmation & selection dialog for 'Kill All Non-Windows' and 'Gaming Boost'."""

from __future__ import annotations

from typing import List, Tuple

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from core.processes import ProcessInfo


class KillAllDialog(QDialog):
    def __init__(
        self,
        targets: List[ProcessInfo],
        profile_label: str = "Gaming Mode",
        trim_default: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"TaskIill — {profile_label}: Kill Non-Windows Processes")
        self.resize(740, 500)
        self._targets = sorted(targets, key=lambda p: p.memory_mb, reverse=True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        total_mb = sum(p.memory_mb for p in self._targets)
        ram_str = f"{total_mb / 1024.0:.2f} GB" if total_mb >= 1024 else f"{total_mb:.0f} MB"

        header = QLabel(
            f"<b>{len(self._targets)} non-Windows processes</b> ready to terminate "
            f"(~<b>{ram_str}</b> RAM) — Profile: <b>{profile_label}</b>.<br>"
            "<span style='color:#888898;'>Windows OS core processes, drivers, and Protected apps "
            "are automatically excluded. Uncheck any app you want to keep open.</span>"
        )
        header.setWordWrap(True)
        layout.addWidget(header)

        sel_row = QHBoxLayout()
        btn_all = QPushButton("Select All")
        btn_none = QPushButton("Select None")
        btn_bg_only = QPushButton("Background Only")
        btn_all.clicked.connect(lambda: self._set_checks("all"))
        btn_none.clicked.connect(lambda: self._set_checks("none"))
        btn_bg_only.clicked.connect(lambda: self._set_checks("bg"))
        sel_row.addWidget(btn_all)
        sel_row.addWidget(btn_none)
        sel_row.addWidget(btn_bg_only)
        sel_row.addStretch()
        self.summary_lbl = QLabel("")
        self.summary_lbl.setStyleSheet("font-weight: 600; color: #A855F7;")
        sel_row.addWidget(self.summary_lbl)
        layout.addLayout(sel_row)

        self.table = QTableWidget(len(self._targets), 5)
        self.table.setHorizontalHeaderLabels(["Kill", "Name", "PID", "Type", "Memory (MB)"])
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 44)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        for row, p in enumerate(self._targets):
            chk_item = QTableWidgetItem()
            chk_item.setFlags(
                Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            )
            chk_item.setCheckState(Qt.CheckState.Checked)
            chk_item.setData(Qt.ItemDataRole.UserRole, p.pid)
            self.table.setItem(row, 0, chk_item)

            name_item = QTableWidgetItem(p.name)
            name_item.setToolTip(p.exe_path or p.name)
            self.table.setItem(row, 1, name_item)
            self.table.setItem(row, 2, QTableWidgetItem(str(p.pid)))
            self.table.setItem(row, 3, QTableWidgetItem(p.category))

            mem_item = QTableWidgetItem(f"{p.memory_mb:,.1f} MB")
            mem_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 4, mem_item)

        self.table.itemChanged.connect(self._update_summary)
        layout.addWidget(self.table, 1)

        self.trim_ram_chk = QCheckBox("Also Trim RAM (Empty Working Sets) immediately after killing")
        self.trim_ram_chk.setChecked(trim_default)
        layout.addWidget(self.trim_ram_chk)

        self.stop_services_chk = QCheckBox("Also stop running third-party (non-Windows) background services")
        self.stop_services_chk.setChecked(False)
        layout.addWidget(self.stop_services_chk)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        self.kill_btn = QPushButton("Kill Selected Processes")
        self.kill_btn.setObjectName("KillAllButton")
        self.kill_btn.clicked.connect(self.accept)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(self.kill_btn)
        layout.addLayout(btn_row)

        self._update_summary()

    def _set_checks(self, mode: str) -> None:
        self.table.blockSignals(True)
        for row, p in enumerate(self._targets):
            item = self.table.item(row, 0)
            if not item:
                continue
            if mode == "all":
                item.setCheckState(Qt.CheckState.Checked)
            elif mode == "none":
                item.setCheckState(Qt.CheckState.Unchecked)
            elif mode == "bg":
                item.setCheckState(
                    Qt.CheckState.Checked if p.category == "Background" else Qt.CheckState.Unchecked
                )
        self.table.blockSignals(False)
        self._update_summary()

    def _update_summary(self) -> None:
        count = 0
        mem_mb = 0.0
        for row, p in enumerate(self._targets):
            item = self.table.item(row, 0)
            if item and item.checkState() == Qt.CheckState.Checked:
                count += 1
                mem_mb += p.memory_mb
        ram_str = f"{mem_mb / 1024.0:.2f} GB" if mem_mb >= 1024 else f"{mem_mb:.0f} MB"
        self.summary_lbl.setText(f"Selected: {count} ({ram_str})")
        self.kill_btn.setEnabled(
            count > 0 or self.stop_services_chk.isChecked() or self.trim_ram_chk.isChecked()
        )

    def selected_options(self) -> Tuple[List[int], float, bool, bool]:
        pids: List[int] = []
        mem_mb = 0.0
        for row, p in enumerate(self._targets):
            item = self.table.item(row, 0)
            if item and item.checkState() == Qt.CheckState.Checked:
                pids.append(p.pid)
                mem_mb += p.memory_mb
        return pids, mem_mb, self.stop_services_chk.isChecked(), self.trim_ram_chk.isChecked()
