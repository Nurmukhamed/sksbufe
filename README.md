# sksbufe — Samsung Kies SBU File Extractor

A dependency-free Python toolkit for inspecting Samsung Kies `.sbu` backups and
carving their contents back out: media, applications, databases and e-books.

The `.sbu` container stores files back-to-back (with a table of contents in the
header) and some backups pad the tail with a repeated filler block. `sksbufe`
parses the header, detects the filler, and recovers whole files by walking their
on-disk signatures.

## Background

This project was created to read `.sbu` backup files produced by **Samsung
Kies** in **September 2012** (for a Samsung Galaxy S III / GT-I9300). Kies 2.x
writes a single `.sbu` file per backup containing applications (as APKs), media
and the phone's content-provider databases (SMS, call log, S Memo, bookmarks).
Modern tools can no longer open these legacy Kies 2 backups, so `sksbufe`
recovers the data directly from the container.

## Features

- **Header / app list** — device info (model, IMEI) and the installed-app table.
- **Probe** — structure report: signatures, entropy and a plain-language verdict.
- **Extract** — sorts content into `Musics/`, `Photos/`, `Videos/` and
  `Data/{apps,databases,docs}/`. Whole APKs are carved first so files *inside*
  them (icons, sounds) are not emitted separately.
- **Photos** — JPEG carving that steps over embedded Exif thumbnails.
- **Books** — EPUB and FB2 (including FB2 inside ZIPs), named from metadata.
- **Export** — SMS, call log and S Memo from carved SQLite databases to CSV/text.
- **Find key** — locate the AES key in the user's own Kies libraries and confirm
  it by trial-decrypting their backup (no key material is bundled).

## Install

Install the `sksbufe` command straight from GitHub with
[uv](https://docs.astral.sh/uv/) — no clone required:

```bash
uv tool install git+https://github.com/Nurmukhamed/sksbufe
```

This puts an `sksbufe` executable on your PATH (in `~/.local/bin`; run
`uv tool update-shell` once if it is not picked up yet):

```bash
sksbufe --help
sksbufe probe backup.sbu
```

Run it once-off without installing, or upgrade / remove it later:

```bash
uvx --from git+https://github.com/Nurmukhamed/sksbufe sksbufe --help
uv tool upgrade sksbufe
uv tool uninstall sksbufe
```

### From source (development)

```bash
git clone https://github.com/Nurmukhamed/sksbufe
cd sksbufe
uv sync
uv run sksbufe --help
```

## Usage

```bash
sksbufe probe      backup.sbu
sksbufe apps       backup.sbu
sksbufe extract    backup.sbu out/
sksbufe photos     backup.sbu out/Photos/
sksbufe books      backup.sbu out/Books/
sksbufe export-db  out/Data/databases/ out/Data/extracted/ --tz 5
```

(From a source checkout without installing, prefix each command with
`uv run`, e.g. `uv run sksbufe probe backup.sbu`.)

Or as a library:

```python
from sksbufe.probe import probe, render_report

print(render_report(probe("backup.sbu")))
```

## Docker

A prebuilt image is published to Docker Hub:

```bash
docker pull docker.io/nartykaly/sksbufe
```

Mount the folder with your `.sbu` files read-only and run any sub-command:

```bash
docker run --rm -v "$PWD:/data:ro" docker.io/nartykaly/sksbufe \
  sksbufe probe /data/backup.sbu
```

Add a writable mount to keep extracted output on the host:

```bash
docker run --rm -v "$PWD:/data:ro" -v "$PWD/out:/out" \
  docker.io/nartykaly/sksbufe \
  sksbufe extract /data/backup.sbu /out
```

Or build the image locally (tags `docker.io/nartykaly/sksbufe:latest`):

```bash
./docker/build.sh
docker compose run --rm app sksbufe probe /data/backup.sbu
```

## Development

```bash
uv run ruff format .
uv run ruff check .
uv run ty check
uv run pytest --cov
```

See `AGENTS.md` for the full contributor guidelines.

## Reference files and checksums

The Samsung Kies desktop installers used to research the format
(`SHA-256`):

| Installer | Version | Size (bytes) | SHA-256 |
|---|---|---|---|
| `KiesSetup.exe` | Kies 2.6.4.17113.1 | 72040608 | `000dbcf840b92e17b85458177aa5f2c3f685c149cc398b1dc25dd8b7a8d4a7d2` |
| `Kies_2.3.2.12074_13_13.exe` | Kies 2.3.2.12074 | 94020040 | `161e28f34fafb97e691695dcb0d37bebb8e1d53482d8d0a9ac7f6cf56d39a691` |

The tool was developed and tested against two Kies 2.x `.sbu` backups of a
GT-I9300 made in September 2012.

## License

GPL-3.0. See `LICENSE`.
