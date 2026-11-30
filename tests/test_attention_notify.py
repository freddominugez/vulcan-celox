"""System notification: preference, safe command and text without conversation content."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from tests.server_helpers import ServerTestCase

ROOT = Path(__file__).resolve().parent.parent
MODULE = (ROOT / "vulcan_celox" / "web" / "js" / "attention-notify.mjs").read_text(encoding="utf-8")


class PreferenciaTest(ServerTestCase):
    def test_ligado_por_padrao_e_lembrado(self):
        self.assertTrue(self.request("PATCH", "/api/preferences", {})[1]["attention_notify"])
        self.assertFalse(self.request("PATCH", "/api/preferences", {"attention_notify": False})[1]["attention_notify"])
        self.assertFalse(self.request("PATCH", "/api/preferences", {})[1]["attention_notify"])

    def test_valor_invalido(self):
        self.assertEqual(self.request("PATCH", "/api/preferences", {"attention_notify": "sim"})[0], 400)


class RotaTest(ServerTestCase):
    def post_notice(self, body, platform="linux", which="/usr/bin/notify-send"):
        with mock.patch("vulcan_celox.server.agents_api.sys.platform", platform), \
                mock.patch("vulcan_celox.server.agents_api.shutil.which", return_value=which):
            return self.request("POST", "/api/agents/notice", body)

    def notify_calls(self):
        return [list(c.argv) for c in self.fake.calls if c.argv and c.argv[0] == "notify-send"]

    def test_linux_usa_notify_send_com_separador(self):
        status, data, _ = self.post_notice({"title": "--urgency=critical", "text": "loja: sua vez"})
        self.assertEqual((status, data["sent"]), (200, True))
        self.assertEqual(self.notify_calls()[-1], ["notify-send", "--", "--urgency=critical", "loja: sua vez"])

    def test_sem_notify_send_nao_falha(self):
        self.assertFalse(self.post_notice({"title": "a", "text": "b"}, which=None)[1]["sent"])

    def test_macos_fica_com_a_casca(self):
        self.assertFalse(self.post_notice({"title": "a", "text": "b"}, platform="darwin")[1]["sent"])
        self.assertEqual(self.notify_calls(), [])

    def test_texto_limitado_e_sem_quebra(self):
        self.post_notice({"title": "a\nb", "text": "x" * 500})
        call = self.notify_calls()[-1]
        self.assertEqual((call[2], len(call[3])), ("a b", 160))

    def test_exige_token(self):
        self.assertEqual(self.request("POST", "/api/agents/notice", {"title": "a"}, token=False)[0], 401)


class TextoTest(unittest.TestCase):
    def test_aviso_nao_usa_o_texto_do_terminal(self):
        corpo = MODULE[MODULE.index("export function noticeText"):MODULE.index("export function noticesEnabled")]
        self.assertNotIn("event.text", corpo)
        self.assertNotIn("last_agent_message", MODULE)

    def test_so_avisa_com_a_janela_sem_foco(self):
        self.assertIn("if (!enabled || document.hasFocus()) return;", MODULE)


@unittest.skipUnless(shutil.which("node"), "sem node")
class FronteiraOscTest(unittest.TestCase):
    """The real modules in node: what a program writes to the terminal never reaches native() nor /api/agents/notice."""

    @classmethod
    def setUpClass(cls):
        probe = ROOT / "tests" / "tools" / "attention_notify_probe.mjs"
        out = subprocess.run(["node", str(probe)], capture_output=True, text=True, timeout=120)
        cls.out = out
        cls.data = json.loads(out.stdout.strip().splitlines()[-1]) if out.stdout.strip() else {}

    def test_rodou_sem_violacao(self):
        self.assertEqual(self.out.returncode, 0, self.out.stdout + self.out.stderr)
        self.assertTrue(self.data["ok"])

    def test_texto_do_programa_fica_no_app(self):
        for item in self.data["scenarios"]:
            self.assertEqual(item["leaks"], 0, item)
            if not item["scenario"].endswith("focus"):
                self.assertEqual(item["in_app_label"], self.data["sentinel"], item)

    def test_aviso_generico_nos_dois_caminhos(self):
        by_name = {item["scenario"]: item for item in self.data["scenarios"]}
        for name in ("native", "web"):
            self.assertEqual(by_name[name]["notices"], 4)
            self.assertEqual(by_name[name]["notice_sample"]["text"], "Uma aba do terminal pediu atenção")

    def test_com_foco_ou_desligado_nada_sai(self):
        for name in ("native-focus", "web-focus", "native-off", "web-off"):
            self.assertEqual({i["scenario"]: i for i in self.data["scenarios"]}[name]["notices"], 0, name)


if __name__ == "__main__":
    unittest.main()
