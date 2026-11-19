# ADR-0006 — PDF Engine via Stirling-PDF adapter (isolated, opt-in)

Date: 2026-09-12 · Status: Accepted (with pending runtime decision)

## Decision
Domain depends only on `PDFService` (`merge/split/compress/ocr/...`).
Stirling-PDF is consumed through `StirlingAdapter` against an **isolated
runtime** (separate process/container or local service URL), disabled by default.

## Investigation (pending before Phase 3)
- License: Stirling-PDF is Apache-2.0 (verify pinned release).
- Distribution: do NOT bundle blindly — prefer sidecar service or documented
  bring-your-own-runtime; record RAM (~512 MB–1 GB Java) vs 16 GB budget.
- Windows integration, updates, process isolation, temp-file/file-overwrite
  safety, network exposure (bind 127.0.0.1 only).

## Consequences
- No Stirling imports in domain. `stirling_enabled=false` default in config.
- Phase 3 benchmarks merge/split/OCR before enabling by default.

## Supersession / removal note (2026-11-19)

Approved change slice ("Los 5 puntos concretos"): `engines/pdf.py`
(`PDFService` / `StirlingAdapter` / `PDFResult`) was deleted and its exports
removed from `engines/__init__.py`. This ADR's accepted decision is **not
rewritten** and remains the historical record. `engines/pdf.py` never carried
an explicit "superseded" declaration: this note records, as part of the
approved change, that the F3 implementation (`PDFEngine` + `NativePDFBackend`
in `pdf/engine.py`, `StirlingPDFBackend` + `StirlingRuntime` in
`pdf/stirling.py`) supersedes the unused F0 stub — a documented decision,
not a silent rewrite. The accepted isolation/opt-in caution (no vendoring,
localhost-only, isolated runtime) still governs the F3 backends.
