import contextlib
import io
import json
import unittest
from campusdev.__main__ import main
from campusdev.ui import Terminal, safe, size

class UITests(unittest.TestCase):
    def test_pretty_disk(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(['disk','--pretty','--no-color']),0)
        self.assertIn('CAMPUSDEV', out.getvalue())
        self.assertIn('Available', out.getvalue())
        self.assertNotIn('\x1b', out.getvalue())
    def test_json(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out): main(['disk','--json'])
        self.assertIn('total_bytes', json.loads(out.getvalue()))
    def test_safe(self):
        self.assertNotIn('\x1b',safe('\x1b[31m'))
    def test_size(self):
        self.assertEqual(size(1024),'1.0 KiB')
    def test_bar(self):
        out=io.StringIO()
        with contextlib.redirect_stdout(out): Terminal(False).bar('RAM',95)
        self.assertIn('95.0%',out.getvalue())
    def test_special_reports_render_without_ansi(self):
        ui = Terminal(False)
        out = io.StringIO()
        cpu = {'model': 'CPU', 'physical_cores': 1, 'logical_cores': 2, 'utilization_percent': 10,
               'load_averages': [1, 2, 3], 'per_core_utilization_percent': [10], 'top_processes': []}
        memory = {'utilization_percent': 20, 'total_bytes': 1024, 'available_bytes': 512,
                  'swap_used_bytes': 0, 'swap_total_bytes': 0, 'top_processes': [], 'scope': 'local'}
        network = {'interfaces': [], 'listening_ports': {'available': False, 'error': 'denied'}, 'scope': 'local'}
        with contextlib.redirect_stdout(out):
            ui.report('cpu', cpu)
            ui.report('memory', memory)
            ui.report('network', network)
        self.assertIn('TOP PROCESSES BY CPU', out.getvalue())
        self.assertIn('denied', out.getvalue())
        self.assertNotIn('\x1b', out.getvalue())
