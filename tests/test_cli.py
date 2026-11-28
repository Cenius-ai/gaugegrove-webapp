"""End-to-end tests for the GaugeGrove CLI.

Every test drives the real program through a subprocess, so what is asserted is
exactly what a user sees at the terminal: stdout, stderr and the exit code.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "gaugegrove.py"

ID_PATTERN = re.compile(r"^Added (?:swatch|yarn) ([0-9a-f]{4}):", re.MULTILINE)


@pytest.fixture()
def store(tmp_path: Path) -> Path:
    return tmp_path / "gaugegrove.json"


def run(store_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items() if key != "NO_COLOR"}
    env["GAUGEGROVE_DATA"] = str(store_path)
    env.pop("GAUGEGROVE_DEBUG", None)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
        check=False,
    )


def added_id(store_path: Path, *args: str) -> str:
    result = run(store_path, *args)
    assert result.returncode == 0, result.stderr
    match = ID_PATTERN.search(result.stdout)
    assert match is not None, result.stdout
    return match.group(1)


def add_swatch(
    store_path: Path, name: str = "Meadow swatch", sts: str = "22", rows: str = "30"
) -> str:
    return added_id(
        store_path, "gauge", "add", "--name", name, "--sts", sts, "--rows", rows
    )


def add_yarn(
    store_path: Path,
    name: str = "Meadow DK",
    colorway: str = "Fern",
    skeins: str = "3",
    yards: str = "200",
) -> str:
    return added_id(
        store_path,
        "stash",
        "add",
        "--name",
        name,
        "--colorway",
        colorway,
        "--skeins",
        skeins,
        "--yards",
        yards,
    )


# ---------------------------------------------------------------------------
# T1 - CLI shell and JSON store
# ---------------------------------------------------------------------------
def test_help_lists_the_three_command_groups() -> None:
    result = run(Path("/nonexistent/gaugegrove.json"), "--help")
    assert result.returncode == 0
    for group in ("gauge", "stash", "calc"):
        assert group in result.stdout
    assert "record swatch tension" in result.stdout
    assert "yarn stash" in result.stdout
    assert "cast-on" in result.stdout


def test_version_flag() -> None:
    result = run(Path("/nonexistent/gaugegrove.json"), "--version")
    assert result.returncode == 0
    assert result.stdout.strip() == "gaugegrove 1.0.0"


def test_bare_invocation_prints_usage_and_exits_zero() -> None:
    result = run(Path("/nonexistent/gaugegrove.json"))
    assert result.returncode == 0
    assert "usage: gaugegrove" in result.stdout


def test_group_without_command_prints_group_usage() -> None:
    result = run(Path("/nonexistent/gaugegrove.json"), "stash")
    assert result.returncode == 0
    assert "{add,list,use}" in result.stdout


def test_first_run_creates_the_store_and_shows_the_empty_hint(store: Path) -> None:
    assert not store.exists()
    result = run(store, "gauge", "list")
    assert result.returncode == 0
    assert (
        'No swatches yet - add one with: gaugegrove gauge add --name "Meadow swatch" '
        "--sts 22 --rows 30 --needle 4.0" in result.stdout
    )
    assert store.exists()
    document = json.loads(store.read_text(encoding="utf-8"))
    assert document["swatches"] == []
    assert document["yarns"] == []
    assert isinstance(document["version"], int)


def test_store_is_indented_json_and_leaves_no_temp_files(store: Path) -> None:
    add_swatch(store)
    raw = store.read_text(encoding="utf-8")
    assert "\n  " in raw
    assert raw.endswith("\n")
    leftovers = [item.name for item in store.parent.glob(".gaugegrove-*")]
    assert leftovers == []


def test_state_persists_across_processes(store: Path) -> None:
    swatch_id = add_swatch(store, name="Meadow swatch")
    result = run(store, "gauge", "list")
    assert result.returncode == 0
    assert swatch_id in result.stdout


# ---------------------------------------------------------------------------
# F1 - swatch tension recorder
# ---------------------------------------------------------------------------
def test_gauge_add_prints_a_four_character_id_and_list_shows_the_row(store: Path) -> None:
    swatch_id = add_swatch(store, name="Meadow swatch")
    assert re.fullmatch(r"[0-9a-f]{4}", swatch_id)
    result = run(store, "gauge", "list")
    row = next(line for line in result.stdout.splitlines() if swatch_id in line)
    assert "Meadow swatch" in row
    assert "22" in row
    assert "30" in row
    assert "4.0 mm" in row or "-" in row


def test_gauge_add_records_the_needle_in_millimetres(store: Path) -> None:
    added_id(
        store, "gauge", "add", "--name", "Cable panel", "--sts", "26", "--rows", "34",
        "--needle", "4.0",
    )
    result = run(store, "gauge", "list")
    row = next(line for line in result.stdout.splitlines() if "Cable panel" in line)
    assert "4.0 mm" in row
    assert "26" in row and "34" in row


def test_gauge_list_footer_counts_swatches(store: Path) -> None:
    add_swatch(store, name="Meadow swatch")
    add_swatch(store, name="Fern rib", sts="26", rows="34")
    result = run(store, "gauge", "list")
    assert result.returncode == 0
    assert result.stdout.splitlines()[-1] == "2 swatches recorded"


def test_gauge_list_singular_footer(store: Path) -> None:
    add_swatch(store)
    result = run(store, "gauge", "list")
    assert result.stdout.splitlines()[-1] == "1 swatch recorded"


def test_gauge_ids_are_unique(store: Path) -> None:
    ids = {add_swatch(store, name=f"Swatch {index}") for index in range(4)}
    assert len(ids) == 4


def test_gauge_delete_confirms_by_name_and_removes_the_row(store: Path) -> None:
    keep = add_swatch(store, name="Fern rib", sts="26", rows="34")
    doomed = add_swatch(store, name="Meadow swatch")
    result = run(store, "gauge", "delete", doomed)
    assert result.returncode == 0
    assert "Deleted swatch" in result.stdout
    assert "Meadow swatch" in result.stdout
    after = run(store, "gauge", "list")
    assert doomed not in after.stdout
    assert keep in after.stdout
    assert after.stdout.splitlines()[-1] == "1 swatch recorded"


def test_gauge_delete_accepts_an_uppercase_id(store: Path) -> None:
    swatch_id = add_swatch(store)
    result = run(store, "gauge", "delete", swatch_id.upper())
    assert result.returncode == 0


def test_gauge_delete_unknown_id_lists_valid_ids(store: Path) -> None:
    first = add_swatch(store, name="Meadow swatch")
    second = add_swatch(store, name="Fern rib", sts="26")
    result = run(store, "gauge", "delete", "zz99")
    assert result.returncode == 3
    assert "zz99" in result.stderr
    assert first in result.stderr and second in result.stderr
    after = run(store, "gauge", "list")
    assert after.stdout.splitlines()[-1] == "2 swatches recorded"


# ---------------------------------------------------------------------------
# F2 - yarn stash yardage ledger
# ---------------------------------------------------------------------------
def test_stash_add_computes_total_yards_and_lists_the_row(store: Path) -> None:
    yarn_id = add_yarn(store, name="Meadow DK", colorway="Fern", skeins="3", yards="200")
    assert re.fullmatch(r"[0-9a-f]{4}", yarn_id)
    result = run(store, "stash", "list")
    row = next(line for line in result.stdout.splitlines() if yarn_id in line)
    assert "Meadow DK" in row
    assert "Fern" in row
    assert "600" in row
    assert result.stdout.splitlines()[-1] == "Total remaining: 600 yd"


def test_stash_use_deducts_yardage(store: Path) -> None:
    yarn_id = add_yarn(store, skeins="3", yards="200")
    result = run(store, "stash", "use", yarn_id, "--yards", "150")
    assert result.returncode == 0
    assert "450" in result.stdout
    listing = run(store, "stash", "list")
    row = next(line for line in listing.stdout.splitlines() if yarn_id in line)
    assert row.split()[-1] == "450"


def test_stash_list_footer_sums_every_yarn(store: Path) -> None:
    first = add_yarn(store, name="Meadow DK", colorway="Fern", skeins="3", yards="200")
    add_yarn(store, name="Alpaca Cloud", colorway="Mist", skeins="2", yards="100")
    run(store, "stash", "use", first, "--yards", "150")
    result = run(store, "stash", "list")
    assert result.stdout.splitlines()[-1] == "Total remaining: 650 yd"


def test_stash_list_empty_hint(store: Path) -> None:
    result = run(store, "stash", "list")
    assert result.returncode == 0
    assert (
        'No yarn yet - add some with: gaugegrove stash add --name "Meadow DK" '
        '--colorway "Fern" --skeins 3 --yards 200' in result.stdout
    )


def test_stash_use_rejects_negative_usage(store: Path) -> None:
    yarn_id = add_yarn(store, skeins="3", yards="200")
    run(store, "stash", "use", yarn_id, "--yards", "150")
    result = run(store, "stash", "use", yarn_id, "--yards", "-50")
    assert result.returncode == 2
    assert len(result.stderr.strip().splitlines()) == 1
    assert "greater than zero" in result.stderr
    listing = run(store, "stash", "list")
    assert listing.stdout.splitlines()[-1] == "Total remaining: 450 yd"


def test_stash_use_rejects_more_than_remaining(store: Path) -> None:
    yarn_id = add_yarn(store, skeins="3", yards="200")
    run(store, "stash", "use", yarn_id, "--yards", "150")
    result = run(store, "stash", "use", yarn_id, "--yards", "9999")
    assert result.returncode == 2
    assert "only 450 yd remain" in result.stderr
    assert yarn_id in result.stderr
    listing = run(store, "stash", "list")
    assert listing.stdout.splitlines()[-1] == "Total remaining: 450 yd"


def test_stash_use_unknown_id_lists_valid_ids(store: Path) -> None:
    yarn_id = add_yarn(store)
    result = run(store, "stash", "use", "zz99", "--yards", "50")
    assert result.returncode == 3
    assert "zz99" in result.stderr
    assert yarn_id in result.stderr
    listing = run(store, "stash", "list")
    assert listing.stdout.splitlines()[-1] == "Total remaining: 600 yd"


# ---------------------------------------------------------------------------
# F3 - pattern size calculator
# ---------------------------------------------------------------------------
def test_calc_from_a_typed_gauge(store: Path) -> None:
    result = run(
        store, "calc", "--sts", "22", "--rows", "30",
        "--circumference", "96", "--ease", "4", "--length", "40",
    )
    assert result.returncode == 0
    assert "Cast on 220 stitches" in result.stdout
    assert "Knit 120 rows" in result.stdout
    assert result.stdout.splitlines()[-1] == (
        "stitches = (circumference + ease) / 10 x stitch gauge; "
        "rows = length / 10 x row gauge"
    )


def test_calc_from_a_saved_swatch(store: Path) -> None:
    swatch_id = added_id(
        store, "gauge", "add", "--name", "Cotton rib", "--sts", "20", "--rows", "24"
    )
    result = run(
        store, "calc", "--swatch", swatch_id,
        "--circumference", "96", "--ease", "4", "--length", "40",
    )
    assert result.returncode == 0
    assert "Cast on 200 stitches" in result.stdout
    assert "Knit 96 rows" in result.stdout
    assert swatch_id in result.stdout
    assert result.stdout.splitlines()[-1].startswith("stitches = ")


def test_calc_ease_defaults_to_zero(store: Path) -> None:
    result = run(
        store, "calc", "--sts", "20", "--rows", "24",
        "--circumference", "50", "--length", "30",
    )
    assert result.returncode == 0
    assert "Cast on 100 stitches" in result.stdout
    assert "Knit 72 rows" in result.stdout


def test_calc_rounds_half_up(store: Path) -> None:
    # 22 sts per 10 cm over 55 cm finished width = 121.0 -> 121 stitches
    # 30 rows per 10 cm over 25 cm = 75.0 rows; 25.5 cm -> 76.5 -> 77 rows
    result = run(
        store, "calc", "--sts", "22", "--rows", "30",
        "--circumference", "55", "--ease", "0", "--length", "25.5",
    )
    assert "Cast on 121 stitches" in result.stdout
    assert "Knit 77 rows" in result.stdout


def test_calc_without_any_gauge_prints_the_hint(store: Path) -> None:
    result = run(store, "calc", "--circumference", "96", "--ease", "4", "--length", "40")
    assert result.returncode == 2
    assert result.stderr.strip() == (
        "Give a saved swatch with --swatch <id>, or type a gauge with --sts and "
        "--rows, plus --circumference, --ease and --length"
    )
    assert "stitches" not in result.stdout


def test_calc_rejects_zero_and_negative_circumference(store: Path) -> None:
    zero = run(
        store, "calc", "--sts", "22", "--rows", "30",
        "--circumference", "0", "--ease", "4", "--length", "40",
    )
    assert zero.returncode == 2
    assert zero.stderr.strip() == "Circumference must be greater than zero (got 0)."
    assert "Cast on" not in zero.stdout

    negative = run(
        store, "calc", "--sts", "22", "--rows", "30",
        "--circumference", "-10", "--ease", "4", "--length", "40",
    )
    assert negative.returncode == 2
    assert negative.stderr.strip() == "Circumference must be greater than zero (got -10)."
    assert "Knit" not in negative.stdout


def test_calc_rejects_zero_length(store: Path) -> None:
    result = run(
        store, "calc", "--sts", "22", "--rows", "30",
        "--circumference", "96", "--ease", "4", "--length", "0",
    )
    assert result.returncode == 2
    assert result.stderr.strip() == "Length must be greater than zero (got 0)."
    assert "Cast on" not in result.stdout


def test_calc_unknown_swatch_lists_valid_ids(store: Path) -> None:
    first = add_swatch(store, name="Meadow swatch")
    second = add_swatch(store, name="Fern rib", sts="26", rows="34")
    result = run(
        store, "calc", "--swatch", "zz99",
        "--circumference", "96", "--ease", "4", "--length", "40",
    )
    assert result.returncode == 3
    assert "zz99" in result.stderr
    assert first in result.stderr and second in result.stderr
    assert "Cast on" not in result.stdout


# ---------------------------------------------------------------------------
# T5 - validation and one-line errors
# ---------------------------------------------------------------------------
def test_gauge_add_rejects_a_non_numeric_gauge(store: Path) -> None:
    result = run(store, "gauge", "add", "--name", "Test", "--sts", "abc", "--rows", "30")
    assert result.returncode == 2
    assert result.stderr.strip() == "Stitches must be a number (got 'abc')."
    assert len(result.stderr.strip().splitlines()) == 1
    listing = run(store, "gauge", "list")
    assert listing.stdout.startswith("No swatches yet")


def test_gauge_add_rejects_a_zero_gauge(store: Path) -> None:
    result = run(store, "gauge", "add", "--name", "Test", "--sts", "0", "--rows", "30")
    assert result.returncode == 2
    assert result.stderr.strip() == "Stitches must be greater than zero (got 0)."
    listing = run(store, "gauge", "list")
    assert listing.stdout.startswith("No swatches yet")


def test_gauge_add_rejects_a_zero_row_gauge(store: Path) -> None:
    result = run(store, "gauge", "add", "--name", "Test", "--sts", "22", "--rows", "0")
    assert result.returncode == 2
    assert result.stderr.strip() == "Rows must be greater than zero (got 0)."


def test_corrupted_store_is_one_line_without_a_traceback(store: Path) -> None:
    store.write_text("{not json", encoding="utf-8")
    result = run(store, "stash", "list")
    assert result.returncode == 4
    assert len(result.stderr.strip().splitlines()) == 1
    assert str(store) in result.stderr
    assert "not valid JSON" in result.stderr
    assert "Traceback" not in result.stderr
    assert result.stdout == ""


def test_store_with_wrong_shape_is_reported(store: Path) -> None:
    store.write_text(json.dumps([1, 2, 3]), encoding="utf-8")
    result = run(store, "gauge", "list")
    assert result.returncode == 4
    assert str(store) in result.stderr
    assert "Traceback" not in result.stderr


def test_missing_required_option_is_one_sentence(store: Path) -> None:
    result = run(store, "gauge", "add", "--sts", "22", "--rows", "30")
    assert result.returncode == 2
    assert result.stderr.strip() == "Missing required option: --name."
    assert "usage:" not in result.stderr


def test_unknown_option_is_one_sentence(store: Path) -> None:
    result = run(store, "gauge", "list", "--nope")
    assert result.returncode == 2
    assert len(result.stderr.strip().splitlines()) == 1
    assert "--nope" in result.stderr


def test_stash_add_rejects_absurd_skein_counts(store: Path) -> None:
    result = run(
        store, "stash", "add", "--name", "Meadow DK", "--colorway", "Fern",
        "--skeins", "99999", "--yards", "200",
    )
    assert result.returncode == 2
    assert "at most 10000" in result.stderr
    listing = run(store, "stash", "list")
    assert listing.stdout.startswith("No yarn yet")


# ---------------------------------------------------------------------------
# Machine-readable output
# ---------------------------------------------------------------------------
def test_gauge_list_json(store: Path) -> None:
    swatch_id = add_swatch(store)
    result = run(store, "gauge", "list", "--json")
    payload = json.loads(result.stdout)
    assert payload["count"] == 1
    assert payload["swatches"][0]["id"] == swatch_id
    assert payload["swatches"][0]["sts_per_10cm"] == 22.0


def test_stash_list_json_reports_total_remaining(store: Path) -> None:
    yarn_id = add_yarn(store, skeins="3", yards="200")
    run(store, "stash", "use", yarn_id, "--yards", "150")
    result = run(store, "stash", "list", "--json")
    payload = json.loads(result.stdout)
    assert payload["total_remaining"] == 450
    assert payload["yarns"][0]["yards_remaining"] == 450


def test_calc_json(store: Path) -> None:
    result = run(
        store, "calc", "--sts", "22", "--rows", "30",
        "--circumference", "96", "--ease", "4", "--length", "40", "--json",
    )
    payload = json.loads(result.stdout)
    assert payload["stitches"] == 220
    assert payload["rows"] == 120
    assert payload["formula"].startswith("stitches = (circumference + ease)")
