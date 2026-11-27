"""Installer orchestration checks; package and environment commands are stubbed."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

STUB = '''import json, os, pathlib, shutil, sys
name = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
with open(os.environ['INSTALL_LOG'], 'a') as log:
    log.write(json.dumps([name, args]) + '\\n')
if name == 'id':
    print(os.environ.get('INSTALL_UID', '1000'))
elif name == 'sudo':
    sys.exit(int(os.environ.get('INSTALL_PACKAGE_STATUS', '0')))
elif name == 'python' and args[:2] == ['-m', 'venv']:
    target = pathlib.Path(args[-1]) / 'bin/python'
    target.parent.mkdir(parents=True)
    shutil.copyfile(sys.argv[0], target)
    target.chmod(0o755)
elif name == 'python' and args[:1] == ['-c']:
    sys.exit(int(os.environ.get('INSTALL_QT_STATUS', '0')))
elif name == 'python' and args[:2] == ['-m', 'pip']:
    sys.exit(int(os.environ.get('INSTALL_PIP_STATUS', '0')))
'''


class InstallerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='reminica-installer-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root/'checkout with spaces 日本'
        self.project.mkdir()
        self.bin = self.root/'bin'
        self.bin.mkdir()
        script = (Path(__file__).parents[1]/'install.sh').read_text()
        # Redirect the fixed system interpreter to the test double, too.
        script = script.replace('SYSTEM_PYTHON=/usr/bin/python', f'SYSTEM_PYTHON="{self.bin}/python"')
        (self.project/'install.sh').write_text(script)
        for name in ('id', 'sudo', 'pacman', 'python', 'update-desktop-database'):
            path = self.bin/name
            path.write_text(f'#!{sys.executable}\n'+STUB)
            path.chmod(0o755)
        self.log = self.root/'commands.jsonl'
        self.env = dict(os.environ, PATH=str(self.bin)+os.pathsep+os.environ['PATH'], INSTALL_LOG=str(self.log))

    def run_installer(self, **changes):
        result = subprocess.run(['/bin/sh', str(self.project/'install.sh')], cwd=self.root,
                                env=dict(self.env, **changes), capture_output=True, text=True, timeout=15)
        calls = [json.loads(line) for line in self.log.read_text().splitlines()]
        return result, calls

    def test_install_and_rerun(self):
        result, calls = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(['sudo', ['pacman', '-S', '--needed', 'python', 'python-pip', 'ffmpeg', 'pyside6',
                              'qt6-multimedia-ffmpeg', 'qt6-svg', 'qt6-wayland', 'xcb-util-cursor']], calls)
        self.assertIn(['python', ['-m', 'venv', '--system-site-packages', str(self.project/'.venv')]], calls)
        self.assertIn(['python', ['-m', 'pip', '--python', str(self.project/'.venv/bin/python'),
                                 'install', '--no-deps', '--editable', str(self.project)]], calls)
        self.assertIn(['python', [str(self.project/'packaging/install-desktop.py')]], calls)
        self.log.write_text('')
        result, calls = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any(args[:2] == ['-m', 'venv'] for _, args in calls))

    def test_root_and_package_failure_stop_early(self):
        result, calls = self.run_installer(INSTALL_UID='0')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any(name == 'sudo' for name, _ in calls))
        self.log.write_text('')
        result, calls = self.run_installer(INSTALL_PACKAGE_STATUS='42')
        self.assertEqual(result.returncode, 42)
        self.assertFalse(any(name == 'python' for name, _ in calls))

    def test_pip_failure_skips_launcher(self):
        result, calls = self.run_installer(INSTALL_PIP_STATUS='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(['python', [str(self.project/'packaging/install-desktop.py')]], calls)

    def test_incompatible_environment_is_preserved(self):
        result, _ = self.run_installer()
        self.assertEqual(result.returncode, 0)
        sentinel = self.project/'.venv/keep-me'
        sentinel.write_text('existing environment')
        self.log.write_text('')
        result, calls = self.run_installer(INSTALL_QT_STATUS='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Move it aside', result.stderr)
        self.assertEqual(sentinel.read_text(), 'existing environment')
        self.assertFalse(any(args[:2] == ['-m', 'pip'] for _, args in calls))
