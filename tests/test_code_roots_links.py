"""Code roots: a chosen folder that became a link stays listed, removable and closed (CC-20261121-002 N7)."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path
from urllib.parse import urlencode

from tests.helpers import unix_only
from tests.server_helpers import ServerTestCase

ROOTS_MJS = Path(__file__).resolve().parent.parent / "vulcan_celox" / "web" / "js" / "views" / "code" / "explorer-roots.mjs"
SCRIPT = r"""
globalThis.window = {};
globalThis.location = { hash: "", search: "", pathname: "/", host: "127.0.0.1:1" };
globalThis.sessionStorage = { getItem: () => "t", setItem: () => {} };
globalThis.history = { replaceState: () => {} };
const m = await import(process.argv[1]);
const roots = [
  { path: "/a/<link>", name: "<link>", short: "~/<link>", source: "chosen", removable: true, unavailable: "link" },
  { path: "/b", name: "b", short: "~/b", source: "chosen", removable: true, unavailable: null },
];
console.log(JSON.stringify({
  options: m.rootOptions(roots, "/b"),
  removable: m.unavailableHtml("/a/<link>", true),
  fixed: m.unavailableHtml("/x", false),
}));
"""


class UnavailableRootHtmlTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node ausente")
    def test_lista_marca_indisponivel_e_aviso_oferece_tirar_da_lista(self):
        proc = subprocess.run(["node", "--input-type=module", "-e", SCRIPT, ROOTS_MJS.as_uri()],
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertIn("&lt;link&gt; · ~/&lt;link&gt; (indisponível)</option>", out["options"])
        self.assertIn(">b · ~/b</option>", out["options"])
        self.assertIn('data-ce="remove"', out["removable"])
        self.assertIn("/a/&lt;link&gt;", out["removable"])
        self.assertNotIn("<link>", out["removable"])
        self.assertNotIn('data-ce="remove"', out["fixed"])


@unix_only("links simbólicos exigem permissão especial no Windows")
class ChosenRootBecameLinkTest(ServerTestCase):
    def roots(self):
        return self.request("GET", "/api/files/roots")[1]["roots"]

    def test_raiz_que_virou_link_aparece_removivel_nao_abre_e_sai_com_delete(self):
        original = self.tmp / "projeto"
        original.mkdir()
        root = str(original.resolve())
        self.request("POST", "/api/files/roots", body={"path": root})
        moved = self.tmp / "movido"
        original.rename(moved)
        original.symlink_to(moved, target_is_directory=True)
        self.request("POST", "/api/files/roots", body={"path": str(moved)})

        entry = next((r for r in self.roots() if r["path"] == root), None)
        self.assertIsNotNone(entry, "a raiz que virou link precisa continuar na lista")
        self.assertEqual((entry["removable"], entry["exists"], entry["unavailable"], entry["source"]),
                         (True, False, "link", "chosen"))
        target = next(r for r in self.roots() if r["path"] == str(moved.resolve()))
        self.assertIsNone(target["unavailable"])

        status, data, _ = self.request("GET", "/api/files/tree?" + urlencode({"root": root}))
        self.assertEqual((status, data["reason"]), (403, "root_refused"))

        status, data, _ = self.request("DELETE", "/api/files/roots?" + urlencode({"path": root}))
        self.assertEqual(status, 200)
        paths = [r["path"] for r in data["roots"]]
        self.assertNotIn(root, paths)
        self.assertIn(str(moved.resolve()), paths, "remover o link não pode tirar a pasta para onde ele aponta")
        self.assertEqual(self.app.store.load("code_roots", []), [str(moved.resolve())])


if __name__ == "__main__":
    unittest.main()
