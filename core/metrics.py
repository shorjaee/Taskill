"""Real-time system performance metrics collector (CPU, Memory, Disk, Network, GPU).

Designed to match Windows Task Manager's Performance metrics with very low overhead.
"""

from __future__ import annotations

import ctypes
import shutil
import subprocess
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Optional

import psutil


class PERFORMANCE_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("CommitTotal", ctypes.c_size_t),
        ("CommitLimit", ctypes.c_size_t),
        ("CommitPeak", ctypes.c_size_t),
        ("PhysicalTotal", ctypes.c_size_t),
        ("PhysicalAvailable", ctypes.c_size_t),
        ("SystemCache", ctypes.c_size_t),
        ("KernelTotal", ctypes.c_size_t),
        ("KernelPaged", ctypes.c_size_t),
        ("KernelNonpaged", ctypes.c_size_t),
        ("PageSize", ctypes.c_size_t),
        ("HandleCount", ctypes.c_ulong),
        ("ProcessCount", ctypes.c_ulong),
        ("ThreadCount", ctypes.c_ulong),
    ]


def _get_win_perf_info() -> Optional[PERFORMANCE_INFORMATION]:
    try:
        pi = PERFORMANCE_INFORMATION()
        pi.cb = ctypes.sizeof(pi)
        if ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(pi), pi.cb):
            return pi
    except Exception:
        pass
    return None


@dataclass
class SystemSnapshot:
    timestamp: float
    cpu_percent: float
    cpu_freq_ghz: float
    cpu_cores: int
    cpu_threads: int

    mem_used_gb: float
    mem_total_gb: float
    mem_available_gb: float
    mem_percent: float
    mem_committed_gb: float
    mem_commit_limit_gb: float
    mem_cached_gb: float
    mem_paged_pool_mb: float
    mem_nonpaged_pool_mb: float

    disk_read_mbps: float
    disk_write_mbps: float
    disk_active_percent: float

    net_send_mbps: float
    net_recv_mbps: float
    net_util_percent: float

    gpu_percent: Optional[float]
    gpu_name: str
    gpu_mem_used_mb: Optional[float] = None
    gpu_mem_total_mb: Optional[float] = None

    process_count: int = 0
    thread_count: int = 0
    handle_count: int = 0


