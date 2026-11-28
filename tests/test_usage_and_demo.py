"""Tests for the demo script and for the top-level usage surface."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "gaugegrove.py"


def run(store_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items() if key != "NO_COLOR"}
    env["GAUGEGROVE_DATA"] = str(store_path)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
        check=False,
    )


def test_unknown_command_is_one_sentence(tmp_path: Path) -> None:
    result = run(tmp_path / "store.json", "freq")
    assert result.returncode == 2
    assert result.stderr.strip() == (
        "Unknown command 'freq'; expected one of gauge, stash, calc."
    )


def test_unknown_subcommand_is_one_sentence(tmp_path: Path) -> None:
    result = run(tmp_path / "store.json", "gauge", "frobnicate")
    assert result.returncode == 2
    assert result.stderr.strip() == (
        "Unknown command 'frobnicate'; expected one of add, list, delete."
    )


def test_every_group_help_exits_zero(tmp_path: Path) -> None:
    store = tmp_path / "store.json"
    for group, marker in (
        ("gauge", "{add,list,delete}"),
        ("stash", "{add,list,use}"),
        ("calc", "--circumference"),
    ):
        result = run(store, group, "--help")
        assert result.returncode == 0
        assert marker in result.stdout


def test_no_colour_flag_is_accepted_everywhere(tmp_path: Path) -> None:
    store = tmp_path / "store.json"
    assert run(store, "--no-color", "gauge", "list").returncode == 0
    assert run(store, "gauge", "list", "--no-color").returncode == 0


def test_demo_script_runs_end_to_end(tmp_path: Path) -> None:
    store = tmp_path / "demo.json"
    env = dict(os.environ)
    env["GAUGEGROVE_DATA"] = str(store)
    env["PYTHON"] = sys.executable
    result = subprocess.run(
        ["bash", "demo.sh"],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
        check=False,
    )
    assert result.returncode == 0, result.stderr
    # Results go to stdout, the one-line failures to stderr; a terminal shows both.
    results = result.stdout
    transcript = result.stdout + result.stderr
    assert "Cast on 220 stitches" in results
    assert "Knit 120 rows" in results
    assert "4 swatches recorded" in results
    assert "Total remaining: 1985 yd" in results
    assert "Saved to" in results
    assert "Stitches must be a number (got 'abc')." in transcript
    assert "not valid JSON" in transcript
    assert "(exit 2)" in transcript
    assert store.exists()
