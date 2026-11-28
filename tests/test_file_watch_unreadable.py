"""The live watch tells a folder it cannot read apart from an empty one (OBS-WATCH-PERM, part of N1): a folder without
read permission is reported in `unreadable`, an empty folder is not, and the state clears once the folder can be read."""

import json
import os
import shutil
import subprocess
import time
import unittest
from pathlib import Path
from urllib.parse import quote

from tests.helpers import TempDirTestCase
from tests.server_helpers import ServerTestCase
from vulcan_celox.core.file_tree import Ignored
from vulcan_celox.core.file_watch import RootWatch

AS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0
needs_posix_permissions = unittest.skipUnless(os.name != "nt" and not AS_ROOT,
                                              "exige permissões POSIX efetivas (não Windows, não root)")


def wait_for(check, seconds=4.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = check()
        if value:
            return value
        time.sleep(0.02)
    return check()


@needs_posix_permissions
class UnreadableWatchTest(TempDirTestCase):
    def setUp(self):
        super().setUp()
        (self.tmp / "proj").mkdir()
        self.proj = (self.tmp / "proj").resolve()
        (self.proj / "vazia").mkdir()
        (self.proj / "fechada").mkdir()
        (self.proj / "fechada" / "dentro.txt").write_text("x", encoding="utf-8")
        (self.proj / "a.txt").write_text("a", encoding="utf-8")

    def start(self):
        watch = RootWatch(str(self.proj), lambda _root: Ignored(set()), 1, low=0.02, high=0.05)
        watch.start()
        self.addCleanup(lambda: (watch.stop(), watch.thread.join(3)))
        self.assertTrue(watch.ready.wait(5))
        return watch

    def lock(self, path, mode):
        os.chmod(path, mode)
        self.addCleanup(os.chmod, path, 0o755)
        with self.assertRaises(PermissionError):
            os.listdir(path)  # the scenario is real

    def test_pasta_sem_permissao_aparece_e_pasta_vazia_nao(self):
        self.lock(self.proj / "fechada", 0o311)
        watch = self.start()
        data = watch.poll(None, [], "")
        self.assertEqual((data["unreadable"], data["unreadable_count"]), (["fechada"], 1))
        self.assertNotIn("vazia", data["unreadable"])

    def test_estado_some_quando_a_permissao_volta(self):
        self.lock(self.proj / "fechada", 0o311)
        watch = self.start()
        self.assertEqual(watch.poll(None, [], "")["unreadable"], ["fechada"])
        os.chmod(self.proj / "fechada", 0o755)
        data = wait_for(lambda: (lambda d: d if not d["unreadable"] else None)(watch.poll(None, [], "")))
        self.assertIsNotNone(data)
        self.assertEqual((data["unreadable"], data["unreadable_count"]), ([], 0))

    def test_pasta_que_perde_a_permissao_nao_vira_exclusao(self):
        watch = self.start()
        cursor = watch.poll(None, [], "")["cursor"]
        self.assertEqual(watch.poll(None, [], "")["unreadable"], [])
        self.lock(self.proj / "fechada", 0o311)
        data = wait_for(lambda: (lambda d: d if d["unreadable"] else None)(watch.poll(cursor, [], "")))
        self.assertEqual(data["unreadable"], ["fechada"])
        self.assertEqual(data["events"], [])  # what was inside is kept, not announced as deleted

    def test_raiz_sem_permissao_de_leitura(self):
        self.lock(self.proj, 0o311)
        watch = self.start()
        data = watch.poll(None, [], "")
        self.assertEqual(data["unreadable"], [""])
        self.assertFalse(data["missing"])


@needs_posix_permissions
class UnreadableRouteTest(ServerTestCase):
    def test_rota_changes_informa_pasta_sem_permissao(self):
        project = self.tmp / "proj"
        (project / "fechada").mkdir(parents=True)
        (project / "vazia").mkdir()
        root = str(project.resolve())
        self.assertEqual(self.request("POST", "/api/files/roots", body={"path": root})[0], 200)
        os.chmod(project / "fechada", 0o311)
        self.addCleanup(os.chmod, project / "fechada", 0o755)
        status, data = self.request("GET", f"/api/files/changes?root={quote(root)}&source=disk")[:2]
        self.assertEqual(status, 200, data)
        self.assertEqual((data["unreadable"], data["unreadable_count"]), (["fechada"], 1))


WEB = Path(__file__).resolve().parent.parent / "vulcan_celox" / "web"
LIVE = WEB / "js" / "views" / "code" / "code-live.mjs"
NOTICE_SCRIPT = """
import { unreadableNotice } from %s;
const pt = (text, values) => values ? text.replace(/\\{(\\w+)\\}/g, (all, k) => (k in values ? String(values[k]) : all)) : text;
console.log(JSON.stringify({
  nada: unreadableNotice({ unreadable: [], unreadable_count: 0 }, pt),
  antigo: unreadableNotice({ events: [] }, pt),
  raiz: unreadableNotice({ unreadable: [""], unreadable_count: 1 }, pt),
  uma: unreadableNotice({ unreadable: ["fechada"], unreadable_count: 1 }, pt),
  varias: unreadableNotice({ unreadable: ["a", "b/c"], unreadable_count: 3 }, pt),
}));
"""


@unittest.skipUnless(shutil.which("node"), "sem node")
class UnreadableNoticeTest(unittest.TestCase):
    """The screens show the state: the legacy Code screen in its status bar, the terminal's Code column in its notices."""

    def test_aviso_distingue_raiz_uma_e_varias_pastas(self):
        run = subprocess.run(["node", "--input-type=module", "-e", NOTICE_SCRIPT % json.dumps(LIVE.as_uri())],
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        d = json.loads(run.stdout)
        self.assertIsNone(d["nada"])
        self.assertIsNone(d["antigo"])  # a server without the field shows nothing, as before
        self.assertEqual(d["raiz"]["text"], "Sem permissão para ler a pasta: as mudanças não aparecem")
        self.assertEqual(d["uma"], {"text": "Sem permissão para ler 1 pasta: as mudanças nela não aparecem",
                                    "title": "Pastas sem permissão de leitura: fechada"})
        self.assertEqual(d["varias"], {"text": "Sem permissão para ler 3 pastas: as mudanças nelas não aparecem",
                                       "title": "Pastas sem permissão de leitura: a, b/c, …"})

    def test_as_duas_telas_de_codigo_mostram_o_aviso(self):
        legacy = (WEB / "js" / "views" / "code-explorer.mjs").read_text(encoding="utf-8")
        column = (WEB / "js" / "terminal-code.mjs").read_text(encoding="utf-8")
        roots = (WEB / "js" / "views" / "code" / "explorer-roots.mjs").read_text(encoding="utf-8")
        self.assertIn("unreadableNotice(data, t)", legacy)
        self.assertIn("this.unreadable)", legacy)  # passed to statusHtml
        self.assertIn("esc(unreadable.text)", roots)
        self.assertIn("unreadableNotice(data, t)", column)
        for lang in ("en", "es"):
            catalog = json.loads((WEB / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
            for key in ("Sem permissão para ler a pasta: as mudanças não aparecem",
                        "Sem permissão para ler 1 pasta: as mudanças nela não aparecem",
                        "Sem permissão para ler {n} pastas: as mudanças nelas não aparecem",
                        "Pastas sem permissão de leitura: {list}"):
                self.assertIn(key, catalog, lang)


if __name__ == "__main__":
    unittest.main()
