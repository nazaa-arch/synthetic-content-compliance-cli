"""CLI entrypoint for Synthetic Content & Metadata Compliance CLI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional

from .auditor import audit_path, stamp_png_metadata


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="synthetic-compliance",
        description="Audit synthetic media/text metadata against EU AI Act Article 50(2).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    scan_p = sub.add_parser("scan", help="Scan a file or directory for EU AI Act Art. 50(2) metadata.")
    scan_p.add_argument("target", help="File or directory path")
    scan_p.add_argument("--format", choices=["text", "json"], default="text")
    scan_p.add_argument("--strict", action="store_true", help="Exit 1 if any asset fails compliance")

    stamp_p = sub.add_parser("stamp", help="Stamp a PNG with machine-readable Art. 50(2) provenance tags.")
    stamp_p.add_argument("png_file", help="Path to PNG file")
    stamp_p.add_argument("--generator", default="ai-pipeline", help="Generator identifier")

    sub.add_parser("policy", help="Print EU AI Act Article 50(2) checklist summary.")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "policy":
        print("EU AI Act Article 50(2) Checklist (Effective 2 Dec 2026):")
        print("1. Machine-readable provenance marking (C2PA / IPTC DigitalSourceType / tEXt tags).")
        print("2. Detectable synthetic audio, image, video, and text markers.")
        print("3. Clear human-visible disclosure for deepfakes and public-interest AI text.")
        return 0

    if args.command == "stamp":
        stamp_png_metadata(Path(args.png_file), generator=args.generator)
        print(f"Stamped Art. 50(2) provenance metadata into {args.png_file}")
        return 0

    report = audit_path(Path(args.target))
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"{report.regulation} | Compliant: {report.compliant}")
        print(f"Total: {report.total_assets} | PASS: {report.passed} | WARN: {report.warned} | FAIL: {report.failed}")
        for r in report.results:
            print(f"  [{r.status}] {r.path} ({r.media_type}) - {'; '.join(r.checks)}")
    if args.strict and not report.compliant:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
