"""Always-visible Windows Task Manager style Performance Header (Light & Dark Mode)."""

from __future__ import annotations

from typing import List, Optional, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.metrics import MetricsCollector, SystemSnapshot
from ui.styles import get_metric_colors


class SparklineWidget(QWidget):
    """Mini Task Manager-style sparkline thumbnail."""

    def __init__(self, color: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._dark = False
        self._color = QColor(color)
        self._fill = QColor(color)
        self._fill.setAlpha(40)
        self._values: List[float] = [0.0] * 60
        self.setFixedSize(64, 40)

    def set_theme(self, dark: bool, color: str) -> None:
        self._dark = dark
        self._color = QColor(color)
        self._fill = QColor(color)
        self._fill.setAlpha(48 if dark else 35)
        self.update()

    def set_values(self, values: Sequence[float]) -> None:
        self._values = list(values)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()

        bg = QColor("#14141A") if self._dark else QColor("#FFFFFF")
        p.fillRect(0, 0, w, h, bg)

        vals = self._values
        if len(vals) >= 2:
            n = len(vals)
            path = QPainterPath()
            fill_path = QPainterPath()
            for i, v in enumerate(vals):
                x = 1 + (i / (n - 1)) * (w - 2)
                clamped = max(0.0, min(100.0, v))
                y = (h - 2) - (clamped / 100.0) * (h - 4)
                if i == 0:
                    path.moveTo(x, y)
                    fill_path.moveTo(x, h - 1)
                    fill_path.lineTo(x, y)
                else:
                    path.lineTo(x, y)
                    fill_path.lineTo(x, y)
            fill_path.lineTo(w - 1, h - 1)
            fill_path.closeSubpath()

            p.fillPath(fill_path, QBrush(self._fill))
            p.setPen(QPen(self._color, 1.3))
            p.drawPath(path)

        border_col = QColor(self._color)
        border_col.setAlpha(180)
        p.setPen(QPen(border_col, 1))
        p.drawRect(0, 0, w - 1, h - 1)


class MetricCard(QFrame):
    """Clickable mini card (CPU / Memory / Disk / Network / GPU) in Task Manager style."""

    clicked = Signal(str)

    def __init__(self, key: str, title: str, color: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.key = key
        self._selected = False
        self._dark = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(52)
        self.setMinimumWidth(165)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 5, 8, 5)
        layout.setSpacing(8)

        self.spark = SparklineWidget(color, self)
        layout.addWidget(self.spark)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)

        self.title_lbl = QLabel(title)
        self.sub_lbl = QLabel("—")

        text_col.addWidget(self.title_lbl)
        text_col.addWidget(self.sub_lbl)
        text_col.addStretch()
        layout.addLayout(text_col, 1)

        self._apply_style()

    def set_theme(self, dark: bool, color: str) -> None:
        self._dark = dark
        self.spark.set_theme(dark, color)
        self._apply_style()

    def set_selected(self, selected: bool) -> None:
        if self._selected != selected:
            self._selected = selected
            self._apply_style()

    def _apply_style(self) -> None:
        if self._dark:
            self.title_lbl.setStyleSheet("font-weight: 600; font-size: 9.5pt; color: #F2F2F7; background: transparent;")
            self.sub_lbl.setStyleSheet("font-size: 8pt; color: #A6A6B8; background: transparent;")
            if self._selected:
                self.setStyleSheet(
                    "MetricCard { background-color: #2E2B42; border: 1px solid #6D4CC2; border-radius: 3px; }"
                )
            else:
                self.setStyleSheet(
                    "MetricCard { background-color: #1C1C24; border: 1px solid transparent; border-radius: 3px; }"
                    "MetricCard:hover { background-color: #262632; border: 1px solid #3A3A4C; }"
                )
        else:
            self.title_lbl.setStyleSheet("font-weight: 600; font-size: 9.5pt; color: #111111; background: transparent;")
            self.sub_lbl.setStyleSheet("font-size: 8pt; color: #444444; background: transparent;")
            if self._selected:
                self.setStyleSheet(
                    "MetricCard { background-color: #E6E6E6; border: 1px solid #C8C8C8; border-radius: 2px; }"
                )
            else:
                self.setStyleSheet(
                    "MetricCard { background-color: #FFFFFF; border: 1px solid transparent; border-radius: 2px; }"
                    "MetricCard:hover { background-color: #F2F7FB; border: 1px solid #D8E8F5; }"
                )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.key)
        super().mousePressEvent(event)

    def update_card(self, subtitle: str, history: Sequence[float]) -> None:
        self.sub_lbl.setText(subtitle)
        self.spark.set_values(history)


