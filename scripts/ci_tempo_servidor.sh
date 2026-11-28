#!/bin/bash
# CI diagnostics: how long `python -m vulcan_celox --serve` takes to announce its port with each Python on the runner,
# isolated (temporary home, memory keystore, simulated Lerd). Never fails the job; it only prints the times.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for py in "$@"; do
  [ -x "$py" ] || { echo "$py: ausente"; continue; }
  T="$(mktemp -d)"
  start=$(date +%s.%N 2>/dev/null || date +%s)
  ( cd "$ROOT" && env -i HOME="$T" PATH=/usr/bin:/bin LANG=pt_BR.UTF-8 PYTHONPATH="$ROOT" PYTHONDONTWRITEBYTECODE=1 \
      VULCAN_CELOX_HOME="$T/h" VULCAN_KEYSTORE=memory VULCAN_AUTOSTART=0 VULCAN_UPDATE_CHECK=0 \
      VULCAN_LERD_BIN="$T/x" VULCAN_VALET_BIN="$T/x" VULCAN_LERD_API=http://127.0.0.1:1 \
      "$py" -X importtime -c "import faulthandler, runpy, sys; faulthandler.dump_traceback_later(4, repeat=True); sys.argv = ['vulcan_celox', '--serve']; runpy.run_module('vulcan_celox', run_name='__main__', alter_sys=True)" > "$T/out" 2> "$T/err" ) &
  pid=$!
  for _ in $(seq 1 600); do grep -q VULCAN_PORT= "$T/out" 2>/dev/null && break; kill -0 $pid 2>/dev/null || break; sleep 0.2; done
  end=$(date +%s.%N 2>/dev/null || date +%s)
  echo "$py ($("$py" -c 'import sys;print(sys.version.split()[0])')): porta em $(python3 -c "print(round($end-$start,1))" 2>/dev/null || echo '?') s; $(grep -c VULCAN_PORT= "$T/out") anúncio"
  echo "  imports mais lentos (cumulativo, µs):"; grep '^import time:' "$T/err" | sort -t'|' -k2 -n -r | head -8 | sed 's/^/    /'
  # stacks dumped every 4 s while the port has not been announced: they show where the startup waits
  grep -v '^import time:' "$T/err" | grep -A14 -m2 '^Thread\|^Current thread' | sed 's/^/  pilha: /'
  pkill -P $pid 2>/dev/null; kill $pid 2>/dev/null; wait $pid 2>/dev/null; rm -rf "$T"
done
exit 0
