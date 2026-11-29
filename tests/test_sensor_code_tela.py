"""The legacy Code screen sensor (tests/tools/sensor_code_tela.js, run by scripts/sensores_interface.sh) says which step
it stopped at when it fails (N17): run in node against a fake page, it never reaches the end and its pending error
names the step, what it was waiting for, and when the previous step passed."""

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SENSOR = Path(__file__).resolve().parent / "tools" / "sensor_code_tela.js"
BOOT = "import('./js/api.mjs')"

# A page where the tree shows `rows` and nothing else ever appears: the sensor must stop and say where.
SCRIPT = r"""
const fs = await import("node:fs");
const [sensorPath, rowsJson] = process.argv.slice(2);
const rows = JSON.parse(rowsJson);
const clicked = [];
const fakeRow = (name) => ({
  classList: { contains: () => false },
  querySelector: (sel) => (sel === ".wb-title" ? { textContent: name, click: () => clicked.push(name) } : null),
});
globalThis.window = globalThis;
window.__vtErrors = [];
window.__ROOT = "/tmp/proj";
globalThis.location = { hash: "" };
globalThis.KeyboardEvent = class {};
globalThis.document = {
  querySelectorAll: (sel) => (sel === ".ce-tree .wb-row" ? rows.map(fakeRow) : []),
  querySelector: () => null,
  documentElement: { scrollWidth: 0 },
};
globalThis.__api = { post: async () => ({}) };
const source = fs.readFileSync(sensorPath, "utf8");
(0, eval)(source.split("import('./js/api.mjs')").join("Promise.resolve(globalThis.__api)"));
await new Promise((resolve) => setTimeout(resolve, 900));
console.log(JSON.stringify({ errors: window.__vtErrors, hash: location.hash, clicked }));
process.exit(0);
"""


@unittest.skipUnless(shutil.which("node"), "sem node")
class SensorCodeTelaTest(unittest.TestCase):
    def run_sensor(self, rows):
        source = SENSOR.read_text(encoding="utf-8")
        self.assertEqual(source.count(BOOT), 1, "o sensor carrega a API num ponto só")
        with tempfile.TemporaryDirectory(prefix="vulcan-sensor-") as tmp:
            script = Path(tmp) / "run.mjs"
            script.write_text(SCRIPT, encoding="utf-8")
            run = subprocess.run(["node", str(script), str(SENSOR), json.dumps(rows)], capture_output=True, text=True,
                                 timeout=60, cwd=tmp)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout)

    def pending(self, data):
        found = [e for e in data["errors"] if e.startswith("tela Code incompleta")]
        self.assertEqual(len(found), 1, data["errors"])
        return found[0]

    def test_parado_no_primeiro_passo_diz_o_que_esperava(self):
        data = self.run_sensor([])
        self.assertTrue(data["hash"].startswith("#/codigo/"))
        text = self.pending(data)
        self.assertRegex(text, r"parou no passo 1 de 16 \(árvore com src, \.env e link-fora\); tela aberta em \d+ ms")

    def test_parado_mais_adiante_diz_o_passo_e_quando_o_anterior_passou(self):
        data = self.run_sensor(["src", ".env", "link-fora", "<img src=x onerror=window.__xss=1>.php"])
        self.assertEqual(data["clicked"], [".env"])
        text = self.pending(data)
        match = re.search(r"parou no passo 3 de 16 \(aviso de arquivo sensível\); passo 2 concluído em (\d+) ms", text)
        self.assertIsNotNone(match, text)
        self.assertNotIn("rótulos dos passos desalinhados", " ".join(data["errors"]))


if __name__ == "__main__":
    unittest.main()
