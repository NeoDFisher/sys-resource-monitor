Computer CPU & Memory Resource Monitor

A Python CLI tool that monitors CPU and memory usage with a live terminal dashboard, configurable alerts, structured log file output, and CSV export. 
Can Run continuously or as a single snapshot.

Installing::

```bash
pip install -e .
```

One dependency: `psutil` for cross-platform system metrics.

---

Using::
```bash
# Live dashboard (refreshes every 2 seconds)
resource-monitor

# Custom refresh interval
resource-monitor --interval 5

# Single snapshot and exit
resource-monitor --once

# With log file and CSV export
resource-monitor --log-file metrics.log --csv-file metrics.csv

# Custom alert thresholds
resource-monitor --cpu-warning 70 --cpu-critical 90 \
                 --mem-warning 75 --mem-critical 95

# Single snapshot exported to CSV (great for cron jobs)
resource-monitor --once --csv-file /var/log/metrics.csv
```

---

Alerting Threshold:

| Flag | Default | Description |
|---|---|---|
| `--cpu-warning` | 80% | Warn when CPU exceeds this |
| `--cpu-critical` | 95% | Critical when CPU exceeds this |
| `--mem-warning` | 80% | Warn when RAM exceeds this |
| `--mem-critical` | 95% | Critical when RAM exceeds this |
| `--swap-warning` | 50% | Warn when swap exceeds this |
| `--swap-critical` | 80% | Critical when swap exceeds this |

---

CSV Outputs:

Each row contains:
`timestamp, cpu_percent, cpu_load_1m, cpu_load_5m, cpu_load_15m, mem_percent, mem_used_gb, mem_total_gb, mem_available_gb, swap_percent`

The header is written automatically on first use and never duplicated on re-runs.

---

Testing::

```bash
pytest
```

