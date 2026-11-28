"""Unit tests for the arithmetic and rendering helpers inside gaugegrove.py."""

from __future__ import annotations

import pytest

import gaugegrove


def test_compute_counts_matches_the_documented_formula() -> None:
    assert gaugegrove.compute_counts(22, 30, 96, 4, 40) == (220, 120)
    assert gaugegrove.compute_counts(20, 24, 96, 4, 40) == (200, 96)


def test_compute_counts_rounds_half_up() -> None:
    # 22 sts / 10 cm * 55 cm = 121.0; 30 rows / 10 cm * 25.5 cm = 76.5 -> 77
    assert gaugegrove.compute_counts(22, 30, 55, 0, 25.5) == (121, 77)


def test_compute_counts_handles_negative_ease() -> None:
    # 20 sts / 10 cm * (96 - 6) cm = 180 stitches
    assert gaugegrove.compute_counts(20, 24, 96, -6, 40) == (180, 96)


def test_round_half_up_is_not_bankers_rounding() -> None:
    assert gaugegrove.round_half_up(0.5) == 1
    assert gaugegrove.round_half_up(1.5) == 2
    assert gaugegrove.round_half_up(2.5) == 3


@pytest.mark.parametrize(
    ("value", "expected"),
    [(22.0, "22"), (4.0, "4"), (22.5, "22.5"), (22.25, "22.25"), (0.125, "0.12")],
)
def test_format_number(value: float, expected: str) -> None:
    assert gaugegrove.format_number(value) == expected


def test_parse_positive_number_rejects_non_numbers() -> None:
    with pytest.raises(gaugegrove.UsageError) as caught:
        gaugegrove.parse_positive_number("abc", "Stitches", 200)
    assert caught.value.message == "Stitches must be a number (got 'abc')."


def test_parse_positive_number_rejects_zero_and_negatives() -> None:
    with pytest.raises(gaugegrove.UsageError) as caught:
        gaugegrove.parse_positive_number("0", "Stitches", 200)
    assert caught.value.message == "Stitches must be greater than zero (got 0)."


def test_parse_positive_number_rejects_infinity() -> None:
    with pytest.raises(gaugegrove.UsageError):
        gaugegrove.parse_positive_number("inf", "Stitches", 200)


def test_parse_whole_number_requires_a_whole_number() -> None:
    with pytest.raises(gaugegrove.UsageError) as caught:
        gaugegrove.parse_whole_number("3.5", "Skeins", 10)
    assert caught.value.message == "Skeins must be a whole number (got '3.5')."


def test_render_table_aligns_columns_and_ends_without_trailing_space() -> None:
    lines = gaugegrove.render_table(
        ["id", "name"],
        [["c3d4", "Meadow swatch"], ["a1b2", "Fern rib"]],
        ["left", "left"],
    )
    assert lines[0].startswith("id")
    assert lines[1] == "\u2500" * 4 + "  " + "\u2500" * 13
    assert all(line == line.rstrip() for line in lines)
    assert lines[2].startswith("c3d4")


def test_new_record_id_is_four_lowercase_hex_characters() -> None:
    record_id = gaugegrove.new_record_id(set())
    assert len(record_id) == 4
    assert all(character in "0123456789abcdef" for character in record_id)


def test_new_record_id_avoids_collisions() -> None:
    taken = {"0" * 4}
    for _ in range(20):
        record_id = gaugegrove.new_record_id(taken)
        assert record_id not in taken
        taken.add(record_id)


def test_save_and_load_round_trip(tmp_path) -> None:
    path = tmp_path / "store.json"
    store = gaugegrove.blank_store()
    store["yarns"].append(
        {
            "id": "a1b2",
            "name": "Meadow DK",
            "colorway": "Fern",
            "skeins": 3,
            "yards_per_skein": 200,
            "yards_total": 600,
            "yards_used": 150,
            "created_at": "2024-05-01T10:00:00+00:00",
        }
    )
    gaugegrove.save_store(path, store)
    loaded = gaugegrove.load_store(path)
    assert loaded["yarns"][0]["yards_total"] == 600
    assert gaugegrove.remaining_yards(loaded["yarns"][0]) == 450


def test_store_path_honours_the_environment_override(monkeypatch, tmp_path) -> None:
    override = tmp_path / "elsewhere.json"
    monkeypatch.setenv("GAUGEGROVE_DATA", str(override))
    assert gaugegrove.store_path() == override


def test_store_path_falls_back_to_the_home_file(monkeypatch) -> None:
    monkeypatch.delenv("GAUGEGROVE_DATA", raising=False)
    assert gaugegrove.store_path().name == ".gaugegrove.json"


def test_load_store_reports_invalid_json(tmp_path) -> None:
    path = tmp_path / "store.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(gaugegrove.StoreError) as caught:
        gaugegrove.load_store(path)
    assert "not valid JSON" in caught.value.message
    assert str(path) in caught.value.message


def test_load_store_rejects_malformed_records(tmp_path) -> None:
    path = tmp_path / "store.json"
    path.write_text('{"version": 1, "swatches": [{"id": "a1b2"}], "yarns": []}', encoding="utf-8")
    with pytest.raises(gaugegrove.StoreError):
        gaugegrove.load_store(path)


def test_palette_is_a_no_op_when_disabled() -> None:
    palette = gaugegrove.Palette(False)
    assert palette.accent("Cast on 220 stitches") == "Cast on 220 stitches"


def test_palette_uses_the_committed_accent_hex() -> None:
    palette = gaugegrove.Palette(True)
    assert palette.accent("x") == "\x1b[38;2;106;114;192mx\x1b[0m"
    assert gaugegrove.THEME["accent"] == "#6a72c0"