class LiveGridGraph(QWidget):
    """60-second Task Manager Performance grid chart."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._dark = False
        self._color = QColor("#8B12AE")
        self._values: List[float] = [0.0] * 60
        self.setMinimumHeight(105)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_dark_mode(self, dark: bool) -> None:
        self._dark = dark
        self.update()

    def set_data(self, values: Sequence[float], color: str) -> None:
        self._values = list(values)
        self._color = QColor(color)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()

        bg = QColor("#14141A") if self._dark else QColor("#FFFFFF")
        p.fillRect(0, 0, w, h, bg)

        grid_color = QColor(self._color)
        grid_color.setAlpha(45 if self._dark else 42)
        p.setPen(QPen(grid_color, 1))
        for c in range(1, 12):
            x = int(c * w / 12)
            p.drawLine(x, 0, x, h)
        for r in range(1, 5):
            y = int(r * h / 5)
            p.drawLine(0, y, w, y)

        vals = self._values
        if len(vals) >= 2:
            n = len(vals)
            line_path = QPainterPath()
            fill_path = QPainterPath()
            for i, v in enumerate(vals):
                x = 1 + (i / (n - 1)) * (w - 2)
                clamped = max(0.0, min(100.0, v))
                y = (h - 2) - (clamped / 100.0) * (h - 4)
                if i == 0:
                    line_path.moveTo(x, y)
                    fill_path.moveTo(x, h - 1)
                    fill_path.lineTo(x, y)
                else:
                    line_path.lineTo(x, y)
                    fill_path.lineTo(x, y)
            fill_path.lineTo(w - 1, h - 1)
            fill_path.closeSubpath()

            fill_col = QColor(self._color)
            fill_col.setAlpha(48 if self._dark else 32)
            p.fillPath(fill_path, QBrush(fill_col))
            p.setPen(QPen(self._color, 1.8))
            p.drawPath(line_path)

        border_col = QColor(self._color)
        border_col.setAlpha(200)
        p.setPen(QPen(border_col, 1.2))
        p.drawRect(0, 0, w - 1, h - 1)


class MemoryCompositionBar(QWidget):
    """Task Manager-style horizontal Memory composition bar (In Use | Cached | Free)."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._dark = False
        self._in_use_ratio = 0.0
        self._cached_ratio = 0.0
        self.setFixedHeight(16)

    def set_dark_mode(self, dark: bool) -> None:
        self._dark = dark
        self.update()

    def set_ratios(self, in_use_ratio: float, cached_ratio: float) -> None:
        self._in_use_ratio = max(0.0, min(1.0, in_use_ratio))
        self._cached_ratio = max(0.0, min(1.0 - self._in_use_ratio, cached_ratio))
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        w, h = self.width(), self.height()
        bg = QColor("#14141A") if self._dark else QColor("#FFFFFF")
        accent = QColor("#C084FC") if self._dark else QColor("#8B12AE")
        use_fill = QColor("#4A2B6B") if self._dark else QColor("#EBD8F2")
        cache_fill = QColor("#2B1F3A") if self._dark else QColor("#F6EFF9")

        p.fillRect(0, 0, w, h, bg)

        use_w = int(w * self._in_use_ratio)
        cache_w = int(w * self._cached_ratio)

        if use_w > 0:
            p.fillRect(1, 1, use_w, h - 2, use_fill)
            p.setPen(QPen(accent, 1))
            p.drawLine(use_w, 1, use_w, h - 2)

        if cache_w > 0:
            p.fillRect(use_w + 1, 1, cache_w, h - 2, cache_fill)
            p.setPen(QPen(QColor("#8B5CF6" if self._dark else "#C694D6"), 1))
            p.drawLine(use_w + cache_w, 1, use_w + cache_w, h - 2)

        p.setPen(QPen(accent, 1))
        p.drawRect(0, 0, w - 1, h - 1)


