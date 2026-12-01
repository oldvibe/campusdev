import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from campusdev import advanced

class AdvancedTests(unittest.TestCase):
    def test_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp); root=home/'.cache'/'campusdev'; root.mkdir(parents=True)
            old=root/'old.log'; old.write_text('old'); os.utime(old,(time.time()-900000,)*2)
            fresh=root/'fresh.log'; fresh.write_text('fresh')
            link=root/'link.log'; link.symlink_to(old)
            self.assertEqual(len(advanced.cleanup(home)['candidates']),1)
            self.assertTrue(old.exists())
            advanced.cleanup(home, True, lambda _: 'no'); self.assertTrue(old.exists())
            advanced.cleanup(home, True, lambda _: 'DELETE'); self.assertFalse(old.exists()); self.assertTrue(fresh.exists()); self.assertTrue(link.is_symlink())
    def test_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'pom.xml').touch(); (p/'package.json').touch()
            self.assertEqual(len(advanced.project_doctor(p)['projects']),2)
    def test_no_docker(self):
        with patch('campusdev.advanced.shutil.which',return_value=None):
            self.assertFalse(advanced.docker_doctor()['available'])
    def test_no_ports_tool(self):
        with patch('campusdev.advanced.shutil.which',return_value=None):
            self.assertIn('error',advanced.ports())
    def test_compilers(self):
        with patch('campusdev.advanced.shutil.which',return_value=None):
            self.assertFalse(advanced.compilers()['gcc']['ok'])
    def test_setup(self):
        self.assertIn('suggestions',advanced.environment())
    def test_git_assistant(self):
        with patch('campusdev.__main__.git_status',return_value={'branch':'main [ahead 1]','changed_entries':1}):
            self.assertEqual(len(advanced.git_assistant(Path.cwd())['advice']),2)
    def test_memory(self):
        self.assertGreater(advanced.memory()['system']['MemTotal_bytes'],0)
    def test_dashboard(self):
        from campusdev.__main__ import main
        with patch('builtins.input',return_value='q'):
            self.assertEqual(main(['dashboard']),0)
