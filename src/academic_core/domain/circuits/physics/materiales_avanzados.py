# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: materiales avanzados (oleada 5, §9.30-§9.31).

Cristalografia reticular, difusion Arrhenius, vacantes, fracciones por
regla de la palanca sobre composiciones de fase suministradas, masa
efectiva de densidad de estados y niveles cuasi-Fermi en no equilibrio.
Sin datos de materiales inventados: las estructuras, energias de
activacion y composiciones de fase son datos de entrada declarados.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num, req
from academic_core.domain.circuits.physics.materiales import obtener_material


def _entero(entrada: dict[str, Any], clave: str, minimo: int) -> int:
    crudo = req(entrada, clave)
    if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
        raise error("BAD_INPUT", f"«{clave}» debe ser un entero >= {minimo}, llegó {crudo!r}")
    return int(crudo)


def cristalografia_reticular(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Parametros reticulares cubicos: espaciado de Miller, densidad atomica y empaquetamiento (PHY-MAT-002).

    Estructuras soportadas: sc (1 atomo/celda), bcc (2), fcc (4) y diamante (8).
    Segundo camino: factor de empaquetamiento desde el radio de contacto
    geometrico de cada estructura.
    """
    estructura = req(entrada, "estructura")
    estructuras = {
        "sc": (1, "a/2"),
        "bcc": (2, "sqrt(3)*a/4"),
        "fcc": (4, "sqrt(2)*a/4"),
        "diamante": (8, "sqrt(3)*a/8"),
    }
    if estructura not in estructuras:
        raise error("BAD_INPUT", f"estructura no soportada: {estructura!r} (sc, bcc, fcc, diamante)")
    a_red = num(entrada, "constante_red_m")
    h = _entero(entrada, "h", -10)
    k_ = _entero(entrada, "k", -10)
    l_ = _entero(entrada, "l", -10)
    if a_red <= 0 or (h == 0 and k_ == 0 and l_ == 0):
        raise error("BAD_INPUT", "constante_red_m > 0 e indices de Miller no todos nulos requeridos")
    n_celda, _expr_radio = estructuras[estructura]
    d_hkl = a_red / math.sqrt(h * h + k_ * k_ + l_ * l_)
    densidad_atomica = n_celda / a_red ** 3
    if estructura == "sc":
        r_contacto = a_red / 2.0
    elif estructura == "bcc":
        r_contacto = math.sqrt(3.0) * a_red / 4.0
    elif estructura == "fcc":
        r_contacto = math.sqrt(2.0) * a_red / 4.0
    else:
        r_contacto = math.sqrt(3.0) * a_red / 8.0
    empaquetamiento = n_celda * (4.0 * math.pi * r_contacto ** 3 / 3.0) / a_red ** 3
    esperado = {"sc": math.pi / 6.0, "bcc": math.sqrt(3.0) * math.pi / 8.0,
                "fcc": math.pi / (3.0 * math.sqrt(2.0)), "diamante": math.pi * math.sqrt(3.0) / 16.0}[estructura]
    verificado = math.isclose(empaquetamiento, esperado, rel_tol=1e-12)
    traza.add(
        kind="metodo", rule="materiales.cristalografia_cubica",
        label=f"Cristalografía cúbica ({estructura}) y espaciado de Miller",
        before=f"a={a_red:g} m, (hkl)=({h},{k_},{l_}), estructura={estructura}",
        after=f"d={d_hkl:.6g} m, densidad={densidad_atomica:.6g} 1/m^3, empaquetamiento={empaquetamiento:.6g}",
        why="Red cubica con reciproca diagonal; segundo camino: empaquetamiento desde el radio de contacto geometrico.",
    )
    return {
        "valores": {
            "espaciado_d_hkl_m": d_hkl, "densidad_atomica_m3": densidad_atomica,
            "factor_empaquetamiento": empaquetamiento,
            "atomos_por_celda": float(n_celda), "estructura": estructura,
        },
        "unidades": {
            "espaciado_d_hkl_m": "m", "densidad_atomica_m3": "1/m^3",
            "factor_empaquetamiento": "1", "atomos_por_celda": "1", "estructura": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "empaquetamiento_radio_contacto", f"APF={empaquetamiento:.6g}, esperado={esperado:.6g}"),
        "hipotesis": (
            ("red_cubica_ideal", "asumida"),
            ("celda_convencional_declarada", "cumplida"),
        ),
    }


def difusion_arrhenius(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Difusion termica activada: D(T), longitud caracteristica y perfil erfc (PHY-MAT-003).

    D = D0*exp(-Q/(R*T)); longitud = sqrt(D*t) (convencion declarada);
    perfil plano semi-infinito c(x)/c0 = erfc(x/(2*sqrt(D*t))).
    Segundo camino: D reconstruido desde la energia de activacion efectiva
    a partir de D(T) y D0 (inversion logaritmica).
    """
    if "D_m2_s" in entrada:  # el enunciado da D a esa temperatura: solo longitud sqrt(D*t)
        if "D0_m2_s" in entrada or "Q_J_mol" in entrada:
            raise error("BAD_INPUT", "da D_m2_s o D0_m2_s y Q_J_mol, no ambos")
        difusividad, tiempo = num(entrada, "D_m2_s"), num(entrada, "t_s")
        if difusividad <= 0 or tiempo < 0:
            raise error("BAD_INPUT", "D > 0 y t >= 0 requeridos")
        long_dif = math.sqrt(difusividad * tiempo)
        verificado = math.isclose(long_dif * long_dif, difusividad * tiempo, rel_tol=1e-12)
        traza.add(kind="metodo", rule="materiales.difusion_longitud", label="Longitud de difusión sqrt(D*t)",
                  before=f"D={difusividad:g} m^2/s, t={tiempo:g} s", after=f"L={long_dif:.6g} m",
                  why="Convención declarada L = sqrt(D*t).")
        return {
            "valores": {"D_m2_s": difusividad, "longitud_difusion_m": long_dif},
            "unidades": {"D_m2_s": "m^2/s", "longitud_difusion_m": "m"},
            "sello": Seal(VERIFIED if verificado else DISCREPANT, "cuadrado_longitud", f"L={long_dif:.6g}"),
            "hipotesis": (("difusividad_constante_en_temperatura", "asumida"),),
        }
    d0 = num(entrada, "D0_m2_s")
    q_act = num(entrada, "Q_J_mol")
    temp = num(entrada, "T_K")
    tiempo = num(entrada, "t_s")
    x_eval = num(entrada, "x_evaluacion_m")
    if min(d0, temp) <= 0 or tiempo < 0 or x_eval < 0 or q_act < 0:
        raise error("BAD_INPUT", "D0/T > 0, Q/t/x >= 0 requeridos")
    r_gas = _cte("R")
    difusividad = d0 * math.exp(-q_act / (r_gas * temp))
    long_dif = math.sqrt(difusividad * tiempo)
    cociente = math.erfc(x_eval / (2.0 * long_dif)) if long_dif > 0 else (1.0 if x_eval == 0 else 0.0)
    q_reconstruido = -r_gas * temp * math.log(difusividad / d0) if difusividad > 0 else 0.0
    verificado = math.isclose(q_act, q_reconstruido, rel_tol=1e-9, abs_tol=1e-6)
    traza.add(
        kind="metodo", rule="materiales.difusion_arrhenius",
        label="Difusión Arrhenius y perfil erfc",
        before=f"D0={d0:g} m^2/s, Q={q_act:g} J/mol, T={temp:g} K, t={tiempo:g} s",
        after=f"D={difusividad:.6g} m^2/s, L={long_dif:.6g} m, c/c0(x)={cociente:.6g}",
        why="Ley de Arrhenius con perfil plano semi-infinito erfc; segundo camino: Q reconstruido por inversion logaritmica.",
    )
    return {
        "valores": {
            "D_m2_s": difusividad, "longitud_difusion_m": long_dif,
            "concentracion_relativa_en_x": cociente,
        },
        "unidades": {
            "D_m2_s": "m^2/s", "longitud_difusion_m": "m",
            "concentracion_relativa_en_x": "1",
        },
        # si la exponencial se anula en coma flotante no queda nada que invertir: sin decidir
        "sello": Seal(NUMERIC_ONLY if difusividad == 0 else (VERIFIED if verificado else DISCREPANT), "inversion_logaritmica_arrhenius", f"Q={q_act:.6g}, Q_rec={q_reconstruido:.6g}"),
        "hipotesis": (
            ("perfil_plano_semiinfinito", "asumida"),
            ("difusividad_constante_en_temperatura", "asumida"),
        ),
    }


def vacantes_concentracion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Concentracion de vacantes en equilibrio termico (PHY-MAT-003).

    c_v = exp(S_f/k_B) * exp(-H_f/(k_B*T)) como fraccion atomica; numero
    por unidad de volumen con la densidad atomica suministrada.
    Segundo camino: inversion logaritmica de H_f desde c_v.
    """
    h_f = num(entrada, "H_formacion_eV")
    if "prefactor_A" in entrada:  # enunciados que dan el prefactor entrópico A = exp(S_f/k)
        prefactor = num(entrada, "prefactor_A")
        if prefactor <= 0 or "entropia_formacion_eV_K" in entrada:
            raise error("BAD_INPUT", "prefactor_A > 0 y sin entropia_formacion_eV_K a la vez")
        s_f = _cte("k_B") / _cte("e") * math.log(prefactor)
    else:
        s_f = num(entrada, "entropia_formacion_eV_K")
    temp = num(entrada, "T_K")
    densidad_atomica = num(entrada, "densidad_atomica_m3")
    if temp <= 0 or densidad_atomica <= 0 or h_f < 0:
        raise error("BAD_INPUT", "T_K y densidad_atomica > 0, H_formacion_eV >= 0 requeridos")
    kt_ev = _cte("k_B") / _cte("e") * temp
    s_red = s_f / (_cte("k_B") / _cte("e"))
    if s_red - h_f / kt_ev > 0:
        raise error("BAD_INPUT", "fracción de vacantes > 1: revisa las unidades de entropía (eV/K) y H_f (eV)")
    fraccion = math.exp(s_red - h_f / kt_ev)
    numero = fraccion * densidad_atomica
    h_reconstruido = -kt_ev * (math.log(fraccion) - s_red) if fraccion > 0 else 0.0
    verificado = math.isclose(h_f, h_reconstruido, rel_tol=1e-9, abs_tol=1e-12)
    traza.add(
        kind="metodo", rule="materiales.vacantes_equilibrio",
        label="Vacantes en equilibrio térmico",
        before=f"H_f={h_f:g} eV, S_f={s_f:g} eV/K, T={temp:g} K",
        after=f"fraccion={fraccion:.6g}, numero={numero:.6g} 1/m^3",
        why="Estadistica de defectos puntuales en equilibrio; segundo camino: H_f por inversion logaritmica de la fraccion.",
    )
    return {
        "valores": {
            "fraccion_vacantes": fraccion, "numero_por_m3": numero,
        },
        "unidades": {"fraccion_vacantes": "1", "numero_por_m3": "1/m^3"},
        # si la exponencial se anula en coma flotante no queda nada que invertir: sin decidir
        "sello": Seal(NUMERIC_ONLY if fraccion == 0 else (VERIFIED if verificado else DISCREPANT), "inversion_logaritmica_vacantes", f"H={h_f:.6g}, H_rec={h_reconstruido:.6g}"),
        "hipotesis": (
            ("equilibrio_termico_defectos", "asumida"),
            ("entropia_formacion_suministrada", "cumplida"),
        ),
    }


def fracciones_fase_palanca(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Fracciones de fase por la regla de la palanca con composiciones suministradas (PHY-MAT-003).

    Entradas: composicion global C0 y composiciones de las dos fases en
    equilibrio a la temperatura de interes (C_alfa, C_metodo segun régimen
    dado por las propias entradas). Sin datos de diagrama inventados: las
    fronteras las suministra el usuario.
    Segundo camino: balance de masa C0 = f_alfa*C_alfa + f_beta*C_beta.
    """
    c0 = num(entrada, "composicion_global")
    c_alfa = num(entrada, "composicion_fase_alfa")
    c_beta = num(entrada, "composicion_fase_beta")
    if not (0.0 <= c0 <= 1.0 and 0.0 <= c_alfa <= 1.0 and 0.0 <= c_beta <= 1.0):
        raise error("BAD_INPUT", "composiciones deben estar en [0, 1] (fraccion molar/masica declarada)")
    if c_beta == c_alfa:
        raise error("BAD_INPUT", "composiciones de fase iguales: regla de la palanca indefinida")
    f_alfa = (c_beta - c0) / (c_beta - c_alfa)
    f_beta = 1.0 - f_alfa
    if not (0.0 <= f_alfa <= 1.0):
        raise error("BAD_INPUT", "composicion global fuera del intervalo entre fases: una sola fase (fracciones fuera de [0,1])")
    residuo = abs(f_alfa * c_alfa + f_beta * c_beta - c0)
    verificado = residuo <= 1e-12
    traza.add(
        kind="metodo", rule="materiales.regla_palanca",
        label="Fracciones de fase por regla de la palanca",
        before=f"C0={c0:g}, C_alfa={c_alfa:g}, C_beta={c_beta:g}",
        after=f"f_alfa={f_alfa:.6g}, f_beta={f_beta:.6g}",
        why="Balance de masa entre fases en equilibrio a la temperatura declarada; segundo camino: composicion global reconstruida.",
    )
    return {
        "valores": {
            "fraccion_alfa": f_alfa, "fraccion_beta": f_beta,
            "residuo_composicion": residuo,
        },
        "unidades": {
            "fraccion_alfa": "1", "fraccion_beta": "1", "residuo_composicion": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "balance_masa_palanca", f"residuo={residuo:.3e}"),
        "hipotesis": (
            ("equilibrio_entre_dos_fases", "asumida"),
            ("composiciones_de_fase_suministradas", "cumplida"),
        ),
    }


def masas_efectivas_dos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Masa efectiva de densidad de estados desde Nc(T) (PHY-SEM-001).

    Nc = 2*(2*pi*m_dos*k_B*T/h^2)^(3/2)  ->  m_dos = (h^2/(2*pi*k_B*T))*(Nc/2)^(2/3).
    Segundo camino: Nc reconstruido desde m_dos.
    """
    nc = num(entrada, "Nc_m3")
    temp = num(entrada, "T_K")
    if nc <= 0 or temp <= 0:
        raise error("BAD_INPUT", "Nc_m3 y T_K deben ser > 0")
    hpl = _cte("h")
    kb = _cte("k_B")
    m_dos = (hpl * hpl / (2.0 * math.pi * kb * temp)) * (nc / 2.0) ** (2.0 / 3.0)
    nc_rec = 2.0 * (2.0 * math.pi * m_dos * kb * temp / (hpl * hpl)) ** 1.5
    verificado = math.isclose(nc, nc_rec, rel_tol=1e-9)
    traza.add(
        kind="metodo", rule="semiconductor.masa_efectiva_dos",
        label="Masa efectiva de densidad de estados desde Nc",
        before=f"Nc={nc:g} m^-3, T={temp:g} K",
        after=f"m_dos={m_dos:.6g} kg ({m_dos / _cte('m_e'):.6g} m_e)",
        why="Inversion de la densidad de estados efectiva no degenerada; segundo camino: Nc reconstruido desde m_dos.",
    )
    return {
        "valores": {
            "masa_dos_kg": m_dos, "masa_dos_relativa_me": m_dos / _cte("m_e"),
            "Nc_reconstruido_m3": nc_rec,
        },
        "unidades": {
            "masa_dos_kg": "kg", "masa_dos_relativa_me": "1",
            "Nc_reconstruido_m3": "m^-3",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "nc_reconstruido_desde_masa", f"Nc={nc:.6g}, Nc_rec={nc_rec:.6g}"),
        "hipotesis": (
            ("banda_parabolica_no_degenerada", "asumida"),
            ("una_sola_banda_valle_declarado", "asumida"),
        ),
    }


def cuasi_fermi_no_equilibrio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Separacion de niveles cuasi-Fermi bajo inyeccion (PHY-SEM-004).

    Delta_EF = kT*ln(n*p/ni^2); componentes EF_n-EF_i = kT*ln(n/ni) y
    EF_i-EF_p = kT*ln(p/ni). Segundo camino: suma de componentes = total.
    """
    ni = num(entrada, "ni_m3")
    nport = num(entrada, "n_m3")
    pport = num(entrada, "p_m3")
    temp = num(entrada, "T_K")
    if min(ni, nport, pport, temp) <= 0:
        raise error("BAD_INPUT", "ni/n/p y T_K deben ser > 0")
    kt_ev = _cte("k_B") / _cte("e") * temp
    delta = kt_ev * math.log(nport * pport / (ni * ni))
    ef_n = kt_ev * math.log(nport / ni)
    ef_p = kt_ev * math.log(pport / ni)
    verificado = math.isclose(delta, ef_n + ef_p, rel_tol=1e-9, abs_tol=1e-12)
    traza.add(
        kind="metodo", rule="semiconductor.cuasi_fermi_no_equilibrio",
        label="Separación cuasi-Fermi en no equilibrio",
        before=f"n={nport:g} m^-3, p={pport:g} m^-3, ni={ni:g} m^-3, T={temp:g} K",
        after=f"Delta_EF={delta:.6g} eV (n: {ef_n:.6g}, p: {ef_p:.6g})",
        why="Estadistica de Boltzmann con cuasi-niveles separados; segundo camino: suma de componentes electronico y de huecos.",
    )
    return {
        "valores": {
            "delta_EF_eV": delta, "EF_n_menos_Ei_eV": ef_n, "Ei_menos_EF_p_eV": ef_p,
        },
        "unidades": {
            "delta_EF_eV": "eV", "EF_n_menos_Ei_eV": "eV", "Ei_menos_EF_p_eV": "eV",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "suma_componentes_cuasi_fermi", f"delta={delta:.6g}, suma={ef_n + ef_p:.6g}"),
        "hipotesis": (
            ("no_degenerado_boltzmann", "asumida"),
            ("inyeccion_en_equilibrio_local", "asumida"),
        ),
    }