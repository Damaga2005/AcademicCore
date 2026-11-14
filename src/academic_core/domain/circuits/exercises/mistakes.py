# SPDX-License-Identifier: MIT
"""Catálogo de errores típicos (§15.4.5), como datos con la causa explicada.

Un error típico se detecta **por patrón**: el valor del alumno coincide (con
la tolerancia del objetivo) con el que sale de cometer ese error. Hay dos
clases:

- **Genéricos** (este catálogo): una transformación cerrada del valor de
  referencia (``×2``, ``×2π``, ``−x``…), aplicable a los tipos de magnitud que
  se declaran. La transformación es un nombre de una lista cerrada, no código.
- **Del ejercicio** (``errores_tipicos`` en B.2): una fórmula alternativa en
  el lenguaje cerrado de `equations` o un valor literal (ver `ejercicio`).

Que un valor coincida con un error típico **no da puntos**: solo explica.
Un error cuyo valor cae dentro de la tolerancia del valor correcto no se
puede distinguir y no se informa (lo decide `corrector`).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.math.trig import decimal_pi, make_context

VERSION = "ci13-mistakes/1"


@dataclass(frozen=True)
class ErrorTipico:
    id: str
    transformacion: str      # nombre de `_TRANSFORMACIONES`
    tipos: tuple             # tipos de magnitud a los que se aplica
    mensaje: str             # «tu resultado coincide con el que sale si…»


_TODOS = ("dc", "modelo", "grafica", "quiebro", "incertidumbre", "serie-e")
_NO_DB = _TODOS  # dB y fase tienen los suyos

CATALOGO = (
    ErrorTipico("signo", "neg", _TODOS + ("db",),
                "tu resultado coincide con el correcto cambiado de signo: "
                "revisa el sentido de la referencia o la polaridad"),
    ErrorTipico("factor-2", "por2", _NO_DB,
                "tu resultado es el doble del correcto: ¿te sobra un factor 2?"),
    ErrorTipico("mitad", "entre2", _NO_DB,
                "tu resultado es la mitad del correcto: ¿has olvidado un factor 2?"),
    ErrorTipico("factor-2pi", "por2pi", _NO_DB,
                "tu resultado es 2π veces el correcto: ¿has confundido ω (rad/s) con f (Hz)?"),
    ErrorTipico("sin-2pi", "entre2pi", _NO_DB,
                "tu resultado es el correcto dividido por 2π: ¿has confundido f (Hz) con ω (rad/s)?"),
    ErrorTipico("pico-eficaz", "porraiz2", _NO_DB,
                "tu resultado es √2 veces el correcto: ¿has usado el valor de pico en vez del eficaz?"),
    ErrorTipico("eficaz-pico", "entreraiz2", _NO_DB,
                "tu resultado es el correcto dividido por √2: ¿has usado el eficaz en vez del de pico?"),
    ErrorTipico("unidad-mil", "por1000", _NO_DB,
                "tu resultado es 1000 veces el correcto: ¿has dado mA, mV o kΩ sin cambiar la unidad?"),
    ErrorTipico("unidad-milesima", "entre1000", _NO_DB,
                "tu resultado es la milésima parte del correcto: revisa el prefijo (m, k)"),
    ErrorTipico("db-10-por-20", "entre2", ("db",),
                "tu resultado es la mitad del correcto: ¿has usado 10·log en vez de 20·log "
                "para una razón de tensiones?"),
    ErrorTipico("db-20-por-10", "por2", ("db",),
                "tu resultado es el doble del correcto: ¿has usado 20·log en vez de 10·log "
                "para una razón de potencias?"),
    ErrorTipico("fase-signo", "neg", ("fase",),
                "tu fase tiene el signo cambiado: ¿adelanto por retraso, o e^(−jωt)?"),
    ErrorTipico("fase-radianes", "grados_a_radianes", ("fase",),
                "tu fase coincide con la correcta en radianes: se pedía en grados"),
)


def _raiz2() -> Decimal:
    return make_context().sqrt(Decimal(2))


def _dos_pi() -> Decimal:
    return 2 * decimal_pi()


_TRANSFORMACIONES = {
    "neg": lambda x: -x,
    "por2": lambda x: x * 2,
    "entre2": lambda x: x / 2,
    "por2pi": lambda x: x * _dos_pi(),
    "entre2pi": lambda x: x / _dos_pi(),
    "porraiz2": lambda x: x * _raiz2(),
    "entreraiz2": lambda x: x / _raiz2(),
    "por1000": lambda x: x * 1000,
    "entre1000": lambda x: x / 1000,
    "grados_a_radianes": lambda x: x * decimal_pi() / 180,
}


def aplica(error: ErrorTipico, referencia: Decimal) -> Decimal:
    """Valor que daría ``error`` a partir de la referencia (en la base del
    objetivo: SI, dB o grados)."""
    return _TRANSFORMACIONES[error.transformacion](referencia)


def para(tipo: str) -> tuple:
    return tuple(e for e in CATALOGO if tipo in e.tipos)


def comprueba_catalogo() -> None:
    """Invariantes del catálogo (los usa la prueba): ids únicos y toda
    transformación existe."""
    ids = [e.id for e in CATALOGO]
    if len(ids) != len(set(ids)):
        raise AssertionError("ids repetidos en el catálogo")
    for e in CATALOGO:
        if e.transformacion not in _TRANSFORMACIONES:
            raise AssertionError(f"{e.id}: transformación desconocida")
