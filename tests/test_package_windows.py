"""scripts/package_windows.py: the Windows build ships every Python module the app imports.

The old pattern "desktop_linux_gtk*" left out the module that desktop_linux.py now imports at the top, and the
installed Windows app stopped at ModuleNotFoundError. Nothing is downloaded: only the ignore filter is checked.
"""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_packager():
    spec = importlib.util.spec_from_file_location("package_windows_sob_teste", ROOT / "scripts" / "package_windows.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FiltroDoPacoteTest(unittest.TestCase):
    def test_nenhum_modulo_python_fica_de_fora(self):
        fora = load_packager().FORA
        for folder in [ROOT / "vulcan_celox", *(p for p in (ROOT / "vulcan_celox").rglob("*") if p.is_dir())]:
            if "__pycache__" in folder.parts or "ui" in folder.relative_to(ROOT).parts:
                continue
            names = [p.name for p in folder.iterdir()]
            dropped = {n for n in fora(str(folder), names) if n.endswith(".py")}
            self.assertEqual(dropped, set(), folder)

    def test_desktop_windows_importa_o_que_vai_no_pacote(self):
        source = (ROOT / "vulcan_celox" / "desktop_linux.py").read_text(encoding="utf-8")
        self.assertIn("from vulcan_celox.desktop_linux_gtk import", source)
        fora = load_packager().FORA
        self.assertNotIn("desktop_linux_gtk.py", fora(str(ROOT / "vulcan_celox"), ["desktop_linux_gtk.py"]))


if __name__ == "__main__":
    unittest.main()
