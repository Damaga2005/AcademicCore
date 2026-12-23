# SPDX-License-Identifier: MIT
"""Sumas de Seidel (aberraciones de tercer orden) de un sistema centrado de superficies esféricas (PHY-OPT-001).

Con los rayos paraxiales marginal (h, u) y principal (h̄, ū), c = 1/R y los invariantes de refracción A = n·(u + h·c) y
Ā = n·(ū + h̄·c), cada superficie aporta (Welford, *Aberrations of Optical Systems*)::

    S_I   = −A²·h·Δ(u/n)        S_II = −A·Ā·h·Δ(u/n)        S_III = −Ā²·h·Δ(u/n)
    S_IV  = −H²·c·Δ(1/n)        S_V  = −Ā³·h·Δ(1/n²) + Ā·h̄·c·(2·Ā·h − A·h̄)·Δ(1/n)

S_V es la forma sin cociente de (Ā/A)·(S_III + S_IV): vale también cuando el rayo marginal entra normal (A = 0).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED, Seal
from academic_core.domain.circuits.physics.contrato import error, num, req

_NOMBRES = ("S_I_esferica_m", "S_II_coma_m", "S_III_astigmatismo_m", "S_IV_curvatura_m", "S_V_distorsion_m")


def _lista(entrada: dict[str, Any], clave: str, minimo: int = 1) -> list[float]:
    crudo = req(entrada, clave)
    if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
        raise error("BAD_INPUT", f"{clave} debe ser una lista de al menos {minimo} valores")
    try:
        return [float(v) for v in crudo]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", f"{clave} debe ser numérica") from None


def _superficie(radio: float, n: float, n2: float, h: float, u: float, hb: float, ub: float) -> tuple[list[float], float, float, float]:
    """Las cinco sumas de una superficie, su curvatura de Petzval y los ángulos de salida."""
    c = 1.0 / radio
    u2, ub2 = (n * u - h * c * (n2 - n)) / n2, (n * ub - hb * c * (n2 - n)) / n2
    a, ab = n * (u + h * c), n * (ub + hb * c)
    salto, inverso, cuadrado = u2 / n2 - u / n, 1.0 / n2 - 1.0 / n, 1.0 / n2**2 - 1.0 / n**2
    lagrange = a * hb - ab * h
    return [
        -a * a * h * salto, -a * ab * h * salto, -ab * ab * h * salto, -lagrange**2 * c * inverso,
        -ab**3 * h * cuadrado + ab * hb * c * (2.0 * ab * h - a * hb) * inverso,
    ], -c * inverso, u2, ub2


def _cambia_diafragma(s: list[float], eps: float) -> list[float]:
    """Las sumas con el diafragma corrido (ȳ + ε·y): el teorema del cambio de diafragma."""
    s1, s2, s3, s4, s5 = s
    return [s1, s2 + eps * s1, s3 + 2 * eps * s2 + eps**2 * s1, s4, s5 + eps * (3 * s3 + s4) + 3 * eps**2 * s2 + eps**3 * s1]


def _coinciden(a: list[float], b: list[float]) -> bool:
    escala = max(*(abs(x) for x in (*a, *b)), 1e-300)
    return all(abs(x - y) <= 1e-9 * escala for x, y in zip(a, b))


class _Sistema:
    """Radios, índices y espesores, con el trazado paraxial de los dos rayos."""

    def __init__(self, entrada: dict[str, Any]) -> None:
        self.radios, self.n, self.n2 = (_lista(entrada, k) for k in ("radios_m", "indices_antes", "indices_despues"))
        self.d = _lista(entrada, "espesores_siguientes_m", minimo=0)
        if len({len(self.radios), len(self.n), len(self.n2)}) != 1 or len(self.d) != len(self.radios) - 1:
            raise error("BAD_INPUT", "radios/índices de igual longitud, y un espesor menos que superficies")
        if any(r == 0 for r in self.radios) or any(n == 0 for n in self.n + self.n2):
            raise error("BAD_INPUT", "radios e índices no nulos requeridos")
        self.h, self.hb, self.u, self.ub = (num(entrada, k) for k in (
            "altura_marginal_inicial_m", "altura_principal_inicial_m", "angulo_marginal_inicial_rad", "angulo_principal_inicial_rad"))

    def traza(self, eps: float = 0.0, stop: tuple[int, float] | None = None) -> dict[str, Any]:
        """Sumas con el rayo principal corrido ε; con ``stop`` da también las alturas en su plano."""
        h, u, hb, ub = self.h, self.u, self.hb + eps * self.h, self.ub + eps * self.u
        total, petzval, alturas, entra = [0.0] * 5, 0.0, None, self.n[0] * (hb * u - h * ub)
        for j, radio in enumerate(self.radios):
            if stop and stop[0] == j:
                alturas = h + stop[1] * u, hb + stop[1] * ub
            partes, curva, u, ub = _superficie(radio, self.n[j], self.n2[j], h, u, hb, ub)
            total, petzval = [a + b for a, b in zip(total, partes)], petzval + curva
            if j < len(self.d):
                h, hb = h + self.d[j] * u, hb + self.d[j] * ub
        if stop and stop[0] == len(self.radios):
            alturas = h + stop[1] * u, hb + stop[1] * ub
        return {"sumas": total, "petzval": petzval, "stop": alturas, "h": h, "u": u, "H1": entra, "H2": self.n2[-1] * (hb * u - h * ub)}

    def cuadra(self, t: dict[str, Any], eps: float) -> bool:
        """Lagrange se conserva, y mover el diafragma da lo que dice el teorema (relaciona las cinco sumas entre sí)."""
        otro = self.traza(eps + 0.7)["sumas"]
        return math.isclose(t["H1"], t["H2"], rel_tol=1e-9, abs_tol=1e-15 * abs(self.h or 1.0)) and _coinciden(otro, _cambia_diafragma(t["sumas"], 0.7))


def _salida(t: dict[str, Any], n: int, extra: dict[str, float], unidades: dict[str, str]) -> dict[str, Any]:
    valores = dict(zip(_NOMBRES, t["sumas"])) | {"S_IV_petzval_1_m": t["petzval"]} | extra | {"numero_superficies": float(n)}
    return {"valores": valores, "unidades": {k: "m" for k in _NOMBRES} | {"S_IV_petzval_1_m": "1/m", "numero_superficies": "1"} | unidades}


_LAGRANGE = {"invariante_lagrange_entrada": "m", "invariante_lagrange_salida": "m"}


def _resumen(t: dict[str, Any]) -> str:
    return ", ".join(f"{n.split('_')[1]}={v:.6g}" for n, v in zip(_NOMBRES, t["sumas"])) + f" m, Petzval={t['petzval']:.6g} 1/m"


def seidel_desde_traza_paraxial(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sumas de Seidel con las alturas y los ángulos paraxiales ya trazados, superficie a superficie.

    Segundo camino: el teorema del cambio de diafragma, y que los ángulos dados sean de verdad un trazado (cada
    superficie recibe el rayo con el ángulo con el que salió de la anterior).
    """
    radios, n, n2, h, hb, u, ub = (_lista(entrada, k) for k in (
        "radios_m", "indices_antes", "indices_despues", "alturas_marginales_m", "alturas_principales_m", "angulos_marginales_rad", "angulos_principales_rad"))
    if len({len(x) for x in (radios, n, n2, h, hb, u, ub)}) != 1:
        raise error("BAD_INPUT", "todas las listas por superficie deben tener la misma longitud")
    if any(r == 0 for r in radios) or any(x == 0 for x in n + n2):
        raise error("BAD_INPUT", "radios e índices no nulos requeridos")

    def sumas(eps: float) -> tuple[list[float], float, bool]:
        total, petzval, sigue, antes = [0.0] * 5, 0.0, True, None
        for j, radio in enumerate(radios):
            parte, curva, *sale = _superficie(radio, n[j], n2[j], h[j], u[j], hb[j] + eps * h[j], ub[j] + eps * u[j])
            llega = (u[j], ub[j] + eps * u[j])
            if antes is not None:
                sigue = sigue and all(math.isclose(a, b, rel_tol=1e-3, abs_tol=1e-6) for a, b in zip(antes, llega)) and n2[j - 1] == n[j]
            total, petzval, antes = [a + b for a, b in zip(total, parte)], petzval + curva, sale
        return total, petzval, sigue

    total, petzval, sigue = sumas(0.0)
    t = {"sumas": total, "petzval": petzval}
    verificado = sigue and _coinciden(sumas(0.7)[0], _cambia_diafragma(total, 0.7))
    traza.add(
        kind="metodo", rule="optica.seidel_desde_traza", label="Sumas de Seidel desde el trazado paraxial dado",
        before=f"{len(radios)} superficies", after=_resumen(t),
        why="Cada superficie aporta con A = n·(u + h/R); segundo camino: teorema del cambio de diafragma y continuidad del trazado.",
    )
    return _salida(t, len(radios), {}, {}) | {
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "cambio_de_diafragma", "" if sigue else "los ángulos dados no son un trazado continuo"),
        "hipotesis": (("trazado_paraxial_suministrado", "cumplida"), ("aberraciones_de_tercer_orden", "asumida")),
    }


