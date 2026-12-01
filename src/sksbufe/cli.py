"""Command-line interface for the Samsung Kies SBU File Extractor."""

from __future__ import annotations

import argparse

from sksbufe import __version__
from sksbufe.books import extract_books
from sksbufe.dbexport import export_databases
from sksbufe.extract import extract
from sksbufe.header import parse_header
from sksbufe.photos import carve_photos
from sksbufe.probe import probe, render_report


def _cmd_probe(args: argparse.Namespace) -> int:
    """Print a structural report for the backup."""
    print(render_report(probe(args.sbu)))
    return 0


def _cmd_apps(args: argparse.Namespace) -> int:
    """List the applications recorded in the backup header."""
    from pathlib import Path

    header = parse_header(Path(args.sbu).read_bytes()[: 256 * 1024])
    print(f"{header.model} ({header.os_name}), IMEI {header.imei}")
    print(f"Apps: {len(header.apps)}")
    for i, app in enumerate(sorted(header.apps, key=lambda a: a.label.lower()), 1):
        print(f"{i:3}  {app.label}  [{app.package}]  {app.size / 1e6:.1f} MB")
    return 0


def _cmd_extract(args: argparse.Namespace) -> int:
    """Extract media, apps, databases and documents."""
    result = extract(args.sbu, args.outdir)
    for kind, count in result.counts.items():
        print(f"{kind:8} {count}")
    return 0


def _cmd_photos(args: argparse.Namespace) -> int:
    """Carve JPEG photographs."""
    counts = carve_photos(args.sbu, args.outdir)
    print(dict(counts))
    return 0


def _cmd_books(args: argparse.Namespace) -> int:
    """Extract EPUB and FB2 books."""
    counts = extract_books(args.sbu, args.outdir)
    print(dict(counts))
    return 0


def _cmd_export_db(args: argparse.Namespace) -> int:
    """Export SMS, call-log and S Memo content from carved databases."""
    counts = export_databases(args.db_dir, args.outdir, args.tz)
    print(dict(counts))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with all sub-commands."""
    parser = argparse.ArgumentParser(prog="sksbufe", description="Samsung Kies SBU File Extractor")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("probe", help="analyse backup structure")
    p.add_argument("sbu")
    p.set_defaults(func=_cmd_probe)

    p = sub.add_parser("apps", help="list applications")
    p.add_argument("sbu")
    p.set_defaults(func=_cmd_apps)

    p = sub.add_parser("extract", help="extract media/apps/databases")
    p.add_argument("sbu")
    p.add_argument("outdir")
    p.set_defaults(func=_cmd_extract)

    p = sub.add_parser("photos", help="carve JPEG photos")
    p.add_argument("sbu")
    p.add_argument("outdir")
    p.set_defaults(func=_cmd_photos)

    p = sub.add_parser("books", help="extract EPUB/FB2 books")
    p.add_argument("sbu")
    p.add_argument("outdir")
    p.set_defaults(func=_cmd_books)

    p = sub.add_parser("export-db", help="export SMS/calls/S Memo to CSV")
    p.add_argument("db_dir")
    p.add_argument("outdir")
    p.add_argument("--tz", type=int, default=0, help="timezone offset in hours")
    p.set_defaults(func=_cmd_export_db)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point: parse arguments and dispatch to the chosen sub-command."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))
