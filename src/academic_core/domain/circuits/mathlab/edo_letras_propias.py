"""Las constantes de integración y las letras del enunciado, sin confundirse.

El motor llama C y K a las constantes que salen al integrar. En y′ = C·y o y′ = r·y·(1 − y/K) esas letras ya son del enunciado:
por dentro van con otra y, al contestar, se le devuelve la suya; la constante de integración sale con una que esté libre.
"""

from __future__ import annotations

import dataclasses
import re

from academic_core.domain.circuits.mathlab import mvexpr_parser

_PROPIAS = ("C", "K")
_LIBRES = "QJGHMPBD"
_NUEVAS = "CKAB"


def _letra(c: str) -> str:
    return rf"(?<![A-Za-zÀ-ÿΑ-ω_\\]){c}(?![A-Za-zÀ-ÿΑ-ω0-9_₀-₉])"


def _cambia(valor: object, tabla: dict[str, str]):
    """Todas las letras a la vez, dentro de textos, listas y diccionarios."""
    if isinstance(valor, str):
        return re.sub(_letra(f"([{''.join(tabla)}])"), lambda m: tabla[m[1]], valor) if tabla else valor
    if isinstance(valor, (list, tuple)):
        return type(valor)(_cambia(v, tabla) for v in valor)
    if isinstance(valor, dict):
        return {k: _cambia(v, tabla) for k, v in valor.items()}
    return valor


def _suelta(valor: object):
    """«Q/(RC)» → «Q/(R*C)»: un grupo corto con C o K que no es una función es un producto."""
    if isinstance(valor, str):
        return re.sub(r"(?<![A-Za-zÀ-ÿΑ-ω_\\])[A-Za-z]{2,3}(?![A-Za-zÀ-ÿΑ-ω0-9_₀-₉(])",
                      lambda m: "*".join(m[0]) if set(m[0]) & set(_PROPIAS) and m[0].lower() not in mvexpr_parser._SPELLING_TO_NAME else m[0], valor)
    if isinstance(valor, (list, tuple)):
        return type(valor)(_suelta(v) for v in valor)
    if isinstance(valor, dict):
        return {k: _suelta(v) for k, v in valor.items()}
    return valor


_DATOS = ("ecuacion", "iniciales", "condiciones", "inicial", "t0", "y0")


def aparta(e: dict) -> tuple[dict, dict[str, str]]:
    """(entrada sin C ni K del enunciado, cómo se deshace el cambio)."""
    e = {**e, **{k: _suelta(e[k]) for k in _DATOS if k in e}}
    todo = " ".join(str(e.get(k, "")) for k in (*_DATOS, "funcion", "var"))
    suyas = [c for c in _PROPIAS if re.search(_letra(c), " ".join(str(e.get(k, "")) for k in _DATOS))]
    libres = [c for c in _LIBRES if c not in todo]
    if not suyas or len(libres) < len(suyas) or str(e.get("var", "t")) in _PROPIAS:
        return e, {}
    tabla = dict(zip(suyas, libres, strict=False))
    vuelta = {b: a for a, b in tabla.items()}
    quedan = [c for c in _NUEVAS if c not in todo]
    for c in _PROPIAS:                                      # la constante de integración, con una letra que no esté en el enunciado
        if c in suyas and quedan:
            vuelta[c] = quedan[0]
        elif c not in suyas:
            vuelta[c] = c
    return {**e, **{k: _cambia(e[k], tabla) for k in (*_DATOS, "funcion") if k in e}}, vuelta


def devuelve(r, vuelta: dict[str, str]):
    """El resultado, con las letras del enunciado."""
    if not vuelta:
        return r
    for i, s in enumerate(r.traza.steps):
        r.traza.steps[i] = dataclasses.replace(s, **{c: _cambia(getattr(s, c), vuelta) for c in ("label", "before", "after", "piece", "why", "latex")})
    return dataclasses.replace(r, exacto=_cambia(r.exacto, vuelta), avisos=tuple(_cambia(a, vuelta) for a in r.avisos))


__all__ = ["aparta", "devuelve"]
