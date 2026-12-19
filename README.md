# Synthetic Content & Metadata Compliance CLI

[![CI](https://github.com/nazaa-arch/synthetic-content-compliance-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/nazaa-arch/synthetic-content-compliance-cli/actions/workflows/ci.yml) ![Update](https://img.shields.io/badge/label-update%20%7C%202026--12--19-2ea44f) ![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

Zero-dependency Python CLI untuk mengaudit metadata dan penandaan konten sintetis keluaran AI (gambar, audio, video, teks) terhadap ketentuan transparansi **EU AI Act Article 50(2)** (berlaku 2 Desember 2026).

## Tujuan

Memastikan setiap aset media atau teks hasil AI memiliki metadata provenance yang dapat dibaca mesin (*machine-readable marking* seperti C2PA, IPTC `DigitalSourceType:trainedAlgorithmicMedia`, PNG `tEXt`/`caBX`, atau frontmatter terstruktur) sebelum dipublikasikan.

## Fitur Utama

- **Multi-format Inspection**: Mendukung PNG (`tEXt`/`iTXt`/`zTXt`/`caBX`), JPEG/WebP, WAV/MP3, MP4/MOV, serta Markdown/JSON/HTML.
- **EU AI Act Article 50(2) Auditor**: Menghasilkan laporan status `PASS` / `WARN` / `FAIL` dengan rekomendasi perbaikan.
- **PNG Provenance Stamper**: Menyematkan chunk `tEXt` standar (`ai_generated`, `eu_ai_act_art50`, `generator`) dengan CRC32 valid sebelum `IEND`.
- **CI/CD Gate**: Flag `--strict` mengembalikan exit code `1` jika ada aset yang belum patuh.

## Instalasi

```bash
git clone https://github.com/nazaa-arch/synthetic-content-compliance-cli.git
cd synthetic-content-compliance-cli
python --version  # Python 3.10+ (tanpa dependensi eksternal)
```

## Contoh Penggunaan

```bash
# 1. Pindai direktori aset keluaran AI
python -m synthetic_compliance.cli scan ./assets --format json --strict

# 2. Sematkan metadata Article 50(2) ke gambar PNG
python -m synthetic_compliance.cli stamp ./assets/hero.png --generator flux-1-dev

# 3. Lihat ringkasan kebijakan EU AI Act Article 50(2)
python -m synthetic_compliance.cli policy
```

## Pengujian

```bash
python -m unittest discover -s tests -v
```

## Lisensi

[MIT](LICENSE)
