"""Code screen of a terminal tab: empty viewer hint and room for the Codex draft, running the real modules in node."""

import shutil
import subprocess
import unittest
from pathlib import Path

TOOLS = Path(__file__).with_name("tools")


def run_tool(name):
    return subprocess.run(["node", str(TOOLS / name)], capture_output=True, text=True, timeout=30)


@unittest.skipUnless(shutil.which("node"), "sem node")
class SessionCodeTest(unittest.TestCase):
    def test_coluna_fechada_aponta_para_arquivos(self):
        run = run_tool("session_code_hint.mjs")
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_janela_baixa_reduz_o_campo_sem_fechar_o_compositor(self):
        run = run_tool("session_code_composer.mjs")
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_altura_minima_do_campo_cede_na_janela_baixa(self):
        css = (Path(__file__).resolve().parent.parent / "vulcan_celox" / "web" / "styles" / "explorer.css").read_text(encoding="utf-8")
        block = css.split("@media (max-height: 559px)", 1)
        self.assertEqual(len(block), 2, "sem regra para janela baixa")
        self.assertIn("textarea.codex-input { min-height: 0; }", block[1].split("}\n}", 1)[0] + "}")

    def test_abertura_da_pasta_nao_fixa_o_texto_da_arvore(self):
        source = (Path(__file__).resolve().parent.parent / "vulcan_celox" / "web" / "js" / "terminal-code.mjs").read_text(encoding="utf-8")
        self.assertNotIn('t("Clique num arquivo da árvore', source)
        self.assertIn("this.showPickHint();", source)


if __name__ == "__main__":
    unittest.main()
