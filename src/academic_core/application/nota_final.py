# SPDX-License-Identifier: MIT
"""Calculadora de nota final de CCE y de Análisis de Circuitos (CI-AC-46).

Extra de producto (no del motor de circuitos): vive en ``application`` y no usa Qt.
Las fórmulas son las de las guías docentes recogidas en ``docs/labs/CIRCUITS_LAB.md``
(§5.3 y §5.4):

* **CCE**: ``NF = max(0,1·LAB + 0,1·PROB + 0,3·EXPAR + 0,5·EXFIN, 0,1·LAB + 0,1·PROB + 0,8·EXFIN)``
* **AC**:  ``NF = max{EF, 0,6·EF + 0,2·EP1 + 0,2·EP2, 0,8·EF + 0,2·EP1, 0,8·EF + 0,2·EP2}``

Aritmética racional exacta (``Fraction``); no hay ``float``. El **redondeo** de la nota
oficial no consta en la guía transcrita: se devuelve el valor exacto y, aparte, su
redondeo a dos decimales (mitad hacia arriba), declarado como convención de la
aplicación. La nota necesaria en el final se contrasta con un barrido exhaustivo en
pasos de 0,001.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from academic_core.errors import ValidationError

APROBADO = Fraction(5)
MAXIMO = Fraction(10)


def _nota(valor, que: str) -> Fraction:
    """Una nota en [0, 10]; texto con coma o punto, ``int`` o ``Fraction``."""
    if isinstance(valor, bool) or isinstance(valor, float):
        raise ValidationError(
            f"{que} llegó como {type(valor).__name__}: escríbela como texto («6,5»), int o Fraction")
    try:
        f = valor if isinstance(valor, Fraction) else Fraction(str(valor).strip().replace(",", "."))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValidationError(f"{que}: «{valor}» no es una nota") from exc
    if not (0 <= f <= MAXIMO):
        raise ValidationError(f"{que}: {f} fuera de 0–10")
    return f


def redondea(f: Fraction) -> Decimal:
    """Dos decimales, mitad hacia arriba (convención de la aplicación)."""
    return (Decimal(f.numerator) / Decimal(f.denominator)).quantize(Decimal("0.01"), ROUND_HALF_UP)


@dataclass(frozen=True)
class NotaFinal:
    asignatura: str
    nota: Fraction
    redondeada: Decimal
    candidatas: tuple          # ((descripción, valor), ...)
    ganadora: str
    aprueba: bool


@dataclass(frozen=True)
class NotaNecesaria:
    asignatura: str
    objetivo: Fraction
    minima: Fraction | None    # menor nota del final que consigue el objetivo; None si no se alcanza
    alcanzable: bool
    ya_conseguida: bool        # con un 0 en el final ya se llega
    formula: str               # la expresión que da el mínimo
    mensaje: str
    verificada: bool           # coincide con el barrido exhaustivo en pasos de 0,001


def _candidatas_cce(lab, prob, expar):
    base = Fraction(1, 10) * lab + Fraction(1, 10) * prob
    return (("0,1·LAB + 0,1·PROB + 0,3·EXPAR + 0,5·EXFIN", base + Fraction(3, 10) * expar, Fraction(1, 2)),
            ("0,1·LAB + 0,1·PROB + 0,8·EXFIN", base, Fraction(4, 5)))


def _candidatas_ac(ep1, ep2):
    return (("EF", Fraction(0), Fraction(1)),
            ("0,6·EF + 0,2·EP1 + 0,2·EP2", Fraction(1, 5) * (ep1 + ep2), Fraction(3, 5)),
            ("0,8·EF + 0,2·EP1", Fraction(1, 5) * ep1, Fraction(4, 5)),
            ("0,8·EF + 0,2·EP2", Fraction(1, 5) * ep2, Fraction(4, 5)))


def _evalua(candidatas, examen: Fraction) -> NotaFinal:
    valores = tuple((d, a + c * examen) for d, a, c in candidatas)
    mejor = max(valores, key=lambda x: x[1])
    return mejor, valores


def nota_final_cce(lab, prob, expar, exfin) -> NotaFinal:
    """``NF`` de CCE a partir de laboratorio, problemas, examen parcial y final."""
    L, P, EP, EF = (_nota(v, n) for v, n in ((lab, "LAB"), (prob, "PROB"), (expar, "EXPAR"), (exfin, "EXFIN")))
    mejor, valores = _evalua(_candidatas_cce(L, P, EP), EF)
    return NotaFinal("CCE", mejor[1], redondea(mejor[1]), valores, mejor[0], mejor[1] >= APROBADO)


def nota_final_ac(ef, ep1, ep2) -> NotaFinal:
    """``NF`` de Análisis de Circuitos a partir del final y los dos parciales."""
    F, E1, E2 = (_nota(v, n) for v, n in ((ef, "EF"), (ep1, "EP1"), (ep2, "EP2")))
    mejor, valores = _evalua(_candidatas_ac(E1, E2), F)
    return NotaFinal("AC", mejor[1], redondea(mejor[1]), valores, mejor[0], mejor[1] >= APROBADO)


def _necesaria(asignatura: str, candidatas, objetivo: Fraction, evalua_nota) -> NotaNecesaria:
    """Menor nota del final con ``NF ≥ objetivo``: la menor entre las candidatas (cada una afín)."""
    mejor_x, mejor_d = None, ""
    for desc, a, c in candidatas:
        x = max(Fraction(0), (objetivo - a) / c)
        if x <= MAXIMO and (mejor_x is None or x < mejor_x):
            mejor_x, mejor_d = x, desc
    # barrido exhaustivo independiente: la menor nota (paso 0,001) con NF ≥ objetivo
    barrido = next((Fraction(k, 1000) for k in range(0, 10001)
                    if evalua_nota(Fraction(k, 1000)) >= objetivo), None)
    if mejor_x is None:
        return NotaNecesaria(asignatura, objetivo, None, False, False, "",
                             f"no se llega a {redondea(objetivo)} ni con un 10 en el final",
                             barrido is None)
    verificada = barrido is not None and barrido - Fraction(1, 1000) < mejor_x <= barrido
    ya = mejor_x == 0
    msg = ("con un 0 en el final ya llegas" if ya else
           f"necesitas al menos {redondea(mejor_x)} en el final (por «{mejor_d}»)")
    return NotaNecesaria(asignatura, objetivo, mejor_x, True, ya, mejor_d, msg, verificada)


def nota_necesaria_cce(lab, prob, expar, objetivo="5") -> NotaNecesaria:
    """Nota mínima del examen final de CCE para llegar a ``objetivo``."""
    L, P, EP = _nota(lab, "LAB"), _nota(prob, "PROB"), _nota(expar, "EXPAR")
    obj = _nota(objetivo, "objetivo")
    cand = _candidatas_cce(L, P, EP)
    return _necesaria("CCE", cand, obj, lambda x: _evalua(cand, x)[0][1])


def nota_necesaria_ac(ep1, ep2, objetivo="5") -> NotaNecesaria:
    """Nota mínima del final de AC para llegar a ``objetivo``."""
    E1, E2 = _nota(ep1, "EP1"), _nota(ep2, "EP2")
    obj = _nota(objetivo, "objetivo")
    cand = _candidatas_ac(E1, E2)
    return _necesaria("AC", cand, obj, lambda x: _evalua(cand, x)[0][1])


__all__ = ["NotaFinal", "NotaNecesaria", "nota_final_cce", "nota_final_ac", "nota_necesaria_cce",
           "nota_necesaria_ac", "redondea"]
