import json
import os
import re
import signal
import subprocess
import sys
import time
import types
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from tests.helpers import TempDirTestCase, unix_only
from vulcan_celox.desktop_linux import (LAUNCHER_NAME, bootstrap_script, choose_mode, install_term_handler, is_app_uri,
                                        main, remove_launcher, restore_term_handler, run_gtk, should_exit_idle,
                                        write_launcher)

ROOT = Path(__file__).resolve().parent.parent


class ChooseModeTest(unittest.TestCase):
    def which_for(self, *names):
        return lambda n: f"/usr/bin/{n}" if n in names else None

    def test_ordem_gtk_app_navegador(self):
        env = {"DISPLAY": ":0"}
        self.assertEqual(choose_mode(env, self.which_for("chromium"), gtk=lambda: "4.1"), ("gtk", "4.1"))
        self.assertEqual(choose_mode(env, self.which_for("google-chrome"), gtk=lambda: None), ("app", "/usr/bin/google-chrome"))
        self.assertEqual(choose_mode(env, self.which_for(), gtk=lambda: None), ("browser", None))
        # without a display it does not try GTK
        self.assertEqual(choose_mode({}, self.which_for("chromium"), gtk=lambda: "4.1"), ("app", "/usr/bin/chromium"))

    def test_modo_forcado(self):
        env = {"DISPLAY": ":0", "VULCAN_LINUX_MODE": "browser"}
        self.assertEqual(choose_mode(env, self.which_for("chromium"), gtk=lambda: "4.1"), ("browser", None))
        env["VULCAN_LINUX_MODE"] = "app"
        self.assertEqual(choose_mode(env, self.which_for("chromium"), gtk=lambda: "4.1"), ("app", "/usr/bin/chromium"))

    def test_ociosidade(self):
        self.assertFalse(should_exit_idle(0.0, started=100.0, now=350.0, timeout=150))  # still opening (300 s of slack)
        self.assertTrue(should_exit_idle(0.0, started=100.0, now=401.0, timeout=150))
        self.assertFalse(should_exit_idle(500.0, started=100.0, now=600.0, timeout=150))
        self.assertTrue(should_exit_idle(500.0, started=100.0, now=651.0, timeout=150))


class OrigemTest(unittest.TestCase):
    """The GTK window only navigates and only talks to the bridge on the app's origin."""

    def test_so_a_origem_do_app(self):
        self.assertTrue(is_app_uri("http://127.0.0.1:5000/#/overview", 5000))
        self.assertTrue(is_app_uri("about:blank", 5000))
        for uri in ("http://127.0.0.1:5001/", "https://127.0.0.1:5000/", "http://localhost:5000/",
                    "http://127.0.0.1.evil.com:5000/", "https://example.com/", "file:///etc/passwd",
                    "data:text/html,oi", "", None, "http://[::1"):
            with self.subTest(uri=uri):
                self.assertFalse(is_app_uri(uri, 5000))

    def test_token_so_na_pagina_do_app(self):
        script = bootstrap_script("segredo", 5000)
        self.assertTrue(script.startswith('if (location.origin === "http://127.0.0.1:5000")'))
        self.assertIn('"segredo"', script)


class CheckTest(TempDirTestCase):
    def test_check_sobe_servidor_e_sai(self):
        keys = ("VULCAN_CELOX_HOME", "VULCAN_LERD_BIN", "VULCAN_VALET_BIN", "VULCAN_KEYSTORE", "VULCAN_LERD_API")
        saved = {k: os.environ.get(k) for k in keys}
        os.environ.update({"VULCAN_CELOX_HOME": str(self.tmp / "h"), "VULCAN_LERD_BIN": str(self.tmp / "x"),
                           "VULCAN_VALET_BIN": str(self.tmp / "y"), "VULCAN_KEYSTORE": "memory",
                           "VULCAN_LERD_API": "http://127.0.0.1:1"})
        try:
            self.assertEqual(main(["--check"]), 0)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def isolated_env(tmp: Path) -> dict:
    """Temporary home, memory keystore and fake agent folders: never the real data or accounts."""
    env = dict(os.environ)
    for key in ("VULCAN_TOKEN", "VULCAN_LINUX_MODE", "VULCAN_WATCH_PARENT"):
        env.pop(key, None)
    env.update({"VULCAN_CELOX_HOME": str(tmp / "h"), "VULCAN_KEYSTORE": "memory", "CODEX_HOME": str(tmp / "codex"),
                "CLAUDE_CONFIG_DIR": str(tmp / "claude"), "HOME": str(tmp / "home"),
                "VULCAN_LERD_BIN": str(tmp / "x"), "VULCAN_VALET_BIN": str(tmp / "y"),
                "VULCAN_LERD_API": "http://127.0.0.1:1", "SHELL": "/bin/sh", "PYTHONPATH": str(ROOT)})
    (tmp / "home").mkdir(exist_ok=True)
    return env


