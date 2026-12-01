import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from campusdev.__main__ import disk, tools, git_status, cache_sizes, main

class DiagnosticsTests(unittest.TestCase):
    def test_disk(self):
        result = disk(Path.cwd())
        self.assertGreater(result['total_bytes'], 0)
        self.assertGreaterEqual(result['free_bytes'], 0)

    def test_tools(self):
        self.assertIn('git', tools())

    def test_missing_git(self):
        with patch('campusdev.__main__.shutil.which', return_value=None):
            self.assertIn('error', git_status('.'))

    def test_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / '.cache').mkdir()
            (home / '.cache' / 'sample').write_bytes(b'abc')
            (home / '.cache' / 'link').symlink_to(home / '.cache' / 'sample')
            self.assertEqual(cache_sizes(home)[0]['logical_bytes'], 3)

    def test_disk_cli(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main(['disk']), 0)
        self.assertIn('free_bytes', json.loads(output.getvalue()))

if __name__ == '__main__':
    unittest.main()
