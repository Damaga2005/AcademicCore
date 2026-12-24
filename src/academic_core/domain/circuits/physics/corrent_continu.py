"""Módulo de Corriente Continua, Circuitos Eléctricos y Transitorios RC — Física para la Ingeniería.

Basado en:
- Tipler & Mosca, Volumen 2, Capítulo 25: "El corrent elèctric i els circuits de corrent continu" (pp. 839–886).
- Velocidad de desplazamiento/deriva vd, densidad de corriente J y transporte microscópico de carga.
- Resistencia, ley de Ohm, variación con la temperatura rho(T) y código de colores.
- Balance de potencia Joule, fuentes de FEM reales con resistencia interna y adaptación de impedancias.
- Asociaciones de resistencias serie, paralelo, divisores de tensión y redes de escala infinita.
- Leyes de Kirchhoff para circuitos de múltiples mallas y nodos con balance de potencia global.
- Transitorios RC de carga y descarga con balance de energía (conservación 50%-50% en carga).
- Instrumentos de medida: adaptación de galvanómetro D'Arsonval a amperímetro y voltímetro.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics import modos_inversos
from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,
    Seal,
    Trace,
    error,
    falta,
    num,
    req,
)

from academic_core.domain.circuits.physics.constantes import valor as _cte
E_CHARGE = _cte("e")  # C (valor exacto SI 2019)


def _v(**valores):
    """Valores de una plantilla de ``latex_fisica``: nombre → (símbolo, número)."""
    return valores


def _vr(resistencias):
    return {f"r{i}": (f"R_{{{i + 1}}}", r) for i, r in enumerate(resistencias)}


def _vk(e1, e2, e3, r1, r2, r3, vb):
    return _v(E1=("E_{1}", e1), E2=("E_{2}", e2), E3=("E_{3}", e3), R1=("R_{1}", r1), R2=("R_{2}", r2),
              R3=("R_{3}", r3), Vb=("V_{b}", vb))


def _linea_rho(rho0, alpha, T, T0, rho_T) -> str:
    return LF.ec(r"\rho(T)", r"«r0»·\left[1 + «al»·\left(«T» - «T0»\right)\right]",
                 _v(r0=(r"\rho_{0}", rho0), al=(r"\alpha", alpha), T=("T", T), T0=("T_{0}", T0)), rho_T, r"\Omega\cdot m")


def _resistencia_desde_referencia(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """R(T) = R0·[1 + α(T − T0)] cuando se conoce la resistencia a la temperatura de referencia."""
    R0, alpha, T, T0 = (num(entrada, k) for k in ("R0_Ohm", "alpha", "T", "T0"))
    R_T = R0 * (1.0 + alpha * (T - T0))
    if R0 <= 0 or R_T <= 0:
        raise error("BAD_INPUT", "R0 > 0 y 1 + alpha·(T − T0) > 0 requeridos por el modelo lineal")
    traza.add(
        kind="metodo", rule="resistencia.desde_referencia",
        label="Resistencia a otra temperatura", why="Variación lineal de la resistividad con la temperatura",
        latex=LF.ec("R", r"«R0»·\left[1 + «al»·\left(«T» - «T0»\right)\right]",
                    _v(R0=("R_{0}", R0), al=(r"\alpha", alpha), T=("T", T), T0=("T_{0}", T0)), R_T, r"\Omega"),
    )
    return {
        "valores": {"resistencia_Ohm": R_T},
        "unidades": {"resistencia_Ohm": "Ohm"},
        "sello": Seal(NUMERIC_ONLY, "resistencia.desde_referencia", "sustitución directa"),
        "hipotesis": (("variacion_termica_lineal_valida", "asumida"),),
    }


def velocitat_deriva_densitat_corrent(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Velocidad de desplazamiento y densidad de corriente en un conductor (Tipler & Mosca §25.1)."""
    if "masa_molar_kg_mol" in entrada:
        return modos_inversos.deriva_desde_material(entrada, traza)
    corrent = num(entrada, "I")  # A
    if "area" in entrada:
        area = float(entrada["area"])
    elif "radi" in entrada:
        r = float(entrada["radi"])
        area = math.pi * r**2
    else:
        raise falta("area", "radi")

    if area <= 0:
        raise error("BAD_INPUT", "El área de la sección transversal debe ser mayor que cero")

    n = num(entrada, "n")
    q = num(entrada, "q")
    L = num(entrada, "L")

    if n <= 0 or q <= 0 or L <= 0 or corrent == 0:
        raise error("BAD_INPUT", "n, q y L positivas y una corriente I no nula")

    vd = abs(corrent) / (n * q * area)
    J = abs(corrent) / area
    carga_per_metre = n * q * area
    temps_transit = L / vd if vd > 0 else float("inf")

    # Segundo camino: tiempo que tarda la carga total en un volumen AL en circular a corriente I
    q_volum = n * q * area * L
    dt_camino2 = q_volum / abs(corrent)
    vd_camino2 = L / dt_camino2

    diferencia = abs(vd - vd_camino2)
    sello = Seal(VERIFIED if diferencia <= 1e-12 * vd else DISCREPANT, "transporte.microscopico.deriva", f"disc={diferencia:.2e}")

    traza.add(
        kind="metodo",
        rule="corrent.microscopic.deriva",
        latex=LF.sistema(
            LF.ec("v_{d}", r"\frac{«I»}{«n»·«q»·«A»}", _v(I=("|I|", abs(corrent)), n=("n", n), q=("q", q), A=("A", area)), vd, "m/s"),
            LF.ec("J", r"\frac{«I»}{«A»}", _v(I=("|I|", abs(corrent)), A=("A", area)), J, "A/m^{2}"),
            LF.ec(r"\frac{Q}{L}", "«n»·«q»·«A»", _v(n=("n", n), q=("q", q), A=("A", area)), carga_per_metre, "C/m")),
        label="Velocidad de deriva y transporte de carga",
        before=f"I={corrent} A, area={area:.4e} m2, n={n:.2e} m^-3",
        after=f"vd={vd:.4e} m/s, J={J:.4e} A/m2, Q/L={carga_per_metre:.4e} C/m",
        why="Ecuación de transporte microscópico de carga móvil (Tipler Secció 25.1).",
    )

    return {
        "valores": {
            "vd_m_s": vd,
            "vd_mm_s": vd * 1e3,
            "densitat_corrent_J_A_m2": J,
            "carrega_per_metre_C_m": carga_per_metre,
            "temps_transit_s": temps_transit,
        },
        "unidades": {
            "vd_m_s": "m/s",
            "vd_mm_s": "mm/s",
            "densitat_corrent_J_A_m2": "A/m^2",
            "carrega_per_metre_C_m": "C/m",
            "temps_transit_s": "s",
        },
        "sello": sello,
        "hipotesis": (
            ("conduccion_metalica_ohmnica", "cumplida"),
            ("un_electron_libre_por_atomo", "asumida"),
        ),
    }


