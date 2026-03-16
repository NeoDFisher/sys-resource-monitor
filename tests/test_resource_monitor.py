"""
tests/test_resource_monitor.py
--------------------------------
Tests for collectors, alert engine, and exporters.

All psutil calls are mocked — tests run on any platform
without needing real system metrics.
"""

from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from resource_monitor.alerts.engine import evaluate
from resource_monitor.exporters.writers import CsvWriter, LogWriter
from resource_monitor.models import (
    Alert,
    AlertSeverity,
    CpuMetric,
    MemoryMetric,
    MetricSnapshot,
    ThresholdConfig,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def make_cpu(usage: float = 50.0, load: float = 1.0) -> CpuMetric:
    return CpuMetric(
        timestamp=datetime.now(timezone.utc),
        usage_percent=usage,
        per_core_percent=[usage],
        load_avg_1m=load,
        load_avg_5m=load,
        load_avg_15m=load,
    )


def make_memory(usage: float = 50.0, swap: float = 10.0) -> MemoryMetric:
    total = 8 * 1024 ** 3  # 8 GB
    used  = int(total * usage / 100)
    return MemoryMetric(
        timestamp=datetime.now(timezone.utc),
        total_bytes=total,
        available_bytes=total - used,
        used_bytes=used,
        usage_percent=usage,
        swap_total=4 * 1024 ** 3,
        swap_used=int(4 * 1024 ** 3 * swap / 100),
        swap_percent=swap,
    )


def make_snapshot(cpu_pct: float = 50.0, mem_pct: float = 50.0, swap_pct: float = 10.0) -> MetricSnapshot:
    return MetricSnapshot(
        timestamp=datetime.now(timezone.utc),
        cpu=make_cpu(cpu_pct),
        memory=make_memory(mem_pct, swap_pct),
    )


# ---------------------------------------------------------------------------
# Collector tests (mocked psutil)
# ---------------------------------------------------------------------------

class TestCollectors:
    def test_collect_cpu_returns_cpu_metric(self):
        with patch("psutil.cpu_percent", side_effect=[42.5, [42.5]]), \
             patch("psutil.getloadavg", return_value=(1.2, 0.8, 0.5)):
            from resource_monitor.collectors.system import collect_cpu
            metric = collect_cpu()
            assert metric.usage_percent == 42.5
            assert metric.load_avg_1m   == 1.2

    def test_collect_memory_returns_memory_metric(self):
        mock_mem  = MagicMock()
        mock_mem.total     = 8 * 1024 ** 3
        mock_mem.available = 4 * 1024 ** 3
        mock_mem.used      = 4 * 1024 ** 3
        mock_mem.percent   = 50.0
        mock_swap = MagicMock()
        mock_swap.total   = 2 * 1024 ** 3
        mock_swap.used    = 0
        mock_swap.percent = 0.0

        with patch("psutil.virtual_memory", return_value=mock_mem), \
             patch("psutil.swap_memory", return_value=mock_swap):
            from resource_monitor.collectors.system import collect_memory
            metric = collect_memory()
            assert metric.usage_percent == 50.0
            assert metric.total_gb == pytest.approx(8.0, rel=0.01)

    def test_memory_gb_properties(self):
        mem = make_memory(usage=75.0)
        assert mem.total_gb     == pytest.approx(8.0, rel=0.01)
        assert mem.used_gb      == pytest.approx(6.0, rel=0.01)
        assert mem.available_gb == pytest.approx(2.0, rel=0.01)


# ---------------------------------------------------------------------------
# Alert engine tests
# ---------------------------------------------------------------------------

class TestAlertEngine:
    def test_no_alerts_when_below_thresholds(self):
        snapshot   = make_snapshot(cpu_pct=50.0, mem_pct=60.0)
        thresholds = ThresholdConfig()
        alerts     = evaluate(snapshot, thresholds)
        assert alerts == []

    def test_cpu_warning_alert(self):
        snapshot   = make_snapshot(cpu_pct=85.0)
        thresholds = ThresholdConfig(cpu_warning=80.0, cpu_critical=95.0)
        alerts     = evaluate(snapshot, thresholds)
        cpu_alerts = [a for a in alerts if a.metric == "cpu"]
        assert len(cpu_alerts) == 1
        assert cpu_alerts[0].severity == AlertSeverity.WARNING

    def test_cpu_critical_alert(self):
        snapshot   = make_snapshot(cpu_pct=97.0)
        thresholds = ThresholdConfig(cpu_critical=95.0)
        alerts     = evaluate(snapshot, thresholds)
        cpu_alerts = [a for a in alerts if a.metric == "cpu"]
        assert len(cpu_alerts) == 1
        assert cpu_alerts[0].severity == AlertSeverity.CRITICAL

    def test_memory_warning_alert(self):
        snapshot   = make_snapshot(mem_pct=85.0)
        thresholds = ThresholdConfig(memory_warning=80.0)
        alerts     = evaluate(snapshot, thresholds)
        mem_alerts = [a for a in alerts if a.metric == "memory"]
        assert len(mem_alerts) == 1
        assert mem_alerts[0].severity == AlertSeverity.WARNING

    def test_memory_critical_alert(self):
        snapshot   = make_snapshot(mem_pct=96.0)
        thresholds = ThresholdConfig(memory_critical=95.0)
        alerts     = evaluate(snapshot, thresholds)
        mem_alerts = [a for a in alerts if a.metric == "memory"]
        assert len(mem_alerts) == 1
        assert mem_alerts[0].severity == AlertSeverity.CRITICAL

    def test_swap_warning_alert(self):
        snapshot   = make_snapshot(swap_pct=60.0)
        thresholds = ThresholdConfig(swap_warning=50.0)
        alerts     = evaluate(snapshot, thresholds)
        swap_alerts = [a for a in alerts if a.metric == "swap"]
        assert len(swap_alerts) == 1
        assert swap_alerts[0].severity == AlertSeverity.WARNING

    def test_multiple_alerts_at_once(self):
        snapshot   = make_snapshot(cpu_pct=90.0, mem_pct=90.0, swap_pct=60.0)
        thresholds = ThresholdConfig(
            cpu_warning=80.0, memory_warning=80.0, swap_warning=50.0
        )
        alerts = evaluate(snapshot, thresholds)
        assert len(alerts) == 3

    def test_alert_message_contains_value(self):
        snapshot   = make_snapshot(cpu_pct=88.5)
        thresholds = ThresholdConfig(cpu_warning=80.0)
        alerts     = evaluate(snapshot, thresholds)
        assert "88.5" in alerts[0].message

    def test_critical_not_duplicated_as_warning(self):
        # Critical threshold crossed — should NOT also raise a warning
        snapshot   = make_snapshot(cpu_pct=97.0)
        thresholds = ThresholdConfig(cpu_warning=80.0, cpu_critical=95.0)
        alerts     = evaluate(snapshot, thresholds)
        cpu_alerts = [a for a in alerts if a.metric == "cpu"]
        assert len(cpu_alerts) == 1
        assert cpu_alerts[0].severity == AlertSeverity.CRITICAL


# ---------------------------------------------------------------------------
# Exporter tests
# ---------------------------------------------------------------------------

class TestCsvWriter:
    def test_creates_file_with_header(self, tmp_path):
        path   = tmp_path / "metrics.csv"
        writer = CsvWriter(path)
        assert path.exists()
        with path.open() as f:
            header = f.readline().strip()
        assert "timestamp" in header
        assert "cpu_percent" in header

    def test_writes_snapshot_row(self, tmp_path):
        path     = tmp_path / "metrics.csv"
        writer   = CsvWriter(path)
        snapshot = make_snapshot(cpu_pct=42.5, mem_pct=65.0)
        writer.write_snapshot(snapshot)
        with path.open() as f:
            reader = list(csv.DictReader(f))
        assert len(reader) == 1
        assert float(reader[0]["cpu_percent"]) == pytest.approx(42.5)
        assert float(reader[0]["mem_percent"])  == pytest.approx(65.0)

    def test_appends_multiple_rows(self, tmp_path):
        path   = tmp_path / "metrics.csv"
        writer = CsvWriter(path)
        writer.write_snapshot(make_snapshot(cpu_pct=10.0))
        writer.write_snapshot(make_snapshot(cpu_pct=20.0))
        writer.write_snapshot(make_snapshot(cpu_pct=30.0))
        with path.open() as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 3

    def test_no_duplicate_header_on_reopen(self, tmp_path):
        path = tmp_path / "metrics.csv"
        CsvWriter(path).write_snapshot(make_snapshot())
        CsvWriter(path).write_snapshot(make_snapshot())
        with path.open() as f:
            lines = [l for l in f.readlines() if l.strip()]
        header_lines = [l for l in lines if "timestamp" in l]
        assert len(header_lines) == 1


class TestLogWriter:
    def test_creates_log_file(self, tmp_path):
        path   = tmp_path / "test.log"
        writer = LogWriter(path)
        writer.write_snapshot(make_snapshot())
        assert path.exists()

    def test_log_contains_metric_values(self, tmp_path):
        path     = tmp_path / "test.log"
        writer   = LogWriter(path)
        snapshot = make_snapshot(cpu_pct=77.3)
        writer.write_snapshot(snapshot)
        content = path.read_text()
        assert "77.3" in content
        assert "METRICS" in content

    def test_alert_written_to_log(self, tmp_path):
        path   = tmp_path / "test.log"
        writer = LogWriter(path)
        alert  = Alert(
            timestamp=datetime.now(timezone.utc),
            metric="cpu",
            value=92.0,
            threshold=80.0,
            severity=AlertSeverity.WARNING,
            message="CPU usage high: 92.0%",
        )
        writer.write_alert(alert)
        content = path.read_text()
        assert "ALERT" in content
        assert "CPU usage high" in content


# ---------------------------------------------------------------------------
# MetricSnapshot serialisation
# ---------------------------------------------------------------------------

class TestMetricSnapshot:
    def test_to_dict_contains_all_fields(self):
        snapshot = make_snapshot(cpu_pct=55.0, mem_pct=70.0)
        d        = snapshot.to_dict()
        assert "timestamp"    in d
        assert "cpu_percent"  in d
        assert "mem_percent"  in d
        assert "mem_used_gb"  in d
        assert "swap_percent" in d

    def test_to_dict_values_are_correct(self):
        snapshot = make_snapshot(cpu_pct=55.0, mem_pct=70.0)
        d        = snapshot.to_dict()
        assert d["cpu_percent"] == pytest.approx(55.0)
        assert d["mem_percent"] == pytest.approx(70.0)
