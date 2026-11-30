#!/bin/bash
# Exit cleanup of validate.sh, kept apart so tests/test_validate_cleanup.py can load it with a fake TMP_ROOT.
# validate_cleanup STATUS: with STATUS != 0 it first copies the evidence (home-*/logs, lerd-api.err and the
# captures) into the fixed failure folder, prints where it went, the end of servidor-erro.log and the vulcan_celox
# processes still alive. In every case TMP_ROOT is then deleted. Nothing here changes the exit code.
# No recursive rm (tests/test_arquitetura.py forbids it): folders go with `find -depth -delete`, as before.

validate_falha_dir() { printf '%s\n' "${VULCAN_VALIDATE_FALHA:-${TMPDIR:-/tmp}/vulcan-validate-falha}"; }

# marks a folder as ours: only a marked (or empty) folder has its previous contents replaced
VALIDATE_FALHA_MARCA=".vulcan-validate-falha"

validate_preparar_falha() {
  local dir="$1"
  case "$dir" in "" | "/" | "$HOME" | "$HOME/") echo "pasta de falha recusada: '$dir'" >&2; return 1 ;; esac
  if [ -d "$dir" ] && [ -n "$(ls -A "$dir" 2>/dev/null)" ]; then
    if [ -f "$dir/$VALIDATE_FALHA_MARCA" ]; then
      find "$dir" -mindepth 1 -depth -delete 2>/dev/null || true
    else
      # someone else's folder: never cleared; the evidence goes to a fresh sibling
      dir="$(mktemp -d "${dir%/}.XXXXXX")" || return 1
    fi
  fi
  mkdir -p "$dir" || return 1
  : > "$dir/$VALIDATE_FALHA_MARCA"
  printf '%s\n' "$dir"
}

validate_preservar() {
  local falha logs home shot erro
  falha="$(validate_preparar_falha "$(validate_falha_dir)")" || { echo "logs NÃO preservados (pasta de falha inválida)"; return 0; }
  for logs in "$TMP_ROOT"/home-*/logs; do
    [ -d "$logs" ] || continue
    home="$(basename "$(dirname "$logs")")"
    mkdir -p "$falha/$home" && cp -R "$logs" "$falha/$home/" 2>/dev/null
  done
  [ -f "$TMP_ROOT/lerd-api.err" ] && cp "$TMP_ROOT/lerd-api.err" "$falha/" 2>/dev/null
  for shot in "$TMP_ROOT"/*.png; do
    [ -f "$shot" ] || continue
    mkdir -p "$falha/capturas" && cp "$shot" "$falha/capturas/" 2>/dev/null
  done
  echo "logs preservados em $falha"
  # the newest home with a non-empty error log is the run that failed
  erro="$(ls -t "$falha"/home-*/logs/servidor-erro.log 2>/dev/null | while read -r f; do [ -s "$f" ] && { echo "$f"; break; }; done)"
  if [ -n "$erro" ]; then
    echo "--- fim de $erro"
    tail -n 40 "$erro"
  else
    echo "--- nenhum servidor-erro.log com conteúdo"
  fi
  echo "--- processos vulcan_celox restantes"
  pgrep -fl vulcan_celox 2>/dev/null || echo "(nenhum)"
}

validate_cleanup() {
  local status="${1:-0}"
  set +e
  if [ "$status" -ne 0 ] && [ -n "${TMP_ROOT:-}" ] && [ -d "$TMP_ROOT" ]; then
    validate_preservar
  fi
  [ -n "${TMP_ROOT:-}" ] && [ -d "$TMP_ROOT" ] && find "$TMP_ROOT" -depth -delete 2>/dev/null
  return 0
}
