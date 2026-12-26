# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``graficas.py``.

Procedencia: escisión por tema de ``graficas.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``graficas_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB T-23, características exactas de gráficas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Caracteristicas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import mvexpr as mx

PI = 3.141592653589793

#: how many periods the amplitude estimate looks over, and how many samples per
#: period. Both are declared because the answer is an ESTIMATE and the reader has
#: to know how rough it is (§5.5).
PERIODOS_MUESTREADOS = 4
MUESTRAS_POR_PERIODO = 64


# ---------------------------------------------------------------------------
# the answer
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Caracteristicas:
    """Everything about the shape that this engine can establish exactly."""

    expresion: mx.Expr
    periodo: Fraction | None
    amplitud: float | None
    frecuencia: float | None
    fase: mx.Expr | None
    ceros: tuple[D.Punto, ...]
    dominio: D.Conjunto
    asintotas: tuple[str, ...]
    discontinuidades: tuple[D.Punto, ...]
    es_sinusoidal: bool
    #: ``(punto, valor)`` for the holes: where the expression does not exist but
    #: its value has a limit. A separate field from the discontinuities because
    #: «it jumps» and «it has a removable hole» are different facts, and only one
    #: of them is drawn as a break in the curve.
    huecos: tuple[tuple[D.Punto, float], ...] = ()
    hipotesis: tuple[str, ...] = ()
    #: False when a numeric scan found zeros that ``ceros`` does not list, or when
    #: the exact zeros could not be computed at all. An empty ``ceros`` used to
    #: mean both «there are none» and «I do not know», and the student could not
    #: tell which (found 2026-10-05: 27 of 112 random curves had unlisted zeros).
    ceros_completos: bool = True
    #: those unlisted zeros, approximately, inside ``intervalo_de_ceros``
    ceros_aproximados: tuple[float, ...] = ()
    intervalo_de_ceros: tuple[float, float] | None = None
    #: si ``periodo`` va en unidades de π: el de sen(x) sí, el de sen(πx) no
    en_pi: bool = True

    def _largo(self, periodo: Fraction) -> str:
        if not self.en_pi:
            return str(periodo)
        return "pi" if periodo == 1 else f"{periodo}·pi"

    def _y_se_repiten(self) -> str:
        if self.periodo is not None:
            return f"   (y se repiten cada {self._largo(self.periodo)})"
        cada = self.dominio.ademas[1].periodo if self.dominio.ademas else self.dominio.periodo
        if cada is None:
            return ""
        return f"   (y más, cada {self._largo(cada)}" + (", donde la función exista)" if self.dominio.ademas else ")")

    def texto(self) -> str:
        lineas = [f"y = {mx.pretty(self.expresion)}"]
        if self.periodo is not None:
            veces = float(self.periodo) * (math.pi if self.en_pi else 1.0)
            lineas.append(f"  periodo: {self._largo(self.periodo)}"
                          f"   frecuencia: {1 / veces:.6g}")
        if self.amplitud is not None:
            exacto = "exacta" if self.es_sinusoidal else "estimada"
            lineas.append(f"  amplitud: {self.amplitud:.6g} ({exacto})")
        elif self.periodo is not None:
            acotada = not any(a.startswith("x =") for a in self.asintotas)
            lineas.append("  amplitud: no declarada — " + ("la función no existe en todo el periodo" if acotada else "el recorrido no está acotado"))
        if self.fase is not None:
            lineas.append(f"  fase: {mx.text(self.fase)}")
        repite = self._y_se_repiten() if self.periodo is not None else ""
        if self.ceros:
            lineas.append("  ceros: " + ", ".join(p.texto() for p in self.ceros)
                          + repite)
        if not self.ceros_completos:
            a, b = self.intervalo_de_ceros or (0.0, 0.0)
            if self.ceros_aproximados:
                lineas.append(
                    "  ceros sin forma exacta (aproximados, en "
                    f"[{a:.6g}, {b:.6g})): "
                    + ", ".join(f"{v:.6g}" for v in self.ceros_aproximados))
            else:
                lineas.append("  ceros: no se han podido calcular exactamente")
        if self.discontinuidades:
            lineas.append("  discontinuidades: "
                          + ", ".join(p.texto() for p in self.discontinuidades)
                          + self._y_se_repiten())
        for punto, valor in self.huecos:
            lineas.append(f"  hueco removible en {punto.texto()}: "
                          f"el límite es {valor:.6g}")
        for asintota in self.asintotas:
            vertical = asintota.startswith("x =")
            lineas.append(f"  asintota {asintota}" + (self._y_se_repiten() if vertical and not self.dominio.ademas else ""))
        return "\n".join(lineas)
