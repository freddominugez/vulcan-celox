"""Hidden sensor mode of the GTK shell: runs without a display or gi (the real run is the gtk-sensors CI job)."""

import contextlib
import io
import json
import os
import sys
import types
import unittest
from unittest import mock

from tests.helpers import TempDirTestCase
from vulcan_celox import desktop_linux
from vulcan_celox.desktop_linux_gtk import (ERROR_COLLECTOR, READ_ERRORS, SensorOptions, page_scripts, parse_size,
                                            run_gtk, sensor_line, sensor_verdict)

APP_URI = "http://127.0.0.1:5000/#/overview"


def run_main(argv, env=None):
    out = io.StringIO()
    with mock.patch.dict(os.environ, env or {}, clear=False), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(io.StringIO()):
        code = desktop_linux.main(argv)
    return code, out.getvalue()


class OpcaoOcultaTest(unittest.TestCase):
    def test_ausente_do_help(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as ctx:
            desktop_linux.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)
        for flag in ("--sensor", "--route", "--size", "--wait", "--eval", "--snapshot"):
            self.assertNotIn(flag, out.getvalue())
        self.assertIn("--check", out.getvalue())

    def test_sem_webkit_sai_2_com_mensagem_e_sem_servidor(self):
        argv = ["--sensor", "--route", "#/overview", "--size", "900x480", "--wait", "3", "--eval", "1",
                "--snapshot", "/tmp/x.png"]
        boom = mock.Mock(side_effect=AssertionError("the server must not start"))
        with mock.patch.object(desktop_linux, "gtk_webkit_version", return_value=None), \
                mock.patch("vulcan_celox.server.app.VulcanApp", boom):
            code, out = run_main(argv, {"DISPLAY": ":99"})
        self.assertEqual(code, 2)
        self.assertIn("sensor: #/overview falhou: ", out)
        self.assertIn("WebKit2GTK", out)
        boom.assert_not_called()

    def test_sem_gi_de_verdade_sai_2(self):
        """gi absent (import fails): the real gtk_webkit_version answers None and the sensor leaves with 2."""
        with mock.patch.dict(sys.modules, {"gi": None}):
            self.assertIsNone(desktop_linux.gtk_webkit_version())
            code, out = run_main(["--route", "#/notes"], {"DISPLAY": ":99"})
        self.assertEqual(code, 2)
        self.assertIn("sensor: #/notes falhou:", out)

    def test_sem_display_sai_2(self):
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(desktop_linux, "gtk_webkit_version",
                                                                             return_value="4.1"):
            code, out = run_main(["--sensor"])
        self.assertEqual(code, 2)
        self.assertIn("sem display", out)

    def test_tamanho_invalido_recusado(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            desktop_linux.main(["--size", "900"])


class SensorPlumbingTest(TempDirTestCase):
    """main() hands the parsed SensorOptions to run_gtk, patched where main() looks it up (the patch is live)."""

    def test_main_passa_opcoes_ao_run_gtk(self):
        env = {"VULCAN_CELOX_HOME": str(self.tmp / "h"), "VULCAN_LERD_BIN": str(self.tmp / "x"),
               "VULCAN_VALET_BIN": str(self.tmp / "y"), "VULCAN_KEYSTORE": "memory",
               "VULCAN_LERD_API": "http://127.0.0.1:1", "DISPLAY": ":99"}
        seen = {}

        def fake_run_gtk(app, token, version, sensor=None):
            seen.update(version=version, sensor=sensor, port=app.server.port)
            return 3

        with mock.patch.object(desktop_linux, "gtk_webkit_version", return_value="4.0"), \
                mock.patch.object(desktop_linux, "run_gtk", fake_run_gtk):
            code, _out = run_main(["--route", "#/tasks", "--size", "900x480", "--wait", "4", "--eval", "x()"], env)
        self.assertEqual(code, 3)
        self.assertEqual(seen["version"], "4.0")
        self.assertEqual(seen["sensor"], SensorOptions(route="#/tasks", size=(900, 480), wait=4.0, eval_script="x()"))


class PurasTest(unittest.TestCase):
    def test_coletor_so_no_modo_sensor(self):
        normal = page_scripts("tok", 5000, sensor=False)
        self.assertEqual(normal, [desktop_linux.bootstrap_script("tok", 5000)])
        self.assertFalse(any("__vtErrors" in s for s in normal))
        sensor = page_scripts("tok", 5000, sensor=True)
        self.assertEqual(sensor, [ERROR_COLLECTOR, desktop_linux.bootstrap_script("tok", 5000)])
        self.assertIn("unhandledrejection", ERROR_COLLECTOR)

    def test_parse_size(self):
        self.assertEqual(parse_size("900x480"), (900, 480))
        self.assertEqual(parse_size("1440X900"), (1440, 900))
        for bad in ("900", "x480", "axb", "900x480x1", "-900x480", "100x100", "", None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_size(bad)

    def test_veredito(self):
        ok = [("main", APP_URI, "[]"), ("t1", "http://127.0.0.1:5000/#/popout/t1", "[]")]
        self.assertEqual(sensor_verdict(5000, ok), (0, "ok"))
        self.assertEqual(sensor_verdict(5000, [("main", APP_URI, '["boom"]')])[0], 3)
        self.assertEqual(sensor_verdict(5000, ok, eval_errors=["--eval em main: SyntaxError"])[0], 3)
        self.assertEqual(sensor_verdict(5000, [("main", APP_URI, None)])[0], 1)
        self.assertEqual(sensor_verdict(5000, [("main", APP_URI, "nao-json")])[0], 1)
        self.assertEqual(sensor_verdict(5000, ok, unevaluated=["t1"])[0], 1)
        left = [("main", APP_URI, '["boom"]'), ("t1", "https://example.com/", "[]")]
        self.assertEqual(sensor_verdict(5000, left)[0], 4)  # origin first, as on macOS

    def test_linha(self):
        self.assertEqual(sensor_line("#/overview", 0, "ok"), "sensor: #/overview ok")
        self.assertEqual(sensor_line("#/x", 3, "erro"), "sensor: #/x falhou: erro")


def fake_gi(state):
    """GTK/WebKit2/GLib stand-in for the sensor flow: timers queue up and run when the test says so."""

    class Value:
        def __init__(self, text):
            self.text = text

        def to_string(self):
            return self.text

    class Manager:
        def __init__(self):
            self.scripts = []

        def add_script(self, script):
            self.scripts.append(script[0])

        def register_script_message_handler(self, _name):
            pass

        def connect(self, _name, callback):
            self.callback = callback

    class View:
        def __init__(self, manager):
            self.manager, self.uri, self.handlers, self.ran = manager, None, {}, []

        def connect(self, name, callback):
            self.handlers[name] = callback

        def load_uri(self, uri):
            self.uri = uri
            state["views"][uri.split("#", 1)[1]] = self

        def get_uri(self):
            return self.uri

        def evaluate_javascript(self, script, _length, _world, _source, _cancel, callback, user_data):
            self.ran.append(script)
            if script == "abre()" and "/popout/" not in self.uri:  # the --eval opens a popout from the main window
                body = {"type": "popout", "id": "t1", "title": "Aba"}
                self.manager.callback(self.manager, types.SimpleNamespace(
                    get_js_value=lambda: types.SimpleNamespace(to_json=lambda _i: json.dumps(body))))
            if callback is not None:
                callback(self, script, user_data)

        def evaluate_javascript_finish(self, script):
            if script == "quebra()":
                raise RuntimeError("ReferenceError: quebra")
            if script == READ_ERRORS:
                return Value(state["errors"].get(self.uri.split("#", 1)[1], "[]"))
            return Value("undefined")

        def get_snapshot(self, _region, _options, _cancel, callback, _user):
            callback(self, None, None)

        def get_snapshot_finish(self, _result):
            return types.SimpleNamespace(write_to_png=lambda path: state["png"].append(path))

    class Window:
        def __init__(self, title=""):
            self.title, self.size = title, None

        def set_default_size(self, *size):
            self.size = size

        def set_icon_name(self, _n):
            pass

        def add(self, _v):
            pass

        def connect(self, *_a):
            pass

        def show_all(self):
            pass

    def window_factory(title=""):
        window = Window(title)
        state["windows"].append(window)
        return window

    def timeout_add(ms, fn):
        state["timers"].append((state["now"] + ms, fn))

    enum = types.SimpleNamespace
    webkit = enum(
        UserContentManager=Manager, UserScript=lambda *a: a, UserContentInjectedFrames=enum(TOP_FRAME=0),
        UserScriptInjectionTime=enum(START=0), WebView=enum(new_with_user_content_manager=View),
        PolicyDecisionType=enum(NAVIGATION_ACTION=0, NEW_WINDOW_ACTION=1), NavigationType=enum(LINK_CLICKED=0),
        LoadEvent=enum(STARTED=0, FINISHED=3), SnapshotRegion=enum(VISIBLE=0), SnapshotOptions=enum(NONE=0),
        get_major_version=lambda: 2, get_minor_version=lambda: 44, get_micro_version=lambda: 3)
    gtk = enum(Window=window_factory, main=lambda: state["driver"](state),
               main_quit=lambda: state.__setitem__("quit", state["quit"] + 1))
    glib = enum(PRIORITY_DEFAULT=0, unix_signal_add=lambda *a: None, timeout_add=timeout_add,
                timeout_add_seconds=lambda _s, fn: state["deadline"].append(fn))
    repository = enum(Gdk=enum(), GLib=glib, Gtk=gtk, WebKit2=webkit)
    return {"gi": enum(require_version=lambda *_a: None, repository=repository), "gi.repository": repository}


def load(view):
    view.handlers["load-changed"](view, 3)


def advance(state, ms):
    """Moves the fake clock and runs the timers that came due, in order (including ones they add)."""
    state["now"] += ms
    while True:
        due = sorted((t for t in state["timers"] if t[0] <= state["now"]), key=lambda t: t[0])
        if not due:
            return
        state["timers"].remove(due[0])
        due[0][1]()


class SensorGtkFlowTest(unittest.TestCase):
    APP = types.SimpleNamespace(server=types.SimpleNamespace(port=5000))

    def run_sensor(self, sensor, driver, errors=None):
        state = {"views": {}, "windows": [], "timers": [], "deadline": [], "quit": 0, "png": [], "now": 0,
                 "errors": errors or {}, "driver": driver}
        out = io.StringIO()
        with mock.patch.dict(sys.modules, fake_gi(state)), contextlib.redirect_stdout(out):
            code = run_gtk(self.APP, "tok", "4.1", sensor)
        return code, out.getvalue(), state

    def test_eval_na_principal_e_no_popout_e_captura(self):
        def driver(state):
            main_view = state["views"]["/tasks"]
            self.assertEqual(main_view.manager.scripts[0], ERROR_COLLECTOR)
            load(main_view)
            advance(state, 800)  # --eval in main opens the popout
            popout = state["views"]["/popout/t1"]
            self.assertEqual(popout.manager.scripts[0], ERROR_COLLECTOR)
            load(popout)
            advance(state, 2000)  # --eval in the popout (1.6 s), then the check (2.5 s)
            self.assertIn("abre()", popout.ran)

        sensor = SensorOptions(route="#/tasks", size=(900, 480), eval_script="abre()", snapshot="/tmp/s.png")
        code, out, state = self.run_sensor(sensor, driver)
        self.assertEqual(code, 0, out)
        self.assertIn("webkit2gtk 2.44.3 (api 4.1)", out)
        self.assertIn("sensor-eval: main", out)
        self.assertIn("sensor-eval: t1", out)
        self.assertIn("sensor: #/tasks ok", out)
        self.assertEqual(state["png"], ["/tmp/s.png"])
        self.assertEqual(state["windows"][0].size, (900, 480))
        self.assertEqual(state["windows"][1].size, (900, 560))

    def test_erro_de_js_no_popout_sai_3(self):
        def driver(state):
            load(state["views"]["/overview"])
            advance(state, 800)
            load(state["views"]["/popout/t1"])
            advance(state, 2000)

        code, out, state = self.run_sensor(SensorOptions(eval_script="abre()"), driver,
                                           errors={"/popout/t1": '["TypeError: x"]'})
        self.assertEqual(code, 3, out)
        self.assertIn("t1: TypeError: x", out)
        self.assertEqual(state["png"], [])

    def test_eval_que_lanca_sai_3(self):
        def driver(state):
            load(state["views"]["/overview"])
            advance(state, 3000)

        code, out, _state = self.run_sensor(SensorOptions(eval_script="quebra()"), driver)
        self.assertEqual(code, 3, out)
        self.assertIn("ReferenceError: quebra", out)

    def test_saiu_da_origem_sai_4(self):
        def driver(state):
            view = state["views"]["/overview"]
            load(view)
            view.uri = "https://example.com/"
            advance(state, 3000)

        code, out, _state = self.run_sensor(SensorOptions(), driver)
        self.assertEqual(code, 4, out)

    def test_tempo_esgotado_sai_1(self):
        def driver(state):
            state["deadline"][0]()

        code, out, _state = self.run_sensor(SensorOptions(), driver)
        self.assertEqual(code, 1)
        self.assertIn("tempo esgotado", out)


if __name__ == "__main__":
    unittest.main()
