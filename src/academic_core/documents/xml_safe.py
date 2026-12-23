"""XML parsing for zipped office formats: no DTD, no entities, bounded size."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from academic_core.documents import limits as L
from academic_core.errors import AdapterError, ValidationError


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse(data: bytes, *, kind: str) -> ET.Element:
    upper = data[:4096].upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in data.upper():
        raise AdapterError(f"SECURITY: {kind} XML with ENTITY/DOCTYPE rejected", code="AC-ADP-236")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValidationError(f"MALFORMED_{kind.upper()}: bad XML ({exc})", code="AC-VAL-236") from None
    if sum(1 for _ in root.iter()) > L.MAX_XML_NODES:
        raise AdapterError(f"TRACE_LIMIT: {kind} has too many XML nodes", code="AC-ADP-238")
    return root
