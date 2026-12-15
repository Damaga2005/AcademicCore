# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``procesos.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procesos_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Aproximacion.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


# ---------------------------------------------------------------------------
# aproximación normal
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Aproximacion:
    exacta: float
    exacta_txt: str
    aproximada: float
    sin_correccion: float
    z: tuple[float, ...]
    condicion: str

    def texto(self) -> str:
        return (f"exacta {self.exacta:.6g}" + (f" (= {self.exacta_txt})" if self.exacta_txt else "")
                + f"; normal con corrección de continuidad {self.aproximada:.6g} "
                f"(error {abs(self.aproximada - self.exacta):.2g}); sin corrección "
                f"{self.sin_correccion:.6g}")
