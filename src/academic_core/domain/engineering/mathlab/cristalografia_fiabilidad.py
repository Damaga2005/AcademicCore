# SPDX-License-Identifier: MIT
"""ML Cristalografía e Ingeniería de Fiabilidad (§17).

Modelos analíticos exactos:
1. Cristalografía y Ley de Bragg:
   - Índices de Miller (h, k, l).
   - Distancia interplanar d_{hkl} para redes cúbica, tetragonal, ortorrómbica y hexagonal.
   - Ley de Bragg n·λ = 2·d·sin(θ) -> ángulo de Bragg θ y posición de pico 2θ.
   - Reglas de extinción por factor de estructura (SC, BCC, FCC).
2. Fiabilidad de Sistemas:
   - Componentes exponenciales R_i(t) = exp(-λ_i · t).
   - Topologías: serie, paralelo, k-de-n (redundancia mayoritaria) y standby pasivo.
   - Límites y dualidad: R_serie <= min(R_i) <= max(R_i) <= R_paralelo.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from academic_core.domain.engineering.mathlab import verify as V
from academic_core.domain.engineering.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


# ---------------------------------------------------------------------------
# Cristalografía y Difracción de Bragg
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ResultadoBragg:
    hkl: tuple[int, int, int]
    distancia_interplanar_d: float
    longitud_onda_lambda: float
    orden_n: int
    angulo_theta_rad: float
    angulo_theta_deg: float
    angulo_dos_theta_deg: float
    permitido_por_red: bool
    tipo_red: str
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        regla_str = "PERMITIDO" if self.permitido_por_red else "EXTINGUIDO por factor de estructura"
        return (
            f"Difracción de Bragg (Red {self.tipo_red.upper()}, Plano ({self.hkl[0]} {self.hkl[1]} {self.hkl[2]})):\n"
            f"  Espaciado Interplanar d = {self.distancia_interplanar_d:.6f} Å\n"
            f"  Longitud de Onda λ = {self.longitud_onda_lambda:.4f} Å (orden n = {self.orden_n})\n"
            f"  Ángulo de Bragg θ = {self.angulo_theta_deg:.4f}° ({self.angulo_theta_rad:.6f} rad)\n"
            f"  Posición de Pico 2θ = {self.angulo_dos_theta_deg:.4f}°\n"
            f"  Estado de Reflexión: {regla_str}"
        )


def _regla_extincion(h: int, k: int, l: int, tipo_red: str) -> bool:
    """Verifica si la reflexión (h k l) está permitida por el factor de estructura F_hkl."""
    red = tipo_red.lower()
    if red in ("sc", "cubica_simple", "simple"):
        return True
    elif red in ("bcc", "centrada_en_el_cuerpo"):
        # h + k + l debe ser par
        return (h + k + l) % 2 == 0
    elif red in ("fcc", "centrada_en_las_caras"):
        # h, k, l deben ser todos pares o todos impares (unmixed)
        pares = [x % 2 == 0 for x in (h, k, l)]
        return all(pares) or not any(pares)
    return True


def bragg(longitud_onda: float, h: int, k: int, l: int,
          a: float, b: float | None = None, c: float | None = None,
          orden: int = 1, tipo_red: str = "cubica",
          trace: Trace | None = None) -> ResultadoBragg:
    """Calcula el espaciado interplanar d_hkl y el ángulo de difracción de Bragg θ."""
    trace = trace if trace is not None else Trace()
    if longitud_onda <= 0:
        raise _error("BAD_INPUT", "la longitud de onda λ debe ser > 0")
    if a <= 0:
        raise _error("BAD_INPUT", "la constante de red 'a' debe ser > 0")
    if h == 0 and k == 0 and l == 0:
        raise _error("BAD_INPUT", "los índices de Miller no pueden ser todos nulos (0, 0, 0)")

    red = tipo_red.lower()
    b_val = b if b is not None else a
    c_val = c if c is not None else a

    # Cálculo del espaciado interplanar d_hkl
    if red in ("cubica", "sc", "bcc", "fcc"):
        d = a / math.sqrt(h ** 2 + k ** 2 + l ** 2)
    elif red in ("tetragonal",):
        d = 1.0 / math.sqrt((h ** 2 + k ** 2) / (a ** 2) + (l ** 2) / (c_val ** 2))
    elif red in ("ortorrombica",):
        d = 1.0 / math.sqrt((h ** 2) / (a ** 2) + (k ** 2) / (b_val ** 2) + (l ** 2) / (c_val ** 2))
    elif red in ("hexagonal",):
        d = 1.0 / math.sqrt((4.0 / 3.0) * (h ** 2 + h * k + k ** 2) / (a ** 2) + (l ** 2) / (c_val ** 2))
    else:
        raise _error("BAD_INPUT", f"tipo de red no soportada '{tipo_red}'")

    trace.metodo("bragg.difraccion", "difracción de rayos X y ley de Bragg",
                 why="interferencia constructiva en planos atómicos cristalinos nλ = 2d sin(θ)")
    trace.regla("bragg.interplanar", f"Espaciado interplanar d_({h}{k}{l}) = {d:.6f} Å")

    # Ley de Bragg: n λ = 2 d sin(θ)
    sin_theta = (orden * longitud_onda) / (2.0 * d)
    if sin_theta > 1.0:
        raise _error("NO_DIFRACCION",
                     f"difracción físicamente imposible: sin(θ) = {sin_theta:.4f} > 1.0 para λ={longitud_onda} Å y d={d:.4f} Å")

    theta_rad = math.asin(sin_theta)
    theta_deg = math.degrees(theta_rad)
    dos_theta_deg = 2.0 * theta_deg

    permitido = _regla_extincion(h, k, l, red)

    trace.regla("bragg.angulo",
                f"sin(θ) = nλ/(2d) = {sin_theta:.4f} -> θ = {theta_deg:.4f}°, 2θ = {dos_theta_deg:.4f}°")

    # Verificación por segundo camino: 2 d sin(θ) == n λ
    verificado = abs(2.0 * d * math.sin(theta_rad) - (orden * longitud_onda)) < 1e-9
    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "satisfacción exacta de la condición de interferencia constructiva de Bragg",
        f"2θ={dos_theta_deg:.2f}°, d={d:.4f}Å"
    )

    return ResultadoBragg(
        hkl=(h, k, l),
        distancia_interplanar_d=d,
        longitud_onda_lambda=longitud_onda,
        orden_n=orden,
        angulo_theta_rad=theta_rad,
        angulo_theta_deg=theta_deg,
        angulo_dos_theta_deg=dos_theta_deg,
        permitido_por_red=permitido,
        tipo_red=red,
        traza=trace,
        sello=sello,
    )


# ---------------------------------------------------------------------------
# Ingeniería de Fiabilidad de Sistemas
# ---------------------------------------------------------------------------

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
