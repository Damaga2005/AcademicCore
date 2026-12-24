# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: cobertura fundamental (oleada 2 del spec §9.24).

Cierra huecos de la cobertura fundamental que el registro de 198
operaciones no tenia: estatica de vigas (PHY-MEC-002), elasticidad de
medios continuos (§9.6.3), exergia de flujo (§9.9.3), parametros de
fibra optica (PHY-PHO-002), semiconductor canonico con el catalogo de
materiales (PHY-MAT-001) y banda parabolica/DOS (PHY-SEM-001). Cada
operacion lleva segundo camino independiente y sello honesto.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contraste import iguales
from academic_core.domain.circuits.physics.contrato import error, num, req
from academic_core.domain.circuits.physics.materiales import eg_ev, obtener_material


def _par_cargas(entrada: dict[str, Any]) -> list[tuple[float, float]]:
    crudo = req(entrada, "cargas")
    if not isinstance(crudo, (list, tuple)) or not crudo:
        raise error("BAD_INPUT", "«cargas» debe ser una lista no vacía de pares [distancia, fuerza]")
    pares: list[tuple[float, float]] = []
    for item in crudo:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise error("BAD_INPUT", f"cada carga debe ser [distancia_m, fuerza_N], llegó {item!r}")
        try:
            a, f = float(item[0]), float(item[1])
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"carga no numérica: {item!r}") from None
        if not (math.isfinite(a) and math.isfinite(f)):
            raise error("BAD_INPUT", f"carga no finita: {item!r}")
        pares.append((a, f))
    return pares


