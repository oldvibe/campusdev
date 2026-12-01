"""Small, dependency-free collectors for local Linux diagnostics.

The module intentionally only reads local kernel interfaces or invokes fixed,
non-mutating command lines.  Every collector returns partial data where
possible: restricted campus machines should get an honest ``unavailable``
answer, never an invented value.
"""
from __future__ import annotations

import os
from pathlib import Path
import platform
import pwd
import shutil
import socket
import subprocess
import time
from typing import Any, Iterable


TIMEOUT_SECONDS = 8


def run_command(args: Iterable[str], *, cwd: Path | None = None, timeout: int = TIMEOUT_SECONDS) -> dict[str, Any]:
    """Run a fixed local diagnostic command and retain its exit status."""
    try:
        completed = subprocess.run(
            list(args), cwd=str(cwd) if cwd else None, capture_output=True,
            text=True, timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "output": "", "error": str(exc), "returncode": None}
    return {
        "ok": completed.returncode == 0,
        "output": completed.stdout.strip(),
        "error": completed.stderr.strip(),
        "returncode": completed.returncode,
    }


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def parse_meminfo() -> dict[str, int]:
    """Return /proc/meminfo fields in bytes, omitting unreadable fields."""
    values: dict[str, int] = {}
    raw = read_text(Path("/proc/meminfo"))
    if raw is None:
        return values
    for line in raw.splitlines():
        key, separator, rest = line.partition(":")
        if not separator:
            continue
        number = rest.strip().split(maxsplit=1)
        if number and number[0].isdigit():
            # Linux reports these values in KiB.  Be conservative if a future
            # kernel ever emits a bare byte value.
            values[key] = int(number[0]) * 1024 if "kB" in rest else int(number[0])
    return values


def _proc_stat() -> list[tuple[int, int]]:
    raw = read_text(Path("/proc/stat")) or ""
    rows: list[tuple[int, int]] = []
    for line in raw.splitlines():
        parts = line.split()
        if not parts or not parts[0].startswith("cpu") or not parts[0][3:].isdigit() and parts[0] != "cpu":
            continue
        try:
            ticks = [int(value) for value in parts[1:]]
        except ValueError:
            continue
        if len(ticks) < 4:
            continue
        idle = ticks[3] + (ticks[4] if len(ticks) > 4 else 0)
        rows.append((sum(ticks), idle))
    return rows


def _utilization(sample_seconds: float = 0.08) -> tuple[float | None, list[float]]:
    """Measure CPU activity from two kernel snapshots, including per-core use."""
    first = _proc_stat()
    if not first:
        return None, []
    time.sleep(max(0.0, min(sample_seconds, 1.0)))
    second = _proc_stat()
    values: list[float] = []
    for before, after in zip(first, second):
        total = after[0] - before[0]
        idle = after[1] - before[1]
        if total > 0:
            values.append(round(max(0.0, min(100.0, 100 * (total - idle) / total)), 1))
    return (values[0] if values else None), values[1:]


def _cpu_identity() -> tuple[str | None, int | None]:
    raw = read_text(Path("/proc/cpuinfo"))
    if raw is None:
        return None, None
    model: str | None = None
    core_ids: set[tuple[str, str]] = set()
    current: dict[str, str] = {}
    for line in raw.splitlines() + [""]:
        if not line.strip():
            if current.get("physical id") and current.get("core id"):
                core_ids.add((current["physical id"], current["core id"]))
            current = {}
            continue
        key, separator, value = line.partition(":")
        if separator:
            current[key.strip()] = value.strip()
            if model is None and key.strip() in {"model name", "Hardware", "Processor"}:
                model = value.strip()
    return model, len(core_ids) or None


def _processes(sort: str, limit: int = 8) -> list[dict[str, Any]]:
    """Return a best-effort, local ``ps`` process table."""
    if not shutil.which("ps"):
        return []
    result = run_command(["ps", "-eo", "pid=,user=,comm=,%cpu=,%mem=", f"--sort=-{sort}"], timeout=5)
    if not result["ok"]:
        return []
    rows: list[dict[str, Any]] = []
    for line in result["output"].splitlines()[:limit]:
        parts = line.split(None, 4)
        if len(parts) != 5:
            continue
        try:
            rows.append({
                "pid": int(parts[0]), "user": parts[1], "command": parts[2],
                "cpu_percent": float(parts[3]), "memory_percent": float(parts[4]),
            })
        except ValueError:
            continue
    return rows


