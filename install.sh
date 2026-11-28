#!/usr/bin/env bash
# GaugeGrove setup: install dependencies, install the console command, self-check,
# then EXIT. It never starts a server, never asks a question and never uses sudo.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"

printf '==> Upgrading pip, setuptools and wheel\n'
"$PY" -m pip install --upgrade pip setuptools wheel

printf '==> Installing declared dependencies (requirements.txt)\n'
"$PY" -m pip install -r requirements.txt

printf '==> Installing the gaugegrove console command (editable)\n'
"$PY" -m pip install -e .

printf '==> Import self-check\n'
"$PY" -c 'import gaugegrove; print("gaugegrove", gaugegrove.VERSION, "imports cleanly")'

printf '==> CLI health check against a throwaway store\n'
check_store="$(mktemp -t gaugegrove-check-XXXXXX)"
rm -f "$check_store"
GAUGEGROVE_DATA="$check_store" "$PY" gaugegrove.py gauge list
rm -f "$check_store"

printf '\nSetup complete. Nothing is running in the background.\n'
printf '  Try it:      gaugegrove --help\n'
printf '               gaugegrove calc --sts 22 --rows 30 --circumference 96 --ease 4 --length 40\n'
printf '  Sample data: bash demo.sh\n'
printf '  Tests:       %s -m pytest\n' "$PY"