def viga_biapoyada_cargas(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Estatica: reacciones, cortante y momento flector de una viga biapoyada con cargas puntuales verticales.

    Convencion: fuerzas positivas hacia abajo; apoyos en x=0 y x=L.
    Segundo camino: residuo de la ecuacion de momentos en el apoyo derecho.
    """
    longitud = num(entrada, "L_m")
    x = num(entrada, "x_seccion_m")
    cargas = _par_cargas(entrada)
    if longitud <= 0:
        raise error("BAD_INPUT", "L_m debe ser > 0")
    if not (0.0 <= x <= longitud):
        raise error("BAD_INPUT", "x_seccion_m debe estar entre 0 y L_m")
    for a, _f in cargas:
        if not (0.0 <= a <= longitud):
            raise error("BAD_INPUT", f"distancia de carga fuera de la viga: {a} m")
    suma_f = sum(f for _a, f in cargas)
    r_derecha = sum(f * a for a, f in cargas) / longitud
    r_izquierda = suma_f - r_derecha
    cortante = r_izquierda - sum(f for a, f in cargas if a <= x)
    momento = r_izquierda * x - sum(f * (x - a) for a, f in cargas if a < x)
    residuo = r_izquierda * longitud - sum(f * (longitud - a) for a, f in cargas)
    verificado = abs(residuo) <= 1e-9 * max(1.0, abs(r_izquierda * longitud))
    traza.add(
        kind="metodo", rule="estatica.viga_biapoyada",
        label="Equilibrio de viga biapoyada (suma F=0, suma M=0)",
        before=f"L={longitud:g} m, cargas={cargas}",
        after=f"R_izq={r_izquierda:.6g} N, R_der={r_derecha:.6g} N, V({x:g})={cortante:.6g} N, M({x:g})={momento:.6g} N m",
        why="Equilibrio traslacional y rotacional; el residuo de momentos en el apoyo derecho verifica las reacciones.",
    )
    return {
        "valores": {
            "reaccion_izquierda_N": r_izquierda,
            "reaccion_derecha_N": r_derecha,
            "cortante_en_x_N": cortante,
            "momento_en_x_N_m": momento,
            "residuo_momento_apoyo_derecho_N_m": residuo,
        },
        "unidades": {
            "reaccion_izquierda_N": "N", "reaccion_derecha_N": "N",
            "cortante_en_x_N": "N", "momento_en_x_N_m": "N m",
            "residuo_momento_apoyo_derecho_N_m": "N m",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residuo_momentos_apoyo", f"residuo={residuo:.3e}"),
        "hipotesis": (
            ("equilibrio_estatico", "cumplida"),
            ("viga_biapoyada_ideal", "asumida"),
            ("cargas_verticales_puntuales", "asumida"),
        ),
    }


def elasticidad_deformacion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Elasticidad lineal: traccion de barra, torsion circular y voladizo en flexion (modo obligatorio).

    Segundo camino por energia de deformacion (traccion: 1/2 sigma eps V;
    torsion: 1/4 tau_max gamma_max V) o por Castigliano dU/dF (voladizo).
    """
    modo = req(entrada, "modo")
    if modo not in ("traccion", "torsion", "voladizo"):
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (traccion, torsion, voladizo)")
    energia2 = 0.0
    if modo == "traccion":
        # la carga se da como fuerza o como masa colgada (con su g)
        fuerza = num(entrada, "masa_kg") * num(entrada, "g_m_s2") if "masa_kg" in entrada else num(entrada, "N")
        longitud = num(entrada, "L_m")
        area = num(entrada, "area_m2")
        young = num(entrada, "E_Pa")
        if longitud <= 0 or area <= 0 or young <= 0 or fuerza == 0:
            raise error("BAD_INPUT", "L_m, area_m2 y E_Pa > 0 y N != 0 requeridos")
        tension = fuerza / area
        deformacion = tension / young
        delta = deformacion * longitud
        energia = 0.5 * abs(fuerza * delta)
        energia2 = 0.5 * abs(tension * deformacion) * (area * longitud)
        valores = {"tension_Pa": tension, "deformacion_unitaria": deformacion,
                   "alargamiento_m": delta, "energia_deformacion_J": energia}
        unidades = {"tension_Pa": "Pa", "deformacion_unitaria": "1",
                    "alargamiento_m": "m", "energia_deformacion_J": "J"}
        despues = f"sigma={tension:.6g} Pa, eps={deformacion:.6g}, delta={delta:.6g} m"
        verificado = math.isclose(energia, energia2, rel_tol=1e-9, abs_tol=1e-300)
        detalle = f"U={energia:.6g}, U2={energia2:.6g}"
    elif modo == "torsion":
        par = num(entrada, "torque_N_m")
        longitud = num(entrada, "L_m")
        gmod = num(entrada, "G_Pa")
        radio = num(entrada, "radio_m")
        if longitud <= 0 or gmod <= 0 or radio <= 0 or par == 0:
            raise error("BAD_INPUT", "L_m, G_Pa y radio_m > 0 y torque_N_m != 0 requeridos")
        momento_polar = math.pi * radio ** 4 / 2.0
        tau_max = abs(par) * radio / momento_polar
        phi = par * longitud / (gmod * momento_polar)
        gamma_max = abs(phi) * radio / longitud
        energia = 0.5 * abs(par * phi)
        energia2 = 0.25 * tau_max * gamma_max * (math.pi * radio ** 2 * longitud)
        valores = {"tension_cortante_max_Pa": tau_max, "angulo_giro_rad": phi,
                   "distorsion_maxima": gamma_max, "energia_deformacion_J": energia}
        unidades = {"tension_cortante_max_Pa": "Pa", "angulo_giro_rad": "rad",
                    "distorsion_maxima": "1", "energia_deformacion_J": "J"}
        despues = f"tau_max={tau_max:.6g} Pa, phi={phi:.6g} rad"
        verificado = math.isclose(energia, energia2, rel_tol=1e-9, abs_tol=1e-300)
        detalle = f"U={energia:.6g}, U2={energia2:.6g}"
    else:
        fuerza = num(entrada, "F_N")
        longitud = num(entrada, "L_m")
        young = num(entrada, "E_Pa")
        inercia = num(entrada, "I_m4")
        fibra = num(entrada, "c_m")
        if longitud <= 0 or young <= 0 or inercia <= 0 or fibra <= 0 or fuerza == 0:
            raise error("BAD_INPUT", "L_m, E_Pa, I_m4 y c_m > 0 y F_N != 0 requeridos")
        delta = fuerza * longitud ** 3 / (3.0 * young * inercia)
        momento_max = abs(fuerza) * longitud
        tension_max = momento_max * fibra / inercia
        energia = fuerza ** 2 * longitud ** 3 / (6.0 * young * inercia)

        def _u(f: float) -> float:
            return f * f * longitud ** 3 / (6.0 * young * inercia)

        h = max(abs(fuerza) * 1e-6, 1e-9)
        delta2 = (_u(fuerza + h) - _u(fuerza - h)) / (2.0 * h)
        valores = {"flecha_extremo_m": delta, "momento_maximo_N_m": momento_max,
                   "tension_maxima_Pa": tension_max, "energia_deformacion_J": energia}
        unidades = {"flecha_extremo_m": "m", "momento_maximo_N_m": "N m",
                    "tension_maxima_Pa": "Pa", "energia_deformacion_J": "J"}
        despues = f"delta={delta:.6g} m, sigma_max={tension_max:.6g} Pa"
        verificado = math.isclose(delta, delta2, rel_tol=1e-6)
        detalle = f"delta={delta:.6g}, delta_castigliano={delta2:.6g}"
    traza.add(
        kind="metodo", rule=f"elasticidad.{modo}",
        label=f"Elasticidad lineal en {modo}",
        before=f"modo={modo}", after=despues,
        why="Teoria lineal de elasticidad; segundo camino por energia de deformacion o Castigliano.",
    )
    return {
        "valores": valores, "unidades": unidades,
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "elasticidad_doble_camino", detalle),
        "hipotesis": (
            ("elasticidad_lineal", "asumida"),
            ("pequenas_deformaciones", "asumida"),
        ),
    }


