# Installing GaugeGrove

GaugeGrove is one Python file that uses only the standard library. You can run it
straight from the checkout with no installation at all; `install.sh` additionally
puts the `gaugegrove` command on your PATH.

## Prerequisites (installed by you, never by `install.sh`)

- Python 3.9 or newer - check with `python3 --version`
- `pip` for that interpreter - check with `python3 -m pip --version`
- bash (Linux/macOS). On Windows use `python3 gaugegrove.py ...` directly.

`install.sh` never uses `sudo`, never installs a system package and never starts a
background service. It only uses pip against the project's own manifest.

## Step 1 - install the command

```bash
bash install.sh
```

What it does, in order: upgrades `pip`/`setuptools`/`wheel`, installs
`requirements.txt` (pytest, the only declared dependency), installs this project in
editable mode so the `gaugegrove` console command exists, runs an import
self-check, and creates a throwaway store to prove the CLI is healthy. It then
**exits** - it never starts a server or waits for input. Re-running it is safe.

Without installing anything, everything below also works as:

```bash
python3 gaugegrove.py <group> <command> ...
```

## Step 2 - load the sample data (optional, recommended for a first look)

```bash
bash demo.sh
```

This is the seed step: it writes four realistic swatches and four yarns into
`demo-data/gaugegrove-demo.json` and then exercises the whole tool, including the
error paths. It is non-interactive, needs no network, and starts from a clean demo
file each run. Your own store (`~/.gaugegrove.json`) is not touched unless you set
`GAUGEGROVE_DATA` yourself.

## Step 3 - run it

```bash
gaugegrove --help
gaugegrove gauge list
gaugegrove stash list
gaugegrove calc --sts 22 --rows 30 --circumference 96 --ease 4 --length 40
```

There is no server, no port and no daemon: each command reads the JSON store,
does its work, writes atomically and exits.

## Step 4 - verify

```bash
python3 -m pytest
```

## Where data is kept

- Default: `~/.gaugegrove.json`
- Override: `export GAUGEGROVE_DATA=/path/to/gaugegrove.json`

The file is created automatically on first use. Nothing else is written outside
those paths (apart from `demo-data/` when you run `demo.sh`).

## Uninstalling

```bash
python3 -m pip uninstall gaugegrove
rm ~/.gaugegrove.json   # only if you want to discard your swatches and stash
```

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `gaugegrove: command not found` | the console script is not on PATH; run `python3 gaugegrove.py ...` instead, or re-run `bash install.sh` |
| `The data file ... is not valid JSON` | hand-edited or corrupted store; fix the JSON or move the file aside - GaugeGrove never overwrites it silently |
| `No swatch with id ...` | run `gaugegrove gauge list` and copy an id from the first column |
| an unexpected internal error | re-run with `GAUGEGROVE_DEBUG=1` to see the traceback |
