"""Responsive, dependency-free terminal presentation for CampusDev.

The UI intentionally avoids a hard dependency on Rich/Textual so the toolkit
works on restricted Linux labs. JSON stays separate in the CLI for automation.
"""
from __future__ import annotations

import os
import shutil
import sys
from typing import Any, Iterable

from . import __version__


def safe(value: Any) -> str:
    """Make untrusted command output safe to print in a terminal."""
    return "".join(char if char.isprintable() else " " for char in str(value))


def size(value: int | float | None) -> str:
    if value is None:
        return "Unavailable"
    number = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if abs(number) < 1024 or unit == "PiB":
            return f"{number:.1f} {unit}"
        number /= 1024
    return f"{number:.1f} PiB"


class Terminal:
    """A small terminal renderer with NO_COLOR and narrow-terminal support."""

    def __init__(self, color: bool | None = None):
        supported = sys.stdout.isatty() and "NO_COLOR" not in os.environ and os.environ.get("TERM") != "dumb"
        self.color = supported if color is None else color
        self.width = max(28, min(118, shutil.get_terminal_size((80, 24)).columns))

    def ink(self, text: Any, code: str) -> str:
        clean = safe(text)
        return f"\033[{code}m{clean}\033[0m" if self.color else clean

    def line(self, glyph: str = "─") -> None:
        print(self.ink(glyph * self.width, "2;36"))

    def _crop(self, text: Any, width: int) -> str:
        rendered = safe(text)
        return rendered if len(rendered) <= width else rendered[:max(1, width - 1)] + "…"

    def header(self, subtitle: str) -> None:
        print()
        self.line("═")
        if self.width >= 70:
            print(self.ink("   ██████╗ █████╗ ███╗   ███╗██████╗ ██╗   ██╗███████╗██████╗ ", "1;96"))
            print(self.ink("  ██╔════╝██╔══██╗████╗ ████║██╔══██╗██║   ██║██╔════╝██╔══██╗", "1;94"))
            print(self.ink("  ██║     ███████║██╔████╔██║██████╔╝██║   ██║███████╗██║  ██║", "1;95"))
            print(self.ink("  CAMPUSDEV", "1;97") + self.ink(f"  /  v{__version__}", "2;37"))
        else:
            print(self.ink("  ◈ CAMPUSDEV", "1;96") + self.ink(f"  /  v{__version__}", "2;37"))
        print(self.ink("  " + self._crop(subtitle.upper(), self.width - 4), "1;36"))
        self.line("═")

    def section(self, name: str) -> None:
        print("\n" + self.ink("  ◆ " + self._crop(name.upper(), self.width - 5), "1;96"))

    def row(self, key: Any, value: Any, code: str = "37") -> None:
        label = self._crop(key, max(10, self.width // 3))
        rendered = self._crop(value, max(8, self.width - len(label) - 6))
        print("  " + self.ink(label, "2;37") + "  " + self.ink(rendered, code))

    def status(self, label: str, present: bool | None, detail: Any = "") -> None:
        if present is True:
            marker, colour = "● OK", "92"
        elif present is False:
            marker, colour = "● UNAVAILABLE", "93"
        else:
            marker, colour = "● UNKNOWN", "90"
        self.row(label, f"{marker}  {detail}".rstrip(), colour)

    def _bar_colour(self, percent: float) -> str:
        if percent >= 90:
            return "91"       # red
        if percent >= 80:
            return "38;5;208"  # orange
        if percent >= 60:
            return "93"       # yellow
        return "92"           # green

    def bar(self, label: str, percent: float | None, *, suffix: str = "used") -> None:
        if percent is None:
            self.row(label, "Unavailable", "90")
            return
        value = max(0.0, min(100.0, float(percent)))
        width = max(8, min(42, self.width - 21))
        filled = round(width * value / 100)
        colour = self._bar_colour(value)
        self.row(label, f"{value:.1f}% {suffix}", colour)
        print("  " + self.ink("█" * filled, colour) + self.ink("░" * (width - filled), "2;37"))

    def table(self, headers: Iterable[str], rows: Iterable[Iterable[Any]], *, limit: int = 10) -> None:
        header_values = [safe(item) for item in headers]
        values = [[safe(cell) for cell in row] for row in list(rows)[:limit]]
        if not values:
            self.row("Result", "No entries available", "90")
            return
        columns = len(header_values)
        available = self.width - 4 - (3 * (columns - 1))
        widths = [max(5, available // columns) for _ in range(columns)]
        for row in values + [header_values]:
            for index, cell in enumerate(row[:columns]):
                widths[index] = min(max(widths[index], len(cell)), max(8, available // columns + 10))
        total = sum(widths)
        while total > available and max(widths) > 8:
            greatest = widths.index(max(widths))
            widths[greatest] -= 1
            total -= 1
        def render(row: list[str], colour: str) -> None:
            cells = [self._crop(row[index] if index < len(row) else "", widths[index]).ljust(widths[index]) for index in range(columns)]
            print("  " + self.ink(" │ ".join(cells), colour))
        render(header_values, "1;36")
        print("  " + self.ink("─┼─".join("─" * width for width in widths), "2;37"))
        for row in values:
            render(row, "37")

    def disk(self, data: dict[str, Any]) -> None:
        self.row("Path", data.get("path", "Unavailable"))
        self.bar("Capacity", data.get("used_percent"))
        self.row("Total", size(data.get("total_bytes")))
        self.row("Used", size(data.get("used_bytes")), "93")
        self.row("Available", size(data.get("free_bytes")), "92")

    def tool(self, name: str, value: Any) -> None:
        if isinstance(value, dict):
            ok = value.get("ok", False)
            detail = value.get("output", "") or value.get("error", "")
        else:
            ok = bool(value)
            detail = value or "Not found"
        self.status(name, ok, safe(detail).splitlines()[0] if detail else "")

    def generic(self, data: Any, depth: int = 0) -> None:
        if isinstance(data, dict):
            for key, value in data.items():
                name = key.replace("_", " ")
                if isinstance(value, (dict, list)):
                    self.section(name)
                    self.generic(value, depth + 1)
                elif key.endswith("_bytes") and isinstance(value, (int, float)):
                    self.row(name[:-6], size(value))
                elif key.endswith("percent") and isinstance(value, (int, float)):
                    self.row(name, f"{value:.1f}%")
                else:
                    colour = "91" if key == "error" and value else "37"
                    self.row(name, value, colour)
        elif isinstance(data, list):
            if not data:
                self.row("Result", "None", "90")
            for item in data:
                if isinstance(item, dict):
                    self.generic(item, depth + 1)
                else:
                    print("  " + self._crop("• " + safe(item), self.width - 3))
        else:
            print("  " + self._crop(data, self.width - 3))

    def _memory(self, data: dict[str, Any]) -> None:
        self.bar("System RAM", data.get("utilization_percent"))
        self.row("Total", size(data.get("total_bytes")))
        self.row("Available", size(data.get("available_bytes")), "92")
        self.row("Swap used", size(data.get("swap_used_bytes")))
        if data.get("swap_total_bytes"):
            self.bar("Swap", data.get("swap_utilization_percent"))
        self.section("Top processes by memory")
        self.table(("PID", "USER", "COMMAND", "MEM", "CPU"), (
            (item.get("pid"), item.get("user"), item.get("command"), f"{item.get('memory_percent', 0):.1f}%", f"{item.get('cpu_percent', 0):.1f}%")
            for item in data.get("top_processes", [])
        ))
        self.row("Scope", data.get("scope", ""), "2;37")

    def _cpu(self, data: dict[str, Any]) -> None:
        self.row("Model", data.get("model", "Unavailable"))
        self.row("Cores", f"{data.get('physical_cores') or 'unknown'} physical / {data.get('logical_cores') or 'unknown'} logical")
        self.bar("Total CPU", data.get("utilization_percent"), suffix="sampled")
        loads = data.get("load_averages", [])
        if loads:
            self.row("Load (1/5/15m)", " / ".join(str(item) for item in loads))
        per_core = data.get("per_core_utilization_percent", [])
        if per_core:
            self.section("Per-core utilization")
            for index, value in enumerate(per_core[:16]):
                self.bar(f"CPU {index}", value, suffix="sampled")
        self.section("Top processes by CPU")
        self.table(("PID", "USER", "COMMAND", "CPU", "MEM"), (
            (item.get("pid"), item.get("user"), item.get("command"), f"{item.get('cpu_percent', 0):.1f}%", f"{item.get('memory_percent', 0):.1f}%")
            for item in data.get("top_processes", [])
        ))

    def _storage(self, data: dict[str, Any]) -> None:
        filesystem = data.get("filesystem", data)
        self.disk(filesystem)
        scan = data.get("directory_scan")
        if not isinstance(scan, dict):
            return
        self.section("Directory scan")
        self.row("Logical size", size(scan.get("logical_bytes")), "96")
        if scan.get("complete"):
            self.status("Completeness", True, "complete logical scan")
        elif scan.get("truncated"):
            self.row("Completeness", "● PARTIAL  bounded scan; no missing size is estimated", "93")
        else:
            self.status("Completeness", False, "permission errors or inaccessible paths")
        self.row("Files / directories", f"{scan.get('scanned_files', 0)} / {scan.get('scanned_directories', 0)}")
        self.row("Errors", scan.get("errors", 0), "93" if scan.get("errors") else "37")
        self.section("Largest accessible files")
        self.table(("PATH", "SIZE"), ((item.get("path"), size(item.get("logical_bytes"))) for item in scan.get("largest_files", [])))
        self.section("Largest accessible directories")
        directory_rows = (
            (item.get("path"), size(item.get("logical_bytes")), item.get("percent_of_scanned_root", "—"))
            for item in scan.get("largest_directories", [])
        )
        self.table(("PATH", "SIZE", "% ROOT"), directory_rows)
        artifacts = scan.get("developer_artifacts", [])
        if artifacts:
            self.section("Detected development artefacts")
            self.table(("TYPE", "PATH", "SIZE"), ((item.get("artifact"), item.get("path"), size(item.get("logical_bytes"))) for item in artifacts))
        self.row("Measurement", scan.get("measurement", ""), "2;37")

    def _network(self, data: dict[str, Any]) -> None:
        self.section("Interfaces")
        self.table(("NAME", "RECEIVED", "SENT", "ADDRESSES"), (
            (item.get("name"), size(item.get("received_bytes")), size(item.get("sent_bytes")), ", ".join(item.get("addresses", [])) or "—")
            for item in data.get("interfaces", [])
        ))
        ports = data.get("listening_ports", {})
        self.section("Local listening ports")
        if ports.get("available"):
            self.table(("SOCKET",), ((entry,) for entry in ports.get("entries", [])))
        else:
            self.row("Status", ports.get("error", "Unavailable"), "93")
        self.row("Scope", data.get("scope", ""), "2;37")

    def _overview(self, data: dict[str, Any]) -> None:
        system = data.get("system", {})
        self.row("Host", f"{system.get('hostname', 'Unavailable')}  ·  {system.get('operating_system', 'Linux')}")
        cpu = data.get("cpu", {})
        memory = data.get("memory", {})
        disk = data.get("home_disk", {})
        self.bar("CPU", cpu.get("utilization_percent"), suffix="sampled")
        self.bar("Memory", memory.get("utilization_percent"))
        self.bar("Home filesystem", disk.get("used_percent"))
        self.section("Environment health")
        for name, value in data.get("tools", {}).items():
            self.tool(name, value)
        self.row("Tip", "Use numbered navigation for a detailed local diagnostic.", "2;37")

    def report(self, command: str, data: dict[str, Any] | list[Any]) -> None:
        self.header(command.replace("-", " "))
        if isinstance(data, dict) and data.get("error"):
            self.row("Diagnostic", data["error"], "91")
        elif command in {"disk", "storage"} and isinstance(data, dict):
            self._storage(data)
        elif command == "doctor" and isinstance(data, dict):
            self._overview(data)
        elif command == "cpu" and isinstance(data, dict):
            self._cpu(data)
        elif command == "memory" and isinstance(data, dict):
            self._memory(data)
        elif command == "network" and isinstance(data, dict):
            self._network(data)
        elif command == "ports" and isinstance(data, dict):
            self.section("Local listening sockets")
            self.table(("SOCKET",), ((entry,) for entry in data.get("entries", [])))
            self.row("Note", data.get("note", ""), "2;37")
        elif command == "cache" and isinstance(data, list):
            if not data:
                self.row("Result", "No recognised developer cache directories found", "90")
            else:
                total = sum(item.get("logical_bytes", 0) for item in data)
                self.row("Estimated total", size(total), "96")
                self.table(("CACHE", "PATH", "LOGICAL SIZE", "COMPLETE"), (
                    (item.get("name"), item.get("path"), size(item.get("logical_bytes")), "yes" if item.get("complete") else "partial") for item in data
                ))
            self.row("Mode", "Read-only logical sizes; symbolic links are excluded.", "2;37")
        elif command == "cpp" and isinstance(data, dict):
            for name, value in data.items():
                self.tool(name, value)
        elif command == "setup" and isinstance(data, dict):
            for name, value in data.get("tools", {}).items():
                self.tool(name, value)
            self.section("Recommendations")
            self.generic(data.get("suggestions", []))
        else:
            self.generic(data)
        self.line()
        print(self.ink("  Local diagnostics  /  no telemetry  /  no automatic changes", "2;37"))

    def menu(self, options: list[str]) -> None:
        self.header("Developer control center")
        labels = {
            "doctor": "System health overview", "cpu": "CPU monitor", "memory": "Memory & processes",
            "disk": "Storage explorer", "cache": "Developer cache explorer", "network": "Network monitor",
            "git": "Git status", "docker": "Docker doctor", "ports": "Local listening ports",
            "cpp": "C/C++ toolchain", "setup": "Environment setup", "project": "Project doctor",
            "git-assistant": "Git assistant", "cleanup": "Safe cleanup preview",
        }
        for index, name in enumerate(options, 1):
            print("  " + self.ink(f"{index:02d}", "1;96") + "  " + labels.get(name, name))
        self.line()
        print("  " + self.ink("Q", "1;96") + "   Quit")
