"""
resource_monitor/alerts/engine.py
-----------------------------------
Threshold-based alert engine.

Evaluates each metric snapshot against configured thresholds and
returns a list of Alert objects for any breaches found.
Each alert is independent — the caller decides how to handle it
(log it, print it, send a notification, etc.).
"""

from __future__ import annotations

from datetime import datetime, timezone

from resource_monitor.models import (
    Alert,
    AlertSeverity,
    MetricSnapshot,
    ThresholdConfig,
)


def evaluate(
    snapshot:   MetricSnapshot,
    thresholds: ThresholdConfig,
) -> list[Alert]:
    """
    Check a snapshot against all configured thresholds.

    Returns a list of Alert objects for every threshold that was crossed.
    An empty list means all metrics are within normal bounds.

    Args:
        snapshot:   The metric snapshot to evaluate.
        thresholds: Configured warning and critical levels.

    Returns:
        List of Alert objects (may be empty).
    """
    alerts: list[Alert] = []
    now    = datetime.now(timezone.utc)

    # CPU alerts
    cpu_pct = snapshot.cpu.usage_percent
    if cpu_pct >= thresholds.cpu_critical:
        alerts.append(Alert(
            timestamp=now,
            metric="cpu",
            value=cpu_pct,
            threshold=thresholds.cpu_critical,
            severity=AlertSeverity.CRITICAL,
            message=f"CPU usage critical: {cpu_pct:.1f}% (threshold: {thresholds.cpu_critical}%)",
        ))
    elif cpu_pct >= thresholds.cpu_warning:
        alerts.append(Alert(
            timestamp=now,
            metric="cpu",
            value=cpu_pct,
            threshold=thresholds.cpu_warning,
            severity=AlertSeverity.WARNING,
            message=f"CPU usage high: {cpu_pct:.1f}% (threshold: {thresholds.cpu_warning}%)",
        ))

    # Memory alerts
    mem_pct = snapshot.memory.usage_percent
    if mem_pct >= thresholds.memory_critical:
        alerts.append(Alert(
            timestamp=now,
            metric="memory",
            value=mem_pct,
            threshold=thresholds.memory_critical,
            severity=AlertSeverity.CRITICAL,
            message=f"Memory usage critical: {mem_pct:.1f}% (threshold: {thresholds.memory_critical}%)",
        ))
    elif mem_pct >= thresholds.memory_warning:
        alerts.append(Alert(
            timestamp=now,
            metric="memory",
            value=mem_pct,
            threshold=thresholds.memory_warning,
            severity=AlertSeverity.WARNING,
            message=f"Memory usage high: {mem_pct:.1f}% (threshold: {thresholds.memory_warning}%)",
        ))

    # Swap alerts
    swap_pct = snapshot.memory.swap_percent
    if swap_pct >= thresholds.swap_critical:
        alerts.append(Alert(
            timestamp=now,
            metric="swap",
            value=swap_pct,
            threshold=thresholds.swap_critical,
            severity=AlertSeverity.CRITICAL,
            message=f"Swap usage critical: {swap_pct:.1f}% (threshold: {thresholds.swap_critical}%)",
        ))
    elif swap_pct >= thresholds.swap_warning:
        alerts.append(Alert(
            timestamp=now,
            metric="swap",
            value=swap_pct,
            threshold=thresholds.swap_warning,
            severity=AlertSeverity.WARNING,
            message=f"Swap usage high: {swap_pct:.1f}% (threshold: {thresholds.swap_warning}%)",
        ))

    return alerts
