#!/bin/bash
# Sensors of the Linux GTK shell (WebKit2GTK) in the real window, through the hidden sensor mode of
# vulcan_celox.desktop_linux. Exit 0 = all green; exit 1 on the first failure. Needs a display: in CI it runs as
#   dbus-run-session -- xvfb-run -a -s "-screen 0 1600x1000x24" bash scripts/sensores_linux.sh
# On a Linux desktop (T06): bash scripts/sensores_linux.sh. Data, keychain, Lerd and agents are always isolated.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PY="${PYTHON:-python3}"
export PYTHONDONTWRITEBYTECODE=1
TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/vulcan-sensores-linux.XXXXXX")"
export VULCAN_VALIDATE_FALHA="${VULCAN_VALIDATE_FALHA:-${TMPDIR:-/tmp}/vulcan-sensores-linux-falha}"
. "$ROOT/scripts/validate_cleanup.sh"
on_exit() {
  local status=$?
  validate_cleanup "$status"
  exit "$status"
}
trap on_exit EXIT
. "$ROOT/scripts/sensores_comum.sh"

APP=("$PY" -m vulcan_celox.desktop_linux)
fail() { echo "falhou: $*"; exit 1; }
# term_app PID: PID is the background subshell running isolated_env; the signal goes to its child, the app itself
term_app() { local child; child="$(pgrep -P "$1" | head -1)"; [ -n "$child" ] || fail "o processo do app sob $1 sumiu"; kill -TERM "$child"; }

# sensor NAME EXPECTED_EXIT ARGS...: runs the GTK sensor, keeps its output in TMP_ROOT/NAME.out, checks the exit code
sensor() {
  local name="$1" expected="$2" code=0
  shift 2
  isolated_env "${APP[@]}" "$@" > "$TMP_ROOT/$name.out" 2>&1 || code=$?
  sed 's/^/  /' "$TMP_ROOT/$name.out"
  [ "$code" -eq "$expected" ] || fail "$name saiu com $code (esperado $expected)"
}

# wait_for FILE PATTERN SECONDS: waits until a line of FILE matches PATTERN
wait_for() {
  local i
  for i in $(seq 1 $(($3 * 4))); do
    grep -q "$2" "$1" 2>/dev/null && return 0
    sleep 0.25
  done
  return 1
}

port_closed() { ! "$PY" -c "import socket, sys; socket.create_connection(('127.0.0.1', int(sys.argv[1])), 2)" "$1" 2>/dev/null; }

step "ambiente"
[ -r /etc/os-release ] && echo "sistema: $(. /etc/os-release && echo "$PRETTY_NAME")"
echo "python: $PY ($("$PY" -c 'import sys; print(sys.executable, sys.version.split()[0])'))"
echo "display: ${DISPLAY:-}${WAYLAND_DISPLAY:-}"

step "rotas principais na janela GTK"
for route in $SENSOR_ROUTES; do
  shot="$TMP_ROOT/gtk-$(printf '%s' "$route" | tr -c 'a-z0-9' '_').png"
  sensor "rota$(printf '%s' "$route" | tr -c 'a-z0-9' '_')" 0 --snapshot "$shot" --route "$route" --wait 3 --eval "$CLIP_JS"
  [ "$(file_size "$shot")" -gt 20000 ] || fail "captura vazia: $shot"
done
version="$(sed -n 's/^webkit2gtk \([0-9]*\)\.\([0-9]*\)\.\([0-9]*\).*/\1 \2 \3/p' "$TMP_ROOT/rota$(printf %s "#/overview" | tr -c a-z0-9 _).out" | head -1)"
[ -n "$version" ] || fail "o sensor não disse a versão do WebKit2GTK"
set -- $version
echo "webkit2gtk: $1.$2.$3"
[ "$1" -gt 2 ] || { [ "$1" -eq 2 ] && [ "$2" -ge 40 ]; } || fail "WebKit2GTK $1.$2 é anterior a 2.40"

step "o sensor pega erro de JavaScript (saída 3 esperada)"
sensor erro-js 3 --route "#/overview" --wait 3 --eval "setTimeout(function () { throw new Error('erro proposital do sensor'); }, 0)"
grep -q "erro proposital do sensor" "$TMP_ROOT/erro-js.out" || fail "a saída 3 não veio do erro proposital"

step "tela Code: árvore, estados do visor e teclado, nos dois temas e em 900 px"
"$PY" -I tests/tools/explorer_fixture.py "$TMP_ROOT/explorer/proj" > /dev/null
EXPLORER="$(cd "$TMP_ROOT/explorer/proj" && pwd -P)"
for combo in "claro pt 1280x820" "escuro en 900x640"; do
  set -- $combo
  CE_JS="window.__ROOT = '$EXPLORER'; import('./js/theme.mjs').then(function (m) { return m.setThemePref('$1'); }); $(cat tests/tools/sensor_code_tela.js)"
  SENSOR_LANGUAGE="$2" sensor "code-$1-$2" 0 --size "$3" --snapshot "$TMP_ROOT/code-$1-$2-$3.png" --route "#/overview" --wait 9 --eval "$CE_JS"
