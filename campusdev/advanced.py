"""Local diagnostics; no privileged operations or network probes."""
import os
import shutil
import subprocess
import stat
from pathlib import Path


def run(args, cwd=None):
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=10)
        return {'ok': p.returncode == 0, 'output': p.stdout.strip(), 'error': p.stderr.strip()}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'ok': False, 'error': str(exc), 'output': ''}


def docker_doctor():
    if not shutil.which('docker'):
        return {'available': False, 'advice': 'Docker CLI unavailable; ask your administrator about access.'}
    return {'available': True, 'version': run(['docker', '--version']),
            'compose': run(['docker', 'compose', 'version']),
            'containers': run(['docker', 'ps', '-a', '--format', '{{.Names}} {{.Status}}'])}


def ports():
    if not shutil.which('ss'):
        return {'error': 'ss unavailable (usually provided by iproute2).'}
    return run(['ss', '-H', '-lntu'])


def memory():
    fields = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key, _, value = line.partition(':')
        if key in ('MemTotal', 'MemAvailable', 'SwapTotal', 'SwapFree'):
            fields[key + '_bytes'] = int(value.split()[0]) * 1024
    processes = run(['ps', '-eo', 'pid,comm,rss', '--sort=-rss'])
    return {'system': fields, 'top_processes_rss_kib': processes['output'].splitlines()[:11],
            'scope': 'System-visible memory, not necessarily your cgroup limit.'}


def compilers():
    return {name: run([name, '--version']) if shutil.which(name) else {'ok': False, 'error': 'Not found'}
            for name in ('cc', 'gcc', 'clang', 'c++', 'g++', 'make', 'gdb')}


def environment():
    return {'tools': {n: shutil.which(n) for n in ('python3', 'git', 'node', 'npm', 'java', 'mvn', 'make', 'cc')},
            'suggestions': ['For Python: python3 -m venv .venv (then activate it).',
                            'Use $HOME/.local/bin for user-owned executables; add it to PATH if needed.',
                            'For Node or Java, use campus-approved user-space installations.',
                            'No downloads or shell configuration changes are performed.']}


def project_doctor(path):
    markers = {'pom.xml': 'mvn', 'package.json': 'npm', 'pyproject.toml': 'python3',
               'requirements.txt': 'python3', 'Makefile': 'make', 'makefile': 'make',
               'build.gradle': 'gradle', 'Cargo.toml': 'cargo', 'go.mod': 'go'}
    return {'path': str(path), 'projects': [{'marker': f, 'tool': t, 'available': bool(shutil.which(t))}
                                           for f, t in markers.items() if (path / f).is_file()],
            'note': 'No builds, dependency installation or project scripts executed.'}


def git_assistant(path):
    from .__main__ import git_status
    status = git_status(path)
    if 'error' in status:
        return {'status': status, 'advice': ['Check git installation and whether this is a Git repository.']}
    advice = []
    if status['changed_entries']:
        advice.append('Review git status and git diff before staging or switching branches.')
    if 'ahead' in status['branch']:
        advice.append('Local commits are ahead of the last known upstream state.')
    if 'behind' in status['branch']:
        advice.append('Upstream was ahead at last fetch; review changes before integrating.')
    if 'HEAD (no branch)' in status['branch']:
        advice.append('Detached HEAD: create a branch before making new work.')
    return {'status': status, 'advice': advice or ['No obvious issue in cached local status.'],
            'note': 'Does not fetch, push, merge or change files.'}


def cleanup(home, apply=False, confirm=input):
    """Only remove old, regular .log files in CampusDev's own cache; never general caches."""
    import time
    root = home / '.cache' / 'campusdev'
    if any(p.is_symlink() for p in (home, home / '.cache', root)) or not root.is_dir():
        return {'candidates': [], 'removed': [], 'note': 'No safe CampusDev cache directory found.'}
    cutoff = time.time() - 7 * 86400
    candidates = []
    for p in root.glob('*.log'):
        s = p.lstat()
        if stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and s.st_nlink == 1 and s.st_mtime < cutoff:
            candidates.append((p, s.st_ino, s.st_dev, s.st_size))
    result = {'candidates': [str(p) for p, *_ in candidates], 'bytes': sum(x[3] for x in candidates), 'removed': []}
    if not apply or not candidates:
        return result
    print('Proposed deletions:', *result['candidates'], sep='\n')
    if confirm('Type DELETE to remove these CampusDev log files: ') != 'DELETE':
        return result
    # Anchor operations to opened directories, rejecting symlink traversal.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with os.fdopen(os.open('/dev/null', os.O_RDONLY), 'rb'):
        h = os.open(home, flags)
        try:
            c = os.open('.cache', flags, dir_fd=h)
            try:
                d = os.open('campusdev', flags, dir_fd=c)
                try:
                    for p, inode, dev, _ in candidates:
                        try:
                            s = os.stat(p.name, dir_fd=d, follow_symlinks=False)
                            if (s.st_ino, s.st_dev) == (inode, dev) and stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and s.st_nlink == 1 and s.st_mtime < cutoff:
                                os.unlink(p.name, dir_fd=d)
                                result['removed'].append(str(p))
                        except FileNotFoundError:
                            continue
                finally:
                    os.close(d)
            finally:
                os.close(c)
        finally:
            os.close(h)
    return result
