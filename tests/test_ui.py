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
