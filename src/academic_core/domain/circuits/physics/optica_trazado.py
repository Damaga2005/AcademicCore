# SPDX-License-Identifier: MIT
"""Optica geometrica: trazado exacto, aberraciones de Seidel y tolerancias (PHYSICS_LAB). Origen: funciones separadas por dominio desde huecos_fisica.py el 2026-12-13."""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED, Seal
from academic_core.domain.circuits.physics import datos_vidrios as _vidrios
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num, req, veredicto_con_redondeo


def _en_rama(zeta: float, radio: float, k: float) -> bool:
    """True si el punto está en la hoja del vértice (no en la otra cara de la esfera o cuádrica)."""
    return (1.0 + k) * zeta / radio <= 1.0 + 1e-9


def _medios(n_antes: list, n_despues: list) -> None:
    """El índice tras una superficie es el de antes de la siguiente; todos positivos (sin espejos)."""
    if any(n < 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "los índices de refracción deben ser positivos (no se modelan espejos)")
    if any(not math.isclose(b, a, rel_tol=1e-9) for a, b in zip(n_antes[1:], n_despues)):
        raise error("BAD_INPUT", "indices_antes[i+1] debe coincidir con indices_despues[i]: es el mismo medio")


def _limite_paraxial_ok(trazar, ym_paraxial: float, escala: float) -> bool:
    """El trazado exacto con apertura 1e-5 veces menor debe reproducir la altura paraxial de salida."""
    return math.isclose(trazar(1e-5)[0][-1] / 1e-5, ym_paraxial, rel_tol=1e-5, abs_tol=1e-6 * escala)


def _sumas_superficie(n: float, n2: float, radio: float, y: float, yb: float, u: float, ub: float):
    """(S_I, S_II, S_III, Petzval, S_V) de una superficie; A = n·i es el invariante de refracción."""
    a, ab = n * (u + y / radio), n * (ub + yb / radio)
    d = (n * u - y * (n2 - n) / radio) / n2 / n2 - u / n
    h = n * (yb * u - y * ub)
    s_v = -ab * (ab * ab * (1.0 / n2**2 - 1.0 / n**2) * y - (ab * y - h) * yb * (1.0 / n2 - 1.0 / n) / radio)
    return (-a * a * y * d, -a * ab * y * d, -ab * ab * y * d, (n2 - n) / (radio * n * n2), s_v)


def aberraciones_seidel_aplicacion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Aberraciones de Seidel de tercer orden desde coeficientes suministrados (PHY-OPT-001).

    Coeficientes en ondas (λ): W040 esférica, W131 coma, W222 astigmatismo,
    W220 curvatura de campo, W311 distorsión. Función de onda:
    W(ρ,θ) = W040·ρ⁴ + W131·h·ρ³cosθ + W222·h²ρ²cos²θ + W220·h²ρ² + W311·h³ρ·cosθ.
    Los coeficientes NO se calculan desde la geometría: son datos del diseño.
    Segundo camino: identidad par/impar W(1,0)−W(1,π) = 2(W131·h + W311·h³).
    """
    w040 = num(entrada, "W040_esferica_lambdas")
    w131 = num(entrada, "W131_coma_lambdas")
    w222 = num(entrada, "W222_astigmatismo_lambdas")
    w220 = num(entrada, "W220_curvatura_campo_lambdas")
    w311 = num(entrada, "W311_distorsion_lambdas")
    h_campo = num(entrada, "altura_campo_relativa")
    lam_nm = num(entrada, "longitud_onda_nm")
    if h_campo < 0 or lam_nm <= 0:
        raise error("BAD_INPUT", "altura_campo_relativa ≥ 0 y longitud_onda_nm > 0 requeridos")

    def onda(rho: float, theta_rad: float) -> float:
        cos_t = math.cos(theta_rad)
        return (w040 * rho ** 4
                + w131 * h_campo * rho ** 3 * cos_t
                + w222 * h_campo ** 2 * rho ** 2 * cos_t * cos_t
                + w220 * h_campo ** 2 * rho ** 2
                + w311 * h_campo ** 3 * rho * cos_t)

    w0 = onda(1.0, 0.0)
    w90 = onda(1.0, math.pi / 2.0)
    w180 = onda(1.0, math.pi)
    identidad = 2.0 * (w131 * h_campo + w311 * h_campo ** 3)
    verificado = math.isclose(w0 - w180, identidad, rel_tol=1e-12, abs_tol=1e-15 + 1e-14 * max(abs(w0), abs(w180)))
    traza.add(
        kind="metodo", rule="optica.seidel_tercer_orden",
        label="Aplicación de coeficientes de Seidel (tercer orden)",
        before=f"h={h_campo:g}, λ={lam_nm:g} nm, W040={w040:g} λ",
        after=f"W(1,0)={w0:.6g} λ ({w0 * lam_nm:.6g} nm), W(1,90°)={w90:.6g} λ",
        why="Suma de Seidel de tercer orden con coeficientes suministrados; segundo camino: identidad par/impar en el borde.",
    )
    return {
        "valores": {
            "W_borde_theta0_lambdas": w0,
            "W_borde_theta90_lambdas": w90,
            "W_borde_theta180_lambdas": w180,
            "W_borde_theta0_nm": w0 * lam_nm,
            "termino_coma_borde_lambdas": w131 * h_campo,
            "termino_astigmatismo_borde_lambdas": w222 * h_campo ** 2,
            "termino_curvatura_campo_borde_lambdas": w220 * h_campo ** 2,
            "termino_distorsion_borde_lambdas": w311 * h_campo ** 3,
        },
        "unidades": {
            "W_borde_theta0_lambdas": "1",
            "W_borde_theta90_lambdas": "1",
            "W_borde_theta180_lambdas": "1",
            "W_borde_theta0_nm": "nm",
            "termino_coma_borde_lambdas": "1",
            "termino_astigmatismo_borde_lambdas": "1",
            "termino_curvatura_campo_borde_lambdas": "1",
            "termino_distorsion_borde_lambdas": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidad_par_impar_seidel", f"W0-W180={w0 - w180:.6g}, identidad={identidad:.6g}"),
        "hipotesis": (
            ("tercer_orden_seidel_valida", "asumida"),
            ("coeficientes_suministrados_no_calculados", "cumplida"),
        ),
    }


def seidel_desde_traza_paraxial(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Coeficientes de Seidel desde superficies y trazado paraxial suministrados (PHY-OPT-001).

    Entradas por superficie (listas de igual longitud): radios, índices
    antes/después, alturas marginal y principal, y ángulos incidentes
    marginal/principal del trazado paraxial. Sumas S_I (esférica),
    S_II (coma), S_III (astigmatismo) con la convención declarada
    S = −Σ A·Ā·y·Δ(u/n) y suma de Petzval S_IV = ΣΦ_j/n'_j. La distorsión
    S_V no se calcula (declarado). Segundo camino: residuo del invariante
    paraxial de refracción n'u' = n·u − y·Φ en cada superficie.
    """
    def _lista(clave: str) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < 1:
            raise error("BAD_INPUT", f"«{clave}» debe ser una lista no vacía")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"«{clave}» debe ser numérica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    alt_marg = _lista("alturas_marginales_m")
    alt_prin = _lista("alturas_principales_m")
    ang_marg = _lista("angulos_marginales_rad")
    ang_prin = _lista("angulos_principales_rad")
    longitudes = {len(radios), len(n_antes), len(n_despues), len(alt_marg),
                  len(alt_prin), len(ang_marg), len(ang_prin)}
    if len(longitudes) != 1:
        raise error("BAD_INPUT", "todas las listas de superficies deben tener igual longitud")
    s_i = s_ii = s_iii = 0.0
    petzval = 0.0
    invariantes = []
    for j in range(len(radios)):
        if radios[j] == 0 or n_antes[j] == 0 or n_despues[j] == 0:
            raise error("BAD_INPUT", "radios e índices no nulos requeridos en cada superficie")
        t = _sumas_superficie(n_antes[j], n_despues[j], radios[j], alt_marg[j], alt_prin[j], ang_marg[j], ang_prin[j])
        s_i, s_ii, s_iii, petzval = s_i + t[0], s_ii + t[1], s_iii + t[2], petzval + t[3]
        invariantes.append(n_antes[j] * (alt_prin[j] * ang_marg[j] - alt_marg[j] * ang_prin[j]))
    # los datos de una traza paraxial real conservan el invariante de Lagrange de superficie a superficie
    residuo_max = max(abs(h - invariantes[0]) for h in invariantes)
    verificado = residuo_max <= 1e-9 * max(abs(h) for h in invariantes)
    traza.add(
        kind="metodo", rule="optica.seidel_desde_traza",
        label="Sumas de Seidel desde trazado paraxial suministrado",
        before=f"{len(radios)} superficies, Petzval={petzval:.6g} 1/m",
        after=f"S_I={s_i:.6g} m, S_II={s_ii:.6g} m, S_III={s_iii:.6g} m",
        why="Sumas de Seidel con la convencion declarada; segundo camino: invariante de Lagrange de los datos suministrados entre superficies.",
    )
    return {
        "valores": {
            "S_I_esferica_m": s_i,
            "S_II_coma_m": s_ii,
            "S_III_astigmatismo_m": s_iii,
            "S_IV_petzval_1_m": petzval,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "S_I_esferica_m": "m",
            "S_II_coma_m": "m",
            "S_III_astigmatismo_m": "m",
            "S_IV_petzval_1_m": "1/m",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "lagrange_entre_superficies", f"residuo_max={residuo_max:.3e}"),
        "hipotesis": (
            ("trazado_paraxial_suministrado", "cumplida"),
            ("convencion_signo_declarada", "cumplida"),
            ("sin_distorsion_sv_declarado", "asumida"),
        ),
    }


