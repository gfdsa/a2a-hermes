#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HERMES_DIR="$ROOT/vendor/hermes-agent-benny"
HERMES_REPO="https://github.com/bennybuoy/hermes-agent.git"
HERMES_BRANCH="a2a-pr-head-update"
HERMES_SHA="ea59b85c261e31e1b8d7d5b54b518fc2c319783d"

command -v git >/dev/null || { echo "git is required" >&2; exit 1; }
command -v uv >/dev/null || { echo "uv is required: https://docs.astral.sh/uv/" >&2; exit 1; }

if [[ ! -d "$HERMES_DIR/.git" ]]; then
  mkdir -p "$ROOT/vendor"
  git clone --depth 1 --branch "$HERMES_BRANCH" "$HERMES_REPO" "$HERMES_DIR"
fi

actual_sha="$(git -C "$HERMES_DIR" rev-parse HEAD)"
if [[ "$actual_sha" != "$HERMES_SHA" ]]; then
  echo "Hermes checkout mismatch: expected $HERMES_SHA, got $actual_sha" >&2
  echo "Remove $HERMES_DIR and rerun setup." >&2
  exit 1
fi

cd "$ROOT"
uv sync
echo "Setup complete (Hermes $HERMES_SHA)."