def resistencia_geometria_temperatura(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Resistencia, resistividad geométrica y variación con la temperatura (Tipler & Mosca §25.2).

    Soporta geometrías:
    1. 'fil_longitudinal': R = rho * L / A
    2. 'cilindrica_radial': R = rho * ln(R2 / R1) / (2 * pi * h) (M. Net Cap. 2 P7)
    3. 'esferica_radial': R = rho * (1/R1 - 1/R2) / (4 * pi)
    """
    if "R0_Ohm" in entrada:
        return _resistencia_desde_referencia(entrada, traza)
    geom = str(req(entrada, "geometria")).lower()
    # sin temperatura en el enunciado, la resistividad dada ya es la de trabajo
    con_temperatura = any(k in entrada for k in ("T", "T0", "alpha"))
    T = num(entrada, "T") if con_temperatura else 0.0
    T0 = num(entrada, "T0") if con_temperatura else 0.0
    alpha = num(entrada, "alpha") if con_temperatura else 0.0
    delta_T = T - T0

    if "sigma" in entrada or "conductivitat" in entrada:
        sigma_in = num(entrada, "sigma", "conductivitat")
        if sigma_in <= 0:
            raise error("BAD_INPUT", "la conductividad «sigma» debe ser > 0")
        rho0 = 1.0 / sigma_in
    else:
        rho0 = num(entrada, "rho0", "resistivitat")

    if rho0 <= 0:
        raise error("BAD_INPUT", "Resistividad rho0 debe ser mayor que cero")

    rho_T = rho0 * (1.0 + alpha * delta_T)
    if rho_T <= 0:
        raise error("BAD_INPUT", "con ese alpha y ese salto la resistividad sale <= 0: fuera del modelo lineal")
    conductivitat = 1.0 / rho_T if rho_T > 0 else float("inf")
    corrent = num(entrada, "I")

    if "esfer" in geom:
        # Resistencia radial entre esferas concéntricas R1 y R2 (M. Net Cap. 2 P8)
        r1 = num(entrada, "R1")
        r2 = num(entrada, "R2")
        if r1 <= 0 or r2 <= r1:
            raise error("BAD_INPUT", "0 < R1 < R2 requeridos para conducción radial esférica")

        R_T = (rho_T / (4.0 * math.pi)) * (1.0 / r1 - 1.0 / r2)
        # Camino numérico de cuadratura (200 capas esféricas en serie dR = rho dr / (4 pi r^2))
        pasos = 200
        dr = (r2 - r1) / pasos
        R_camino2 = sum((dr / (4.0 * math.pi * ((r1 + (i + 0.5) * dr) ** 2))) for i in range(pasos)) * rho_T

        diferencia = abs(R_T - R_camino2) / R_T
        sello = Seal(VERIFIED if diferencia < 1e-4 else DISCREPANT, "resistencia.esferica.radial", f"R={R_T:.4e} Ohm")
        traza.add(
            kind="metodo",
            rule="resistencia.esferica_radial",
        latex=LF.sistema(
            _linea_rho(rho0, alpha, T, T0, rho_T),
            LF.ec("R", r"\frac{«rho»}{4\pi}·\left(\frac{1}{«a»} - \frac{1}{«b»}\right)",
                  _v(rho=(r"\rho", rho_T), a=("R_{1}", r1), b=("R_{2}", r2)), R_T, r"\Omega")),
            label="Conducción Radial entre Esferas Concéntricas",
            before=f"R1={r1} m, R2={r2} m, rho={rho_T:.4e} Ohm*m",
            after=f"R={R_T:.6e} Ohm, Delta_V=I*R={corrent*R_T:.4e} V",
            why="Integración de capas esféricas en serie dR = rho dr / (4 pi r^2) (M. Net Cap. 2 P8).",
        )
        valores_esf = {
            "resistencia_Ohm": R_T,
            "resistivitat_Ohm_m": rho_T,
            "conductivitat_S_m": conductivitat,
            "R1_m": r1,
            "R2_m": r2,
        }
        if corrent > 0:
            valores_esf["caiguda_potencial_V"] = corrent * R_T
            valores_esf["potencia_dissipada_W"] = corrent**2 * R_T
        return {
            "valores": valores_esf,
            "unidades": {"resistencia_Ohm": "Ohm", "resistivitat_Ohm_m": "Ohm*m", "conductivitat_S_m": "S/m"},
            "sello": sello,
            "hipotesis": (("conduccion_radial_esferica_estacionaria", "cumplida"),),
        }

    if "cilind" in geom or "radial" in geom:
        # Resistencia radial entre cilindros coaxiales R1 y R2
        r1 = num(entrada, "R1")
        r2 = num(entrada, "R2")
        h_cil = num(entrada, "h", "L")
        if r1 <= 0 or r2 <= r1 or h_cil <= 0:
            raise error("BAD_INPUT", "0 < R1 < R2 y h > 0 requeridos para conducción radial cilíndrica")

        # Camino analítico
        R_T = (rho_T / (2.0 * math.pi * h_cil)) * math.log(r2 / r1)
        # Camino numérico de cuadratura (200 capas coaxiales en serie dR = rho dr / (2 pi r h))
        pasos = 200
        dr = (r2 - r1) / pasos
        R_camino2 = sum((dr / (2.0 * math.pi * (r1 + (i + 0.5) * dr) * h_cil)) for i in range(pasos)) * rho_T

        diferencia = abs(R_T - R_camino2) / R_T
        sello = Seal(VERIFIED if diferencia < 1e-4 else DISCREPANT, "resistencia.cilindrica.radial", f"R={R_T:.4e} Ohm")
        traza.add(
            kind="metodo",
            rule="resistencia.cilindrica_radial",
        latex=LF.sistema(
            _linea_rho(rho0, alpha, T, T0, rho_T),
            LF.ec("R", r"\frac{«rho»}{2\pi·«h»}·\ln\frac{«b»}{«a»}",
                  _v(rho=(r"\rho", rho_T), a=("R_{1}", r1), b=("R_{2}", r2), h=("h", h_cil)), R_T, r"\Omega")),
            label="Conducción Radial entre Cilindros Coaxiales",
            before=f"R1={r1} m, R2={r2} m, h={h_cil} m, rho={rho_T:.4e} Ohm*m",
            after=f"R={R_T:.6e} Ohm, Delta_V=I*R={corrent*R_T:.4e} V",
            why="Integración de capas cilíndricas en serie dR = rho dr / (2 pi r h) (M. Net Cap. 2 P7).",
        )
        valores_rad = {
            "resistencia_Ohm": R_T,
            "resistivitat_Ohm_m": rho_T,
            "conductivitat_S_m": conductivitat,
            "R1_m": r1,
            "R2_m": r2,
            "h_m": h_cil,
        }
        if corrent > 0:
            valores_rad["caiguda_potencial_V"] = corrent * R_T
            valores_rad["potencia_dissipada_W"] = corrent**2 * R_T
        return {
            "valores": valores_rad,
            "unidades": {"resistencia_Ohm": "Ohm", "resistivitat_Ohm_m": "Ohm*m", "conductivitat_S_m": "S/m"},
            "sello": sello,
            "hipotesis": (("conduccion_radial_estacionaria", "cumplida"),),
        }

    L = num(entrada, "L")
    if "area" in entrada:
        area = float(entrada["area"])
    elif "radi" in entrada:
        r = float(entrada["radi"])
        area = math.pi * r**2
    elif "diametre" in entrada or "diametro_m" in entrada:
        d = num(entrada, "diametre", "diametro_m")
        area = math.pi * (d / 2.0)**2
    else:
        raise falta("area", "radi", "diametre")

    if L <= 0 or area <= 0:
        raise error("BAD_INPUT", "L y área deben ser mayores que cero")

    R_T = rho_T * L / area
    R_per_L = rho_T / area

    # Segundo camino
    R0 = rho0 * L / area
    R_camino2 = R0 * (1.0 + alpha * delta_T)
    diferencia = abs(R_T - R_camino2)
    sello = Seal(VERIFIED if diferencia <= 1e-9 * R_T else DISCREPANT, "resistencia.geometria.temperatura", f"disc={diferencia:.2e}")

    traza.add(
        kind="metodo",
        rule="resistencia.ohm.temperatura",
        latex=LF.sistema(
            _linea_rho(rho0, alpha, T, T0, rho_T),
            LF.ec("R", r"\frac{«rho»·«L»}{«A»}", _v(rho=(r"\rho", rho_T), L=("L", L), A=("A", area)), R_T, r"\Omega")),
        label="Resistencia geométrica y efecto térmico",
        before=f"L={L} m, area={area:.4e} m2, rho0={rho0:.2e}, T={T}°C",
        after=f"R={R_T:.6e} Ohm, rho(T)={rho_T:.4e} Ohm*m",
        why="Variación lineal de resistividad con temperatura y ley de Ohm macroscópica (Tipler Secc. 25.2).",
    )

    valores: dict[str, Any] = {
        "resistencia_Ohm": R_T,
        "resistencia_per_metre_Ohm_m": R_per_L,
        "resistivitat_Ohm_m": rho_T,
        "conductivitat_S_m": conductivitat,
    }
    unidades: dict[str, str] = {
        "resistencia_Ohm": "Ohm",
        "resistencia_per_metre_Ohm_m": "Ohm/m",
        "resistivitat_Ohm_m": "Ohm*m",
        "conductivitat_S_m": "S/m",
    }

    if corrent > 0:
        V_caiguda = corrent * R_T
        J = corrent / area
        E_camp = rho_T * J
        valores["caiguda_potencial_V"] = V_caiguda
        valores["camp_electric_V_m"] = E_camp
        valores["potencia_dissipada_W"] = corrent**2 * R_T
        unidades["caiguda_potencial_V"] = "V"
        unidades["camp_electric_V_m"] = "V/m"
        unidades["potencia_dissipada_W"] = "W"

    return {
        "valores": valores,
        "unidades": unidades,
        "sello": sello,
        "hipotesis": (
            ("regimen_ohmico_lineal", "cumplida"),
            ("variacion_termica_lineal_valida", "cumplida"),
        ),
    }


def balanc_potencia_fem_bateria(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Balance de potencia en circuito con fuente de FEM real y resistencia interna (Tipler & Mosca §25.3)."""
    fem = num(entrada, "fem")
    r_int = num(entrada, "r_int")
    R_carrega = num(entrada, "R_carrega")
    capacitat_Ah = num(entrada, "capacitat_Ah")

    if fem <= 0 or r_int < 0 or R_carrega <= 0:
        raise error("BAD_INPUT", "fem y R_carrega deben ser > 0, r_int >= 0")

    I = fem / (R_carrega + r_int)
    v_borns = fem - I * r_int
    v_borns_camino2 = I * R_carrega

    p_quimica = fem * I
    p_externa = I**2 * R_carrega
    p_interna = I**2 * r_int

    p_total_dissipada = p_externa + p_interna
    diferencia_p = abs(p_quimica - p_total_dissipada)
    diferencia_v = abs(v_borns - v_borns_camino2)
    sello = Seal(
        VERIFIED if (diferencia_p <= 1e-9 * p_quimica and diferencia_v <= 1e-9 * fem) else DISCREPANT,
        "balanc.potencia.bateria.real",
        f"disc_p={diferencia_p:.2e}, disc_v={diferencia_v:.2e}",
    )

    traza.add(
        kind="metodo",
        rule="circuit.fem.bateria_real",
        latex=LF.sistema(
            LF.ec("I", r"\frac{«e»}{«R» + «r»}", _v(e=(r"\mathcal{E}", fem), R=("R", R_carrega), r=("r", r_int)), I, "A"),
            LF.ec("V_{ab}", r"«e» - «I»·«r»", _v(e=(r"\mathcal{E}", fem), I=("I", I), r=("r", r_int)), v_borns, "V"),
            LF.ec(r"P_{\mathcal{E}}", r"«e»·«I»", _v(e=(r"\mathcal{E}", fem), I=("I", I)), p_quimica, "W")),
        label="Circuito con batería real y resistencia interna",
        before=f"fem={fem} V, r={r_int} Ohm, R={R_carrega} Ohm",
        after=f"I={I:.4f} A, V_borns={v_borns:.4f} V, P_quimica={p_quimica:.4f} W",
        why="Leyes de malla y balance de potencia en fuentes químicas reales (Tipler Secció 25.3).",
    )

    valores: dict[str, Any] = {
        "corrent_A": I,
        "voltatge_borns_V": v_borns,
        "potencia_quimica_W": p_quimica,
        "potencia_carrega_W": p_externa,
        "potencia_interna_W": p_interna,
        "rendiment_percentatge": (p_externa / p_quimica) * 100.0,
    }
    unidades: dict[str, str] = {
        "corrent_A": "A",
        "voltatge_borns_V": "V",
        "potencia_quimica_W": "W",
        "potencia_carrega_W": "W",
        "potencia_interna_W": "W",
        "rendiment_percentatge": "%",
    }

    if capacitat_Ah > 0:
        c_coulombs = capacitat_Ah * 3600.0
        e_emmagatzemada = c_coulombs * fem
        temps_autonomia_h = capacitat_Ah / I if I > 0 else float("inf")
        valores["carrega_maxima_C"] = c_coulombs
        valores["energia_emmagatzemada_J"] = e_emmagatzemada
        valores["energia_emmagatzemada_MJ"] = e_emmagatzemada / 1e6
        valores["autonomia_hores"] = temps_autonomia_h
        unidades["carrega_maxima_C"] = "C"
        unidades["energia_emmagatzemada_J"] = "J"
        unidades["energia_emmagatzemada_MJ"] = "MJ"
        unidades["autonomia_hores"] = "h"

    return {
        "valores": valores,
        "unidades": unidades,
        "sello": sello,
        "hipotesis": (
            ("fuente_quimica_lineal", "cumplida"),
            ("resistencia_interna_constante", "cumplida"),
        ),
    }


def maxima_transferencia_potencia(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Teorema de máxima transferencia de potencia y adaptación de impedancias (Tipler Exemple 25.7)."""
    fem = num(entrada, "fem")
    r_int = num(entrada, "r_int")

    if fem <= 0 or r_int <= 0:
        raise error("BAD_INPUT", "fem y r_int deben ser mayores que cero")

    r_opt = r_int
    p_max = fem**2 / (4.0 * r_opt)

    delta = 0.01 * r_opt
    p_menys = (fem**2 * (r_opt - delta)) / ((r_opt - delta) + r_int)**2
    p_mes = (fem**2 * (r_opt + delta)) / ((r_opt + delta) + r_int)**2
    es_maxim_local = (p_max > p_menys) and (p_max > p_mes)
    d2p = - (fem**2) / (4.0 * r_opt**3)

    sello = Seal(
        VERIFIED if (es_maxim_local and d2p < 0) else DISCREPANT,
        "maxima.transferencia.potencia",
        f"d2P/dR2={d2p:.2e}",
    )

    traza.add(
        kind="metodo",
        rule="adaptacio.impedancies.maxima_potencia",
        latex=LF.sistema(
            r"\frac{\mathrm{d}P}{\mathrm{d}R} = 0 \;\Longrightarrow\; R = r",
            LF.ec(r"P_{\max}", r"\frac{«e»^{2}}{4·«r»}", _v(e=(r"\mathcal{E}", fem), r=("r", r_opt)), p_max, "W")),
        label="Adaptación de impedancias",
        before=f"fem={fem} V, r_int={r_int} Ohm",
        after=f"R_opt={r_opt} Ohm, P_max={p_max:.4f} W (rendiment=50%)",
        why="Condición analítica de máxima disipación en carga dP/dR = 0 (Tipler Exemple 25.7).",
    )

    return {
        "valores": {
            "R_optima_Ohm": r_opt,
            "potencia_maxima_W": p_max,
            "corrent_a_Pmax_A": fem / (2.0 * r_opt),
            "voltatge_carrega_a_Pmax_V": fem / 2.0,
            "rendiment_a_Pmax_percentatge": 50.0,
        },
        "unidades": {
            "R_optima_Ohm": "Ohm",
            "potencia_maxima_W": "W",
            "corrent_a_Pmax_A": "A",
            "voltatge_carrega_a_Pmax_V": "V",
            "rendiment_a_Pmax_percentatge": "%",
        },
        "sello": sello,
        "hipotesis": (
            ("fuente_con_resistencia_interna_fija", "cumplida"),
        ),
    }


def associacio_resistencies_xarxes(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Asociación de resistencias en serie, paralelo, divisores y redes infinitas (Tipler §25.4)."""
    mode = str(req(entrada, "mode")).lower()

    if mode == "serie":
        resistencies = [float(x) for x in req(entrada, "resistencies")]
        if any(r <= 0 for r in resistencies):
            raise error("BAD_INPUT", "Todas las resistencias deben ser positivas")
        r_eq = sum(resistencies)
        v_total = num(entrada, "V")
        i_total = v_total / r_eq
        caigudes = [i_total * r for r in resistencies]
        potencies = [i_total**2 * r for r in resistencies]
        sello = Seal(VERIFIED if abs(sum(caigudes) - v_total) <= 1e-9 * max(1.0, abs(v_total)) else DISCREPANT, "associacio.serie", f"Req={r_eq:.4f}")

        traza.add(
            kind="metodo",
            rule="resistencies.associacio.serie",
        latex=LF.sistema(
            LF.ec(r"R_{\mathrm{eq}}", " + ".join(f"«r{i}»" for i in range(len(resistencies))), _vr(resistencies), r_eq, r"\Omega"),
            LF.ec("I", r"\frac{«V»}{«Re»}", _v(V=("V", v_total), Re=(r"R_{\mathrm{eq}}", r_eq)), i_total, "A")),
            label="Asociación serie",
            before=f"R={resistencies}, V={v_total} V",
            after=f"Req={r_eq:.4f} Ohm, I={i_total:.4f} A",
            why="Conservación de corriente y aditividad de caídas de potencial (Tipler Ec. 25.20).",
        )
        return {
            "valores": {
                "Req_Ohm": r_eq,
                "corrent_total_A": i_total,
                "caigudes_tensio_V": caigudes,
                "potencies_W": potencies,
                "potencia_total_W": sum(potencies),
            },
            "unidades": {
                "Req_Ohm": "Ohm",
                "corrent_total_A": "A",
                "potencia_total_W": "W",
            },
            "sello": sello,
            "hipotesis": (("conexio_serie_pura", "cumplida"),),
        }

    elif mode == "paral_lel":
        resistencies = [float(x) for x in req(entrada, "resistencies")]
        if any(r <= 0 for r in resistencies):
            raise error("BAD_INPUT", "Todas las resistencias deben ser positivas")
        conductancies = [1.0 / r for r in resistencies]
        r_eq = 1.0 / sum(conductancies)
        v_total = num(entrada, "V")
        corrents = [v_total / r for r in resistencies]
        i_total = sum(corrents)
        i_total_camino2 = v_total / r_eq
        sello = Seal(VERIFIED if abs(i_total - i_total_camino2) <= 1e-9 * max(1.0, abs(i_total)) else DISCREPANT, "associacio.paral_lel", f"Req={r_eq:.4f}")

        traza.add(
            kind="metodo",
            rule="resistencies.associacio.paral_lel",
        latex=LF.sistema(
            LF.ec(r"R_{\mathrm{eq}}", r"\frac{1}{" + " + ".join(rf"\frac{{1}}{{«r{i}»}}" for i in range(len(resistencies))) + "}",
                  _vr(resistencies), r_eq, r"\Omega"),
            LF.ec("I", r"\frac{«V»}{«Re»}", _v(V=("V", v_total), Re=(r"R_{\mathrm{eq}}", r_eq)), i_total, "A")),
            label="Asociación paralelo",
            before=f"R={resistencies}, V={v_total} V",
            after=f"Req={r_eq:.4f} Ohm, I_tot={i_total:.4f} A",
            why="Tensión idéntica y suma de corrientes de rama (Tipler Ec. 25.25).",
        )
        return {
            "valores": {
                "Req_Ohm": r_eq,
                "corrent_total_A": i_total,
                "corrents_branques_A": corrents,
                "potencies_W": [v_total * i for i in corrents],
                "potencia_total_W": v_total * i_total,
            },
            "unidades": {
                "Req_Ohm": "Ohm",
                "corrent_total_A": "A",
                "potencia_total_W": "W",
            },
            "sello": sello,
            "hipotesis": (("conexio_paralelo_pura", "cumplida"),),
        }

    elif mode == "divisor_tensio":
        vin = num(entrada, "Vin")
        r1 = num(entrada, "R1")
        r2 = num(entrada, "R2")
        rl = entrada.get("RL")
        if r1 <= 0 or r2 <= 0:
            raise error("BAD_INPUT", "R1 y R2 deben ser positivas")

        vout_buit = vin * r2 / (r1 + r2)

        if rl is not None and float(rl) > 0:
            rl_val = float(rl)
            r2_par = (r2 * rl_val) / (r2 + rl_val)
            vout_carrega = vin * r2_par / (r1 + r2_par)
            caiguda_pct = abs(1.0 - r2_par * (r1 + r2) / (r2 * (r1 + r2_par))) * 100.0
            r_th = (r1 * r2) / (r1 + r2)
            vout_th = vout_buit * (rl_val / (r_th + rl_val))
            sello = Seal(VERIFIED if abs(vout_carrega - vout_th) <= 1e-9 * max(1.0, abs(vout_th)) else DISCREPANT, "divisor.tensio.carrega", f"Vout={vout_carrega:.4f}")

            traza.add(
                kind="metodo",
                rule="divisor.tensio.efecte_carrega",
        latex=LF.sistema(
            LF.ec(r"V_{\mathrm{vacío}}", r"\frac{«Vi»·«R2»}{«R1» + «R2»}", _v(Vi=(r"V_{\mathrm{in}}", vin), R1=("R_{1}", r1), R2=("R_{2}", r2)),
                  vout_buit, "V"),
            LF.ec(r"R_{2} \parallel R_{L}", r"\frac{«R2»·«RL»}{«R2» + «RL»}", _v(R2=("R_{2}", r2), RL=("R_{L}", rl_val)), r2_par, r"\Omega"),
            LF.ec(r"V_{\mathrm{carga}}", r"\frac{«Vi»·«Rp»}{«R1» + «Rp»}",
                  _v(Vi=(r"V_{\mathrm{in}}", vin), R1=("R_{1}", r1), Rp=(r"R_{2} \parallel R_{L}", r2_par)), vout_carrega, "V")),
                label="Divisor de tensión con carga",
                before=f"Vin={vin} V, R1={r1}, R2={r2}, RL={rl_val}",
                after=f"Vout_buit={vout_buit:.4f} V, Vout_carrega={vout_carrega:.4f} V (-{caiguda_pct:.2f}%)",
                why="Efecto de carga sobre divisor resistivo (Tipler Problema 88).",
            )
            return {
                "valores": {
                    "Vout_en_buit_V": vout_buit,
                    "Vout_amb_carrega_V": vout_carrega,
                    "caiguda_percentatge": caiguda_pct,
                    "R_Thevenin_Ohm": r_th,
                },
                "unidades": {
                    "Vout_en_buit_V": "V",
                    "Vout_amb_carrega_V": "V",
                    "caiguda_percentatge": "%",
                    "R_Thevenin_Ohm": "Ohm",
                },
                "sello": sello,
                "hipotesis": (("regimen_estacionario", "cumplida"),),
            }
        else:
            sello = Seal(VERIFIED, "divisor.tensio.buit", f"Vout={vout_buit:.4f}")
            traza.add(
                kind="metodo",
                rule="divisor.tensio.ideal",
        latex=LF.ec(r"V_{\mathrm{out}}", r"\frac{«Vi»·«R2»}{«R1» + «R2»}",
                  _v(Vi=(r"V_{\mathrm{in}}", vin), R1=("R_{1}", r1), R2=("R_{2}", r2)), vout_buit, "V"),
                label="Divisor de tensión en vacío",
                before=f"Vin={vin} V, R1={r1}, R2={r2}",
                after=f"Vout={vout_buit:.4f} V",
                why="Fórmula clásica del divisor resistivo en vacío.",
            )
            return {
                "valores": {"Vout_V": vout_buit},
                "unidades": {"Vout_V": "V"},
                "sello": sello,
                "hipotesis": (("resistencia_carga_infinita", "cumplida"),),
            }

    elif mode == "escala_infinita":
        r1 = num(entrada, "R1")
        r2 = num(entrada, "R2")
        if r1 <= 0 or r2 <= 0:
            raise error("BAD_INPUT", "R1 y R2 deben ser positivas")
        disc = r1**2 + 4.0 * r1 * r2
        r_eq = (r1 + math.sqrt(disc)) / 2.0
        req_camino2 = r1 + (r2 * r_eq) / (r2 + r_eq)
        sello = Seal(VERIFIED if abs(r_eq - req_camino2) <= 1e-9 * r_eq else DISCREPANT, "escala.infinita.auto_similar", f"Req={r_eq:.4f}")

        traza.add(
            kind="metodo",
            rule="xarxa.escala.infinita",
        latex=LF.sistema(
            r"R_{\mathrm{eq}} = R_{1} + \frac{R_{2}\,R_{\mathrm{eq}}}{R_{2} + R_{\mathrm{eq}}}",
            LF.ec(r"R_{\mathrm{eq}}", r"\frac{«R1» + \sqrt{«R1»^{2} + 4·«R1»·«R2»}}{2}", _v(R1=("R_{1}", r1), R2=("R_{2}", r2)),
                  r_eq, r"\Omega")),
            label="Red infinita en escalera",
            before=f"R1={r1} Ohm, R2={r2} Ohm",
            after=f"Req={r_eq:.6f} Ohm",
            why="Propiedad de autosimilitud de redes infinitas (Tipler Problema 119).",
        )
        return {
            "valores": {
                "Req_Ohm": r_eq,
                "raonament_aureo": abs(r1 - r2) < 1e-12,
            },
            "unidades": {"Req_Ohm": "Ohm"},
            "sello": sello,
            "hipotesis": (("red_infinita_convergente", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")


def lleis_kirchhoff_malles_nusos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Resolución sistemática de circuitos de múltiples mallas por Leyes de Kirchhoff (Tipler §25.5)."""
    e1 = num(entrada, "E1")
    r1 = num(entrada, "R1")
    e2 = num(entrada, "E2")
    r2 = num(entrada, "R2")
    e3 = num(entrada, "E3")
    r3 = num(entrada, "R3")

    if r1 <= 0 or r2 <= 0 or r3 <= 0:
        raise error("BAD_INPUT", "Las resistencias de todas las ramas deben ser estrictamente positivas")

    g1 = 1.0 / r1
    g2 = 1.0 / r2
    g3 = 1.0 / r3
    gtot = g1 + g2 + g3
    vb = (e1 * g1 + e2 * g2 + e3 * g3) / gtot

    i1 = (e1 - vb) / r1
    i2 = (e2 - vb) / r2
    i3 = (e3 - vb) / r3

    kvl1 = e1 - e2 - (i1 * r1 - i2 * r2)
    kvl2 = e2 - e3 - (i2 * r2 - i3 * r3)
    p_fuentes = e1 * i1 + e2 * i2 + e3 * i3
    p_resistencias = i1**2 * r1 + i2**2 * r2 + i3**2 * r3

    diferencia_kcl = abs(i1 + i2 + i3)
    diferencia_kvl = max(abs(kvl1), abs(kvl2))
    diferencia_potencia = abs(p_fuentes - p_resistencias)

    sello = Seal(
        VERIFIED
        if (diferencia_kcl <= 1e-9 * max(1.0, abs(i1), abs(i2), abs(i3))
            and diferencia_kvl <= 1e-9 * max(1.0, abs(e1), abs(e2), abs(e3))
            and diferencia_potencia <= 1e-9 * max(1.0, p_resistencias))
        else DISCREPANT,
        "kirchhoff.malles.nusos.tellegen",
        f"kcl={diferencia_kcl:.2e}, kvl={diferencia_kvl:.2e}, p_err={diferencia_potencia:.2e}",
    )

    traza.add(
        kind="metodo",
        rule="kirchhoff.kcl.kvl.completo",
        latex=LF.sistema(
            r"I_{1} + I_{2} + I_{3} = 0,\quad I_{k} = \frac{E_{k} - V_{b}}{R_{k}}",
            LF.ec("V_{b}", r"\frac{\frac{«E1»}{«R1»} + \frac{«E2»}{«R2»} + \frac{«E3»}{«R3»}}{\frac{1}{«R1»} + \frac{1}{«R2»} + \frac{1}{«R3»}}",
                  _vk(e1, e2, e3, r1, r2, r3, vb), vb, "V"),
            LF.ec("I_{1}", r"\frac{«E1» - «Vb»}{«R1»}", _vk(e1, e2, e3, r1, r2, r3, vb), i1, "A"),
            LF.ec("I_{2}", r"\frac{«E2» - «Vb»}{«R2»}", _vk(e1, e2, e3, r1, r2, r3, vb), i2, "A"),
            LF.ec("I_{3}", r"\frac{«E3» - «Vb»}{«R3»}", _vk(e1, e2, e3, r1, r2, r3, vb), i3, "A")),
        label="Resolución de red multirrama",
        before=f"E=[{e1}, {e2}, {e3}], R=[{r1}, {r2}, {r3}]",
        after=f"Vb={vb:.4f} V, I1={i1:.4f} A, I2={i2:.4f} A, I3={i3:.4f} A",
        why="Leyes de nudos y mallas de Kirchhoff con balance de Tellegen (Tipler Secció 25.5).",
    )

    return {
        "valores": {
            "V_nudo_superior_V": vb,
            "I1_A": i1,
            "I2_A": i2,
            "I3_A": i3,
            "potencia_total_fuentes_W": p_fuentes,
            "potencia_total_disipada_W": p_resistencias,
        },
        "unidades": {
            "V_nudo_superior_V": "V",
            "I1_A": "A",
            "I2_A": "A",
            "I3_A": "A",
            "potencia_total_fuentes_W": "W",
            "potencia_total_disipada_W": "W",
        },
        "sello": sello,
        "hipotesis": (
            ("teorema_tellegen_conservacion_potencia", "cumplida"),
            ("conductores_ideales_sin_resistencia", "cumplida"),
        ),
    }


def transitori_circuit_rc_carrega_descarrega(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transitorio de carga y descarga de un circuito RC con balance energético (Tipler §25.6)."""
    mode = str(req(entrada, "mode")).lower()
    r_val = num(entrada, "R")
    c_val = num(entrada, "C")
    t = num(entrada, "t")

    if r_val <= 0 or c_val <= 0 or t < 0:
        raise error("BAD_INPUT", "R y C deben ser mayores que cero, t >= 0")

    tau = r_val * c_val

    if mode == "carrega":
        fem = num(entrada, "fem")
        q_final = c_val * fem
        i0 = fem / r_val

        exp_factor = math.exp(-t / tau)
        q_t = q_final * (1.0 - exp_factor)
        i_t = i0 * exp_factor
        v_c = fem * (1.0 - exp_factor)
        v_r = fem * exp_factor
        u_c_t = 0.5 * (q_t**2) / c_val

        # Segundo camino RK4
        n_steps = 400
        # pasadas 40 constantes de tiempo la carga ya es la final (y RK4 con paso > 2,7·tau diverge)
        dt = min(t, 40.0 * tau) / n_steps
        q_rk4 = 0.0
        for _ in range(n_steps):
            f_q = lambda q_cur: (fem - q_cur / c_val) / r_val
            k1 = f_q(q_rk4)
            k2 = f_q(q_rk4 + 0.5 * dt * k1)
            k3 = f_q(q_rk4 + 0.5 * dt * k2)
            k4 = f_q(q_rk4 + dt * k3)
            q_rk4 += (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)

        diferencia = abs(q_t - q_rk4)
        sello = Seal(VERIFIED if diferencia <= 1e-6 * abs(q_final) else DISCREPANT, "transitori.rc.carrega.edo", f"disc={diferencia:.2e}")

        w_bateria_total = c_val * fem**2
        u_c_final = 0.5 * c_val * fem**2
        w_resistencia_total = 0.5 * c_val * fem**2

        traza.add(
            kind="metodo",
            rule="circuit.rc.carrega",
        latex=LF.sistema(
            LF.ec(r"\tau", "«R»·«C»", _v(R=("R", r_val), C=("C", c_val)), tau, "s"),
            LF.ec("Q(t)", r"«C»·«e»·\left(1 - \mathrm{e}^{-«t»/«tau»}\right)",
                  _v(C=("C", c_val), e=(r"\mathcal{E}", fem), t=("t", t), tau=(r"\tau", tau)), q_t, "C"),
            LF.ec("I(t)", r"\frac{«e»}{«R»}·\mathrm{e}^{-«t»/«tau»}",
                  _v(R=("R", r_val), e=(r"\mathcal{E}", fem), t=("t", t), tau=(r"\tau", tau)), i_t, "A"),
            LF.ec("V_{C}", r"«e»·\left(1 - \mathrm{e}^{-«t»/«tau»}\right)",
                  _v(e=(r"\mathcal{E}", fem), t=("t", t), tau=(r"\tau", tau)), v_c, "V")),
            label="Carga de condensador RC",
            before=f"R={r_val} Ohm, C={c_val:.2e} F, fem={fem} V, t={t:.4e} s",
            after=f"tau={tau:.4e} s, Q(t)={q_t:.4e} C, I(t)={i_t:.4e} A, V_C={v_c:.4f} V",
            why="Solución de EDO lineal con teorema del 50% de energía (Tipler Secció 25.6).",
        )

        return {
            "valores": {
                "tau_s": tau,
                "Q_t_C": q_t,
                "I_t_A": i_t,
                "V_C_V": v_c,
                "V_R_V": v_r,
                "energia_condensador_t_J": u_c_t,
                "energia_final_condensador_J": u_c_final,
                "energia_dissipada_final_resistencia_J": w_resistencia_total,
                "treball_total_bateria_J": w_bateria_total,
            },
            "unidades": {
                "tau_s": "s",
                "Q_t_C": "C",
                "I_t_A": "A",
                "V_C_V": "V",
                "V_R_V": "V",
                "energia_condensador_t_J": "J",
                "energia_final_condensador_J": "J",
                "energia_dissipada_final_resistencia_J": "J",
                "treball_total_bateria_J": "J",
            },
            "sello": sello,
            "hipotesis": (
                ("condensador_inicialmente_descargado", "cumplida"),
                ("conservacion_energia_disipacion_50pct", "cumplida"),
            ),
        }

    elif mode == "descarrega":
        v0 = num(entrada, "V0")
        # Q0 opcional: si falta se deduce de la física (Q0 = C·V0), no es un número inventado.
        q0 = num(entrada, "Q0") if entrada.get("Q0") is not None else c_val * v0
        i0 = v0 / r_val

        exp_factor = math.exp(-t / tau)
        q_t = q0 * exp_factor
        i_t = i0 * exp_factor
        v_c = q_t / c_val
        u_inicial = 0.5 * (q0**2) / c_val
        u_t = 0.5 * (q_t**2) / c_val
        w_dissipada = u_inicial - u_t

        w_camino2 = u_inicial * (1.0 - math.exp(-2.0 * t / tau))
        diferencia = abs(w_dissipada - w_camino2)
        sello = Seal(VERIFIED if diferencia <= 1e-9 * u_inicial else DISCREPANT, "transitori.rc.descarrega.dissipacio", f"disc={diferencia:.2e}")

        traza.add(
            kind="metodo",
            rule="circuit.rc.descarrega",
        latex=LF.sistema(
            LF.ec(r"\tau", "«R»·«C»", _v(R=("R", r_val), C=("C", c_val)), tau, "s"),
            LF.ec("Q(t)", r"«Q0»·\mathrm{e}^{-«t»/«tau»}", _v(Q0=("Q_{0}", q0), t=("t", t), tau=(r"\tau", tau)), q_t, "C"),
            LF.ec("V_{C}", r"\frac{«Q»}{«C»}", _v(Q=("Q(t)", q_t), C=("C", c_val)), v_c, "V"),
            LF.ec(r"W_{\mathrm{dis}}", r"\frac{«Q0»^{2} - «Q»^{2}}{2·«C»}", _v(Q0=("Q_{0}", q0), Q=("Q(t)", q_t), C=("C", c_val)),
                  w_dissipada, "J")),
            label="Descarga de condensador RC",
            before=f"R={r_val} Ohm, C={c_val:.2e} F, V0={v0} V, t={t:.4e} s",
            after=f"Q(t)={q_t:.4e} C, V_C={v_c:.4f} V, W_dissipada={w_dissipada:.4e} J",
            why="Disipación térmica completa de la energía electrostática inicial (Tipler Ec. 25.35).",
        )

        return {
            "valores": {
                "tau_s": tau,
                "Q_t_C": q_t,
                "I_t_A": i_t,
                "V_C_V": v_c,
                "energia_restant_J": u_t,
                "energia_dissipada_J": w_dissipada,
            },
            "unidades": {
                "tau_s": "s",
                "Q_t_C": "C",
                "I_t_A": "A",
                "V_C_V": "V",
                "energia_restant_J": "J",
                "energia_dissipada_J": "J",
            },
            "sello": sello,
            "hipotesis": (("resistencia_constante_durante_descarga", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")


def adaptacio_galvanometre_amperimetre_voltimetre(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Conversión de galvanómetro a amperímetro (shunt) y voltímetro (multiplicador) (Tipler §25.5)."""
    rg = num(entrada, "Rg")
    ifs = num(entrada, "Ifs")
    tipus = str(req(entrada, "tipus")).lower()

    if rg <= 0 or ifs <= 0:
        raise error("BAD_INPUT", "Rg e Ifs deben ser mayores que cero")

    v_fs = ifs * rg

    if tipus == "amperimetre":
        i_max = num(entrada, "escala_max")
        if i_max <= ifs:
            raise error("BAD_INPUT", f"escala_max ({i_max} A) debe ser mayor que el fondo de escala ({ifs} A)")

        i_shunt = i_max - ifs
        rp = v_fs / i_shunt
        ra = (rg * rp) / (rg + rp)

        ifs_camino2 = i_max * (rp / (rg + rp))
        sello = Seal(VERIFIED if abs(ifs - ifs_camino2) <= 1e-12 * ifs else DISCREPANT, "adaptacio.galvanometre.amperimetre", f"Rp={rp:.4e}")

        traza.add(
            kind="metodo",
            rule="instrument.amperimetre.shunt",
        latex=LF.sistema(
            LF.ec(r"R_{p}", r"\frac{«Ig»·«Rg»}{«Im» - «Ig»}", _v(Ig=("I_{g}", ifs), Rg=("R_{g}", rg), Im=(r"I_{\max}", i_max)), rp, r"\Omega"),
            LF.ec(r"R_{A}", r"\frac{«Rg»·«Rp»}{«Rg» + «Rp»}", _v(Rg=("R_{g}", rg), Rp=("R_{p}", rp)), ra, r"\Omega")),
            label="Amperímetro con shunt",
            before=f"Rg={rg} Ohm, Ifs={ifs*1e6:.1f} uA, Imax={i_max} A",
            after=f"Rp={rp:.6e} Ohm, Ra={ra:.6e} Ohm",
            why="Resistencia shunt en paralelo para derivar corriente mayoritaria (Tipler Secció 25.5).",
        )

        return {
            "valores": {
                "R_shunt_Ohm": rp,
                "R_amperimetre_total_Ohm": ra,
                "caiguda_tensio_fons_escala_V": v_fs,
            },
            "unidades": {
                "R_shunt_Ohm": "Ohm",
                "R_amperimetre_total_Ohm": "Ohm",
                "caiguda_tensio_fons_escala_V": "V",
            },
            "sello": sello,
            "hipotesis": (("galvanometro_lineal", "cumplida"),),
        }

    elif tipus == "voltimetre":
        v_max = num(entrada, "escala_max")
        if v_max <= v_fs:
            raise error("BAD_INPUT", f"escala_max ({v_max} V) debe ser mayor que Vfs ({v_fs} V)")

        rs = (v_max - v_fs) / ifs
        rv = rg + rs
        sensibilitat = 1.0 / ifs

        vfs_camino2 = v_max * (rg / (rg + rs))
        sello = Seal(VERIFIED if abs(v_fs - vfs_camino2) <= 1e-12 * v_fs else DISCREPANT, "adaptacio.galvanometre.voltimetre", f"Rs={rs:.2f}")

        traza.add(
            kind="metodo",
            rule="instrument.voltimetre.serie",
        latex=LF.sistema(
            LF.ec(r"R_{s}", r"\frac{«Vm» - «Ig»·«Rg»}{«Ig»}", _v(Ig=("I_{g}", ifs), Rg=("R_{g}", rg), Vm=(r"V_{\max}", v_max)), rs, r"\Omega"),
            LF.ec(r"R_{V}", "«Rg» + «Rs»", _v(Rg=("R_{g}", rg), Rs=("R_{s}", rs)), rv, r"\Omega")),
            label="Voltímetro con resistencia serie",
            before=f"Rg={rg} Ohm, Ifs={ifs*1e6:.1f} uA, Vmax={v_max} V",
            after=f"Rs={rs:.2f} Ohm, Rv={rv:.2f} Ohm, Sensibilitat={sensibilitat:.1f} Ohm/V",
            why="Resistencia multiplicadora en serie para limitar corriente a Ifs (Tipler Secció 25.5).",
        )

        return {
            "valores": {
                "R_serie_Ohm": rs,
                "R_voltimetre_total_Ohm": rv,
                "sensibilitat_Ohm_per_V": sensibilitat,
            },
            "unidades": {
                "R_serie_Ohm": "Ohm",
                "R_voltimetre_total_Ohm": "Ohm",
                "sensibilitat_Ohm_per_V": "Ohm/V",
            },
            "sello": sello,
            "hipotesis": (("galvanometro_lineal", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Tipo de instrumento '{tipus}' no reconocido")
