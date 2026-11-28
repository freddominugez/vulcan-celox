"""A referência da API (docs/en e docs/pt-BR) lista exatamente as rotas declaradas em vulcan_celox/server/
e cita os parâmetros de query que cada rota lê."""
import ast
import re
import unittest
from pathlib import Path

from tests.server_helpers import ServerTestCase

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "vulcan_celox" / "server"
DOCS = (ROOT / "docs" / "en" / "http-api.md", ROOT / "docs" / "pt-BR" / "http-api.md")

# @srv.route("GET", r"/api/...") e o @route(...) local do caderno; srv.route(method, pattern) não casa
ROUTE = re.compile(r'\broute\(\s*"(GET|POST|PUT|PATCH|DELETE)",\s*(?:rf|fr|r|f)?"([^"]+)"')
WEBSOCKET = re.compile(r'\.websocket\(\s*(?:rf|fr|r|f)?"([^"]+)"')
# constantes interpoladas nos padrões f-string
CONSTANTS = {"{SESSION_ID}": "<sid>", "{NAME_RE}": "<name>", "{SITE_NAME}": "<name>", "{site_name}": "<name>"}
GROUP = re.compile(r"\(\?P<(\w+)>[^)]*\)")
DOC_ROW = re.compile(r"^\|\s*(GET|POST|PUT|PATCH|DELETE|WS)\s*\|\s*`([^`]+)`", re.M)


def readable(pattern):
    """Padrão de rota na forma usada na documentação: /api/sites/(?P<name>...) vira /api/sites/<name>."""
    for constant, name in CONSTANTS.items():
        pattern = pattern.replace(constant, name)
    return GROUP.sub(r"<\1>", pattern).replace("\\.", ".")


def routes_in_code():
    found = set()
    for path in SERVER.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        found |= {(method, readable(pattern)) for method, pattern in ROUTE.findall(text)}
        found |= {("WS", readable(pattern)) for pattern in WEBSOCKET.findall(text)}
    return found


def routes_in_doc(path):
    return set(DOC_ROW.findall(path.read_text(encoding="utf-8")))


def _text(node):
    """Literal string of a decorator argument; an f-string keeps each `{NAME}` so readable() can replace it."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        parts = []
        for value in node.values:
            if isinstance(value, ast.Constant):
                parts.append(value.value)
            elif isinstance(value, ast.FormattedValue) and isinstance(value.value, ast.Name):
                parts.append("{" + value.value.id + "}")
            else:
                return None
        return "".join(parts)
    return None


def _query_names(func, helpers, depth=0):
    """Literal names read with req.arg("x") or req.query.get("x"), also inside a function of the same module that
    receives req. A name chosen at run time (req.arg(name)) is not seen: the check is a floor, not the full list."""
    if not any(arg.arg == "req" for arg in func.args.args):
        return set()
    names = set()
    for node in ast.walk(func):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        target, first = node.func, _text(node.args[0])
        on_req = isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == "req"
        on_query = (isinstance(target, ast.Attribute) and target.attr == "get" and isinstance(target.value, ast.Attribute)
                    and target.value.attr == "query" and isinstance(target.value.value, ast.Name)
                    and target.value.value.id == "req")
        if first and ((on_req and target.attr == "arg") or on_query):
            names.add(first)
        elif depth < 3 and any(isinstance(arg, ast.Name) and arg.id == "req" for arg in node.args):
            called = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", None)
            for helper in helpers.get(called, ()):
                if helper is not func:
                    names |= _query_names(helper, helpers, depth + 1)
    return names


def query_args_in_code():
    """{(method, path): names of the query parameters the route reads}."""
    found = {}
    for path in SERVER.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        functions = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
        helpers = {}
        for node in functions:
            helpers.setdefault(node.name, []).append(node)
        for node in functions:
            for deco in node.decorator_list:
                # @srv.route(...) and the notebook's local @route(...)
                name = getattr(deco.func, "attr", getattr(deco.func, "id", None)) if isinstance(deco, ast.Call) else None
                if name != "route":
                    continue
                if len(deco.args) < 2 or _text(deco.args[0]) is None or _text(deco.args[1]) is None:
                    continue
                found[(_text(deco.args[0]), readable(_text(deco.args[1])))] = _query_names(node, helpers)
    return found


DOC_ROW_TEXT = re.compile(r"^\|\s*(GET|POST|PUT|PATCH|DELETE)\s*\|\s*`([^`]+)`\s*\|(.*)$", re.M)


class DocsApiTest(unittest.TestCase):
    def test_doc_lista_as_rotas_do_codigo(self):
        code = routes_in_code()
        self.assertGreater(len(code), 100)
        for doc in DOCS:
            listed = routes_in_doc(doc)
            self.assertEqual(sorted(code - listed), [], f"rotas do código fora de {doc.name} ({doc.parent.name})")
            self.assertEqual(sorted(listed - code), [], f"rotas em {doc.name} ({doc.parent.name}) que não existem")

    def test_doc_cita_os_parametros_de_query_lidos_pelo_codigo(self):
        args = query_args_in_code()
        # a leitura pela AST vê as mesmas rotas que a regex, então nenhuma rota escapa da conferência
        self.assertEqual(sorted(set(args) ^ {r for r in routes_in_code() if r[0] != "WS"}), [])
        self.assertIn("client", args[("GET", "/api/files/changes")])
        for doc in DOCS:
            rows = {(method, path): rest for method, path, rest in DOC_ROW_TEXT.findall(doc.read_text(encoding="utf-8"))}
            missing = [f"{method} {path}: {name}" for (method, path), names in sorted(args.items())
                       for name in sorted(names) if f"`{name}`" not in rows.get((method, path), "")]
            self.assertEqual(missing, [], f"parâmetros de query sem menção em {doc.name} ({doc.parent.name})")


class RegexCobreOServidorTest(ServerTestCase):
    def test_regex_acha_o_que_o_servidor_registra(self):
        srv = self.app.server
        live = {(method, readable(pattern.pattern[1:-1])) for method, pattern, _fn in srv.routes}
        live |= {("WS", readable(pattern.pattern[1:-1])) for pattern, _fn in srv.ws_routes}
        self.assertEqual(sorted(live ^ routes_in_code()), [])


if __name__ == "__main__":
    unittest.main()