def seidel_desde_geometria(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sumas de Seidel desde radios, índices y espesores: el trazado paraxial se hace aquí.

    Segundo camino: el invariante de Lagrange se conserva y el teorema del cambio de diafragma se cumple.
    """
    s = _Sistema(entrada)
    t = s.traza()
    verificado = s.cuadra(t, 0.0)
    traza.add(
        kind="metodo", rule="optica.seidel_desde_geometria", label="Trazado paraxial y sumas de Seidel",
        before=f"{len(s.radios)} superficies, H={t['H1']:.6g} m", after=_resumen(t),
        why="Trazado paraxial de los dos rayos; segundo camino: invariante de Lagrange y teorema del cambio de diafragma.",
    )
    extra = {"altura_marginal_final_m": t["h"], "angulo_marginal_salida_rad": t["u"], "invariante_lagrange_entrada": t["H1"], "invariante_lagrange_salida": t["H2"]}
    return _salida(t, len(s.radios), extra, _LAGRANGE | {"altura_marginal_final_m": "m", "angulo_marginal_salida_rad": "rad"}) | {
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "lagrange_y_cambio_de_diafragma", f"H_in={t['H1']:.6g}, H_out={t['H2']:.6g}"),
        "hipotesis": (("aproximacion_paraxial", "asumida"), ("geometria_suministrada", "cumplida"), ("aberraciones_de_tercer_orden", "asumida")),
    }


def seidel_con_stop_desplazado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sumas de Seidel con el diafragma corrido: el rayo principal pasa a ȳ + ε·y, ū + ε·u.

    Segundo camino: las mismas sumas por el teorema del cambio de diafragma, desde las del diafragma original.
    """
    s, eps = _Sistema(entrada), num(entrada, "desplazamiento_stop_relativo")
    t = s.traza(eps)
    verificado = s.cuadra(t, eps) and _coinciden(t["sumas"], _cambia_diafragma(s.traza()["sumas"], eps))
    traza.add(
        kind="metodo", rule="optica.seidel_stop_desplazado", label="Sumas de Seidel con el diafragma corrido",
        before=f"ε={eps:g}, {len(s.radios)} superficies", after=_resumen(t),
        why="Rayo principal corrido por linealidad paraxial; segundo camino: teorema del cambio de diafragma desde ε = 0.",
    )
    extra = {"desplazamiento_stop_relativo": eps, "invariante_lagrange_entrada": t["H1"], "invariante_lagrange_salida": t["H2"]}
    return _salida(t, len(s.radios), extra, _LAGRANGE | {"desplazamiento_stop_relativo": "1"}) | {
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "lagrange_y_cambio_de_diafragma", f"H_in={t['H1']:.6g}, H_out={t['H2']:.6g}"),
        "hipotesis": (("aproximacion_paraxial", "asumida"), ("desplazamiento_stop_suministrado", "cumplida"), ("aberraciones_de_tercer_orden", "asumida")),
    }


