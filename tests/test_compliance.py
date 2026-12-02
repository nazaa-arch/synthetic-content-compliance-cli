import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from synthetic_compliance.auditor import audit_path, stamp_png_metadata
from synthetic_compliance.cli import main as cli_main


def _make_minimal_png(path: Path) -> None:
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    ihdr = struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr_data) & 0xFFFFFFFF)
    raw = zlib.compress(b"\x00\xff\x00\x00")
    idat = struct.pack(">I", len(raw)) + b"IDAT" + raw + struct.pack(">I", zlib.crc32(b"IDAT" + raw) & 0xFFFFFFFF)
    iend = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND") & 0xFFFFFFFF)
    path.write_bytes(sig + ihdr + idat + iend)


class SyntheticComplianceTests(unittest.TestCase):
    def test_unstamped_png_fails_and_stamped_png_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            png_file = Path(tmpdir) / "output.png"
            _make_minimal_png(png_file)

            before = audit_path(png_file)
            self.assertFalse(before.compliant)
            self.assertEqual(before.failed, 1)

            stamp_png_metadata(png_file, generator="flux-1-dev")
            after = audit_path(png_file)
            self.assertTrue(after.compliant)
            self.assertEqual(after.passed, 1)
            self.assertIn("flux", after.results[0].detected_generators)

    def test_text_frontmatter_and_disclosure_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            md_file = Path(tmpdir) / "article.md"
            md_file.write_text("---\nai_generated: true\n---\nDisclosure: This brief is AI-generated.\n", encoding="utf-8")
            report = audit_path(md_file)
            self.assertTrue(report.compliant)
            self.assertEqual(report.passed, 1)

    def test_wav_with_c2pa_marker_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            wav_file = Path(tmpdir) / "voice.wav"
            wav_file.write_bytes(b"RIFF\x24\x00\x00\x00WAVEc2pa:trainedAlgorithmicMedia")
            report = audit_path(wav_file)
            self.assertTrue(report.compliant)
            self.assertEqual(report.results[0].media_type, "audio")

    def test_cli_strict_fails_on_non_compliant_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            png_file = Path(tmpdir) / "raw.png"
            _make_minimal_png(png_file)
            rc = cli_main(["scan", tmpdir, "--strict"])
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
