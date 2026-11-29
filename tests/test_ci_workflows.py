"""GitHub Actions workflows: action versions in step across files and one pinned Python for the macOS job.

The macOS job used to leave the choice to the runner image: validate.sh took the python.org framework Python
(/usr/local/bin/python3, the only one with Tk) for the tests, while the native app it builds started its embedded
server on /opt/homebrew/bin/python3, an interpreter the suite never ran on. PR #16 failed there with
"O servidor local não iniciou (/opt/homebrew/bin/python3)". Only the standard library: the files are read as text.
"""

import re
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"

# the versions brought by the Dependabot group of PR #16; a later bump updates this table together with the files
EXPECTED_MAJOR = {
    "actions/checkout": "v7",
    "actions/setup-python": "v7",
    "actions/upload-artifact": "v7",
    "github/codeql-action/init": "v4",
    "github/codeql-action/analyze": "v4",
}


def read(name: str) -> str:
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def uses(text: str):
    return re.findall(r"^\s*-?\s*uses:\s*([\w./-]+)@(\S+)", text, re.M)


class ActionVersionsTest(unittest.TestCase):
    def test_todas_as_actions_na_versao_do_dependabot(self):
        seen = {}
        for path in sorted(WORKFLOWS.glob("*.yml")):
            for action, version in uses(path.read_text(encoding="utf-8")):
                seen.setdefault(action, set()).add(version)
                if action in EXPECTED_MAJOR:
                    self.assertEqual(version, EXPECTED_MAJOR[action], f"{path.name}: {action}@{version}")
        for action, versions in seen.items():
            self.assertEqual(len(versions), 1, f"{action} em versões diferentes: {sorted(versions)}")
        self.assertIn("actions/checkout", seen)


class MacosPythonTest(unittest.TestCase):
    def setUp(self):
        self.text = read("macos.yml")

    def test_python_fixado_igual_aos_outros_jobs(self):
        setup = re.search(r"uses:\s*actions/setup-python@\S+\s*\n((?:\s+.*\n)+?)\s*-\s", self.text)
        self.assertIsNotNone(setup, "o job do macOS precisa de actions/setup-python")
        mac_version = re.search(r'python-version:\s*"([^"]+)"', setup.group(1))
        self.assertIsNotNone(mac_version)
        others = set()
        for name in ("quality.yml", "windows.yml"):
            others.update(re.findall(r'python-version:\s*"([^"]+)"', read(name)))
        self.assertEqual(others, {mac_version.group(1)}, "mesma versão de Python dos outros jobs")

    def test_testes_e_app_usam_o_mesmo_interprete(self):
        step_id = re.search(r"uses:\s*actions/setup-python@\S+\s*\n\s+id:\s*(\S+)", self.text)
        self.assertIsNotNone(step_id, "o passo setup-python precisa de id para expor python-path")
        path = "${{ steps.%s.outputs.python-path }}" % step_id.group(1)
        sensors = self.text.split("name: All sensors", 1)[1]
        # validate.sh reads PYTHON; the native app reads VULCAN_PYTHON and, with ONLY=1, ignores Homebrew and the others
        self.assertRegex(sensors, r"\n\s+PYTHON:\s*" + re.escape(path))
        self.assertRegex(sensors, r"\n\s+VULCAN_PYTHON:\s*" + re.escape(path))
        self.assertRegex(sensors, r'\n\s+VULCAN_PYTHON_ONLY:\s*"1"')
        self.assertIn("run: bash scripts/validate.sh", sensors)

    def test_falha_do_validate_vira_artefato(self):
        # validate.sh copies the evidence to VULCAN_VALIDATE_FALHA on failure; the job uploads that folder
        sensors = self.text.split("name: All sensors", 1)[1]
        self.assertRegex(sensors, r"\n\s+VULCAN_VALIDATE_FALHA:\s*\$\{\{\s*runner\.temp\s*\}\}/validate-falha\s*\n")
        upload = re.search(r"uses:\s*actions/upload-artifact@(\S+)\s*\n((?:\s+.*\n?)+)", sensors)
        self.assertIsNotNone(upload, "o job do macOS precisa subir a pasta de falha")
        self.assertEqual(upload.group(1), EXPECTED_MAJOR["actions/upload-artifact"])
        self.assertRegex(upload.group(2), r"\n?\s+if:\s*failure\(\)\s*\n")
        self.assertRegex(upload.group(2), r"\n\s+path:\s*\$\{\{\s*runner\.temp\s*\}\}/validate-falha")

    def test_mantem_runner_e_prazo(self):
        self.assertRegex(self.text, r"\n\s+runs-on:\s*macos-15\s*\n")
        self.assertRegex(self.text, r"\n\s+timeout-minutes:\s*45\s*\n")


if __name__ == "__main__":
    unittest.main()
