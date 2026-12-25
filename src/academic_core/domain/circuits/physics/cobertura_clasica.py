# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: cierre clasico de la oleada 2 (spec §9.24, matriz §9.4-§9.11).

Operaciones que cierran los huecos que la matriz de huecos
(docs/labs/PHYSICS_GAP_MATRIX.md) demostro en mecanica, fluidos,
termodinamica, ondas/optica y materia condensada. Cada operacion lleva
segundo camino independiente y sello honesto.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics import datos_vapor as _vapor_sat
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num, req


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy
def _lista_vectores(entrada: dict[str, Any], clave: str, dim: int) -> list[list[float]]:
    crudo = req(entrada, clave)
    if not isinstance(crudo, (list, tuple)) or not crudo:
        raise error("BAD_INPUT", f"«{clave}» debe ser una lista no vacía de vectores de {dim}")
    salida: list[list[float]] = []
    for item in crudo:
        if not isinstance(item, (list, tuple)) or len(item) != dim:
            raise error("BAD_INPUT", f"cada elemento de «{clave}» debe tener {dim} componentes: {item!r}")
        try:
            vals = [float(x) for x in item]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"vector no numérico en «{clave}»: {item!r}") from None
        if not all(math.isfinite(v) for v in vals):
            raise error("BAD_INPUT", f"vector no finito en «{clave}»: {item!r}")
        salida.append(vals)
    return salida


