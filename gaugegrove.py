#!/usr/bin/env python3
"""GaugeGrove - knit swatch tension recorder, yarn stash ledger and size calculator.

One file, standard library only, no network access at any point. All state lives
in a single human-readable JSON document (``~/.gaugegrove.json`` by default,
overridable with ``GAUGEGROVE_DATA``) that is written atomically.

Design direction committed for this product (calm-precise / terminal dark):
monospace, no chrome, box-drawing separators, aligned columns, one accent used
for primary status only.  The accent is ``oklch(0.58 0.12 278)`` which is
``#6a72c0`` in hex; the hex value is what reaches the terminal as an ANSI
truecolour sequence, because no terminal parses oklch().
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import secrets
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, NoReturn, Sequence

PROGRAM = "gaugegrove"
VERSION = "1.0.0"
STORE_VERSION = 1
DEFAULT_STORE_FILENAME = ".gaugegrove.json"

ENV_STORE = "GAUGEGROVE_DATA"
ENV_DEBUG = "GAUGEGROVE_DEBUG"
ENV_NO_COLOR = "NO_COLOR"

FORMULA_LINE = (
    "stitches = (circumference + ease) / 10 x stitch gauge; "
    "rows = length / 10 x row gauge"
)

CALC_HINT = (
    "Give a saved swatch with --swatch <id>, or type a gauge with --sts and "
    "--rows, plus --circumference, --ease and --length"
)

# Validation ceilings: every user number is bounded on both ends so an absurd
# input can never reach the store or overflow the arithmetic.
MAX_GAUGE_PER_10CM = 200.0
MAX_MEASURE_CM = 500.0
MAX_EASE_CM = 500.0
MAX_NEEDLE_MM = 25.0
MAX_SKEINS = 10_000
MAX_YARDS_PER_SKEIN = 100_000
MAX_YARDS_PER_USE = 1_000_000

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_USAGE = 2
EXIT_NOT_FOUND = 3
EXIT_STORE = 4
EXIT_INTERRUPTED = 130

# ---------------------------------------------------------------------------
# Design tokens - the committed palette for this build.
# accent: oklch(0.58 0.12 278) == #6a72c0, neutral ramp around terminal dark.
# ---------------------------------------------------------------------------
THEME: dict[str, str] = {
    "accent": "#6a72c0",
    "accent_oklch": "oklch(0.58 0.12 278)",
    "text": "#e6e7ee",
    "muted": "#9a9db1",
    "rule": "#4c4f61",
    "danger": "#d9768a",
}
_ANSI_ROLES: dict[str, str] = {
    "accent": "38;2;106;114;192",
    "muted": "38;2;154;157;177",
    "danger": "38;2;217;118;138",
}


@dataclass(frozen=True, slots=True)
class Palette:
    """Optional ANSI colouring; a no-op when disabled (pipes, NO_COLOR)."""

    enabled: bool

    def _paint(self, text: str, role: str) -> str:
        if not self.enabled or not text:
            return text
        return f"\x1b[{_ANSI_ROLES[role]}m{text}\x1b[0m"

    def accent(self, text: str) -> str:
        return self._paint(text, "accent")

    def muted(self, text: str) -> str:
        return self._paint(text, "muted")

    def danger(self, text: str) -> str:
        return self._paint(text, "danger")


# ---------------------------------------------------------------------------
# Errors: every failure is one human sentence, never a traceback.
# ---------------------------------------------------------------------------
class GaugeGroveError(Exception):
    """Base class for the single-sentence failures GaugeGrove can explain."""

    exit_code = EXIT_USAGE

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class UsageError(GaugeGroveError):
    exit_code = EXIT_USAGE


class NotFoundError(GaugeGroveError):
    exit_code = EXIT_NOT_FOUND


class StoreError(GaugeGroveError):
    exit_code = EXIT_STORE


# ---------------------------------------------------------------------------
# Store: one indented JSON document, written temp-file-then-os.replace.
# ---------------------------------------------------------------------------
def store_path() -> Path:
    """Return the store location: $GAUGEGROVE_DATA or ~/.gaugegrove.json."""
    override = os.environ.get(ENV_STORE, "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / DEFAULT_STORE_FILENAME


def blank_store() -> dict[str, Any]:
    return {"version": STORE_VERSION, "swatches": [], "yarns": []}


def _os_reason(exc: OSError) -> str:
    return exc.strerror or str(exc)


def load_store(path: Path) -> dict[str, Any]:
    """Read the store, creating an empty document on first use."""
    if not path.exists():
        store = blank_store()
        save_store(path, store)
        return store
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise StoreError(
            f"Cannot read the data file {path} ({_os_reason(exc)})."
        ) from exc
    try:
        document = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise StoreError(
            f"The data file {path} is not valid JSON "
            f"(line {exc.lineno}, column {exc.colno})."
        ) from exc
    return _validated_store(document, path)


def _validated_store(document: Any, path: Path) -> dict[str, Any]:
    if not isinstance(document, dict):
        raise StoreError(
            f"The data file {path} is not a GaugeGrove store "
            "(expected a JSON object with swatches and yarns lists)."
        )
    swatches = document.get("swatches", [])
    yarns = document.get("yarns", [])
    if not isinstance(swatches, list) or not isinstance(yarns, list):
        raise StoreError(
            f"The data file {path} is not a GaugeGrove store "
            "(expected a JSON object with swatches and yarns lists)."
        )
    return {
        "version": STORE_VERSION,
        "swatches": [_validated_swatch(item, path) for item in swatches],
        "yarns": [_validated_yarn(item, path) for item in yarns],
    }


def _record_field(record: dict[str, Any], key: str, kind: str, path: Path) -> Any:
    value = record.get(key)
    if kind == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise StoreError(
                f"The data file {path} has a record with a non-numeric {key}; "
                "fix or remove that record."
            )
        return float(value)
    if not isinstance(value, str):
        raise StoreError(
            f"The data file {path} has a record with a missing {key}; "
            "fix or remove that record."
        )
    return value


def _validated_swatch(item: Any, path: Path) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise StoreError(
            f"The data file {path} has a malformed swatch record; "
            "fix or remove that record."
        )
    needle = item.get("needle_mm")
    if needle is not None and (
        isinstance(needle, bool) or not isinstance(needle, (int, float))
    ):
        raise StoreError(
            f"The data file {path} has a swatch with a non-numeric needle_mm; "
            "fix or remove that record."
        )
    return {
        "id": _record_field(item, "id", "text", path),
        "name": _record_field(item, "name", "text", path),
        "sts_per_10cm": _record_field(item, "sts_per_10cm", "number", path),
        "rows_per_10cm": _record_field(item, "rows_per_10cm", "number", path),
        "needle_mm": None if needle is None else float(needle),
        "created_at": _record_field(item, "created_at", "text", path),
    }


def _validated_yarn(item: Any, path: Path) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise StoreError(
            f"The data file {path} has a malformed yarn record; "
            "fix or remove that record."
        )
    record: dict[str, Any] = {
        "id": _record_field(item, "id", "text", path),
        "name": _record_field(item, "name", "text", path),
        "colorway": _record_field(item, "colorway", "text", path),
        "created_at": _record_field(item, "created_at", "text", path),
    }
    for key in ("skeins", "yards_per_skein", "yards_total", "yards_used"):
        value = item.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise StoreError(
                f"The data file {path} has a yarn record with a non-numeric {key}; "
                "fix or remove that record."
            )
        record[key] = int(value)
    return record


def save_store(path: Path, store: dict[str, Any]) -> None:
    """Write the store atomically: temp file in the same directory, then replace."""
    payload = json.dumps(store, indent=2, ensure_ascii=False) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise StoreError(
            f"Cannot create the folder {path.parent} ({_os_reason(exc)})."
        ) from exc
    try:
        handle_fd, temp_name = tempfile.mkstemp(
            dir=str(path.parent), prefix=".gaugegrove-", suffix=".tmp"
        )
    except OSError as exc:
        raise StoreError(
            f"Cannot write the data file {path} ({_os_reason(exc)})."
        ) from exc
    try:
        with os.fdopen(handle_fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except OSError as exc:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise StoreError(
            f"Cannot write the data file {path} ({_os_reason(exc)})."
        ) from exc


def new_record_id(taken: set[str]) -> str:
    """A 4-character lowercase hex id, unique within the store."""
    for _ in range(4096):
        candidate = secrets.token_hex(2)
        if candidate not in taken:
            return candidate
    raise StoreError("Cannot allocate a new 4-character id: the store is full.")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


# ---------------------------------------------------------------------------
# Input parsing helpers - every rejection is one named sentence.
# ---------------------------------------------------------------------------
def format_number(value: float) -> str:
    """Render a number without a pointless trailing ``.0``."""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def require_text(raw: str | None, label: str) -> str:
    text = (raw or "").strip()
    if not text:
        raise UsageError(f"{label} must not be empty.")
    return text


def parse_number(raw: str | None, label: str) -> float:
    text = "" if raw is None else str(raw).strip()
    try:
        value = float(text)
    except (TypeError, ValueError):
        raise UsageError(f"{label} must be a number (got '{text}').") from None
    if not math.isfinite(value):
        raise UsageError(f"{label} must be a number (got '{text}').")
    return value


def parse_positive_number(
    raw: str | None, label: str, maximum: float, unit: str = ""
) -> float:
    value = parse_number(raw, label)
    if value <= 0:
        raise UsageError(
            f"{label} must be greater than zero (got {format_number(value)})."
        )
    if value > maximum:
        suffix = f" {unit}" if unit else ""
        raise UsageError(
            f"{label} must be at most {format_number(maximum)}{suffix} "
            f"(got {format_number(value)})."
        )
    return value


def parse_whole_number(raw: str | None, label: str, maximum: int) -> int:
    text = "" if raw is None else str(raw).strip()
    try:
        value = int(text)
    except (TypeError, ValueError):
        raise UsageError(
            f"{label} must be a whole number (got '{text}')."
        ) from None
    if value <= 0:
        raise UsageError(f"{label} must be greater than zero (got {value}).")
    if value > maximum:
        raise UsageError(f"{label} must be at most {maximum} (got {value}).")
    return value


def normalise_id(raw: str) -> str:
    return (raw or "").strip().lower()


def _valid_ids(records: list[dict[str, Any]], singular: str, plural: str) -> str:
    ids = [record["id"] for record in records]
    if not ids:
        return f"There are no saved {plural} yet."
    return f"Valid {singular} ids: {', '.join(ids)}."


def find_swatch(store: dict[str, Any], raw_id: str) -> dict[str, Any]:
    wanted = normalise_id(raw_id)
    for swatch in store["swatches"]:
        if swatch["id"] == wanted:
            return swatch
    raise NotFoundError(
        f"No swatch with id {wanted or '(none)'}. "
        f"{_valid_ids(store['swatches'], 'swatch', 'swatches')}"
    )


def find_yarn(store: dict[str, Any], raw_id: str) -> dict[str, Any]:
    wanted = normalise_id(raw_id)
    for yarn in store["yarns"]:
        if yarn["id"] == wanted:
            return yarn
    raise NotFoundError(
        f"No yarn with id {wanted or '(none)'}. "
        f"{_valid_ids(store['yarns'], 'yarn', 'yarns')}"
    )


# ---------------------------------------------------------------------------
# Rendering: aligned columns with a box-drawing rule, deterministic output.
# ---------------------------------------------------------------------------
def render_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    aligns: Sequence[str],
) -> list[str]:
    widths = [len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))

    def render_row(cells: Sequence[str]) -> str:
        padded = [
            cell.rjust(widths[index]) if aligns[index] == "right" else cell.ljust(widths[index])
            for index, cell in enumerate(cells)
        ]
        return "  ".join(padded).rstrip()

    lines = [render_row(headers), "  ".join("\u2500" * width for width in widths)]
    lines.extend(render_row(row) for row in rows)
    return lines


def needle_label(needle: float | None) -> str:
    """Needle sizes: one decimal when whole (4.0 mm), two when finer (3.25 mm)."""
    if needle is None:
        return "-"
    if float(needle).is_integer():
        return f"{needle:.1f} mm"
    return f"{needle:.2f}".rstrip("0").rstrip(".") + " mm"


def remaining_yards(yarn: dict[str, Any]) -> int:
    return int(yarn["yards_total"]) - int(yarn["yards_used"])


def emit(lines: Sequence[str]) -> None:
    for line in lines:
        print(line)


def emit_json(payload: Any) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


# ---------------------------------------------------------------------------
# gauge add / list / delete
# ---------------------------------------------------------------------------
def cmd_gauge_add(args: argparse.Namespace, palette: Palette) -> int:
    name = require_text(args.name, "Name")
    sts = parse_positive_number(args.sts, "Stitches", MAX_GAUGE_PER_10CM, "per 10 cm")
    rows = parse_positive_number(args.rows, "Rows", MAX_GAUGE_PER_10CM, "per 10 cm")
    needle = None
    if args.needle is not None:
        needle = parse_positive_number(args.needle, "Needle", MAX_NEEDLE_MM, "mm")

    path = store_path()
    store = load_store(path)
    swatch = {
        "id": new_record_id({item["id"] for item in store["swatches"]}),
        "name": name,
        "sts_per_10cm": sts,
        "rows_per_10cm": rows,
        "needle_mm": needle,
        "created_at": now_iso(),
    }
    store["swatches"].append(swatch)
    save_store(path, store)

    print(
        f"{palette.accent('Added swatch')} {swatch['id']}: {name} - "
        f"{format_number(sts)} sts / {format_number(rows)} rows per 10 cm, "
        f"needle {needle_label(needle)}"
    )
    print(palette.muted(f"Saved to {path}"))
    return EXIT_OK


def cmd_gauge_list(args: argparse.Namespace, palette: Palette) -> int:
    store = load_store(store_path())
    swatches = store["swatches"]
    if args.json:
        emit_json({"count": len(swatches), "swatches": swatches})
        return EXIT_OK
    if not swatches:
        print(
            "No swatches yet - add one with: gaugegrove gauge add "
            '--name "Meadow swatch" --sts 22 --rows 30 --needle 4.0'
        )
        return EXIT_OK

    rows = [
        [
            swatch["id"],
            swatch["name"],
            format_number(swatch["sts_per_10cm"]),
            format_number(swatch["rows_per_10cm"]),
            needle_label(swatch["needle_mm"]),
        ]
        for swatch in swatches
    ]
    emit(
        render_table(
            ["id", "name", "sts/10cm", "rows/10cm", "needle"],
            rows,
            ["left", "left", "right", "right", "left"],
        )
    )
    noun = "swatch" if len(swatches) == 1 else "swatches"
    print(palette.accent(f"{len(swatches)} {noun} recorded"))
    return EXIT_OK


def cmd_gauge_delete(args: argparse.Namespace, palette: Palette) -> int:
    path = store_path()
    store = load_store(path)
    swatch = find_swatch(store, args.id)
    store["swatches"] = [
        item for item in store["swatches"] if item["id"] != swatch["id"]
    ]
    save_store(path, store)
    print(
        f"{palette.accent('Deleted swatch')} {swatch['id']}: {swatch['name']} - "
        f"{format_number(swatch['sts_per_10cm'])} sts / "
        f"{format_number(swatch['rows_per_10cm'])} rows per 10 cm, "
        f"needle {needle_label(swatch['needle_mm'])}"
    )
    return EXIT_OK


# ---------------------------------------------------------------------------
# stash add / list / use
# ---------------------------------------------------------------------------
def cmd_stash_add(args: argparse.Namespace, palette: Palette) -> int:
    name = require_text(args.name, "Name")
    colorway = require_text(args.colorway, "Colorway")
    skeins = parse_whole_number(args.skeins, "Skeins", MAX_SKEINS)
    yards_per_skein = parse_whole_number(
        args.yards, "Yards per skein", MAX_YARDS_PER_SKEIN
    )

    path = store_path()
    store = load_store(path)
    yarn = {
        "id": new_record_id({item["id"] for item in store["yarns"]}),
        "name": name,
        "colorway": colorway,
        "skeins": skeins,
        "yards_per_skein": yards_per_skein,
        "yards_total": skeins * yards_per_skein,
        "yards_used": 0,
        "created_at": now_iso(),
    }
    store["yarns"].append(yarn)
    save_store(path, store)

    print(
        f"{palette.accent('Added yarn')} {yarn['id']}: {name} ({colorway}) - "
        f"{skeins} skeins x {yards_per_skein} yd = {yarn['yards_total']} yd total"
    )
    print(palette.muted(f"Saved to {path}"))
    return EXIT_OK


def cmd_stash_list(args: argparse.Namespace, palette: Palette) -> int:
    store = load_store(store_path())
    yarns = store["yarns"]
    if args.json:
        emit_json(
            {
                "count": len(yarns),
                "total_remaining": sum(remaining_yards(yarn) for yarn in yarns),
                "yarns": [
                    dict(yarn, yards_remaining=remaining_yards(yarn)) for yarn in yarns
                ],
            }
        )
        return EXIT_OK
    if not yarns:
        print(
            "No yarn yet - add some with: gaugegrove stash add "
            '--name "Meadow DK" --colorway "Fern" --skeins 3 --yards 200'
        )
        return EXIT_OK

    rows = [
        [
            yarn["id"],
            yarn["name"],
            yarn["colorway"],
            str(yarn["yards_total"]),
            str(remaining_yards(yarn)),
        ]
        for yarn in yarns
    ]
    emit(
        render_table(
            ["id", "name", "colorway", "total yd", "remaining yd"],
            rows,
            ["left", "left", "left", "right", "right"],
        )
    )
    total = sum(remaining_yards(yarn) for yarn in yarns)
    print(palette.accent(f"Total remaining: {total} yd"))
    return EXIT_OK


def cmd_stash_use(args: argparse.Namespace, palette: Palette) -> int:
    path = store_path()
    store = load_store(path)
    yarn = find_yarn(store, args.id)
    amount = parse_whole_number(args.yards, "Yards", MAX_YARDS_PER_USE)
    remaining = remaining_yards(yarn)
    if amount > remaining:
        raise UsageError(
            f"Cannot use {amount} yd from {yarn['id']}: only {remaining} yd remain."
        )
    yarn["yards_used"] = int(yarn["yards_used"]) + amount
    save_store(path, store)
    new_remaining = remaining_yards(yarn)
    print(
        f"{palette.accent('Used')} {amount} yd from {yarn['id']}: {yarn['name']} "
        f"({yarn['colorway']}). Remaining: {new_remaining} yd."
    )
    return EXIT_OK


# ---------------------------------------------------------------------------
# calc
# ---------------------------------------------------------------------------
def round_half_up(value: float) -> int:
    return int(math.floor(value + 0.5))


def compute_counts(
    sts_per_10cm: float,
    rows_per_10cm: float,
    circumference: float,
    ease: float,
    length: float,
) -> tuple[int, int]:
    """stitches = (circumference + ease) / 10 x stitch gauge; rows likewise."""
    stitches = (circumference + ease) / 10.0 * sts_per_10cm
    rows = length / 10.0 * rows_per_10cm
    return round_half_up(stitches), round_half_up(rows)


def resolve_gauge(
    store: dict[str, Any], args: argparse.Namespace
) -> tuple[float, float, str, dict[str, Any] | None]:
    """Return (stitch gauge, row gauge, described source, swatch-or-None)."""
    if args.swatch:
        swatch = find_swatch(store, args.swatch)
        source = f"swatch {swatch['id']} '{swatch['name']}'"
        return swatch["sts_per_10cm"], swatch["rows_per_10cm"], source, swatch
    if args.sts is None and args.rows is None:
        raise UsageError(CALC_HINT)
    if args.sts is None or args.rows is None:
        raise UsageError("A typed gauge needs both --sts and --rows.")
    sts = parse_positive_number(args.sts, "Stitches", MAX_GAUGE_PER_10CM, "per 10 cm")
    rows = parse_positive_number(args.rows, "Rows", MAX_GAUGE_PER_10CM, "per 10 cm")
    return sts, rows, "typed with --sts/--rows", None


def cmd_calc(args: argparse.Namespace, palette: Palette) -> int:
    store = load_store(store_path())
    sts_gauge, row_gauge, source, swatch = resolve_gauge(store, args)

    if args.circumference is None:
        raise UsageError("Circumference is required (use --circumference).")
    circumference = parse_positive_number(
        args.circumference, "Circumference", MAX_MEASURE_CM, "cm"
    )
    ease = 0.0 if args.ease is None else parse_number(args.ease, "Ease")
    if abs(ease) > MAX_EASE_CM:
        raise UsageError(
            f"Ease must be between -{format_number(MAX_EASE_CM)} and "
            f"{format_number(MAX_EASE_CM)} cm (got {format_number(ease)})."
        )
    if args.length is None:
        raise UsageError("Length is required (use --length).")
    length = parse_positive_number(args.length, "Length", MAX_MEASURE_CM, "cm")

    finished = circumference + ease
    if finished <= 0:
        raise UsageError(
            "Circumference plus ease must be greater than zero "
            f"(got {format_number(circumference)} + {format_number(ease)} = "
            f"{format_number(finished)})."
        )

    stitches, rows = compute_counts(sts_gauge, row_gauge, circumference, ease, length)

    if args.json:
        emit_json(
            {
                "stitches": stitches,
                "rows": rows,
                "finished_cm": finished,
                "formula": FORMULA_LINE,
                "gauge": {
                    "sts_per_10cm": sts_gauge,
                    "rows_per_10cm": row_gauge,
                    "source": source,
                    "swatch_id": swatch["id"] if swatch else None,
                },
            }
        )
        return EXIT_OK

    print(
        f"{palette.muted('gauge')}  : {format_number(sts_gauge)} sts / "
        f"{format_number(row_gauge)} rows per 10 cm ({source})"
    )
    print(
        f"{palette.muted('body')}   : {format_number(circumference)} cm circumference "
        f"+ {format_number(ease)} cm ease = {format_number(finished)} cm finished, "
        f"{format_number(length)} cm long"
    )
    print(palette.accent(f"Cast on {stitches} stitches"))
    print(palette.accent(f"Knit {rows} rows"))
    print(FORMULA_LINE)
    return EXIT_OK


# ---------------------------------------------------------------------------
# argparse wiring
# ---------------------------------------------------------------------------
class CommandParser(argparse.ArgumentParser):
    """argparse parser whose usage failures become single-sentence errors."""

    def error(self, message: str) -> NoReturn:  # noqa: D401 - argparse contract
        raise UsageError(_humanise_argparse(message))


_INVALID_CHOICE = re.compile(
    r"^argument \S+: invalid choice: '([^']*)' \(choose from (.*)\)$"
)


def _humanise_argparse(message: str) -> str:
    text = message.strip()
    if text.startswith("the following arguments are required:"):
        missing = text.split(":", 1)[1].strip()
        return f"Missing required option: {missing}."
    if text.startswith("unrecognized arguments:"):
        extra = text.split(":", 1)[1].strip()
        return f"Unknown option: {extra}."
    choice = _INVALID_CHOICE.match(text)
    if choice is not None:
        options = ", ".join(
            part.strip().strip("'") for part in choice.group(2).split(",")
        )
        return f"Unknown command '{choice.group(1)}'; expected one of {options}."
    if not text:
        return "Invalid command line."
    return f"{text[0].upper()}{text[1:]}."


def _group_help_handler(group_parser: argparse.ArgumentParser) -> Callable[..., int]:
    """A bare group invocation (`gaugegrove stash`) prints that group's help."""

    def show_help(args: argparse.Namespace, palette: Palette) -> int:
        group_parser.print_help()
        return EXIT_OK

    return show_help


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--no-color",
        action="store_true",
        help="disable ANSI colour (also honoured via NO_COLOR)",
    )

    parser = CommandParser(
        prog=PROGRAM,
        description=(
            "GaugeGrove - record knit swatch tension, keep a yarn stash yardage "
            "ledger, and turn a gauge into a cast-on count."
        ),
        epilog=(
            "examples:\n"
            '  gaugegrove gauge add --name "Meadow swatch" --sts 22 --rows 30 --needle 4.0\n'
            "  gaugegrove gauge list\n"
            '  gaugegrove stash add --name "Meadow DK" --colorway "Fern" --skeins 3 --yards 200\n'
            "  gaugegrove calc --sts 22 --rows 30 --circumference 96 --ease 4 --length 40\n"
            "\n"
            f"state file: {DEFAULT_STORE_FILENAME} in your home folder "
            f"(override with {ENV_STORE})"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[common],
    )
    parser.add_argument("--version", action="version", version=f"{PROGRAM} {VERSION}")
    subparsers = parser.add_subparsers(dest="group", metavar="{gauge,stash,calc}")

    gauge = subparsers.add_parser(
        "gauge",
        help="record swatch tension and reuse it later",
        description="Record knit swatch tension (stitches and rows per 10 cm).",
        parents=[common],
    )
    gauge_sub = gauge.add_subparsers(dest="command", metavar="{add,list,delete}")

    gauge_add = gauge_sub.add_parser(
        "add",
        help="record a new swatch and print its 4-character id",
        description="Record a new swatch and print its 4-character id.",
        parents=[common],
    )
    gauge_add.set_defaults(handler=cmd_gauge_add)
    gauge_add.add_argument(
        "--name", required=True, help='swatch name, e.g. "Meadow swatch"'
    )
    gauge_add.add_argument("--sts", required=True, help="stitches per 10 cm")
    gauge_add.add_argument("--rows", required=True, help="rows per 10 cm")
    gauge_add.add_argument("--needle", help="needle size in mm (optional), e.g. 4.0")

    gauge_list = gauge_sub.add_parser(
        "list",
        help="show every swatch in an aligned table",
        description="Show every recorded swatch in an aligned table.",
        parents=[common],
    )
    gauge_list.set_defaults(handler=cmd_gauge_list)
    gauge_list.add_argument(
        "--json", action="store_true", help="emit JSON instead of a table"
    )

    gauge_delete = gauge_sub.add_parser(
        "delete",
        help="remove one swatch by id",
        description="Remove the swatch with the given 4-character id.",
        parents=[common],
    )
    gauge_delete.set_defaults(handler=cmd_gauge_delete)
    gauge_delete.add_argument("id", metavar="id", help="swatch id, e.g. c3d4")
    gauge.set_defaults(handler=_group_help_handler(gauge))

    stash = subparsers.add_parser(
        "stash",
        help="keep a yarn stash yardage ledger",
        description="Track yards of yarn in the stash and what is left after use.",
        parents=[common],
    )
    stash_sub = stash.add_subparsers(dest="subcommand", metavar="{add,list,use}")

    stash_add = stash_sub.add_parser(
        "add",
        help="add a yarn and print its 4-character id",
        description="Add a yarn to the stash and print its 4-character id.",
        parents=[common],
    )
    stash_add.set_defaults(handler=cmd_stash_add)
    stash_add.add_argument("--name", required=True, help='yarn name, e.g. "Meadow DK"')
    stash_add.add_argument("--colorway", required=True, help="colorway, e.g. Fern")
    stash_add.add_argument("--skeins", required=True, help="number of skeins")
    stash_add.add_argument("--yards", required=True, help="yards per skein")

    stash_list = stash_sub.add_parser(
        "list",
        help="show the stash with a total-remaining footer",
        description="Show every yarn with total and remaining yardage.",
        parents=[common],
    )
    stash_list.set_defaults(handler=cmd_stash_list)
    stash_list.add_argument(
        "--json", action="store_true", help="emit JSON instead of a table"
    )

    stash_use = stash_sub.add_parser(
        "use",
        help="deduct yardage from one yarn",
        description="Deduct yardage from the yarn with the given 4-character id.",
        parents=[common],
    )
    stash_use.set_defaults(handler=cmd_stash_use)
    stash_use.add_argument("id", metavar="id", help="yarn id, e.g. a1b2")
    stash_use.add_argument("--yards", required=True, help="yards used")
    stash.set_defaults(handler=_group_help_handler(stash))

    calc = subparsers.add_parser(
        "calc",
        help="turn a gauge into a cast-on and row count",
        description=(
            "Turn a gauge (saved swatch or typed values) plus measurements into a "
            "cast-on stitch count and a row count."
        ),
        epilog=f"formula: {FORMULA_LINE}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[common],
    )
    calc.set_defaults(handler=cmd_calc)
    calc.add_argument(
        "--swatch",
        help="use the saved swatch with this id (wins over --sts/--rows)",
    )
    calc.add_argument("--sts", help="stitches per 10 cm (typed gauge)")
    calc.add_argument("--rows", help="rows per 10 cm (typed gauge)")
    calc.add_argument("--circumference", help="body circumference in cm")
    calc.add_argument(
        "--ease", help="ease in cm added to the circumference (default 0)"
    )
    calc.add_argument("--length", help="body length in cm")
    calc.add_argument("--json", action="store_true", help="emit JSON instead of text")

    return parser


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def configure_output() -> None:
    """Force UTF-8 so box-drawing characters never crash a legacy console."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            continue


def stream_colour_enabled(stream: Any, requested_no_colour: bool = False) -> bool:
    if requested_no_colour or os.environ.get(ENV_NO_COLOR):
        return False
    try:
        return bool(stream.isatty())
    except (AttributeError, ValueError):
        return False


def cli_palette(args: argparse.Namespace) -> Palette:
    """Colour for command output: on for a terminal, off for pipes and --no-color."""
    return Palette(stream_colour_enabled(sys.stdout, getattr(args, "no_color", False)))


def main(argv: Sequence[str] | None = None) -> int:
    configure_output()
    try:
        parser = build_parser()
        args = parser.parse_args(argv)
        handler: Callable[[argparse.Namespace, Palette], int] | None = getattr(
            args, "handler", None
        )
        if handler is None:
            parser.print_help()
            return EXIT_OK
        return handler(args, cli_palette(args))
    except GaugeGroveError as exc:
        error_palette = Palette(stream_colour_enabled(sys.stderr))
        print(error_palette.danger(exc.message), file=sys.stderr)
        return exc.exit_code
    except BrokenPipeError:
        # A closed pipe (`... | head`) is not an error worth a traceback.
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except OSError:
            pass
        return EXIT_OK
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return EXIT_INTERRUPTED
    except Exception as exc:  # noqa: BLE001 - last line of defence: no tracebacks
        if os.environ.get(ENV_DEBUG):
            raise
        print(
            "gaugegrove hit an unexpected error "
            f"({exc.__class__.__name__}); re-run with {ENV_DEBUG}=1 for details.",
            file=sys.stderr,
        )
        return EXIT_FAILURE


if __name__ == "__main__":
    sys.exit(main())
