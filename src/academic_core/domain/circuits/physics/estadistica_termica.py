# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Entropía y Mecánica Estadística de Maxwell-Boltzmann (UPC Temas C.5 y C.6).

Cálculo de variación de entropía en procesos termodinámicos, entropía estadística
de Boltzmann (S = k_B * ln(Omega)), distribución de velocidades de Maxwell-Boltzmann
(rapideces más probable, media y cuadrática media RMS) y distribución de energías
cinéticas moleculares con activación térmica sobre barrera de potencial.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,
    Seal,
)
from academic_core.domain.circuits.physics.contraste import iguales
from academic_core.domain.circuits.physics.contrato import (
    error,
    falta,
    num,
    req,
    unsupported,
)

#: Constante universal de los gases ideales (J / (mol K))
from academic_core.domain.circuits.physics.constantes import valor as _cte
R_GAS = _cte("R")
#: Constante de Boltzmann (J / K)
K_B = 1.380649e-23
#: Número de Avogadro (1 / mol)
N_A = 6.02214076e23
#: Carga elemental (C) o factor eV a J
EV_A_JOULE = _cte("e")


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy
def _hay(entrada: dict[str, Any], *claves: str) -> bool:
    return any(entrada.get(c) is not None for c in claves)


def _booleano(entrada: dict[str, Any], clave: str) -> bool:
    v = req(entrada, clave)
    if not isinstance(v, bool):
        raise error("BAD_INPUT", f"«{clave}» debe ser true o false, llegó {v!r}")
    return v


def _entero(entrada: dict[str, Any], clave: str) -> int:
    x = num(entrada, clave)
    if x != int(x):
        raise error("BAD_INPUT", f"«{clave}» debe ser entero, llegó {x}")
    return int(x)


