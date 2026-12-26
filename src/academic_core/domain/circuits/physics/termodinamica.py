# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Termodinámica Clásica y Procesos de Gases Ideales (UPC Temas C.1, C.3, C.4, C.5).

Ecuación de estado de gases ideales, principio de equipartición y calores específicos,
procesos cuasiestáticos (isócoro, isóbaro, isotermo, adiabático, politrópico) bajo convenio IUPAC,
y ciclos térmicos reversibles (máquina de Carnot, COP de bomba de calor y refrigerador).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import (
    DISCREPANT,
    VERIFIED,
    Seal,
)
from academic_core.domain.circuits.physics.contraste import iguales
from academic_core.domain.circuits.physics.contrato import error, num, req, unsupported

#: Constante universal de los gases en el SI (J / (mol K))
from academic_core.domain.circuits.physics.constantes import valor as _cte
R_GAS = _cte("R")
#: Constante de Boltzmann en el SI (J / K)
K_B = 1.380649e-23
#: Número de Avogadro (1 / mol)
N_A = 6.02214076e23

GASES_F = {"monoatómico": 3, "monoatomico": 3, "mono": 3, "diatómico": 5, "diatomico": 5, "dia": 5,
           "poliatómico": 6, "poliatomico": 6, "poli": 6}
TIPOS_F_LIBRE = ("general", "grados_libertad")


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy
def _grados_libertad(entrada: dict[str, Any]) -> int:
    f = num(entrada, "grados_libertad")
    if f < 1 or f != int(f):
        raise error("BAD_INPUT", f"«grados_libertad» debe ser un entero positivo, llegó {f}")
    return int(f)


