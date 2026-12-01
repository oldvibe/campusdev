"""Dependency-free terminal presentation. Never interpret diagnostic text as ANSI."""
import os
import re
import shutil
import sys


def safe(value):
    return ''.join(c if c.isprintable() else ' ' for c in str(value))


def size(n):
    n = float(n)
    for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB', 'PiB'):
        if abs(n) < 1024 or unit == 'PiB':
            return f'{n:.1f} {unit}'
        n /= 1024


class Terminal:
    def __init__(self, color=None):
        self.color = (sys.stdout.isatty() and 'NO_COLOR' not in os.environ and os.environ.get('TERM') != 'dumb') if color is None else color
        self.width = max(24, min(88, shutil.get_terminal_size((80, 24)).columns))

    def ink(self, text, code):
        return f'\033[{code}m{text}\033[0m' if self.color else str(text)

    def line(self):
        print(self.ink('─' * self.width, '2;36'))

    def header(self, subtitle):
        print()
        self.line()
        print(self.ink('  CAMPUS', '1;96') + self.ink('DEV', '1;97') + self.ink('  /  v0.3.0', '2;37'))
        print(self.ink('  ' + subtitle.upper(), '1;36'))
        self.line()

    def section(self, name):
        print('\n' + self.ink('  ' + safe(name).upper(), '1;96'))

    def row(self, key, value, code='37'):
        key, value = safe(key), safe(value)
        print('  ' + self.ink(key, '2;37') + '  ' + self.ink(value, code))

    def bar(self, label, percent):
        p = max(0, min(100, float(percent)))
        width = min(34, self.width - 12)
        filled = round(width * p / 100)
        color = '91' if p >= 90 else '93' if p >= 75 else '92'
        self.row(label, f'{p:.1f}% used', color)
        print('  ' + self.ink('█' * filled, color) + self.ink('░' * (width - filled), '2;37'))

    def disk(self, data):
        self.row('Path', data['path'])
        self.bar('Capacity', data['used_percent'])
        self.row('Total', size(data['total_bytes']))
        self.row('Available', size(data['free_bytes']), '92')

    def tool(self, name, value):
        if isinstance(value, dict):
            ok = value.get('ok', False)
            detail = value.get('output', '') or value.get('error', '')
        else:
            ok = bool(value)
            detail = value or 'Not found'
        self.row(name, ('[OK] ' if ok else '[!] ') + safe(detail).split('\n')[0], '92' if ok else '93')

    def generic(self, data, depth=0):
        if isinstance(data, dict):
            for k, v in data.items():
                if isinstance(v, (dict, list)):
                    self.section(k.replace('_', ' ')); self.generic(v, depth+1)
                else:
                    self.row(k.replace('_', ' '), size(v) if k.endswith('_bytes') and isinstance(v, int) else v, '91' if k == 'error' and v else '37')
        elif isinstance(data, list):
            if not data: self.row('Result', 'None')
            for item in data:
                if isinstance(item, dict): self.generic(item, depth+1)
                else: print('  • ' + safe(item))
        else: print('  ' + safe(data))

    def report(self, command, data):
        self.header(command.replace('-', ' '))
        if isinstance(data, dict) and 'error' in data and data['error']:
            self.row('Diagnostic', data['error'], '91')
        elif command == 'disk': self.disk(data)
        elif command == 'doctor':
            self.section('Storage'); self.disk(data['home_disk'])
            self.section('Developer tools')
            for name, value in data['tools'].items(): self.tool(name, value)
        elif command == 'cache':
            if not data: self.row('Result', 'No known cache directories found')
            total = sum(x['logical_bytes'] for x in data)
            self.row('Estimated total', size(total), '96')
            for item in data:
                self.row(item['path'], size(item['logical_bytes']), '93' if item['errors'] else '37')
                if item['errors']: self.row('Scan errors', item['errors'], '93')
            self.row('Mode', 'Read-only / logical sizes')
        elif command == 'memory':
            m = data['system']; total = m.get('MemTotal_bytes', 0); available = m.get('MemAvailable_bytes', 0)
            if total: self.bar('System RAM', 100 * (total-available)/total)
            for name, value in m.items(): self.row(name.replace('_bytes', ''), size(value))
            self.section('Top processes by RSS')
            for item in data['top_processes_rss_kib']: print('  '+safe(item))
            self.row('Scope', data['scope'])
        elif command == 'cpp':
            for name, value in data.items(): self.tool(name, value)
        elif command == 'setup':
            for name, value in data['tools'].items(): self.tool(name, value)
            self.section('Recommendations'); self.generic(data['suggestions'])
        elif command == 'ports' and 'output' in data:
            self.row('Scope', 'Local listening TCP/UDP sockets')
            for line in data['output'].splitlines(): print('  '+safe(line))
        else: self.generic(data)
        self.line()
        print(self.ink('  Local diagnostics  /  no telemetry', '2;37'))

    def menu(self, options):
        self.header('Developer control center')
        labels = {'doctor':'System health', 'disk':'Storage analyzer','cache':'Cache explorer','git':'Git status','docker':'Docker doctor','ports':'Local listening ports','memory':'Memory & processes','cpp':'C/C++ toolchain','setup':'Environment recommendations','project':'Project doctor','git-assistant':'Git assistant','cleanup':'Safe cleanup preview'}
        for i, name in enumerate(options, 1):
            print('  '+self.ink(f'{i:02d}', '1;96')+'  '+labels[name])
        self.line()
        print('  '+self.ink('Q', '1;96')+'   Quit')