def cpu_info() -> dict[str, Any]:
    model, physical = _cpu_identity()
    total, per_core = _utilization()
    try:
        load = [round(number, 2) for number in os.getloadavg()]
    except OSError:
        load = []
    return {
        "model": model or "Unavailable",
        "physical_cores": physical,
        "logical_cores": os.cpu_count(),
        "utilization_percent": total,
        "per_core_utilization_percent": per_core,
        "load_averages": load,
        "top_processes": _processes("%cpu"),
        "scope": "CPU use is sampled locally over a short interval.",
    }


def memory_info(limit: int = 8) -> dict[str, Any]:
    fields = parse_meminfo()
    total = fields.get("MemTotal", 0)
    available = fields.get("MemAvailable", 0)
    swap_total = fields.get("SwapTotal", 0)
    swap_free = fields.get("SwapFree", 0)
    return {
        "total_bytes": total,
        "available_bytes": available,
        "used_bytes": max(0, total - available),
        "utilization_percent": round(100 * (total - available) / total, 1) if total else None,
        "swap_total_bytes": swap_total,
        "swap_used_bytes": max(0, swap_total - swap_free),
        "swap_utilization_percent": round(100 * (swap_total - swap_free) / swap_total, 1) if swap_total else None,
        "top_processes": _processes("%mem", limit),
        "scope": "System-visible memory; containers or cgroups can impose a lower limit.",
    }


def _network_totals() -> dict[str, dict[str, int]]:
    raw = read_text(Path("/proc/net/dev")) or ""
    interfaces: dict[str, dict[str, int]] = {}
    for line in raw.splitlines()[2:]:
        name, separator, values = line.partition(":")
        parts = values.split()
        if not separator or len(parts) < 9:
            continue
        try:
            interfaces[name.strip()] = {"received_bytes": int(parts[0]), "sent_bytes": int(parts[8])}
        except ValueError:
            continue
    return interfaces


def _interface_addresses() -> dict[str, list[str]]:
    if not shutil.which("ip"):
        return {}
    response = run_command(["ip", "-o", "addr", "show"], timeout=4)
    addresses: dict[str, list[str]] = {}
    if not response["ok"]:
        return addresses
    for line in response["output"].splitlines():
        bits = line.split()
        if len(bits) >= 4 and bits[2] in {"inet", "inet6"}:
            addresses.setdefault(bits[1], []).append(bits[3])
    return addresses


def network_info(sample_seconds: float = 0.0) -> dict[str, Any]:
    before = _network_totals()
    rates: dict[str, dict[str, float]] = {}
    if sample_seconds > 0:
        duration = min(max(sample_seconds, 0.05), 2.0)
        time.sleep(duration)
        after = _network_totals()
        for name, counters in after.items():
            old = before.get(name, {})
            rates[name] = {
                "received_bytes_per_second": round(max(0, counters["received_bytes"] - old.get("received_bytes", 0)) / duration, 1),
                "sent_bytes_per_second": round(max(0, counters["sent_bytes"] - old.get("sent_bytes", 0)) / duration, 1),
            }
        before = after
    rows = []
    addresses = _interface_addresses()
    for name, counters in sorted(before.items()):
        rows.append({"name": name, **counters, "addresses": addresses.get(name, []), "rate": rates.get(name)})
    return {
        "interfaces": rows,
        "listening_ports": listening_ports(),
        "scope": "Local interface counters and listening sockets only; no network probes were sent.",
    }


def listening_ports() -> dict[str, Any]:
    if not shutil.which("ss"):
        return {"available": False, "error": "ss is unavailable (usually provided by iproute2).", "entries": []}
    response = run_command(["ss", "-H", "-lntu"], timeout=5)
    # ``ss`` may exit zero while netlink access is denied. Treat stderr as an
    # unavailable measurement instead of silently presenting an empty port set.
    readable = bool(response["ok"] and not response["error"])
    return {
        "available": readable, "entries": response["output"].splitlines() if readable else [],
        "error": response["error"] or None,
        "note": "Process names require permissions and are not requested by default.",
    }


def system_info() -> dict[str, Any]:
    uptime_seconds: float | None = None
    raw_uptime = read_text(Path("/proc/uptime"))
    if raw_uptime:
        try:
            uptime_seconds = float(raw_uptime.split()[0])
        except (IndexError, ValueError):
            pass
    username: str
    try:
        username = pwd.getpwuid(os.getuid()).pw_name
    except KeyError:
        username = str(os.getuid())
    return {
        "operating_system": platform.platform(),
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "hostname": socket.gethostname(),
        "uptime_seconds": uptime_seconds,
        "shell": os.environ.get("SHELL", "Unavailable"),
        "user": username,
    }