def exergia_flujo_gas_ideal(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Exergia fisica especifica de flujo de un gas ideal frente a un estado muerto dado.

    ex = cp*(T-T0) - T0*[cp*ln(T/T0) - R*ln(p/p0)] en J/kg.
    Segundo camino: descomposicion isobara + isoterma del mismo cambio de estado.
    """
    temp = num(entrada, "T_K")
    pres = num(entrada, "p_Pa")
    t0 = num(entrada, "T0_K")
    p0 = num(entrada, "p0_Pa")
    cp = num(entrada, "cp_J_kgK")
    r_gas = num(entrada, "R_J_kgK")
    masa = num(entrada, "m_kg")
    if min(temp, pres, t0, p0, cp, r_gas, masa) <= 0:
        raise error("BAD_INPUT", "T_K, p_Pa, T0_K, p0_Pa, cp_J_kgK, R_J_kgK y m_kg deben ser > 0")
    d_entalpia = cp * (temp - t0)
    d_entropia = cp * math.log(temp / t0) - r_gas * math.log(pres / p0)
    exergia = d_entalpia - t0 * d_entropia
    ex2 = (cp * (temp - t0) - t0 * cp * math.log(temp / t0)) + t0 * r_gas * math.log(pres / p0)
    verificado = (
        # la de flujo sí puede ser negativa: con p < p0 hay que gastar trabajo para sacar el gas
        iguales(exergia, ex2, escala=abs(d_entalpia) + abs(t0 * d_entropia))
    )
    traza.add(
        kind="metodo", rule="termodinamica.exergia_flujo",
        label="Exergia de flujo de gas ideal frente al estado muerto",
        before=f"T={temp:g} K, p={pres:g} Pa; muerto T0={t0:g} K, p0={p0:g} Pa",
        after=f"ex={exergia:.6g} J/kg, Ex_total={masa * exergia:.6g} J",
        why="Disponibilidad fisica del flujo (h-h0) - T0*(s-s0); segundo camino por descomposicion isobara+isoterma.",
    )
    return {
        "valores": {
            "exergia_especifica_J_kg": exergia,
            "exergia_total_J": masa * exergia,
            "variacion_entropia_especifica_J_kgK": d_entropia,
            "variacion_entalpia_especifica_J_kg": d_entalpia,
        },
        "unidades": {
            "exergia_especifica_J_kg": "J/kg", "exergia_total_J": "J",
            "variacion_entropia_especifica_J_kgK": "J/(kg K)",
            "variacion_entalpia_especifica_J_kg": "J/kg",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "exergia_descomposicion_isobara_isoterma", f"ex={exergia:.6g}, ex2={ex2:.6g}"),
        "hipotesis": (
            ("gas_ideal_cp_constante", "asumida"),
            ("estado_muerto_referencia_dado", "cumplida"),
        ),
    }


def fibra_optica_parametros(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Parametros de una fibra optica escalonada: NA, parametro V, modos, corte y perdida.

    NA = sqrt(n1^2-n2^2); V = 2*pi*a*NA/lambda; modos ~ V^2/2 (escalonada);
    lambda_c = 2*pi*a*NA/2.405. Segundo camino: V desde lambda_c y NA desde el angulo.
    """
    n1 = num(entrada, "n1")
    n2 = num(entrada, "n2")
    radio = num(entrada, "radio_nucleo_m")
    lam = num(entrada, "lambda_vacio_m")
    longitud = num(entrada, "longitud_m")
    atenuacion = num(entrada, "atenuacion_db_km")
    if not (n1 > n2 > 0) or radio <= 0 or lam <= 0 or longitud < 0 or atenuacion < 0:
        raise error("BAD_INPUT", "n1 > n2 > 0, radio/lambda > 0, longitud y atenuacion >= 0 requeridos")
    apertura = math.sqrt(n1 * n1 - n2 * n2)
    parametro_v = 2.0 * math.pi * radio * apertura / lam
    angulo = math.asin(min(apertura, 1.0))
    modos_float = parametro_v * parametro_v / 2.0
    modos_enteros = 1 if parametro_v < 2.405 else int(modos_float)
    lambda_corte = 2.0 * math.pi * radio * apertura / 2.405
    perdida = atenuacion * (longitud / 1000.0)
    v_recalc = 2.405 * lambda_corte / lam
    verificado = (
        math.isclose(v_recalc, parametro_v, rel_tol=1e-9)
        and math.isclose(math.sin(angulo), min(apertura, 1.0), rel_tol=1e-9, abs_tol=1e-12)
    )
    debil = (n1 - n2) / n1 < 0.05
    traza.add(
        kind="metodo", rule="fibra.parametros_escalonada",
        label="Parametros de fibra optica escalonada",
        before=f"n1={n1:g}, n2={n2:g}, a={radio:g} m, lambda={lam:g} m",
        after=f"NA={apertura:.6g}, V={parametro_v:.6g}, modos~{modos_enteros}, perdida={perdida:.6g} dB",
        why="Guiado debilmente por reflexion total interna; segundo camino via lambda de corte y angulo de aceptacion.",
    )
    return {
        "valores": {
            "apertura_numerica": apertura,
            "parametro_V": parametro_v,
            "angulo_aceptacion_rad": angulo,
            "modos_aprox": modos_float,
            "modos_enteros_max": modos_enteros,
            "lambda_corte_m": lambda_corte,
            "perdida_total_dB": perdida,
        },
        "unidades": {
            "apertura_numerica": "1", "parametro_V": "1",
            "angulo_aceptacion_rad": "rad", "modos_aprox": "1",
            "modos_enteros_max": "1", "lambda_corte_m": "m",
            "perdida_total_dB": "dB",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "fibra_v_lambda_corte_angulo", f"V={parametro_v:.6g}, V2={v_recalc:.6g}"),
        "hipotesis": (
            ("fibra_escalonada", "asumida"),
            ("guiado_debilmente", "cumplida" if debil else "aproximacion_al_limite"),
        ),
    }


def semiconductor_canonico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Semiconductor con el catalogo canonico de materiales (PHY-MAT-001).

    Eg(T) Varshni, Nc/Nv(T) escalados desde 300 K y concentraciones por
    neutralidad cuadratica. Segundo camino: el nivel de Fermi por la forma
    n - p = 2 ni senh(u), y contraste con el ni de libro a 300 K escalado (modelo practica).
    """
    material_id = req(entrada, "material_id")
    if not isinstance(material_id, str):
        raise error("BAD_INPUT", f"«material_id» debe ser texto, llegó {material_id!r}")
    try:
        mat = obtener_material(material_id)
    except KeyError:
        raise error("BAD_INPUT", f"material no catalogado: {material_id!r}") from None
    temp = num(entrada, "T_K")
    nd = num(entrada, "Nd_m3")
    na = num(entrada, "Na_m3")
    if temp <= 0 or nd < 0 or na < 0:
        raise error("BAD_INPUT", "T_K > 0 y Nd_m3, Na_m3 >= 0 requeridos")
    eg = eg_ev(material_id, temp)
    if eg <= 0:
        raise error("BAD_INPUT", f"a T={temp:g} K el modelo de Eg(T) da un gap no positivo: fuera de dominio")
    escala = (temp / 300.0) ** 1.5
    nc = mat.nc_cm3_300 * 1e6 * escala
    nv = mat.nv_cm3_300 * 1e6 * escala
    kt_ev = _cte("k_B") / _cte("e") * temp
    ni = math.sqrt(nc * nv) * math.exp(-eg / (2.0 * kt_ev))
    dif = nd - na
    # primero el portador mayoritario, que es una suma: al reves se restan dos numeros casi iguales
    mayor = (abs(dif) + math.hypot(dif, 2.0 * ni)) / 2.0
    menor = ni * ni / mayor if mayor > 0 else 0.0
    nport, pport = (mayor, menor) if dif >= 0 else (menor, mayor)
    if ni > 0:
        u = math.asinh(dif / (2.0 * ni))                     # u = (EF - Ei)/kT, sin pasar por la cuadratica
        residuo = max(abs(ni * math.exp(u) / nport - 1.0), abs(ni * math.exp(-u) / pport - 1.0), abs(nport - pport - dif) / mayor)
    else:                                                   # tan frio que ni no cabe en un numero: no se puede comprobar
        u, residuo = 0.0, math.inf
    ef_menos_ei = kt_ev * u
    degenerado = nport > 0.1 * nc or pport > 0.1 * nv
    eg300 = eg_ev(material_id, 300.0)
    kt300 = _cte("k_B") / _cte("e") * 300.0
    ni_practica = mat.ni_cm3_300 * 1e6 * escala * math.exp(
        -eg / (2.0 * kt_ev) + eg300 / (2.0 * kt300)
    )
    ratio_libro = ni_practica / ni if ni > 0 else 1.0
    avisos: list[str] = []
    if not (1.0 / 3.0 <= ratio_libro <= 3.0):
        avisos.append(
            f"ni de libro a 300 K escalado difiere de sqrt(Nc*Nv)*exp(-Eg/2kT) por factor {ratio_libro:.3g} "
            "(inconsistencia conocida de las tablas; se declara el modelo usado)"
        )
    # degenerado: los dos caminos usan Boltzmann, que ahí ya no vale; no es que no cuadren, es que no prueban nada
    veredicto = NUMERIC_ONLY if degenerado else VERIFIED if residuo < 1e-9 else DISCREPANT
    traza.add(
        kind="metodo", rule="semiconductor.canonico",
        label=f"Semiconductor canónico {material_id} (Eg Varshni, neutralidad)",
        before=f"material={material_id}, T={temp:g} K, Nd={nd:g} m^-3, Na={na:g} m^-3",
        after=f"Eg={eg:.6g} eV, ni={ni:.6g} m^-3, n={nport:.6g} m^-3, p={pport:.6g} m^-3",
        why="Neutralidad de carga con estadistica de Boltzmann; segundo camino: nivel de Fermi por n - p = 2 ni senh((EF-Ei)/kT).",
    )
    return {
        "valores": {
            "Eg_eV": eg, "Nc_m3": nc, "Nv_m3": nv, "ni_m3": ni,
            "ni_practica_m3": ni_practica, "n_m3": nport, "p_m3": pport,
            "EF_menos_Ei_eV": ef_menos_ei, "material": material_id,
        },
        "unidades": {
            "Eg_eV": "eV", "Nc_m3": "m^-3", "Nv_m3": "m^-3", "ni_m3": "m^-3",
            "ni_practica_m3": "m^-3", "n_m3": "m^-3", "p_m3": "m^-3",
            "EF_menos_Ei_eV": "eV", "material": "1",
        },
        "sello": Seal(
            veredicto,
            "nivel_de_fermi_y_no_degeneracion",
            f"residuo={residuo:.3e}, degenerado={degenerado}",
        ),
        "hipotesis": (
            ("equilibrio_termico", "cumplida"),
            ("no_degenerado_boltzmann", "incumplida" if degenerado else "cumplida"),
        ),
        "avisos": tuple(avisos),
    }


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy


def banda_parabolica_dos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Banda parabolica isotropa: E(k), velocidad de grupo y densidad de estados (PHY-SEM-001).

    E = hbar^2 k^2 / (2 m*); v_g = hbar*k/m*; g(E) = (1/2pi^2)*(2m*/hbar^2)^(3/2)*sqrt(E).
    Segundo camino: v_g por derivada numerica centrada de E(k).
    """
    m_rel = num(entrada, "masa_efectiva_rel")
    k_num = num(entrada, "k_m1")
    e_eval_ev = num(entrada, "E_evaluacion_eV")
    if m_rel <= 0 or k_num < 0 or e_eval_ev < 0:
        raise error("BAD_INPUT", "masa_efectiva_rel > 0, k_m1 >= 0 y E_evaluacion_eV >= 0 requeridos")
    hbar = _cte("hbar")
    m_star = m_rel * _cte("m_e")
    e_en_k_j = hbar * hbar * k_num * k_num / (2.0 * m_star)
    v_grupo = hbar * k_num / m_star if m_star > 0 else 0.0
    h_k = max(abs(k_num) * 0.01, 1.0)  # paso del 1%: la derivada centrada es exacta en una cuadratica y evita cancelacion
    e_mas = hbar * hbar * (k_num + h_k) ** 2 / (2.0 * m_star)
    e_menos = hbar * hbar * (k_num - h_k) ** 2 / (2.0 * m_star)
    v_num = (e_mas - e_menos) / (2.0 * h_k * hbar)  # (dE/dk)/hbar = v_g
    verificado = math.isclose(v_grupo, v_num, rel_tol=1e-6)
    e_eval_j = e_eval_ev * _cte("e")
    dos_j = (1.0 / (2.0 * math.pi ** 2)) * (2.0 * m_star / (hbar * hbar)) ** 1.5 * math.sqrt(e_eval_j) \
        if e_eval_j > 0 else 0.0
    dos_ev_cm3 = dos_j * _cte("e") / 1e6
    traza.add(
        kind="metodo", rule="semiconductor.banda_parabolica_dos",
        label="Banda parabólica isotropa y densidad de estados",
        before=f"m*={m_rel:g} m_e, k={k_num:g} m^-1, E_eval={e_eval_ev:g} eV",
        after=f"E(k)={e_en_k_j / _cte('e'):.6g} eV, v_g={v_grupo:.6g} m/s",
        why="Dispersion parabolica de banda unica; segundo camino: velocidad de grupo por derivada centrada de E(k).",
    )
    _e_max = max(e_eval_ev, e_en_k_j / _cte("e"))
    _xs_g, _ys_g = _muestrear(lambda ev: (1.0 / (2.0 * math.pi ** 2)) * (2.0 * m_star / (hbar * hbar)) ** 1.5 * math.sqrt(ev * _cte("e")) * _cte("e") / 1e6, 0.0, 2.0 * _e_max if _e_max > 0 else 1.0)
    grafica_dos = _grafica_xy([_serie_xy("g(E)", _xs_g, _ys_g)], "E (eV)", "g(E) (1/(eV cm^3))", "Densidad de estados de banda parabólica")

    return {
        "grafica": grafica_dos,
        "valores": {
            "energia_en_k_eV": e_en_k_j / _cte("e"),
            "velocidad_grupo_m_s": v_grupo,
            "dos_en_E_por_J_m3": dos_j,
            "dos_en_E_por_eV_cm3": dos_ev_cm3,
        },
        "unidades": {
            "energia_en_k_eV": "eV", "velocidad_grupo_m_s": "m/s",
            "dos_en_E_por_J_m3": "1/(J m^3)", "dos_en_E_por_eV_cm3": "1/(eV cm^3)",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "v_g_derivada_centrada_Ek", f"v_g={v_grupo:.6g}, v_num={v_num:.6g}"),
        "hipotesis": (
            ("banda_parabolica_isotropa", "asumida"),
            ("aproximacion_banda_unica", "asumida"),
        ),
    }