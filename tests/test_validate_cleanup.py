"""scripts/validate_cleanup.sh: on a failure validate.sh keeps its evidence; on success it leaves nothing behind.

Before, the EXIT trap deleted TMP_ROOT whatever the status, so a red CI run lost servidor.log, servidor-erro.log and
the captures. The script is loaded with bash against a fake TMP_ROOT under a temporary folder; nothing real is read.
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "validate_cleanup.sh"


@unittest.skipIf(os.name == "nt" or not shutil.which("bash"), "validate.sh e a limpeza rodam só no macOS e no Linux (no Windows o bash do PATH pode ser o do WSL)")
class ValidateCleanupTest(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="validate-cleanup-"))
        self.addCleanup(shutil.rmtree, self.base, True)
        self.tmp_root = self.base / "vulcan-validate.fake"
        logs = self.tmp_root / "home-1" / "logs"
        logs.mkdir(parents=True)
        (logs / "servidor.log").write_text("servidor subiu\n", encoding="utf-8")
        (logs / "servidor-erro.log").write_text("linha 1\nTraceback: erro final do servidor\n", encoding="utf-8")
        (self.tmp_root / "lerd-api.err").write_text("api simulada\n", encoding="utf-8")
        (self.tmp_root / "snapshot-_overview.png").write_bytes(b"\x89PNG fake")
        self.falha = self.base / "falha"

    def run_cleanup(self, status: int, falha: Path = None) -> subprocess.CompletedProcess:
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(self.base),
            "TMPDIR": str(self.base),
            "TMP_ROOT": str(self.tmp_root),
            "VULCAN_VALIDATE_FALHA": str(falha or self.falha),
            "VULCAN_CELOX_HOME": str(self.base / "home"),
            "VULCAN_KEYSTORE": "memory",
            "CODEX_HOME": str(self.base / "codex"),
            "CLAUDE_CONFIG_DIR": str(self.base / "claude"),
        }
        # same shape as validate.sh: set -e, the trap reads $? first and keeps it as the exit code
        code = ('set -euo pipefail; . "$1"; '
                'on_exit() { local status=$?; validate_cleanup "$status"; exit "$status"; }; '
                'trap on_exit EXIT; exit "$2"')
        return subprocess.run(["bash", "-c", code, "cleanup", str(SCRIPT), str(status)],
                              env=env, capture_output=True, text=True, timeout=30)

    def test_falha_preserva_logs_e_mostra_o_fim_do_erro(self):
        proc = self.run_cleanup(1)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertIn(f"logs preservados em {self.falha}", proc.stdout)
        self.assertIn("Traceback: erro final do servidor", proc.stdout)
        self.assertIn("processos vulcan_celox restantes", proc.stdout)
        self.assertEqual((self.falha / "home-1" / "logs" / "servidor.log").read_text(encoding="utf-8"),
                         "servidor subiu\n")
        self.assertTrue((self.falha / "home-1" / "logs" / "servidor-erro.log").is_file())
        self.assertTrue((self.falha / "lerd-api.err").is_file())
        self.assertTrue((self.falha / "capturas" / "snapshot-_overview.png").is_file())
        self.assertFalse(self.tmp_root.exists(), "TMP_ROOT continua sendo apagado na falha")

    def test_sucesso_apaga_tudo_e_nao_cria_pasta_de_falha(self):
        proc = self.run_cleanup(0)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(self.tmp_root.exists())
        self.assertFalse(self.falha.exists())
        self.assertNotIn("logs preservados", proc.stdout)

    def test_codigo_de_saida_original_se_mantem(self):
        self.assertEqual(self.run_cleanup(3).returncode, 3)

    def test_falha_anterior_e_substituida(self):
        self.falha.mkdir()
        (self.falha / ".vulcan-validate-falha").write_text("", encoding="utf-8")
        (self.falha / "velho.log").write_text("de outra execução\n", encoding="utf-8")
        self.run_cleanup(1)
        self.assertFalse((self.falha / "velho.log").exists())
        self.assertTrue((self.falha / "home-1" / "logs" / "servidor.log").is_file())

    def test_pasta_alheia_nao_e_esvaziada(self):
        alheia = self.base / "alheia"
        alheia.mkdir()
        (alheia / "importante.txt").write_text("não é do validate\n", encoding="utf-8")
        proc = self.run_cleanup(1, falha=alheia)
        self.assertEqual(proc.returncode, 1)
        self.assertTrue((alheia / "importante.txt").is_file())
        self.assertNotIn(f"logs preservados em {alheia}\n", proc.stdout)
        self.assertIn(f"logs preservados em {alheia}.", proc.stdout)


class ValidateShUsesCleanupTest(unittest.TestCase):
    def test_trap_le_o_status_na_primeira_linha_e_carrega_o_script(self):
        text = (ROOT / "scripts" / "validate.sh").read_text(encoding="utf-8")
        self.assertIn('. "$ROOT/scripts/validate_cleanup.sh"', text)
        body = text.split("on_exit() {", 1)[1].lstrip("\n")
        self.assertTrue(body.lstrip().startswith("local status=$?"), "o trap precisa ler $? na primeira linha")
        self.assertIn('validate_cleanup "$status"', body.split("}", 1)[0])
        self.assertIn("trap on_exit EXIT", text)
        self.assertIn("VULCAN_VALIDATE_FALHAR_APOS_SNAPSHOT", text)


if __name__ == "__main__":
    unittest.main()
