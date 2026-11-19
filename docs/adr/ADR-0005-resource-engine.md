# ADR-0005 — Resource Engine pipeline

Date: 2026-09-12 · Status: Accepted

## Decision
Pipeline: `SOURCE → INGEST → EXTRACT → NORMALIZE → STRUCTURE → IDENTIFY →
LINK → INDEX → ACADEMIC RESOURCE`, with per-format `ResourceAdapter`s.
Scope v1: pdf, html, md, latex, docx, pptx, image, csv, json, zip, dataset.

## Rationale
Unifies Conversor batch ingestion (`process_all_course_temas`), Gestion
document upload validation, and Sistemes KB build under one ID/provenance
regime. Adapters isolate fragile code (scrapers, DOCX/PPTX parsers).

## Consequences
- `engines/resource.py` defines interfaces; adapters land Phase 2.
- Every resource gets stable ID + CAS hash + provenance at INGEST.

## Supersession / removal note (2026-11-19)

Approved change slice ("Los 5 puntos concretos"): `engines/resource.py` was
deleted and its names removed from `engines/__init__.py`. This ADR's
accepted decision is **not rewritten** — the Decision / Rationale /
Consequences above are preserved verbatim as the historical record. The
pipeline concept it records is realized by the F2 ports path
(`domain/ports.py`, `resources/adapters.py`, `application/ingest.py`), which
supersedes the unused F0 interface stub. `AIRouter` and the remaining
engines are unaffected.
