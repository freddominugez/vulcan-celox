"""Code roots: a terminal inside a Git submodule receives the approved project root (CC-20261121-002 N6)."""

import os
import shutil
import subprocess
import unittest
from urllib.parse import urlencode

from tests.server_helpers import ServerTestCase

IDENTITY = ["-c", "user.email=fixture@example.invalid", "-c", "user.name=Fixture"]


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *IDENTITY, *args], check=True, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30,
                   env={**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull})


class TerminalSubmoduleTest(ServerTestCase):
    def context(self, cwd):
        terminal = self.request("POST", "/api/terminals", body={"cwd": str(cwd)})[1]
        url = "/api/files/roots?" + urlencode({"terminal": terminal["id"]})
        return self.request("GET", url)[1]["context"]

    def project(self):
        project = self.tmp / "projeto"
        (project / ".git" / "modules" / "lib").mkdir(parents=True)
        (project / ".git" / "worktrees" / "ramo").mkdir(parents=True)
        self.request("POST", "/api/files/roots", body={"path": str(project)})
        return project

    def test_submodulo_simulado_recebe_a_raiz_do_projeto(self):
        project = self.project()
        sub = project / "lib"
        (sub / "src").mkdir(parents=True)
        (sub / ".git").write_text("gitdir: ../.git/modules/lib\n", encoding="utf-8")
        self.assertEqual(self.context(sub / "src"), {"root": str(project.resolve()), "reason": None})

    def test_worktree_simulada_nao_aprovada_continua_pedindo_escolha(self):
        project = self.project()
        tree = project / "ramo"
        tree.mkdir()
        (tree / ".git").write_text(f"gitdir: {project / '.git' / 'worktrees' / 'ramo'}\n", encoding="utf-8")
        self.assertEqual(self.context(tree), {"root": None, "reason": "choose"})

    def test_arquivo_git_ilegivel_conta_como_worktree(self):
        project = self.project()
        odd = project / "estranho"
        odd.mkdir()
        (odd / ".git").write_text("não é um gitdir\n", encoding="utf-8")
        self.assertEqual(self.context(odd), {"root": None, "reason": "choose"})

    @unittest.skipUnless(shutil.which("git"), "sem git")
    def test_submodulo_real_recebe_a_raiz_do_projeto(self):
        lib = self.tmp / "biblioteca"
        lib.mkdir()
        git(lib, "init", "-q")
        (lib / "a.txt").write_text("a", encoding="utf-8")
        git(lib, "add", "a.txt")
        git(lib, "commit", "-qm", "base")
        project = self.tmp / "app"
        project.mkdir()
        git(project, "init", "-q")
        git(project, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(lib), "vendor/lib")
        self.assertTrue((project / "vendor" / "lib" / ".git").is_file())
        self.request("POST", "/api/files/roots", body={"path": str(project)})
        self.assertEqual(self.context(project / "vendor" / "lib"), {"root": str(project.resolve()), "reason": None})


if __name__ == "__main__":
    unittest.main()
