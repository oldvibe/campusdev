import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess


def disk(path):
    usage = shutil.disk_usage(path)
    return {'path': str(path), 'total_bytes': usage.total, 'free_bytes': usage.free,
            'used_percent': round(100 * usage.used / usage.total, 2)}


def tools():
    return {name: shutil.which(name) for name in ('git', 'cc', 'make', 'python3', 'docker', 'node', 'java')}


def git_status(path):
    if not shutil.which('git'):
        return {'error': 'Git not installed'}
    try:
        result = subprocess.run(['git', '--no-optional-locks', '-C', str(path), 'status', '--porcelain=v1', '--branch'], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'error': str(exc)}
    if result.returncode:
        return {'error': result.stderr.strip()}
    lines = result.stdout.splitlines()
    return {'branch': lines[0][3:] if lines else '', 'changed_entries': len(lines[1:])}


def cache_sizes(home):
    results = []
    for relative in ('.cache', '.local/share/Trash', '.npm', '.m2/repository', '.gradle/caches'):
        root = home / relative
        if root.is_symlink() or not root.is_dir():
            continue
        size = errors = 0
        def onerror(_):
            nonlocal errors
            errors += 1
        for base, dirs, files in os.walk(root, followlinks=False, onerror=onerror):
            for name in files:
                try:
                    item = Path(base) / name
                    if not item.is_symlink():
                        size += item.stat().st_size
                except OSError:
                    errors += 1
        results.append({'path': relative, 'logical_bytes': size, 'errors': errors})
    return sorted(results, key=lambda item: item['logical_bytes'], reverse=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only developer diagnostics; no sudo required.')
    parser.add_argument('command', choices=['doctor', 'disk', 'git', 'cache'])
    parser.add_argument('--path', type=Path, default=Path.cwd(), help='Path for disk and Git checks')
    args = parser.parse_args(argv)
    try:
        if args.command == 'doctor':
            data = {'home_disk': disk(Path.home()), 'tools': tools()}
        elif args.command == 'disk':
            data = disk(args.path)
        elif args.command == 'git':
            data = git_status(args.path)
        else:
            data = cache_sizes(Path.home())
    except OSError as exc:
        parser.exit(1, f'Error: {exc}\n')
    print(json.dumps(data, indent=2))
    return 1 if 'error' in data else 0


if __name__ == '__main__':
    raise SystemExit(main())
