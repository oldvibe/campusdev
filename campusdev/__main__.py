"""CampusDev command-line interface.

Formatting and data collection are deliberately separated: redirected output
is clean JSON by default, while an interactive terminal receives the dashboard.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Any

from . import __version__, advanced
from .collectors import cpu_info, system_info
from .storage import cache_usage, filesystem_usage, scan_directory, storage_report
from .ui import Terminal


COMMANDS = (
    "doctor", "dashboard", "cpu", "memory", "disk", "storage", "cache", "cleanup",
    "docker", "ports", "network", "system", "cpp", "setup", "project", "git", "git-assistant",
)


def disk(path: Path) -> dict[str, Any]:
    """Backward-compatible filesystem capacity report for *path*."""
    return filesystem_usage(path)


def tools() -> dict[str, str | None]:
    return {name: shutil.which(name) for name in ("git", "cc", "make", "python3", "docker", "node", "java")}


def _git_call(path: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "--no-optional-locks", "-C", str(path), *args], capture_output=True,
        text=True, timeout=10, check=False,
    )


def git_status(path: Path) -> dict[str, Any]:
    """Read Git's porcelain status without taking optional index locks."""
    if not shutil.which("git"):
        return {"error": "Git not installed"}
    try:
        result = _git_call(path, ["status", "--porcelain=v1", "--branch"])
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"error": str(exc)}
    if result.returncode:
        return {"error": result.stderr.strip() or "Git status failed"}
    lines = result.stdout.splitlines()
    header = lines[0][3:] if lines and lines[0].startswith("## ") else ""
    branch = header.split("...")[0].split(" ")[0] if header else ""
    changed = lines[1:] if lines and lines[0].startswith("## ") else lines
    staged = unstaged = untracked = conflicts = 0
    entries: list[dict[str, str]] = []
    for line in changed:
        code, name = line[:2], line[3:]
        if code == "??":
            untracked += 1
        else:
            if code[0] in "MADRC":
                staged += 1
            if code[1] in "MD":
                unstaged += 1
            if "U" in code or code == "AA":
                conflicts += 1
        entries.append({"status": code, "path": name})
    ahead_match = __import__("re").search(r"ahead (\d+)", header)
    behind_match = __import__("re").search(r"behind (\d+)", header)
    return {
        "branch": header, "branch_name": branch, "changed_entries": len(changed),
        "staged": staged, "unstaged": unstaged, "untracked": untracked, "conflicts": conflicts,
        "ahead": int(ahead_match.group(1)) if ahead_match else 0,
        "behind": int(behind_match.group(1)) if behind_match else 0,
        "detached": header.startswith("HEAD (no branch)"), "entries": entries,
        "scope": "Local Git state only; no fetch, status refresh, or index write was requested.",
    }


def cache_sizes(home: Path) -> list[dict[str, Any]]:
    """Legacy cache list retained for 0.3.x scripting compatibility."""
    results: list[dict[str, Any]] = []
    for relative in (".cache", ".local/share/Trash", ".npm", ".m2/repository", ".gradle/caches"):
        root = home / relative
        try:
            if root.is_symlink() or not root.is_dir():
                continue
        except OSError:
            continue
        report = scan_directory(root, depth=None, limit=1, time_limit=None)
        results.append({"path": relative, "logical_bytes": report["logical_bytes"], "errors": report["errors"],
                        "complete": report["complete"]})
    return sorted(results, key=lambda item: item["logical_bytes"], reverse=True)


def dashboard_data() -> dict[str, Any]:
    """Fast dashboard snapshot; it intentionally does not scan the home tree."""
    return {"system": system_info(), "cpu": cpu_info(), "memory": advanced.memory(),
            "home_disk": disk(Path.home()), "tools": tools(),
            "scope": "A live local snapshot. Storage scans are available through the disk command."}


def _parse_targets(value: str | None) -> set[str] | None:
    if not value:
        return None
    return {part.strip() for part in value.split(",") if part.strip()}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="CampusDev: local Linux developer diagnostics; no sudo or telemetry required.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("command", choices=COMMANDS, nargs="?", help="Diagnostic to run")
    parser.add_argument("--version", action="version", version=f"CampusDev {__version__}")
    parser.add_argument("--path", type=Path, default=Path.cwd(), help="Path for storage, project and Git checks")
    parser.add_argument("--apply", action="store_true", help="Apply confirmed cleanup (cleanup only)")
    parser.add_argument("--targets", help="Comma-separated cleanup target ids (cleanup only)")
    parser.add_argument("--depth", type=int, default=3, help="Maximum directory recursion depth for storage scans")
    parser.add_argument("--limit", type=int, default=12, help="Maximum rows for storage reports")
    parser.add_argument("--sort", choices=("size", "name", "percent"), default="size", help="Storage explorer sort order")
    parser.add_argument("--time-limit", type=float, default=8.0, help="Storage scan budget in seconds; 0 disables the time cap")
    parser.add_argument("--watch", action="store_true", help="Continuously refresh the interactive dashboard")
    parser.add_argument("--interval", type=float, default=1.0, help="Dashboard refresh interval in seconds")
    parser.add_argument("--json", action="store_true", help="Emit clean machine-readable JSON")
    parser.add_argument("--pretty", action="store_true", help="Force formatted terminal output even when redirected")
    parser.add_argument("--no-color", action="store_true", help="Disable terminal colour")
    return parser