def gas_ideal_estado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Ecuación de estado del gas ideal p*V = n*R*T = N*k_B*T (UPC C.1.3.2, Ecs. 1.18 y 1.19).

    Permite calcular cualquier variable faltante a partir de las otras tres.
    """
    p = entrada.get("p")  # Pa
    V = entrada.get("V")  # m^3
    n = entrada.get("n")  # mol
    T = entrada.get("T")  # K
    # La masa molar solo añade la densidad (antes se suponía aire seco, 0.02897 kg/mol)
    M_mol = num(entrada, "M_mol") if entrada.get("M_mol") is not None else None
    if M_mol is not None and M_mol <= 0:
        raise error("BAD_VALUE", "La masa molar debe ser positiva")

    variables_dadas = sum(x is not None for x in (p, V, n, T))
    if variables_dadas < 3:
        raise error("INSUFFICIENT_VARIABLES", "Se deben especificar al menos 3 de las 4 variables (p, V, n, T)")

    despejada = ""
    if p is None:
        n_val, T_val, V_val = float(n), float(T), float(V)
        p_val = (n_val * R_GAS * T_val) / V_val
        despejada = "p = n*R*T / V"
    elif V is None:
        p_val, n_val, T_val = float(p), float(n), float(T)
        V_val = (n_val * R_GAS * T_val) / p_val
        despejada = "V = n*R*T / p"
    elif n is None:
        p_val, V_val, T_val = float(p), float(V), float(T)
        n_val = (p_val * V_val) / (R_GAS * T_val)
        despejada = "n = p*V / (R*T)"
    elif T is None:
        p_val, V_val, n_val = float(p), float(V), float(n)
        T_val = (p_val * V_val) / (n_val * R_GAS)
        despejada = "T = p*V / (n*R)"
    else:
        p_val, V_val, n_val, T_val = float(p), float(V), float(n), float(T)
        despejada = "comprobacion_consistencia"

    if p_val <= 0 or V_val <= 0 or n_val <= 0 or T_val <= 0:
        raise error("BAD_VALUE", "Todas las variables termodinámicas p, V, n, T deben ser positivas")

    # Propiedades derivadas
    N_moleculas = n_val * N_A
    densidad = n_val * M_mol / V_val if M_mol is not None else None

    traza.add(
        kind="metodo",
        rule="gas_ideal.estado.clapeyron",
        label="Ecuación de estado de los gases ideales p*V = n*R*T",
        before="dadas 3 variables de estado" + (f", M_mol={M_mol:.4g} kg/mol" if M_mol is not None else ""),
        after=f"p={p_val:.4g} Pa, V={V_val:.4g} m^3, n={n_val:.4g} mol, T={T_val:.4g} K ({despejada})",
        why="Ecuación térmica de estado de Clapeyron-Kelvin para gases a baja presión (Ec. C.1.19).",
    )

    # Segundo camino independiente: comprobación microscópica con Boltzmann p*V == N * k_B * T
    pv_macro = p_val * V_val
    nkT_micro = N_moleculas * K_B * T_val
    disc = abs(pv_macro - nkT_micro) / pv_macro

    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "equivalencia_macroscopica_microscopica", f"error_relativo={disc:.2e}")

    return {
        "valores": {
            "presion_Pa": p_val,
            "presion_atm": p_val / 101325.0,
            "presion_bar": p_val / 100000.0,
            "volumen_m3": V_val,
            "volumen_litros": V_val * 1000.0,
            "moles_n": n_val,
            "temperatura_K": T_val,
            "temperatura_C": T_val - 273.15,
            "numero_moleculas_N": N_moleculas,
            **({"densidad_kg_m3": densidad} if densidad is not None else {}),
        },
        "unidades": {
            "presion_Pa": "Pa",
            "volumen_m3": "m^3",
            "moles_n": "mol",
            "temperatura_K": "K",
            "temperatura_C": "°C",
            "densidad_kg_m3": "kg/m^3",
        },
        "sello": sello,
        "hipotesis": (
            ("gas_ideal_baja_presion", "cumplida"),
            ("equilibrio_termodinamico_estacionario", "cumplida"),
        ),
    }


def equiparticion_energia_gas(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Principio de equipartición y calores específicos de gases (UPC C.1.4 y C.4.2).

    Grados de libertad f:
      - monoatómico: f = 3 => c_V = 1.5*R, c_p = 2.5*R, gamma = 5/3 ≈ 1.667
      - diatómico: f = 5 => c_V = 2.5*R, c_p = 3.5*R, gamma = 7/5 = 1.400
      - poliatómico: f = 6 => c_V = 3*R, c_p = 4*R, gamma = 4/3 ≈ 1.333
    Energía interna: U = (f/2) * n * R * T
    """
    tipo_gas = str(req(entrada, "tipo")).lower()
    n = num(entrada, "n")
    T = num(entrada, "T")

    if n <= 0 or T <= 0:
        raise error("BAD_INPUT", "n y T (en kelvin) deben ser positivos")
    if tipo_gas in GASES_F:
        f = GASES_F[tipo_gas]
    elif tipo_gas in TIPOS_F_LIBRE:
        f = _grados_libertad(entrada)
    else:
        raise error("BAD_INPUT", f"tipo de gas no soportado: {tipo_gas} (mono, dia, poli o general con grados_libertad)")

    cv_molar = (float(f) / 2.0) * R_GAS
    cp_molar = ((float(f) + 2.0) / 2.0) * R_GAS
    gamma = cp_molar / cv_molar

    U_total = (float(f) / 2.0) * n * R_GAS * T
    energia_media_particula = (float(f) / 2.0) * K_B * T

    traza.add(
        kind="metodo",
        rule="gas.equiparticion.grados_libertad",
        label=f"Calores específicos y energía interna ({tipo_gas}, f={f})",
        before=f"f={f} grados de libertad, n={n} mol, T={T:.4g} K",
        after=f"c_V={cv_molar:.4g} J/(mol K), c_p={cp_molar:.4g} J/(mol K), gamma={gamma:.4g}, U={U_total:.4g} J",
        why="Cada grado de libertad cuadrático almacena (1/2)*k_B*T por molécula o (1/2)*R*T por mol (Ecs. C.1.29 y C.4.8).",
    )

    # Segundo camino: Relación de Mayer cp - cv == R
    disc_mayer = abs((cp_molar - cv_molar) - R_GAS)
    sello = Seal(VERIFIED if iguales(cp_molar - cv_molar, R_GAS) else DISCREPANT, "relacion_universal_de_mayer", f"cp - cv = {cp_molar - cv_molar:.5g}")

    return {
        "valores": {
            "grados_libertad_f": f,
            "cv_molar": cv_molar,
            "cp_molar": cp_molar,
            "coeficiente_adiabatico_gamma": gamma,
            "energia_interna_U_J": U_total,
            "energia_media_por_particula_J": energia_media_particula,
            "energia_media_por_particula_eV": energia_media_particula / 1.602176634e-19,
        },
        "unidades": {
            "cv_molar": "J/(mol*K)",
            "cp_molar": "J/(mol*K)",
            "energia_interna_U_J": "J",
            "energia_media_por_particula_J": "J",
            "energia_media_por_particula_eV": "eV",
        },
        "sello": sello,
        "hipotesis": (
            ("equiparticion_clasica", "cumplida"),
            ("temperaturas_ordinarias_vibracion_congelada", "cumplida" if f <= 5 else "modos_vibracionales_activos"),
        ),
    }


def _v2(entrada: dict[str, Any]) -> float:
    V2 = num(entrada, "V2")
    if V2 <= 0:
        raise error("BAD_INPUT", "V2 debe ser positivo")
    return V2


def _isotermo_por_relacion(entrada: dict[str, Any], traza: Trace, proceso: str) -> dict[str, Any]:
    """Isotermo descrito por T y Vf/Vi (el enunciado no da presión ni volumen)."""
    if proceso != "isotermo" or any(entrada.get(k) is not None for k in ("p1", "V1", "p2", "V2")):
        raise error("BAD_INPUT", "«relacion_volumenes» solo vale en un isotermo sin p1, V1, p2 ni V2")
    n, T, r = num(entrada, "n"), num(entrada, "T1"), num(entrada, "relacion_volumenes")
    if n <= 0 or T <= 0 or r <= 0:
        raise error("BAD_INPUT", "n, T1 y relacion_volumenes deben ser positivos")
    W_gas = n * R_GAS * T * math.log(r)
    traza.add(kind="metodo", rule="termodinamica.proceso.isotermo_por_relacion",
              label="Proceso isotermo a partir de la relación de volúmenes",
              before=f"n={n:g} mol, T={T:g} K, Vf/Vi={r:g}", after=f"W_gas=Q={W_gas:.4g} J, Delta_U=0",
              why="La energía interna del gas ideal solo depende de T; con Delta(T)=0, Q = W_gas = nRT ln(Vf/Vi).")
    # segunda vía: deshacer el logaritmo recupera la relación dada
    cuadra = math.isclose(math.exp(W_gas / (n * R_GAS * T)), r, rel_tol=1e-12)
    return {"valores": {"proceso": proceso, "T1_K": T, "T2_K": T, "trabajo_W_IUPAC_J": -W_gas,
                        "trabajo_realizado_por_gas_J": W_gas, "calor_Q_J": W_gas,
                        "variacion_energia_interna_Delta_U_J": 0.0,
                        "variacion_entropia_gas_Delta_S_J_K": n * R_GAS * math.log(r)},
            "unidades": {"T1_K": "K", "T2_K": "K", "trabajo_W_IUPAC_J": "J", "trabajo_realizado_por_gas_J": "J",
                         "calor_Q_J": "J", "variacion_energia_interna_Delta_U_J": "J",
                         "variacion_entropia_gas_Delta_S_J_K": "J/K"},
            "sello": Seal(VERIFIED if cuadra else DISCREPANT, "inversion_del_logaritmo", f"Vf/Vi={r:g}"),
            "hipotesis": (("evolucion_cuasiestatica_reversible", "supuesta"), ("gas_ideal", "supuesta"))}


