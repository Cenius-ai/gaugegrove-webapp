# Using GaugeGrove

Three groups: `gauge` (swatch tension), `stash` (yarn yardage) and `calc`
(pattern size from a gauge). Every command prints results to stdout, errors as a
single sentence to stderr, and exits non-zero on failure.

Ids are 4 lowercase hex characters, printed when you create a record and shown as
the first column of every list. Ids are the only handle `gauge delete`,
`stash use` and `calc --swatch` accept, because names and colorways repeat.

## 1. Record a swatch, then reuse its gauge

```console
$ gaugegrove gauge add --name "Meadow swatch" --sts 22 --rows 30 --needle 4.0
Added swatch c3d4: Meadow swatch - 22 sts / 30 rows per 10 cm, needle 4.0 mm
Saved to /home/ada/.gaugegrove.json

$ gaugegrove gauge add --name "Fern rib swatch" --sts 26 --rows 34 --needle 3.25
Added swatch a1b2: Fern rib swatch - 26 sts / 34 rows per 10 cm, needle 3.25 mm
Saved to /home/ada/.gaugegrove.json

$ gaugegrove gauge list
id    name             sts/10cm  rows/10cm  needle
────  ───────────────  ────────  ─────────  ────────
c3d4  Meadow swatch          22         30  4.0 mm
a1b2  Fern rib swatch        26         34  3.25 mm
2 swatches recorded
```

The footer counts what you have. Needle size is optional; without it the column
shows `-`.

An empty store invites the first record instead of erroring:

```console
$ gaugegrove gauge list
No swatches yet - add one with: gaugegrove gauge add --name "Meadow swatch" --sts 22 --rows 30 --needle 4.0
```

## 2. Delete one swatch

```console
$ gaugegrove gauge delete c3d4
Deleted swatch c3d4: Meadow swatch - 22 sts / 30 rows per 10 cm, needle 4.0 mm
```

The confirmation names the swatch so a mistyped id cannot silently remove the
wrong one. An unknown id lists what is valid and changes nothing:

```console
$ gaugegrove gauge delete zz99
No swatch with id zz99. Valid swatch ids: a1b2.
```

## 3. Keep a yarn stash ledger

`--yards` is yards *per skein*; the total is computed and stored at add time.

```console
$ gaugegrove stash add --name "Meadow DK" --colorway "Fern" --skeins 3 --yards 200
Added yarn e87a: Meadow DK (Fern) - 3 skeins x 200 yd = 600 yd total
Saved to /home/ada/.gaugegrove.json

$ gaugegrove stash list
id    name           colorway  total yd  remaining yd
────  ─────────────  ────────  ────────  ────────────
e87a  Meadow DK      Fern           600           600
Total remaining: 600 yd
```

Knitting from a yarn deducts yardage and reprints the balance:

```console
$ gaugegrove stash use e87a --yards 150
Used 150 yd from e87a: Meadow DK (Fern). Remaining: 450 yd.

$ gaugegrove stash list
id    name           colorway  total yd  remaining yd
────  ─────────────  ────────  ────────  ────────────
e87a  Meadow DK      Fern           600           450
Total remaining: 450 yd
```

Usage is bounded on both ends:

```console
$ gaugegrove stash use e87a --yards -50
Yards must be greater than zero (got -50).

$ gaugegrove stash use e87a --yards 9999
Cannot use 9999 yd from e87a: only 450 yd remain.

$ gaugegrove stash use zz99 --yards 50
No yarn with id zz99. Valid yarn ids: e87a.
```

None of those three change the store.

## 4. Calculate a cast-on count

From a gauge typed by hand:

```console
$ gaugegrove calc --sts 22 --rows 30 --circumference 96 --ease 4 --length 40
gauge  : 22 sts / 30 rows per 10 cm (typed with --sts/--rows)
body   : 96 cm circumference + 4 cm ease = 100 cm finished, 40 cm long
Cast on 220 stitches
Knit 120 rows
stitches = (circumference + ease) / 10 x stitch gauge; rows = length / 10 x row gauge
```

From a saved swatch - no need to remember the numbers:

```console
$ gaugegrove calc --swatch c3d4 --circumference 96 --ease 4 --length 40
gauge  : 22 sts / 30 rows per 10 cm (swatch c3d4 'Meadow swatch')
body   : 96 cm circumference + 4 cm ease = 100 cm finished, 40 cm long
Cast on 220 stitches
Knit 120 rows
stitches = (circumference + ease) / 10 x stitch gauge; rows = length / 10 x row gauge
```

`--ease` is optional (default `0`) and may be negative for negative ease. The
formula line is always the last line printed, so it is easy to check the number.

Errors name the value and print no counts:

```console
$ gaugegrove calc --sts 22 --rows 30 --circumference 0 --ease 4 --length 40
Circumference must be greater than zero (got 0).

$ gaugegrove calc --sts 22 --rows 30 --circumference 96 --ease 4 --length 0
Length must be greater than zero (got 0).

$ gaugegrove calc --swatch zz99 --circumference 96 --ease 4 --length 40
No swatch with id zz99. Valid swatch ids: c3d4.

$ gaugegrove calc --circumference 96 --ease 4 --length 40
Give a saved swatch with --swatch <id>, or type a gauge with --sts and --rows, plus --circumference, --ease and --length
```

## 5. Script it

`gauge list`, `stash list` and `calc` take `--json` for stable, parseable output:

```console
$ gaugegrove stash list --json
{
  "count": 1,
  "total_remaining": 450,
  "yarns": [
    {
      "id": "e87a",
      "name": "Meadow DK",
      "colorway": "Fern",
      "created_at": "2024-05-01T10:05:00+00:00",
      "skeins": 3,
      "yards_per_skein": 200,
      "yards_total": 600,
      "yards_used": 150,
      "yards_remaining": 450
    }
  ]
}
```

```console
$ gaugegrove calc --sts 22 --rows 30 --circumference 96 --ease 4 --length 40 --json
{
  "stitches": 220,
  "rows": 120,
  "finished_cm": 100.0,
  "formula": "stitches = (circumference + ease) / 10 x stitch gauge; rows = length / 10 x row gauge",
  "gauge": {
    "sts_per_10cm": 22.0,
    "rows_per_10cm": 30.0,
    "source": "typed with --sts/--rows",
    "swatch_id": null
  }
}
```

Pipe a table into `grep` and it stays aligned; colour turns itself off when the
output is not a terminal (`NO_COLOR=1` also works, as does `--no-color`).

## 6. Validation rules

| Input | Rule |
| --- | --- |
| `--name`, `--colorway` | required, must not be blank |
| `--sts`, `--rows` | a number greater than zero, at most 200 per 10 cm |
| `--needle` | optional, a number greater than zero, at most 25 mm |
| `--skeins` | a whole number greater than zero, at most 10000 |
| `--yards` (stash add) | a whole number greater than zero, at most 100000 |
| `--yards` (stash use) | a whole number greater than zero, no more than what remains |
| `--circumference`, `--length` | a number greater than zero, at most 500 cm |
| `--ease` | a number between -500 and 500 cm; circumference + ease must stay above zero |

Anything else prints one sentence, exits non-zero and saves nothing.
