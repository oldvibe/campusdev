"""Safe, cancellable filesystem inspection used by the disk commands.

All traversal is logical: symlinks are not followed and hard-linked regular
files are counted once for a scan.  That makes totals honest estimates of
unique file content, rather than an assertion about allocated disk blocks.
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import stat
import time
from typing import Any

from .collectors import run_command


CACHE_ROOTS = {
    "pip": ".cache/pip",
    "npm": ".npm",
    "pnpm": ".cache/pnpm",
    "yarn": ".cache/yarn",
    "maven": ".m2/repository",
    "gradle": ".gradle/caches",
    "cargo": ".cargo/registry",
    "rustup": ".rustup/toolchains",
    "thumbnails": ".cache/thumbnails",
    "trash": ".local/share/Trash",
}

# Directory names are deliberately conservative. They identify common
# development artefacts but never claim that an arbitrary directory is safe to
# delete; cleanup has its own much narrower allow-list.
DEVELOPER_ARTIFACTS = {
    "node_modules": "Node.js dependencies",
    ".venv": "Python virtual environment",
    "venv": "Python virtual environment",
    "env": "Python virtual environment",
    ".mypy_cache": "mypy cache",
    ".pytest_cache": "pytest cache",
    ".gradle": "Gradle cache",
    ".m2": "Maven repository",
    "target": "Maven build output",
    "build": "Build output",
    "dist": "Distribution output",
}


class ScanCancelled(Exception):
    """Raised internally to stop a scan without treating it as an error."""


def _is_cancelled(cancel_event: Any | None, deadline: float | None) -> bool:
    return bool((cancel_event and cancel_event.is_set()) or (deadline and time.monotonic() >= deadline))


def _percent(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def scan_directory(
    path: Path,
    *,
    depth: int | None = 3,
    limit: int = 12,
    time_limit: float | None = 8.0,
    cancel_event: Any | None = None,
    sort_by: str = "size",
) -> dict[str, Any]:
    """Recursively inspect *path* without following symlinks.

    ``depth`` is a recursion cap, so a truncated result deliberately reports
    only bytes actually inspected.  It never guesses the missing remainder.
    ``cancel_event`` accepts ``threading.Event``-compatible objects for a TUI.
    """
    path = Path(path)
    started = time.monotonic()
    deadline = started + time_limit if time_limit and time_limit > 0 else None
    errors: list[dict[str, str]] = []
    largest_files: list[dict[str, Any]] = []
    directories: list[dict[str, Any]] = []
    seen_files: set[tuple[int, int]] = set()
    scanned_files = 0
    scanned_dirs = 0
    truncated = False
    cancelled = False

    try:
        root_stat = path.lstat()
    except OSError as exc:
        return {"path": str(path), "error": str(exc), "logical_bytes": 0, "complete": False,
                "largest_files": [], "largest_directories": [], "errors": 1}
    if stat.S_ISLNK(root_stat.st_mode) or not stat.S_ISDIR(root_stat.st_mode):
        return {"path": str(path), "error": "Path must be an accessible, non-symlink directory.", "logical_bytes": 0,
                "complete": False, "largest_files": [], "largest_directories": [], "errors": 0}

    def visit(directory: Path, level: int) -> int:
        nonlocal scanned_files, scanned_dirs, truncated, cancelled
        if _is_cancelled(cancel_event, deadline):
            cancelled = bool(cancel_event and cancel_event.is_set())
            truncated = True
            raise ScanCancelled
        scanned_dirs += 1
        total = 0
        try:
            entries = list(os.scandir(directory))
        except OSError as exc:
            errors.append({"path": str(directory), "error": str(exc)})
            return 0
        for entry in entries:
            if _is_cancelled(cancel_event, deadline):
                cancelled = bool(cancel_event and cancel_event.is_set())
                truncated = True
                raise ScanCancelled
            item = Path(entry.path)
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError as exc:
                errors.append({"path": str(item), "error": str(exc)})
                continue
            if stat.S_ISLNK(info.st_mode):
                continue
            if stat.S_ISREG(info.st_mode):
                identity = (info.st_dev, info.st_ino)
                if identity not in seen_files:
                    seen_files.add(identity)
                    total += info.st_size
                    scanned_files += 1
                    largest_files.append({"path": str(item), "logical_bytes": info.st_size})
            elif stat.S_ISDIR(info.st_mode):
                if depth is not None and level >= max(0, depth):
                    truncated = True
                    directories.append({"path": str(item), "logical_bytes": 0, "truncated": True,
                                        "artifact": DEVELOPER_ARTIFACTS.get(item.name)})
                    continue
                child_size = visit(item, level + 1)
                total += child_size
                directories.append({"path": str(item), "logical_bytes": child_size, "truncated": False,
                                    "artifact": DEVELOPER_ARTIFACTS.get(item.name)})
        return total

    try:
        total = visit(path, 0)
    except ScanCancelled:
        # A partial total is useful, but must be explicitly marked incomplete.
        total = sum(item["logical_bytes"] for item in largest_files)
    if sort_by == "name":
        largest_files.sort(key=lambda item: item["path"].lower())
        directories.sort(key=lambda item: item["path"].lower())
    else:
        largest_files.sort(key=lambda item: item["logical_bytes"], reverse=True)
        directories.sort(key=lambda item: item["logical_bytes"], reverse=True)
    for item in directories:
        item["percent_of_scanned_root"] = _percent(item["logical_bytes"], total)
    if sort_by == "percent":
        directories.sort(key=lambda item: item["percent_of_scanned_root"] or 0, reverse=True)
    artifacts = [item for item in directories if item.get("artifact")]
    elapsed = round(time.monotonic() - started, 3)
    return {
        "path": str(path), "logical_bytes": total,
        "complete": not truncated and not errors,
        "truncated": truncated,
        "cancelled": cancelled,
        "depth": depth,
        "sort_by": sort_by,
        "time_limit_seconds": time_limit,
        "elapsed_seconds": elapsed,
        "scanned_files": scanned_files,
        "scanned_directories": scanned_dirs,
        "errors": len(errors),
        "error_samples": errors[:5],
        "largest_files": largest_files[:max(1, limit)],
        "largest_directories": directories[:max(1, limit)],
        "developer_artifacts": artifacts[:max(1, limit)],
        "measurement": "Logical sizes of unique regular files; symlinks are excluded and hard links are counted once.",
    }


def filesystem_usage(path: Path) -> dict[str, Any]:
    path = Path(path)
    usage = shutil.disk_usage(path)
    return {
        "path": str(path), "total_bytes": usage.total, "used_bytes": usage.used,
        "free_bytes": usage.free, "used_percent": round(100 * usage.used / usage.total, 2) if usage.total else None,
    }


def mounted_filesystems(limit: int = 20) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    try:
        mounts = Path("/proc/mounts").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return rows
    for line in mounts:
        fields = line.split()
        if len(fields) < 3:
            continue
        device, mountpoint, kind = fields[:3]
        mountpoint = mountpoint.replace("\\040", " ")
        if (device, mountpoint) in seen:
            continue
        seen.add((device, mountpoint))
        try:
            used = filesystem_usage(Path(mountpoint))
        except OSError:
            continue
        rows.append({"device": device, "mountpoint": mountpoint, "filesystem": kind,
                     "used_percent": used["used_percent"], "total_bytes": used["total_bytes"]})
    return rows[:limit]


def cache_usage(home: Path, *, depth: int = 8, time_limit: float = 5.0) -> list[dict[str, Any]]:
    """Inspect recognised developer caches only; never delete or follow links."""
    results: list[dict[str, Any]] = []
    # Bound one cache root so a single enormous cache cannot make this command
    # unresponsive. The result records incomplete scans rather than estimating.
    per_root_limit = min(2.0, time_limit) if time_limit else None
    for name, relative in CACHE_ROOTS.items():
        root = home / relative
        try:
            if root.is_symlink() or not root.is_dir():
                continue
        except OSError:
            continue
        report = scan_directory(root, depth=depth, limit=3, time_limit=per_root_limit)
        results.append({"name": name, "path": relative, "logical_bytes": report["logical_bytes"],
                        "complete": report["complete"], "errors": report["errors"]})
    return sorted(results, key=lambda item: item["logical_bytes"], reverse=True)


def quota_info() -> dict[str, Any]:
    """Read a user quota when the system exposes it; absence is not an error."""
    if not shutil.which("quota"):
        return {"available": False, "note": "quota command is unavailable; filesystem capacity is not a user quota."}
    answer = run_command(["quota", "-s"], timeout=4)
    return {"available": answer["ok"], "output": answer["output"], "error": answer["error"] or None,
            "note": "Quota output is supplied by the operating system and may be unavailable on shared machines."}


def storage_report(
    path: Path, *, depth: int = 3, limit: int = 12, time_limit: float = 8.0,
    sort_by: str = "size",
) -> dict[str, Any]:
    """Combine filesystem capacity with a bounded, cancellable directory scan."""
    return {
        "filesystem": filesystem_usage(path),
        "directory_scan": scan_directory(
            path, depth=depth, limit=limit, time_limit=time_limit, sort_by=sort_by
        ),
        "mounted_filesystems": mounted_filesystems(),
        "quota": quota_info(),
        "distinction": (
            "Filesystem capacity is the mounted filesystem. Directory scan is a logical path estimate. "
            "Quota is user-specific only when the OS provides it."
        ),
    }

