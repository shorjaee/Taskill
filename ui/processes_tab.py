"""Processes tab with Task Manager-style App Grouping (QTreeWidget) & Light/Dark themes."""

from __future__ import annotations

import os
import subprocess
from collections import defaultdict
from typing import Dict, List, Optional, Set, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont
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
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.config import AppConfig
from core.processes import ProcessInfo, ProcessManager
from ui.styles import (
    DARK_HEAT_HIGH,
    DARK_HEAT_LOW,
    DARK_HEAT_MED,
    HEAT_HIGH,
    HEAT_LOW,
    HEAT_MED,
)

ROLE_TYPE = Qt.ItemDataRole.UserRole          # "group" or "proc"
ROLE_KEY = Qt.ItemDataRole.UserRole + 1       # group name (str) or pid (int)
ROLE_SORT = Qt.ItemDataRole.UserRole + 2      # numeric sort key per column


class SortableTreeItem(QTreeWidgetItem):
    """QTreeWidgetItem with numeric sorting for PID, CPU %, Memory, Threads."""

    def __lt__(self, other: QTreeWidgetItem) -> bool:
        tree = self.treeWidget()
        col = tree.sortColumn() if tree else 0
        v1 = self.data(col, ROLE_SORT)
        v2 = other.data(col, ROLE_SORT)
        if v1 is not None and v2 is not None:
            return float(v1) < float(v2)
        return self.text(col).lower() < other.text(col).lower()


