"""Higher-level, read-only development diagnostics and guarded cleanup."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import stat
import time
from typing import Any, Callable

from . import collectors
from .storage import cache_usage


def run(args: list[str], cwd: Path | None = None) -> dict[str, Any]:
    """Compatibility wrapper around the fixed-command diagnostic runner."""
    return collectors.run_command(args, cwd=cwd)


def _lines(response: dict[str, Any]) -> list[str]:
    return response.get("output", "").splitlines() if response.get("ok") else []


def docker_doctor() -> dict[str, Any]:
    """Inspect Docker without changing daemon or container state."""
    if not shutil.which("docker"):
        return {
            "available": False,
            "daemon_available": False,
            "advice": ["Docker CLI is unavailable. Ask your administrator about user-space access or the docker group."],
        }
    # ``docker --version`` checks only the client installation; ``docker
    # version`` may contact the daemon and conflate a permission problem with a
    # missing CLI.
    version = run(["docker", "--version"])
    daemon = run(["docker", "info", "--format", "{{.ServerVersion}}"])
    compose = run(["docker", "compose", "version"])
    if not daemon["ok"]:
        return {
            "available": True, "daemon_available": False, "version": version, "compose": compose,
            "error": daemon["error"] or "Docker daemon did not respond.",
            "advice": ["Check that Docker is running and that your user is permitted to access its socket."],
        }
    containers = run(["docker", "ps", "-a", "--format", "{{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Ports}}"])
    images = run(["docker", "images", "--format", "{{.Repository}}:{{.Tag}}\t{{.Size}}"])
    volumes = run(["docker", "volume", "ls", "--format", "{{.Name}}"])
    networks = run(["docker", "network", "ls", "--format", "{{.Name}}\t{{.Driver}}"])
    disk = run(["docker", "system", "df"])
    problems: list[str] = []
    if not compose["ok"]:
        problems.append("Docker Compose plugin is not available; install it through your supported package channel if required.")
    if containers["ok"] and any("(unhealthy)" in line.lower() for line in _lines(containers)):
        problems.append("One or more containers report unhealthy status; inspect their logs before restarting anything.")
    return {
        "available": True, "daemon_available": True, "version": version, "compose": compose,
        "containers": _lines(containers), "images": _lines(images), "volumes": _lines(volumes),
        "networks": _lines(networks), "disk_usage": _lines(disk), "problems": problems,
        "note": "No containers, images, networks, or volumes were modified.",
    }


def ports() -> dict[str, Any]:
    # Keep this check local so applications can clearly distinguish a missing
    # optional dependency from a permission-limited command.
    if not shutil.which("ss"):
        return {"error": "ss unavailable (usually provided by iproute2).", "available": False, "entries": []}
    return collectors.listening_ports()


def memory() -> dict[str, Any]:
    report = collectors.memory_info(limit=10)
    raw = collectors.parse_meminfo()
    # ``system`` and the RSS-shaped legacy table are retained for scripts from
    # 0.3.0; richer fields are available at the top level.
    return {
        **report,
        "system": {f"{key}_bytes": value for key, value in raw.items() if key in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}},
        "top_processes_rss_kib": [
            f"{item['pid']:>6} {item['command']:<20.20} {item['memory_percent']:>5.1f}%"
            for item in report["top_processes"]
        ],
    }


def cpu() -> dict[str, Any]:
    return collectors.cpu_info()


def system() -> dict[str, Any]:
    return collectors.system_info()


def network(sample_seconds: float = 0.0) -> dict[str, Any]:
    return collectors.network_info(sample_seconds)


def compilers() -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name in ("cc", "gcc", "clang", "c++", "g++", "make", "gdb", "valgrind", "norminette"):
        if not shutil.which(name):
            result[name] = {"ok": False, "error": "Not found", "output": ""}
        else:
            result[name] = run([name, "--version"])
    return result


def environment() -> dict[str, Any]:
    wanted = ("python3", "pip", "git", "node", "npm", "java", "mvn", "gradle", "make", "cc", "docker", "zsh", "bash")
    path_entries = os.environ.get("PATH", "").split(os.pathsep)
    shell = os.environ.get("SHELL", "")
    python_venv = os.environ.get("VIRTUAL_ENV")
    git_name = run(["git", "config", "--global", "user.name"]) if shutil.which("git") else {"ok": False, "output": ""}
    git_email = run(["git", "config", "--global", "user.email"]) if shutil.which("git") else {"ok": False, "output": ""}
    return {
        "tools": {name: shutil.which(name) for name in wanted},
        "shell": shell or "Unavailable",
        "supported_shell": Path(shell).name in {"bash", "zsh"},
        "local_bin_in_path": str(Path.home() / ".local" / "bin") in path_entries,
        "virtual_environment": python_venv or None,
        "git_identity_configured": bool(git_name.get("output") and git_email.get("output")),
        "suggestions": [
            "For Python: python3 -m venv .venv, then activate it before installing project dependencies.",
            "Use $HOME/.local/bin for user-owned executables and add it to PATH in your Bash or Zsh configuration if needed.",
            "Use campus-supported user-space packages for Node, Java, or Docker when sudo is unavailable.",
            "No software, shell configuration, or Git settings were changed.",
        ],
    }


PROJECT_MARKERS: tuple[tuple[str, str, str], ...] = (
    ("pyproject.toml", "Python", "python3"), ("requirements.txt", "Python requirements", "python3"),
    ("Pipfile", "Pipenv", "python3"), ("setup.py", "Python setuptools", "python3"),
    ("package.json", "Node.js / JavaScript", "npm"), ("tsconfig.json", "TypeScript", "node"),
    ("angular.json", "Angular", "npm"), ("Cargo.toml", "Rust", "cargo"), ("go.mod", "Go", "go"),
    ("pom.xml", "Maven / Java", "mvn"), ("build.gradle", "Gradle / Java", "gradle"),
    ("build.gradle.kts", "Gradle / Kotlin", "gradle"), ("Makefile", "Make", "make"),
    ("makefile", "Make", "make"), ("CMakeLists.txt", "C/C++ CMake", "cmake"),
    ("docker-compose.yml", "Docker Compose", "docker"), ("docker-compose.yaml", "Docker Compose", "docker"),
    ("compose.yaml", "Docker Compose", "docker"), ("compose.yml", "Docker Compose", "docker"),
)


def project_doctor(path: Path) -> dict[str, Any]:
    path = Path(path)
    found: list[dict[str, Any]] = []
    for marker, framework, tool in PROJECT_MARKERS:
        if (path / marker).is_file():
            found.append({"marker": marker, "framework": framework, "tool": tool, "available": bool(shutil.which(tool))})
    # Manifest inspection is capped and never executes scripts. It improves
    # framework labels without pretending that every Node or Maven project is
    # React/Spring.
    for marker, framework, tool, needle in (
        ("package.json", "React", "npm", '"react"'),
        ("pom.xml", "Spring Boot", "mvn", "spring-boot"),
    ):
        manifest = path / marker
        try:
            content = manifest.read_text(encoding="utf-8", errors="replace")[:524288]
        except OSError:
            content = ""
        if needle in content:
            found.append({"marker": marker, "framework": framework, "tool": tool, "available": bool(shutil.which(tool))})
    if any(path.glob("*.c")) or any(path.glob("*.cc")) or any(path.glob("*.cpp")):
        found.append({"marker": "C/C++ source files", "framework": "C/C++", "tool": "cc", "available": bool(shutil.which("cc"))})
    source_dirs = [name for name in ("src", "lib", "app", "tests", "include") if (path / name).is_dir()]
    missing = sorted({item["tool"] for item in found if not item["available"]})
    commands: list[str] = []
    markers = {item["marker"] for item in found}
    if "pyproject.toml" in markers or "requirements.txt" in markers:
        commands.append("python3 -m venv .venv && . .venv/bin/activate")
    if "package.json" in markers:
        commands.append("npm install  # review package scripts before running")
    if "pom.xml" in markers:
        commands.append("mvn test")
    if "Makefile" in markers or "makefile" in markers:
        commands.append("make")
    return {
        "path": str(path), "exists": path.is_dir(), "projects": found, "source_directories": source_dirs,
        "missing_tools": missing, "suggested_commands": commands,
        "note": "No builds, dependency installations, or untrusted project scripts were run.",
    }


def _redact_remote(value: str) -> str:
    """Prevent URL credentials from appearing in diagnostic output."""
    return re.sub(r"(://)[^/@\s]+@", r"\1***@", value)


def git_assistant(path: Path) -> dict[str, Any]:
    from .__main__ import git_status
    status = git_status(path)
    if "error" in status:
        return {"status": status, "advice": ["Check Git installation and whether this is a Git repository."]}
    prefix = ["git", "--no-optional-locks", "-C", str(path)]
    remotes = run(prefix + ["remote", "-v"])
    recent = run(prefix + ["log", "--oneline", "-8"])
    stashes = run(prefix + ["stash", "list"])
    branches = run(prefix + ["branch", "--all", "--no-color"])
    advice: list[str] = []
    if status.get("changed_entries", 0):
        advice.append("Review git status and git diff before staging or switching branches.")
    branch_text = str(status.get("branch", ""))
    ahead = status.get("ahead", 0) or (1 if "ahead" in branch_text else 0)
    behind = status.get("behind", 0) or (1 if "behind" in branch_text else 0)
    if ahead:
        advice.append("Local commits are ahead of the locally known upstream state; review before pushing.")
    if behind:
        advice.append("The locally known upstream is ahead; inspect changes before integrating.")
    if status.get("conflicts", 0):
        advice.append("Resolve merge conflicts before committing.")
    if status.get("detached"):
        advice.append("Detached HEAD: create or switch to a branch before making new work.")
    return {
        "repository": str(path), "status": status,
        "remotes": [_redact_remote(line) for line in _lines(remotes)],
        "recent_commits": _lines(recent), "stashes": _lines(stashes), "branches": _lines(branches),
        "advice": advice or ["No obvious issue in cached local status."],
        "note": "Does not fetch, push, merge, rebase, reset, or change files.",
    }


def _safe_log_candidates(home: Path) -> list[tuple[Path, int, int, int]]:
    """Discover only old, single-link CampusDev logs owned by this user."""
    root = home / ".cache" / "campusdev"
    if any(item.is_symlink() for item in (home, home / ".cache", root)) or not root.is_dir():
        return []
    cutoff = time.time() - 7 * 86400
    candidates: list[tuple[Path, int, int, int]] = []
    try:
        children = list(root.iterdir())
    except OSError:
        return candidates
    for item in children:
        try:
            info = item.lstat()
        except OSError:
            continue
        if (item.suffix == ".log" and stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                and info.st_nlink == 1 and info.st_mtime < cutoff):
            candidates.append((item, info.st_ino, info.st_dev, info.st_size))
    return candidates


def _filesystem_snapshot(path: Path) -> dict[str, Any] | None:
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return None
    return {
        "path": str(path), "total_bytes": usage.total, "used_bytes": usage.used,
        "free_bytes": usage.free,
        "used_percent": round(100 * usage.used / usage.total, 2) if usage.total else None,
    }


def _project_filesystem(snapshot: dict[str, Any] | None, reclaimable: int) -> dict[str, Any] | None:
    if snapshot is None:
        return None
    used = max(0, snapshot["used_bytes"] - reclaimable)
    total = snapshot["total_bytes"]
    return {**snapshot, "used_bytes": used, "free_bytes": snapshot["free_bytes"] + reclaimable,
            "used_percent": round(100 * used / total, 2) if total else None}


def cleanup(home: Path, apply: bool = False, confirm: Callable[[str], str] = input, targets: set[str] | None = None) -> dict[str, Any]:
    """Preview or remove an exceptionally narrow, validated cleanup target.

    Broad cache deletion is deliberately unsupported: this tool only considers
    CampusDev's own old logs. It revalidates ownership, hard-link count,
    device/inode and symlink safety at deletion time.
    """
    selected = targets or {"campusdev-logs"}
    unsupported = sorted(selected - {"campusdev-logs"})
    candidates = _safe_log_candidates(home) if "campusdev-logs" in selected else []
    cleanup_root = home / ".cache" / "campusdev"
    safe_root = cleanup_root if not cleanup_root.is_symlink() and cleanup_root.is_dir() else home
    before = _filesystem_snapshot(safe_root)
    estimated = sum(item[3] for item in candidates)
    result: dict[str, Any] = {
        "dry_run": not apply,
        "targets": [{"id": "campusdev-logs", "selected": "campusdev-logs" in selected,
                     "purpose": "CampusDev's own regular .log files older than seven days", "supported": True}],
        "unsupported_targets": unsupported,
        "candidates": [str(path) for path, *_ in candidates],
        "estimated_reclaimable_bytes": estimated,
        "bytes": estimated,
        "filesystem_before": before,
        "filesystem_projected_after": _project_filesystem(before, estimated),
        "removed": [], "actual_reclaimed_bytes": 0,
        "note": "No browser, IDE, npm, Maven, project, credential, configuration, or Git files are cleanup targets.",
    }
    if not apply or not candidates:
        return result
    print("Proposed deletions:", *result["candidates"], sep="\n")
    if confirm("Type DELETE to remove these CampusDev log files: ") != "DELETE":
        result["confirmation"] = "not confirmed"
        return result
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    home_fd: int | None = None
    cache_fd: int | None = None
    directory_fd: int | None = None
    try:
        # Resolve every component relative to an already opened directory. This
        # closes the time-of-check/time-of-use gap between preview and unlink.
        home_fd = os.open(home, flags)
        cache_fd = os.open(".cache", flags, dir_fd=home_fd)
        directory_fd = os.open("campusdev", flags, dir_fd=cache_fd)
        cutoff = time.time() - 7 * 86400
        for item, inode, device, expected_size in candidates:
            try:
                current = os.stat(item.name, dir_fd=directory_fd, follow_symlinks=False)
                if (current.st_ino, current.st_dev) != (inode, device):
                    continue
                valid = (
                    stat.S_ISREG(current.st_mode) and current.st_uid == os.getuid()
                    and current.st_nlink == 1 and current.st_mtime < cutoff
                )
                if not valid:
                    continue
                os.unlink(item.name, dir_fd=directory_fd)
                result["removed"].append(str(item))
                result["actual_reclaimed_bytes"] += expected_size
            except (FileNotFoundError, OSError):
                continue
    finally:
        if directory_fd is not None:
            os.close(directory_fd)
        if cache_fd is not None:
            os.close(cache_fd)
        if home_fd is not None:
            os.close(home_fd)
    result["dry_run"] = False
    result["filesystem_projected_after_actual"] = _project_filesystem(
        before, result["actual_reclaimed_bytes"]
    )
    return result


def developer_caches(home: Path) -> list[dict[str, Any]]:
    return cache_usage(home)
