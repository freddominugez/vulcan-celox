"""A documentação acompanha fatos do código que ela cita: hooks instalados, variáveis de ambiente, CI, licenças,
mensagens da ponte nativa e a ordem do encerramento."""
import ast
import re
import unittest
from pathlib import Path

from vulcan_celox.core.agents import attention_hook

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("pt-BR", "en")


def doc(lang, name):
    return (ROOT / "docs" / lang / name).read_text(encoding="utf-8")


class HookDePareamentoTest(unittest.TestCase):
    def test_pagina_do_hook_cita_todos_os_eventos_instalados(self):
        events = ("SessionStart", *attention_hook.EVENTS)
        for lang in LANGS:
            text = doc(lang, "pairing-hook.md")
            for event in events:
                self.assertIn(f"`hooks.{event}`", text, f"pairing-hook.md ({lang}) não cita {event}")
            self.assertIn(attention_hook.SCRIPT_NAME, text, lang)
            self.assertIn("`--instalar-hook`", doc(lang, "configuration.md"))
            row = next(line for line in doc(lang, "configuration.md").splitlines() if line.startswith("| `--instalar-hook`"))
            for event in events:
                self.assertIn(event, row, f"configuration.md ({lang}): --instalar-hook sem {event}")


class VariaveisDeAmbienteTest(unittest.TestCase):
    def test_configuration_cita_toda_variavel_vulcan_lida_pelo_app(self):
        names = set()
        for folder in ("vulcan_celox", "packaging"):
            for path in (ROOT / folder).rglob("*"):
                if not path.is_file() or "vendor" in path.parts or path.suffix not in (".py", ".swift", ".mjs", ""):
                    continue
                try:
                    names |= set(re.findall(r"\bVULCAN_[A-Z0-9_]*[A-Z0-9]\b", path.read_text(encoding="utf-8")))
                except (UnicodeDecodeError, OSError):
                    continue
        self.assertIn("VULCAN_LANGUAGE", names)
        for lang in LANGS:
            text = doc(lang, "configuration.md")
            self.assertEqual(sorted(n for n in names if f"`{n}" not in text), [], f"configuration.md ({lang})")


class CiDoMacosTest(unittest.TestCase):
    def test_contributing_diz_que_o_pull_request_roda_macos(self):
        workflow = (ROOT / ".github" / "workflows" / "macos.yml").read_text(encoding="utf-8")
        if not re.search(r"^\s+pull_request:", workflow, re.M):
            self.skipTest("o workflow de macOS não roda em pull request")
        for name, phrase, stale in (("CONTRIBUTING.pt-BR.md", "pull requests rodam macOS", "sob demanda"),
                                    ("CONTRIBUTING.md", "Pull requests run macOS", "on request")):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn(phrase, text, name)
            self.assertNotIn(stale, text, name)


class LicencasTest(unittest.TestCase):
    def test_readme_cita_cada_licenca_de_terceiros(self):
        listed = (ROOT / "vulcan_celox" / "web" / "vendor" / "LICENSES.md").read_text(encoding="utf-8")
        licenses = set(re.findall(r"^## .+ \(([A-Za-z0-9.-]+)\)$", listed, re.M))
        self.assertIn("OFL-1.1", licenses)
        for name in ("README.md", "README.pt-BR.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            section = text[text.index("vulcan_celox/web/vendor"):][:400]
            for license_id in licenses:
                self.assertIn(license_id, section, f"{name}: licença {license_id} do vendor")


def _cases(path, start):
    text = (ROOT / "packaging" / "macos" / path).read_text(encoding="utf-8")
    body = text[text.index(start):]
    body = body[:body.index("default:")]
    return re.findall(r'case "(\w+)":', body)


class ManualTecnicoTest(unittest.TestCase):
    def test_lista_todas_as_mensagens_da_ponte_nativa(self):
        kinds = _cases("main.swift", "func userContentController") + _cases("notify.swift", "static func handle")
        self.assertIn("restartServer", kinds)
        for lang, marker in (("pt-BR", "Tipos de mensagem:"), ("en", "Message types:")):
            text = doc(lang, "technical-manual.md")
            sentence = text[text.index(marker):].split("\n", 1)[0]
            self.assertEqual([k for k in kinds if f"`{k}`" not in sentence], [], f"technical-manual.md ({lang})")

    def test_encerramento_lista_as_chamadas_de_shutdown(self):
        tree = ast.parse((ROOT / "vulcan_celox" / "server" / "app.py").read_text(encoding="utf-8"))
        func = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "shutdown"
                    and node.args.args and node.args.args[0].arg == "self")
        calls = []
        for stmt in func.body:
            call = getattr(stmt, "value", None)
            if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                    and isinstance(call.func.value, ast.Attribute) and isinstance(call.func.value.value, ast.Name)):
                calls.append(f"{call.func.value.attr}.{call.func.attr}()")
        self.assertIn("data_lock.release()", calls)
        described = {"notebook_api.flush_index()"}  # escrita por extenso: "grava o índice de tarefas"
        for lang in LANGS:
            row = next(line for line in doc(lang, "technical-manual.md").splitlines() if "`VulcanApp.shutdown()`" in line)
            positions = [row.index(f"`{c}`") for c in calls if c not in described and f"`{c}`" in row]
            self.assertEqual([c for c in calls if c not in described and f"`{c}`" not in row], [], lang)
            self.assertEqual(positions, sorted(positions), f"technical-manual.md ({lang}): ordem do encerramento")


class MotorDoLinuxTest(unittest.TestCase):
    """O WebKitGTK mínimo da installation.md cobre o que a interface usa. Fontes da tabela: blocos estáticos de classe
    entraram no JavaScriptCore em https://commits.webkit.org/255173@main (Safari 16.4, WebKitGTK 2.40);
    crypto.randomUUID chegou no Safari 15.4 (WebKitGTK 2.36)."""

    def required(self):
        web = ROOT / "vulcan_celox" / "web"
        needs = [(2, 0)]
        if re.search(r"\bstatic\s*\{", (web / "vendor" / "xterm.js").read_text(encoding="utf-8")):
            needs.append((2, 40))
        for path in (web / "js").rglob("*.mjs"):
            text = path.read_text(encoding="utf-8")
            if "randomUUID(" in text and "getRandomValues" not in text:
                needs.append((2, 36))
        return max(needs)

    def test_installation_declara_um_webkitgtk_que_roda_a_interface(self):
        need = self.required()
        self.assertGreaterEqual(need, (2, 40))
        for lang in LANGS:
            found = re.findall(r"WebKitGTK (\d+)\.(\d+) (?:ou mais novo|or newer)", doc(lang, "installation.md"))
            self.assertTrue(found, f"installation.md ({lang}) não declara o WebKitGTK mínimo")
            self.assertGreaterEqual((int(found[0][0]), int(found[0][1])), need, lang)


if __name__ == "__main__":
    unittest.main()