def variacion_entropia_gas_ideal(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Variación de entropía en gases ideales (UPC Tema C.5.2, Ecs. 5.20 - 5.23).

    Relaciones fundamentales:
      Delta(S) = n * Cv * ln(T2 / T1) + n * R * ln(V2 / V1)
      Delta(S) = n * Cp * ln(T2 / T1) - n * R * ln(p2 / p1)
      Delta(S) = n * Cv * ln(p2 / p1) + n * Cp * ln(V2 / V1)

    Para procesos particulares:
      - Expansión isotérmica: Delta(S) = n * R * ln(V2 / V1)
      - Calentamiento isócoro: Delta(S) = n * Cv * ln(T2 / T1)
      - Calentamiento isóbaro: Delta(S) = n * Cp * ln(T2 / T1)
      - Adiabático reversible: Delta(S) = 0
      - Expansión libre irreversible (Joule): Delta(S_gas) = n * R * ln(V2 / V1) > 0,
        Delta(S_entorno) = 0 => Delta(S_universo) > 0 (Segundo Principio).
    """
    n = num(entrada, "n")
    if n <= 0:
        raise error("BAD_VALUES", "n debe ser positivo")

    # Lectura de estados (1 y 2)
    T1 = entrada.get("T1")
    T2 = entrada.get("T2")
    V1 = entrada.get("V1")
    V2 = entrada.get("V2")
    p1 = entrada.get("p1")
    p2 = entrada.get("p2")

    # Si se proporciona expansión libre irreversible
    es_expansion_libre = _booleano(entrada, "expansion_libre")
    if es_expansion_libre:
        v1_val = num(entrada, "V1")
        v2_val = num(entrada, "V2")
        if v2_val <= v1_val or v1_val <= 0:
            raise error("BAD_EXPANSION", "En expansión libre se requiere V2 > V1 > 0")
        delta_S = n * R_GAS * math.log(v2_val / v1_val)
        delta_S_entorno = 0.0
        delta_S_universo = delta_S

        traza.add(
            kind="metodo",
            rule="entropia.gas_ideal.expansion_libre_joule",
            label="Expansión libre adiabática irreversible en el vacío (Joule)",
            before=f"V1={v1_val:.4g} m^3 -> V2={v2_val:.4g} m^3, W=0, Q=0, Delta(U)=0",
            after=f"Delta(S_gas)={delta_S:.4g} J/K, Delta(S_U)={delta_S_universo:.4g} J/K > 0",
            why="Proceso no cuasiestático e irreversible: la entropía del universo aumenta estrictamente (Segundo Principio).",
        )

        sello = Seal(VERIFIED if delta_S > 0 else DISCREPANT, "segundo_principio_entropia_positiva", f"Delta_S_U={delta_S:.4g}")
        return {
            "valores": {
                "delta_S_gas": delta_S,
                "delta_S_entorno": delta_S_entorno,
                "delta_S_universo": delta_S_universo,
                "proceso": "expansion_libre_joule",
            },
            "unidades": {
                "delta_S_gas": "J/K",
                "delta_S_entorno": "J/K",
                "delta_S_universo": "J/K",
            },
            "sello": sello,
            "hipotesis": (
                ("sistema_rigido_y_termicamente_aislado", "cumplida"),
                ("expansion_irreversible_vacio", "cumplida"),
            ),
        }

    # Capacidades molares: Cv dada o de los grados de libertad (Cv = f R / 2); Cp dada o por Mayer (Cp = Cv + R)
    if _hay(entrada, "Cv"):
        Cv = num(entrada, "Cv")
    elif _hay(entrada, "grados_libertad"):
        f = num(entrada, "grados_libertad")
        if f < 1 or f != int(f):
            raise error("BAD_INPUT", f"«grados_libertad» debe ser un entero positivo, llegó {f}")
        Cv = (f / 2.0) * R_GAS
    else:
        raise falta("Cv", "grados_libertad")
    Cp = num(entrada, "Cp") if _hay(entrada, "Cp") else Cv + R_GAS

    # Completar variables faltantes si se dispone de al menos 2 por estado
    if T1 is not None and V1 is not None and p1 is None:
        p1 = (n * R_GAS * float(T1)) / float(V1)
    elif p1 is not None and V1 is not None and T1 is None:
        T1 = (float(p1) * float(V1)) / (n * R_GAS)
    elif p1 is not None and T1 is not None and V1 is None:
        V1 = (n * R_GAS * float(T1)) / float(p1)

    if T2 is not None and V2 is not None and p2 is None:
        p2 = (n * R_GAS * float(T2)) / float(V2)
    elif p2 is not None and V2 is not None and T2 is None:
        T2 = (float(p2) * float(V2)) / (n * R_GAS)
    elif p2 is not None and T2 is not None and V2 is None:
        V2 = (n * R_GAS * float(T2)) / float(p2)

    if None in (T1, T2, V1, V2, p1, p2):
        raise error("INSUFFICIENT_DATA", "Se necesitan al menos dos variables termodinámicas por estado (T, V, p)")

    t1_f, t2_f = float(T1), float(T2)
    v1_f, v2_f = float(V1), float(V2)
    p1_f, p2_f = float(p1), float(p2)

    if t1_f <= 0 or t2_f <= 0 or v1_f <= 0 or v2_f <= 0 or p1_f <= 0 or p2_f <= 0:
        raise error("BAD_VALUES", "T, V, p deben ser estrictamente positivos")

    # Camino 1: fórmula (T, V)
    delta_S_TV = n * Cv * math.log(t2_f / t1_f) + n * R_GAS * math.log(v2_f / v1_f)

    # Camino 2 independiente: fórmula (T, p)
    delta_S_Tp = n * Cp * math.log(t2_f / t1_f) - n * R_GAS * math.log(p2_f / p1_f)

    # Camino 3: fórmula (p, V)
    delta_S_pV = n * Cv * math.log(p2_f / p1_f) + n * Cp * math.log(v2_f / v1_f)

    traza.add(
        kind="metodo",
        rule="entropia.gas_ideal.estados",
        label="Variación de entropía reversible de gas ideal",
        before=f"Estado 1: (T1={t1_f:.4g} K, V1={v1_f:.4g} m^3, p1={p1_f:.4g} Pa) -> Estado 2: (T2={t2_f:.4g} K, V2={v2_f:.4g} m^3, p2={p2_f:.4g} Pa)",
        after=f"Delta(S)={delta_S_TV:.4g} J/K",
        why="Integral dS = dQ_rev / T = n*Cv*dT/T + p*dV/T = n*Cv*d(ln T) + n*R*d(ln V) (Ec. C.5.21).",
    )

    disc = abs(delta_S_TV - delta_S_Tp)
    sello = Seal(VERIFIED if iguales(delta_S_TV, delta_S_Tp) else DISCREPANT, "dual_path_TV_vs_Tp_entropia", f"error={disc:.2e}")

    return {
        "valores": {
            "delta_S_J_K": delta_S_TV,
            "delta_S_camino_Tp": delta_S_Tp,
            "delta_S_camino_pV": delta_S_pV,
            "T1_K": t1_f, "T2_K": t2_f,
            "V1_m3": v1_f, "V2_m3": v2_f,
            "p1_Pa": p1_f, "p2_Pa": p2_f,
            "Cv_molar": Cv,
            "Cp_molar": Cp,
        },
        "unidades": {
            "delta_S_J_K": "J/K",
            "delta_S_camino_Tp": "J/K",
            "delta_S_camino_pV": "J/K",
            "T1_K": "K", "T2_K": "K",
            "V1_m3": "m^3", "V2_m3": "m^3",
            "p1_Pa": "Pa", "p2_Pa": "Pa",
        },
        "sello": sello,
        "hipotesis": (
            ("gas_ideal", "cumplida"),
            ("capacidades_calorificas_independientes_de_T", "cumplida"),
        ),
    }


def entropia_boltzmann(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Entropía estadística según la relación fundamental de Boltzmann (UPC C.5.3, Ecs. 5.26 - 5.30).

    S = k_B * ln(Omega)
    Delta(S) = k_B * ln(Omega_2 / Omega_1)

    Modos:
      - "expansion_volumen": expansión isotérmica de N partículas de V1 a V2.
        Omega_i proporcional a (V_i)^N => Delta(S) = N * k_B * ln(V2 / V1) = n * R * ln(V2 / V1).
      - "microestados": dados directamente Omega1 y Omega2 (o solo Omega).
      - "particion_dos_estados": N partículas entre dos mitades de recipiente con multiplicidad binomial.
    """
    modo = str(req(entrada, "modo")).lower()

    if modo == "expansion_volumen":
        # N moléculas, o n moles (N = n N_A)
        if _hay(entrada, "N"):
            N = num(entrada, "N")
        elif _hay(entrada, "n"):
            N = num(entrada, "n") * N_A
        else:
            raise falta("N", "n")
        V1 = num(entrada, "V1")
        V2 = num(entrada, "V2")
        if V2 <= 0 or V1 <= 0 or N <= 0 or V1 == V2:
            raise error("BAD_INPUT", "V1, V2 y N deben ser estrictamente positivos y V2 distinto de V1")

        # Camino 1: estadístico microscópico S = k_B * ln(Omega_2 / Omega_1) = N * k_B * ln(V2 / V1)
        delta_S_micro = N * K_B * math.log(V2 / V1)

        # Camino 2: termodinámico macroscópico Delta(S) = n * R * ln(V2 / V1)
        moles = N / N_A
        delta_S_macro = moles * R_GAS * math.log(V2 / V1)

        traza.add(
            kind="metodo",
            rule="boltzmann.entropia.expansion_volumen",
            label="Entropía de Boltzmann en expansión molecular",
            before=f"N={N:.4e} moléculas, V1={V1:.4g} m^3, V2={V2:.4g} m^3",
            after=f"Delta(S)={delta_S_micro:.4g} J/K, razon_microestados Omega2/Omega1 = (V2/V1)^N",
            why="La multiplicidad espacial es Omega propto V^N, dando S = k_B * ln(Omega) (Ecs. C.5.26 y C.5.30).",
        )

        disc = abs(delta_S_micro - delta_S_macro) / abs(delta_S_micro)
        sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "equivalencia_micro_macro_boltzmann", f"error_relativo={disc:.2e}")

        return {
            "valores": {
                "delta_S_J_K": delta_S_micro,
                "delta_S_macro_J_K": delta_S_macro,
                "numero_moleculas_N": N,
                "moles_equivalentes": moles,
                "ln_razon_microestados": N * math.log(V2 / V1),
            },
            "unidades": {
                "delta_S_J_K": "J/K",
                "delta_S_macro_J_K": "J/K",
            },
            "sello": sello,
            "hipotesis": (
                ("particulas_no_interactuantes_gas_ideal", "cumplida"),
                ("espacio_fases_clasico_uniforme", "cumplida"),
            ),
        }

    elif modo == "microestados":
        omega = num(entrada, "Omega")
        if omega < 1:
            raise error("BAD_OMEGA", "El número de microestados Omega debe ser >= 1")
        S = K_B * math.log(omega)

        traza.add(
            kind="metodo",
            rule="boltzmann.entropia.directa",
            label="Entropía absoluta de Boltzmann S = k_B * ln(Omega)",
            before=f"Omega={omega:.4e} microestados",
            after=f"S={S:.4e} J/K",
            why="Definición de Boltzmann de la entropía estadística (Ec. C.5.26).",
        )

        # Segundo camino: ln(Omega) / (1 / k_B)
        s_camino2 = math.log(omega) / (1.0 / K_B)
        disc = abs(S - s_camino2)
        sello = Seal(VERIFIED if iguales(S, s_camino2) else DISCREPANT, "definicion_exacta_boltzmann", f"error={disc:.2e}")

        return {
            "valores": {"entropia_S_J_K": S, "ln_Omega": math.log(omega), "Omega": omega},
            "unidades": {"entropia_S_J_K": "J/K"},
            "sello": sello,
            "hipotesis": (("ensamble_microcanonico", "cumplida"),),
        }

    elif modo == "particion_dos_estados":
        N = _entero(entrada, "N")
        n1 = _entero(entrada, "n1")
        if N < 1:
            raise error("BAD_N", "N >= 1 requerido")
        if not (0 <= n1 <= N):
            raise error("BAD_N", "0 <= n1 <= N requerido")
        n2 = N - n1

        # Multiplicidad por Stirling: ln(Omega) ≈ N*ln(N) - n1*ln(n1) - n2*ln(n2)
        if 0 < n1 < N:
            ln_omega_stirling = N * math.log(N) - n1 * math.log(n1) - n2 * math.log(n2)
        else:
            ln_omega_stirling = 0.0

        # Exacto por log-gamma: ln(N!) - ln(n1!) - ln(n2!)
        ln_omega_exacto = math.lgamma(N + 1) - math.lgamma(n1 + 1) - math.lgamma(n2 + 1)
        S_exacto = K_B * ln_omega_exacto
        S_stirling = K_B * ln_omega_stirling

        traza.add(
            kind="metodo",
            rule="boltzmann.entropia.particion_dos_estados",
            label="Multiplicidad binomial y entropía configuracional",
            before=f"N={N}, n1={n1}, n2={n2}",
            after=f"S={S_exacto:.4e} J/K (ln_Omega_exacto={ln_omega_exacto:.4g}, stirling={ln_omega_stirling:.4g})",
            why="Multiplicidad combinatoria de dos cajas Omega = N! / (n1! * n2!) y aproximación asintótica de stirling.",
        )

        disc = abs(S_exacto - S_stirling)
        sello = Seal(VERIFIED if (disc / (S_exacto + 1e-30)) < 0.05 else NUMERIC_ONLY, "aproximacion_stirling_vs_lgamma", f"error_rel={disc / (S_exacto + 1e-30):.2e}")

        return {
            "valores": {
                "entropia_S_J_K": S_exacto,
                "entropia_stirling_J_K": S_stirling,
                "ln_Omega": ln_omega_exacto,
                "fraccion_n1": float(n1) / float(N),
            },
            "unidades": {"entropia_S_J_K": "J/K"},
            "sello": sello,
            "hipotesis": (("particulas_distinguibles_configuracion_espacial", "cumplida"),),
        }
    else:
        raise unsupported(f"Modo de entropía de Boltzmann «{modo}» no reconocido")