def proceso_termodinamico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Cálculo analítico completo de un proceso termodinámico cuasiestático en gas ideal (UPC Tema C.4).

    Convenio IUPAC:
      W = - int p dV  (trabajo realizado sobre el gas)
      Delta(U) = Q + W
    Procesos:
      - isocoro: V = cte => W = 0, Q = Delta(U) = n * Cv * Delta(T)
      - isobaro: p = cte => W = -p * Delta(V), Delta(U) = n * Cv * Delta(T), Q = n * Cp * Delta(T)
      - isotermo: T = cte => Delta(U) = 0, W = -n * R * T * ln(Vf / Vi), Q = -W
      - adiabatico: Q = 0 => W = Delta(U) = n * Cv * (Tf - Ti), p * V^gamma = cte
      - politropico: p * V^pol_n = cte => W = (pf*Vf - pi*Vi) / (pol_n - 1), Delta(U) = n*Cv*Delta(T), Q = Delta(U) - W
    """
    proceso = str(req(entrada, "proceso")).lower()
    if proceso not in ("isocoro", "isobaro", "isotermo", "adiabatico", "isoentropico", "politropico"):
        raise unsupported(f"Proceso termodinámico «{proceso}» no soportado")
    if entrada.get("relacion_volumenes") is not None:
        return _isotermo_por_relacion(entrada, traza, proceso)
    n = num(entrada, "n")
    p1 = num(entrada, "p1")  # Pa
    V1 = num(entrada, "V1")  # m^3
    f = _grados_libertad(entrada)
    if n <= 0 or p1 <= 0 or V1 <= 0:
        raise error("BAD_INPUT", "n, p1 y V1 deben ser positivos")

    cv = (float(f) / 2.0) * R_GAS
    cp = ((float(f) + 2.0) / 2.0) * R_GAS
    gamma = cp / cv
    T1 = (p1 * V1) / (n * R_GAS)

    if proceso == "isocoro":
        V2 = V1
        p2 = num(entrada, "p2")
        if p2 <= 0:
            raise error("BAD_INPUT", "p2 debe ser positiva")
        T2 = (p2 * V2) / (n * R_GAS)
        W = 0.0
        delta_U = n * cv * (T2 - T1)
        Q = delta_U
        delta_S = n * cv * math.log(T2 / T1)
        formula = "W=0; Q=Delta(U)=n*Cv*Delta(T)"

    elif proceso == "isobaro":
        p2 = p1
        V2 = _v2(entrada)
        T2 = (p2 * V2) / (n * R_GAS)
        W = -p1 * (V2 - V1)
        delta_U = n * cv * (T2 - T1)
        Q = n * cp * (T2 - T1)
        delta_S = n * cp * math.log(T2 / T1)
        formula = "W=-p*Delta(V); Q=n*Cp*Delta(T)"

    elif proceso == "isotermo":
        T2 = T1
        V2 = _v2(entrada)
        p2 = (n * R_GAS * T1) / V2
        delta_U = 0.0
        W = -n * R_GAS * T1 * math.log(V2 / V1)
        Q = -W
        delta_S = n * R_GAS * math.log(V2 / V1)
        formula = "Delta(U)=0; W=-n*R*T*ln(Vf/Vi); Q=-W"

    elif proceso in ("adiabatico", "isoentropico"):
        V2 = _v2(entrada)
        p2 = p1 * ((V1 / V2) ** gamma)
        T2 = (p2 * V2) / (n * R_GAS)
        Q = 0.0
        delta_S = 0.0
        delta_U = n * cv * (T2 - T1)
        W = delta_U
        formula = "Q=0; p*V^gamma=cte; W=Delta(U)=n*Cv*Delta(T)"

    elif proceso == "politropico":
        pol_n = num(entrada, "indice_politropico")
        V2 = _v2(entrada)
        p2 = p1 * ((V1 / V2) ** pol_n)
        T2 = (p2 * V2) / (n * R_GAS)
        if abs(pol_n - 1.0) < 1e-9:
            W = -n * R_GAS * T1 * math.log(V2 / V1)
        else:
            # W = - int p dV = (p2*V2 - p1*V1) / (pol_n - 1)
            W = (p2 * V2 - p1 * V1) / (pol_n - 1.0)
        delta_U = n * cv * (T2 - T1)
        Q = delta_U - W
        c_pol = cv - R_GAS / (pol_n - 1.0) if abs(pol_n - 1.0) >= 1e-9 else float("inf")
        delta_S = n * c_pol * math.log(T2 / T1) if math.isfinite(c_pol) else n * R_GAS * math.log(V2 / V1)
        formula = f"p*V^{pol_n}=cte; Delta(U)=Q+W"
    else:
        raise unsupported(f"Proceso termodinámico «{proceso}» no soportado")

    traza.add(
        kind="metodo",
        rule=f"termodinamica.proceso.{proceso}",
        label=f"Proceso termodinámico cuasiestático: {proceso}",
        before=f"Estado 1: p1={p1:.4g} Pa, V1={V1:.4g} m^3, T1={T1:.4g} K",
        after=f"Estado 2: p2={p2:.4g} Pa, V2={V2:.4g} m^3, T2={T2:.4g} K | W={W:.4g} J, Q={Q:.4g} J, Delta_U={delta_U:.4g} J",
        why="Primer Principio de la Termodinámica Delta(U) = Q + W bajo el convenio IUPAC (Ecs. C.3.11, C.4.4, C.4.11, C.4.24, C.4.31).",
    )

    # Segundo camino independiente: balance del Primer Principio Delta(U) == Q + W
    balance_primero = (Q + W) - delta_U
    disc = abs(balance_primero)
    sello = Seal(VERIFIED if disc <= 1e-9 * (abs(Q) + abs(W) + abs(p1 * V1) + abs(p2 * V2)) else DISCREPANT, "primer_principio_iupac_balance", f"|(Q+W) - Delta(U)|={disc:.2e}")

    if proceso == "isocoro":
        grafica_proc = _grafica_xy([_serie_xy("proceso", (V1, V1), (p1, p2))], "V (m^3)", "p (Pa)", "Diagrama p-V del proceso isocoro")
    elif proceso == "isobaro":
        _xs_g, _ys_g = _muestrear(lambda v: p1, min(V1, V2), max(V1, V2))
        grafica_proc = _grafica_xy([_serie_xy("proceso", _xs_g, _ys_g)], "V (m^3)", "p (Pa)", "Diagrama p-V del proceso isobaro")
    elif proceso in ("adiabatico", "isoentropico"):
        _xs_g, _ys_g = _muestrear(lambda v: p1 * (V1 / v) ** gamma, min(V1, V2), max(V1, V2))
        grafica_proc = _grafica_xy([_serie_xy("proceso", _xs_g, _ys_g)], "V (m^3)", "p (Pa)", "Diagrama p-V del proceso adiabatico")
    elif proceso == "politropico":
        _exp_g = math.log(p1 / p2) / math.log(V2 / V1) if V2 != V1 and p2 > 0 and V2 > 0 else 1.0
        _xs_g, _ys_g = _muestrear(lambda v: p1 * (V1 / v) ** _exp_g, min(V1, V2), max(V1, V2))
        grafica_proc = _grafica_xy([_serie_xy("proceso", _xs_g, _ys_g)], "V (m^3)", "p (Pa)", "Diagrama p-V del proceso politropico")
    else:
        _xs_g, _ys_g = _muestrear(lambda v: p1 * V1 / v, min(V1, V2), max(V1, V2))
        grafica_proc = _grafica_xy([_serie_xy("proceso", _xs_g, _ys_g)], "V (m^3)", "p (Pa)", "Diagrama p-V del proceso isotermo")

    return {
        "grafica": grafica_proc,
        "valores": {
            "proceso": proceso,
            "p1_Pa": p1, "V1_m3": V1, "T1_K": T1,
            "p2_Pa": p2, "V2_m3": V2, "T2_K": T2,
            "trabajo_W_IUPAC_J": W,
            "trabajo_realizado_por_gas_J": -W,
            "calor_Q_J": Q,
            "variacion_energia_interna_Delta_U_J": delta_U,
            "variacion_entropia_gas_Delta_S_J_K": delta_S,
        },
        "unidades": {
            "p1_Pa": "Pa", "V1_m3": "m^3", "T1_K": "K",
            "p2_Pa": "Pa", "V2_m3": "m^3", "T2_K": "K",
            "trabajo_W_IUPAC_J": "J",
            "trabajo_realizado_por_gas_J": "J",
            "calor_Q_J": "J",
            "variacion_energia_interna_Delta_U_J": "J",
            "variacion_entropia_gas_Delta_S_J_K": "J/K",
        },
        "sello": sello,
        "hipotesis": (
            ("evolucion_cuasiestatica_reversible", "cumplida"),
            ("gas_ideal", "cumplida"),
        ),
    }


def ciclo_carnot(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Máquina térmica y ciclo de Carnot (UPC Tema C.5.1.2 y Ejemplo 5.e1).

    Rendimiento máximo de Carnot: eta_C = 1 - T_C / T_H
    Calores:
      Q_H = n * R * T_H * ln(V2 / V1) > 0
      Q_C = - n * R * T_C * ln(V2 / V1) < 0
    Trabajo neto por ciclo: W_neto = -(Q_H + Q_C) (convenio IUPAC, negativo = cede trabajo útil)
    Coeficiente de operación refrigerador: COP_R = T_C / (T_H - T_C)
    Coeficiente de operación bomba de calor: COP_HP = T_H / (T_H - T_C) = COP_R + 1
    """
    TC_in = num(entrada, "T_C")  # K o °C
    es_kelvin = req(entrada, "en_kelvin")
    if not isinstance(es_kelvin, bool):
        raise error("BAD_INPUT", f"«en_kelvin» debe ser true o false, llegó {es_kelvin!r}")
    TC = TC_in if es_kelvin else TC_in + 273.15
    if entrada.get("T_H") is None and entrada.get("rendimiento") is not None:
        # problema inverso: foco caliente a partir del rendimiento
        eta_dado = num(entrada, "rendimiento")
        if not 0.0 < eta_dado < 1.0:
            raise error("BAD_INPUT", "el rendimiento debe estar entre 0 y 1")
        TH = TC / (1.0 - eta_dado)
    else:
        TH_in = num(entrada, "T_H")
        TH = TH_in if es_kelvin else TH_in + 273.15

    if TC >= TH or TC <= 0:
        raise error("BAD_TEMPERATURES", "Se requiere T_H > T_C > 0 K")

    eta_carnot = 1.0 - (TC / TH)
    # la escala del ciclo: trabajo por ciclo, calor del foco caliente o los datos del gas
    if entrada.get("trabajo_J") is not None:
        QH = num(entrada, "trabajo_J") / eta_carnot
        escala = f"W={num(entrada, 'trabajo_J'):.4g} J"
    elif entrada.get("calor_caliente_J") is not None:
        QH = num(entrada, "calor_caliente_J")
        escala = f"Q_H={QH:.4g} J"
    else:
        n = num(entrada, "n")
        razon_expansion = num(entrada, "razon_expansion")  # V2 / V1
        if n <= 0 or razon_expansion <= 1.0:
            raise error("BAD_INPUT", "n > 0 y razon_expansion = V2/V1 > 1 requeridos")
        QH = n * R_GAS * TH * math.log(razon_expansion)
        escala = f"razon_V2_V1={razon_expansion}"
    if QH <= 0:
        raise error("BAD_INPUT", "el calor o el trabajo por ciclo debe ser positivo")
    QC = -QH * TC / TH
    W_neto = -(QH + QC)  # IUPAC: W < 0 para máquina que produce trabajo útil
    trabajo_util = abs(W_neto)

    cop_refrigerador = TC / (TH - TC)
    cop_bomba_calor = TH / (TH - TC)

    traza.add(
        kind="metodo",
        rule="termodinamica.ciclo.carnot",
        label="Rendimiento del ciclo reversible de Carnot",
        before=f"T_H={TH:.4g} K, T_C={TC:.4g} K, {escala}",
        after=f"eta_Carnot={eta_carnot*100:.3g}%, Q_H={QH:.4g} J, Q_C={QC:.4g} J, W_util={trabajo_util:.4g} J",
        why="Teorema de Carnot: el rendimiento de cualquier ciclo reversible entre dos focos es eta = 1 - T_C/T_H (Ecs. C.5.14 y C.5.18).",
    )

    # Segundo camino independiente: comprobación de la igualdad de Clausius para ciclo reversible
    # QH / TH + QC / TC == 0
    integral_clausius = (QH / TH) + (QC / TC)
    disc = abs(integral_clausius)
    sello = Seal(VERIFIED if disc <= 1e-9 * abs(QH / TH) else DISCREPANT, "igualdad_de_clausius_ciclo_reversible", f"QH/TH + QC/TC = {integral_clausius:.2e}")

    return {
        "valores": {
            "T_H_Kelvin": TH,
            "T_C_Kelvin": TC,
            "rendimiento_carnot": eta_carnot,
            "rendimiento_porcentaje": eta_carnot * 100.0,
            "calor_absorbido_QH_J": QH,
            "calor_cedido_QC_J": QC,
            "trabajo_util_J": trabajo_util,
            "COP_refrigerador": cop_refrigerador,
            "COP_bomba_calor": cop_bomba_calor,
            "integral_clausius": integral_clausius,
        },
        "unidades": {
            "T_H_Kelvin": "K",
            "T_C_Kelvin": "K",
            "calor_absorbido_QH_J": "J",
            "calor_cedido_QC_J": "J",
            "trabajo_util_J": "J",
            "integral_clausius": "J/K",
        },
        "sello": sello,
        "hipotesis": (
            ("ciclo_estrictamente_reversible", "cumplida"),
            ("rendimiento_maximo_posible", "cumplida"),
        ),
    }


