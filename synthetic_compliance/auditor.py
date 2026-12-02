"""EU AI Act Article 50(2) compliance evaluator and PNG/JSON metadata stamper."""

from __future__ import annotations

import struct
import zlib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterable, List

from .detector import PNG_SIGNATURE, AssetMetadata, inspect_file

SUPPORTED_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".wav",
    ".mp3",
    ".mp4",
    ".mov",
    ".md",
    ".txt",
    ".json",
    ".html",
}


@dataclass
class AssetAuditResult:
    path: str
    media_type: str
    status: str  # "PASS" | "WARN" | "FAIL"
    article_ref: str
    checks: List[str] = field(default_factory=list)
    remediation: str = ""
    detected_generators: List[str] = field(default_factory=list)


@dataclass
class ComplianceReport:
    regulation: str
    effective_date: str
    total_assets: int
    passed: int
    warned: int
    failed: int
    compliant: bool
    results: List[AssetAuditResult] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def evaluate_asset(meta: AssetMetadata) -> AssetAuditResult:
    """Evaluate a single asset against EU AI Act Article 50(2) transparency duties."""
    if meta.parse_error:
        return AssetAuditResult(
            path=meta.path,
            media_type=meta.media_type,
            status="FAIL",
            article_ref="EU AI Act Art. 50(2)",
            checks=[f"Parse error: {meta.parse_error}"],
            remediation="Provide a valid, uncorrupted media or metadata file.",
        )

    checks: List[str] = []
    if meta.media_type in {"image", "audio", "video"}:
        if meta.has_machine_readable_ai_tag:
            checks.append("Machine-readable provenance/marking present (Art. 50(2))")
            status = "PASS"
            remediation = ""
        elif meta.detected_generators or meta.has_human_disclosure:
            checks.append("Generator/AI signal found, but missing standardized machine-readable Art. 50(2) / C2PA tag")
            status = "FAIL"
            remediation = "Embed C2PA manifest or machine-readable 'ai_generated=true' / 'eu_ai_act_art50' metadata."
        else:
            checks.append("No synthetic provenance or Art. 50(2) machine-readable marking found")
            status = "FAIL"
            remediation = "Stamp asset with machine-readable provenance metadata before distribution."
    else:
        if meta.has_machine_readable_ai_tag and meta.has_human_disclosure:
            checks.append("Both machine-readable provenance and human-visible disclosure present")
            status = "PASS"
            remediation = ""
        elif meta.has_machine_readable_ai_tag or meta.has_human_disclosure:
            checks.append("Partial transparency: add both machine-readable header and visible disclosure")
            status = "WARN"
            remediation = "Add YAML/JSON 'ai_generated: true' metadata alongside clear reader disclosure."
        else:
            checks.append("No AI provenance or disclosure found")
            status = "FAIL"
            remediation = "Add provenance metadata and disclosure label if text is AI-generated public-interest content."

    return AssetAuditResult(
        path=meta.path,
        media_type=meta.media_type,
        status=status,
        article_ref="EU AI Act Art. 50(2) & 50(4)",
        checks=checks,
        remediation=remediation,
        detected_generators=meta.detected_generators,
    )


def _iter_assets(target: Path) -> Iterable[Path]:
    if target.is_file():
        yield target
        return
    for item in sorted(target.rglob("*")):
        if item.is_file() and item.suffix.lower() in SUPPORTED_EXTENSIONS:
            yield item


def audit_path(target: Path) -> ComplianceReport:
    results = [evaluate_asset(inspect_file(path)) for path in _iter_assets(target)]
    passed = sum(1 for r in results if r.status == "PASS")
    warned = sum(1 for r in results if r.status == "WARN")
    failed = sum(1 for r in results if r.status == "FAIL")
    return ComplianceReport(
        regulation="EU AI Act Article 50(2) Synthetic Content Transparency",
        effective_date="2026-12-02",
        total_assets=len(results),
        passed=passed,
        warned=warned,
        failed=failed,
        compliant=(failed == 0 and len(results) > 0),
        results=results,
    )


def _png_chunk(chunk_type: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + chunk_type + payload + struct.pack(">I", crc)


def stamp_png_metadata(png_path: Path, generator: str = "synthetic-compliance-cli") -> None:
    """Inject machine-readable EU AI Act Art. 50(2) tEXt chunks into a PNG before IEND."""
    data = png_path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"{png_path} is not a valid PNG file")

    iend_idx = data.rfind(b"IEND")
    if iend_idx < 4:
        raise ValueError(f"{png_path} is missing IEND chunk")
    insert_pos = iend_idx - 4

    chunks = (
        _png_chunk(b"tEXt", b"ai_generated\x00true")
        + _png_chunk(b"tEXt", b"eu_ai_act_art50\x00DigitalSourceType:trainedAlgorithmicMedia")
        + _png_chunk(b"tEXt", f"generator\x00{generator}".encode("utf-8"))
    )
    png_path.write_bytes(data[:insert_pos] + chunks + data[insert_pos:])
