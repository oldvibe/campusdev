import os
import tempfile
import threading
import unittest
from pathlib import Path

from campusdev.storage import scan_directory


class StorageTests(unittest.TestCase):
    def test_scan_excludes_symlinks_and_deduplicates_hard_links(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.bin"
            source.write_bytes(b"1234567")
            os.link(source, root / "same-content.bin")
            (root / "link.bin").symlink_to(source)
            node_modules = root / "node_modules"
            node_modules.mkdir()
            (node_modules / "package.bin").write_bytes(b"1234")

            report = scan_directory(root, depth=4, time_limit=2)

            self.assertEqual(report["logical_bytes"], 11)
            self.assertTrue(report["complete"])
            self.assertTrue(any(item["artifact"] == "Node.js dependencies" for item in report["developer_artifacts"]))

    def test_depth_limit_is_explicitly_partial(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            nested = root / "one" / "two"
            nested.mkdir(parents=True)
            (nested / "content").write_bytes(b"x")

            report = scan_directory(root, depth=0, time_limit=2)

            self.assertTrue(report["truncated"])
            self.assertFalse(report["complete"])
            self.assertEqual(report["logical_bytes"], 0)

    def test_pre_cancelled_scan_returns_partial_result(self):
        with tempfile.TemporaryDirectory() as temporary:
            event = threading.Event()
            event.set()
            report = scan_directory(Path(temporary), cancel_event=event)
            self.assertTrue(report["cancelled"])
            self.assertFalse(report["complete"])

    def test_non_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            item = Path(temporary) / "file"
            item.write_text("x")
            self.assertIn("error", scan_directory(item))