done

step "N9: terminal destacado abre com o foco no xterm da janela nova"
sensor n9 0 --route "#/terminals" --wait 12 --eval "$UNHIDE_JS window.__ROOT = '$EXPLORER'; $(cat tests/tools/sensor_popout_foco.js)"
grep '^sensor-eval: ' "$TMP_ROOT/n9.out" | grep -qv '^sensor-eval: main' || fail "N9: o --eval não rodou na janela destacada"

step "N14: compositor do Codex em 900x480"
codex_fixture "$TMP_ROOT/codex"
codex_root="$(cd "$TMP_ROOT/codex/projeto" && pwd -P)"
codex_exe="$(cd "$TMP_ROOT/codex" && pwd -P)/codex"
SENSOR_LANGUAGE=es sensor n14 0 --size 900x480 --snapshot "$TMP_ROOT/codex-900x480.png" --route "#/terminals" --wait 27 \
  --eval "window.__fixture = { root: '$codex_root', executable: '$codex_exe', site: null, theme: 'claro', cross: false, label: '900x480-es-global' }; $(cat tests/tools/sensor_terminais_codex.js)"

step "SIGTERM na janela GTK: saída 0 e servidor fechado"
isolated_env "${APP[@]}" --route "#/overview" --wait 120 > "$TMP_ROOT/sigterm-gtk.out" 2>&1 &
pid=$!
RUN_ID=$((RUN_ID + 1))  # isolated_env ran in a background subshell: the next run must not reuse its folder
log="$TMP_ROOT/home-$RUN_ID/logs/servidor.log"
wait_for "$TMP_ROOT/sigterm-gtk.out" '^webkit2gtk ' 60 && wait_for "$log" 'no ar na porta' 30 || { kill "$pid" 2>/dev/null; fail "a janela GTK não subiu"; }
port="$(sed -n 's/.*no ar na porta \([0-9]*\).*/\1/p' "$log" | head -1)"
sleep 2
term_app "$pid"
code=0; wait "$pid" || code=$?
sed 's/^/  /' "$TMP_ROOT/sigterm-gtk.out"
[ "$code" -eq 0 ] || fail "SIGTERM na janela GTK saiu com $code"
grep -q 'interrompido por SIGTERM' "$TMP_ROOT/sigterm-gtk.out" || fail "a janela GTK não registrou o SIGTERM"
grep -q 'servidor encerrando' "$log" || fail "o servidor não passou pelo encerramento"
port_closed "$port" || fail "a porta $port continua aberta depois do SIGTERM"

step "SIGTERM no modo navegador: saída 0 e o lançador com o token some"
mkdir -p "$TMP_ROOT/bin"
printf '#!/bin/sh\nprintf "%%s\\n" "$@" >> "%s/xdg-open.args"\n' "$TMP_ROOT" > "$TMP_ROOT/bin/xdg-open"
chmod +x "$TMP_ROOT/bin/xdg-open"
isolated_env env PATH="$TMP_ROOT/bin:$PATH" "$PY" -m vulcan_celox.desktop_linux --mode browser > "$TMP_ROOT/sigterm-browser.out" 2>&1 &
pid=$!
RUN_ID=$((RUN_ID + 1))
home="$TMP_ROOT/home-$RUN_ID"
wait_for "$TMP_ROOT/xdg-open.args" 'abrir-janela.html' 30 || { kill "$pid" 2>/dev/null; fail "o xdg-open falso não foi chamado"; }
[ -f "$home/abrir-janela.html" ] || { kill "$pid" 2>/dev/null; fail "o lançador não foi criado em $home"; }
grep -q '#' "$TMP_ROOT/xdg-open.args" && { kill "$pid" 2>/dev/null; fail "o xdg-open recebeu um fragmento (token) na linha de comando"; }
port="$(sed -n 's/.*no ar na porta \([0-9]*\).*/\1/p' "$home/logs/servidor.log" | head -1)"
term_app "$pid"
code=0; wait "$pid" || code=$?
[ "$code" -eq 0 ] || fail "SIGTERM no modo navegador saiu com $code"
[ ! -e "$home/abrir-janela.html" ] || fail "o lançador com o token ficou no disco depois do SIGTERM"
port_closed "$port" || fail "a porta $port continua aberta depois do SIGTERM"

step "sensores do Linux verdes"
