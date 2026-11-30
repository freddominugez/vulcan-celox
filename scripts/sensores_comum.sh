# shellcheck shell=bash
# Helpers shared by the macOS sensor (scripts/validate.sh) and the Linux GTK sensor (scripts/sensores_linux.sh).
# The caller defines ROOT and TMP_ROOT before loading this file. Portable between macOS and Linux (wc -c, not stat -f).

RUN_ID=0
isolated_env() {
  # each run gets its own data directory; never the real Lerd, keychain or agent folders
  RUN_ID=$((RUN_ID + 1))
  env VULCAN_CELOX_HOME="$TMP_ROOT/home-$RUN_ID" \
      VULCAN_LEGACY_HOME="$TMP_ROOT/legacy" \
      VULCAN_VALET_HOME="$TMP_ROOT/valet" \
      VULCAN_VALET_BIN="$TMP_ROOT/sem-valet" \
      VULCAN_LERD_BIN="$TMP_ROOT/sem-lerd" \
      VULCAN_LERD_DATA="$TMP_ROOT/lerd-data" \
      VULCAN_LERD_API="http://127.0.0.1:1" \
      VULCAN_KEYSTORE=memory \
      VULCAN_AUTOSTART=0 VULCAN_UPDATE_CHECK=0 \
      VULCAN_LANGUAGE="${SENSOR_LANGUAGE:-pt}" \
      CLAUDE_CONFIG_DIR="$ROOT/tests/fixtures/agents/claude" \
      CODEX_HOME="$ROOT/tests/fixtures/agents/codex" \
      "$@"
}

step() { printf '\n==> %s\n' "$*"; }

# size in bytes of a capture (0 when missing)
file_size() { if [ -f "$1" ]; then wc -c < "$1" | tr -d ' '; else echo 0; fi; }

# each selector starts as a pending error and leaves the list when it appears; the snapshot fails (3) if any is missing
expect() {
  printf '%s' "[$1].forEach(function (s) { var tag = 'ausente: ' + s; window.__vtErrors.push(tag);
    var t = setInterval(function () { if (document.querySelector(s)) { var i = window.__vtErrors.indexOf(tag);
      if (i >= 0) window.__vtErrors.splice(i, 1); clearInterval(t); } }, 150); });"
}

# the window of a sensor may be off screen or unfocused: pages poll as if visible
UNHIDE_JS="Object.defineProperty(document, 'hidden', { configurable: true, get: function () { return false; } });"

# a visible panel or strip with a normal-flow child extending past the bottom edge becomes an error
# (overflow hidden + a container that squeezes); absolutely positioned decoration does not count
CLIP_JS="setTimeout(function () { document.querySelectorAll('.panel, .ag-banner').forEach(function (el) {
    if (el.offsetParent === null) return;
    var box = el.getBoundingClientRect();
    var cut = Array.prototype.some.call(el.children, function (c) { var pos = getComputedStyle(c).position;
      return pos !== 'absolute' && pos !== 'fixed' && c.getBoundingClientRect().bottom > box.bottom + 1; });
    if (cut) { var h = el.querySelector('h1, h2, h3');
      window.__vtErrors.push('painel cortado: ' + (h ? h.textContent.trim() : el.className)); } }); }, 1800);"

# the main routes, with the agent fixtures: the same list on macOS and Linux
SENSOR_ROUTES="#/overview #/codigo #/terminals #/tasks #/agentes #/agentes/11111111-2222-4333-8444-555555555555 #/agentes/historico #/agentes/branches #/prompts #/ambiente #/depuracao"

# PTY fixture copied to an executable named exactly codex (procinfo recognizes the agent by that name), in a Git
# repository of its own
codex_fixture() {
  mkdir -p "$1/projeto"
  git -C "$1/projeto" init -q
  printf 'linha antiga\n' > "$1/projeto/leia.txt"
  git -C "$1/projeto" add leia.txt
  git -C "$1/projeto" -c user.name=Fixture -c user.email=fixture@example.invalid commit -qm base
  cp "$ROOT/tests/tools/fixture_codex.py" "$1/codex"
  chmod +x "$1/codex"
}
