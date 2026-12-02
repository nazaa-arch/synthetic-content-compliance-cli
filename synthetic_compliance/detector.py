"""Binary and text metadata inspection for AI-generated content provenance."""

from __future__ import annotations

import json
import re
import struct
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

AI_GENERATOR_SIGNATURES = (
    "stable diffusion",
    "comfyui",
    "midjourney",
    "dall-e",
    "imagen",
    "gemini",
    "flux",
    "c2pa",
    "jumbf",
    "iptc",
    "trainedalgorithmicmedia",
    "ai_generated",
    "synthetic_content",
    "eu_ai_act_art50",
)


@dataclass
class AssetMetadata:
    path: str
    media_type: str  # "image" | "audio" | "video" | "text"
    extension: str
    raw_markers: Dict[str, str] = field(default_factory=dict)
    has_c2pa_marker: bool = False
    has_machine_readable_ai_tag: bool = False
    has_human_disclosure: bool = False
    detected_generators: List[str] = field(default_factory=list)
    parse_error: str = ""


def _scan_keywords(blob_text: str) -> List[str]:
    lowered = blob_text.lower()
    return [sig for sig in AI_GENERATOR_SIGNATURES if sig in lowered]


def inspect_png(path: Path) -> AssetMetadata:
    data = path.read_bytes()
    meta = AssetMetadata(path=str(path), media_type="image", extension=".png")
    if not data.startswith(PNG_SIGNATURE):
        meta.parse_error = "Invalid PNG signature"
        return meta

    offset = 8
    found_sigs: List[str] = []
    while offset + 8 <= len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        chunk_type = data[offset + 4 : offset + 8].decode("ascii", errors="replace")
        chunk_data = data[offset + 8 : offset + 8 + length]
        offset += 12 + length
        if chunk_type in {"tEXt", "iTXt", "zTXt"}:
            if chunk_type == "zTXt" and b"\x00" in chunk_data:
                key, rest = chunk_data.split(b"\x00", 1)
                try:
                    val = zlib.decompress(rest[1:]).decode("utf-8", errors="replace")
                except Exception:
                    val = ""
                meta.raw_markers[key.decode("latin1", errors="replace")] = val
            elif chunk_type == "tEXt" and b"\x00" in chunk_data:
                key, val_b = chunk_data.split(b"\x00", 1)
                meta.raw_markers[key.decode("latin1", errors="replace")] = val_b.decode("utf-8", errors="replace")
            else:
                decoded = chunk_data.decode("utf-8", errors="replace")
                meta.raw_markers[chunk_type] = decoded
        elif chunk_type == "caBX":
            meta.has_c2pa_marker = True
            meta.raw_markers["caBX"] = "C2PA JUMBF box present"

    combined = " ".join(f"{k}={v}" for k, v in meta.raw_markers.items())
    found_sigs.extend(_scan_keywords(combined))
    if "c2pa" in found_sigs or "jumbf" in found_sigs:
        meta.has_c2pa_marker = True
    meta.detected_generators = sorted(set(found_sigs))
    meta.has_machine_readable_ai_tag = bool(
        meta.has_c2pa_marker
        or "ai_generated" in meta.raw_markers
        or "eu_ai_act_art50" in meta.raw_markers
        or "DigitalSourceType" in combined
        or "trainedalgorithmicmedia" in combined.lower()
    )
    meta.has_human_disclosure = bool(
        re.search(r"(ai[- ]generated|synthetic|dibuat dengan ai)", combined, re.IGNORECASE)
    )
    return meta


def inspect_jpeg(path: Path) -> AssetMetadata:
    data = path.read_bytes()
    meta = AssetMetadata(path=str(path), media_type="image", extension=path.suffix.lower())
    if not data.startswith(b"\xff\xd8"):
        meta.parse_error = "Invalid JPEG SOI header"
        return meta
    text = data.decode("latin1", errors="ignore")
    found = _scan_keywords(text)
    if "c2pa" in found or "jumbf" in found:
        meta.has_c2pa_marker = True
    meta.detected_generators = sorted(set(found))
    meta.has_machine_readable_ai_tag = bool(meta.has_c2pa_marker or "trainedalgorithmicmedia" in found or "ai_generated" in found)
    meta.has_human_disclosure = bool(re.search(r"(ai[- ]generated|synthetic)", text, re.IGNORECASE))
    if found:
        meta.raw_markers["app_segments"] = ", ".join(meta.detected_generators)
    return meta


def inspect_audio_or_video(path: Path, media_type: str) -> AssetMetadata:
    data = path.read_bytes()
    meta = AssetMetadata(path=str(path), media_type=media_type, extension=path.suffix.lower())
    text = data.decode("latin1", errors="ignore")
    found = _scan_keywords(text)
    if "c2pa" in found or "jumbf" in found:
        meta.has_c2pa_marker = True
    meta.detected_generators = sorted(set(found))
    meta.has_machine_readable_ai_tag = bool(meta.has_c2pa_marker or "ai_generated" in found or "eu_ai_act_art50" in found)
    meta.has_human_disclosure = bool(re.search(r"(ai[- ]generated|synthetic|deepfake disclosure)", text, re.IGNORECASE))
    if found:
        meta.raw_markers["container_tags"] = ", ".join(meta.detected_generators)
    return meta


def inspect_text_asset(path: Path) -> AssetMetadata:
    text = path.read_text(encoding="utf-8", errors="replace")
    meta = AssetMetadata(path=str(path), media_type="text", extension=path.suffix.lower())
    if path.suffix.lower() == ".json":
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                provenance = obj.get("provenance") or obj.get("ai_metadata") or obj
                if isinstance(provenance, dict) and (
                    provenance.get("ai_generated") is True or provenance.get("eu_ai_act_art50")
                ):
                    meta.has_machine_readable_ai_tag = True
                    meta.raw_markers["json_provenance"] = json.dumps(provenance)[:200]
        except json.JSONDecodeError:
            meta.parse_error = "Malformed JSON"
    else:
        if re.search(r"^ai_generated:\s*true\b", text, re.IGNORECASE | re.MULTILINE):
            meta.has_machine_readable_ai_tag = True
            meta.raw_markers["frontmatter"] = "ai_generated: true"
    meta.has_human_disclosure = bool(
        re.search(r"(generated by ai|ai[- ]generated|dibuat oleh ai|synthetic content)", text, re.IGNORECASE)
    )
    meta.detected_generators = _scan_keywords(text)
    return meta


def inspect_file(path: Path) -> AssetMetadata:
    ext = path.suffix.lower()
    if ext == ".png":
        return inspect_png(path)
    if ext in {".jpg", ".jpeg", ".webp"}:
        return inspect_jpeg(path)
    if ext in {".wav", ".mp3", ".ogg", ".flac"}:
        return inspect_audio_or_video(path, "audio")
    if ext in {".mp4", ".mov", ".webm", ".mkv"}:
        return inspect_audio_or_video(path, "video")
    return inspect_text_asset(path)
