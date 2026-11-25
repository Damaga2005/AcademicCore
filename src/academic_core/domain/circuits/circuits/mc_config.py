# SPDX-License-Identifier: MIT
"""CI-7 ola 26 (§8.9.1): la configuración del Monte Carlo del laboratorio.

La página de simulación corría un Monte Carlo fijo (200 iteraciones, R al
±5 % uniformes, semilla 2026). Aquí se traduce lo que el estudiante elige
(iteraciones, tolerancia, distribución y semilla) a las distribuciones que
entiende el motor (``mna.analysis.UniformDist``/``NormalDist``).

Convenciones declaradas:

* **uniforme** con tolerancia ``t``: ``U[R(1 − t), R(1 + t)]``
  (``σ = R·t/√3``);
* **normal** con tolerancia ``t``: la tolerancia es **3σ**
  (``σ = R·t/3``); los límites duros del motor se ponen en ``R(1 ± 2t)``
  (6σ: una muestra fuera es una iteración fallida, el motor no la recorta);
  por eso la normal exige ``t < 50 %`` (el límite inferior debe ser > 0);
* la semilla es obligatoria (el motor rehúsa un Monte Carlo sin ella): con la
  misma semilla, el mismo resultado.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.errors import limite_superado

DISTRIBUCIONES = ("uniforme", "normal")
from academic_core.domain.circuits.mna.analysis import (
    MAX_MC_ITERATIONS as MAX_ITERACIONES,  # noqa: E402
)


@dataclass(frozen=True)
class ConfigMC:
    iteraciones: int = 200
    tolerancia_pct: Decimal = Decimal(5)
    distribucion: str = "uniforme"
    semilla: int = 2026

    def __post_init__(self):
        if isinstance(self.iteraciones, bool) or not isinstance(self.iteraciones, int) \
                or not 1 <= self.iteraciones <= MAX_ITERACIONES:
            raise limite_superado(EntradaInvalida(f"iteraciones: un entero de 1 a {MAX_ITERACIONES}"))
        try:
            t = Decimal(self.tolerancia_pct)
        except (InvalidOperation, TypeError, ValueError):
            raise EntradaInvalida("tolerancia: un número en %") from None
        if not t.is_finite() or not Decimal(0) < t < Decimal(100):
            raise EntradaInvalida("tolerancia: mayor que 0 y menor que 100 %")
        object.__setattr__(self, "tolerancia_pct", t)
        if self.distribucion not in DISTRIBUCIONES:
            raise EntradaInvalida(f"distribución: {' o '.join(DISTRIBUCIONES)}")
        if self.distribucion == "normal" and t >= 50:
            raise EntradaInvalida("normal: la tolerancia debe ser menor que 50 % "
                                  "(los límites R(1 ± 2t) deben ser positivos)")
        if isinstance(self.semilla, bool) or not isinstance(self.semilla, int) \
                or self.semilla < 0:
            raise EntradaInvalida("semilla: un entero ≥ 0")


def distribuciones(nominales, cfg: ConfigMC) -> tuple:
    """``((ParamAddress, distribución), ...)`` para cada ``(ref, valor nominal)``."""
    from academic_core.domain.circuits.mna.analysis import (
        NormalDist,
        ParamAddress,
        UniformDist,
    )
    t = Decimal(cfg.tolerancia_pct) / 100
    out = []
    for ref, r in nominales:
        r = Decimal(r)
        if not r.is_finite() or r <= 0:
            raise EntradaInvalida(f"{ref}: el valor nominal debe ser positivo")
        if cfg.distribucion == "uniforme":
            d = UniformDist(r * (1 - t), r * (1 + t))
        else:
            d = NormalDist(r, r * t / 3, r * (1 - 2 * t), r * (1 + 2 * t))
        out.append((ParamAddress(ref, "value"), d))
    return tuple(out)


def sigma_relativa(cfg: ConfigMC) -> Decimal:
    """``σ_R/R`` de la distribución elegida (para comparar con la teoría)."""
    t = Decimal(cfg.tolerancia_pct) / 100
    return t / Decimal(3).sqrt() if cfg.distribucion == "uniforme" else t / 3
