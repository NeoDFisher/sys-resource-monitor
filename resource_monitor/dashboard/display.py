"""
resource_monitor/dashboard/display.py
---------------------------------------
Live terminal dashboard using ANSI escape codes.

Renders a compact, auto-refreshing view of current CPU and memory
metrics with colour-coded status bars. No external dependencies —
pure ANSI escape sequences only.
"""

from __future__ import annotations

import sys

from resource_monitor.models import Alert, AlertSeverity, MetricSnapshot

# ANSI escape codes
_CLEAR_SCREEN = "\033[2J\033[H"   # clear screen and move cursor to top-left
_HIDE_CURSOR  = "\033[?25l"
_SHOW_CURSOR  = "\033[?25h"
_RESET        = "\033[0m"
_BOLD         = "\033[1m"
_DIM          = "\033[2m"
_GREEN        = "\033[32m"
_YELLOW       = "\033[33m"
_RED          = "\033[31m"
_CYAN         = "\033[36m"
_BG_RED       = "\033[41m"

_BAR_WIDTH = 30


def _colour_for_percent(pct: float) -> str:
    if pct >= 90: return _RED
    if pct >= 70: return _YELLOW
    return _GREEN


def _bar(pct: float, width: int = _BAR_WIDTH) -> str:
    """Render a coloured ASCII progress bar."""
    filled  = int(pct / 100 * width)
    empty   = width - filled
    colour  = _colour_for_percent(pct)
    return f"{colour}{'█' * filled}{_DIM}{'░' * empty}{_RESET}"


def _bytes_to_gb(b: int) -> str:
    return f"{b / (1024**3):.2f} GB"


class Dashboard:
    """
    Live terminal dashboard.

    Call render() each time new metrics arrive to update the display.
    Call cleanup() when done to restore the cursor.
    """

    def __init__(self) -> None:
        self._alert_history: list[Alert] = []
        sys.stdout.write(_HIDE_CURSOR)
        sys.stdout.flush()

    def cleanup(self) -> None:
        """Restore terminal state — always call this on exit."""
        sys.stdout.write(_SHOW_CURSOR)
        sys.stdout.flush()

    def render(
        self,
        snapshot: MetricSnapshot,
        alerts:   list[Alert],
        interval: int,
        run_count: int,
    ) -> None:
        """
        Clear the screen and render the current metric snapshot.

        Args:
            snapshot:  Current metric values.
            alerts:    Alerts triggered this cycle.
            interval:  Poll interval in seconds.
            run_count: Number of polls so far.
        """
        # Add new alerts to history (keep last 5)
        self._alert_history.extend(alerts)
        self._alert_history = self._alert_history[-5:]

        lines: list[str] = []

        # Header
        ts = snapshot.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")
        lines += [
            f"  {_BOLD}System Resource Monitor{_RESET}  "
            f"{_DIM}— {ts} — poll #{run_count} — every {interval}s{_RESET}",
            f"  {'─' * 60}",
            "",
        ]

        # CPU
        cpu = snapshot.cpu
        lines += [
            f"  {_BOLD}CPU{_RESET}",
            f"  Usage      {_bar(cpu.usage_percent)}  "
            f"{_colour_for_percent(cpu.usage_percent)}{cpu.usage_percent:5.1f}%{_RESET}",
            f"  Load avg   {_DIM}1m: {cpu.load_avg_1m:.2f}  "
            f"5m: {cpu.load_avg_5m:.2f}  "
            f"15m: {cpu.load_avg_15m:.2f}{_RESET}",
        ]

        # Per-core (up to 8 cores shown)
        if cpu.per_core_percent:
            core_parts = []
            for i, pct in enumerate(cpu.per_core_percent[:8]):
                c = _colour_for_percent(pct)
                core_parts.append(f"{c}C{i}:{pct:.0f}%{_RESET}")
            lines.append(f"  Cores      {' '.join(core_parts)}")

        lines.append("")

        # Memory
        mem = snapshot.memory
        lines += [
            f"  {_BOLD}Memory{_RESET}",
            f"  RAM        {_bar(mem.usage_percent)}  "
            f"{_colour_for_percent(mem.usage_percent)}{mem.usage_percent:5.1f}%{_RESET}  "
            f"{_DIM}{_bytes_to_gb(mem.used_bytes)} / {_bytes_to_gb(mem.total_bytes)}{_RESET}",
            f"  Available  {_DIM}{_bytes_to_gb(mem.available_bytes)}{_RESET}",
        ]

        if mem.swap_total > 0:
            lines.append(
                f"  Swap       {_bar(mem.swap_percent)}  "
                f"{_colour_for_percent(mem.swap_percent)}{mem.swap_percent:5.1f}%{_RESET}"
            )

        lines.append("")

        # Alerts
        if self._alert_history:
            lines.append(f"  {_BOLD}Recent Alerts{_RESET}")
            for alert in reversed(self._alert_history):
                ts_short = alert.timestamp.strftime("%H:%M:%S")
                colour   = _RED if alert.severity == AlertSeverity.CRITICAL else _YELLOW
                icon     = "‼" if alert.severity == AlertSeverity.CRITICAL else "!"
                lines.append(
                    f"  {colour}{icon}{_RESET}  "
                    f"{_DIM}{ts_short}{_RESET}  {alert.message}"
                )
            lines.append("")

        # Footer
        lines.append(f"  {_DIM}Press Ctrl+C to stop{_RESET}")

        output = _CLEAR_SCREEN + "\n".join(lines)
        sys.stdout.write(output)
        sys.stdout.flush()

    def print_snapshot(self, snapshot: MetricSnapshot, alerts: list[Alert]) -> None:
        """
        Print a single snapshot inline (for --once mode).
        No screen clearing — output is appended below previous output.
        """
        ts  = snapshot.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")
        cpu = snapshot.cpu
        mem = snapshot.memory

        print(f"\n  {_BOLD}Snapshot{_RESET}  {_DIM}{ts}{_RESET}")
        print(f"  {'─' * 50}")
        print(
            f"  CPU       {_bar(cpu.usage_percent, 20)}  "
            f"{_colour_for_percent(cpu.usage_percent)}{cpu.usage_percent:5.1f}%{_RESET}"
        )
        print(
            f"  Memory    {_bar(mem.usage_percent, 20)}  "
            f"{_colour_for_percent(mem.usage_percent)}{mem.usage_percent:5.1f}%{_RESET}  "
            f"{_DIM}{mem.used_gb:.2f} GB / {mem.total_gb:.2f} GB{_RESET}"
        )
        if mem.swap_total > 0:
            print(
                f"  Swap      {_bar(mem.swap_percent, 20)}  "
                f"{_colour_for_percent(mem.swap_percent)}{mem.swap_percent:5.1f}%{_RESET}"
            )

        for alert in alerts:
            colour = _RED if alert.severity == AlertSeverity.CRITICAL else _YELLOW
            print(f"\n  {colour}⚠ {alert.message}{_RESET}")

        print()
