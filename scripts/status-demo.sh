#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for spec in "unmodified:9900" "modified:9901"; do
  variant="${spec%%:*}"
  port="${spec##*:}"
  pidfile="$ROOT/run/$variant.pid"
  if [[ -f "$pidfile" ]] && kill -0 "$(cat "$pidfile")" 2>/dev/null \
      && curl --silent --fail "http://127.0.0.1:$port/health" >/dev/null; then
    echo "UP   $variant pid=$(cat "$pidfile") url=http://127.0.0.1:$port"
  else
    echo "DOWN $variant url=http://127.0.0.1:$port"
  fi
done
