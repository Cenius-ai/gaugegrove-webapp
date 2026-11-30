# GaugeGrove — complete Full-stack app command-line tool example app

Clone it. Run it. Own it. **GaugeGrove** is a complete, Apache-2.0-licensed command-line tool in Full-stack app — full source, demo data included. GaugeGrove is a single-file, standard-library-only Python command-line tool for hand knitters: it records swatch tension (stitches and rows per 10 cm), keeps a yarn stash ledger with remaining yardage, and calculates…. Self-host GaugeGrove on your own infrastructure, or open it on [cenius.ai](https://cenius.ai/marketplace/p/gaugegrove?ref=gh&utm_campaign=gaugegrove-webapp) to request changes and get a GaugeGrove fresh build.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/gaugegrove?ref=gh&utm_campaign=gaugegrove-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/gaugegrove?ref=gh&utm_campaign=gaugegrove-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![GaugeGrove demo — command-line tool built with Full-stack app](.github/media/hero.gif)

📽 **[Watch the walkthrough](https://cenius.ai/marketplace/p/gaugegrove?ref=gh&utm_campaign=gaugegrove-webapp)** — plays on cenius.ai · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="GaugeGrove command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="GaugeGrove command-line tool screenshot 2"/>

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Architecture

Full-stack app project, delivered as a complete runnable codebase (15 files). Top-level layout: `tests/`. `install.sh` provisions dependencies and seeds demo data so the app starts with something real to explore. Full setup details: [`INSTALL.md`](INSTALL.md).

## Features

- Swatch tension recorder
- Yarn stash yardage ledger
- Pattern size calculator from gauge

## Usage guide

Three groups: `gauge` (swatch tension), `stash` (yarn yardage) and `calc`
(pattern size from a gauge). Every command prints results to stdout, errors as a
single sentence to stderr, and exits non-zero on failure.

Ids are 4 lowercase hex characters, printed when you create a record and shown as
the first column of every list. Ids are the only handle `gauge delete`,
`stash use` and `calc --swatch` accept, because names and colorways repeat.

### 1. Record a swatch, then reuse its gauge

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

### 2. Delete one swatch

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### Can I deploy GaugeGrove on my own infrastructure?

Everything you need ships in this repo: clone it, run `./install.sh` to install dependencies and seed demo data, then follow [`INSTALL.md`](INSTALL.md) to start it. No external services required.

### Can I remove the GaugeGrove name and use my own?

Yes. You can edit the source directly under the MIT license, or [remix it on cenius.ai](https://cenius.ai/marketplace/p/gaugegrove?ref=gh&utm_campaign=gaugegrove-webapp) — the platform route grants full rebrand and relicense rights over your derivative.

### Can I build a business on GaugeGrove?

Confirmed free for commercial use — MIT terms let you incorporate, resell, or ship it in any product. [LICENSE](LICENSE).

### What is GaugeGrove built with?

Full-stack app. The full source in this repository is exactly what the app runs. Highlights include pattern size calculator from gauge.

### Can non-developers customise GaugeGrove?

Yes — [load it on cenius.ai](https://cenius.ai/marketplace/p/gaugegrove?ref=gh&utm_campaign=gaugegrove-webapp), describe the change in plain English, and you get back a fresh build with your modification applied.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/gaugegrove?ref=gh&utm_campaign=gaugegrove-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix GaugeGrove on the marketplace](https://cenius.ai/marketplace/p/gaugegrove?ref=gh&utm_campaign=gaugegrove-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