def _command_data(args: argparse.Namespace) -> dict[str, Any] | list[Any]:
    path = args.path.expanduser()
    if args.command == "doctor":
        return dashboard_data()
    if args.command in {"disk", "storage"}:
        report = storage_report(
            path, depth=max(0, args.depth), limit=max(1, args.limit),
            time_limit=args.time_limit or None, sort_by=args.sort,
        )
        # Preserve the v0.3 capacity shape at the top level for scripts.
        return {**report["filesystem"], **report}
    if args.command == "cpu":
        return advanced.cpu()
    if args.command == "memory":
        return advanced.memory()
    if args.command == "system":
        return advanced.system()
    if args.command == "network":
        return advanced.network(sample_seconds=0.2 if args.pretty else 0.0)
    if args.command == "git":
        return git_status(path)
    if args.command == "cache":
        return cache_usage(Path.home(), depth=max(0, args.depth), time_limit=args.time_limit or 5.0)
    if args.command == "cleanup":
        return advanced.cleanup(Path.home(), args.apply, targets=_parse_targets(args.targets))
    actions: dict[str, Any] = {
        "docker": advanced.docker_doctor, "ports": advanced.ports, "cpp": advanced.compilers,
        "setup": advanced.environment, "project": lambda: advanced.project_doctor(path),
        "git-assistant": lambda: advanced.git_assistant(path),
    }
    return actions[args.command]()


def _interactive_dashboard(args: argparse.Namespace, ui: Terminal) -> int:
    if args.watch:
        if not sys.stdout.isatty():
            ui.report("doctor", dashboard_data())
            return 0
        try:
            while True:
                print("\033[H\033[2J", end="")
                ui.report("doctor", dashboard_data())
                print(ui.ink(f"  Refreshing every {max(0.2, args.interval):.1f}s — Ctrl+C to stop", "2;37"))
                time.sleep(max(0.2, args.interval))
        except KeyboardInterrupt:
            print()
            return 0
    # An overview before the menu makes the interactive entry point useful even
    # for a user who simply wants a quick health check.
    ui.report("doctor", dashboard_data())
    options = ["doctor", "cpu", "memory", "disk", "cache", "network", "git", "docker", "ports", "cpp", "setup", "project", "git-assistant", "cleanup"]
    while True:
        ui.menu(options)
        try:
            choice = input("Select number (q to quit): ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if choice.lower() == "q":
            return 0
        if choice.isdigit() and 1 <= int(choice) <= len(options):
            nested = [
                options[int(choice) - 1], "--path", str(args.path), "--pretty", "--depth", str(args.depth),
                "--time-limit", str(args.time_limit), "--sort", args.sort,
            ]
            if args.no_color:
                nested.append("--no-color")
            main(nested)
        else:
            print(ui.ink("Invalid selection. Enter a displayed number or q.", "93"))


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 2
    if args.json and args.pretty:
        parser.error("--json and --pretty are mutually exclusive")
    if args.json and (args.command == "dashboard" or args.apply):
        parser.error("--json cannot be combined with interactive commands or cleanup --apply")
    if args.apply and args.command != "cleanup":
        parser.error("--apply is only supported for cleanup")
    if args.targets and args.command != "cleanup":
        parser.error("--targets is only supported for cleanup")
    if args.watch and args.command != "dashboard":
        parser.error("--watch is only supported for dashboard")
    if args.depth < 0 or args.limit < 1 or args.time_limit < 0 or args.interval <= 0:
        parser.error("--depth must be >= 0, --limit >= 1, --time-limit >= 0, and --interval > 0")
    ui = Terminal(False if args.no_color else None)
    if args.command == "dashboard":
        return _interactive_dashboard(args, ui)
    try:
        data = _command_data(args)
    except (OSError, EOFError, KeyboardInterrupt, ValueError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    if args.json or (not args.pretty and not sys.stdout.isatty()):
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        ui.report(args.command, data)
    return 1 if isinstance(data, dict) and data.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