@unix_only("SIGTERM de outro processo não existe no Windows")
class SigtermBrowserTest(TempDirTestCase):
    """N5: kill/systemd/end of the desktop session runs app.shutdown(): log line, closed_at and no token left behind."""

    def test_sigterm_encerra_com_shutdown(self):
        env = isolated_env(self.tmp)
        fake_bin = self.tmp / "bin"
        fake_bin.mkdir()
        opener = fake_bin / "xdg-open"
        opener.write_text("#!/bin/sh\nexit 0\n")  # never opens a real browser
        opener.chmod(0o755)
        env["PATH"] = f"{fake_bin}{os.pathsep}{env.get('PATH', '/usr/bin:/bin')}"
        proc = subprocess.Popen([sys.executable, "-m", "vulcan_celox.desktop_linux", "--mode", "browser"], cwd=str(ROOT),
                                env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                text=True)
        self.addCleanup(proc.stdout.close)
        self.addCleanup(lambda: proc.poll() is None and (proc.kill(), proc.wait()))
        port = None
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and port is None:
            line = proc.stdout.readline()
            if not line:
                break
            found = re.search(r"http://127\.0\.0\.1:(\d+)", line)
            port = int(found.group(1)) if found else None
        self.assertIsNotNone(port, "the shell did not print its address")
        home = self.tmp / "h"
        launcher = home / LAUNCHER_NAME
        token = re.search(r"#token=([^&\"]+)", launcher.read_text(encoding="utf-8")).group(1)
        cwd = self.tmp / "projeto"
        cwd.mkdir()
        request = urllib.request.Request(f"http://127.0.0.1:{port}/api/terminals", method="POST",
                                         data=json.dumps({"cwd": str(cwd), "rows": 24, "cols": 80}).encode(),
                                         headers={"X-Vulcan-Token": token, "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=10) as response:
            self.assertEqual(response.status, 201)
            tab = json.loads(response.read().decode("utf-8"))

        proc.send_signal(signal.SIGTERM)
        self.assertEqual(proc.wait(timeout=30), 0)

        log = (home / "logs" / "servidor.log").read_text(encoding="utf-8")
        self.assertIn("servidor encerrando", log)
        stored = next(home.rglob("terminal_sessions.json"))
        records = json.loads(stored.read_text(encoding="utf-8"))["data"]
        record = next(r for r in records if r["id"] == tab["id"])
        self.assertTrue(record.get("closed_at"), record)
        self.assertFalse(launcher.exists(), "the launcher with the token stays on disk after the exit")


class TermHandlerTest(unittest.TestCase):
    def test_sigterm_vira_interrupcao_e_restaura(self):
        before = signal.getsignal(signal.SIGTERM)
        previous = install_term_handler()
        try:
            self.assertIsNotNone(previous)
            with self.assertRaises(KeyboardInterrupt):
                signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
        finally:
            restore_term_handler(previous)
        self.assertEqual(signal.getsignal(signal.SIGTERM), before)


class LauncherTest(TempDirTestCase):
    def test_remove_launcher(self):
        path = write_launcher(self.tmp, 5000, "t" * 43)
        self.assertTrue(path.exists())
        remove_launcher(self.tmp)
        self.assertFalse(path.exists())
        remove_launcher(self.tmp)  # already gone: no error


class _Result:
    def __init__(self, body):
        self.body = body

    def get_js_value(self):
        return types.SimpleNamespace(to_json=lambda _indent: json.dumps(self.body))


def fake_gi(driver):
    """A GTK/WebKit2/GLib stand-in that records what run_gtk does; `driver` plays the role of Gtk.main()."""
    state = {"views": {}, "windows": {}, "signals": [], "quit": 0}

    class Manager:
        def __init__(self):
            self.callback = None

        def add_script(self, _script):
            pass

        def register_script_message_handler(self, _name):
            pass

        def connect(self, _name, callback):
            self.callback = callback

    class View:
        def __init__(self, manager):
            self.manager, self.uri, self.scripts = manager, None, []

        def connect(self, *_a):
            pass

        def load_uri(self, uri):
            self.uri = uri
            state["views"][uri.split("#", 1)[1]] = self

        def get_uri(self):
            return self.uri

        def evaluate_javascript(self, script, *_a):
            self.scripts.append(script)

        def send(self, body):
            self.manager.callback(self.manager, _Result(body))

    class Window:
        def __init__(self, title=""):
            self.title, self.presented, self.handlers = title, 0, {}

        def set_default_size(self, *_a):
            pass

        def set_icon_name(self, _n):
            pass

        def add(self, _v):
            pass

        def connect(self, name, callback):
            self.handlers[name] = callback

        def show_all(self):
            pass

        def present(self):
            self.presented += 1

    def window_factory(title=""):
        window = Window(title)
        state["windows"][title] = window
        return window

    enum = types.SimpleNamespace
    webkit = types.SimpleNamespace(
        UserContentManager=Manager, UserScript=lambda *a: a,
        UserContentInjectedFrames=enum(TOP_FRAME=0), UserScriptInjectionTime=enum(START=0),
        WebView=enum(new_with_user_content_manager=View),
        PolicyDecisionType=enum(NAVIGATION_ACTION=0, NEW_WINDOW_ACTION=1), NavigationType=enum(LINK_CLICKED=0))
    gtk = types.SimpleNamespace(Window=window_factory, main=lambda: driver(state),
                                main_quit=lambda: state.__setitem__("quit", state["quit"] + 1))
    glib = types.SimpleNamespace(PRIORITY_DEFAULT=0,
                                 unix_signal_add=lambda prio, signum, cb, *d: state["signals"].append((signum, cb)))
    repository = types.SimpleNamespace(Gdk=types.SimpleNamespace(), GLib=glib, Gtk=gtk, WebKit2=webkit)
    gi = types.SimpleNamespace(require_version=lambda *_a: None, repository=repository)
    return {"gi": gi, "gi.repository": repository}, state


class GtkShellTest(unittest.TestCase):
    APP = types.SimpleNamespace(server=types.SimpleNamespace(port=5000))

    def test_foco_do_terminal_destacado(self):
        """N9: focusPopout (and asking to pop out an open tab) brings the window and focuses its xterm, as on macOS."""
        def driver(state):
            main_view = state["views"]["/overview"]
            main_view.send({"type": "popout", "id": "t1", "title": "Aba"})
            popout = state["views"]["/popout/t1"]
            self.assertNotIn("window.vulcanFocusTerminal?.()", popout.scripts)
            main_view.send({"type": "focusPopout", "id": "t1"})
            self.assertEqual(state["windows"]["Aba"].presented, 1)
            self.assertEqual(popout.scripts.count("window.vulcanFocusTerminal?.()"), 1)
            main_view.send({"type": "popout", "id": "t1", "title": "Aba"})
            self.assertEqual(state["windows"]["Aba"].presented, 2)
            self.assertEqual(popout.scripts.count("window.vulcanFocusTerminal?.()"), 2)

        modules, _state = fake_gi(driver)
        with mock.patch.dict(sys.modules, modules):
            self.assertEqual(run_gtk(self.APP, "tok", "4.1"), 0)

    @unittest.skipUnless(hasattr(signal, "SIGTERM"), "sem SIGTERM")
    def test_sigterm_no_gtk_sai_do_laco(self):
        """N5 in GTK: Gtk.main() runs in C, so GLib takes SIGTERM and leaves the loop; main() then runs shutdown."""
        def driver(state):
            self.assertEqual([s for s, _cb in state["signals"]], [signal.SIGTERM])
            self.assertFalse(state["signals"][0][1]())  # SOURCE_REMOVE
            self.assertEqual(state["quit"], 1)

        modules, state = fake_gi(driver)
        with mock.patch.dict(sys.modules, modules):
            self.assertEqual(run_gtk(self.APP, "tok", "4.1"), 0)
        self.assertEqual(len(state["signals"]), 1)
