#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for variant in unmodified modified; do
  pidfile="$ROOT/run/$variant.pid"
  if [[ -f "$pidfile" ]]; then
    pid="$(cat "$pidfile")"
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid"
      echo "stopped $variant (pid $pid)"
    fi
    rm -f "$pidfile"
  fi
done
