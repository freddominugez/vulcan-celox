"""GTK 3 + WebKit2GTK window of the Linux shell, and its hidden sensor mode (same contract as the macOS --snapshot).

Nothing here imports gi at module import time: the pure functions (sizes, page scripts, verdict) are tested without a
display. Sensor exit codes: 0 ok, 1 sensor check failed, 2 GTK/WebKit unavailable, 3 JavaScript error collected,
4 a window left the app's origin.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from vulcan_celox import APP_NAME
from vulcan_celox.core.runner import Runner
from vulcan_celox.core.i18n import tr

SENSOR_OK, SENSOR_FAILED, SENSOR_NO_GTK, SENSOR_JS_ERROR, SENSOR_LEFT_ORIGIN = 0, 1, 2, 3, 4
MAIN_SIZE = (1280, 820)
POPOUT_SIZE = (900, 560)
EVAL_DELAY_MS = 800  # as on macOS: the page script settles before --eval runs

# same collector as packaging/macos/server.swift, injected ONLY in sensor mode
ERROR_COLLECTOR = (
    "window.__vtErrors = [];\n"
    "window.addEventListener('error', function (e) {\n"
    "  var text = String(e.message || e);\n"
    "  if (text.indexOf('ResizeObserver loop') < 0) window.__vtErrors.push(text);\n"
    "});\n"
    "window.addEventListener('unhandledrejection', function (e) { window.__vtErrors.push(String(e.reason)); });\n")
READ_ERRORS = "JSON.stringify(window.__vtErrors || [])"


@dataclass
class SensorOptions:
    route: str = "#/overview"
    size: Tuple[int, int] = MAIN_SIZE
    wait: float = 2.5
    eval_script: Optional[str] = None
    snapshot: Optional[str] = None


def parse_size(text: str) -> Tuple[int, int]:
    """'900x480' -> (900, 480); ValueError for anything else."""
    parts = str(text or "").lower().split("x")
    if len(parts) != 2 or not all(p.strip().isdigit() for p in parts):
        raise ValueError(f"tamanho inválido: {text!r} (use LARGURAxALTURA, ex.: 900x480)")
    width, height = int(parts[0]), int(parts[1])
    if not (200 <= width <= 10000 and 200 <= height <= 10000):
        raise ValueError(f"tamanho fora do intervalo 200..10000: {text!r}")
    return width, height


def page_scripts(token: str, port: int, sensor: bool) -> List[str]:
    """User scripts injected at document start: the bridge bootstrap always, the __vtErrors collector only in sensor mode."""
    from vulcan_celox.desktop_linux import bootstrap_script
    scripts = [bootstrap_script(token, port)]
    if sensor:
        scripts.insert(0, ERROR_COLLECTOR)
    return scripts


def sensor_verdict(port: int, windows: Sequence[Tuple[str, Optional[str], Optional[str]]],
                   eval_errors: Sequence[str] = (), unevaluated: Sequence[str] = ()) -> Tuple[int, str]:
    """(code, reason) from each window's (key, current uri, JSON of __vtErrors or None when unreadable).
    Order as on macOS: left the origin (4), JavaScript error (3), then the sensor's own checks (1)."""
    from vulcan_celox.desktop_linux import is_app_uri
    for key, uri, _errors in windows:
        if not is_app_uri(uri, port):
            return SENSOR_LEFT_ORIGIN, f"a janela {key} saiu do app para {uri or 'nada'}"
    collected = []
    for key, _uri, errors in windows:
        try:
            items = json.loads(errors) if errors is not None else None
        except ValueError:
            items = None
        if items is None:
            return SENSOR_FAILED, f"não foi possível ler __vtErrors na janela {key}"
        collected += [f"{key}: {item}" for item in items]
    collected += list(eval_errors)
    if collected:
        return SENSOR_JS_ERROR, "erro de JavaScript na interface: " + json.dumps(collected, ensure_ascii=False)
    if unevaluated:
        return SENSOR_FAILED, "--eval não chegou a rodar em: " + ", ".join(unevaluated)
    return SENSOR_OK, "ok"


def sensor_line(route: str, code: int, reason: str) -> str:
    return f"sensor: {route} ok" if code == SENSOR_OK else f"sensor: {route} falhou: {reason}"


def _say(text: str) -> None:
    print(text, flush=True)


