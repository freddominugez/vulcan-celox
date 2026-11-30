"""The Markdown manual in the three languages is exactly what scripts/manual_md.py generates from the Help."""

import importlib.util
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("manual_md", ROOT / "scripts" / "manual_md.py")
manual_md = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(manual_md)


class ManualIgualAAjudaTest(unittest.TestCase):
    def test_tres_linguas(self):
        self.assertEqual(sorted(manual_md.LANGS), ["en", "es", "pt"])
        with tempfile.TemporaryDirectory() as tmp:
            for lang, cfg in manual_md.LANGS.items():
                with self.subTest(lang=lang):
                    target = Path(tmp) / f"{lang}.md"
                    with redirect_stdout(StringIO()):
                        manual_md.write(lang, target)
                    self.assertEqual(target.read_text(encoding="utf-8"), cfg["out"].read_text(encoding="utf-8"),
                                     f"{cfg['out'].relative_to(ROOT)} desatualizado: rode python3 scripts/manual_md.py")


if __name__ == "__main__":
    unittest.main()