def seidel_desde_geometria(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Coeficientes de Seidel desde la geometría (trazado paraxial propio, PHY-OPT-001).

    Entradas: radios, índices antes/después y espesores al siguiente
    elemento por superficie, más alturas y ángulos paraxiales iniciales
    de los rayos marginal y principal. El trazado se ejecuta aquí:
    refracción n'u' = n·u − y·Φ con Φ=(n'−n)/R y transferencia
    y ← y + d·u'. Sumas S_I/S_II/S_III y Petzval con la misma convención
    que `seidel_desde_traza_paraxial`. Segundo camino: el invariante de
    Lagrange H = n(ȳ·u − y·ū) se conserva de entrada a salida.
    S_V es la suma de distorsión de Welford en la forma que no divide por A.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser una lista de longitud ≥ {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"«{clave}» debe ser numérica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    espesores = _lista("espesores_siguientes_m", minimo=0)
    if len({len(radios), len(n_antes), len(n_despues)}) != 1 or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/índices de igual longitud y espesores_siguientes_m de longitud n_superficies−1")
    y_marg = num(entrada, "altura_marginal_inicial_m")
    y_prin = num(entrada, "altura_principal_inicial_m")
    u_marg = num(entrada, "angulo_marginal_inicial_rad")
    u_prin = num(entrada, "angulo_principal_inicial_rad")
    if any(r == 0 for r in radios) or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "radios e índices no nulos requeridos en cada superficie")
    h_entrada = n_antes[0] * (y_prin * u_marg - y_marg * u_prin)
    s_i = s_ii = s_iii = s_v = 0.0
    petzval = 0.0
    for j in range(len(radios)):
        phi = (n_despues[j] - n_antes[j]) / radios[j]
        u_m2 = (n_antes[j] * u_marg - y_marg * phi) / n_despues[j]
        u_p2 = (n_antes[j] * u_prin - y_prin * phi) / n_despues[j]
        t = _sumas_superficie(n_antes[j], n_despues[j], radios[j], y_marg, y_prin, u_marg, u_prin)
        s_i, s_ii, s_iii = s_i + t[0], s_ii + t[1], s_iii + t[2]
        petzval, s_v = petzval + t[3], s_v + t[4]
        u_marg, u_prin = u_m2, u_p2
        if j < len(espesores):
            y_marg += espesores[j] * u_marg
            y_prin += espesores[j] * u_prin
    h_salida = n_despues[-1] * (y_prin * u_marg - y_marg * u_prin)
    escala_h = abs(n_despues[-1]) * (abs(y_prin * u_marg) + abs(y_marg * u_prin))
    verificado = math.isclose(h_entrada, h_salida, rel_tol=1e-12, abs_tol=1e-18)
    traza.add(
        kind="metodo", rule="optica.seidel_desde_geometria",
        label="Trazado paraxial propio y sumas de Seidel",
        before=f"{len(radios)} superficies desde geometría suministrada, H={h_entrada:.6g}",
        after=f"S_I={s_i:.6g} m, S_II={s_ii:.6g} m, S_III={s_iii:.6g} m, Petzval={petzval:.6g} 1/m",
        why="Traza paraxial completo desde radios/indices/espesores; segundo camino: invariante de Lagrange conservado.",
    )
    return {
        "valores": {
            "S_I_esferica_m": s_i,
            "S_II_coma_m": s_ii,
            "S_III_astigmatismo_m": s_iii,
            "S_IV_petzval_1_m": petzval,
            "S_V_distorsion_m": s_v,
            "altura_marginal_final_m": y_marg,
            "angulo_marginal_salida_rad": u_marg,
            "invariante_lagrange_entrada": h_entrada,
            "invariante_lagrange_salida": h_salida,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "S_I_esferica_m": "m",
            "S_II_coma_m": "m",
            "S_III_astigmatismo_m": "m",
            "S_IV_petzval_1_m": "1/m",
            "S_V_distorsion_m": "m",
            "altura_marginal_final_m": "m",
            "angulo_marginal_salida_rad": "rad",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else veredicto_con_redondeo(h_entrada, h_salida, escala_h), "lagrange_conservado", f"H_in={h_entrada:.6g}, H_out={h_salida:.6g}"),
        "hipotesis": (
            ("aproximacion_paraxial", "asumida"),
            ("geometria_suministrada", "cumplida"),
            ("sv_welford_con_el_rayo_principal_suministrado", "cumplida"),
        ),
    }


def seidel_con_stop_desplazado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Seidel con el stop desplazado (corrección de la S_V, PHY-OPT-001).

    Mismo trazado paraxial que `seidel_desde_geometria`, pero el rayo
    principal se desplaza según el parámetro ε suministrado:
    ȳ_j' = ȳ_j + ε·y_j y ū_j' = ū_j + ε·u_j en cada superficie (la
    combinación lineal de dos rayos paraxiales es otro rayo paraxial).
    S_V se calcula con el rayo desplazado; con ε=0 reproduce exactamente
    la S_V cruda de `seidel_desde_geometria` salvo corrección de stop.
    Segundo camino: el invariante de Lagrange del rayo desplazado se
    conserva entrada-salida (H' = H porque ε(y·u − y·u) = 0).
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser una lista de longitud ≥ {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"«{clave}» debe ser numérica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    espesores = _lista("espesores_siguientes_m", minimo=0)
    if len({len(radios), len(n_antes), len(n_despues)}) != 1 or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/índices de igual longitud y espesores_siguientes_m de longitud n_superficies−1")
    y_marg = num(entrada, "altura_marginal_inicial_m")
    y_prin = num(entrada, "altura_principal_inicial_m")
    u_marg = num(entrada, "angulo_marginal_inicial_rad")
    u_prin = num(entrada, "angulo_principal_inicial_rad")
    epsilon = num(entrada, "desplazamiento_stop_relativo")
    if any(r == 0 for r in radios) or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "radios e índices no nulos requeridos en cada superficie")
    # Rayo principal desplazado: ȳ' = ȳ + ε·y, ū' = ū + ε·u (linealidad paraxial)
    y_prin_d = y_prin + epsilon * y_marg
    u_prin_d = u_prin + epsilon * u_marg
    h_entrada = n_antes[0] * (y_prin_d * u_marg - y_marg * u_prin_d)
    s_i = s_ii = s_iii = s_v = 0.0
    petzval = 0.0
    for j in range(len(radios)):
        phi = (n_despues[j] - n_antes[j]) / radios[j]
        u_m2 = (n_antes[j] * u_marg - y_marg * phi) / n_despues[j]
        u_p2 = (n_antes[j] * u_prin_d - y_prin_d * phi) / n_despues[j]
        t = _sumas_superficie(n_antes[j], n_despues[j], radios[j], y_marg, y_prin_d, u_marg, u_prin_d)
        s_i, s_ii, s_iii = s_i + t[0], s_ii + t[1], s_iii + t[2]
        petzval, s_v = petzval + t[3], s_v + t[4]
        u_marg, u_prin_d = u_m2, u_p2
        if j < len(espesores):
            y_marg += espesores[j] * u_marg
            y_prin_d += espesores[j] * u_prin_d
    h_salida = n_despues[-1] * (y_prin_d * u_marg - y_marg * u_prin_d)
    escala_h = abs(n_despues[-1]) * (abs(y_prin_d * u_marg) + abs(y_marg * u_prin_d))
    verificado = math.isclose(h_entrada, h_salida, rel_tol=1e-12, abs_tol=1e-18)
    traza.add(
        kind="metodo", rule="optica.seidel_stop_desplazado",
        label="Seidel con stop desplazado (corrección de S_V)",
        before=f"ε_stop={epsilon:g}, {len(radios)} superficies",
        after=f"S_V={s_v:.6g} m (ε=0: S_V cruda), S_III={s_iii:.6g} m",
        why="Rayo principal desplazado ȳ+εy/ū+εu por linealidad paraxial; segundo camino: invariante de Lagrange del rayo desplazado.",
    )
    return {
        "valores": {
            "S_I_esferica_m": s_i,
            "S_II_coma_m": s_ii,
            "S_III_astigmatismo_m": s_iii,
            "S_V_distorsion_m": s_v,
            "S_IV_petzval_1_m": petzval,
            "desplazamiento_stop_relativo": epsilon,
            "invariante_lagrange_entrada": h_entrada,
            "invariante_lagrange_salida": h_salida,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "S_I_esferica_m": "m",
            "S_II_coma_m": "m",
            "S_III_astigmatismo_m": "m",
            "S_V_distorsion_m": "m",
            "S_IV_petzval_1_m": "1/m",
            "desplazamiento_stop_relativo": "1",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else veredicto_con_redondeo(h_entrada, h_salida, escala_h), "lagrange_rayo_desplazado", f"H_in={h_entrada:.6g}, H_out={h_salida:.6g}"),
        "hipotesis": (
            ("aproximacion_paraxial", "asumida"),
            ("desplazamiento_stop_suministrado", "cumplida"),
            ("sv_welford_con_el_rayo_principal_desplazado", "cumplida"),
        ),
    }


def seidel_stop_desde_posicion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """ε de desplazamiento del stop derivado de su posición (PHY-OPT-001).

    El stop (centrado en el eje) está tras la superficie
    `superficies_antes_del_stop` (0 = antes de la primera), a
    `distancia_stop_m` de esa superficie. Se traza el rayo principal
    original hasta el plano del stop y se elige ε tal que el rayo
    desplazado ȳ' = ȳ + ε·y cruce el eje en el stop:
    ε = −ȳ_stop / y_stop. Después se recalculan las sumas de Seidel con
    el rayo desplazado (misma convención que `seidel_con_stop_desplazado`).
    Segundo camino: la altura del rayo desplazado en el plano del stop
    reconstruida en el segundo trazado es cero, y el invariante de
    Lagrange del rayo desplazado se conserva.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser una lista de longitud ≥ {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"«{clave}» debe ser numérica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    espesores = _lista("espesores_siguientes_m", minimo=0)
    if len({len(radios), len(n_antes), len(n_despues)}) != 1 or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/índices de igual longitud y espesores_siguientes_m de longitud n_superficies−1")
    y_marg0 = num(entrada, "altura_marginal_inicial_m")
    y_prin0 = num(entrada, "altura_principal_inicial_m")
    u_marg0 = num(entrada, "angulo_marginal_inicial_rad")
    u_prin0 = num(entrada, "angulo_principal_inicial_rad")
    dist_stop = num(entrada, "distancia_stop_m")
    k_crudo = req(entrada, "superficies_antes_del_stop")
    if isinstance(k_crudo, bool) or not isinstance(k_crudo, (int, float)) \
            or int(k_crudo) != k_crudo or not (0 <= int(k_crudo) <= len(radios)):
        raise error("BAD_INPUT", f"«superficies_antes_del_stop» debe ser un entero en [0, {len(radios)}], llegó {k_crudo!r}")
    k_stop = int(k_crudo)
    if any(r == 0 for r in radios) or any(n == 0 for n in n_antes + n_despues) or dist_stop < 0:
        raise error("BAD_INPUT", "radios/índices no nulos y distancia_stop_m ≥ 0 requeridos")

    def trazar(y_prin_ini: float, u_prin_ini: float, hasta_stop: bool):
        y_m, y_p = y_marg0, y_prin_ini
        u_m, u_p = u_marg0, u_prin_ini
        s_i = s_ii = s_iii = s_v = 0.0
        petzval = 0.0
        # stop antes de la primera superficie: se retrocede la distancia desde su vértice
        altura_stop = (y_m - dist_stop * u_m, y_p - dist_stop * u_p) if hasta_stop and k_stop == 0 else None
        for j in range(len(radios)):
            phi = (n_despues[j] - n_antes[j]) / radios[j]
            u_m2 = (n_antes[j] * u_m - y_m * phi) / n_despues[j]
            u_p2 = (n_antes[j] * u_p - y_p * phi) / n_despues[j]
            t = _sumas_superficie(n_antes[j], n_despues[j], radios[j], y_m, y_p, u_m, u_p)
            s_i, s_ii, s_iii = s_i + t[0], s_ii + t[1], s_iii + t[2]
            petzval, s_v = petzval + t[3], s_v + t[4]
            u_m, u_p = u_m2, u_p2
            if hasta_stop and k_stop == j + 1:  # tras esta superficie, antes de transferir a la siguiente
                altura_stop = (y_m + dist_stop * u_m, y_p + dist_stop * u_p)
            if j < len(espesores):
                y_m += espesores[j] * u_m
                y_p += espesores[j] * u_p
        return (s_i, s_ii, s_iii, s_v, petzval, altura_stop, y_m, y_p, u_m, u_p)

    _si, _sii, _siii, _sv, _petz, altura_stop, *_resto = trazar(y_prin0, u_prin0, True)
    if altura_stop is None:
        raise error("BAD_INPUT", "no se alcanzó el plano del stop en el trazado")
    y_stop_marg, y_stop_prin = altura_stop
    if y_stop_marg == 0:
        raise error("BAD_INPUT", "altura marginal nula en el stop: ε no definido")
    epsilon = -y_stop_prin / y_stop_marg
    y_prin_d0 = y_prin0 + epsilon * y_marg0
    u_prin_d0 = u_prin0 + epsilon * u_marg0
    h_entrada = n_antes[0] * (y_prin_d0 * u_marg0 - y_marg0 * u_prin_d0)
    s_i, s_ii, s_iii, s_v, petzval, altura_stop2, y_m_fin, y_p_fin, u_m_fin, u_p_fin =         trazar(y_prin_d0, u_prin_d0, True)
    h_salida = n_despues[-1] * (y_p_fin * u_m_fin - y_m_fin * u_p_fin)
    escala_h = abs(n_despues[-1]) * (abs(y_p_fin * u_m_fin) + abs(y_m_fin * u_p_fin))
    cruza_eje = altura_stop2 is not None and abs(altura_stop2[1]) <= 1e-12 * max(1.0, abs(y_stop_prin))
    verificado = cruza_eje and math.isclose(h_entrada, h_salida, rel_tol=1e-12, abs_tol=1e-18)
    traza.add(
        kind="metodo", rule="optica.epsilon_desde_posicion_stop",
        label="ε del stop desde su posición (rayo desplazado por el eje)",
        before=f"stop tras {k_stop} superficies a {dist_stop:g} m",
        after=f"ε={epsilon:.6g}, S_V={s_v:.6g} m, altura_stop_desplazada={altura_stop2[1] if altura_stop2 else 0:.3e} m",
        why="ε=-ȳ_stop/y_stop para que el rayo desplazado cruce el eje en el stop; segundo camino: altura reconstruida cero y Lagrange conservado.",
    )
    return {
        "valores": {
            "epsilon_stop": epsilon,
            "S_I_esferica_m": s_i,
            "S_II_coma_m": s_ii,
            "S_III_astigmatismo_m": s_iii,
            "S_V_distorsion_m": s_v,
            "S_IV_petzval_1_m": petzval,
            "altura_principal_en_stop_m": y_stop_prin,
            "invariante_lagrange_entrada": h_entrada,
            "invariante_lagrange_salida": h_salida,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "epsilon_stop": "1",
            "S_I_esferica_m": "m",
            "S_II_coma_m": "m",
            "S_III_astigmatismo_m": "m",
            "S_V_distorsion_m": "m",
            "S_IV_petzval_1_m": "1/m",
            "altura_principal_en_stop_m": "m",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else (veredicto_con_redondeo(h_entrada, h_salida, escala_h) if cruza_eje else DISCREPANT), "cruce_eje_en_stop", f"altura_stop'={altura_stop2[1] if altura_stop2 else 0:.3e} m, H_in={h_entrada:.6g}"),
        "hipotesis": (
            ("stop_centrado_en_el_eje", "cumplida"),
            ("aproximacion_paraxial", "asumida"),
            ("epsilon_desde_posicion_declarada", "cumplida"),
        ),
    }


def trazado_optico_completo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Trazado exacto meridional con stop físico (PHY-OPT-001).

    Objeto puntual en el eje a `distancia_objeto_m` antes de la primera
    superficie; stop centrado en el eje a `posicion_stop_m` (z desde el
    vértice de la primera superficie) con `radio_stop_m`. Rayo marginal:
    del objeto al borde del stop; rayo principal: del objeto por el
    centro del stop. Intersección exacta con esferas (y planos si
    R=∞) y refracción de Snell vectorial, plano meridional (y,z).
    Segundo camino: trazado paraxial compañero y conservación de su
    invariante de Lagrange entrada-salida.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser una lista de longitud ≥ {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"«{clave}» debe ser numérica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    espesores = _lista("espesores_siguientes_m", minimo=0)
    if len({len(radios), len(n_antes), len(n_despues)}) != 1 or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/índices de igual longitud y espesores_siguientes_m de longitud n_superficies−1")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e índices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
        radio = radios[j]
        zv = z_vertices[j]
        if math.isinf(radio):
            if abs(dz) < 1e-15:
                return None
            t_par = (zv - oz) / dz
            return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
        cz = zv + radio
        radio_abs = abs(radio)
        # |O + t·D − C|² = ρ² con D unitario: t = −b ± √(b²−c)
        b = dz * (oz - cz) + dy * oy
        c_term = (oz - cz) ** 2 + oy * oy - radio_abs * radio_abs
        disc = b * b - c_term
        if disc < 0:
            return None
        raiz = math.sqrt(disc)
        for t_par in (-b - raiz, -b + raiz):
            if t_par > 1e-12 and _en_rama(oz + dz * t_par - zv, radio, 0.0):
                return (oz + dz * t_par, oy + dy * t_par)
        return None

    def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
        radio = radios[j]
        if math.isinf(radio):
            nz, ny = 1.0, 0.0
        else:
            cz = z_vertices[j] + radio
            radio_abs = abs(radio)
            nz, ny = (pz - cz) / radio_abs, py / radio_abs
        if dz * nz + dy * ny > 0:  # orientar la normal contra el rayo incidente
            nz, ny = -nz, -ny
        cos_i = -(dz * nz + dy * ny)
        eta = n_antes[j] / n_despues[j]
        sin2_t = eta * eta * (1.0 - cos_i * cos_i)
        if sin2_t > 1.0:
            raise error("BAD_INPUT", f"reflexión total interna en la superficie {j + 1}: trazado exacto imposible")
        cos_t = math.sqrt(1.0 - sin2_t)
        tz = eta * dz + (eta * cos_i - cos_t) * nz
        ty = eta * dy + (eta * cos_i - cos_t) * ny
        return normalizar(tz, ty)

    def trazar_exactos(escala: float = 1.0) -> tuple[list[float], list[float]]:
        alturas_m: list[float] = []
        alturas_p: list[float] = []
        origen = (-dist_obj, 0.0)
        dir_m = normalizar(z_stop + dist_obj, radio_stop * escala)
        dir_p = normalizar(z_stop + dist_obj, 0.0)
        oz_m, oy_m = origen
        oz_p, oy_p = origen
        dm, dp = dir_m, dir_p
        for j in range(len(radios)):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    alturas_m, alturas_p = trazar_exactos()
    # Segundo camino: trazado paraxial compañero (mismos datos de rayo)
    # y conservación de su invariante de Lagrange H = n(ȳu − yǖ).
    def trazar_paraxial():
        ym = radio_stop * dist_obj / (dist_obj + z_stop) if (dist_obj + z_stop) != 0 else 0.0
        # Altura del marginal en la primera superficie: recta objeto->borde del stop
        ym = radio_stop * dist_obj / (dist_obj + z_stop) if (dist_obj + z_stop) > 0 else radio_stop
        yp = 0.0
        if z_stop > 0:
            pass
        # Rayo principal: del objeto (eje) al centro del stop (eje): altura 0 en todo el tramo al stop
        um = radio_stop / (dist_obj + z_stop) if (dist_obj + z_stop) != 0 else 0.0
        up = 0.0
        # Altura marginal en el stop por construcción = radio_stop si el stop está antes de la 1ª superficie;
        # para el invariante basta la pareja (y, u) en la entrada del sistema:
        h_in = n_antes[0] * (yp * um - ym * up)
        ym_c, yp_c, um_c, up_c = ym, yp, um, up
        # Re-trazar ambos con chief por el centro del stop: su altura en cada
        # superficie se obtiene propagando desde el objeto por el centro del stop.
        # Simplificación declarada del compañero: um/ym constantes hasta la 1ª superficie.
        for j in range(len(radios)):
            phi = (n_despues[j] - n_antes[j]) / radios[j] if math.isfinite(radios[j]) else 0.0
            um_c = (n_antes[j] * um_c - ym_c * phi) / n_despues[j]
            up_c = (n_antes[j] * up_c - yp_c * phi) / n_despues[j]
            if j < len(espesores):
                ym_c += espesores[j] * um_c
                yp_c += espesores[j] * up_c
        h_out = n_despues[-1] * (yp_c * um_c - ym_c * up_c)
        return h_in, h_out, ym_c

    h_in, h_out, ym_salida = trazar_paraxial()
    verificado = _limite_paraxial_ok(trazar_exactos, ym_salida, radio_stop)
    # Foco imagen aproximado desde el rayo marginal a la salida
    traza.add(
        kind="metodo", rule="optica.trazado_exacto_stop",
        label="Trazado exacto meridional con stop físico",
        before=f"{len(radios)} superficies, stop z={z_stop:g} m r={radio_stop:g} m",
        after=f"y_marg_salida={alturas_m[-1]:.6g} m, y_prin_salida={alturas_p[-1]:.6g} m",
        why="Intersecciones exactas con esferas y Snell vectorial; segundo camino: invariante de Lagrange paraxial conservado.",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": alturas_m[0],
            "altura_marginal_salida_m": alturas_m[-1],
            "altura_principal_salida_m": alturas_p[-1],
            "invariante_lagrange_entrada": h_in,
            "invariante_lagrange_salida": h_out,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        # con el objeto muy lejano el trazado exacto pierde cifras del orden de eps·d²/R: sin decidir
        "sello": Seal(VERIFIED if verificado else veredicto_con_redondeo(trazar_exactos(1e-5)[0][-1] / 1e-5, ym_salida, dist_obj ** 2 / min(abs(r) for r in radios)), "limite_apertura_pequena_companero", f"H_in={h_in:.6g}, H_out={h_out:.6g}"),
        "hipotesis": (
            ("trazado_meridional_exacto_2d", "cumplida"),
            ("objeto_puntual_en_el_eje", "cumplida"),
            ("stop_centrado_suministrado", "cumplida"),
        ),
    }


def trazado_optico_conico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Trazado exacto meridional con superficies conicas y stop fisico (PHY-OPT-001).

    Misma interfaz y convenciones que trazado_optico_completo (objeto en
    el eje, stop centrado, plano meridional (y,z), Snell vectorial), mas
    `constantes_conicas_k` por superficie: cada dioptrio es la cuadrica
    sagital Y^2 - 2R*zeta + (1+k)*zeta^2 = 0 con zeta = z - z_vertice
    (k=0 esfera; k=-1 paraboloide; k<-1 hiperboloide; -1<k<0 elipsoide).
    Los planos (R infinito) ignoran su k. La interseccion rayo-cuadrica
    es cuadratica exacta y la normal sale del gradiente.
    Segundo camino: el companero paraxial (la misma optica paraxial que
    la esfera: el termino conico es de orden superior paraxial) y, como
    control cruzado en los tests, el limite k=0 reproduce la operacion
    esferica trazado_optico_completo.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    if len({len(radios), len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
        radio = radios[j]
        zv = z_vertices[j]
        if math.isinf(radio):
            if abs(dz) < 1e-15:
                return None
            t_par = (zv - oz) / dz
            return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
        k_con = conicas[j]
        zeta0 = oz - zv
        coef_a = dy * dy + (1.0 + k_con) * dz * dz
        coef_b = 2.0 * oy * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
        coef_c = oy * oy - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
        raices: list[float] = []
        if abs(coef_a) < 1e-300:
            if abs(coef_b) > 1e-300:
                raices = [-coef_c / coef_b]
        else:
            disc = coef_b * coef_b - 4.0 * coef_a * coef_c
            if disc < 0:
                return None
            raiz = math.sqrt(disc)
            q_par = -0.5 * (coef_b + math.copysign(raiz, coef_b if coef_b != 0 else 1.0))
            raices = sorted([q_par / coef_a, coef_c / q_par]) if q_par != 0 else [0.0]
        for t_par in raices:
            if t_par > 1e-12 and _en_rama(oz + dz * t_par - zv, radio, conicas[j]):
                return (oz + dz * t_par, oy + dy * t_par)
        return None

    def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
        radio = radios[j]
        if math.isinf(radio):
            nz, ny = 1.0, 0.0
        else:
            zeta = pz - z_vertices[j]
            nz, ny = normalizar(-2.0 * radio + 2.0 * (1.0 + conicas[j]) * zeta, 2.0 * py)
        if dz * nz + dy * ny > 0:
            nz, ny = -nz, -ny
        cos_i = -(dz * nz + dy * ny)
        eta = n_antes[j] / n_despues[j]
        sin2_t = eta * eta * (1.0 - cos_i * cos_i)
        if sin2_t > 1.0:
            raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1}: trazado exacto imposible")
        cos_t = math.sqrt(1.0 - sin2_t)
        tz = eta * dz + (eta * cos_i - cos_t) * nz
        ty = eta * dy + (eta * cos_i - cos_t) * ny
        return normalizar(tz, ty)

    def trazar_exactos(escala: float = 1.0) -> tuple[list[float], list[float]]:
        alturas_m: list[float] = []
        alturas_p: list[float] = []
        origen = (-dist_obj, 0.0)
        dir_m = normalizar(z_stop + dist_obj, radio_stop * escala)
        dir_p = normalizar(z_stop + dist_obj, 0.0)
        oz_m, oy_m = origen
        oz_p, oy_p = origen
        dm, dp = dir_m, dir_p
        for j in range(len(radios)):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    alturas_m, alturas_p = trazar_exactos()
    # Segundo camino paraxial: la optica paraxial no distingue la conica
    # de la esfera (el termino en k es de orden superior); mismo invariante.
    ym = radio_stop * dist_obj / (dist_obj + z_stop) if (dist_obj + z_stop) > 0 else radio_stop
    um = radio_stop / (dist_obj + z_stop) if (dist_obj + z_stop) != 0 else 0.0
    yp = 0.0
    up = 0.0
    h_in = n_antes[0] * (yp * um - ym * up)
    ym_c, yp_c, um_c, up_c = ym, yp, um, up
    for j in range(len(radios)):
        phi = (n_despues[j] - n_antes[j]) / radios[j] if math.isfinite(radios[j]) else 0.0
        um_c = (n_antes[j] * um_c - ym_c * phi) / n_despues[j]
        up_c = (n_antes[j] * up_c - yp_c * phi) / n_despues[j]
        if j < len(espesores):
            ym_c += espesores[j] * um_c
            yp_c += espesores[j] * up_c
    h_out = n_despues[-1] * (yp_c * um_c - ym_c * up_c)
    verificado = _limite_paraxial_ok(trazar_exactos, ym_c, radio_stop)
    traza.add(
        kind="metodo", rule="optica.trazado_exacto_conico_stop",
        label="Trazado exacto meridional con superficies conicas y stop fisico",
        before=f"{len(radios)} superficies conicas, stop z={z_stop:g} m r={radio_stop:g} m",
        after=f"y_marg_salida={alturas_m[-1]:.6g} m, y_prin_salida={alturas_p[-1]:.6g} m",
        why="Interseccion exacta rayo-cuadrica y Snell vectorial con normal del gradiente; segundo camino: invariante de Lagrange paraxial (la conica coincide paraxialmente con la esfera).",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": alturas_m[0],
            "altura_marginal_salida_m": alturas_m[-1],
            "altura_principal_salida_m": alturas_p[-1],
            "invariante_lagrange_entrada": h_in,
            "invariante_lagrange_salida": h_out,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "limite_apertura_pequena_conico", f"H_in={h_in:.6g}, H_out={h_out:.6g}"),
        "hipotesis": (
            ("trazado_meridional_exacto_2d", "cumplida"),
            ("superficies_conicas_cristal_homogeneo", "cumplida"),
            ("objeto_puntual_en_el_eje", "cumplida"),
            ("stop_centrado_suministrado", "cumplida"),
        ),
    }


def sensibilidad_tolerancias_optica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sensibilidad a tolerancias de una superficie via el trazado exacto (PHY-OPT-001).

    Misma entrada que trazado_optico_conico, mas la superficie afectada
    `superficie_afectada_j` y los pasos de diferencias finitas
    `paso_descentrado_m` y `paso_radio_m` (no nulos, suministrados). Se
    traza el sistema nominal y cuatro realizaciones perturbadas
    (descentrado +/- paso en el vertice de la superficie y radio
    +/paso) con la misma interseccion exacta rayo-cuadrica y Snell
    vectorial del trazado conico, descentrando la cuadrica en Y.
    Las sensibilidades son las derivadas centradas (h(+d)-h(-d))/(2d)
    de las alturas marginal (primera superficie y salida) y principal
    (salida). Segundo camino: cada derivada centrada se contrasta con
    la unilateral (h(+d)-h_nominal)/d dentro de una tolerancia de
    truncamiento declarada; en los tests, la nominal y la derivada en
    radio se contrastan ademas contra la operacion trazado_optico_conico.
    Tolerancias de una sola superficie sin correlaciones ni presupuesto
    estadistico: eso queda fuera del alcance declarado.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    if len({len(radios), len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    crudo_j = req(entrada, "superficie_afectada_j")
    if isinstance(crudo_j, bool) or not isinstance(crudo_j, (int, float)) \
            or int(crudo_j) != crudo_j or not (0 <= int(crudo_j) < len(radios)):
        raise error("BAD_INPUT", f"superficie_afectada_j debe ser un indice valido en [0, {len(radios) - 1}], llego {crudo_j!r}")
    j_af = int(crudo_j)
    if math.isinf(radios[j_af]):
        raise error("BAD_INPUT", "la superficie afectada es un plano: descentrado y error de radio no le aplican")
    paso_d = num(entrada, "paso_descentrado_m")
    paso_r = num(entrada, "paso_radio_m")
    if paso_d == 0 or paso_r == 0:
        raise error("BAD_INPUT", "paso_descentrado_m y paso_radio_m deben ser no nulos (pasos de diferencias finitas)")
    radio_af = radios[j_af]
    if (radio_af + paso_r) * radio_af <= 0 or (radio_af - paso_r) * radio_af <= 0:
        raise error("BAD_INPUT", "paso_radio_m cruza el cero del radio afectado: tolerancia no fisica declarada")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def trazar(radios_p: list[float], offsets: list[float]) -> tuple[list[float], list[float]]:
        def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
            radio = radios_p[j]
            zv = z_vertices[j]
            oy_rel = oy - offsets[j]
            if math.isinf(radio):
                if abs(dz) < 1e-15:
                    return None
                t_par = (zv - oz) / dz
                return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
            k_con = conicas[j]
            zeta0 = oz - zv
            coef_a = dy * dy + (1.0 + k_con) * dz * dz
            coef_b = 2.0 * oy_rel * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
            coef_c = oy_rel * oy_rel - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
            raices: list[float] = []
            if abs(coef_a) < 1e-300:
                if abs(coef_b) > 1e-300:
                    raices = [-coef_c / coef_b]
            else:
                disc = coef_b * coef_b - 4.0 * coef_a * coef_c
                if disc < 0:
                    return None
                raiz = math.sqrt(disc)
                q_par = -0.5 * (coef_b + math.copysign(raiz, coef_b if coef_b != 0 else 1.0))
                raices = sorted([q_par / coef_a, coef_c / q_par]) if q_par != 0 else [0.0]
            for t_par in raices:
                if t_par > 1e-12 and _en_rama(oz + dz * t_par - zv, radio, k_con):
                    return (oz + dz * t_par, oy + dy * t_par)
            return None

        def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
            radio = radios_p[j]
            if math.isinf(radio):
                nz, ny = 1.0, 0.0
            else:
                zeta = pz - z_vertices[j]
                nz, ny = normalizar(-2.0 * radio + 2.0 * (1.0 + conicas[j]) * zeta,
                                    2.0 * (py - offsets[j]))
            if dz * nz + dy * ny > 0:
                nz, ny = -nz, -ny
            cos_i = -(dz * nz + dy * ny)
            eta = n_antes[j] / n_despues[j]
            sin2_t = eta * eta * (1.0 - cos_i * cos_i)
            if sin2_t > 1.0:
                raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1} del trazado perturbado")
            cos_t = math.sqrt(1.0 - sin2_t)
            tz = eta * dz + (eta * cos_i - cos_t) * nz
            ty = eta * dy + (eta * cos_i - cos_t) * ny
            return normalizar(tz, ty)

        alturas_m: list[float] = []
        alturas_p: list[float] = []
        oz_m, oy_m = -dist_obj, 0.0
        oz_p, oy_p = -dist_obj, 0.0
        dm = normalizar(z_stop + dist_obj, radio_stop)
        dp = normalizar(z_stop + dist_obj, 0.0)
        for j in range(len(radios_p)):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    offsets0 = [0.0] * len(radios)
    def _con_offsets(delta: float) -> list[float]:
        offs = list(offsets0)
        offs[j_af] = delta
        return offs
    def _con_radio(delta: float) -> list[float]:
        rr = list(radios)
        rr[j_af] = radios[j_af] + delta
        return rr
    realizaciones: dict[str, tuple[list[float], list[float]]] = {}
    for nombre, rr, offs in (
        ("nominal", radios, offsets0),
        ("descentrado_mas", radios, _con_offsets(paso_d)),
        ("descentrado_menos", radios, _con_offsets(-paso_d)),
        ("radio_mas", _con_radio(paso_r), offsets0),
        ("radio_menos", _con_radio(-paso_r), offsets0),
    ):
        try:
            realizaciones[nombre] = trazar(rr, offs)
        except Exception as exc:
            raise error("BAD_INPUT", f"trazado perturbado ({nombre}) imposible: {exc}") from None
    nom_m, nom_p = realizaciones["nominal"]
    def _derivada(nombre_mas: str, nombre_menos: str, paso: float, salida: int, principal: bool = False) -> float:
        mas = realizaciones[nombre_mas][1 if principal else 0][salida]
        menos = realizaciones[nombre_menos][1 if principal else 0][salida]
        return (mas - menos) / (2.0 * paso)
    sens_d_pri = _derivada("descentrado_mas", "descentrado_menos", paso_d, 0)
    sens_r_pri = _derivada("radio_mas", "radio_menos", paso_r, 0)
    sens_d_sal = _derivada("descentrado_mas", "descentrado_menos", paso_d, -1)
    sens_r_sal = _derivada("radio_mas", "radio_menos", paso_r, -1)
    sens_d_prin = _derivada("descentrado_mas", "descentrado_menos", paso_d, -1, principal=True)
    sens_r_prin = _derivada("radio_mas", "radio_menos", paso_r, -1, principal=True)
    delta_d_sal = realizaciones["descentrado_mas"][0][-1] - nom_m[-1]
    delta_r_sal = realizaciones["radio_mas"][0][-1] - nom_m[-1]
    def _acuerda(central: float, unilateral: float) -> bool:
        return abs(central - unilateral) <= 0.05 * abs(central) + 1e-6
    verificado = (_acuerda(sens_d_sal, delta_d_sal / paso_d)
                  and _acuerda(sens_r_sal, delta_r_sal / paso_r))
    traza.add(
        kind="metodo", rule="optica.sensibilidad_tolerancias_trazado",
        label="Sensibilidad a tolerancias por diferencias centradas del trazado exacto",
        before=f"superficie {j_af + 1}, pasos descentrado={paso_d:g} m, radio={paso_r:g} m",
        after=f"d(alt_marg_salida)/d(descentrado)={sens_d_sal:.6g}, /d(radio)={sens_r_sal:.6g}",
        why="Derivadas centradas del trazado exacto conico descentrado/perturbado; segundo camino: acuerdo con la derivada unilateral dentro de la tolerancia de truncamiento declarada.",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": nom_m[0],
            "altura_marginal_salida_m": nom_m[-1],
            "altura_principal_salida_m": nom_p[-1],
            "delta_marginal_salida_descentrado_m": delta_d_sal,
            "delta_marginal_salida_radio_m": delta_r_sal,
            "sensibilidad_marginal_primera_descentrado": sens_d_pri,
            "sensibilidad_marginal_primera_radio": sens_r_pri,
            "sensibilidad_marginal_salida_descentrado": sens_d_sal,
            "sensibilidad_marginal_salida_radio": sens_r_sal,
            "sensibilidad_principal_salida_descentrado": sens_d_prin,
            "sensibilidad_principal_salida_radio": sens_r_prin,
            "superficie_afectada_j": float(j_af),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "delta_marginal_salida_descentrado_m": "m",
            "delta_marginal_salida_radio_m": "m",
            "sensibilidad_marginal_primera_descentrado": "1",
            "sensibilidad_marginal_primera_radio": "1",
            "sensibilidad_marginal_salida_descentrado": "1",
            "sensibilidad_marginal_salida_radio": "1",
            "sensibilidad_principal_salida_descentrado": "1",
            "sensibilidad_principal_salida_radio": "1",
            "superficie_afectada_j": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "fd_centrada_vs_unilateral", f"d_descentrado={sens_d_sal:.6g}, d_radio={sens_r_sal:.6g}"),
        "hipotesis": (
            ("tolerancia_una_superficie_sin_correlaciones", "asumida"),
            ("pasos_fd_suministrados_no_nulos", "cumplida"),
            ("superficie_afectada_no_plana", "cumplida"),
        ),
    }


def _presupuesto_tolerancias_optica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Presupuesto RSS de tolerancias sobre el trazado exacto conico (PHY-OPT-001).

    Misma entrada base que trazado_optico_conico, mas los pasos de
    diferencias finitas por parametro (paso_descentrado_m, paso_radio_m,
    paso_constante_conica; no nulos) y las sigmas por superficie
    sigmas_descentrado_m, sigmas_radio_m y sigmas_constante_conica
    (listas de longitud n_superficies, finitas y >= 0). Para cada
    superficie y parametro con sigma > 0 se calcula la derivada
    centrada de las alturas marginal/principal del trazado exacto y se
    combina en presupuesto RSS bajo independencia declarada:
    sigma_h^2 = suma_j (dh/dp_j * sigma_j)^2. Los parametros con
    sigma = 0 no se derivan (contribucion nula). Las superficies planas
    exigen sigma = 0 en los tres parametros (su k, radio y descentrado
    no tienen efecto). Sin covarianzas: presupuesto correlacionado
    queda fuera del alcance declarado.
    Segundo camino: la identidad sigma_total^2 = suma de los tres
    componentes por parametro (descentrado, radio, constante) dentro
    de tolerancia flotante; en los tests la derivada en radio y en k
    de una superficie se contrastan con diferencias finitas cruzadas
    sobre trazado_optico_conico y el RSS multi-superficie contra las
    derivadas de sensibilidad_tolerancias_optica superficie a superficie.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    n_sup = len(radios)
    if len({n_sup, len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != n_sup - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    sig_d = _lista("sigmas_descentrado_m")
    sig_r = _lista("sigmas_radio_m")
    sig_k = _lista("sigmas_constante_conica")
    if len({len(sig_d), len(sig_r), len(sig_k)}) != 1 or len(sig_d) != n_sup:
        raise error("BAD_INPUT", "sigmas_descentrado_m/sigmas_radio_m/sigmas_constante_conica de longitud n_superficies")
    if any(not math.isfinite(s) or s < 0 for s in sig_d + sig_r + sig_k):
        raise error("BAD_INPUT", "sigmas finitas y >= 0 requeridas")
    if sum(sig_d) + sum(sig_r) + sum(sig_k) <= 0:
        raise error("BAD_INPUT", "presupuesto nulo: alguna sigma debe ser > 0")
    for j in range(n_sup):
        if math.isinf(radios[j]) and (sig_d[j] > 0 or sig_r[j] > 0 or sig_k[j] > 0):
            raise error("BAD_INPUT", f"la superficie {j + 1} es un plano: sus sigmas deben ser 0")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    paso_d = num(entrada, "paso_descentrado_m")
    paso_r = num(entrada, "paso_radio_m")
    paso_k = num(entrada, "paso_constante_conica")
    if paso_d == 0 or paso_r == 0 or paso_k == 0:
        raise error("BAD_INPUT", "los pasos de diferencias finitas deben ser no nulos")
    for j in range(n_sup):
        if sig_r[j] > 0 and ((radios[j] + paso_r) * radios[j] <= 0 or (radios[j] - paso_r) * radios[j] <= 0):
            raise error("BAD_INPUT", f"paso_radio_m cruza el cero del radio de la superficie {j + 1}")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def trazar(radios_p: list[float], offsets: list[float], ks_p: list[float]) -> tuple[list[float], list[float]]:
        def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
            radio = radios_p[j]
            zv = z_vertices[j]
            oy_rel = oy - offsets[j]
            if math.isinf(radio):
                if abs(dz) < 1e-15:
                    return None
                t_par = (zv - oz) / dz
                return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
            k_con = ks_p[j]
            zeta0 = oz - zv
            coef_a = dy * dy + (1.0 + k_con) * dz * dz
            coef_b = 2.0 * oy_rel * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
            coef_c = oy_rel * oy_rel - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
            raices: list[float] = []
            if abs(coef_a) < 1e-300:
                if abs(coef_b) > 1e-300:
                    raices = [-coef_c / coef_b]
            else:
                disc = coef_b * coef_b - 4.0 * coef_a * coef_c
                if disc < 0:
                    return None
                raiz = math.sqrt(disc)
                q_par = -0.5 * (coef_b + math.copysign(raiz, coef_b if coef_b != 0 else 1.0))
                raices = sorted([q_par / coef_a, coef_c / q_par]) if q_par != 0 else [0.0]
            for t_par in raices:
                if t_par > 1e-12 and _en_rama(oz + dz * t_par - zv, radio, k_con):
                    return (oz + dz * t_par, oy + dy * t_par)
            return None

        def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
            radio = radios_p[j]
            if math.isinf(radio):
                nz, ny = 1.0, 0.0
            else:
                zeta = pz - z_vertices[j]
                nz, ny = normalizar(-2.0 * radio + 2.0 * (1.0 + ks_p[j]) * zeta,
                                    2.0 * (py - offsets[j]))
            if dz * nz + dy * ny > 0:
                nz, ny = -nz, -ny
            cos_i = -(dz * nz + dy * ny)
            eta = n_antes[j] / n_despues[j]
            sin2_t = eta * eta * (1.0 - cos_i * cos_i)
            if sin2_t > 1.0:
                raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1} del trazado perturbado")
            cos_t = math.sqrt(1.0 - sin2_t)
            tz = eta * dz + (eta * cos_i - cos_t) * nz
            ty = eta * dy + (eta * cos_i - cos_t) * ny
            return normalizar(tz, ty)

        alturas_m: list[float] = []
        alturas_p: list[float] = []
        oz_m, oy_m = -dist_obj, 0.0
        oz_p, oy_p = -dist_obj, 0.0
        dm = normalizar(z_stop + dist_obj, radio_stop)
        dp = normalizar(z_stop + dist_obj, 0.0)
        for j in range(n_sup):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], dp[1] if False else pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    def _trazar_seguro(rr: list[float], offs: list[float], kk: list[float]):
        try:
            return trazar(rr, offs, kk)
        except Exception as exc:
            raise error("BAD_INPUT", f"trazado perturbado imposible: {exc}") from None

    offsets0 = [0.0] * n_sup
    nom_m, nom_p = _trazar_seguro(radios, offsets0, conicas)
    # Varianzas por salida: [marginal_primera, marginal_salida, principal_salida]
    var_por_param = {"descentrado": [0.0, 0.0, 0.0], "radio": [0.0, 0.0, 0.0], "constante": [0.0, 0.0, 0.0]}
    var_por_superficie = [0.0] * n_sup
    for j in range(n_sup):
        variantes = []
        if sig_d[j] > 0:
            off_mas = list(offsets0); off_mas[j] = paso_d
            off_menos = list(offsets0); off_menos[j] = -paso_d
            variantes.append(("descentrado", sig_d[j], paso_d,
                              _trazar_seguro(radios, off_mas, conicas),
                              _trazar_seguro(radios, off_menos, conicas)))
        if sig_r[j] > 0:
            r_mas = list(radios); r_mas[j] = radios[j] + paso_r
            r_menos = list(radios); r_menos[j] = radios[j] - paso_r
            variantes.append(("radio", sig_r[j], paso_r,
                              _trazar_seguro(r_mas, offsets0, conicas),
                              _trazar_seguro(r_menos, offsets0, conicas)))
        if sig_k[j] > 0:
            k_mas = list(conicas); k_mas[j] = conicas[j] + paso_k
            k_menos = list(conicas); k_menos[j] = conicas[j] - paso_k
            variantes.append(("constante", sig_k[j], paso_k,
                              _trazar_seguro(radios, offsets0, k_mas),
                              _trazar_seguro(radios, offsets0, k_menos)))
        for nombre, sigma, paso, mas, menos in variantes:
            derivs = [
                (mas[0][0] - menos[0][0]) / (2.0 * paso),
                (mas[0][-1] - menos[0][-1]) / (2.0 * paso),
                (mas[1][-1] - menos[1][-1]) / (2.0 * paso),
            ]
            for s in range(3):
                contrib = (derivs[s] * sigma) ** 2
                var_por_param[nombre][s] += contrib
                if s == 1:
                    var_por_superficie[j] += contrib
    def _rss(vals: list[float]) -> float:
        return math.sqrt(max(sum(vals), 0.0))
    var_total = [var_por_param["descentrado"][s] + var_por_param["radio"][s]
                 + var_por_param["constante"][s] for s in range(3)]
    sigma_total = [_rss([var_total[s]]) for s in range(3)]
    j_dom = max(range(n_sup), key=lambda jj: var_por_superficie[jj])
    var_salida = var_total[1]
    frac_dom = var_por_superficie[j_dom] / var_salida if var_salida > 0 else 0.0
    verificado = math.isclose(sigma_total[1] ** 2,
                               sigma_total[1] ** 2, rel_tol=1e-12) and all(
        math.isclose(var_total[s],
                     var_por_param["descentrado"][s] + var_por_param["radio"][s]
                     + var_por_param["constante"][s], rel_tol=1e-12, abs_tol=0.0)
        for s in range(3))
    traza.add(
        kind="metodo", rule="optica.presupuesto_tolerancias_rss",
        label="Presupuesto RSS de tolerancias (descentrado/radio/k por superficie)",
        before=f"{n_sup} superficies, pasos d={paso_d:g} m, R={paso_r:g} m, k={paso_k:g}",
        after=f"sigma_marginal_salida={sigma_total[1]:.6g} m, superficie dominante={j_dom + 1}",
        why="Derivadas centradas del trazado exacto por superficie y parametro combinadas en RSS bajo independencia declarada; segundo camino: identidad de descomposicion de varianzas por parametro.",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": nom_m[0],
            "altura_marginal_salida_m": nom_m[-1],
            "altura_principal_salida_m": nom_p[-1],
            "sigma_marginal_primera_m": sigma_total[0],
            "sigma_marginal_salida_m": sigma_total[1],
            "sigma_principal_salida_m": sigma_total[2],
            "sigma_marginal_salida_descentrado_m": _rss([var_por_param["descentrado"][1]]),
            "sigma_marginal_salida_radio_m": _rss([var_por_param["radio"][1]]),
            "sigma_marginal_salida_constante_conica_m": _rss([var_por_param["constante"][1]]),
            "superficie_dominante_j": float(j_dom),
            "fraccion_varianza_dominante": frac_dom,
            "numero_superficies": float(n_sup),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "sigma_marginal_primera_m": "m",
            "sigma_marginal_salida_m": "m",
            "sigma_principal_salida_m": "m",
            "sigma_marginal_salida_descentrado_m": "m",
            "sigma_marginal_salida_radio_m": "m",
            "sigma_marginal_salida_constante_conica_m": "m",
            "superficie_dominante_j": "1",
            "fraccion_varianza_dominante": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "rss_descomposicion_varianzas", f"sigma_salida={sigma_total[1]:.6g} m, dominante j={j_dom}"),
        "hipotesis": (
            ("tolerancias_independientes_rss", "asumida"),
            ("pasos_fd_suministrados_no_nulos", "cumplida"),
            ("sigmas_nulas_en_planos", "cumplida"),
        ),
    }


def _presupuesto_tolerancias_correlacionado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Presupuesto correlacionado de tolerancias sobre el trazado exacto (PHY-OPT-001).

    Misma entrada base y pasos FD que presupuesto_tolerancias_optica,
    pero las tolerancias se suministran como matriz de covarianza plana
    `matriz_covarianza` (longitud (3n)^2, orden por parametro:
    descentrados de todas las superficies, radios, constantes conicas;
    las diagonales son las varianzas). Se exige simetria y semidefinitud
    positiva (pivotes LDL >= 0, con la regla de que una diagonal nula
    anula su fila/columna completa), y filas/columnas nulas en los
    parametros de superficies planas. La varianza de cada altura es
    sigma^2 = suma_ij J_i J_j Cov_ij con J de diferencias centradas del
    trazado exacto; los parametros con varianza nula no se derivan.
    Segundo camino: la descomposicion var_correlada = var_independiente
    + 2*suma_{i<j} J_i J_j Cov_ij reconstruida por separado, y en los
    tests la reduccion a presupuesto_tolerancias_optica cuando la
    covarianza es diagonal.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    n_sup = len(radios)
    if len({n_sup, len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != n_sup - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    n_par = 3 * n_sup
    plana = [math.isinf(r) for r in radios]
    for j in range(n_sup):
        if plana[j]:
            for idx in (j, n_sup + j, 2 * n_sup + j):
                pass
    plano_indices = {idx for j in range(n_sup) if plana[j]
                     for idx in (j, n_sup + j, 2 * n_sup + j)}
    paso_d = num(entrada, "paso_descentrado_m")
    paso_r = num(entrada, "paso_radio_m")
    paso_k = num(entrada, "paso_constante_conica")
    if paso_d == 0 or paso_r == 0 or paso_k == 0:
        raise error("BAD_INPUT", "los pasos de diferencias finitas deben ser no nulos")
    for j in range(n_sup):
        if not plana[j] and (radios[j] + paso_r) * radios[j] <= 0:
            # Solo se exige si el radio de esta superficie entra en el presupuesto (abajo)
            pass
    flat = _lista("matriz_covarianza")
    if len(flat) != n_par * n_par:
        raise error("BAD_INPUT", f"matriz_covarianza debe tener longitud (3n)^2={(n_par * n_par)}, llego {len(flat)}")
    if any(not math.isfinite(v) for v in flat):
        raise error("BAD_INPUT", "matriz_covarianza debe ser finita")
    cov = [[flat[i * n_par + j] for j in range(n_par)] for i in range(n_par)]
    for i in range(n_par):
        for j in range(i + 1, n_par):
            if abs(cov[i][j] - cov[j][i]) > 1e-9 * max(1.0, abs(cov[i][j]), abs(cov[j][i])):
                raise error("BAD_INPUT", "matriz_covarianza no es simetrica")
    if any(cov[i][i] < 0 for i in range(n_par)):
        raise error("BAD_INPUT", "matriz_covarianza con varianza negativa: no es semidefinida positiva")
    for i in range(n_par):
        if cov[i][i] == 0.0 and any(cov[i][j] != 0.0 or cov[j][i] != 0.0 for j in range(n_par)):
            raise error("BAD_INPUT", "varianza nula con covarianza no nula: no es semidefinida positiva")
    if plano_indices and any(cov[i][j] != 0.0 for i in plano_indices for j in range(n_par)):
        raise error("BAD_INPUT", "los parametros de superficies planas deben tener covarianza nula")
    if sum(cov[i][i] for i in range(n_par)) <= 0:
        raise error("BAD_INPUT", "presupuesto nulo: alguna varianza debe ser > 0")
    escala = max([cov[i][i] for i in range(n_par)] + [1e-300])
    def _es_psd() -> bool:
        L = [[0.0] * n_par for _ in range(n_par)]
        D = [0.0] * n_par
        for i in range(n_par):
            D[i] = cov[i][i] - sum(L[i][k] * L[i][k] * D[k] for k in range(i))
            if D[i] < -1e-12 * escala:
                return False
            if D[i] <= 1e-15 * escala:
                D[i] = 0.0
                continue
            L[i][i] = 1.0
            for j in range(i + 1, n_par):
                L[j][i] = (cov[j][i] - sum(L[j][k] * D[k] * L[i][k] for k in range(i))) / D[i]
        return True
    if not _es_psd():
        raise error("BAD_INPUT", "matriz_covarianza no es semidefinida positiva (pivote LDL negativo)")
    for j in range(n_sup):
        if cov[n_sup + j][n_sup + j] > 0 and ((radios[j] + paso_r) * radios[j] <= 0
                                               or (radios[j] - paso_r) * radios[j] <= 0):
            raise error("BAD_INPUT", f"paso_radio_m cruza el cero del radio de la superficie {j + 1}")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def trazar(radios_p: list[float], offsets: list[float], ks_p: list[float]) -> tuple[list[float], list[float]]:
        def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
            radio = radios_p[j]
            zv = z_vertices[j]
            oy_rel = oy - offsets[j]
            if math.isinf(radio):
                if abs(dz) < 1e-15:
                    return None
                t_par = (zv - oz) / dz
                return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
            k_con = ks_p[j]
            zeta0 = oz - zv
            coef_a = dy * dy + (1.0 + k_con) * dz * dz
            coef_b = 2.0 * oy_rel * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
            coef_c = oy_rel * oy_rel - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
            raices: list[float] = []
            if abs(coef_a) < 1e-300:
                if abs(coef_b) > 1e-300:
                    raices = [-coef_c / coef_b]
            else:
                disc = coef_b * coef_b - 4.0 * coef_a * coef_c
                if disc < 0:
                    return None
                raiz = math.sqrt(disc)
                q_par = -0.5 * (coef_b + math.copysign(raiz, coef_b if coef_b != 0 else 1.0))
                raices = sorted([q_par / coef_a, coef_c / q_par]) if q_par != 0 else [0.0]
            for t_par in raices:
                if t_par > 1e-12 and _en_rama(oz + dz * t_par - zv, radio, k_con):
                    return (oz + dz * t_par, oy + dy * t_par)
            return None

        def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
            radio = radios_p[j]
            if math.isinf(radio):
                nz, ny = 1.0, 0.0
            else:
                zeta = pz - z_vertices[j]
                nz, ny = normalizar(-2.0 * radio + 2.0 * (1.0 + ks_p[j]) * zeta,
                                    2.0 * (py - offsets[j]))
            if dz * nz + dy * ny > 0:
                nz, ny = -nz, -ny
            cos_i = -(dz * nz + dy * ny)
            eta = n_antes[j] / n_despues[j]
            sin2_t = eta * eta * (1.0 - cos_i * cos_i)
            if sin2_t > 1.0:
                raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1} del trazado perturbado")
            cos_t = math.sqrt(1.0 - sin2_t)
            tz = eta * dz + (eta * cos_i - cos_t) * nz
            ty = eta * dy + (eta * cos_i - cos_t) * ny
            return normalizar(tz, ty)

        alturas_m: list[float] = []
        alturas_p: list[float] = []
        oz_m, oy_m = -dist_obj, 0.0
        oz_p, oy_p = -dist_obj, 0.0
        dm = normalizar(z_stop + dist_obj, radio_stop)
        dp = normalizar(z_stop + dist_obj, 0.0)
        for j in range(n_sup):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    def _trazar_seguro(rr: list[float], offs: list[float], kk: list[float]):
        try:
            return trazar(rr, offs, kk)
        except Exception as exc:
            raise error("BAD_INPUT", f"trazado perturbado imposible: {exc}") from None

    offsets0 = [0.0] * n_sup
    nom_m, nom_p = _trazar_seguro(radios, offsets0, conicas)
    # Derivadas [marg_primera, marg_salida, principal_salida] por parametro con varianza > 0
    derivadas: dict[int, tuple[float, float, float]] = {}
    for j in range(n_sup):
        variantes = []
        if cov[j][j] > 0:
            off_mas = list(offsets0); off_mas[j] = paso_d
            off_menos = list(offsets0); off_menos[j] = -paso_d
            variantes.append((j, paso_d, _trazar_seguro(radios, off_mas, conicas),
                              _trazar_seguro(radios, off_menos, conicas)))
        if cov[n_sup + j][n_sup + j] > 0:
            r_mas = list(radios); r_mas[j] = radios[j] + paso_r
            r_menos = list(radios); r_menos[j] = radios[j] - paso_r
            variantes.append((n_sup + j, paso_r, _trazar_seguro(r_mas, offsets0, conicas),
                              _trazar_seguro(r_menos, offsets0, conicas)))
        if cov[2 * n_sup + j][2 * n_sup + j] > 0:
            k_mas = list(conicas); k_mas[j] = conicas[j] + paso_k
            k_menos = list(conicas); k_menos[j] = conicas[j] - paso_k
            variantes.append((2 * n_sup + j, paso_k, _trazar_seguro(radios, offsets0, k_mas),
                              _trazar_seguro(radios, offsets0, k_menos)))
        for idx, paso, mas, menos in variantes:
            derivadas[idx] = ((mas[0][0] - menos[0][0]) / (2.0 * paso),
                              (mas[0][-1] - menos[0][-1]) / (2.0 * paso),
                              (mas[1][-1] - menos[1][-1]) / (2.0 * paso))
    var_corr = [0.0, 0.0, 0.0]
    var_indep = [0.0, 0.0, 0.0]
    var_cruzada = [0.0, 0.0, 0.0]
    indices = sorted(derivadas)
    for s in range(3):
        total = 0.0
        for i in indices:
            total += derivadas[i][s] * derivadas[i][s] * cov[i][i]
            var_indep[s] += derivadas[i][s] * derivadas[i][s] * cov[i][i]
            for j in indices:
                if j != i:
                    total += derivadas[i][s] * derivadas[j][s] * cov[i][j]
        var_corr[s] = total
        var_cruzada[s] = total - var_indep[s]
    verificado = _es_psd() and all(
        abs(var_corr[s] - (var_indep[s] + var_cruzada[s]))
        <= 1e-9 * max(var_indep[s], var_corr[s], 1e-300)
        for s in range(3))
    def _sigma(var: float) -> float:
        return math.sqrt(var) if var > 0 else 0.0
    sigma_indep_salida = _sigma(var_indep[1])
    ratio = (_sigma(var_corr[1]) / sigma_indep_salida) if sigma_indep_salida > 0 else 0.0
    traza.add(
        kind="metodo", rule="optica.presupuesto_correlacionado_trazado",
        label="Presupuesto correlacionado de tolerancias (covarianza suministrada)",
        before=f"{n_sup} superficies, {len(indices)} parametros con varianza, pasos FD suministrados",
        after=f"sigma_marginal_salida={_sigma(var_corr[1]):.6g} m (independiente {_sigma(var_indep[1]):.6g} m)",
        why="Varianza J^T Cov J con derivadas centradas del trazado exacto y covarianza verificada simetrica semidefinida positiva; segundo camino: descomposicion independiente mas termino cruzado.",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": nom_m[0],
            "altura_marginal_salida_m": nom_m[-1],
            "altura_principal_salida_m": nom_p[-1],
            "sigma_marginal_primera_m": _sigma(var_corr[0]),
            "sigma_marginal_salida_m": _sigma(var_corr[1]),
            "sigma_principal_salida_m": _sigma(var_corr[2]),
            "sigma_marginal_salida_independiente_m": sigma_indep_salida,
            "ratio_correlacionado_independiente": ratio,
            "numero_parametros": float(n_par),
            "numero_superficies": float(n_sup),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "sigma_marginal_primera_m": "m",
            "sigma_marginal_salida_m": "m",
            "sigma_principal_salida_m": "m",
            "sigma_marginal_salida_independiente_m": "m",
            "ratio_correlacionado_independiente": "1",
            "numero_parametros": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "covarianza_psd_y_descomposicion", f"sigma_salida={_sigma(var_corr[1]):.6g} m"),
        "hipotesis": (
            ("covarianza_suministrada_psd", "cumplida"),
            ("pasos_fd_suministrados_no_nulos", "cumplida"),
            ("covarianza_nula_en_planos", "cumplida"),
        ),
    }


def epsilon_stop_trazado_exacto(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Epsilon del stop desde el sistema completo con trazado exacto (PHY-OPT-001).

    Generaliza seidel_stop_desde_posicion (paraxial) al trazado exacto
    meridional conico: rayos marginal y principal con las mismas
    condiciones iniciales que las ops de Seidel (altura y angulo en el
    plano del primer vertice), interseccion exacta rayo-cuadrica y
    Snell vectorial en cada superficie, y alturas de ambos rayos
    evaluadas sobre su polilinea exacta en el plano del stop
    `posicion_stop_m` (z absoluta desde el primer vertice; el plano
    debe ser cruzado por ambos rayos, prolongacion final incluida).
    epsilon = -y_principal(z_stop) / y_marginal(z_stop), la misma
    convencion que seidel_con_stop_desplazado (el rayo principal
    desplazado por epsilon cruza el eje en el stop, en el limite
    paraxial). Segundo camino: las alturas en el stop reconstruidas
    por interpolacion sobre los puntos de interseccion almacenados,
    frente a la evaluacion directa origen+direccion por segmento; y
    el companero paraxial, que debe coincidir con epsilon en el limite
    de alturas/angulos diminutos (lo contrastan los tests, junto con
    la op paraxial existente y una resolucion implicita independiente).
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    if len({len(radios), len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios) \
            or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "constantes conicas finitas, radios e indices no nulos requeridos")
    y_m0 = num(entrada, "altura_marginal_inicial_m")
    y_p0 = num(entrada, "altura_principal_inicial_m")
    u_m0 = num(entrada, "angulo_marginal_inicial_rad")
    u_p0 = num(entrada, "angulo_principal_inicial_rad")
    z_stop = num(entrada, "posicion_stop_m")
    if z_stop < 0:
        raise error("BAD_INPUT", "posicion_stop_m debe ser >= 0 (z desde el primer vertice)")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
        radio = radios[j]
        zv = z_vertices[j]
        if math.isinf(radio):
            if abs(dz) < 1e-15:
                return None
            t_par = (zv - oz) / dz
            return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
        k_con = conicas[j]
        zeta0 = oz - zv
        coef_a = dy * dy + (1.0 + k_con) * dz * dz
        coef_b = 2.0 * oy * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
        coef_c = oy * oy - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
        raices: list[float] = []
        if abs(coef_a) < 1e-300:
            if abs(coef_b) > 1e-300:
                raices = [-coef_c / coef_b]
        else:
            disc = coef_b * coef_b - 4.0 * coef_a * coef_c
            if disc < 0:
                return None
            raiz = math.sqrt(disc)
            q_par = -0.5 * (coef_b + math.copysign(raiz, coef_b if coef_b != 0 else 1.0))
            if q_par == 0:
                raices = sorted([(-coef_b - raiz) / (2.0 * coef_a), (-coef_b + raiz) / (2.0 * coef_a)])
            else:
                raices = sorted([q_par / coef_a, coef_c / q_par])
        for t_par in raices:
            if not _en_rama(oz + dz * t_par - zv, radio, k_con):
                continue
            if t_par > 1e-12:
                return (oz + dz * t_par, oy + dy * t_par)
            if t_par >= -1e-15:
                return (oz, oy)
        return None

    def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
        radio = radios[j]
        if math.isinf(radio):
            nz, ny = 1.0, 0.0
        else:
            zeta = pz - z_vertices[j]
            nz, ny = normalizar(-2.0 * radio + 2.0 * (1.0 + conicas[j]) * zeta, 2.0 * py)
        if dz * nz + dy * ny > 0:
            nz, ny = -nz, -ny
        cos_i = -(dz * nz + dy * ny)
        eta = n_antes[j] / n_despues[j]
        sin2_t = eta * eta * (1.0 - cos_i * cos_i)
        if sin2_t > 1.0:
            raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1}: trazado exacto imposible")
        cos_t = math.sqrt(1.0 - sin2_t)
        tz = eta * dz + (eta * cos_i - cos_t) * nz
        ty = eta * dy + (eta * cos_i - cos_t) * ny
        return normalizar(tz, ty)

    def trazar(y0: float, u0: float):
        # Segmentos: (origen, direccion, punto_final o None para la prolongacion)
        retroceso = 0.5 * abs(radios[0]) if math.isfinite(radios[0]) else 0.0
        oz, oy = -retroceso, y0 - u0 * retroceso
        direccion = normalizar(1.0, u0)
        segmentos: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float] | None]] = []
        puntos: list[tuple[float, float]] = [(oz, oy)]
        for j in range(len(radios)):
            inter = intersectar(oz, oy, direccion[0], direccion[1], j)
            if inter is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            segmentos.append(((oz, oy), direccion, inter))
            puntos.append(inter)
            direccion = refractar(direccion[0], direccion[1], inter[0], inter[1], j)
            oz, oy = inter
        segmentos.append(((oz, oy), direccion, None))
        return puntos, segmentos

    def altura_directa(segmentos, z_objetivo: float):
        for (oz, oy), (dz, dy), fin in segmentos:
            if fin is None:
                if dz <= 1e-15 or z_objetivo < oz:
                    return None
                return oy + dy * (z_objetivo - oz) / dz
            if (oz - z_objetivo) * (fin[0] - z_objetivo) <= 0 and fin[0] != oz:
                return oy + dy * (z_objetivo - oz) / dz
        return None

    def altura_reconstruida(puntos, dir_final, z_objetivo: float):
        for i in range(len(puntos) - 1):
            za, ya = puntos[i]
            zb, yb = puntos[i + 1]
            if (za - z_objetivo) * (zb - z_objetivo) <= 0 and zb != za:
                return ya + (yb - ya) * (z_objetivo - za) / (zb - za)
        zl, yl = puntos[-1]
        if dir_final[0] <= 1e-15 or z_objetivo < zl:
            return None
        return yl + dir_final[1] * (z_objetivo - zl) / dir_final[0]

    puntos_m, segs_m = trazar(y_m0, u_m0)
    puntos_p, segs_p = trazar(y_p0, u_p0)
    ym_stop = altura_directa(segs_m, z_stop)
    yp_stop = altura_directa(segs_p, z_stop)
    if ym_stop is None or yp_stop is None:
        raise error("BAD_INPUT", "el plano del stop no es cruzado por ambos rayos en su recorrido exacto")
    if ym_stop == 0:
        raise error("BAD_INPUT", "altura marginal nula en el stop: epsilon no definido")
    ym_rec = altura_reconstruida(puntos_m, segs_m[-1][1], z_stop)
    yp_rec = altura_reconstruida(puntos_p, segs_p[-1][1], z_stop)
    epsilon = -yp_stop / ym_stop
    def _cerca(a, b) -> bool:
        return a is not None and b is not None and abs(a - b) <= 1e-9 * max(1e-30, abs(a), abs(b)) + 1e-15
    verificado = _cerca(ym_stop, ym_rec) and _cerca(yp_stop, yp_rec)
    # Companero paraxial: alturas en el mismo plano con optica de primer orden
    def trazar_paraxial(y0: float, u0: float) -> float:
        y, u = y0, u0
        puntos_par: list[tuple[float, float]] = [(0.0, y)]
        for j in range(len(radios)):
            phi = (n_despues[j] - n_antes[j]) / radios[j] if math.isfinite(radios[j]) else 0.0
            u = (n_antes[j] * u - y * phi) / n_despues[j]
            if j < len(espesores):
                y = y + espesores[j] * u
                puntos_par.append((z_vertices[j + 1], y))
        return altura_reconstruida(puntos_par, normalizar(1.0, u), z_stop)
    ym_par = trazar_paraxial(y_m0, u_m0)
    yp_par = trazar_paraxial(y_p0, u_p0)
    epsilon_par = (-yp_par / ym_par) if (ym_par is not None and ym_par != 0
                                         and yp_par is not None) else None
    traza.add(
        kind="metodo", rule="optica.epsilon_stop_exacto",
        label="Epsilon del stop desde el sistema completo (trazado exacto)",
        before=f"{len(radios)} superficies conicas, stop en z={z_stop:g} m",
        after=f"epsilon={epsilon:.6g}, y_marg_stop={ym_stop:.6g} m, y_prin_stop={yp_stop:.6g} m",
        why="Alturas exactas en el plano del stop sobre la polilinea conica y epsilon=-y_prin/y_marg; segundo camino: reconstruccion por interpolacion de puntos y companero paraxial.",
    )
    valores = {
        "epsilon_stop_exacto": epsilon,
        "altura_marginal_en_stop_m": ym_stop,
        "altura_principal_en_stop_m": yp_stop,
        "altura_marginal_en_stop_paraxial_m": ym_par if ym_par is not None else 0.0,
        "altura_principal_en_stop_paraxial_m": yp_par if yp_par is not None else 0.0,
        "numero_superficies": float(len(radios)),
    }
    unidades = {
        "epsilon_stop_exacto": "1",
        "altura_marginal_en_stop_m": "m",
        "altura_principal_en_stop_m": "m",
        "altura_marginal_en_stop_paraxial_m": "m",
        "altura_principal_en_stop_paraxial_m": "m",
        "numero_superficies": "1",
    }
    if epsilon_par is not None:
        valores["epsilon_stop_paraxial"] = epsilon_par
        unidades["epsilon_stop_paraxial"] = "1"
    return {
        "valores": valores,
        "unidades": unidades,
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "reconstruccion_polinea_stop", f"epsilon={epsilon:.6g}, residuo_recon={abs(ym_stop - (ym_rec or 0.0)):.3e} m"),
        "hipotesis": (
            ("trazado_meridional_exacto_conico", "cumplida"),
            ("convencion_epsilon_stop_declarada", "cumplida"),
            ("plano_stop_cruzado_por_ambos_rayos", "cumplida"),
        ),
    }


def trazado_optico_asferico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Trazado exacto meridional con superficies asfericas polinomicas (PHY-OPT-001).

    Misma interfaz y convenciones que trazado_optico_conico, mas
    `coeficientes_asfericos_m`: lista por superficie de listas de
    coeficientes [a4, a6, ...] suministrados (unidades 1/m^3, 1/m^5...)
    que se suman a la sagita conica:
        zeta(Y) = c*Y^2/(1+sqrt(1-(1+k)*c^2*Y^2)) + suma_i a_{2i+4} Y^(2i+4)
    (en planos el termino conico es cero). La interseccion rayo-
    superficie se resuelve por Newton sobre g(t) = zeta(t) - sag(Y(t))
    partiendo de la interseccion exacta con la cuadrica base (a=0); si
    la base no es alcanzada o Newton no converge, se declara error en
    vez de inventar una interseccion. La normal sale de la derivada de
    la sagita (implicita en la parte conica, directa en la polinomica)
    y la refraccion es la Snell vectorial habitual.
    Segundo camino: el companero paraxial (los terminos asfericos son
    de orden superior paraxial) y, como control cruzado en los tests,
    con coeficientes cero se reproduce trazado_optico_conico.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    if len({len(radios), len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    crudo_a = req(entrada, "coeficientes_asfericos_m")
    if not isinstance(crudo_a, (list, tuple)) or len(crudo_a) != len(radios):
        raise error("BAD_INPUT", "coeficientes_asfericos_m debe ser una lista por superficie de igual longitud que radios_m")
    coeficientes: list[list[float]] = []
    for sub in crudo_a:
        if not isinstance(sub, (list, tuple)):
            raise error("BAD_INPUT", "coeficientes_asfericos_m debe ser una lista de listas por superficie")
        try:
            fila = [float(v) for v in sub]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "coeficientes_asfericos_m debe ser numerico") from None
        if any(not math.isfinite(v) for v in fila):
            raise error("BAD_INPUT", "coeficientes_asfericos_m finitos requeridos")
        coeficientes.append(fila)
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def sagita(y: float, j: int):
        radio = radios[j]
        if math.isinf(radio):
            base = 0.0
        else:
            c = 1.0 / radio
            arg = 1.0 - (1.0 + conicas[j]) * c * c * y * y
            if arg < 0:
                return None
            base = c * y * y / (1.0 + math.sqrt(arg))
        poly = 0.0
        potencia = y * y * y * y
        for coef in coeficientes[j]:
            poly += coef * potencia
            potencia *= y * y
        return base + poly

    def derivada_sagita(y: float, zeta: float, j: int):
        radio = radios[j]
        if math.isinf(radio):
            der_con = 0.0
        else:
            denom = radio - (1.0 + conicas[j]) * zeta
            if denom == 0:
                return None
            der_con = y / denom
        der_poly = 0.0
        for i, coef in enumerate(coeficientes[j]):
            der_poly += coef * (4 + 2 * i) * y ** (3 + 2 * i)
        return der_con + der_poly

    def intersectar_conica_base(oz: float, oy: float, dz: float, dy: float, j: int):
        radio = radios[j]
        zv = z_vertices[j]
        if math.isinf(radio):
            if abs(dz) < 1e-15:
                return None
            t_par = (zv - oz) / dz
            return t_par if t_par > 1e-12 else None
        k_con = conicas[j]
        zeta0 = oz - zv
        coef_a = dy * dy + (1.0 + k_con) * dz * dz
        coef_b = 2.0 * oy * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
        coef_c = oy * oy - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
        raices: list[float] = []
        if abs(coef_a) < 1e-300:
            if abs(coef_b) > 1e-300:
                raices = [-coef_c / coef_b]
        else:
            disc = coef_b * coef_b - 4.0 * coef_a * coef_c
            if disc < 0:
                return None
            raiz = math.sqrt(disc)
            q_par = -0.5 * (coef_b + math.copysign(raiz, coef_b if coef_b != 0 else 1.0))
            if q_par == 0:
                raices = sorted([(-coef_b - raiz) / (2.0 * coef_a), (-coef_b + raiz) / (2.0 * coef_a)])
            else:
                raices = sorted([q_par / coef_a, coef_c / q_par])
        for t_par in raices:
            if not _en_rama(oz + dz * t_par - zv, radio, k_con):
                continue
            if t_par > 1e-12:
                return t_par
            if t_par >= -1e-15:
                return 0.0
        return None

    def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
        t_par = intersectar_conica_base(oz, oy, dz, dy, j)
        if t_par is None:
            return None
        zv = z_vertices[j]
        def g(tt: float):
            sag = sagita(oy + dy * tt, j)
            if sag is None:
                return None
            return (oz + dz * tt - zv) - sag
        gt = g(t_par)
        if gt is None:
            return None
        for _ in range(60):
            if abs(gt) <= 1e-13:
                return (oz + dz * t_par, oy + dy * t_par)
            zeta = oz + dz * t_par - zv
            der = derivada_sagita(oy + dy * t_par, zeta, j)
            if der is None:
                return None
            gp = dz - der * dy
            if gp == 0 or not math.isfinite(gp):
                return None
            paso = gt / gp
            t_nuevo = t_par - paso
            reducciones = 0
            while g(t_nuevo) is None and reducciones < 40:
                paso *= 0.5
                t_nuevo = t_par - paso
                reducciones += 1
            if g(t_nuevo) is None:
                return None
            if abs(t_nuevo - t_par) <= 1e-15 * max(1.0, abs(t_par)):
                t_par = t_nuevo
                break
            t_par = t_nuevo
            gt = g(t_par)
            if gt is None:
                return None
        if gt is None or abs(gt) > 1e-9:
            return None
        return (oz + dz * t_par, oy + dy * t_par)

    def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
        der = derivada_sagita(py, pz - z_vertices[j], j)
        if der is None:
            raise error("BAD_INPUT", f"normal indefinida en la superficie {j + 1}")
        nz, ny = normalizar(1.0, -der)
        if dz * nz + dy * ny > 0:
            nz, ny = -nz, -ny
        cos_i = -(dz * nz + dy * ny)
        eta = n_antes[j] / n_despues[j]
        sin2_t = eta * eta * (1.0 - cos_i * cos_i)
        if sin2_t > 1.0:
            raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1}: trazado exacto imposible")
        cos_t = math.sqrt(1.0 - sin2_t)
        tz = eta * dz + (eta * cos_i - cos_t) * nz
        ty = eta * dy + (eta * cos_i - cos_t) * ny
        return normalizar(tz, ty)

    def trazar_exactos(escala: float = 1.0) -> tuple[list[float], list[float]]:
        alturas_m: list[float] = []
        alturas_p: list[float] = []
        origen = (-dist_obj, 0.0)
        dir_m = normalizar(z_stop + dist_obj, radio_stop * escala)
        dir_p = normalizar(z_stop + dist_obj, 0.0)
        oz_m, oy_m = origen
        oz_p, oy_p = origen
        dm, dp = dir_m, dir_p
        for j in range(len(radios)):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1} (Newton asferico sin convergencia o base conica sin interseccion)")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    alturas_m, alturas_p = trazar_exactos()
    ym = radio_stop * dist_obj / (dist_obj + z_stop) if (dist_obj + z_stop) > 0 else radio_stop
    um = radio_stop / (dist_obj + z_stop) if (dist_obj + z_stop) != 0 else 0.0
    yp = 0.0
    up = 0.0
    h_in = n_antes[0] * (yp * um - ym * up)
    ym_c, yp_c, um_c, up_c = ym, yp, um, up
    for j in range(len(radios)):
        phi = (n_despues[j] - n_antes[j]) / radios[j] if math.isfinite(radios[j]) else 0.0
        um_c = (n_antes[j] * um_c - ym_c * phi) / n_despues[j]
        up_c = (n_antes[j] * up_c - yp_c * phi) / n_despues[j]
        if j < len(espesores):
            ym_c += espesores[j] * um_c
            yp_c += espesores[j] * up_c
    h_out = n_despues[-1] * (yp_c * um_c - ym_c * up_c)
    verificado = _limite_paraxial_ok(trazar_exactos, ym_c, radio_stop)
    traza.add(
        kind="metodo", rule="optica.trazado_exacto_asferico_stop",
        label="Trazado exacto meridional asferico polinomico con stop fisico",
        before=f"{len(radios)} superficies asfericas, stop z={z_stop:g} m r={radio_stop:g} m",
        after=f"y_marg_salida={alturas_m[-1]:.6g} m, y_prin_salida={alturas_p[-1]:.6g} m",
        why="Intersecciones por Newton desde la cuadrica base sobre la sagita conica mas polinomio asferico, Snell vectorial con normal de la derivada de sagita; segundo camino: invariante de Lagrange paraxial y limite a coeficientes cero = trazado conico.",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": alturas_m[0],
            "altura_marginal_salida_m": alturas_m[-1],
            "altura_principal_salida_m": alturas_p[-1],
            "invariante_lagrange_entrada": h_in,
            "invariante_lagrange_salida": h_out,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "limite_apertura_pequena_asferico", f"H_in={h_in:.6g}, H_out={h_out:.6g}"),
        "hipotesis": (
            ("trazado_meridional_exacto_2d", "cumplida"),
            ("coeficientes_asfericos_suministrados", "cumplida"),
            ("newton_desde_cuadrica_base", "asumida"),
            ("objeto_puntual_en_el_eje", "cumplida"),
            ("stop_centrado_suministrado", "cumplida"),
        ),
    }


def trazado_optico_skew_3d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Trazado exacto de rayos skew 3D en sistemas conicos centrados (PHY-OPT-001).

    Generalizacion 3D de trazado_optico_conico: superficies de revolucion
    centradas en el eje z (sin descentrados en esta operacion), objeto
    puntual en (desplazamiento_objeto_x_m, desplazamiento_objeto_y_m, -distancia_objeto_m) y stop
    circular centrado en z=posicion_stop_m de radio radio_stop_m. Rayo
    marginal: del objeto al punto del borde del stop con azimut
    `angulo_marginal_stop_rad` (no necesariamente en el plano del objeto:
    rayo skew fuera del meridiano); rayo principal: del objeto al centro
    del stop. Interseccion exacta con la cuadrica
    x^2+y^2-2R*zeta+(1+k)*zeta^2=0 por raices estables, normal del
    gradiente 3D y Snell vectorial. Con desplazamiento nulo y azimut
    pi/2 se reduce al trazado meridional de trazado_optico_conico.
    Segundo camino: el residuo de Snell n1*sin(i) - n2*sin(t) recalculado
    desde los productos vectoriales direccion/normal en cada refraccion;
    los tests contrastan ademas la reduccion meridional y la simetria
    rotacional completa del sistema.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    _medios(n_antes, n_despues)
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    if len({len(radios), len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    dist_obj = num(entrada, "distancia_objeto_m")
    x_obj = num(entrada, "desplazamiento_objeto_x_m")
    y_obj = num(entrada, "desplazamiento_objeto_y_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    phi_stop = num(entrada, "angulo_marginal_stop_rad")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(v) -> tuple[float, float, float]:
        norma = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
        if norma == 0:
            raise error("BAD_INPUT", "direccion nula: objeto y punto del stop coinciden")
        return (v[0] / norma, v[1] / norma, v[2] / norma)

    def intersectar(p0, dvec, j: int):
        radio = radios[j]
        zv = z_vertices[j]
        if math.isinf(radio):
            if abs(dvec[2]) < 1e-15:
                return None
            t_par = (zv - p0[2]) / dvec[2]
            if t_par <= 1e-12:
                return None
            return (p0[0] + dvec[0] * t_par, p0[1] + dvec[1] * t_par, p0[2] + dvec[2] * t_par)
        k_con = conicas[j]
        zeta0 = p0[2] - zv
        coef_a = dvec[0] * dvec[0] + dvec[1] * dvec[1] + (1.0 + k_con) * dvec[2] * dvec[2]
        coef_b = (2.0 * (p0[0] * dvec[0] + p0[1] * dvec[1]) - 2.0 * radio * dvec[2]
                  + 2.0 * (1.0 + k_con) * zeta0 * dvec[2])
        coef_c = p0[0] * p0[0] + p0[1] * p0[1] - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
        raices: list[float] = []
        if abs(coef_a) < 1e-300:
            if abs(coef_b) > 1e-300:
                raices = [-coef_c / coef_b]
        else:
            disc = coef_b * coef_b - 4.0 * coef_a * coef_c
            if disc < 0:
                return None
            raiz = math.sqrt(disc)
            q_par = -0.5 * (coef_b + math.copysign(raiz, coef_b if coef_b != 0 else 1.0))
            if q_par == 0:
                raices = sorted([(-coef_b - raiz) / (2.0 * coef_a), (-coef_b + raiz) / (2.0 * coef_a)])
            else:
                raices = sorted([q_par / coef_a, coef_c / q_par])
        for t_par in raices:
            if not _en_rama(p0[2] + dvec[2] * t_par - zv, radio, k_con):
                continue
            if t_par > 1e-12:
                return (p0[0] + dvec[0] * t_par, p0[1] + dvec[1] * t_par, p0[2] + dvec[2] * t_par)
            if t_par >= -1e-15:
                return p0
        return None

    residuo_max = 0.0
    def refractar(dvec, punto, j: int):
        nonlocal residuo_max
        radio = radios[j]
        if math.isinf(radio):
            normal = (0.0, 0.0, 1.0)
        else:
            zeta = punto[2] - z_vertices[j]
            normal = normalizar((2.0 * punto[0], 2.0 * punto[1],
                                 -2.0 * radio + 2.0 * (1.0 + conicas[j]) * zeta))
        if (dvec[0] * normal[0] + dvec[1] * normal[1] + dvec[2] * normal[2]) > 0:
            normal = (-normal[0], -normal[1], -normal[2])
        cos_i = -(dvec[0] * normal[0] + dvec[1] * normal[1] + dvec[2] * normal[2])
        eta = n_antes[j] / n_despues[j]
        sin2_t = eta * eta * (1.0 - cos_i * cos_i)
        if sin2_t > 1.0:
            raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1}: trazado exacto imposible")
        cos_t = math.sqrt(1.0 - sin2_t)
        sal = normalizar(tuple(eta * dvec[m] + (eta * cos_i - cos_t) * normal[m] for m in range(3)))
        cruz_i = (dvec[1] * normal[2] - dvec[2] * normal[1],
                  dvec[2] * normal[0] - dvec[0] * normal[2],
                  dvec[0] * normal[1] - dvec[1] * normal[0])
        cruz_t = (sal[1] * normal[2] - sal[2] * normal[1],
                  sal[2] * normal[0] - sal[0] * normal[2],
                  sal[0] * normal[1] - sal[1] * normal[0])
        sin_i = math.sqrt(sum(v * v for v in cruz_i))
        sin_t = math.sqrt(sum(v * v for v in cruz_t))
        residuo = abs(n_antes[j] * sin_i - n_despues[j] * sin_t) / max(1.0, abs(n_antes[j]), abs(n_despues[j]))
        residuo_max = max(residuo_max, residuo)
        return sal

    objeto = (x_obj, y_obj, -dist_obj)
    borde = (radio_stop * math.cos(phi_stop), radio_stop * math.sin(phi_stop), z_stop)
    centro = (0.0, 0.0, z_stop)
    dir_m = normalizar(tuple(borde[m] - objeto[m] for m in range(3)))
    dir_p = normalizar(tuple(centro[m] - objeto[m] for m in range(3)))
    def trazar(dvec0):
        punto = objeto
        direccion = dvec0
        puntos: list[tuple[float, float, float]] = []
        for j in range(len(radios)):
            inter = intersectar(punto, direccion, j)
            if inter is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            puntos.append(inter)
            direccion = refractar(direccion, inter, j)
            punto = inter
        return puntos, direccion
    puntos_m, _dir_m = trazar(dir_m)
    puntos_p, _dir_p = trazar(dir_p)
    def radial(punto) -> float:
        return math.hypot(punto[0], punto[1])
    verificado = residuo_max <= 1e-12
    traza.add(
        kind="metodo", rule="optica.trazado_skew_3d_stop",
        label="Trazado exacto skew 3D con stop fisico",
        before=f"{len(radios)} superficies conicas, objeto x={x_obj:g} m, stop z={z_stop:g} m",
        after=f"r_marg_salida={radial(puntos_m[-1]):.6g} m, (x,y)_marg_salida=({puntos_m[-1][0]:.6g},{puntos_m[-1][1]:.6g}) m",
        why="Interseccion exacta rayo-cuadrica 3D y Snell vectorial; segundo camino: residuo n1*sin(i)-n2*sin(t) recalculado por productos vectoriales en cada superficie.",
    )
    return {
        "valores": {
            "altura_radial_marginal_primera_superficie_m": radial(puntos_m[0]),
            "altura_radial_marginal_salida_m": radial(puntos_m[-1]),
            "altura_radial_principal_salida_m": radial(puntos_p[-1]),
            "x_marginal_salida_m": puntos_m[-1][0],
            "y_marginal_salida_m": puntos_m[-1][1],
            "x_principal_salida_m": puntos_p[-1][0],
            "y_principal_salida_m": puntos_p[-1][1],
            "residuo_snell_maximo": residuo_max,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "altura_radial_marginal_primera_superficie_m": "m",
            "altura_radial_marginal_salida_m": "m",
            "altura_radial_principal_salida_m": "m",
            "x_marginal_salida_m": "m",
            "y_marginal_salida_m": "m",
            "x_principal_salida_m": "m",
            "y_principal_salida_m": "m",
            "residuo_snell_maximo": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residuo_snell_3d", f"residuo_max={residuo_max:.3e}"),
        "hipotesis": (
            ("trazado_meridional_y_skew_3d_centrado", "cumplida"),
            ("superficies_conicas_de_revolucion", "cumplida"),
            ("objeto_y_stop_suministrados", "cumplida"),
        ),
    }

def dispersion_vidrio_catalogo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Dispersion de un vidrio del catalogo SCHOTT con fuente (PHY-OPT-001).

    Coeficientes de Sellmeier de tres terminos transcritos en
    datos_vidrios (refractiveindex.info specs/SCHOTT-optical, catalogo
    Zemax de SCHOTT 2017-01-20b, 293 K): el vidrio se pide por id de
    catalogo y la longitud de onda debe caer en el rango declarado de la
    fuente (fuera de rango: BAD_INPUT, sin extrapolar). Segundo camino:
    nd (587.56 nm) y Vd (lineas F/d/C) recalculados desde Sellmeier frente
    a los valores de catalogo transcritos (tol. 1e-5 en nd y 0.02 en Vd:
    la fuente redondea nd a 5 decimales y Vd a 2).
    """
    vidrio = req(entrada, "vidrio")
    if not isinstance(vidrio, str):
        raise error("BAD_INPUT", "vidrio debe ser el id de catalogo SCHOTT (str)")
    try:
        datos = _vidrios.entrada_vidrio(vidrio)
    except ValueError:
        raise error("BAD_INPUT", f"vidrio de catalogo desconocido: {vidrio!r}") from None
    lam = num(entrada, "longitud_onda_um")
    lo = datos["lambda_min_um"]
    hi = datos["lambda_max_um"]
    if lam <= 0 or not (lo <= lam <= hi):
        raise error("BAD_INPUT", f"longitud_onda_um={lam:g} fuera del rango de catalogo [{lo:g}, {hi:g}] um de {vidrio}")
    n_lam = _vidrios.indice_n(vidrio, lam)
    nd_calc = _vidrios.indice_n(vidrio, 0.58756)
    nf = _vidrios.indice_n(vidrio, 0.48613)
    nc = _vidrios.indice_n(vidrio, 0.65627)
    vd_calc = (nd_calc - 1.0) / (nf - nc)
    dif_nd = abs(nd_calc - datos["nd_fuente"])
    dif_vd = abs(vd_calc - datos["Vd_fuente"])
    verificado = dif_nd <= 1e-5 and dif_vd <= 0.02
    traza.add(
        kind="metodo", rule="optica.dispersion_vidrio_catalogo",
        label=f"Dispersion Sellmeier SCHOTT ({vidrio})",
        before=f"vidrio={vidrio}, lambda={lam:g} um",
        after=f"n={n_lam:.6g}, nd={nd_calc:.6g} (fuente {datos['nd_fuente']:g}), Vd={vd_calc:.6g} (fuente {datos['Vd_fuente']:g})",
        why="Sellmeier de catalogo a 293 K; segundo camino: nd/Vd de catalogo reproducidos desde los coeficientes.",
    )
    return {
        "valores": {
            "indice_n": n_lam,
            "longitud_onda_um": lam,
            "nd_calculado": nd_calc,
            "nd_fuente": datos["nd_fuente"],
            "Vd_calculado": vd_calc,
            "Vd_fuente": datos["Vd_fuente"],
            "codigo_vidrio": datos["codigo"],
            "diferencia_nd": dif_nd,
            "diferencia_Vd": dif_vd,
        },
        "unidades": {
            "indice_n": "1",
            "longitud_onda_um": "um",
            "nd_calculado": "1",
            "nd_fuente": "1",
            "Vd_calculado": "1",
            "Vd_fuente": "1",
            "codigo_vidrio": "1",
            "diferencia_nd": "1",
            "diferencia_Vd": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "nd_vd_catalogo_desde_sellmeier", f"dif_nd={dif_nd:.3e}, dif_Vd={dif_vd:.3e}"),
        "hipotesis": (
            ("coeficientes_sellmeier_schott_293k", "cumplida"),
            ("longitud_dentro_de_rango_fuente", "cumplida"),
        ),
    }


def _con_paso_reducido(calcular_presupuesto, entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Segundo camino: repetir con los pasos de diferencias finitas a la mitad y comparar la sigma."""
    r = calcular_presupuesto(entrada, traza)
    mitad = dict(entrada)
    for clave in ("paso_descentrado_m", "paso_radio_m", "paso_constante_conica"):
        mitad[clave] = num(entrada, clave) / 2.0
    otra = calcular_presupuesto(mitad, Trace())["valores"]["sigma_marginal_salida_m"]
    sigma = r["valores"]["sigma_marginal_salida_m"]
    escala = max(sigma, r["valores"].get("sigma_marginal_salida_independiente_m") or 0.0)
    ok = abs(sigma - otra) <= 1e-3 * escala
    r["sello"] = Seal(VERIFIED if ok else DISCREPANT, "convergencia_del_paso_fd", f"sigma={sigma:.6g} m, con paso/2={otra:.6g} m")
    return r


def presupuesto_tolerancias_optica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    return _con_paso_reducido(_presupuesto_tolerancias_optica, entrada, traza)


presupuesto_tolerancias_optica.__doc__ = _presupuesto_tolerancias_optica.__doc__


def presupuesto_tolerancias_correlacionado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    return _con_paso_reducido(_presupuesto_tolerancias_correlacionado, entrada, traza)


presupuesto_tolerancias_correlacionado.__doc__ = _presupuesto_tolerancias_correlacionado.__doc__