class PerformanceHeader(QFrame):
    """Always-visible top performance strip matching Windows Task Manager."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("PerformanceHeader")
        self.setFixedHeight(215)
        self._dark = False
        self._colors = get_metric_colors(False)
        self._active_metric = "memory"
        self._last_snapshot: Optional[SystemSnapshot] = None
        self._collector: Optional[MetricsCollector] = None

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 8, 12, 8)
        root.setSpacing(14)

        left_wrap = QWidget()
        left_wrap.setFixedWidth(375)
        cards_grid = QGridLayout(left_wrap)
        cards_grid.setContentsMargins(0, 0, 0, 0)
        cards_grid.setHorizontalSpacing(6)
        cards_grid.setVerticalSpacing(5)

        self.cards = {
            "cpu": MetricCard("cpu", "CPU", self._colors["cpu"]),
            "memory": MetricCard("memory", "Memory", self._colors["memory"]),
            "disk": MetricCard("disk", "Disk", self._colors["disk"]),
            "network": MetricCard("network", "Network", self._colors["network"]),
            "gpu": MetricCard("gpu", "GPU", self._colors["gpu"]),
        }
        for key, card in self.cards.items():
            card.clicked.connect(self._select_metric)

        cards_grid.addWidget(self.cards["memory"], 0, 0)
        cards_grid.addWidget(self.cards["cpu"], 0, 1)
        cards_grid.addWidget(self.cards["disk"], 1, 0)
        cards_grid.addWidget(self.cards["network"], 1, 1)
        cards_grid.addWidget(self.cards["gpu"], 2, 0, 1, 2)
        cards_grid.setRowStretch(3, 1)

        self.cards["memory"].set_selected(True)
        root.addWidget(left_wrap)

        self.divider = QFrame()
        self.divider.setFrameShape(QFrame.Shape.VLine)
        root.addWidget(self.divider)

        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(4)

        hdr = QHBoxLayout()
        hdr.setContentsMargins(0, 0, 0, 0)
        hdr.setSpacing(10)

        self.metric_title = QLabel("Memory")
        hdr.addWidget(self.metric_title)

        self.metric_subtitle = QLabel("Live 60-second usage")
        hdr.addWidget(self.metric_subtitle)

        hdr.addStretch()

        self.freed_badge = QLabel("")
        self.freed_badge.setObjectName("FreedBadge")
        self.freed_badge.setVisible(False)
        hdr.addWidget(self.freed_badge)

        self.metric_total_lbl = QLabel("")
        hdr.addWidget(self.metric_total_lbl)

        right_col.addLayout(hdr)

        self.main_graph = LiveGridGraph()
        right_col.addWidget(self.main_graph, 1)

        self.mem_comp_bar = MemoryCompositionBar()
        right_col.addWidget(self.mem_comp_bar)

        stats_row = QHBoxLayout()
        stats_row.setContentsMargins(0, 2, 0, 0)
        stats_row.setSpacing(18)

        self.stat_labels: List[tuple[QLabel, QLabel]] = []
        for _ in range(5):
            box = QVBoxLayout()
            box.setContentsMargins(0, 0, 0, 0)
            box.setSpacing(0)
            k_lbl = QLabel("")
            v_lbl = QLabel("")
            box.addWidget(k_lbl)
            box.addWidget(v_lbl)
            stats_row.addLayout(box)
            self.stat_labels.append((k_lbl, v_lbl))
        stats_row.addStretch()
        right_col.addLayout(stats_row)

        root.addLayout(right_col, 1)
        self.set_dark_mode(False)

    def set_dark_mode(self, dark: bool) -> None:
        self._dark = dark
        self._colors = get_metric_colors(dark)
        for key, card in self.cards.items():
            card.set_theme(dark, self._colors[key])
        self.main_graph.set_dark_mode(dark)
        self.mem_comp_bar.set_dark_mode(dark)

        if dark:
            self.divider.setStyleSheet("color: #32323E;")
            self.metric_title.setStyleSheet("font-size: 14pt; font-weight: 400; color: #F5F5FA;")
            self.metric_subtitle.setStyleSheet("font-size: 8.5pt; color: #9E9EB0;")
            self.metric_total_lbl.setStyleSheet("font-size: 11.5pt; font-weight: 400; color: #E2E2EC;")
            for k_lbl, v_lbl in self.stat_labels:
                k_lbl.setStyleSheet("font-size: 7.5pt; color: #9A9AAC;")
                v_lbl.setStyleSheet("font-size: 10pt; font-weight: 600; color: #F4F4FA;")
        else:
            self.divider.setStyleSheet("color: #E2E2E2;")
            self.metric_title.setStyleSheet("font-size: 14pt; font-weight: 400; color: #111111;")
            self.metric_subtitle.setStyleSheet("font-size: 8.5pt; color: #666666;")
            self.metric_total_lbl.setStyleSheet("font-size: 11.5pt; font-weight: 400; color: #222222;")
            for k_lbl, v_lbl in self.stat_labels:
                k_lbl.setStyleSheet("font-size: 7.5pt; color: #666666;")
                v_lbl.setStyleSheet("font-size: 10pt; font-weight: 600; color: #111111;")

        if self._last_snapshot and self._collector:
            self._render_main_graph(self._last_snapshot, self._collector)

    def _select_metric(self, key: str) -> None:
        self._active_metric = key
        for k, card in self.cards.items():
            card.set_selected(k == key)
        if self._last_snapshot and self._collector:
            self._render_main_graph(self._last_snapshot, self._collector)

    def show_ram_freed(self, freed_mb: float, count: int, action: str = "killed") -> None:
        if freed_mb >= 1024:
            ram_txt = f"{freed_mb / 1024.0:.2f} GB"
        else:
            ram_txt = f"{freed_mb:.0f} MB"

        if action == "trimmed":
            txt = f"↓ Trimmed {ram_txt} RAM ({count} processes)"
        elif action == "boost":
            txt = f"🎮 Boost Freed {ram_txt} RAM ({count} killed)"
        elif freed_mb > 0:
            txt = f"↓ Freed {ram_txt} RAM ({count} killed)"
        else:
            txt = f"✓ Killed {count} process(es)"
        self.freed_badge.setText(txt)
        self.freed_badge.setVisible(True)

    def update_metrics(self, snap: SystemSnapshot, collector: MetricsCollector) -> None:
        self._last_snapshot = snap
        self._collector = collector

        self.cards["cpu"].update_card(
            f"{snap.cpu_percent:.0f}%  {snap.cpu_freq_ghz:.2f} GHz",
            collector.cpu_history,
        )
        self.cards["memory"].update_card(
            f"{snap.mem_used_gb:.1f}/{snap.mem_total_gb:.1f} GB ({snap.mem_percent:.0f}%)",
            collector.mem_history,
        )
        self.cards["disk"].update_card(
            f"{snap.disk_active_percent:.0f}%  R:{snap.disk_read_mbps:.1f} W:{snap.disk_write_mbps:.1f} MB/s",
            collector.disk_history,
        )
        self.cards["network"].update_card(
            f"S:{snap.net_send_mbps:.1f} R:{snap.net_recv_mbps:.1f} Mbps",
            collector.net_history,
        )
        if snap.gpu_percent is not None:
            self.cards["gpu"].title_lbl.setText(f"GPU  ({snap.gpu_name[:34]})")
            self.cards["gpu"].update_card(f"{snap.gpu_percent:.0f}%", collector.gpu_history)
        else:
            self.cards["gpu"].title_lbl.setText("GPU")
            self.cards["gpu"].update_card("N/A", collector.gpu_history)

        self._render_main_graph(snap, collector)

    def _set_stats(self, pairs: List[tuple[str, str]]) -> None:
        for idx, (k_lbl, v_lbl) in enumerate(self.stat_labels):
            if idx < len(pairs):
                k_lbl.setText(pairs[idx][0])
                v_lbl.setText(pairs[idx][1])
                k_lbl.setVisible(True)
                v_lbl.setVisible(True)
            else:
                k_lbl.setVisible(False)
                v_lbl.setVisible(False)

    def _render_main_graph(self, snap: SystemSnapshot, collector: MetricsCollector) -> None:
        m = self._active_metric
        self.mem_comp_bar.setVisible(m == "memory")

        if m == "memory":
            self.metric_title.setText("Memory")
            self.metric_subtitle.setText(f"Memory usage ({snap.mem_percent:.1f}%) — 60 seconds")
            self.metric_total_lbl.setText(f"{snap.mem_total_gb:.1f} GB")
            self.main_graph.set_data(collector.mem_history, self._colors["memory"])
            in_use_r = snap.mem_used_gb / max(snap.mem_total_gb, 0.1)
            cached_r = snap.mem_cached_gb / max(snap.mem_total_gb, 0.1)
            self.mem_comp_bar.set_ratios(in_use_r, cached_r)
            self._set_stats([
                ("In use", f"{snap.mem_used_gb:.2f} GB"),
                ("Available", f"{snap.mem_available_gb:.2f} GB"),
                ("Committed", f"{snap.mem_committed_gb:.1f}/{snap.mem_commit_limit_gb:.1f} GB"),
                ("Cached", f"{snap.mem_cached_gb:.1f} GB"),
                ("Processes", f"{snap.process_count}"),
            ])
        elif m == "cpu":
            self.metric_title.setText("CPU")
            self.metric_subtitle.setText("% Utilization — 60 seconds")
            self.metric_total_lbl.setText(f"{snap.cpu_cores} Cores / {snap.cpu_threads} Threads")
            self.main_graph.set_data(collector.cpu_history, self._colors["cpu"])
            self._set_stats([
                ("Utilization", f"{snap.cpu_percent:.1f}%"),
                ("Speed", f"{snap.cpu_freq_ghz:.2f} GHz"),
                ("Processes", f"{snap.process_count}"),
                ("Threads", f"{snap.thread_count}"),
                ("Handles", f"{snap.handle_count}"),
            ])
        elif m == "disk":
            self.metric_title.setText("Disk")
            self.metric_subtitle.setText("Active time & throughput — 60 seconds")
            self.metric_total_lbl.setText("System Storage")
            self.main_graph.set_data(collector.disk_history, self._colors["disk"])
            self._set_stats([
                ("Active time", f"{snap.disk_active_percent:.0f}%"),
                ("Read speed", f"{snap.disk_read_mbps:.2f} MB/s"),
                ("Write speed", f"{snap.disk_write_mbps:.2f} MB/s"),
            ])
        elif m == "network":
            self.metric_title.setText("Network")
            self.metric_subtitle.setText("Throughput — 60 seconds")
            self.metric_total_lbl.setText("Active Adapter")
            self.main_graph.set_data(collector.net_history, self._colors["network"])
            self._set_stats([
                ("Send", f"{snap.net_send_mbps:.2f} Mbps"),
                ("Receive", f"{snap.net_recv_mbps:.2f} Mbps"),
            ])
        elif m == "gpu":
            self.metric_title.setText("GPU")
            self.metric_subtitle.setText("3D Utilization — 60 seconds")
            self.metric_total_lbl.setText(snap.gpu_name)
            self.main_graph.set_data(collector.gpu_history, self._colors["gpu"])
            if snap.gpu_percent is not None:
                vram = (
                    f"{snap.gpu_mem_used_mb:.0f} / {snap.gpu_mem_total_mb:.0f} MB"
                    if snap.gpu_mem_used_mb is not None and snap.gpu_mem_total_mb is not None
                    else "N/A"
                )
                self._set_stats([
                    ("Utilization", f"{snap.gpu_percent:.0f}%"),
                    ("Dedicated GPU Memory", vram),
                ])
            else:
                self._set_stats([
                    ("Status", "NVIDIA GPU telemetry not detected"),
                ])
