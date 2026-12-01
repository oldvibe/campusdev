import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from . import advanced
from .ui import Terminal
import sys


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
    parser.add_argument('command', choices=['doctor', 'disk', 'git', 'cache', 'cleanup', 'docker', 'ports', 'memory', 'cpp', 'setup', 'dashboard', 'project', 'git-assistant'])
    parser.add_argument('--path', type=Path, default=Path.cwd(), help='Path for disk and Git checks')
    parser.add_argument('--apply', action='store_true', help='Request confirmed cleanup of old CampusDev logs only')
    parser.add_argument('--json', action='store_true', help='Machine-readable output')
    parser.add_argument('--pretty', action='store_true', help='Formatted terminal output even when redirected')
    parser.add_argument('--no-color', action='store_true', help='Disable ANSI colors')
    args = parser.parse_args(argv)
    if args.json and args.pretty:
        parser.error('--json and --pretty are mutually exclusive')
    if args.json and (args.command == 'dashboard' or args.apply):
        parser.error('--json cannot be combined with interactive commands')
    ui = Terminal(False if args.no_color else None)
    if args.apply and args.command != 'cleanup':
        parser.error('--apply is only supported for cleanup')
    if args.command == 'dashboard':
        options = ['doctor', 'disk', 'cache', 'git', 'docker', 'ports', 'memory', 'cpp', 'setup', 'project', 'git-assistant', 'cleanup']
        while True:
            ui.menu(options)
            try:
                choice = input('Select number (q to quit): ').strip()
            except (EOFError, KeyboardInterrupt):
                return 0
            if choice.lower() == 'q':
                return 0
            if choice.isdigit() and 1 <= int(choice) <= len(options):
                main([options[int(choice)-1], '--path', str(args.path), '--pretty'] + (['--no-color'] if args.no_color else []))
            else:
                print('Invalid selection')
    try:
        if args.command == 'doctor':
            data = {'home_disk': disk(Path.home()), 'tools': tools()}
        elif args.command == 'disk':
            data = disk(args.path)
        elif args.command == 'git':
            data = git_status(args.path)
        elif args.command == 'cache':
            data = cache_sizes(Path.home())
        else:
            actions = {'cleanup': lambda: advanced.cleanup(Path.home(), args.apply),
                       'docker': advanced.docker_doctor, 'ports': advanced.ports,
                       'memory': advanced.memory, 'cpp': advanced.compilers,
                       'setup': advanced.environment, 'project': lambda: advanced.project_doctor(args.path),
                       'git-assistant': lambda: advanced.git_assistant(args.path)}
            data = actions[args.command]()
    except (OSError, EOFError, KeyboardInterrupt) as exc:
        parser.exit(1, f'Error: {exc}\n')
    if args.json or (not args.pretty and not sys.stdout.isatty()):
        print(json.dumps(data, indent=2))
    else:
        ui.report(args.command, data)
    return 1 if 'error' in data else 0


if __name__ == '__main__':
    raise SystemExit(main())
