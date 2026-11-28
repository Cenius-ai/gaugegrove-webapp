#!/usr/bin/env bash
# GaugeGrove end-to-end demo: records swatches and yarn, uses yardage, calculates
# a cast-on count, then walks the one-line error paths. Non-interactive, offline.
#
#   bash demo.sh
#
# By default the demo writes to demo-data/gaugegrove-demo.json and starts from a
# clean file, so every run prints the same story. Set GAUGEGROVE_DATA yourself to
# point the demo at another store (that file is then used as-is, never wiped).
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
G="gaugegrove.py"

if [ -n "${GAUGEGROVE_DATA:-}" ]; then
  DATA="$GAUGEGROVE_DATA"
  FRESH=0
else
  DATA="$PWD/demo-data/gaugegrove-demo.json"
  FRESH=1
fi
mkdir -p "$(dirname "$DATA")"
export GAUGEGROVE_DATA="$DATA"
if [ "$FRESH" = "1" ]; then
  rm -f "$DATA"
fi

ADDED_ID=""

gg() { "$PY" "$G" "$@"; }

section() { printf '\n== %s ==\n' "$1"; }

add_swatch() {
  local output
  output="$(gg gauge add "$@")"
  printf '%s\n' "$output"
  ADDED_ID="$(printf '%s\n' "$output" | sed -n 's/^Added swatch \([0-9a-f]\{4\}\):.*/\1/p')"
  if [ -z "$ADDED_ID" ]; then
    printf 'demo: could not read the new swatch id\n' >&2
    exit 1
  fi
}

add_yarn() {
  local output
  output="$(gg stash add "$@")"
  printf '%s\n' "$output"
  ADDED_ID="$(printf '%s\n' "$output" | sed -n 's/^Added yarn \([0-9a-f]\{4\}\):.*/\1/p')"
  if [ -z "$ADDED_ID" ]; then
    printf 'demo: could not read the new yarn id\n' >&2
    exit 1
  fi
}

expect_error() {
  local code
  set +e
  gg "$@"
  code=$?
  set -e
  printf '(exit %s)\n' "$code"
}

section "GaugeGrove $(gg --version | awk '{print $2}')"
gg --help

section "1. A brand-new store: both listings invite the first record"
gg gauge list
gg stash list

section "2. Record four swatches (each prints its 4-character id)"
add_swatch --name "Meadow swatch" --sts 22 --rows 30 --needle 4.0
MEADOW_SWATCH="$ADDED_ID"
add_swatch --name "Fern rib swatch" --sts 26 --rows 34 --needle 3.25
add_swatch --name "Cable panel swatch" --sts 24 --rows 32 --needle 4.5
add_swatch --name "Alpaca lace swatch" --sts 32 --rows 38 --needle 2.75

section "3. The swatch table, aligned and greppable"
gg gauge list

section "4. Load the yarn stash (yards total = skeins x yards per skein)"
add_yarn --name "Meadow DK" --colorway "Fern" --skeins 3 --yards 200
MEADOW_YARN="$ADDED_ID"
add_yarn --name "Shetland Mist" --colorway "Oatmeal" --skeins 5 --yards 115
add_yarn --name "Alpaca Cloud" --colorway "Dusk" --skeins 2 --yards 220
add_yarn --name "Cotton Twist" --colorway "Faded Denim" --skeins 4 --yards 130

section "5. Knit 150 yd from Meadow DK: the ledger deducts and reprints what is left"
gg stash use "$MEADOW_YARN" --yards 150
gg stash list

section "6. Pattern size from a saved swatch (22 sts / 30 rows per 10 cm)"
gg calc --swatch "$MEADOW_SWATCH" --circumference 96 --ease 4 --length 40

section "7. Pattern size from a gauge typed by hand"
gg calc --sts 24 --rows 32 --circumference 104 --ease 2 --length 58

section "8. Machine-readable output for scripts"
gg stash list --json

section "9. Error paths: one sentence each, non-zero exit, nothing saved"
expect_error gauge add --name "Test" --sts abc --rows 30
expect_error gauge add --name "Test" --sts 0 --rows 30
expect_error calc --swatch zz99 --circumference 96 --ease 4 --length 40
expect_error calc --sts 22 --rows 30 --circumference 0 --ease 4 --length 40
expect_error stash use "$MEADOW_YARN" --yards 9999
expect_error stash use "$MEADOW_YARN" --yards -50
expect_error gauge delete zz99

section "10. A corrupted data file is one line, never a traceback"
CORRUPT="$(dirname "$DATA")/corrupt-demo.json"
printf '{not json' > "$CORRUPT"
set +e
GAUGEGROVE_DATA="$CORRUPT" "$PY" "$G" stash list
code=$?
set -e
printf '(exit %s)\n' "$code"
rm -f "$CORRUPT"

section "11. The store is plain, indented JSON you can read and hand-edit"
printf 'file: %s\n' "$DATA"
sed -n '1,16p' "$DATA"

section "Done"
"$PY" - "$DATA" <<'SUMMARY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    data = json.load(handle)
remaining = sum(item["yards_total"] - item["yards_used"] for item in data["yarns"])
print(f"swatches recorded: {len(data['swatches'])}")
print(f"yarns in the stash: {len(data['yarns'])}")
print(f"remaining yardage: {remaining} yd")
SUMMARY
