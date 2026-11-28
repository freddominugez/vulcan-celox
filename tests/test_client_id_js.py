"""The Code observer gets its client id even on engines without crypto.randomUUID (WebKitGTK before 2.36)."""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

CODE = Path(__file__).resolve().parent.parent / "vulcan_celox" / "web" / "js" / "views" / "code"

SCRIPT = """
import { clientId } from %s;
const engine = globalThis.crypto;
const old = { getRandomValues: (array) => engine.getRandomValues(array) };
const out = {};
out.antigo = [clientId(old), clientId(old)];
out.atual = clientId({ randomUUID: () => "nativo", getRandomValues: () => { throw new Error("nao usar"); } });
Object.defineProperty(engine, "randomUUID", { value: undefined, configurable: true });
out.global = clientId();
console.log(JSON.stringify(out));
"""

UUID4 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


@unittest.skipUnless(shutil.which("node"), "sem node")
class ClientIdTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        module = json.dumps((CODE / "client-id.mjs").as_uri())
        run = subprocess.run(["node", "--input-type=module", "-e", SCRIPT % module], capture_output=True, text=True, timeout=30)
        cls.error = run.stderr
        cls.data = json.loads(run.stdout) if run.returncode == 0 else {}

    def test_sem_random_uuid_usa_get_random_values(self):
        ids = self.data.get("antigo", [])
        self.assertEqual(len(ids), 2, self.error)
        for value in ids + [self.data["global"]]:
            self.assertRegex(value, UUID4)
        self.assertNotEqual(ids[0], ids[1])

    def test_com_random_uuid_usa_o_nativo(self):
        self.assertEqual(self.data.get("atual"), "nativo", self.error)

    def test_observador_nao_chama_random_uuid_direto(self):
        source = (CODE / "explorer-live.mjs").read_text(encoding="utf-8")
        self.assertNotIn("randomUUID", source)
        self.assertIn("clientId()", source)


if __name__ == "__main__":
    unittest.main()
