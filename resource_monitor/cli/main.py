"""
resource_monitor/cli/main.py
------------------------------
CLI entry point — wires all components together.
"""

from __future__ import annotations

import argparse
import signal
import sys
import time
from pathlib import Path

from resource_monitor.alerts.engine import evaluate
from resource_monitor.collectors.system import collect_snapshot
from resource_monitor.dashboard.display import Dashboard
from resource_monitor.exporters.writers import CsvWriter, LogWriter
from resource_monitor.models import ThresholdConfig


def _build_thresholds(args) -> ThresholdConfig:
    return ThresholdConfig(
        cpu_warning=args.cpu_warning,
        cpu_critical=args.cpu_critical,
        memory_warning=args.mem_warning,
        memory_critical=args.mem_critical,
        swap_warning=args.swap_warning,
        swap_critical=args.swap_critical,
    )


def cmd_monitor(args) -> int:
    """Run continuous or one-shot monitoring."""
    thresholds = _build_thresholds(args)
    dashboard  = Dashboard()

    log_writer: LogWriter | None = None
    csv_writer: CsvWriter | None = None

    if args.log_file:
        log_writer = LogWriter(Path(args.log_file))
    if args.csv_file:
        csv_writer = CsvWriter(Path(args.csv_file))

    running   = True
    run_count = 0

    def _handle_interrupt(sig, frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, _handle_interrupt)

    try:
        if args.once:
            snapshot = collect_snapshot()
            alerts   = evaluate(snapshot, thresholds)
            dashboard.print_snapshot(snapshot, alerts)
            if log_writer:
                log_writer.write_snapshot(snapshot)
                for alert in alerts:
                    log_writer.write_alert(alert)
            if csv_writer:
                csv_writer.write_snapshot(snapshot)
            return 1 if alerts else 0

        # Continuous mode
        while running:
            run_count += 1
            snapshot   = collect_snapshot()
            alerts     = evaluate(snapshot, thresholds)

            dashboard.render(snapshot, alerts, args.interval, run_count)

            if log_writer:
                log_writer.write_snapshot(snapshot)
                for alert in alerts:
                    log_writer.write_alert(alert)

            if csv_writer:
                csv_writer.write_snapshot(snapshot)

            # Sleep in small steps for responsive Ctrl+C
            for _ in range(args.interval * 10):
                if not running:
                    break
                time.sleep(0.1)

    finally:
        dashboard.cleanup()
        if running is False:
            print("\n  Monitor stopped.")

    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="resource-monitor",
        description="Monitor CPU and memory usage with alerts and export.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  resource-monitor                              # live dashboard, default settings
  resource-monitor --once                       # single snapshot and exit
  resource-monitor --interval 5                 # refresh every 5 seconds
  resource-monitor --cpu-warning 70             # alert at 70% CPU
  resource-monitor --log-file metrics.log       # write to log file
  resource-monitor --csv-file metrics.csv       # export to CSV
  resource-monitor --once --csv-file out.csv    # single snapshot to CSV
        """,
    )

    parser.add_argument(
        "--once", action="store_true",
        help="Collect one snapshot and exit",
    )
    parser.add_argument(
        "--interval", "-i", type=int, default=2,
        help="Poll interval in seconds (default: 2)",
    )

    # Output options
    parser.add_argument("--log-file", default=None, metavar="PATH",
                        help="Append metrics to a log file")
    parser.add_argument("--csv-file", default=None, metavar="PATH",
                        help="Append metrics to a CSV file")

    # Thresholds
    thresholds = parser.add_argument_group("alert thresholds")
    thresholds.add_argument("--cpu-warning",  type=float, default=80.0)
    thresholds.add_argument("--cpu-critical", type=float, default=95.0)
    thresholds.add_argument("--mem-warning",  type=float, default=80.0)
    thresholds.add_argument("--mem-critical", type=float, default=95.0)
    thresholds.add_argument("--swap-warning", type=float, default=50.0)
    thresholds.add_argument("--swap-critical",type=float, default=80.0)

    return parser


def main() -> None:
    parser = _build_parser()
    args   = parser.parse_args()
    sys.exit(cmd_monitor(args))


if __name__ == "__main__":
    main()
