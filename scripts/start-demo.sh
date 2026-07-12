#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RUN="$ROOT/run"
if [[ ! -x "$ROOT/.venv/bin/python" || ! -d "$ROOT/vendor/hermes-agent-benny/.git" ]]; then
  "$ROOT/scripts/setup.sh"
fi
mkdir -p "$RUN" "$ROOT/instances/unmodified/home" "$ROOT/instances/modified/home"

start_one() {
  local variant="$1" port="$2"
  local pidfile="$RUN/$variant.pid" logfile="$RUN/$variant.log"
  if [[ -f "$pidfile" ]] && kill -0 "$(cat "$pidfile")" 2>/dev/null; then
    echo "$variant already running (pid $(cat "$pidfile"), port $port)"
    return
  fi
  PYTHONPATH="$ROOT/vendor/hermes-agent-benny" nohup "$ROOT/.venv/bin/python" "$ROOT/instance.py" \
    --variant "$variant" \
    --plugin-dir "$ROOT/instances/$variant/plugins/a2a" \
    --home "$ROOT/instances/$variant/home" \
    --port "$port" \
    --name "hermes-a2a-$variant" \
    >"$logfile" 2>&1 &
  echo $! >"$pidfile"
}

start_one unmodified 9900
start_one modified 9901

for port in 9900 9901; do
  for _ in $(seq 1 50); do
    if curl --silent --fail "http://127.0.0.1:$port/.well-known/agent-card.json" >/dev/null; then
      break
    fi
    sleep 0.1
  done
  curl --silent --fail "http://127.0.0.1:$port/.well-known/agent-card.json" >/dev/null
done

"$ROOT/scripts/status-demo.sh"
