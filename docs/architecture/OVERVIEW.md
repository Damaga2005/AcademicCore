# Architecture Overview (Phase 0)

> **QML interface (2026-12-23, branch `ui/qml-base`).** The UI layer now has two halves: the Qt Widgets window that `python -m academic_core` opens, and the QML shell (`ui/qml_nav.py`, `ui/qml/`), not yet the default. The path is domain → `application/` → Python bridge (`ui/qml_*.py`) → QML, with no calculation in QML. See [`COMO_SE_TRABAJA_QML.md`](../ux/COMO_SE_TRABAJA_QML.md).

Modular monolith, Windows-native (PySide6/Qt), Python throughout.

```
┌─────────────────────────────────────────────────────────┐
│ Native UI (Qt): windows, tabs, dockables, workers       │  ADR-0001
├─────────────────────────────────────────────────────────┤
│ Application Layer (use-cases, orchestration)            │  Phase 1+
├─────────────────────────────────────────────────────────┤
│ Domain Layer (academic model, identities, status)       │  done v0
├──────────┬──────────┬──────────┬──────────┬─────────────┤
│ Academic │ Engineer │ Simul.   │ Document │ AI Engine   │  interfaces done
│ Engines  │ ing Core │ Engine   │ +PDF Eng │ (Ollama)    │
├──────────┴──────────┴──────────┴──────────┴─────────────┤
│ Data Layer: SQLite + CAS filesystem + FTS5/TF-IDF index │  ADR-0003
├─────────────────────────────────────────────────────────┤
│ Integrations: LocalFS | OneDrive | GitHub | Stirling |  │  adapters, opt-in
│ Ollama | ngspice | LaTeX (all as external processes)    │
└─────────────────────────────────────────────────────────┘
```

Data flow (read path): UI → Application → Retrieval (FTS5/TF-IDF/RRF) →
EvidencePack → Context → AIRouter/Ollama → Answer + citations.
Write path: Source → ResourceEngine pipeline → Document AST + CAS →
SQLite entities + incremental index (background thread, never whole KB in RAM).
