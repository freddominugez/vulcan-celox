"""Negative proof (throwaway branch, never merged): breaks the app in one place so one GTK sensor must fail."""
import sys
from pathlib import Path

MUTATIONS = {
    "rotas": ("vulcan_celox/desktop_linux_gtk.py", "surface.write_to_png(sensor.snapshot)", 'open(sensor.snapshot, "wb").close()'),
    "erro-js": ("vulcan_celox/desktop_linux_gtk.py", "< 0) window.__vtErrors.push(text);", "< 0) void text;"),
    "code": ("vulcan_celox/web/js/views/code-explorer.mjs", '<div class="ce-tree" data-ce-tree>', '<div class="ce-treex" data-ce-tree>'),
    "n9": ("vulcan_celox/web/js/terminals.mjs", '.observe($(".popout-pane", root));\n    session.focus();', '.observe($(".popout-pane", root));'),
    "n9b": ("vulcan_celox/web/js/terminals.mjs", "window.vulcanFocusTerminal = () => session.focus();", "window.vulcanFocusTerminal = () => {};"),
    "n14": ("vulcan_celox/web/js/codex-composer.mjs", "String(Boolean(errors[result.error]))", '"false"'),
    "sigterm-gtk": ("vulcan_celox/desktop_linux_gtk.py", "add_signal(GLib.PRIORITY_DEFAULT, signal.SIGTERM, quit_on_signal)", "pass"),
    "sigterm-browser": ("vulcan_celox/desktop_linux.py", "(Path(data_dir) / LAUNCHER_NAME).unlink()", "pass"),
}
for name in sys.argv[1:]:
    path, old, new = MUTATIONS[name]
    text = Path(path).read_text()
    assert text.count(old) == 1, (name, text.count(old))
    Path(path).write_text(text.replace(old, new))
    print(f"mutação {name}: {path}")
