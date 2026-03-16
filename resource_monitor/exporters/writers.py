"""
resource_monitor/exporters/writers.py
---------------------------------------
Export metric snapshots to log files and CSV.
"""

from __future__ import annotations

import csv
import logging
from pathlib import Path

from resource_monitor.models import Alert, AlertSeverity, MetricSnapshot


class LogWriter:
    """Writes metric snapshots and alerts to a log file."""

    def __init__(self, log_path: Path) -> None:
        self._log_path = log_path
        log_path.parent.mkdir(parents=True, exist_ok=True)

        logger_name = f"resource_monitor.metrics.{id(self)}"
        self._file_logger = logging.getLogger(logger_name)
        self._file_logger.handlers.clear()

        handler = logging.FileHandler(log_path, encoding="utf-8", delay=False)
        formatter = logging.Formatter(
            "%(asctime)s %(levelname)s %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%SZ",
        )
        handler.setFormatter(formatter)
        self._file_logger.addHandler(handler)
        self._file_logger.setLevel(logging.DEBUG)
        self._file_logger.propagate = False
        self._handler = handler

    def _flush(self) -> None:
        self._handler.flush()

    def write_snapshot(self, snapshot: MetricSnapshot) -> None:
        self._file_logger.info(
            "METRICS "
            f"cpu={snapshot.cpu.usage_percent:.1f}% "
            f"mem={snapshot.memory.usage_percent:.1f}% "
            f"mem_used={snapshot.memory.used_gb:.2f}GB "
            f"swap={snapshot.memory.swap_percent:.1f}% "
            f"load={snapshot.cpu.load_avg_1m:.2f}"
        )
        self._flush()

    def write_alert(self, alert: Alert) -> None:
        level = (
            logging.CRITICAL
            if alert.severity == AlertSeverity.CRITICAL
            else logging.WARNING
        )
        self._file_logger.log(level, f"ALERT {alert.message}")
        self._flush()


class CsvWriter:
    """Appends metric snapshots to a CSV file."""

    _FIELDS = [
        "timestamp",
        "cpu_percent",
        "cpu_load_1m",
        "cpu_load_5m",
        "cpu_load_15m",
        "mem_percent",
        "mem_used_gb",
        "mem_total_gb",
        "mem_available_gb",
        "swap_percent",
    ]

    def __init__(self, csv_path: Path) -> None:
        self._csv_path = csv_path
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        self._write_header_if_needed()

    def _write_header_if_needed(self) -> None:
        if not self._csv_path.exists() or self._csv_path.stat().st_size == 0:
            with self._csv_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=self._FIELDS)
                writer.writeheader()

    def write_snapshot(self, snapshot: MetricSnapshot) -> None:
        row = snapshot.to_dict()
        with self._csv_path.open("a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self._FIELDS, extrasaction="ignore")
            writer.writerow(row)