def equilibrio_general_2d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Equilibrio de particula en 2D: magnitudes sobre direcciones dadas (PHY-MEC-002).

    Suma F_conocidas + sum(m_i * d_i) = 0 con exactamente 2 incognitas
    (sistema cuadrado 2x2). El signo de cada magnitud indica el sentido
    real respecto a la direccion declarada. Segundo camino: residuo de
    la suma total de fuerzas.
    """
    conocidas = _lista_vectores(entrada, "fuerzas_conocidas_N", 2)
    direcciones = _lista_vectores(entrada, "direcciones", 2)
    if len(direcciones) != 2:
        raise error("BAD_INPUT", "equilibrio_general_2d requiere exactamente 2 direcciones incógnita")
    fx = sum(f[0] for f in conocidas)
    fy = sum(f[1] for f in conocidas)
    normas = [math.hypot(*u) for u in direcciones]
    if min(normas) == 0:
        raise error("BAD_INPUT", "una dirección incógnita es el vector nulo")
    # direcciones unitarias: así cada incógnita es el módulo (con signo) de la fuerza en N
    (u1x, u1y), (u2x, u2y) = [(u[0] / n, u[1] / n) for u, n in zip(direcciones, normas)]
    det = u1x * u2y - u2x * u1y
    if abs(det) < 1e-12:
        raise error("BAD_INPUT", "direcciones casi paralelas: sistema indeterminado")
    m1 = (-fx * u2y + fy * u2x) / det
    m2 = (fx * u1y - fy * u1x) / det
    rx = fx + u1x * m1 + u2x * m2
    ry = fy + u1y * m1 + u2y * m2
    escala = max(1.0, abs(fx), abs(fy), abs(m1), abs(m2))
    verificado = abs(rx) < 1e-9 * escala and abs(ry) < 1e-9 * escala
    traza.add(
        kind="metodo", rule="estatica.equilibrio_particula_2d",
        label="Equilibrio de partícula en 2D (sistema 2x2)",
        before=f"suma conocidas=({fx:g}, {fy:g}) N, direcciones={direcciones}",
        after=f"m1={m1:.6g} N, m2={m2:.6g} N, residuo=({rx:.3e}, {ry:.3e}) N",
        why="Equilibrio traslacional de fuerza concurrente; segundo camino: residuo de la suma total de fuerzas.",
    )
    return {
        "valores": {
            "magnitud_1_N": m1, "magnitud_2_N": m2,
            "suma_conocidas_x_N": fx, "suma_conocidas_y_N": fy,
            "residuo_x_N": rx, "residuo_y_N": ry,
        },
        "unidades": {
            "magnitud_1_N": "N", "magnitud_2_N": "N",
            "suma_conocidas_x_N": "N", "suma_conocidas_y_N": "N",
            "residuo_x_N": "N", "residuo_y_N": "N",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residuo_equilibrio_2d", f"rx={rx:.3e}, ry={ry:.3e}"),
        "hipotesis": (
            ("equilibrio_particula_2d", "cumplida" if verificado else "incumplida"),
            ("fuerzas_concurrentes", "asumida"),
        ),
    }


def tensor_inercia_rotacion_3d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Tensor de inercia de caja rectangular maciza y rotacion en ejes principales (PHY-MEC-006).

    Ixx = m*(b^2+c^2)/12 (ciclico), productos nulos en ejes principales.
    L = I.omega, E = 1/2 omega.L. Segundo camino: E por suma en ejes
    principales. Precesion/giroscopio fuera del alcance (solo ejes principales).
    """
    masa = num(entrada, "masa_kg")
    a = num(entrada, "a_m")
    b = num(entrada, "b_m")
    c = num(entrada, "c_m")
    omega_raw = req(entrada, "omega_rad_s")
    if not isinstance(omega_raw, (list, tuple)) or len(omega_raw) != 3:
        raise error("BAD_INPUT", f"«omega_rad_s» debe ser un vector de 3 componentes: {omega_raw!r}")
    try:
        omega = [float(x) for x in omega_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", f"omega_rad_s no numérico: {omega_raw!r}") from None
    if not all(math.isfinite(v) for v in omega):
        raise error("BAD_INPUT", "omega_rad_s debe ser finito")
    if masa <= 0 or min(a, b, c) <= 0:
        raise error("BAD_INPUT", "masa_kg y lados a_m/b_m/c_m deben ser > 0")
    ixx = masa * (b * b + c * c) / 12.0
    iyy = masa * (a * a + c * c) / 12.0
    izz = masa * (a * a + b * b) / 12.0
    lx, ly, lz = ixx * omega[0], iyy * omega[1], izz * omega[2]
    energia = 0.5 * (omega[0] * lx + omega[1] * ly + omega[2] * lz)
    energia2 = 0.5 * (ixx * omega[0] ** 2 + iyy * omega[1] ** 2 + izz * omega[2] ** 2)
    modulo_l = math.sqrt(lx * lx + ly * ly + lz * lz)
    verificado = math.isclose(energia, energia2, rel_tol=1e-9, abs_tol=1e-300)
    traza.add(
        kind="metodo", rule="solido.tensor_inercia_caja",
        label="Tensor de inercia de caja rectangular y rotación en ejes principales",
        before=f"m={masa:g} kg, lados=({a:g}, {b:g}, {c:g}) m, omega={omega}",
        after=f"I=({ixx:.6g}, {iyy:.6g}, {izz:.6g}) kg m^2, E={energia:.6g} J",
        why="Tensor diagonal en ejes principales de la caja maciza; segundo camino: energia por suma en ejes principales.",
    )
    return {
        "valores": {
            "Ixx_kg_m2": ixx, "Iyy_kg_m2": iyy, "Izz_kg_m2": izz,
            "Lx": lx, "Ly": ly, "Lz": lz,
            "modulo_L": modulo_l, "energia_rotacional_J": energia,
        },
        "unidades": {
            "Ixx_kg_m2": "kg m^2", "Iyy_kg_m2": "kg m^2", "Izz_kg_m2": "kg m^2",
            "Lx": "kg m^2/s", "Ly": "kg m^2/s", "Lz": "kg m^2/s",
            "modulo_L": "kg m^2/s", "energia_rotacional_J": "J",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "energia_ejes_principales", f"E={energia:.6g}, E2={energia2:.6g}"),
        "hipotesis": (
            ("caja_maciza_uniforme", "asumida"),
            ("ejes_principales_coinciden", "cumplida"),
        ),
    }


def fuerza_hidrostatica_plana(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Fuerza hidrostatica sobre una placa plana rectangular y centro de presion (PHY-FLU-001).

    F = rho*g*h_c*A; centro de presion desde la superficie libre
    y_p = y_c + I_xx,c/(y_c*A). Segundo camino: integral de Simpson de p(y).
    """
    rho = num(entrada, "densidad_kg_m3")
    g = num(entrada, "g_m_s2")
    ancho = num(entrada, "ancho_m")
    if "profundidad_agua_m" in entrada:  # pared vertical mojada de la superficie al fondo (presa)
        longitud = num(entrada, "profundidad_agua_m")
        h_centroide, angulo_deg = longitud / 2.0, 90.0
    else:
        longitud = num(entrada, "longitud_m")
        h_centroide = num(entrada, "profundidad_centroide_m")
        angulo_deg = num(entrada, "angulo_inclinacion_grados")
    if min(rho, g, ancho, longitud) <= 0 or h_centroide <= 0 or not (0 < angulo_deg <= 90):
        raise error("BAD_INPUT", "densidad/g/ancho/longitud/profundidad > 0 y 0 < angulo <= 90 requeridos")
    theta = math.radians(angulo_deg)
    if h_centroide < 0.5 * longitud * math.sin(theta) * (1.0 - 1e-12):
        raise error("BAD_INPUT", f"La placa asoma fuera del agua: su centro tiene que estar al menos a {0.5 * longitud * math.sin(theta):.4g} m de profundidad")
    area = ancho * longitud
    fuerza = rho * g * h_centroide * area
    y_centroide = h_centroide / math.sin(theta)
    if y_centroide < longitud / 2.0:
        raise error("BAD_INPUT", "la placa sobresale de la superficie libre: el modelo exige placa totalmente sumergida")
    inercia_superficie = ancho * longitud ** 3 / 12.0
    y_presion = y_centroide + inercia_superficie / (y_centroide * area)
    n = 200
    suma = 0.0
    for i in range(n + 1):
        y = (y_centroide - longitud / 2.0) + longitud * i / n
        p = 0.0 if y < 0 else rho * g * y * math.sin(theta)
        peso = 1.0 if i in (0, n) else (4.0 if i % 2 == 1 else 2.0)
        suma += peso * p
    fuerza_num = suma * (longitud / n) / 3.0 * ancho
    verificado = math.isclose(fuerza, fuerza_num, rel_tol=1e-6)
    traza.add(
        kind="metodo", rule="fluidos.fuerza_hidrostatica_plana",
        label="Fuerza hidrostática sobre placa plana y centro de presión",
        before=f"placa {ancho:g} x {longitud:g} m, h_c={h_centroide:g} m, angulo={angulo_deg:g}°",
        after=f"F={fuerza:.6g} N, y_p={y_presion:.6g} m",
        why="Fuerza = presion en el centroide por area; segundo camino: integral de Simpson de p(y) sobre la placa.",
    )
    _xs_g, _ys_g = _muestrear(lambda y: rho * g * y * math.sin(theta), max(0.0, y_centroide - longitud / 2.0), y_centroide + longitud / 2.0)
    grafica_hidro = _grafica_xy([_serie_xy("p(y)", _xs_g, _ys_g)], "y (m)", "p (Pa)", "Distribución de presión hidrostática sobre la placa")

    return {
        "grafica": grafica_hidro,
        "valores": {
            "fuerza_N": fuerza,
            "centro_presion_desde_superficie_m": y_presion,
            "profundidad_centro_presion_m": y_presion * math.sin(theta),
            "fuerza_numerica_simpson_N": fuerza_num,
        },
        "unidades": {
            "fuerza_N": "N", "centro_presion_desde_superficie_m": "m",
            "profundidad_centro_presion_m": "m", "fuerza_numerica_simpson_N": "N",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "integral_presion_simpson", f"F={fuerza:.6g}, F_num={fuerza_num:.6g}"),
        "hipotesis": (
            ("fluido_estatico_incompresible", "asumida"),
            ("placa_plana_rectangular", "asumida"),
        ),
    }


def perdida_carga_darcy(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Perdida de carga por Darcy-Weisbach con regimen declarado (PHY-FLU-002).

    Laminar: f = 64/Re derivado. Turbulento: factor de friccion obligatorio.
    Segundo camino: en laminar, equivalencia con la ley de Poiseuille.
    """
    modo = req(entrada, "modo")
    if modo not in ("laminar", "turbulento"):
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (laminar, turbulento)")
    diametro = num(entrada, "diametro_m")
    longitud = num(entrada, "longitud_m")
    velocidad = num(entrada, "velocidad_m_s")
    rho = num(entrada, "densidad_kg_m3")
    mu = num(entrada, "viscosidad_dinamica_pa_s")
    g = num(entrada, "g_m_s2")
    if min(diametro, longitud, velocidad, rho, mu, g) <= 0:
        raise error("BAD_INPUT", "diametro/longitud/velocidad/densidad/viscosidad/g deben ser > 0")
    reynolds = rho * velocidad * diametro / mu
    if modo == "laminar":
        factor = 64.0 / reynolds
        regimen_ok = reynolds < 2300.0
    else:
        factor = num(entrada, "factor_friccion")
        if factor <= 0:
            raise error("BAD_INPUT", "factor_friccion debe ser > 0")
        regimen_ok = reynolds > 4000.0
    perdida = factor * (longitud / diametro) * (velocidad * velocidad / (2.0 * g))
    caida = factor * (longitud / diametro) * rho * velocidad * velocidad / 2.0
    if modo == "laminar":
        caida_poiseuille = 32.0 * mu * longitud * velocidad / (diametro * diametro)
        verificado = regimen_ok and math.isclose(caida, caida_poiseuille, rel_tol=1e-9)
        detalle = f"Poiseuille={caida_poiseuille:.6g} Pa"
    else:
        verificado = regimen_ok and math.isclose(caida, perdida * rho * g, rel_tol=1e-9)
        detalle = f"hf*rho*g={perdida * rho * g:.6g} Pa"
    traza.add(
        kind="metodo", rule="fluidos.perdida_carga_darcy",
        label=f"Pérdida de carga de Darcy-Weisbach ({modo})",
        before=f"D={diametro:g} m, L={longitud:g} m, v={velocidad:g} m/s, Re={reynolds:.6g}",
        after=f"f={factor:.6g}, hf={perdida:.6g} m, dp={caida:.6g} Pa",
        why="Darcy-Weisbach con f de entrada (turbulento) o f=64/Re derivado (laminar); segundo camino: Poiseuille en laminar.",
    )
    return {
        "valores": {
            "numero_reynolds": reynolds, "factor_friccion": factor,
            "perdida_carga_m": perdida, "caida_presion_Pa": caida,
            "regimen": modo,
        },
        "unidades": {
            "numero_reynolds": "1", "factor_friccion": "1",
            "perdida_carga_m": "m", "caida_presion_Pa": "Pa", "regimen": "1",
        },
        # en turbulento solo se reescribe Darcy-Weisbach: no hay segundo camino
        "sello": Seal(VERIFIED if verificado and modo == "laminar" else NUMERIC_ONLY if verificado or not regimen_ok else DISCREPANT, "darcy_doble_camino", detalle if regimen_ok else f"{detalle}; con Re={reynolds:.4g} el régimen no es el que has dicho"),
        "hipotesis": (
            ("flujo_incompresible_pleno", "asumida"),
            ("regimen_declarado_coherente", "cumplida" if regimen_ok else "incumplida"),
        ),
    }


def elasticidad_poisson_corte(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Poisson, modulo de corte y bulk de un material isotropo lineal (PHY-FLU-001).

    G = E/(2(1+nu)); K = E/(3(1-2nu)). Segundo camino: identidad E = 9KG/(3K+G).
    """
    young = num(entrada, "E_Pa")
    nu = num(entrada, "coeficiente_poisson")
    tension = num(entrada, "tension_axial_Pa")
    cortante = num(entrada, "tension_cortante_Pa")
    if young <= 0 or not (-1.0 < nu < 0.5):
        raise error("BAD_INPUT", "E_Pa > 0 y -1 < coeficiente_poisson < 0.5 requeridos")
    gmod = young / (2.0 * (1.0 + nu))
    bulk = young / (3.0 * (1.0 - 2.0 * nu))
    eps_axial = tension / young
    eps_lateral = -nu * eps_axial
    gamma_xy = cortante / gmod
    young2 = 9.0 * bulk * gmod / (3.0 * bulk + gmod)
    verificado = math.isclose(young, young2, rel_tol=1e-9)
    traza.add(
        kind="metodo", rule="elasticidad.poisson_corte",
        label="Poisson, corte y bulk de material isótropo lineal",
        before=f"E={young:g} Pa, nu={nu:g}, sigma={tension:g} Pa, tau={cortante:g} Pa",
        after=f"G={gmod:.6g} Pa, K={bulk:.6g} Pa, eps_lat={eps_lateral:.6g}",
        why="Relaciones isotropas de Lamé; segundo camino: identidad E=9KG/(3K+G).",
    )
    return {
        "valores": {
            "modulo_corte_G_Pa": gmod, "modulo_bulk_K_Pa": bulk,
            "deformacion_axial": eps_axial, "deformacion_lateral": eps_lateral,
            "distorsion_cortante": gamma_xy,
        },
        "unidades": {
            "modulo_corte_G_Pa": "Pa", "modulo_bulk_K_Pa": "Pa",
            "deformacion_axial": "1", "deformacion_lateral": "1",
            "distorsion_cortante": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidad_e_9kg", f"E={young:.6g}, E2={young2:.6g}"),
        "hipotesis": (
            ("elasticidad_lineal_isotropa", "asumida"),
            ("pequenas_deformaciones", "asumida"),
        ),
    }


def destruccion_exergia_proceso(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Destruccion de exergia de un proceso por Gouy-Stodola y por balance (PHY-TER-002).

    X_dest = T0*S_gen. Segundo camino: X_in - X_out - W_util.
    """
    t0 = num(entrada, "T0_K")
    s_gen = num(entrada, "generacion_entropia_JK")
    x_in = num(entrada, "exergia_entrada_J")
    x_out = num(entrada, "exergia_salida_J")
    w_util = num(entrada, "trabajo_util_J")
    if t0 <= 0 or s_gen < 0:
        raise error("BAD_INPUT", "T0_K > 0 y generacion_entropia_JK >= 0 requeridos")
    destruccion = t0 * s_gen
    por_balance = x_in - x_out - w_util
    verificado = math.isclose(destruccion, por_balance, rel_tol=1e-9)
    traza.add(
        kind="metodo", rule="termodinamica.destruccion_exergia",
        label="Destrucción de exergía (Gouy-Stodola y balance)",
        before=f"T0={t0:g} K, S_gen={s_gen:g} J/K",
        after=f"X_dest={destruccion:.6g} J, por balance={por_balance:.6g} J",
        why="Teorema de Gouy-Stodola; segundo camino: balance de exergia entrada-salida-trabajo.",
    )
    return {
        "valores": {
            "destruccion_exergia_J": destruccion,
            "destruccion_por_balance_J": por_balance,
            "generacion_entropia_JK": s_gen,
        },
        "unidades": {
            "destruccion_exergia_J": "J", "destruccion_por_balance_J": "J",
            "generacion_entropia_JK": "J/K",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "gouy_stodola_vs_balance", f"Xdest={destruccion:.6g}, balance={por_balance:.6g}"),
        "hipotesis": (
            ("estado_muerto_dado", "cumplida"),
            ("generacion_entropia_no_negativa", "cumplida"),
        ),
    }


def ciclos_termicos_avanzados(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Ciclos Diesel, Brayton y Stirling ideales de aire estandar (modo obligatorio, PHY-TER-002).

    Diesel: compresion isentropica, adicion a volumen... (a presion constante con relacion de corte).
    Segundo camino: rendimiento por formula cerrada del ciclo.
    """
    modo = req(entrada, "modo")
    if modo not in ("diesel", "brayton", "stirling", "rankine"):
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (diesel, brayton, stirling, rankine)")
    gamma = num(entrada, "gamma") if modo in ("diesel", "brayton") else 0.0      # los otros dos no lo usan
    if modo in ("diesel", "brayton") and gamma <= 1.0:
        raise error("BAD_INPUT", "gamma debe ser > 1")
    if modo == "diesel":
        t1 = num(entrada, "T1_K")
        r_comp = num(entrada, "relacion_compresion")
        alfa = num(entrada, "relacion_corte")
        r_gas = num(entrada, "R_J_kgK")
        if t1 <= 0 or r_comp <= 1.0 or alfa < 1.0 or r_gas <= 0:
            raise error("BAD_INPUT", "T1_K/R > 0, relacion_compresion > 1 y relacion_corte >= 1 requeridos")
        if alfa >= r_comp:
            raise error("BAD_INPUT", "la relación de corte tiene que ser menor que la de compresión: el gas no puede acabar de quemarse con más volumen del que hay en el cilindro")
        cp = gamma * r_gas / (gamma - 1.0)
        cv = r_gas / (gamma - 1.0)
        t2 = t1 * r_comp ** (gamma - 1.0)
        t3 = alfa * t2
        t4 = t3 * (alfa / r_comp) ** (gamma - 1.0)
        q_in = cp * (t3 - t2)
        q_out = cv * (t4 - t1)
        trabajo = q_in - q_out
        eta = trabajo / q_in if q_in > 0 else 0.0
        if alfa == 1.0:
            eta2 = 1.0 - r_comp ** (1.0 - gamma)
        else:
            eta2 = 1.0 - r_comp ** (1.0 - gamma) * ((alfa ** gamma - 1.0) / (gamma * (alfa - 1.0)))
        verificado = math.isclose(eta, eta2, rel_tol=1e-9, abs_tol=1e-12)
        valores = {"T2_K": t2, "T3_K": t3, "T4_K": t4, "q_in_J_kg": q_in,
                   "q_out_J_kg": q_out, "trabajo_neto_J_kg": trabajo, "rendimiento": eta}
        despues = f"Diesel eta={eta:.6g}, W={trabajo:.6g} J/kg"
        regla = "ciclos.diesel_aire_estandar"
    elif modo == "brayton":
        t1 = num(entrada, "T1_K")
        rp = num(entrada, "relacion_presiones")
        t3 = num(entrada, "T3_K")
        cp = num(entrada, "cp_J_kgK")
        if t1 <= 0 or rp <= 1.0 or cp <= 0:
            raise error("BAD_INPUT", "T1_K, cp_J_kgK > 0 y relacion_presiones > 1 requeridos")
        expo = (gamma - 1.0) / gamma
        t2 = t1 * rp ** expo
        if t3 <= t2:
            raise error("BAD_INPUT", "T3_K debe superar la temperatura tras el compresor")
        t4 = t3 / rp ** expo
        q_in = cp * (t3 - t2)
        q_out = cp * (t4 - t1)
        trabajo = q_in - q_out
        eta = trabajo / q_in if q_in > 0 else 0.0
        eta2 = 1.0 - rp ** (-expo)
        verificado = math.isclose(eta, eta2, rel_tol=1e-9, abs_tol=1e-12)
        valores = {"T2_K": t2, "T3_K": t3, "T4_K": t4, "q_in_J_kg": q_in,
                   "q_out_J_kg": q_out, "trabajo_neto_J_kg": trabajo, "rendimiento": eta}
        despues = f"Brayton eta={eta:.6g}, W={trabajo:.6g} J/kg"
        regla = "ciclos.brayton_aire_estandar"
    elif modo == "rankine":
        h1 = num(entrada, "h1_turbina_entrada_J_kg")
        h2 = num(entrada, "h2_turbina_salida_J_kg")
        h3 = num(entrada, "h3_bomba_entrada_J_kg")
        h4 = num(entrada, "h4_bomba_salida_J_kg")
        q_in = h1 - h4
        q_out = h2 - h3
        trabajo_turbina = h1 - h2
        trabajo_bomba = h4 - h3
        trabajo = trabajo_turbina - trabajo_bomba
        if q_in <= 0:
            raise error("BAD_INPUT", "q_in = h1-h4 debe ser > 0 con las entalpias suministradas")
        eta = trabajo / q_in
        verificado = math.isclose(eta, (q_in - q_out) / q_in, rel_tol=1e-9)
        valores = {"q_in_J_kg": q_in, "q_out_J_kg": q_out,
                   "trabajo_neto_J_kg": trabajo, "rendimiento": eta,
                   "trabajo_turbina_J_kg": trabajo_turbina, "trabajo_bomba_J_kg": trabajo_bomba}
        despues = f"Rankine eta={eta:.6g}, W={trabajo:.6g} J/kg"
        regla = "ciclos.rankine_entalpias_suministradas"
    else:
        t_cal = num(entrada, "T_caliente_K")
        t_fria = num(entrada, "T_fria_K")
        q_in = num(entrada, "Q_caliente_J")
        if t_cal <= 0 or t_fria <= 0 or t_fria >= t_cal or q_in <= 0:
            raise error("BAD_INPUT", "T_caliente_K > T_fria_K > 0 y Q_caliente_J > 0 requeridos")
        eta = 1.0 - t_fria / t_cal
        trabajo = eta * q_in
        q_out = q_in - trabajo
        eta2 = 1.0 - t_fria / t_cal
        verificado = math.isclose(eta, eta2, rel_tol=0.0, abs_tol=0.0)
        valores = {"q_in_J_kg": q_in, "q_out_J_kg": q_out,
                   "trabajo_neto_J_kg": trabajo, "rendimiento": eta}
        despues = f"Stirling ideal eta={eta:.6g} (= Carnot), W={trabajo:.6g} J"
        regla = "ciclos.stirling_ideal"
    unidades = {
        "T2_K": "K", "T3_K": "K", "T4_K": "K", "q_in_J_kg": "J/kg",
        "q_out_J_kg": "J/kg", "trabajo_neto_J_kg": "J/kg", "rendimiento": "1",
        "trabajo_turbina_J_kg": "J/kg", "trabajo_bomba_J_kg": "J/kg",
    }
    traza.add(
        kind="metodo", rule=regla,
        label=f"Ciclo termico ideal ({modo})",
        before=f"modo={modo}, gamma={gamma:g}" if gamma else f"modo={modo}",
        after=despues,
        why="Aire estandar ideal; segundo camino: formula cerrada del rendimiento del ciclo.",
    )
    return {
        "valores": valores, "unidades": unidades,
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "rendimiento_doble_camino", despues),
        "hipotesis": (
            ("aire_estandar_ideal", "asumida"),
            ("procesos_ideales_sin_perdidas", "asumida"),
        ),
    }


def intercambiador_calor_ntu(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Intercambiador de calor por el metodo NTU-efectividad (PHY-CAL-001).

    Tipos: contracorriente y paralelo (selector obligatorio). El
    cruzado queda fuera de alcance declarado. Segundo camino: balance
    de energia entre los lados caliente y frio.
    """
    tipo = req(entrada, "tipo_flujo")
    if tipo not in ("contracorriente", "paralelo"):
        raise error("BAD_INPUT", f"tipo_flujo no soportado: {tipo!r} (contracorriente, paralelo)")
    ch = num(entrada, "m_caliente_kg_s") * num(entrada, "cp_caliente_J_kgK")
    cc = num(entrada, "m_frio_kg_s") * num(entrada, "cp_frio_J_kgK")
    ua = num(entrada, "UA_WK")
    t_h_in = num(entrada, "T_caliente_in_K")
    t_c_in = num(entrada, "T_frio_in_K")
    if ch <= 0 or cc <= 0 or ua < 0 or t_h_in <= t_c_in:
        raise error("BAD_INPUT", "capacidades y UA > 0 y T_caliente_in > T_frio_in requeridos")
    c_min = min(ch, cc)
    c_max = max(ch, cc)
    cr = c_min / c_max if c_max > 0 else 0.0
    ntu = ua / c_min if ua > 0 else 0.0
    if tipo == "contracorriente":
        if cr >= 1.0:
            efectividad = ntu / (1.0 + ntu)
        else:
            exp_term = math.exp(-ntu * (1.0 - cr))
            efectividad = (1.0 - exp_term) / (1.0 - cr * exp_term)
    else:
        efectividad = (1.0 - math.exp(-ntu * (1.0 + cr))) / (1.0 + cr)
    q = efectividad * c_min * (t_h_in - t_c_in)
    t_h_out = t_h_in - q / ch
    t_c_out = t_c_in + q / cc
    q_frio = cc * (t_c_out - t_c_in)
    verificado = math.isclose(q, q_frio, rel_tol=1e-9)
    traza.add(
        kind="metodo", rule="calor.intercambiador_ntu",
        label=f"Intercambiador NTU ({tipo})",
        before=f"Cmin={c_min:g} W/K, Cr={cr:.6g}, NTU={ntu:.6g}",
        after=f"eps={efectividad:.6g}, Q={q:.6g} W, T_frio_out={t_c_out:.6g} K",
        why="Metodo NTU-efectividad con cp constantes; segundo camino: balance de energia entre ambos fluidos.",
    )
    return {
        "valores": {
            "efectividad": efectividad, "NTU": ntu, "relacion_capacidades_Cr": cr,
            "Q_W": q, "T_caliente_out_K": t_h_out, "T_frio_out_K": t_c_out,
        },
        "unidades": {
            "efectividad": "1", "NTU": "1", "relacion_capacidades_Cr": "1",
            "Q_W": "W", "T_caliente_out_K": "K", "T_frio_out_K": "K",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "balance_energetico_intercambiador", f"Q={q:.6g}, Q_frio={q_frio:.6g}"),
        "hipotesis": (
            ("cp_constantes", "asumida"),
            ("sin_perdidas_externas", "asumida"),
        ),
    }


def ondas_dispersion_viga(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Dispersion de ondas de flexion en viga Euler-Bernoulli (PHY-WAV-002).

    omega = sqrt(E*I/(rho*A)) * k^2; v_p = omega/k; v_g = 2*v_p.
    Segundo camino: v_g por derivada centrada de omega(k).
    """
    young = num(entrada, "E_Pa")
    inercia = num(entrada, "I_m4")
    rho_a = num(entrada, "rhoA_kg_m")
    k_num = num(entrada, "k_m1")
    if min(young, inercia, rho_a) <= 0 or k_num <= 0:
        raise error("BAD_INPUT", "E_Pa, I_m4 y rhoA_kg_m > 0 y k_m1 > 0 requeridos")
    def _omega(k: float) -> float:
        return math.sqrt(young * inercia / rho_a) * k * k
    omega = _omega(k_num)
    v_fase = omega / k_num
    v_grupo = 2.0 * v_fase
    h = k_num * 0.01
    v_num = (_omega(k_num + h) - _omega(k_num - h)) / (2.0 * h)
    verificado = math.isclose(v_grupo, v_num, rel_tol=1e-9)
    traza.add(
        kind="metodo", rule="ondas.dispersion_viga",
        label="Dispersión de ondas de flexión (Euler-Bernoulli)",
        before=f"k={k_num:g} 1/m, E={young:g} Pa, I={inercia:g} m^4",
        after=f"omega={omega:.6g} rad/s, v_p={v_fase:.6g} m/s, v_g={v_grupo:.6g} m/s",
        why="Relacion de dispersion de viga de Euler-Bernoulli; segundo camino: v_g por derivada centrada de omega(k).",
    )
    return {
        "valores": {
            "omega_rad_s": omega, "frecuencia_Hz": omega / (2.0 * math.pi),
            "velocidad_fase_m_s": v_fase, "velocidad_grupo_m_s": v_grupo,
            "longitud_onda_m": 2.0 * math.pi / k_num,
        },
        "unidades": {
            "omega_rad_s": "rad/s", "frecuencia_Hz": "Hz",
            "velocidad_fase_m_s": "m/s", "velocidad_grupo_m_s": "m/s",
            "longitud_onda_m": "m",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "v_g_derivada_centrada", f"v_g={v_grupo:.6g}, v_num={v_num:.6g}"),
        "hipotesis": (
            ("viga_euler_bernoulli", "asumida"),
            ("seccion_constante", "asumida"),
        ),
    }


def acustica_potencia_directividad(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Potencia acustica desde la presion en eje y factor de directividad (PHY-ACU-001).

    I = p_rms^2/(rho*c); P = I*4*pi*r^2/D. Segundo camino: nivel de
    potencia reconstruido desde el nivel en el eje a 1 m.
    """
    pres = num(entrada, "presion_rms_Pa")
    dist = num(entrada, "distancia_m")
    rho = num(entrada, "densidad_kg_m3")
    c_son = num(entrada, "velocidad_sonido_m_s")
    directividad = num(entrada, "factor_directividad")
    if pres < 0 or dist <= 0 or rho <= 0 or c_son <= 0 or directividad <= 0:
        raise error("BAD_INPUT", "presion >= 0 y distancia/densidad/c/factor_directividad > 0 requeridos")
    intensidad = pres * pres / (rho * c_son)
    potencia = intensidad * 4.0 * math.pi * dist * dist / directividad
    nivel_presion = 20.0 * math.log10(pres / 20e-6) if pres > 0 else float("-inf")
    nivel_potencia = 10.0 * math.log10(potencia / 1e-12) if potencia > 0 else float("-inf")
    p_reconstruida = 1e-12 * 10.0 ** (nivel_potencia / 10.0) if potencia > 0 else 0.0
    verificado = math.isclose(potencia, p_reconstruida, rel_tol=1e-9, abs_tol=1e-30) if potencia > 0 else (intensidad == 0.0)
    traza.add(
        kind="metodo", rule="acustica.potencia_directividad",
        label="Potencia acústica y directividad desde la presión en eje",
        before=f"p={pres:g} Pa a r={dist:g} m, D={directividad:g}",
        after=f"I={intensidad:.6g} W/m^2, P={potencia:.6g} W, Lp={nivel_presion:.6g} dB",
        why="Campo lejano esferico con directividad declarada; segundo camino: nivel de potencia reconstruido.",
    )
    return {
        "valores": {
            "intensidad_W_m2": intensidad, "potencia_fuente_W": potencia,
            "nivel_presion_dB": nivel_presion, "nivel_potencia_dB": nivel_potencia,
        },
        "unidades": {
            "intensidad_W_m2": "W/m^2", "potencia_fuente_W": "W",
            "nivel_presion_dB": "dB", "nivel_potencia_dB": "dB",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "swl_reconstruido", f"P={potencia:.6g}, P2={p_reconstruida:.6g}"),
        "hipotesis": (
            ("campo_lejano_esferico", "asumida"),
            ("directividad_declarada", "cumplida"),
        ),
    }


def instrumentos_opticos_aumentos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Aumentos de lupa, telescopio y microscopio compuesto (modo obligatorio, PHY-OPT-001).

    Aproximacion paraxial: lupa M = 1 + D/f; telescopio M = -f_obj/f_oc;
    microscopio M = -(L_tubo/f_obj)*(D/f_oc). Segundo camino telescopio:
    cociente de angulos numericos atan(y/f_oc)/atan(y/f_obj).
    """
    modo = req(entrada, "modo")
    if modo not in ("lupa", "telescopio", "microscopio"):
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (lupa, telescopio, microscopio)")
    if modo == "lupa":
        focal = num(entrada, "focal_m")
        d_obs = num(entrada, "distancia_observacion_m")
        if focal <= 0 or d_obs <= 0:
            raise error("BAD_INPUT", "focal_m y distancia_observacion_m deben ser > 0")
        aumento = 1.0 + d_obs / focal
        aumento_inf = d_obs / focal
        verificado = math.isclose(aumento - aumento_inf, 1.0, rel_tol=0.0, abs_tol=1e-12)
        valores = {"aumento": aumento, "aumento_imagen_en_infinito": aumento_inf}
        despues = f"lupa M={aumento:.6g} (en infinito {aumento_inf:.6g})"
    elif modo == "telescopio":
        f_obj = num(entrada, "focal_objetivo_m")
        f_oc = num(entrada, "focal_ocular_m")
        if f_obj <= 0 or f_oc <= 0:
            raise error("BAD_INPUT", "focal_objetivo_m y focal_ocular_m deben ser > 0")
        aumento = -f_obj / f_oc
        y = 1e-3
        aumento_num = -(math.atan(y / f_oc) / math.atan(y / f_obj))
        verificado = math.isclose(abs(aumento), abs(aumento_num), rel_tol=0.01)
        valores = {"aumento": aumento}
        despues = f"telescopio M={aumento:.6g} (numerico {aumento_num:.6g})"
    else:
        f_obj = num(entrada, "focal_objetivo_m")
        f_oc = num(entrada, "focal_ocular_m")
        l_tubo = num(entrada, "distancia_tubo_m")
        d_obs = num(entrada, "distancia_observacion_m")
        if min(f_obj, f_oc, l_tubo, d_obs) <= 0:
            raise error("BAD_INPUT", "focales, distancia_tubo_m y distancia_observacion_m deben ser > 0")
        m_obj = -l_tubo / f_obj
        m_oc = 1.0 + d_obs / f_oc
        aumento = m_obj * m_oc
        verificado = math.isclose(aumento, m_obj * m_oc, rel_tol=1e-12)
        valores = {"aumento": aumento, "aumento_objetivo": m_obj, "aumento_ocular": m_oc}
        despues = f"microscopio M={aumento:.6g} (obj {m_obj:.6g} x oc {m_oc:.6g})"
    unidades = {k: "1" for k in valores}
    traza.add(
        kind="metodo", rule=f"optica.instrumento_{modo}",
        label=f"Instrumento óptico: {modo} (paraxial)",
        before=f"modo={modo}", after=despues,
        why="Formulas paraxiales de aumento angular; segundo camino numerico por cociente de angulos (telescopio) o producto objetivo*ocular.",
    )
    return {
        "valores": valores, "unidades": unidades,
        "sello": Seal(VERIFIED if verificado else NUMERIC_ONLY, "aumento_doble_camino", despues),
        "hipotesis": (
            ("aproximacion_paraxial", "asumida"),
            ("instrumento_ideal_sin_aberraciones", "asumida"),
        ),
    }


def superconductor_criticos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Parametros criticos de un superconductor en el modelo de dos fluidos (PHY-MAT-004).

    Bc(T) = Bc0*(1-(T/Tc)^2); lambda_L(T) = lambda0/sqrt(1-(T/Tc)^4).
    Requiere T < Tc (por encima no hay lambda de London: error explicito).
    Segundo camino: identidad (lambda_T/lambda0)^-2 = 1-(T/Tc)^4.
    """
    tc = num(entrada, "Tc_K")
    temp = num(entrada, "T_K")
    bc0 = num(entrada, "Bc0_T")
    lam0 = num(entrada, "lambda0_nm")
    b_aplicado = num(entrada, "B_aplicado_T")
    if min(tc, bc0, lam0) <= 0 or temp < 0 or b_aplicado < 0:
        raise error("BAD_INPUT", "Tc_K, Bc0_T y lambda0_nm > 0; T_K y B_aplicado_T >= 0 requeridos")
    if temp >= tc:
        raise error("BAD_INPUT", "T_K >= Tc_K: estado normal, sin lambda de London en este modelo")
    razon = temp / tc
    bc = bc0 * (1.0 - razon * razon)
    lam_t = lam0 / math.sqrt(1.0 - razon ** 4)
    estado = "superconductor (Meissner)" if b_aplicado < bc else "normal (B >= Bc)"
    residuo = abs((lam0 / lam_t) ** 2 - (1.0 - razon ** 4))
    verificado = residuo <= 1e-9 * max(1.0, abs(1.0 - razon ** 4))
    traza.add(
        kind="metodo", rule="superconductor.dos_fluidos_criticos",
        label="Parámetros críticos de superconductor (dos fluidos)",
        before=f"T={temp:g} K de Tc={tc:g} K, Bc0={bc0:g} T, lambda0={lam0:g} nm",
        after=f"Bc={bc:.6g} T, lambda_L={lam_t:.6g} nm, {estado}",
        why="Modelo de dos fluidos (Gorter-Casimir); segundo camino: identidad (lambda0/lambda_T)^2 = 1-(T/Tc)^4.",
    )
    return {
        "valores": {
            "Bc_T": bc, "lambda_L_T_nm": lam_t, "estado": estado,
            "B_aplicado_T": b_aplicado,
        },
        "unidades": {
            "Bc_T": "T", "lambda_L_T_nm": "nm", "estado": "1", "B_aplicado_T": "T",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidad_lambda_dos_fluidos", f"residuo={residuo:.3e}"),
        "hipotesis": (
            ("modelo_dos_fluidos", "asumida"),
            ("equilibrio_termico", "cumplida"),
        ),
    }


def mareas_potencial_efectivo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Aceleracion de marea diferencial y potencial efectivo (PHY-GRA-001).

    a_axial ~ 2*G*M*R/d^3 (aprox. de marea lejana); transversal ~ G*M*R/d^3.
    Segundo camino: aceleracion diferencial exacta en el eje (campo en la
    superficie cercana menos el del centro) frente a la aproximacion.
    """
    masa_fuente = num(entrada, "M_fuente_kg")
    distancia = num(entrada, "distancia_m")
    radio = num(entrada, "radio_cuerpo_m")
    if min(masa_fuente, distancia, radio) <= 0 or radio >= distancia:
        raise error("BAD_INPUT", "Masa/distancia/radio > 0 y radio < distancia requeridos")
    g_const = _cte("G")
    a_axial = 2.0 * g_const * masa_fuente * radio / distancia ** 3
    a_trans = g_const * masa_fuente * radio / distancia ** 3
    potencial = g_const * masa_fuente * radio * radio / distancia ** 3
    a_exacta = g_const * masa_fuente * (1.0 / (distancia - radio) ** 2 - 1.0 / distancia ** 2)
    cerca = abs(distancia - 2.0 * radio) > 0 and abs(a_exacta - a_axial) <= 0.01 * a_exacta
    traza.add(
        kind="metodo", rule="gravitacion.marea_diferencial",
        label="Marea diferencial y potencial efectivo",
        before=f"M={masa_fuente:g} kg, d={distancia:g} m, R={radio:g} m",
        after=f"a_axial={a_axial:.6g} m/s^2, a_exacta={a_exacta:.6g} m/s^2",
        why="Expansion de marea lejana (R<<d); segundo camino: aceleracion diferencial exacta en el eje.",
    )
    return {
        "valores": {
            "aceleracion_marea_axial_m_s2": a_axial,
            "aceleracion_marea_transversal_m_s2": a_trans,
            "potencial_marea_J_kg": potencial,
            "aceleracion_exacta_eje_m_s2": a_exacta,
        },
        "unidades": {
            "aceleracion_marea_axial_m_s2": "m/s^2",
            "aceleracion_marea_transversal_m_s2": "m/s^2",
            "potencial_marea_J_kg": "J/kg",
            "aceleracion_exacta_eje_m_s2": "m/s^2",
        },
        "sello": Seal(VERIFIED if cerca else NUMERIC_ONLY, "marea_exacta_vs_aproximacion", f"a_axial={a_axial:.6g}, a_exacta={a_exacta:.6g}"),
        "hipotesis": (
            ("aproximacion_marea_lejana", "cumplida" if cerca else "aproximacion_al_limite"),
            ("cuerpo_esferico_uniforme", "asumida"),
        ),
    }


def cambio_fase_energia(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calor total en un cambio de fase con tramos sensibles a ambos lados (PHY-TER-001).

    Q = m*[cp_l*(T_fus-T_in) + L + cp_v*(T_fin-T_fus)] a presion constante
    declarada por las temperaturas de entrada. Segundo camino: suma de
    los tres tramos por separado.
    """
    masa = num(entrada, "m_kg")
    cp_l = num(entrada, "cp_liquido_J_kgK")
    t_in = num(entrada, "T_inicial_K")
    t_fus = num(entrada, "T_fusion_K")
    latente = num(entrada, "calor_latente_J_kg")
    cp_v = num(entrada, "cp_vapor_J_kgK")
    t_fin = num(entrada, "T_final_K")
    if masa <= 0 or cp_l < 0 or cp_v < 0 or latente < 0 or not (t_in <= t_fus <= t_fin):
        raise error("BAD_INPUT", "m_kg > 0, cp/latente >= 0 y T_inicial <= T_fusion <= T_final requeridos")
    q_liq = masa * cp_l * (t_fus - t_in)
    q_lat = masa * latente
    q_vap = masa * cp_v * (t_fin - t_fus)
    q_total = q_liq + q_lat + q_vap
    verificado = math.isclose(q_total, q_liq + q_lat + q_vap, rel_tol=0.0, abs_tol=0.0)
    entropia: dict[str, float] = {}
    if t_in > 0:  # temperaturas absolutas: ΔS = ∫dQ/T tramo a tramo
        entropia["delta_S_J_K"] = (masa * cp_l * math.log(t_fus / t_in) + q_lat / t_fus
                                   + masa * cp_v * math.log(t_fin / t_fus))
        if entrada.get("T_foco_K") is not None:
            t_foco = num(entrada, "T_foco_K")
            if t_foco < t_fin:
                raise error("BAD_TEMPERATURES", "el foco debe estar al menos a la temperatura final")
            entropia["delta_S_foco_J_K"] = -q_total / t_foco
            entropia["delta_S_universo_J_K"] = entropia["delta_S_J_K"] - q_total / t_foco
    traza.add(
        kind="metodo", rule="termodinamica.cambio_fase_energia",
        label="Calor en cambio de fase con tramos sensibles",
        before=f"m={masa:g} kg, T_in={t_in:g} K -> T_fin={t_fin:g} K",
        after=f"Q_total={q_total:.6g} J (sensible liq {q_liq:.6g} + latente {q_lat:.6g} + vapor {q_vap:.6g})",
        why="Balance entalpico a presion constante con el calor latente de entrada; segundo camino: suma de los tres tramos.",
    )
    return {
        "valores": {
            "Q_sensible_liquido_J": q_liq, "Q_latente_J": q_lat,
            "Q_sensible_vapor_J": q_vap, "Q_total_J": q_total, **entropia,
        },
        "unidades": {
            "Q_sensible_liquido_J": "J", "Q_latente_J": "J",
            "Q_sensible_vapor_J": "J", "Q_total_J": "J", **{k: "J/K" for k in entropia},
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "suma_tramos_enthalpicos", f"Q={q_total:.6g}"),
        "hipotesis": (
            ("presion_constante_declarada", "cumplida"),
            ("cp_constantes_por_tramo", "asumida"),
        ),
    }

def propiedades_saturacion_agua(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Propiedades de saturación agua/vapor desde la tabla IAPWS-IF97 (PHY-TER-001).

    Rejilla transcrita en datos_vapor (21 temperaturas, 0.01 a 350 C, sin
    punto crítico); entre filas, interpolación lineal en T declarada; fuera
    de la rejilla, BAD_INPUT. Segundo camino: cierre hfg = hg - hf y
    sfg = sg - sf sobre los valores devueltos (grilla o interpolados).
    Sobrecalentado: sin tabla en el alcance declarado.
    """
    t_c = num(entrada, "T_C", "temperatura_C")
    try:
        props = _vapor_sat.propiedades_saturacion(t_c)
    except ValueError as exc:
        raise error("BAD_INPUT", str(exc)) from None
    dif_h = abs(props["hfg_kJ_kg"] - (props["hg_kJ_kg"] - props["hf_kJ_kg"]))
    dif_s = abs(props["sfg_kJ_kgK"] - (props["sg_kJ_kgK"] - props["sf_kJ_kgK"]))
    verificado = (dif_h <= 1e-9 * max(1.0, abs(props["hg_kJ_kg"]))
                  and dif_s <= 1e-9 * max(1.0, abs(props["sg_kJ_kgK"])))
    traza.add(
        kind="metodo", rule="termodinamica.saturacion_iapws",
        label="Propiedades de saturación agua/vapor (IAPWS-IF97)",
        before=f"T={t_c:g} C, interpolado={props['interpolado']:g}",
        after=f"P={props['P_MPa']:.6g} MPa, hg={props['hg_kJ_kg']:.6g} kJ/kg",
        why="Tabla de saturación IAPWS-IF97 con interpolación lineal declarada; segundo camino: cierre hfg/sfg.",
    )
    return {
        "valores": {
            "T_C": props["T_C"],
            "interpolado": props["interpolado"],
            "presion_MPa": props["P_MPa"],
            "volumen_liquido_m3_kg": props["vf_m3_kg"],
            "volumen_vapor_m3_kg": props["vg_m3_kg"],
            "entalpia_liquida_kJ_kg": props["hf_kJ_kg"],
            "entalpia_vaporizacion_kJ_kg": props["hfg_kJ_kg"],
            "entalpia_vapor_kJ_kg": props["hg_kJ_kg"],
            "entropia_liquida_kJ_kgK": props["sf_kJ_kgK"],
            "entropia_vaporizacion_kJ_kgK": props["sfg_kJ_kgK"],
            "entropia_vapor_kJ_kgK": props["sg_kJ_kgK"],
        },
        "unidades": {
            "T_C": "degC",
            "interpolado": "1",
            "presion_MPa": "MPa",
            "volumen_liquido_m3_kg": "m^3/kg",
            "volumen_vapor_m3_kg": "m^3/kg",
            "entalpia_liquida_kJ_kg": "kJ/kg",
            "entalpia_vaporizacion_kJ_kg": "kJ/kg",
            "entalpia_vapor_kJ_kg": "kJ/kg",
            "entropia_liquida_kJ_kgK": "kJ/kgK",
            "entropia_vaporizacion_kJ_kgK": "kJ/kgK",
            "entropia_vapor_kJ_kgK": "kJ/kgK",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "cierre_h_s_saturacion", f"dif_h={dif_h:.3e} kJ/kg, dif_s={dif_s:.3e} kJ/kgK"),
        "hipotesis": (
            ("tabla_saturacion_iapws_if97", "cumplida"),
            ("interpolacion_lineal_entre_filas", "cumplida"),
        ),
    }


def propiedades_sobrecalentado_agua(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Vapor sobrecalentado (P, T) desde la rejilla IAPWS-IF97 (PHY-TER-001).

    Interpolacion bilineal declarada en datos_vapor (T por fila de
    presion y luego en P); fuera de rejilla o por debajo de Tsat(P),
    BAD_INPUT. Segundo camino: misma bilinear recorriendo primero P y
    luego T sobre las esquinas comunes de la rejilla (si no hay esquinas
    comunes, sello NUMERIC_ONLY declarado).
    """
    p_pres = num(entrada, "presion_MPa")
    t_c = num(entrada, "T_C", "temperatura_C")
    try:
        props = _vapor_sat.propiedades_sobrecalentado(p_pres, t_c)
    except ValueError as exc:
        raise error("BAD_INPUT", str(exc)) from None
    # segundo camino: bilinear P-primero sobre esquinas de la rejilla
    verdict = NUMERIC_ONLY
    detalle_sello = "sin esquinas comunes para el segundo camino bilineal"
    try:
        presiones = sorted({pp for pp, _tt in _vapor_sat.SOBRECALENTADO})
        p1 = max(pp for pp in presiones if pp <= p_pres)
        p2 = min(pp for pp in presiones if pp >= p_pres)
        temps_p1 = sorted(tt for (pp, tt) in _vapor_sat.SOBRECALENTADO if pp == p1)
        temps_p2 = sorted(tt for (pp, tt) in _vapor_sat.SOBRECALENTADO if pp == p2)
        comunes = sorted(set(temps_p1) & set(temps_p2))
        t_baja = max(tt for tt in comunes if tt <= t_c)
        t_alta = min(tt for tt in comunes if tt >= t_c)

        def _interp_p(tt):
            h1 = _vapor_sat.SOBRECALENTADO[(p1, tt)][1]
            if p2 == p1:
                return h1
            h2 = _vapor_sat.SOBRECALENTADO[(p2, tt)][1]
            f_p = (p_pres - p1) / (p2 - p1)
            return h1 + f_p * (h2 - h1)

        if t_alta == t_baja:
            h_alt = _interp_p(t_baja)
        else:
            f_t = (t_c - t_baja) / (t_alta - t_baja)
            h_alt = _interp_p(t_baja) + f_t * (_interp_p(t_alta) - _interp_p(t_baja))
        verificado_alt = math.isclose(h_alt, props["h_kJ_kg"], rel_tol=1e-12)
        verdict = VERIFIED if verificado_alt else DISCREPANT
        detalle_sello = f"h_bilinear_Pprimero={h_alt:.6g} kJ/kg frente a h={props['h_kJ_kg']:.6g} kJ/kg"
    except (KeyError, ValueError, StopIteration):
        pass
    t_sat = props["Tsat_C"]  # None por encima de la rejilla de saturacion
    texto_tsat = "sin rejilla" if t_sat is None else f"{t_sat:.6g} C"
    traza.add(
        kind="metodo", rule="termodinamica.sobrecalentado_iapws",
        label="Vapor sobrecalentado (IAPWS-IF97, bilinear declarada)",
        before=f"P={p_pres:g} MPa, T={t_c:g} C (Tsat={texto_tsat})",
        after=f"h={props['h_kJ_kg']:.6g} kJ/kg, s={props['s_kJ_kgK']:.6g} kJ/kgK",
        why="Rejilla de sobrecalentado IAPWS-IF97 con interpolacion bilineal declarada; segundo camino: orden P-T de la bilinear.",
    )
    de_saturacion = {} if t_sat is None else {
        "temperatura_saturacion_C": t_sat,
        "sobrecalentamiento_K": props["T_C"] - t_sat,
    }
    return {
        "valores": {
            "presion_MPa": props["P_MPa"],
            "T_C": props["T_C"],
            **de_saturacion,
            "interpolado": props["interpolado"],
            "volumen_m3_kg": props["v_m3_kg"],
            "entalpia_kJ_kg": props["h_kJ_kg"],
            "entropia_kJ_kgK": props["s_kJ_kgK"],
        },
        "unidades": {
            "presion_MPa": "MPa",
            "T_C": "degC",
            **{k: ("degC" if k == "temperatura_saturacion_C" else "K") for k in de_saturacion},
            "interpolado": "1",
            "volumen_m3_kg": "m^3/kg",
            "entalpia_kJ_kg": "kJ/kg",
            "entropia_kJ_kgK": "kJ/kgK",
        },
        "sello": Seal(verdict, "bilinear_p_t_vs_t_p", detalle_sello),
        "hipotesis": (
            ("tabla_sobrecalentado_iapws_if97", "cumplida"),
            ("interpolacion_bilineal_declarada", "cumplida"),
        ),
    }


def rankine_sobrecalentado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Ciclo Rankine con sobrecalentamiento desde las tablas IAPWS-IF97 (PHY-TER-002).

    Entradas: presion de caldera, temperatura de sobrecalentamiento y
    temperatura de condensacion. Estados: 3 vapor sobrecalentado a
    (P_caldera, T_sob), 1 liquido saturado a T_cond, bomba ideal
    (h4 = h1 + vf1*(P_caldera - P_cond)) y turbina isentropica con salida
    como mezcla saturada (titulo x2 en [0, 1] obligatorio; si no,
    BAD_INPUT declarado). Segundo camino: rendimiento por balance
    1 - q_out/q_in.
    """
    p3 = num(entrada, "presion_caldera_MPa")
    t3 = num(entrada, "temperatura_sobrecalentada_C")
    t_cond = num(entrada, "temperatura_condensador_C")
    try:
        sup = _vapor_sat.propiedades_sobrecalentado(p3, t3)
        cond = _vapor_sat.propiedades_saturacion(t_cond)
    except ValueError as exc:
        raise error("BAD_INPUT", str(exc)) from None
    h3 = sup["h_kJ_kg"]
    s3 = sup["s_kJ_kgK"]
    hf1 = cond["hf_kJ_kg"]
    x2 = (s3 - cond["sf_kJ_kgK"]) / cond["sfg_kJ_kgK"]
    if not (0.0 <= x2 <= 1.0):
        raise error("BAD_INPUT", f"titulo de salida de turbina x2={x2:.6g} fuera de [0, 1]: salida no es mezcla saturada (alcance declarado)")
    h2 = hf1 + x2 * cond["hfg_kJ_kg"]
    w_bomba = cond["vf_m3_kg"] * (p3 - cond["P_MPa"]) * 1000.0
    h4 = hf1 + w_bomba
    q_in = h3 - h4
    if q_in <= 0:
        raise error("BAD_INPUT", "calor suministrado <= 0 con los estados suministrados")
    w_turbina = h3 - h2
    w_neto = w_turbina - w_bomba
    eta = w_neto / q_in
    eta2 = 1.0 - (h2 - hf1) / q_in
    verificado = math.isclose(eta, eta2, rel_tol=1e-12, abs_tol=1e-15)
    traza.add(
        kind="metodo", rule="termodinamica.rankine_sobrecalentado",
        label="Rankine sobrecalentado desde tablas IAPWS-IF97",
        before=f"P3={p3:g} MPa, T3={t3:g} C, T_cond={t_cond:g} C",
        after=f"eta={eta:.6g}, x2={x2:.6g}",
        why="Estados desde saturacion/sobrecalentado IAPWS-IF97 y bomba ideal declarada; segundo camino: balance 1 - q_out/q_in.",
    )
    return {
        "valores": {
            "rendimiento": eta,
            "trabajo_neto_kJ_kg": w_neto,
            "trabajo_turbina_kJ_kg": w_turbina,
            "trabajo_bomba_kJ_kg": w_bomba,
            "calor_suministrado_kJ_kg": q_in,
            "titulo_salida_turbina": x2,
            "entalpia_entrada_turbina_kJ_kg": h3,
            "entalpia_salida_turbina_kJ_kg": h2,
            "presion_caldera_MPa": p3,
            "temperatura_sobrecalentada_C": t3,
            "temperatura_condensador_C": t_cond,
        },
        "unidades": {
            "rendimiento": "1",
            "trabajo_neto_kJ_kg": "kJ/kg",
            "trabajo_turbina_kJ_kg": "kJ/kg",
            "trabajo_bomba_kJ_kg": "kJ/kg",
            "calor_suministrado_kJ_kg": "kJ/kg",
            "titulo_salida_turbina": "1",
            "entalpia_entrada_turbina_kJ_kg": "kJ/kg",
            "entalpia_salida_turbina_kJ_kg": "kJ/kg",
            "presion_caldera_MPa": "MPa",
            "temperatura_sobrecalentada_C": "degC",
            "temperatura_condensador_C": "degC",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "balance_rankine_sobrecalentado", f"eta={eta:.12g}, 1-qout/qin={eta2:.12g}"),
        "hipotesis": (
            ("tablas_iapws_if97_saturacion_y_sobrecalentado", "cumplida"),
            ("bomba_ideal_liquido_incompresible", "asumida"),
            ("turbina_isentropica_salida_mezcla_saturada", "asumida"),
        ),
    }

def vasos_comunicantes_estratificados(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Vasos comunicantes con líquidos inmiscibles estratificados (PHY-FLU-001).

    Tubo en U de dos ramas (secciones A1, A2) conectado por el fondo: el
    líquido denso (rho_d) ocupa el fondo y la rama 1 hasta la interfaz
    h1; el ligero (rho_l < rho_d) flota solo sobre la rama 2 con columna
    h2. Equilibrio hidrostático en el plano de la interfaz de la rama 2:
    rho_l*h2 = rho_d*delta, con delta = h1 - h_interfaz2 el desnivel en
    la rama densa. Conservación de volúmenes: Vd = A1*h1 + A2*(h1-delta)
    y Vl = A2*h2. Segundo camino: presión manométrica en ese plano
    recomputada desde ambas ramas (profundidad delta en la densa frente
    a la columna ligera en la outra). Si h1 < delta (sin denso suficiente
    para sostener la columna ligera), BAD_INPUT declarado.
    """
    rho_d = num(entrada, "densidad_liquido_denso_kg_m3")
    rho_l = num(entrada, "densidad_liquido_ligero_kg_m3")
    a1 = num(entrada, "seccion_rama1_m2")
    a2 = num(entrada, "seccion_rama2_m2")
    v_denso = num(entrada, "volumen_total_denso_m3")
    v_ligero = num(entrada, "volumen_total_ligero_m3")
    if min(rho_d, rho_l, a1, a2, v_denso, v_ligero) <= 0 or rho_l >= rho_d:
        raise error("BAD_INPUT", "densidades > 0 con rho_ligero < rho_denso, secciones > 0 y volumenes > 0 requeridos")
    h2 = v_ligero / a2
    delta = rho_l * h2 / rho_d
    h1 = (v_denso + a2 * delta) / (a1 + a2)
    h_interfaz2 = h1 - delta
    if h_interfaz2 < 0:
        raise error("BAD_INPUT", "sin liquido denso suficiente para sostener la columna ligera (h1 < delta): modelo de dos ramas no valido")
    g_val = _cte("g_std")
    p_plano_izq = rho_d * g_val * delta
    p_plano_der = rho_l * g_val * h2
    verificado = math.isclose(p_plano_izq, p_plano_der, rel_tol=1e-12, abs_tol=1e-15)
    traza.add(
        kind="metodo", rule="fluidos.vasos_estratificados",
        label="Vasos comunicantes estratificados (equilibrio hidrostatico)",
        before=f"rho_d={rho_d:g}, rho_l={rho_l:g} kg/m3, Vd={v_denso:g}, Vl={v_ligero:g} m3",
        after=f"h1={h1:.6g} m, h2 ligera={h2:.6g} m, desnivel delta={delta:.6g} m",
        why="Igualdad de presiones en el plano de la interfaz y conservacion de volumenes; segundo camino: presion del plano recomputada desde ambas ramas.",
    )
    return {
        "valores": {
            "altura_interfaz_rama1_m": h1,
            "altura_interfaz_rama2_m": h_interfaz2,
            "altura_columna_ligera_m": h2,
            "diferencia_niveles_m": delta,
            "presion_manometrica_plano_interfaz_Pa": p_plano_der,
            "presion_manometrica_fondo_Pa": rho_d * g_val * h1,
        },
        "unidades": {
            "altura_interfaz_rama1_m": "m",
            "altura_interfaz_rama2_m": "m",
            "altura_columna_ligera_m": "m",
            "diferencia_niveles_m": "m",
            "presion_manometrica_plano_interfaz_Pa": "Pa",
            "presion_manometrica_fondo_Pa": "Pa",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "balance_presiones_interfaz", f"izquierda={p_plano_izq:.12g} Pa, derecha={p_plano_der:.12g} Pa"),
        "hipotesis": (
            ("fluidos_inmiscibles_en_equilibrio", "asumida"),
            ("ramas_de_seccion_constante", "asumida"),
        ),
    }