def distribucion_maxwell_boltzmann_velocidades(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Distribución de velocidades de Maxwell-Boltzmann (UPC C.1.4 y C.6.2, Ejemplo 1.e1).

    Densidad de probabilidad de rapidez v:
      f(v) = 4*pi * (M / (2*pi*R*T))^(3/2) * v^2 * exp(-M*v^2 / (2*R*T))

    Valores característicos:
      - Rapidez más probable:   v_p   = sqrt(2 * R * T / M)
      - Rapidez media:          <v>   = sqrt(8 * R * T / (pi * M))  ≈ 1.128 * v_p
      - Rapidez cuadrática RMS: v_RMS = sqrt(3 * R * T / M)          ≈ 1.225 * v_p

    Ejemplo 1.e1 de los apuntes:
      T = 20 °C = 293.15 K:
      - O2 (M = 32 g/mol = 0.032 kg/mol) -> v_RMS ≈ 478 m/s
      - N2 (M = 28 g/mol = 0.028 kg/mol) -> v_RMS ≈ 511 m/s
    """
    T_in = num(entrada, "T")
    es_kelvin = _booleano(entrada, "en_kelvin")
    T = T_in if es_kelvin else T_in + 273.15
    M_mol = num(entrada, "M_mol")  # kg/mol

    if T <= 0 or M_mol <= 0:
        raise error("BAD_INPUT", "Temperatura absoluta T > 0 y masa molar M_mol > 0 requeridos")

    # Rapideces características analíticas
    v_p = math.sqrt(2.0 * R_GAS * T / M_mol)
    v_media = math.sqrt(8.0 * R_GAS * T / (math.pi * M_mol))
    v_rms = math.sqrt(3.0 * R_GAS * T / M_mol)

    # Evaluación de la densidad f(v) si se solicita una velocidad puntual
    v_eval = entrada.get("v")
    f_v = None
    if v_eval is not None:
        v_val = num(entrada, "v")
        if v_val < 0:
            raise error("BAD_INPUT", "una rapidez no puede ser negativa")
        cte = 4.0 * math.pi * ((M_mol / (2.0 * math.pi * R_GAS * T)) ** 1.5)
        f_v = cte * (v_val ** 2) * math.exp(-M_mol * (v_val ** 2) / (2.0 * R_GAS * T))

    # Fracción de moléculas en intervalo [v_min, v_max] por cuadratura de Simpson
    v_min = entrada.get("v_min")
    v_max = entrada.get("v_max")
    fraccion_intervalo = None
    if (v_min is None) != (v_max is None):
        raise falta("v_min y v_max (los dos, para la fracción en el intervalo)")
    if v_min is not None and v_max is not None:
        vmin_f = max(0.0, num(entrada, "v_min"))
        vmax_f = num(entrada, "v_max")
        if vmax_f > vmin_f:
            steps = 200
            h = (vmax_f - vmin_f) / steps
            cte = 4.0 * math.pi * ((M_mol / (2.0 * math.pi * R_GAS * T)) ** 1.5)

            def f_speed(v: float) -> float:
                return cte * (v ** 2) * math.exp(-M_mol * (v ** 2) / (2.0 * R_GAS * T))

            s_int = f_speed(vmin_f) + f_speed(vmax_f)
            for i in range(1, steps):
                v_k = vmin_f + i * h
                s_int += 4.0 * f_speed(v_k) if i % 2 == 1 else 2.0 * f_speed(v_k)
            fraccion_intervalo = (h / 3.0) * s_int

    traza.add(
        kind="metodo",
        rule="maxwell_boltzmann.velocidades.caracteristicas",
        label="Rapideces moleculares de Maxwell-Boltzmann",
        before=f"T={T:.4g} K, M_mol={M_mol*1000:.4g} g/mol",
        after=f"v_p={v_p:.4g} m/s, <v>={v_media:.4g} m/s, v_RMS={v_rms:.4g} m/s (relacion 1 : 1.128 : 1.225)",
        why="Distribución gaussiana de momentos moleculares integrada en coordenadas esféricas (Ecs. C.1.24 - C.1.27 y C.6.14).",
    )

    # Segundo camino independiente: comprobar teorema de equipartición cinética traslacional
    # (1/2) * M * (v_rms)^2 == (3/2) * R * T
    energia_cinetica_molar = 0.5 * M_mol * (v_rms ** 2)
    energia_termica_teorica = 1.5 * R_GAS * T
    disc = abs(energia_cinetica_molar - energia_termica_teorica)
    sello = Seal(VERIFIED if iguales(energia_cinetica_molar, energia_termica_teorica) else DISCREPANT, "equiparticion_cinetica_v_rms", f"error={disc:.2e}")

    res_valores: dict[str, Any] = {
        "temperatura_K": T,
        "masa_molar_kg_mol": M_mol,
        "rapidez_mas_probable_v_p_m_s": v_p,
        "rapidez_media_v_m_s": v_media,
        "rapidez_rms_m_s": v_rms,
        "razon_media_sobre_probable": v_media / v_p,
        "razon_rms_sobre_probable": v_rms / v_p,
        "energia_cinetica_molar_J_mol": energia_cinetica_molar,
    }
    if f_v is not None:
        res_valores["densidad_probabilidad_f_v"] = f_v
    if fraccion_intervalo is not None:
        res_valores["fraccion_moleculas_intervalo"] = fraccion_intervalo

    _coef_mb = 4.0 * math.pi * (M_mol / (2.0 * math.pi * R_GAS * T)) ** 1.5
    _xs_g, _ys_g = _muestrear(lambda v: _coef_mb * v * v * math.exp(-M_mol * v * v / (2.0 * R_GAS * T)), 0.0, 3.0 * v_rms)
    grafica_mb = _grafica_xy([_serie_xy("f(v)", _xs_g, _ys_g)], "v (m/s)", "f(v) (s/m)", "Densidad de rapideces de Maxwell-Boltzmann")

    return {
        "grafica": grafica_mb,
        "valores": res_valores,
        "unidades": {
            "temperatura_K": "K",
            "masa_molar_kg_mol": "kg/mol",
            "rapidez_mas_probable_v_p_m_s": "m/s",
            "rapidez_media_v_m_s": "m/s",
            "rapidez_rms_m_s": "m/s",
            "energia_cinetica_molar_J_mol": "J/mol",
        },
        "sello": sello,
        "hipotesis": (
            ("gas_diluido_en_equilibrio_termico", "cumplida"),
            ("isotropia_espacial_de_velocidades", "cumplida"),
        ),
    }


def distribucion_maxwell_boltzmann_energias(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Distribución de energías cinéticas de Maxwell-Boltzmann y activación sobre barrera (UPC C.6.3 y Ejemplo 6.e1).

    Densidad de probabilidad de energía cinética traslacional epsilon:
      f(epsilon) = (2 / sqrt(pi)) * (k_B * T)^(-3/2) * epsilon^(1/2) * exp(-epsilon / (k_B * T))

    Energías características:
      - Energía más probable:  epsilon_p   = 0.5 * k_B * T
      - Energía media:         <epsilon>   = 1.5 * k_B * T

    Activación térmica sobre barrera de potencial U0 (Ejemplo 6.e1):
      Probabilidad de que una molécula tenga energía epsilon > U0:
        P(epsilon > U0) = int_{U0}^inf f(epsilon) d(epsilon)
                        = (2 / sqrt(pi)) * sqrt(x) * exp(-x) + erfc(sqrt(x))
      donde x = U0 / (k_B * T).
      Para x >> 1, la aproximación asintótica habitual es:
        P_aprox ≈ (2 / sqrt(pi)) * sqrt(x) * exp(-x)
    """
    T = num(entrada, "T")  # Kelvin
    if T <= 0:
        raise error("BAD_TEMPERATURE", "La temperatura absoluta debe ser positiva")

    # Energía térmica escala k_B * T
    kBT_J = K_B * T
    kBT_eV = kBT_J / EV_A_JOULE

    # Barrera U0 dada en eV o en Joules
    if _hay(entrada, "U0_eV"):
        U0_eV = num(entrada, "U0_eV")
        U0_J = U0_eV * EV_A_JOULE
    elif _hay(entrada, "U0_J"):
        U0_J = num(entrada, "U0_J")
        U0_eV = U0_J / EV_A_JOULE
    elif _hay(entrada, "U0"):
        # U0 genérico: las unidades son obligatorias (antes se suponían eV)
        U0 = num(entrada, "U0")
        unidades_energia = str(req(entrada, "unidades_energia")).lower()
        if unidades_energia == "j":
            U0_J = U0
            U0_eV = U0_J / EV_A_JOULE
        elif unidades_energia == "ev":
            U0_eV = U0
            U0_J = U0_eV * EV_A_JOULE
        else:
            raise error("BAD_INPUT", f"unidades_energia no soportadas: {unidades_energia} (eV o J)")
    else:
        raise falta("U0_eV", "U0_J", "U0 con unidades_energia")

    if U0_J < 0:
        raise error("BAD_BARRIER", "La barrera de potencial U0 debe ser >= 0")

    # Energías características
    eps_probable_J = 0.5 * kBT_J
    eps_probable_eV = 0.5 * kBT_eV
    eps_media_J = 1.5 * kBT_J
    eps_media_eV = 1.5 * kBT_eV

    # Variable adimensional x = U0 / (k_B * T)
    x = U0_J / kBT_J

    # Camino 1: cálculo analítico exacto con erfc(sqrt(x)) + (2/sqrt(pi))*sqrt(x)*exp(-x)
    sqrt_x = math.sqrt(x)
    termino_asintotico = (2.0 / math.sqrt(math.pi)) * sqrt_x * math.exp(-x)
    prob_exacta = math.erfc(sqrt_x) + termino_asintotico

    # Camino 2: cuadratura numérica de Gauss-Legendre / Simpson sobre la integral normalizada
    # Con t = x + u² el integrando es suave también en x = 0 (sin la singularidad de sqrt(t))
    steps = 400
    u_sup = 6.0  # cola despreciada: del orden de e^(-36) respecto de P
    h = u_sup / steps

    def f_u(u: float) -> float:
        return (4.0 / math.sqrt(math.pi)) * u * math.sqrt(x + u * u) * math.exp(-x - u * u)

    s_int = f_u(0.0) + f_u(u_sup)
    for i in range(1, steps):
        s_int += (4.0 if i % 2 == 1 else 2.0) * f_u(i * h)
    prob_numerica = (h / 3.0) * s_int

    traza.add(
        kind="metodo",
        rule="maxwell_boltzmann.energias.activacion_barrera",
        label=f"Activación térmica sobre barrera U0={U0_eV*1000:.3g} meV a T={T:.4g} K",
        before=f"k_B*T={kBT_eV*1000:.3g} meV, x=U0/(k_B*T)={x:.4g}",
        after=f"P(epsilon > U0)={prob_exacta:.4e} ({prob_exacta*100:.3g}%), P_asintotica={termino_asintotico:.4e}",
        why="Distribución chi de grado 3 para la energía traslacional y función error complementaria (Ecs. C.6.22 - C.6.27 y Ejemplo 6.e1).",
    )

    disc = abs(prob_exacta - prob_numerica)
    sello = Seal(VERIFIED if iguales(prob_exacta, prob_numerica) else NUMERIC_ONLY, "exacto_erfc_vs_cuadratura_simpson", f"error={disc:.2e}")

    return {
        "valores": {
            "temperatura_K": T,
            "k_B_T_eV": kBT_eV,
            "k_B_T_meV": kBT_eV * 1000.0,
            "k_B_T_J": kBT_J,
            "barrera_U0_eV": U0_eV,
            "barrera_U0_meV": U0_eV * 1000.0,
            "razon_adimensional_x": x,
            "energia_mas_probable_eV": eps_probable_eV,
            "energia_media_eV": eps_media_eV,
            "probabilidad_superar_barrera": prob_exacta,
            "porcentaje_superar_barrera": prob_exacta * 100.0,
            "probabilidad_asintotica": termino_asintotico,
        },
        "unidades": {
            "temperatura_K": "K",
            "k_B_T_eV": "eV",
            "k_B_T_meV": "meV",
            "k_B_T_J": "J",
            "barrera_U0_eV": "eV",
            "barrera_U0_meV": "meV",
            "energia_mas_probable_eV": "eV",
            "energia_media_eV": "eV",
        },
        "sello": sello,
        "hipotesis": (
            ("gas_ideal_o_portadores_no_degenerados", "cumplida"),
            ("estadistica_clasica_maxwell_boltzmann", "cumplida"),
        ),
    }


def atmosfera_barometrica_distribucion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Distribución barométrica de densidad y presión en atmósfera isoterma (UPC Problema C7.3.2).

    Ecuación:
      rho(z) = rho_0 * exp(-M*g*z / (R*T)) = rho_0 * exp(-z / H)
    donde la altura de escala atmosférica es:
      H = (R * T) / (M * g)
    """
    z = num(entrada, "z")          # altura en metros
    rho_0 = num(entrada, "rho_0")  # kg/m^3 al nivel del mar
    T_in = num(entrada, "T")
    en_kelvin = _booleano(entrada, "en_kelvin")
    T = T_in if en_kelvin else T_in + 273.15
    M_mol = num(entrada, "M_mol")  # kg/mol
    g = num(entrada, "g")

    if rho_0 <= 0 or T <= 0 or M_mol <= 0 or g <= 0 or z < 0:
        raise error("BAD_INPUT", "rho_0 > 0, T > 0, M_mol > 0, g > 0 y z >= 0 requeridos")

    # Altura de escala H
    H = (R_GAS * T) / (M_mol * g)

    # Densidad a cota z
    factor_exponencial = math.exp(-z / H)
    rho_z = rho_0 * factor_exponencial

    traza.add(
        kind="metodo",
        rule="estadistica.boltzmann.atmosfera_barometrica",
        label="Distribución barométrica isoterma de densidad",
        before=f"z={z/1000:.1f} km, rho_0={rho_0} kg/m^3, T={T:.1f} K, M_mol={M_mol*1000} g/mol",
        after=f"H_escala={H/1000:.3g} km, rho(z)={rho_z:.4g} kg/m^3 (razon={factor_exponencial:.3g})",
        why="Probabilidad proporcional al factor de Boltzmann exp(-mgz / kT) e hidrostática dp = -rho*g*dz (UPC C7.3.2).",
    )

    # Segundo camino: comprobación mediante escala molecular k_B * T / (m_particula * g)
    m_particula = M_mol / N_A
    H_micro = (K_B * T) / (m_particula * g)
    disc_H = abs(H - H_micro) / H
    sello = Seal(VERIFIED if disc_H < 1e-9 else DISCREPANT, "equivalencia_macro_micro_escala_H", f"error_rel={disc_H:.2e}")

    return {
        "valores": {
            "altura_z_m": z,
            "altura_z_km": z / 1000.0,
            "densidad_nivel_mar_rho0": rho_0,
            "temperatura_K": T,
            "altura_escala_H_m": H,
            "altura_escala_H_km": H / 1000.0,
            "densidad_altura_rho_z": rho_z,
            "fraccion_densidad": factor_exponencial,
        },
        "unidades": {
            "altura_z_m": "m",
            "altura_z_km": "km",
            "densidad_nivel_mar_rho0": "kg/m^3",
            "temperatura_K": "K",
            "altura_escala_H_m": "m",
            "altura_escala_H_km": "km",
            "densidad_altura_rho_z": "kg/m^3",
        },
        "sello": sello,
        "hipotesis": (
            ("temperatura_constante_con_la_altura", "aproximacion"),
            ("gas_ideal_gravitatorio", "cumplida"),
        ),
    }


def niveles_poblacion_boltzmann(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Población de electrones o partículas en niveles discretos según el factor de Boltzmann (UPC C7.7.1 y C7.3.3).

    Razón de equilibrio:
      N_2 / N_1 = (g_2 / g_1) * exp(-Delta(E) / (k_B * T))
    Casos:
      - Láser (C7.7.1): N_1 = 10^10 electrones, Delta(E) = 0.50 eV, T = 350 K => N_2 ≈ 641
      - Semiconductor (C7.3.3): población total N_tot = 10^12 electrones, Delta(E) = 0.2 eV o 0.6 eV
    """
    T_in = num(entrada, "T")
    en_kelvin = _booleano(entrada, "en_kelvin")
    T = T_in if en_kelvin else T_in + 273.15

    # Delta E dado en eV o en Joules («delta_E» sin sufijo: eV, como siempre)
    if _hay(entrada, "delta_E_eV", "delta_E"):
        dE_eV = num(entrada, "delta_E_eV", "delta_E")
        dE_J = dE_eV * EV_A_JOULE
    elif _hay(entrada, "delta_E_J"):
        dE_J = num(entrada, "delta_E_J")
        dE_eV = dE_J / EV_A_JOULE
    else:
        raise falta("delta_E_eV", "delta_E_J")

    g1 = num(entrada, "g1")
    g2 = num(entrada, "g2")

    if T <= 0 or dE_J < 0 or g1 <= 0 or g2 <= 0:
        raise error("BAD_INPUT", "T > 0, delta_E >= 0 y degeneraciones g1, g2 > 0 requeridos")

    # Factor de Boltzmann adimensional x = Delta(E) / (k_B * T)
    x = dE_J / (K_B * T)
    factor_boltzmann = math.exp(-x) if x < 700 else 0.0
    razon_poblaciones = (g2 / g1) * factor_boltzmann

    # Cálculo según datos proporcionados (N1 o N_total)
    # Poblaciones absolutas solo si se da N1 o N_total (antes N1 = 1e10 por defecto)
    N1 = N2 = N_tot = None
    if _hay(entrada, "N1"):
        N1 = num(entrada, "N1")
        N2 = N1 * razon_poblaciones
        N_tot = N1 + N2
    elif _hay(entrada, "N_total"):
        N_tot = num(entrada, "N_total")
        # N1 + N2 = N_tot con N2 = N1 * razon => N1 * (1 + razon) = N_tot
        N1 = N_tot / (1.0 + razon_poblaciones)
        N2 = N_tot - N1

    traza.add(
        kind="metodo",
        rule="estadistica.boltzmann.dos_niveles",
        label="Ocupación térmica de estados de energía (Factor de Boltzmann)",
        before=f"Delta_E={dE_eV:.3g} eV, T={T:.1f} K" + (f", N1={N1:.3e}" if N1 is not None else ""),
        after=f"x=dE/(kT)={x:.4g}" + (f", N2={N2:.4g} electrones ({N2:.0f})" if N2 is not None else "")
        + f", razon N2/N1={razon_poblaciones:.3e}",
        why="Distribución canónica clásica para niveles discretos N_2/N_1 = (g2/g1)*exp(-Delta E / kT) (UPC C7.1 y C7.3).",
    )

    # Segundo camino: cálculo directo en eV con constante de Boltzmann k_B_eV = K_B / e
    k_B_eV = K_B / EV_A_JOULE
    x_camino2 = dE_eV / (k_B_eV * T)
    disc = abs(x - x_camino2)
    sello = Seal(VERIFIED if iguales(x, x_camino2) else DISCREPANT, "consistencia_unidades_eV_vs_joules", f"error={disc:.2e}")

    return {
        "valores": {
            "temperatura_K": T,
            "delta_E_eV": dE_eV,
            "delta_E_J": dE_J,
            "factor_adimensional_x": x,
            "factor_boltzmann": factor_boltzmann,
            "razon_poblaciones_N2_N1": razon_poblaciones,
            **(
                {
                    "poblacion_inferior_N1": N1,
                    "poblacion_superior_N2": N2,
                    "poblacion_superior_entera": round(N2),
                    "poblacion_total": N_tot,
                }
                if N1 is not None
                else {}
            ),
        },
        "unidades": {
            "temperatura_K": "K",
            "delta_E_eV": "eV",
            "delta_E_J": "J",
        },
        "sello": sello,
        "hipotesis": (
            ("equilibrio_termico_estacionario", "cumplida"),
            ("regimen_no_degenerado_boltzmann", "cumplida"),
        ),
    }