def run_gtk(app, token: str, version: str, sensor: Optional[SensorOptions] = None) -> int:
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("WebKit2", version)
    from gi.repository import Gdk, GLib, Gtk, WebKit2
    from vulcan_celox.desktop_linux import is_app_uri

    port = app.server.port
    scripts = page_scripts(token, port, sensor is not None)
    windows = {}
    outcome = {"code": None}  # sensor mode only
    evaluated, loaded, eval_errors = set(), set(), []

    def run_js(view, script: str, done=None) -> None:
        """WebKitGTK >= 2.40 has evaluate_javascript (4.0 and 4.1 APIs); older ones only run_javascript (deprecated in 2.40).
        `done(value_or_None, error_or_None)` receives the JSCValue of the result."""
        def finish(source, result, *_user):
            try:
                if hasattr(source, "evaluate_javascript_finish"):
                    value = source.evaluate_javascript_finish(result)
                else:
                    value = source.run_javascript_finish(result).get_js_value()
            except Exception as exc:  # noqa: BLE001 (GLib.Error: the script threw or did not parse)
                done(None, exc)
                return
            done(value, None)

        callback = finish if done is not None else None
        if hasattr(view, "evaluate_javascript"):
            view.evaluate_javascript(script, -1, None, None, None, callback, None)
        else:
            view.run_javascript(script, None, callback, None)

    def message_body(result):
        value = result.get_js_value() if hasattr(result, "get_js_value") else result
        return json.loads(value.to_json(0))

    def make_window(route: str, title: str, key: str):
        manager = WebKit2.UserContentManager()
        for source in scripts:
            manager.add_script(WebKit2.UserScript(source, WebKit2.UserContentInjectedFrames.TOP_FRAME,
                                                  WebKit2.UserScriptInjectionTime.START, None, None))
        view = WebKit2.WebView.new_with_user_content_manager(manager)
        window = Gtk.Window(title=title)
        if key == "main":
            window.set_default_size(*(sensor.size if sensor is not None else MAIN_SIZE))
        else:
            window.set_default_size(*POPOUT_SIZE)
        window.set_icon_name("vulcan-celox")
        window.add(view)
        manager.register_script_message_handler("vulcan")
        manager.connect("script-message-received::vulcan", lambda _m, result: on_message(view, window, message_body(result)))
        view.connect("decide-policy", on_policy)
        if sensor is not None:
            view.connect("load-changed", lambda v, event: on_load(key, v, event))
        windows[key] = (window, view)

        def on_destroy(_w):
            windows.pop(key, None)
            if key == "main":
                Gtk.main_quit()
            elif "main" in windows:
                run_js(windows["main"][1], f"window.dispatchEvent(new CustomEvent('vulcan-popout-closed', {{detail: {json.dumps(key)}}}))")

        window.connect("destroy", on_destroy)
        view.load_uri(f"http://127.0.0.1:{port}/{route}")
        window.show_all()
        return window

    def on_policy(_view, decision, decision_type) -> bool:
        """Navigation away from the app is cancelled; a clicked external link opens in the default browser."""
        if decision_type not in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION,
                                 WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
            return False
        action = decision.get_navigation_action() if hasattr(decision, "get_navigation_action") else None
        request = action.get_request() if action is not None else decision.get_request()
        uri = request.get_uri() if request is not None else None
        if decision_type == WebKit2.PolicyDecisionType.NAVIGATION_ACTION and is_app_uri(uri, port):
            return False  # follows the default (use)
        decision.ignore()
        clicked = action is not None and action.get_navigation_type() == WebKit2.NavigationType.LINK_CLICKED
        opener = shutil.which("xdg-open")
        if clicked and opener and (uri or "").startswith(("http://", "https://")) and sensor is None:
            Runner().stream([opener, uri])
        return True

    def focus_popout(key: str) -> None:
        """Brings the popped-out window forward and puts the focus in its terminal, as on macOS."""
        popout_window, popout_view = windows[key]
        popout_window.present()
        run_js(popout_view, "window.vulcanFocusTerminal?.()")

    def on_message(view, window, body) -> None:
        if not is_app_uri(view.get_uri(), port):
            return  # message from a page that is not the app's
        kind = body.get("type")
        if kind == "setTitle":
            window.set_title(str(body.get("title") or APP_NAME))
        elif kind == "close":
            window.close()
        elif kind == "popout" and body.get("id"):
            key = str(body["id"])
            if key in windows:
                focus_popout(key)
            else:
                make_window(f"#/popout/{key}", str(body.get("title") or "Terminal"), key)
        elif kind == "copy" and isinstance(body.get("text"), str):
            clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clipboard.set_text(body["text"], -1)
            clipboard.store()
        elif kind == "focusPopout" and str(body.get("id")) in windows:
            focus_popout(str(body["id"]))
        elif kind == "pickFolder":
            purpose = body.get("purpose")
            restore = purpose == "restore"
            title, button = ((tr("Escolha o arquivo .zip do backup"), tr("Escolher backup")) if restore else
                             (tr("Escolha onde salvar os backups, fora da pasta de dados"), tr("Salvar aqui")) if purpose == "backup" else
                             (tr("Escolha a pasta onde o terminal vai abrir"), tr("Abrir terminal aqui")))
            dialog = Gtk.FileChooserNative.new(title, window,
                                               Gtk.FileChooserAction.OPEN if restore else Gtk.FileChooserAction.SELECT_FOLDER, button, tr("Cancelar"))
            if restore:
                file_filter = Gtk.FileFilter()
                file_filter.set_name("ZIP")
                file_filter.add_pattern("*.zip")
                dialog.add_filter(file_filter)
            start = body.get("start")
            if start:
                dialog.set_current_folder(os.path.expanduser(str(start)))
            path = dialog.get_filename() if dialog.run() == Gtk.ResponseType.ACCEPT else None
            dialog.destroy()
            run_js(view, "window.dispatchEvent(new CustomEvent('vulcan-folder-picked', "
                         f"{{detail: {{id: {json.dumps(str(body.get('id', '')))}, path: {json.dumps(path)}}}}}))")

    # ---- sensor mode: --eval in every window once loaded, then the verdict after --wait
    def finish_sensor(code: int, reason: str) -> None:
        if outcome["code"] is not None:
            return
        outcome["code"] = code
        _say(sensor_line(sensor.route, code, reason))
        Gtk.main_quit()

    def on_load(key: str, view, event) -> None:
        if event != WebKit2.LoadEvent.FINISHED or key in loaded:
            return
        loaded.add(key)  # first load only, like onLoad on macOS
        if sensor.eval_script:
            GLib.timeout_add(EVAL_DELAY_MS, lambda: (evaluate_sensor(key, view), False)[1])
        if key == "main":
            GLib.timeout_add(max(1, int(sensor.wait * 1000)), lambda: (check_sensor(), False)[1])

    def evaluate_sensor(key: str, view) -> None:
        def done(_value, error):
            evaluated.add(key)
            _say(f"sensor-eval: {key}" + (f" erro: {error}" if error else ""))
            if error is not None:
                eval_errors.append(f"--eval em {key}: {error}")
        run_js(view, sensor.eval_script, done)

    def check_sensor() -> None:
        keys = ["main"] + sorted(k for k in windows if k != "main")
        if "main" not in windows:
            finish_sensor(SENSOR_FAILED, "a janela principal fechou antes da verificação")
            return
        results = {}

        def collect(key, value, error):
            results[key] = None if error is not None or value is None else value.to_string()
            if len(results) < len(keys):
                return
            rows = [(k, windows[k][1].get_uri() if k in windows else None, results[k]) for k in keys]
            unevaluated = [k for k in keys if sensor.eval_script and k not in evaluated]
            code, reason = sensor_verdict(port, rows, eval_errors, unevaluated)
            if code == SENSOR_OK and sensor.snapshot:
                take_snapshot(windows["main"][1], reason)
            else:
                finish_sensor(code, reason)

        for key in keys:
            run_js(windows[key][1], READ_ERRORS, lambda value, error, key=key: collect(key, value, error))

    def take_snapshot(view, reason: str) -> None:
        def done(source, result, *_user):
            try:
                surface = source.get_snapshot_finish(result)  # cairo.ImageSurface (needs python3-gi-cairo)
                surface.write_to_png(sensor.snapshot)
            except Exception as exc:  # noqa: BLE001
                finish_sensor(SENSOR_FAILED, f"captura falhou: {exc}")
                return
            _say(f"snapshot: {sensor.snapshot}")
            finish_sensor(SENSOR_OK, reason)
        view.get_snapshot(WebKit2.SnapshotRegion.VISIBLE, WebKit2.SnapshotOptions.NONE, None, done, None)

    def quit_on_signal(*_args) -> bool:
        if sensor is not None and outcome["code"] is None:
            outcome["code"] = SENSOR_OK  # stopped from outside (SIGTERM), not a failed check: same exit 0 as main()
            _say(f"sensor: {sensor.route} interrompido por SIGTERM")
        Gtk.main_quit()  # main() then runs app.shutdown()
        return False  # GLib.SOURCE_REMOVE

    # Gtk.main() runs in C and a Python handler would only run when control returns to Python: GLib takes the signal
    add_signal = getattr(GLib, "unix_signal_add", None) or getattr(GLib, "unix_signal_add_full", None)
    if add_signal is not None and hasattr(signal, "SIGTERM"):
        add_signal(GLib.PRIORITY_DEFAULT, signal.SIGTERM, quit_on_signal)

    if sensor is not None:
        _say("webkit2gtk {}.{}.{} (api {})".format(WebKit2.get_major_version(), WebKit2.get_minor_version(),
                                                    WebKit2.get_micro_version(), version))
        limit = int(max(30.0, sensor.wait + 20.0))
        GLib.timeout_add_seconds(limit, lambda: (finish_sensor(SENSOR_FAILED, f"tempo esgotado ({limit} s)"), False)[1])
        make_window(sensor.route, APP_NAME, "main")
    else:
        make_window("#/overview", APP_NAME, "main")
    Gtk.main()
    if sensor is None:
        return 0
    if outcome["code"] is None:
        outcome["code"] = SENSOR_FAILED
        _say(sensor_line(sensor.route, SENSOR_FAILED, "a janela fechou antes da verificação"))
    return outcome["code"]
