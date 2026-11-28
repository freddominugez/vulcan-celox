"""Sidebar session list: list roles without orphan tree items; the saved state stays readable by 1.4.0."""

import shutil
import subprocess
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which("node"), "sem node")
class SessionTreeTest(unittest.TestCase):
    def test_papeis_e_preferencias(self):
        script = Path(__file__).with_name("tools") / "session_tree.mjs"
        run = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