def seidel_stop_desde_posicion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sumas de Seidel con el diafragma en un sitio dado: tras ``superficies_antes_del_stop``, a ``distancia_stop_m``.

    ε = −ȳ_stop/y_stop hace que el rayo principal cruce el eje en el diafragma. Segundo camino: al trazarlo de nuevo su
    altura allí es cero, Lagrange se conserva y se cumple el teorema del cambio de diafragma.
    """
    s, distancia, crudo = _Sistema(entrada), num(entrada, "distancia_stop_m"), req(entrada, "superficies_antes_del_stop")
    if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or not (0 <= int(crudo) <= len(s.radios)):
        raise error("BAD_INPUT", f"superficies_antes_del_stop debe ser un entero entre 0 y {len(s.radios)}")
    if distancia < 0:
        raise error("BAD_INPUT", "distancia_stop_m debe ser ≥ 0")
    stop = int(crudo), distancia
    y, yb = s.traza(stop=stop)["stop"]
    if y == 0:
        raise error("BAD_INPUT", "el rayo marginal cruza el eje en el plano del stop: ε no definido")
    eps = -yb / y
    t = s.traza(eps, stop)
    cruza = abs(t["stop"][1]) <= 1e-12 * max(abs(y), abs(yb))
    verificado = cruza and s.cuadra(t, eps)
    traza.add(
        kind="metodo", rule="optica.epsilon_desde_posicion_stop", label="Diafragma en su sitio: el rayo principal pasa por su centro",
        before=f"diafragma tras {stop[0]} superficies, a {distancia:g} m", after=f"ε={eps:.6g}, {_resumen(t)}",
        why="ε = −ȳ/y en el diafragma; segundo camino: altura cero al trazar de nuevo, Lagrange y teorema del cambio de diafragma.",
    )
    extra = {"epsilon_stop": eps, "altura_principal_en_stop_m": yb, "invariante_lagrange_entrada": t["H1"], "invariante_lagrange_salida": t["H2"]}
    return _salida(t, len(s.radios), extra, _LAGRANGE | {"epsilon_stop": "1", "altura_principal_en_stop_m": "m"}) | {
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "cruce_eje_en_stop", f"altura en el diafragma={t['stop'][1]:.3e} m, H_in={t['H1']:.6g}"),
        "hipotesis": (("stop_centrado_en_el_eje", "cumplida"), ("aproximacion_paraxial", "asumida"), ("aberraciones_de_tercer_orden", "asumida")),
    }
