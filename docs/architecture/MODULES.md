# Modules & Boundaries

| Module | Path | Depends on | Must NOT import |
|---|---|---|---|
| domain | `domain/` | stdlib | PySide6, app, engines |
| domain/circuits/symbolic | `domain/circuits/symbolic/` | stdlib | Qt, I/O, the labs below |
| domain/circuits/mathlab | `domain/circuits/mathlab/` | symbolic, stdlib | Qt, I/O, dsp, rf, comms, satcom, mna, ac, digital, lab |
| config | `config/` | stdlib | PySide6, app |
| storage | `storage/` | stdlib (sqlite3) | PySide6, app |
| documents/ast | `documents/ast.py` | stdlib only | everything (Qt, SQLite, bs4, parsers) |
| documents/parsers | `documents/*parser*, conversor_*` | ast, bs4/lxml | Qt, Tk, markdownify |
| documents/renderers | `documents/render_*` | ast | Qt, raw HTML injection |
| application/documents | `application/documents.py` | blobs, records, db | Qt |
| pdf/engine | `pdf/engine.py` | documents.ast, pypdf | Qt, Stirling, AGPL libs |
| pdf/stirling | `pdf/stirling.py` | engine (interface) | Domain, non-localhost |
| domain/authoring | `domain/authoring.py` | documents.ast (value objects) | Qt, I/O, versions |
| documents/validate+templates+search | `documents/*.py` | ast | Qt, network |
| application/authoring | `application/authoring.py` | blobs, records, indexer, stores | Qt |
| ui/authoring | `ui/authoring.py` | application facade, domain | infrastructure, sqlite3 |
| ui/qml bridges | `ui/qml_*.py` | application, PySide6 | (Aerospace bridges still call the domain directly, AE-11) |
| ui/qml screens | `ui/qml/*.qml` | bridges registered in `ui/qml_nav.py` | calculations, literal colours |

Note: domain→documents.ast is a value-object dependency (stdlib-only nodes),
not a layer inversion; parsers/backends stay outside domain.
| engines/document | `engines/document_ast.py` | domain | PySide6, app |
| engines/ai | `engines/ai.py` | stdlib urllib | whole KB, app |
| engines/providers | `engines/providers.py` | pathlib | tokens in code |
| ui/app | `app.py` | config, PySide6 | engines internals beyond interfaces |

Split points (future, no rewrite needed): SPICE/LaTeX/Stirling/Ollama already
external processes; index builder → background QThread → optional service.

## Removed modules (2026-11-19)

The F0 interface stubs `engines/resource.py` (`ResourceEngine`, `IngestResult`,
`ResourceAdapter`, `SUPPORTED_KINDS`) and `engines/pdf.py` (`PDFService`,
`StirlingAdapter`, `PDFResult`) were removed in an approved cleanup slice
("Los 5 puntos concretos"). They are superseded by the F2 ports path
(`domain/ports.py`, `application/ingest.py`) and by the F3
`PDFEngine`/`StirlingPDFBackend` implementation (`pdf/engine.py`,
`pdf/stirling.py`), respectively. Their names are no longer exported from
`engines/__init__.py`; `AIRouter` and the remaining engines are unchanged.
