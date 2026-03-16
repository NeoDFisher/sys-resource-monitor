"""
resource_monitor/collectors/system.py
---------------------------------------
System metric collectors using psutil.

Each collector is a pure function — it takes no state and returns
a typed metric object. This makes them trivially testable by
injecting mock psutil return values.
"""

from __future__ import annotations

from datetime import datetime, timezone

from resource_monitor.models import CpuMetric, MemoryMetric, MetricSnapshot


def collect_cpu() -> CpuMetric:
    """
    Collect a CPU usage snapshot.

    Uses a 0.1s interval for the first call to get a meaningful
    reading rather than 0.0 (which psutil returns for an instantaneous
    measurement with no prior baseline).
    """
    import psutil

    usage       = psutil.cpu_percent(interval=0.1)
    per_core    = psutil.cpu_percent(interval=None, percpu=True)
    load_avg    = psutil.getloadavg()

    return CpuMetric(
        timestamp=datetime.now(timezone.utc),
        usage_percent=usage,
        per_core_percent=list(per_core),
        load_avg_1m=load_avg[0],
        load_avg_5m=load_avg[1],
        load_avg_15m=load_avg[2],
    )


def collect_memory() -> MemoryMetric:
    """Collect a memory usage snapshot including swap."""
    import psutil

    mem  = psutil.virtual_memory()
    swap = psutil.swap_memory()

    return MemoryMetric(
        timestamp=datetime.now(timezone.utc),
        total_bytes=mem.total,
        available_bytes=mem.available,
        used_bytes=mem.used,
        usage_percent=mem.percent,
        swap_total=swap.total,
        swap_used=swap.used,
        swap_percent=swap.percent,
    )


def collect_snapshot() -> MetricSnapshot:
    """Collect all metrics in a single snapshot."""
    now    = datetime.now(timezone.utc)
    cpu    = collect_cpu()
    memory = collect_memory()
    return MetricSnapshot(timestamp=now, cpu=cpu, memory=memory)