class MetricsCollector:
    """Maintains a 60-sample rolling history for Task Manager-style live charts."""

    HISTORY_LEN = 60

    def __init__(self) -> None:
        self.cpu_history: Deque[float] = deque([0.0] * self.HISTORY_LEN, maxlen=self.HISTORY_LEN)
        self.mem_history: Deque[float] = deque([0.0] * self.HISTORY_LEN, maxlen=self.HISTORY_LEN)
        self.disk_history: Deque[float] = deque([0.0] * self.HISTORY_LEN, maxlen=self.HISTORY_LEN)
        self.net_history: Deque[float] = deque([0.0] * self.HISTORY_LEN, maxlen=self.HISTORY_LEN)
        self.gpu_history: Deque[float] = deque([0.0] * self.HISTORY_LEN, maxlen=self.HISTORY_LEN)

        self._last_time = time.monotonic()
        self._last_disk = psutil.disk_io_counters()
        self._last_net = psutil.net_io_counters()
        psutil.cpu_percent(interval=None)  # prime CPU counter

        self._nvidia_smi = shutil.which("nvidia-smi")
        self._gpu_name = self._detect_gpu_name()
        self._last_gpu_poll = 0.0
        self._cached_gpu_pct: Optional[float] = None
        self._cached_gpu_mem_used: Optional[float] = None
        self._cached_gpu_mem_total: Optional[float] = None

        self._cpu_cores = psutil.cpu_count(logical=False) or 1
        self._cpu_threads = psutil.cpu_count(logical=True) or 1

    def _detect_gpu_name(self) -> str:
        if self._nvidia_smi:
            try:
                out = subprocess.check_output(
                    [self._nvidia_smi, "--query-gpu=name", "--format=csv,noheader"],
                    text=True,
                    timeout=2,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                ).strip()
                if out:
                    return out.splitlines()[0].strip()
            except Exception:
                pass
        return "GPU"

    def _poll_gpu(self, now: float) -> None:
        if not self._nvidia_smi:
            return
        if now - self._last_gpu_poll < 2.0:
            return
        self._last_gpu_poll = now
        try:
            out = subprocess.check_output(
                [
                    self._nvidia_smi,
                    "--query-gpu=utilization.gpu,memory.used,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                text=True,
                timeout=1.5,
                creationflags=subprocess.CREATE_NO_WINDOW,
            ).strip()
            if out:
                parts = [p.strip() for p in out.splitlines()[0].split(",")]
                if len(parts) >= 3:
                    self._cached_gpu_pct = float(parts[0])
                    self._cached_gpu_mem_used = float(parts[1])
                    self._cached_gpu_mem_total = float(parts[2])
        except Exception:
            pass

    def sample(self) -> SystemSnapshot:
        now = time.monotonic()
        dt = max(now - self._last_time, 0.1)
        self._last_time = now

        # CPU
        cpu_pct = psutil.cpu_percent(interval=None)
        try:
            freq = psutil.cpu_freq()
            cpu_ghz = (freq.current / 1000.0) if freq and freq.current else 0.0
        except Exception:
            cpu_ghz = 0.0

        # Memory
        vm = psutil.virtual_memory()
        gb = 1024.0 ** 3
        mb = 1024.0 ** 2
        mem_total_gb = vm.total / gb
        mem_avail_gb = vm.available / gb
        mem_used_gb = (vm.total - vm.available) / gb
        mem_pct = vm.percent

        pi = _get_win_perf_info()
        if pi:
            page = pi.PageSize
            mem_committed_gb = (pi.CommitTotal * page) / gb
            mem_commit_limit_gb = (pi.CommitLimit * page) / gb
            mem_cached_gb = (pi.SystemCache * page) / gb
            mem_paged_mb = (pi.KernelPaged * page) / mb
            mem_nonpaged_mb = (pi.KernelNonpaged * page) / mb
            proc_count = int(pi.ProcessCount)
            thread_count = int(pi.ThreadCount)
            handle_count = int(pi.HandleCount)
        else:
            sm = psutil.swap_memory()
            mem_committed_gb = (vm.used + sm.used) / gb
            mem_commit_limit_gb = (vm.total + sm.total) / gb
            mem_cached_gb = 0.0
            mem_paged_mb = 0.0
            mem_nonpaged_mb = 0.0
            proc_count = len(psutil.pids())
            thread_count = 0
            handle_count = 0

        # Disk I/O
        disk_now = psutil.disk_io_counters()
        disk_read_mbps = 0.0
        disk_write_mbps = 0.0
        disk_active = 0.0
        if disk_now and self._last_disk:
            r_bytes = max(0, disk_now.read_bytes - self._last_disk.read_bytes)
            w_bytes = max(0, disk_now.write_bytes - self._last_disk.write_bytes)
            disk_read_mbps = (r_bytes / dt) / mb
            disk_write_mbps = (w_bytes / dt) / mb
            # Estimate active % from throughput (cap 100% at ~200 MB/s for visual sparkline)
            total_mbps = disk_read_mbps + disk_write_mbps
            disk_active = min(100.0, (total_mbps / 150.0) * 100.0)
        self._last_disk = disk_now

        # Network I/O
        net_now = psutil.net_io_counters()
        net_send_mbps = 0.0
        net_recv_mbps = 0.0
        net_util = 0.0
        if net_now and self._last_net:
            s_bytes = max(0, net_now.bytes_sent - self._last_net.bytes_sent)
            r_bytes = max(0, net_now.bytes_recv - self._last_net.bytes_recv)
            # Megabits per second (Mbps) like Task Manager
            net_send_mbps = (s_bytes * 8.0 / dt) / 1_000_000.0
            net_recv_mbps = (r_bytes * 8.0 / dt) / 1_000_000.0
            net_util = min(100.0, ((net_send_mbps + net_recv_mbps) / 100.0) * 100.0)
        self._last_net = net_now

        # GPU
        self._poll_gpu(now)
        gpu_pct = self._cached_gpu_pct

        self.cpu_history.append(cpu_pct)
        self.mem_history.append(mem_pct)
        self.disk_history.append(disk_active)
        self.net_history.append(net_util)
        self.gpu_history.append(gpu_pct if gpu_pct is not None else 0.0)

        return SystemSnapshot(
            timestamp=now,
            cpu_percent=cpu_pct,
            cpu_freq_ghz=cpu_ghz,
            cpu_cores=self._cpu_cores,
            cpu_threads=self._cpu_threads,
            mem_used_gb=mem_used_gb,
            mem_total_gb=mem_total_gb,
            mem_available_gb=mem_avail_gb,
            mem_percent=mem_pct,
            mem_committed_gb=mem_committed_gb,
            mem_commit_limit_gb=mem_commit_limit_gb,
            mem_cached_gb=mem_cached_gb,
            mem_paged_pool_mb=mem_paged_mb,
            mem_nonpaged_pool_mb=mem_nonpaged_mb,
            disk_read_mbps=disk_read_mbps,
            disk_write_mbps=disk_write_mbps,
            disk_active_percent=disk_active,
            net_send_mbps=net_send_mbps,
            net_recv_mbps=net_recv_mbps,
            net_util_percent=net_util,
            gpu_percent=gpu_pct,
            gpu_name=self._gpu_name,
            gpu_mem_used_mb=self._cached_gpu_mem_used,
            gpu_mem_total_mb=self._cached_gpu_mem_total,
            process_count=proc_count,
            thread_count=thread_count,
            handle_count=handle_count,
        )
