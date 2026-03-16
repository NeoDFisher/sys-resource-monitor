"""
resource_monitor/models.py
---------------------------
Domain models for system metrics and alerts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class AlertSeverity(str, Enum):
    WARNING  = "warning"   # threshold crossed once
    CRITICAL = "critical"  # threshold crossed by a large margin


@dataclass(frozen=True)
class CpuMetric:
    """CPU usage snapshot."""
    timestamp:        datetime
    usage_percent:    float          # overall CPU usage 0–100
    per_core_percent: list[float]    # per-core usage
    load_avg_1m:      float          # 1-minute load average
    load_avg_5m:      float          # 5-minute load average
    load_avg_15m:     float          # 15-minute load average


@dataclass(frozen=True)
class MemoryMetric:
    """Memory usage snapshot."""
    timestamp:      datetime
    total_bytes:    int
    available_bytes: int
    used_bytes:     int
    usage_percent:  float
    swap_total:     int
    swap_used:      int
    swap_percent:   float

    @property
    def total_gb(self) -> float:
        return self.total_bytes / (1024 ** 3)

    @property
    def used_gb(self) -> float:
        return self.used_bytes / (1024 ** 3)

    @property
    def available_gb(self) -> float:
        return self.available_bytes / (1024 ** 3)


@dataclass
class MetricSnapshot:
    """A combined snapshot of all metrics at one point in time."""
    timestamp: datetime
    cpu:       CpuMetric
    memory:    MemoryMetric

    def to_dict(self) -> dict:
        return {
            "timestamp":       self.timestamp.isoformat(),
            "cpu_percent":     self.cpu.usage_percent,
            "cpu_load_1m":     self.cpu.load_avg_1m,
            "cpu_load_5m":     self.cpu.load_avg_5m,
            "cpu_load_15m":    self.cpu.load_avg_15m,
            "mem_percent":     self.memory.usage_percent,
            "mem_used_gb":     round(self.memory.used_gb, 2),
            "mem_total_gb":    round(self.memory.total_gb, 2),
            "mem_available_gb": round(self.memory.available_gb, 2),
            "swap_percent":    self.memory.swap_percent,
        }


@dataclass
class Alert:
    """A threshold breach event."""
    timestamp:  datetime
    metric:     str           # "cpu" or "memory"
    value:      float         # actual measured value
    threshold:  float         # configured threshold
    severity:   AlertSeverity
    message:    str


@dataclass(frozen=True)
class ThresholdConfig:
    """Alert thresholds for each metric."""
    cpu_warning:     float = 80.0
    cpu_critical:    float = 95.0
    memory_warning:  float = 80.0
    memory_critical: float = 95.0
    swap_warning:    float = 50.0
    swap_critical:   float = 80.0