class ProcessesTab(QWidget):
    process_killed = Signal(float, int)  # (freed_mb_estimate, count)
    status_message = Signal(str)

    def __init__(self, proc_mgr: ProcessManager, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self.proc_mgr = proc_mgr
        self.config = config
        self._dark = config.theme == "dark"
        self._all_processes: List[ProcessInfo] = []
        self._pid_map: Dict[int, ProcessInfo] = {}
        self._group_map: Dict[str, List[ProcessInfo]] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(8)

        # Controls bar
        bar = QHBoxLayout()
        bar.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search processes by name, PID, or path...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._render_tree)
        bar.addWidget(self.search_input, 2)

        self.filter_combo = QComboBox()
        self.filter_combo.addItems([
            "Non-Windows (Killable)",
            "All Processes",
            "Background Only (Non-Windows)",
            "Apps Only (Visible Window)",
            "Windows System Only",
            "Protected (Whitelisted)",
        ])
        self.filter_combo.currentIndexChanged.connect(self._render_tree)
        bar.addWidget(self.filter_combo)

        self.group_chk = QCheckBox("Group by App")
        self.group_chk.setChecked(self.config.group_processes)
        self.group_chk.setToolTip("Combine multiple processes of the same app (e.g. Chrome) into one expandable row")
        self.group_chk.stateChanged.connect(self._on_group_toggled)
        bar.addWidget(self.group_chk)

        self.count_lbl = QLabel("")
        self.count_lbl.setStyleSheet("color: #777788; font-size: 8.5pt; padding: 0 4px;")
        bar.addWidget(self.count_lbl)

        bar.addStretch()

        self.end_task_btn = QPushButton("End Task")
        self.end_task_btn.setObjectName("EndTaskButton")
        self.end_task_btn.clicked.connect(self._end_selected_task)
        bar.addWidget(self.end_task_btn)

        self.protect_btn = QPushButton("Protect")
        self.protect_btn.setToolTip("Exclude selected app from 'Kill All' & 'Gaming Boost'")
        self.protect_btn.clicked.connect(self._toggle_protect_selected)
        bar.addWidget(self.protect_btn)

        layout.addLayout(bar)

        # Processes Tree (supports both Grouped and Flat modes)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(8)
        self.tree.setHeaderLabels([
            "Name", "PID", "Category", "Status", "CPU %", "Memory", "Threads", "Path"
        ])
        self.tree.setAlternatingRowColors(True)
        self.tree.setRootIsDecorated(self.config.group_processes)
        self.tree.setUniformRowHeights(True)
        self.tree.setSortingEnabled(True)
        self.tree.setSelectionMode(QTreeWidget.SelectionMode.SingleSelection)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._open_context_menu)

        hdr = self.tree.header()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        self.tree.setColumnWidth(0, 240)
        self.tree.sortByColumn(5, Qt.SortOrder.DescendingOrder)

        layout.addWidget(self.tree, 1)

    def set_dark_mode(self, dark: bool) -> None:
        self._dark = dark
        self._render_tree()

    def _on_group_toggled(self) -> None:
        grouped = self.group_chk.isChecked()
        self.config.group_processes = grouped
        self.tree.setRootIsDecorated(grouped)
        self._render_tree()

    def update_processes(self, processes: List[ProcessInfo]) -> None:
        self._all_processes = processes
        self._pid_map = {p.pid: p for p in processes}
        self._render_tree()

    def get_killable_processes(self) -> List[ProcessInfo]:
        return [p for p in self._all_processes if p.killable_by_kill_all]

    def _filtered_processes(self) -> List[ProcessInfo]:
        q = self.search_input.text().strip().lower()
        mode = self.filter_combo.currentIndex()
        out: List[ProcessInfo] = []

        for p in self._all_processes:
            if mode == 0 and not p.killable_by_kill_all:
                continue
            elif mode == 2 and (not p.killable_by_kill_all or p.has_window):
                continue
            elif mode == 3 and not p.has_window:
                continue
            elif mode == 4 and not p.is_windows:
                continue
            elif mode == 5 and not p.is_protected:
                continue

            if q:
                if (
                    q not in p.name.lower()
                    and q not in str(p.pid)
                    and q not in p.exe_path.lower()
                    and q not in p.category.lower()
                ):
                    continue
            out.append(p)
        return out

    def _heat_brush(self, value: float, low: float, med: float, high: float) -> Optional[QBrush]:
        if self._dark:
            if value >= high:
                return QBrush(QColor(DARK_HEAT_HIGH))
            if value >= med:
                return QBrush(QColor(DARK_HEAT_MED))
            if value >= low:
                return QBrush(QColor(DARK_HEAT_LOW))
            return None
        if value >= high:
            return QBrush(QColor(HEAT_HIGH))
        if value >= med:
            return QBrush(QColor(HEAT_MED))
        if value >= low:
            return QBrush(QColor(HEAT_LOW))
        return None

    def _category_color(self, category: str) -> QColor:
        if self._dark:
            if category == "Windows System":
                return QColor("#8E8EA0")
            if category == "Protected":
                return QColor("#4ADE80")
            if category == "Background":
                return QColor("#C084FC")
            if category == "App":
                return QColor("#38BDF8")
            return QColor("#A0A0B0")
        if category == "Windows System":
            return QColor("#666666")
        if category == "Protected":
            return QColor("#137333")
        if category == "Background":
            return QColor("#8B12AE")
        if category == "App":
            return QColor("#117DBB")
        return QColor("#555555")

    def _make_proc_item(self, p: ProcessInfo) -> SortableTreeItem:
        item = SortableTreeItem()
        item.setData(0, ROLE_TYPE, "proc")
        item.setData(0, ROLE_KEY, p.pid)

        item.setText(0, p.name)
        item.setToolTip(0, p.exe_path or p.name)
        if p.is_windows or p.is_self:
            item.setForeground(0, QBrush(QColor("#8A8A98" if self._dark else "#5F6368")))
        elif p.is_protected:
            item.setForeground(0, QBrush(QColor("#4ADE80" if self._dark else "#137333")))

        item.setText(1, str(p.pid))
        item.setData(1, ROLE_SORT, float(p.pid))
        item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        item.setText(2, p.category)
        item.setForeground(2, QBrush(self._category_color(p.category)))

        item.setText(3, p.status)

        item.setText(4, f"{p.cpu_percent:.1f}%")
        item.setData(4, ROLE_SORT, p.cpu_percent)
        item.setTextAlignment(4, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        cpu_bg = self._heat_brush(p.cpu_percent, 2.0, 10.0, 25.0)
        if cpu_bg:
            item.setBackground(4, cpu_bg)

        item.setText(5, f"{p.memory_mb:,.1f} MB")
        item.setData(5, ROLE_SORT, p.memory_mb)
        item.setTextAlignment(5, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        mem_bg = self._heat_brush(p.memory_mb, 50.0, 150.0, 500.0)
        if mem_bg:
            item.setBackground(5, mem_bg)

        item.setText(6, str(p.threads))
        item.setData(6, ROLE_SORT, float(p.threads))
        item.setTextAlignment(6, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        item.setText(7, p.exe_path)
        item.setForeground(7, QBrush(QColor("#8A8A9A" if self._dark else "#666666")))
        return item

    def _render_tree(self) -> None:
        # Preserve selection, expanded groups, and scroll position
        prev_sel: Optional[Tuple[str, object]] = None
        cur = self.tree.currentItem()
        if cur:
            prev_sel = (cur.data(0, ROLE_TYPE), cur.data(0, ROLE_KEY))

        expanded_groups: Set[str] = set()
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            if top and top.isExpanded() and top.data(0, ROLE_TYPE) == "group":
                expanded_groups.add(str(top.data(0, ROLE_KEY)))

        vscroll = self.tree.verticalScrollBar().value()
        sort_col = self.tree.sortColumn()
        sort_order = self.tree.header().sortIndicatorOrder()

        rows = self._filtered_processes()
        total_ram = sum(p.memory_mb for p in rows)
        ram_str = f"{total_ram / 1024.0:.2f} GB" if total_ram >= 1024 else f"{total_ram:.0f} MB"

        grouped = self.group_chk.isChecked()
        self._group_map.clear()

        self.tree.setSortingEnabled(False)
        self.tree.clear()

        if grouped:
            buckets: Dict[str, List[ProcessInfo]] = defaultdict(list)
            for p in rows:
                buckets[p.name.lower()].append(p)

            self.count_lbl.setText(f"Showing {len(buckets)} apps / {len(rows)} procs ({ram_str})")
            bold_font = QFont()
            bold_font.setBold(True)

            for key, plist in buckets.items():
                self._group_map[key] = plist
                if len(plist) == 1:
                    self.tree.addTopLevelItem(self._make_proc_item(plist[0]))
                    continue

                # Multi-process app group row
                rep = plist[0]
                tot_cpu = sum(x.cpu_percent for x in plist)
                tot_mem = sum(x.memory_mb for x in plist)
                tot_thr = sum(x.threads for x in plist)
                any_app = any(x.has_window for x in plist)
                cat = (
                    rep.category
                    if rep.is_windows or rep.is_protected or rep.is_self
                    else ("App" if any_app else "Background")
                )

                grp = SortableTreeItem()
                grp.setData(0, ROLE_TYPE, "group")
                grp.setData(0, ROLE_KEY, key)
                grp.setText(0, f"{rep.name}  ({len(plist)})")
                grp.setFont(0, bold_font)
                grp.setToolTip(0, rep.exe_path or rep.name)
                if rep.is_protected:
                    grp.setForeground(0, QBrush(QColor("#4ADE80" if self._dark else "#137333")))

                grp.setText(1, f"{len(plist)} PIDs")
                grp.setData(1, ROLE_SORT, float(rep.pid))
                grp.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

                grp.setText(2, cat)
                grp.setForeground(2, QBrush(self._category_color(cat)))
                grp.setText(3, "Running")

                grp.setText(4, f"{tot_cpu:.1f}%")
                grp.setData(4, ROLE_SORT, tot_cpu)
                grp.setTextAlignment(4, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                cpu_bg = self._heat_brush(tot_cpu, 2.0, 10.0, 25.0)
                if cpu_bg:
                    grp.setBackground(4, cpu_bg)

                grp.setText(5, f"{tot_mem:,.1f} MB")
                grp.setData(5, ROLE_SORT, tot_mem)
                grp.setTextAlignment(5, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                mem_bg = self._heat_brush(tot_mem, 80.0, 250.0, 600.0)
                if mem_bg:
                    grp.setBackground(5, mem_bg)

                grp.setText(6, str(tot_thr))
                grp.setData(6, ROLE_SORT, float(tot_thr))
                grp.setTextAlignment(6, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

                grp.setText(7, rep.exe_path)
                grp.setForeground(7, QBrush(QColor("#8A8A9A" if self._dark else "#666666")))

                for child_p in sorted(plist, key=lambda x: x.memory_mb, reverse=True):
                    grp.addChild(self._make_proc_item(child_p))

                self.tree.addTopLevelItem(grp)
                if key in expanded_groups:
                    grp.setExpanded(True)
        else:
            self.count_lbl.setText(f"Showing {len(rows)} processes ({ram_str})")
            for p in rows:
                self.tree.addTopLevelItem(self._make_proc_item(p))

        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(sort_col, sort_order)

        # Restore selection
        if prev_sel is not None:
            want_type, want_key = prev_sel
            for i in range(self.tree.topLevelItemCount()):
                top = self.tree.topLevelItem(i)
                if top.data(0, ROLE_TYPE) == want_type and top.data(0, ROLE_KEY) == want_key:
                    self.tree.setCurrentItem(top)
                    break
                for j in range(top.childCount()):
                    ch = top.child(j)
                    if ch.data(0, ROLE_TYPE) == want_type and ch.data(0, ROLE_KEY) == want_key:
                        self.tree.setCurrentItem(ch)
                        break

        self.tree.verticalScrollBar().setValue(vscroll)

    def _selected_targets(self) -> Tuple[List[ProcessInfo], str]:
        """Return (list of ProcessInfo for selected row/group, display_label)."""
        item = self.tree.currentItem()
        if not item:
            return [], ""
        rtype = item.data(0, ROLE_TYPE)
        rkey = item.data(0, ROLE_KEY)
        if rtype == "group":
            plist = self._group_map.get(str(rkey), [])
            label = f"{plist[0].name} ({len(plist)} processes)" if plist else str(rkey)
            return plist, label
        p = self._pid_map.get(int(rkey))
        return ([p], p.name) if p else ([], "")

    def _end_selected_task(self, include_children: bool = False) -> None:
        targets, label = self._selected_targets()
        if not targets:
            return

        if any(p.is_self for p in targets):
            QMessageBox.information(self, "Protected", "TaskIill cannot terminate itself.")
            return

        if any(p.is_windows for p in targets):
            reply = QMessageBox.warning(
                self,
                "Windows System Process",
                f"'{label}' is a Windows system process.\n"
                "Ending it may cause system instability or a crash.\n\nAre you sure?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        est_mb = sum(p.memory_mb for p in targets)
        if len(targets) == 1:
            ok, msg = self.proc_mgr.kill_process(targets[0].pid, include_children=include_children)
            self.status_message.emit(msg)
            if ok:
                self.process_killed.emit(est_mb, 1)
            else:
                QMessageBox.warning(self, "End Task Failed", msg)
        else:
            killed, failed, errors = self.proc_mgr.kill_pids([p.pid for p in targets])
            msg = f"Terminated {killed} process(es) in {label}."
            if failed:
                msg += f" ({failed} denied)"
            self.status_message.emit(msg)
            if killed > 0:
                self.process_killed.emit(est_mb, killed)
            elif errors:
                QMessageBox.warning(self, "End Task Failed", "\n".join(errors[:6]))

    def _toggle_protect_selected(self) -> None:
        targets, _ = self._selected_targets()
        if not targets:
            return
        p = targets[0]
        if p.is_windows or p.is_self:
            return
        now_protected = self.config.toggle_protected(p.name)
        state = "Protected (excluded from Kill All & Gaming Boost)" if now_protected else "Unprotected"
        self.status_message.emit(f"{p.name}: {state}")

    def _open_file_location(self, exe_path: str) -> None:
        if exe_path and os.path.exists(exe_path):
            subprocess.Popen(["explorer.exe", f"/select,{exe_path}"])
        else:
            QMessageBox.information(self, "Location Unavailable", "Executable path is not accessible.")

    def _open_context_menu(self, pos) -> None:
        targets, label = self._selected_targets()
        if not targets:
            return
        p = targets[0]
        menu = QMenu(self)
        act_end = menu.addAction(f"End Task — {label}")
        act_tree = menu.addAction("End Process Tree") if len(targets) == 1 else None
        menu.addSeparator()
        prot_label = (
            "Remove Protection"
            if self.config.is_explicitly_protected(p.name)
            else f"Protect '{p.name}' (Exclude from Kill All)"
        )
        act_prot = menu.addAction(prot_label)
        act_prot.setEnabled(not (p.is_windows or p.is_self))
        act_loc = menu.addAction("Open File Location")
        act_loc.setEnabled(bool(p.exe_path))

        chosen = menu.exec(self.tree.viewport().mapToGlobal(pos))
        if chosen == act_end:
            self._end_selected_task(include_children=False)
        elif act_tree and chosen == act_tree:
            self._end_selected_task(include_children=True)
        elif chosen == act_prot:
            self._toggle_protect_selected()
        elif chosen == act_loc:
            self._open_file_location(p.exe_path)
