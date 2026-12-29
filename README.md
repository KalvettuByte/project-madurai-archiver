<div align="center">

# Project Madurai Archiver

**Bit-for-bit untouched archival of Project Madurai's Tamil literary e-texts (PDF + UTF-8 HTML)**

[![Works](https://img.shields.io/badge/Works-1%2C061-1e3a8a?style=flat-square)](#archive-summary)
[![Files](https://img.shields.io/badge/Files-2%2C581%20(945.4%20MB)-0f766e?style=flat-square)](#archive-summary)
[![Format](https://img.shields.io/badge/Format-PDF%20%2B%20UTF--8%20HTML-334155?style=flat-square)](#archive-summary)
[![Integrity](https://img.shields.io/badge/Files-Untouched%20Originals-15803d?style=flat-square)](#preservation-standard)

</div>

---

## Archive Summary

Mirrors the full live catalog from [**projectmadurai.org/pmworks.html**](https://www.projectmadurai.org/pmworks.html) (`pm0001` – `pm1090`), neatly separating searchable PDFs and UTF-8 HTML files with zero modifications to original file bytes.

| Folder | Files | Size | Description |
| :--- | :---: | :---: | :--- |
| **`raw/pdf/`** | **`1,250`** | `513.0 MB` | Native searchable Unicode Tamil PDFs |
| **`raw/html/`** | **`1,331`** | `432.4 MB` | Clean UTF-8 HTML e-texts |
| **Total** | **`2,581`** | **`945.4 MB`** | Across **`1,061` works** |

- **Typo recovery:** Rescued **`47 / 60`** broken catalog links (`pm0792pdf` → `pm0792.pdf`, `pm0798,pdf` → `pm0798.pdf`, `pmuni073.html` → `pmuni0738.html`, `pm090.pdf` → `pm0990.pdf`, `_01`/`_02` mismatches, etc.) via `recover_and_split.py`.
- **Genuinely missing (`404` on source):** `11` links tracked in [`missing_urls.json`](missing_urls.json) (`pm0208`, `pm0463` empty link, `pm0841`, `pm0854`, `pm0868`, `pm0882`, `pm1027`, `pm1028`, `pm1030`, `pm1070`).

## Preservation Standard

Project Madurai PDFs are compact, native searchable vector Tamil text PDFs — **no compression, no linearization, and zero modifications** are applied to original bytes. All rich bibliographic metadata (`title`, `creator`, `subject` genres, `contributor: Project Madurai`, `publisher: Project Madurai`, `source`, `external-identifier: urn:project-madurai:pmXXXX`, `language: tam`) is preserved in [`catalog_index.json`](catalog_index.json) and attached at the Internet Archive item level.

## Files in This Repository

| File | Purpose |
| :--- | :--- |
| `download_pm.py` | Parses `pmworks.html` into `catalog_index.json` and downloads all PDF + UTF-8 HTML files with live progress/ETA and resume state. |
| `recover_and_split.py` | Recovers typo'd `404` URLs on Project Madurai and splits files cleanly into `raw/pdf/` and `raw/html/`. |
| `retry_missing_13.py` | Gentle single-worker (`2s` cooldown) retry helper for remaining missing URLs. |
| `catalog_index.json` | Structured metadata index for all `1,061` grouped works (titles, authors, genres, PDF/HTML links). |
| `download_state.json` | Atomic download & typo-recovery status ledger. |
| `missing_urls.json` | List of remaining `404` links on `projectmadurai.org`. |

## Quickstart

```bash
python download_pm.py
python recover_and_split.py
python retry_missing_13.py
```

## Notes

- Raw downloaded payloads (`raw/`, `945.4 MB`) are excluded from Git via `.gitignore` and intended for archival hosting on the Internet Archive.
- Independent cultural preservation utility by **KalvettuByte**; full credit to the volunteers and editors of **Project Madurai** (`https://www.projectmadurai.org`).
