# SPDX-License-Identifier: MIT
"""Fiabilidad de sistemas, en el bloque escindido de ``cristalografia_fiabilidad.py`` (§17).

Spec: MATH_LAB §17, cristalografía e ingeniería de fiabilidad (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``cristalografia_fiabilidad.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: ResultadoFiabilidad, fiabilidad_sistema.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.cristalografia_fiabilidad_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class ResultadoFiabilidad:
    topologia: str
    tiempo: float
    fiabilidad_r: float
    infiabilidad_f: float
    mtbf_sistema: float | None
    fiabilidades_componentes: dict[str, float]
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        mtbf_str = f"{self.mtbf_sistema:.2f} h" if self.mtbf_sistema is not None else "N/A"
        return (
            f"Análisis de Fiabilidad de Sistemas (Topología: {self.topologia.upper()}):\n"
            f"  Tiempo de Operación t = {self.tiempo:.2f} h\n"
            f"  Fiabilidad del Sistema R(t) = {self.fiabilidad_r:.6f} ({self.fiabilidad_r * 100:.2f}%)\n"
            f"  Infiabilidad / Prob. Fallo F(t) = {self.infiabilidad_f:.6f} ({self.infiabilidad_f * 100:.2f}%)\n"
            f"  MTBF del Sistema = {mtbf_str}"
        )


def fiabilidad_sistema(topologia: str, componentes: list[dict[str, Any]],
                       tiempo: float, k_min: int | None = None,
                       trace: Trace | None = None) -> ResultadoFiabilidad:
    """Calcula la fiabilidad analítica del sistema para topologías serie, paralelo, k-de-n y standby."""
    trace = trace if trace is not None else Trace()
    if not componentes:
        raise _error("BAD_INPUT", "la lista de componentes del sistema no puede estar vacía")
    if tiempo < 0:
        raise _error("BAD_INPUT", f"el tiempo t no puede ser negativo: {tiempo}")

    top = topologia.lower()
    trace.metodo("fiabilidad.sistema", f"cálculo de fiabilidad en topología {top}",
                 why="agregación probabilística de probabilidades de supervivencia R_i(t)")
    rs: dict[str, float] = {}
    lambdas: dict[str, float] = {}

    for idx, c in enumerate(componentes):
        cid = str(c.get("id", f"C{idx + 1}"))
        if "lambda" in c or "tasa_fallo" in c:
            lam = float(c.get("lambda", c.get("tasa_fallo", 0.0)))
            if lam < 0:
                raise _error("BAD_INPUT", f"tasa de fallo negativa en {cid}: {lam}")
            lambdas[cid] = lam
            r_val = math.exp(-lam * tiempo)
        elif "r" in c or "fiabilidad" in c:
            r_val = float(c.get("r", c.get("fiabilidad", 1.0)))
            if not 0.0 <= r_val <= 1.0:
                raise _error("BAD_INPUT", f"fiabilidad fuera de [0, 1] en {cid}: {r_val}")
        else:
            r_val = 1.0
        rs[cid] = r_val

    n = len(rs)
    r_list = list(rs.values())

    mtbf_sys: float | None = None

    if top in ("serie", "series"):
        # R = prod(R_i)
        r_sys = 1.0
        for r_v in r_list:
            r_sys *= r_v
        if len(lambdas) == n:
            lam_total = sum(lambdas.values())
            mtbf_sys = 1.0 / lam_total if lam_total > 0 else float("inf")
        trace.regla("fiabilidad.serie", f"R_serie(t) = ∏ R_i(t) = {r_sys:.6f}")

    elif top in ("paralelo", "parallel", "redundante"):
        # R = 1 - prod(1 - R_i)
        f_prod = 1.0
        for r_v in r_list:
            f_prod *= (1.0 - r_v)
        r_sys = 1.0 - f_prod
        if len(lambdas) == n and all(abs(l - lambdas[list(lambdas.keys())[0]]) < 1e-9 for l in lambdas.values()):
            lam = list(lambdas.values())[0]
            # MTBF paralelo idéntico = (1/λ) * sum_{i=1}^n 1/i
            mtbf_sys = (1.0 / lam) * sum(1.0 / i for i in range(1, n + 1))
        trace.regla("fiabilidad.paralelo", f"R_paralelo(t) = 1 - ∏(1 - R_i(t)) = {r_sys:.6f}")

    elif top in ("k_de_n", "k_out_of_n"):
        k = k_min if k_min is not None else (n // 2 + 1)
        if not (1 <= k <= n):
            raise _error("BAD_INPUT", f"k debe cumplir 1 <= k <= n ({n}), recibido k={k}")
        # Asumiendo componentes con fiabilidad media representativa
        r_comun = sum(r_list) / n
        r_sys = 0.0
        for j in range(k, n + 1):
            comb = math.comb(n, j)
            term = comb * (r_comun ** j) * ((1.0 - r_comun) ** (n - j))
            r_sys += term
        trace.regla("fiabilidad.k_de_n", f"R_{k}/{n}(t) = ∑_{{j={k}}}^{n} C(n,j) R^j (1-R)^{{n-j}} = {r_sys:.6f}")

    elif top in ("standby", "standby_pasivo"):
        # Standby pasivo idéntico con conmutación perfecta
        if len(lambdas) != n:
            raise _error("BAD_INPUT", "el modo standby requiere tasas de fallo lambda en todos los componentes")
        lam = list(lambdas.values())[0]
        # R(t) = exp(-λt) * sum_{j=0}^{n-1} (λt)^j / j!
        suma_poisson = sum(((lam * tiempo) ** j) / math.factorial(j) for j in range(n))
        r_sys = math.exp(-lam * tiempo) * suma_poisson
        mtbf_sys = n / lam
        trace.regla("fiabilidad.standby", f"R_standby(t) = e^(-λt) ∑ (λt)^j / j! = {r_sys:.6f}")

    else:
        raise _error("BAD_INPUT", f"topología no soportada '{topologia}'")

    f_sys = 1.0 - r_sys

    # Verificación por segundo camino:
    # 1. 0 <= R_sys <= 1
    # 2. Dualidad: si serie -> R_sys <= min(R_i); si paralelo -> R_sys >= max(R_i)
    verificado = 0.0 <= r_sys <= 1.0 + 1e-9
    if top in ("serie", "series"):
        if r_sys > min(r_list) + 1e-9:
            verificado = False
    elif top in ("paralelo", "parallel"):
        if r_sys < max(r_list) - 1e-9:
            verificado = False

    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "satisfacción de axiomas de probabilidad y límites topológicos de fiabilidad",
        f"R(t)={r_sys:.4f}, F(t)={f_sys:.4f}"
    )

    return ResultadoFiabilidad(
        topologia=top,
        tiempo=tiempo,
        fiabilidad_r=r_sys,
        infiabilidad_f=f_sys,
        mtbf_sistema=mtbf_sys,
        fiabilidades_componentes=rs,
        traza=trace,
        sello=sello,
    )