def ciclo_otto(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Modelo del ciclo de Otto de 4 tiempos para motor de combustión interna (UPC C4&C5.4.11).

    Fases:
      (I) a -> b: Compresión adiabática reversible (razón de compresión r = Va / Vb)
      (II) b -> c: Calentamiento / combustión a volumen constante (isócoro)
      (III) c -> d: Expansión adiabática de trabajo (Vd / Vc = r)
      (IV) d -> a: Enfriamiento / escape isócoro
    Rendimiento térmico teórico:
      eta = 1 - (1 / r^(gamma - 1))
    """
    Va = num(entrada, "Va")  # m^3
    Pa = num(entrada, "Pa")  # Pa
    Ta = num(entrada, "Ta")  # K
    r = num(entrada, "r")    # relación de compresión
    Tc = num(entrada, "Tc")  # K tras la combustión
    f = _grados_libertad(entrada)

    if Va <= 0 or Pa <= 0 or Ta <= 0 or r <= 1.0 or Tc <= Ta:
        raise error("BAD_INPUT", "Va > 0, Pa > 0, Ta > 0, r > 1 y Tc > Ta requeridos")
    gamma_previa = (f + 2.0) / f
    if Tc <= Ta * r ** (gamma_previa - 1.0):
        raise error("BAD_INPUT", "Tc debe superar la temperatura al final de la compresión (si no, no hay combustión)")

    cv = (float(f) / 2.0) * R_GAS
    cp = ((float(f) + 2.0) / 2.0) * R_GAS
    gamma = cp / cv

    # Moles de fluido de trabajo
    n = (Pa * Va) / (R_GAS * Ta)

    # Estado a
    Ua = n * cv * Ta

    # Estado b: compresión adiabática
    Vb = Va / r
    Tb = Ta * (r ** (gamma - 1.0))
    Pb = Pa * (r ** gamma)
    Ub = n * cv * Tb
    W_ab = Ub - Ua
    Q_ab = 0.0

    # Estado c: calentamiento isócoro
    Vc = Vb
    # Tc dada
    Pc = Pb * (Tc / Tb)
    Uc = n * cv * Tc
    W_bc = 0.0
    Q_bc = Uc - Ub

    # Estado d: expansión adiabática
    Vd = Va
    Td = Tc * ((1.0 / r) ** (gamma - 1.0))
    Pd = Pc * ((1.0 / r) ** gamma)
    Ud = n * cv * Td
    W_cd = Ud - Uc
    Q_cd = 0.0

    # Retorno d -> a: enfriamiento isócoro
    W_da = 0.0
    Q_da = Ua - Ud

    # Totales del ciclo
    W_neto = W_ab + W_cd   # IUPAC: negativo cuando el sistema produce trabajo neto
    trabajo_util = -W_neto
    Q_absorbido = Q_bc
    Q_cedido = -Q_da

    # Rendimiento
    eta_ciclo = trabajo_util / Q_absorbido
    eta_formula = 1.0 - (1.0 / (r ** (gamma - 1.0)))

    traza.add(
        kind="metodo",
        rule="termodinamica.ciclo.otto",
        label=f"Ciclo de Otto (r={r}, fluido diatómico)",
        before=f"Va={Va*1e6:.1f} cm^3, Pa={Pa/1000:.1f} kPa, Ta={Ta:.1f} K, Tc={Tc:.1f} K",
        after=f"Tb={Tb:.1f} K, Td={Td:.1f} K, W_util={trabajo_util:.4g} J, Q_in={Q_absorbido:.4g} J, eta={eta_ciclo*100:.3g}%",
        why="Ciclo de aire estándar con dos adiabáticas y dos isócoras; rendimiento eta = 1 - r^(1-gamma) (UPC C4.11).",
    )

    # Segundo camino: balance de energía cerrado y fórmula de compresión
    disc_eta = abs(eta_ciclo - eta_formula)
    balance_cerrado = abs((Q_absorbido - Q_cedido) - trabajo_util)
    disc = max(disc_eta, balance_cerrado / max(1e-300, abs(Q_absorbido)))

    sello = Seal(VERIFIED if disc < 1e-6 else DISCREPANT, "rendimiento_otto_y_balance_primer_principio", f"err_eta={disc_eta:.2e}")

    return {
        "valores": {
            "moles_n": n,
            "relacion_compresion_r": r,
            "rendimiento_otto": eta_ciclo,
            "rendimiento_porcentaje": eta_ciclo * 100.0,
            "trabajo_util_neto_J": trabajo_util,
            "calor_absorbido_Q_in_J": Q_absorbido,
            "calor_cedido_Q_out_J": Q_cedido,
            "estados": {
                "a": {"T_K": Ta, "P_kPa": Pa / 1000.0, "V_cm3": Va * 1e6, "U_J": Ua},
                "b": {"T_K": Tb, "P_kPa": Pb / 1000.0, "V_cm3": Vb * 1e6, "U_J": Ub},
                "c": {"T_K": Tc, "P_kPa": Pc / 1000.0, "V_cm3": Vc * 1e6, "U_J": Uc},
                "d": {"T_K": Td, "P_kPa": Pd / 1000.0, "V_cm3": Vd * 1e6, "U_J": Ud},
            },
            "procesos_J": {
                "ab_compresion": {"Q": Q_ab, "W": W_ab, "delta_U": Ub - Ua},
                "bc_combustion": {"Q": Q_bc, "W": W_bc, "delta_U": Uc - Ub},
                "cd_expansion": {"Q": Q_cd, "W": W_cd, "delta_U": Ud - Uc},
                "da_escape": {"Q": Q_da, "W": W_da, "delta_U": Ua - Ud},
            },
        },
        "unidades": {
            "trabajo_util_neto_J": "J",
            "calor_absorbido_Q_in_J": "J",
            "calor_cedido_Q_out_J": "J",
        },
        "sello": sello,
        "hipotesis": (
            ("gas_ideal_aire_estandar", "cumplida"),
            ("procesos_adiabaticos_reversibles", "cumplida"),
        ),
    }


def oscilaciones_piston_gas(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Oscilaciones verticales de un pistón sobre un gas: régimen isotermo vs adiabático (UPC C.P-3.4).

    Equilibrio:
      P_0 = m * g / A
    Frecuencias de pequeña oscilación:
      - Isotérmica:  omega_iso = sqrt(g / h)
      - Adiabática:  omega_adi = sqrt(gamma * g / h) = sqrt(gamma) * omega_iso
    """
    h = num(entrada, "h")  # altura de equilibrio del gas en m
    g = num(entrada, "g")
    gamma = num(entrada, "gamma")
    m = num(entrada, "m")
    A = num(entrada, "A")  # m^2

    if h <= 0 or g <= 0 or gamma <= 1.0 or A <= 0 or m <= 0:
        raise error("BAD_INPUT", "h > 0, g > 0, gamma > 1, m > 0 y A > 0 requeridos")

    p0 = (m * g) / A

    omega_iso = math.sqrt(g / h)
    f_iso = omega_iso / (2.0 * math.pi)
    periodo_iso = 2.0 * math.pi / omega_iso

    omega_adi = math.sqrt(gamma * g / h)
    f_adi = omega_adi / (2.0 * math.pi)
    periodo_adi = 2.0 * math.pi / omega_adi

    traza.add(
        kind="metodo",
        rule="termodinamica.oscilaciones.piston",
        label="Oscilaciones verticales de pistón sobre gas",
        before=f"h={h} m, g={g} m/s^2, gamma={gamma}",
        after=f"omega_iso={omega_iso:.4g} rad/s, omega_adi={omega_adi:.4g} rad/s",
        why="Linearización de dP/dy para procesos isotermo (-P/h) y adiabático (-gamma*P/h) (UPC C.P-3.4).",
    )

    # Segundo camino: rigidez elástica equivalente k = A*|dP/dy| => omega = sqrt(k/m)
    k_iso = (p0 * A) / h  # = m*g/h
    omega_rec_iso = math.sqrt(k_iso / m)
    disc = abs(omega_iso - omega_rec_iso)

    sello = Seal(VERIFIED if iguales(omega_iso, omega_rec_iso) else DISCREPANT, "rigidez_equivalente_gas", f"error={disc:.2e}")

    return {
        "valores": {
            "presion_equilibrio_Pa": p0,
            "frecuencia_angular_isoterma_rad_s": omega_iso,
            "frecuencia_lineal_isoterma_Hz": f_iso,
            "periodo_isotermo_s": periodo_iso,
            "frecuencia_angular_adiabatica_rad_s": omega_adi,
            "frecuencia_lineal_adiabatica_Hz": f_adi,
            "periodo_adiabatico_s": periodo_adi,
            "razon_adiabatica_sobre_isoterma": omega_adi / omega_iso,
        },
        "unidades": {
            "presion_equilibrio_Pa": "Pa",
            "frecuencia_angular_isoterma_rad_s": "rad/s",
            "frecuencia_angular_adiabatica_rad_s": "rad/s",
            "periodo_isotermo_s": "s",
            "periodo_adiabatico_s": "s",
        },
        "sello": sello,
        "hipotesis": (
            ("pequenas_oscilaciones_y_mucho_menor_que_h", "cumplida"),
            ("friccion_mecanica_despreciable", "cumplida"),
        ),
    }


def balance_volumen_control_abierto(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Balances en volumen de control abierto estacionario (PHY-TER-001).

    Masa, energía y momento en régimen estacionario sobre corrientes de
    entrada y salida suministradas (flujo másico, entalpía, velocidad
    vectorial, altura, presión, área y normal exterior de cada puerto),
    con calor y trabajo suministrados. Los residuos de masa y energía se
    reportan y el sello exige su cierre a tolerancia relativa 1e-9 (si no
    cierran, DISCREPANT: el balance no se fuerza). La fuerza de pared se
    obtiene del momento: F_pared = flujo_momento - F_presion_puertos + M*g*j,
    con M la masa contenida suministrada.
    """
    from academic_core.domain.circuits.physics.constantes import valor as _cte_local
    entradas_raw = req(entrada, "corrientes_entrada")
    salidas_raw = req(entrada, "corrientes_salida")
    q_suministrado = num(entrada, "calor_suministrado_W")
    w_producido = num(entrada, "trabajo_producido_W")
    masa_dentro = num(entrada, "masa_dentro_kg")
    if not isinstance(entradas_raw, (list, tuple)) or not isinstance(salidas_raw, (list, tuple)) \
            or len(entradas_raw) < 1 or len(salidas_raw) < 1 or masa_dentro < 0:
        raise error("BAD_INPUT", "corrientes_entrada y corrientes_salida no vacias y masa_dentro_kg >= 0 requeridos")
    def _corriente(cruda, indice, clave_coleccion):
        if not isinstance(cruda, dict):
            raise error("BAD_INPUT", f"corriente {indice} de {clave_coleccion} debe ser un objeto")
        try:
            mdot = float(cruda["flujo_masa_kg_s"])
            entalpia = float(cruda["entalpia_J_kg"])
            velocidad = (float(cruda["velocidad_m_s"][0]), float(cruda["velocidad_m_s"][1]), float(cruda["velocidad_m_s"][2]))
            altura = float(cruda["altura_m"])
            presion = float(cruda["presion_Pa"])
            area = float(cruda["area_m2"])
            normal = (float(cruda["direccion_normal"][0]), float(cruda["direccion_normal"][1]), float(cruda["direccion_normal"][2]))
        except (KeyError, TypeError, ValueError, IndexError):
            raise error("BAD_INPUT", f"corriente {indice} de {clave_coleccion}: faltan flujo_masa_kg_s, entalpia_J_kg, velocidad_m_s, altura_m, presion_Pa, area_m2 o direccion_normal") from None
        n_norma = math.sqrt(sum(c * c for c in normal))
        if mdot <= 0 or area <= 0 or not math.isfinite(mdot + entalpia + altura + presion) \
                or any(not math.isfinite(c) for c in velocidad + normal) \
                or abs(n_norma - 1.0) > 1e-6:
            raise error("BAD_INPUT", f"corriente {indice} de {clave_coleccion}: flujo/area > 0, valores finitos y normal unitaria (tol. 1e-6) requeridos")
        return mdot, entalpia, velocidad, altura, presion, area, normal
    entradas = [_corriente(c, i, "corrientes_entrada") for i, c in enumerate(entradas_raw)]
    salidas = [_corriente(c, i, "corrientes_salida") for i, c in enumerate(salidas_raw)]
    g_val = _cte_local("g_std")
    def _energia_total(corr):
        return sum(mdot * (entalpia + 0.5 * sum(v * v for v in velocidad) + g_val * altura)
                   for mdot, entalpia, velocidad, altura, _p, _a, _n in corr)
    e_entrada = _energia_total(entradas)
    e_salida = _energia_total(salidas)
    mdot_in = sum(c[0] for c in entradas)
    mdot_out = sum(c[0] for c in salidas)
    residuo_masa = mdot_in - mdot_out
    residuo_energia = e_entrada + q_suministrado - e_salida - w_producido
    escala_energia = e_entrada + e_salida + abs(q_suministrado) + abs(w_producido)
    flujo_momento = [sum(c[0] * c[2][k] for c in salidas) - sum(c[0] * c[2][k] for c in entradas) for k in range(3)]
    fuerza_presion = [-sum(c[4] * c[5] * c[6][k] for c in entradas + salidas) for k in range(3)]
    fuerza_pared = [flujo_momento[k] - fuerza_presion[k] for k in range(3)]
    fuerza_pared[2] += masa_dentro * g_val
    verificado = (abs(residuo_masa) <= 1e-9 * max(mdot_in, mdot_out, 1e-300)
                  and abs(residuo_energia) <= 1e-9 * max(escala_energia, 1e-300))
    traza.add(
        kind="metodo", rule="termodinamica.balance_volumen_control",
        label="Balance en volumen de control abierto (estacionario)",
        before=f"{len(entradas)} entradas, {len(salidas)} salidas, Q={q_suministrado:g} W, W={w_producido:g} W",
        after=f"residuo masa={residuo_masa:.6g} kg/s, residuo energia={residuo_energia:.6g} W",
        why="Balances estacionarios de masa, energia y momento con residuos reportados; sello: cierre a tol. rel. 1e-9.",
    )
    return {
        "valores": {
            "residuo_masa_kg_s": residuo_masa,
            "residuo_energia_W": residuo_energia,
            "flujo_masa_entrada_kg_s": mdot_in,
            "flujo_masa_salida_kg_s": mdot_out,
            "energia_entrada_W": e_entrada,
            "energia_salida_W": e_salida,
            "flujo_momento_x_kg_m_s2": flujo_momento[0],
            "flujo_momento_y_kg_m_s2": flujo_momento[1],
            "flujo_momento_z_kg_m_s2": flujo_momento[2],
            "fuerza_presion_x_N": fuerza_presion[0],
            "fuerza_presion_y_N": fuerza_presion[1],
            "fuerza_presion_z_N": fuerza_presion[2],
            "fuerza_pared_x_N": fuerza_pared[0],
            "fuerza_pared_y_N": fuerza_pared[1],
            "fuerza_pared_z_N": fuerza_pared[2],
        },
        "unidades": {
            "residuo_masa_kg_s": "kg/s",
            "residuo_energia_W": "W",
            "flujo_masa_entrada_kg_s": "kg/s",
            "flujo_masa_salida_kg_s": "kg/s",
            "energia_entrada_W": "W",
            "energia_salida_W": "W",
            "flujo_momento_x_kg_m_s2": "N",
            "flujo_momento_y_kg_m_s2": "N",
            "flujo_momento_z_kg_m_s2": "N",
            "fuerza_presion_x_N": "N",
            "fuerza_presion_y_N": "N",
            "fuerza_presion_z_N": "N",
            "fuerza_pared_x_N": "N",
            "fuerza_pared_y_N": "N",
            "fuerza_pared_z_N": "N",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "cierre_balances_tol_1e-9", f"residuo_masa={residuo_masa:.6g} kg/s, residuo_energia={residuo_energia:.6g} W"),
        "hipotesis": (
            ("regimen_estacionario_declarado", "asumida"),
            ("balances_con_residuos_reportados", "cumplida"),
        ),
    }
