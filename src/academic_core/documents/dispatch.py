"""Office-like files -> Document AST, chosen by file extension."""

from __future__ import annotations

from academic_core.documents import ast as A
from academic_core.documents import (
    docx_adapter,
    ipynb_adapter,
    odf_adapter,
    pptx_adapter,
    rtf_adapter,
    tabular_adapter,
)


def _tsv(data, filename):
    return tabular_adapter.parse_csv(data, filename)


_PARSERS = {
    ".rtf": (rtf_adapter, lambda d, p, f: rtf_adapter.parse_rtf(d, p, f)),
    ".docx": (docx_adapter, lambda d, p, f: docx_adapter.parse_docx(d, p, f)),
    ".pptx": (pptx_adapter, lambda d, p, f: pptx_adapter.parse_pptx(d, p, f)),
    ".odt": (odf_adapter, lambda d, p, f: odf_adapter.parse_odf(d, p, f)),
    ".odp": (odf_adapter, lambda d, p, f: odf_adapter.parse_odf(d, p, f)),
    ".ods": (odf_adapter, lambda d, p, f: odf_adapter.parse_odf(d, p, f)),
    ".ipynb": (ipynb_adapter, lambda d, p, f: ipynb_adapter.parse_ipynb(d, p, f)),
    ".xlsx": (tabular_adapter, lambda d, p, f: tabular_adapter.parse_xlsx(d, f)),
    ".xlsm": (tabular_adapter, lambda d, p, f: tabular_adapter.parse_xlsx(d, f)),
    ".csv": (tabular_adapter, lambda d, p, f: tabular_adapter.parse_csv(d, f)),
    ".tsv": (tabular_adapter, lambda d, p, f: _tsv(d, f)),
}
EXTENSIONS = tuple(_PARSERS)


def handles(filename: str) -> bool:
    return filename.lower().endswith(EXTENSIONS)


def parse(data: bytes, filename: str, put=None) -> tuple[A.Document, list[str], str, str]:
    """``(document, warnings, parser name, parser version)``; KeyError if unsupported."""
    ext = next((e for e in _PARSERS if filename.lower().endswith(e)), None)
    if ext is None:
        raise KeyError(filename)
    module, run = _PARSERS[ext]
    doc, warnings = run(data, put, filename)
    A.validate(doc)
    return doc, warnings, module.PARSER_NAME, module.PARSER_VERSION
