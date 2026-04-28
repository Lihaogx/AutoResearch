#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_PROJECT="${TMPDIR:-/tmp}/autoresearch-smoke-project"
DB="${TMPDIR:-/tmp}/autoresearch-smoke/control.sqlite"

rm -rf "$TMP_PROJECT" "$(dirname "$DB")"
mkdir -p "$(dirname "$DB")"

cd "$ROOT"
PYTHONPATH=src .venv/bin/python -m autoresearch.cli --db "$DB" init-project "$TMP_PROJECT" --name Smoke
PYTHONPATH=src .venv/bin/python -m autoresearch.cli --db "$DB" task create --project "$TMP_PROJECT" --type summary --title "Summarize smoke project"
PYTHONPATH=src .venv/bin/python -m autoresearch.cli --db "$DB" tick
test -f "$TMP_PROJECT/.autoresearch/status.md"
grep -q "Summarize smoke project" "$TMP_PROJECT/.autoresearch/status.md"
