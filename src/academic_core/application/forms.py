# SPDX-License-Identifier: MIT
"""Lo que el alumno escribe en un formulario → valores del dominio, con mensajes en español."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from academic_core.errors import AcademicManagementError


class FormError(AcademicManagementError):
    """El mensaje se enseña tal cual junto al formulario."""

    code = "AC-ACD-004"


def text(value: str, name: str) -> str:
    clean = " ".join((value or "").split())
    if not clean:
        raise FormError(f"Falta {name}")
    return clean


def number(value: str, name: str, low: int, high: int, optional: bool = False) -> Decimal | None:
    """Con coma o punto."""
    raw = (value or "").strip().replace(",", ".")
    if not raw and optional:
        return None
    try:
        got = Decimal(raw)
    except InvalidOperation:
        got = None
    if got is None or not got.is_finite() or not low <= got <= high:
        raise FormError(f"{name[:1].upper()}{name[1:]}: escribe un número entre {low} y {high}")
    return got


def day(value: str, today: date) -> date:
    """``18/12/2026``, ``18/12`` (este año, o el próximo si ya pasó hace más de medio) o ISO."""
    raw = (value or "").strip()
    try:
        if iso := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", raw):
            return date(*map(int, iso.groups()))
        if own := re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{4}|\d{2}))?", raw):
            d, m, y = own.groups()
            if y:
                return date(int(y) + (2000 if len(y) == 2 else 0), int(m), int(d))
            got = date(today.year, int(m), int(d))
            return got if (today - got).days < 183 else date(today.year + 1, int(m), int(d))
    except ValueError:
        pass
    raise FormError("Fecha: escríbela como 18/12/2026")


def hour(value: str, name: str) -> str:
    """``""`` o ``HH:MM``."""
    raw = (value or "").strip().replace(".", ":")
    if not raw:
        return ""
    got = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?", raw)
    if not got or int(got[1]) > 23 or int(got[2] or 0) > 59:
        raise FormError(f"{name}: escríbela como 15:00")
    return f"{int(got[1]):02d}:{int(got[2] or 0):02d}"


def link(value: str, optional: bool = False) -> str:
    raw = (value or "").strip()
    if not raw and optional:
        return ""
    if not re.fullmatch(r"https?://[^\s/]+\S*", raw, re.IGNORECASE):
        raise FormError("Enlace: tiene que empezar por https:// o http://")
    return raw
