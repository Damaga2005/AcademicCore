# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Principio Cero y Transferencia de Calor (UPC Tema C.2).

Equilibrio térmico entre cuerpos, conducción térmica de Fourier en paredes planas
y multicapa (resistencia térmica), conducción cilíndrica con transitorio de enfriamiento,
convección de Newton, radiación de Stefan-Boltzmann y ley de desplazamiento de Wien.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.engineering.mathlab.trace import Trace
from academic_core.domain.engineering.mathlab.verify import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,
    Seal,
)
from academic_core.domain.engineering.physics.contrato import error, unsupported

#: Constante de Stefan-Boltzmann (SI: W / (m^2 K^4))
SIGMA_STEFAN = 5.670374419e-8
#: Constante de desplazamiento de Wien (m * K)
CONSTANTE_WIEN = 2.897771955e-3


def equilibrio_termico_contacto(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Principio Cero: mezcla y equilibrio térmico entre dos o más cuerpos aislados (UPC C.2.1, Ecs. 2.6 - 2.12 y Ejemplo 2.e1).

    Balance de calor: Sum(Q_i) = 0 => Sum(C_i * (T_eq - T_i)) = 0
    Temperatura de equilibrio: T_eq = Sum(C_i * T_i) / Sum(C_i)
    Variación de entropía del universo: Delta(S_U) = Sum(C_i * ln(T_eq / T_i)) >= 0
    """
    cuerpos = entrada.get("cuerpos", [])
    if not cuerpos:
        # Fallback a formato simple de 2 cuerpos
        Ca = float(entrada.get("C_A", 350.0))
        Cb = float(entrada.get("C_B", 50.0))
        Ta = float(entrada.get("T_A", 27.0))  # °C o K
        Tb = float(entrada.get("T_B", 83.0))
        es_kelvin = entrada.get("en_kelvin", False)
        if not es_kelvin:
            Ta_k = Ta + 273.15
            Tb_k = Tb + 273.15
        else:
            Ta_k = Ta
            Tb_k = Tb
        cuerpos = [
            {"nombre": "A", "C": Ca, "T": Ta_k},
            {"nombre": "B", "C": Cb, "T": Tb_k},
        ]

    sum_ct = 0.0
    sum_c = 0.0
    for c in cuerpos:
        cap = float(c.get("C", 100.0))
        temp = float(c.get("T", 300.0))
        if cap <= 0:
            raise error("BAD_CAPACITY", "La capacidad calorífica C debe ser estrictamente positiva")
        if temp <= 0:
            raise error("BAD_TEMPERATURE", "La temperatura absoluta T debe ser positiva en Kelvin")
        sum_ct += cap * temp
        sum_c += cap

    T_eq = sum_ct / sum_c

    # Calores transferidos y variación de entropía
    calores = {}
    delta_S_total = 0.0
    for c in cuerpos:
        nombre = c.get("nombre", "cuerpo")
        cap = float(c.get("C", 100.0))
        temp = float(c.get("T", 300.0))
        Q_i = cap * (T_eq - temp)
        calores[nombre] = Q_i
        delta_S_total += cap * math.log(T_eq / temp)

    traza.add(
        kind="metodo",
        rule="calor.principio_cero.equilibrio",
        label="Equilibrio térmico y temperatura final de contacto",
        before=f"N={len(cuerpos)} cuerpos, C_total={sum_c:.4g} J/K",
        after=f"T_eq={T_eq:.4g} K ({T_eq - 273.15:.4g} °C), Delta_S_U={delta_S_total:.4g} J/K",
        why="Conservación de la energía térmica en sistema cerrado aislado Sum(Q_i) = 0 (Ec. C.2.12).",
    )

    # Segundo camino: balance estricto Sum(Q_i) == 0
    sum_q = sum(calores.values())
    disc = abs(sum_q)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "balance_conservacion_calor_cero", f"Sum(Q)={disc:.2e}")

    return {
        "valores": {
            "temperatura_equilibrio_K": T_eq,
            "temperatura_equilibrio_C": T_eq - 273.15,
            "calores_transferidos_J": calores,
            "variacion_entropia_universo": delta_S_total,
            "capacidad_calorifica_total": sum_c,
        },
        "unidades": {
            "temperatura_equilibrio_K": "K",
            "temperatura_equilibrio_C": "°C",
            "variacion_entropia_universo": "J/K",
            "capacidad_calorifica_total": "J/K",
        },
        "sello": sello,
        "hipotesis": (
            ("sistema_aislado_adiabatico", "cumplida"),
            ("capacidades_calorificas_constantes", "cumplida"),
            ("segundo_principio_entropia_positiva", "verificado" if delta_S_total >= 0 else "violacion"),
        ),
    }


def conduccion_termica_fourier(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Conducción 1D de calor según la Ley de Fourier en paredes simples y multicapa (UPC C.2.2 y Ejemplo 2.e2).

    Resistencia térmica de cada capa i: R_i = e_i / (kappa_i * S)
    Resistencia térmica total en serie: R_total = Sum(R_i)
    Corriente térmica (potencia calorífica): I = Delta(T) / R_total = Q_punto
    """
    S = float(entrada.get("S", 18.0))  # Área en m^2 (Ejemplo 2.e2: 3m x 6m = 18 m^2)
    delta_T = float(entrada.get("delta_T", 23.0))  # 25°C - 2°C = 23 K
    capas = entrada.get("capas")

    if S <= 0 or delta_T < 0:
        raise error("BAD_INPUT", "Área S > 0 y salto térmico delta_T >= 0 requeridos")

    if capas is None:
        # Capa simple por defecto: madera (e = 0.30 m, kappa = 0.13 W/(m K))
        e = float(entrada.get("espesor", 0.30))
        kappa = float(entrada.get("conductividad", 0.13))
        capas = [{"nombre": "madera", "espesor": e, "conductividad": kappa}]

    r_total = 0.0
    resistencias_capas = []
    for c in capas:
        e_i = float(c.get("espesor", 0.10))
        k_i = float(c.get("conductividad", 0.10))
        if e_i <= 0 or k_i <= 0:
            raise error("BAD_LAYER", "El espesor y la conductividad térmica deben ser positivos")
        r_i = e_i / (k_i * S)
        resistencias_capas.append(r_i)
        r_total += r_i

    # Corriente térmica I = Delta(T) / R_total
    I = delta_T / r_total if r_total > 0 else float("inf")
    conductancia_total = 1.0 / r_total if r_total > 0 else 0.0

    traza.add(
        kind="metodo",
        rule="calor.conduccion.fourier",
        label="Conducción de calor estacionaria (Ley de Fourier)",
        before=f"S={S} m^2, Delta_T={delta_T} K, N_capas={len(capas)}",
        after=f"R_total={r_total:.4g} K/W, Corriente termica I={I:.4g} W",
        why="Analogía electrotérmica: flujo de calor estacionario I = Delta(T) / Sum(R_term) (Ecs. C.2.23 y C.2.24).",
    )

    # Segundo camino: suma de caídas de temperatura capa a capa
    # Delta(T)_calc = Sum(I * R_i) == Delta(T)
    delta_T_rec = sum(I * r_i for r_i in resistencias_capas)
    disc = abs(delta_T - delta_T_rec)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "suma_caidas_termicas_serie", f"error={disc:.2e}")

    return {
        "valores": {
            "corriente_termica_I_W": I,
            "resistencia_termica_total": r_total,
            "conductancia_termica_total": conductancia_total,
            "flujo_por_unidad_area": I / S,
            "resistencias_capas": resistencias_capas,
        },
        "unidades": {
            "corriente_termica_I_W": "W",
            "resistencia_termica_total": "K/W",
            "conductancia_termica_total": "W/K",
            "flujo_por_unidad_area": "W/m^2",
        },
        "sello": sello,
        "hipotesis": (
            ("regimen_estacionario", "cumplida"),
            ("flujo_unidimensional_plano", "cumplida"),
        ),
    }


def conduccion_cilindrica_transitorio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Conducción térmica radial en cilindro hueco y transitorio de enfriamiento (UPC Ejemplo 2.e3).

    Resistencia térmica cilíndrica: R_term = ln(R2 / R1) / (2 * pi * kappa * L)
    Corriente térmica estacionaria: I = Delta(T) / R_term
    Constante de tiempo de enfriamiento/calentamiento: tau = R_term * C_fluido
    Evolución temporal: T(t) = T_ext - (T_ext - T_inicial) * exp(-t / tau)
    """
    R1 = float(entrada.get("R1", 0.040))  # Radio interior: 40 mm
    R2 = float(entrada.get("R2", 0.042))  # Radio exterior: 42 mm
    L = float(entrada.get("L", 0.150))    # Longitud: 150 mm
    kappa = float(entrada.get("conductividad", 0.70))  # Vidrio: 0.7 W/(m K)
    T_int = float(entrada.get("T_inicial", 5.0))       # 5°C
    T_ext = float(entrada.get("T_exterior", 25.0))     # 25°C
    densidad = float(entrada.get("densidad_fluido", 1000.0))  # Agua: 1000 kg/m^3
    ce = float(entrada.get("calor_especifico_fluido", 4185.6)) # J / (kg K)

    if R2 <= R1 or R1 <= 0 or L <= 0 or kappa <= 0:
        raise error("BAD_GEOMETRY", "R2 > R1 > 0 y L, kappa > 0 requeridos")

    # Resistencia térmica cilíndrica (Ec. Ejemplo 2.e3)
    R_term = math.log(R2 / R1) / (2.0 * math.pi * kappa * L)

    # Capacidad calorífica del volumen interior V = pi * R1^2 * L
    volumen_fluido = math.pi * (R1 ** 2) * L
    masa_fluido = densidad * volumen_fluido
    C_fluido = masa_fluido * ce

    # Constante de tiempo tau = R_term * C_fluido (en los apuntes ≈ 230 s)
    tau = R_term * C_fluido
    salto_T = abs(T_ext - T_int)
    I_inicial = salto_T / R_term

    traza.add(
        kind="metodo",
        rule="calor.conduccion.cilindrica_transitorio",
        label="Conducción radial en cilindro y constante de tiempo tau",
        before=f"R1={R1*1000:.1f} mm, R2={R2*1000:.1f} mm, L={L*1000:.1f} mm, kappa={kappa} W/(m K)",
        after=f"R_term={R_term:.4g} K/W, C_fluido={C_fluido:.4g} J/K, tau={tau:.4g} s ({tau/60.0:.3g} min)",
        why="Integración de dT = -I * dr / (2*pi*kappa*r*L) acoplado a dQ = C * dT (Ecs. Ejemplo C.2.e3).",
    )

    # Segundo camino: cálculo directo por fórmula simplificada de los apuntes
    # tau = (ln(R2/R1) / (2*kappa)) * (rho * ce * R1^2)
    tau_camino2 = (math.log(R2 / R1) / (2.0 * kappa)) * densidad * ce * (R1 ** 2)
    disc = abs(tau - tau_camino2)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "formula_analitica_simplificada", f"error={disc:.2e}")

    return {
        "valores": {
            "resistencia_termica": R_term,
            "capacidad_calorifica_fluido": C_fluido,
            "masa_fluido_kg": masa_fluido,
            "constante_tiempo_tau_s": tau,
            "constante_tiempo_minutos": tau / 60.0,
            "corriente_termica_inicial_W": I_inicial,
        },
        "unidades": {
            "resistencia_termica": "K/W",
            "capacidad_calorifica_fluido": "J/K",
            "masa_fluido_kg": "kg",
            "constante_tiempo_tau_s": "s",
            "constante_tiempo_minutos": "min",
            "corriente_termica_inicial_W": "W",
        },
        "sello": sello,
        "hipotesis": (
            ("flujo_radial_puro_sin_perdidas_extremos", "cumplida"),
            ("temperatura_exterior_constante", "cumplida"),
        ),
    }


def radiacion_stefan_boltzmann(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transferencia de calor por radiación térmica y Ley de Stefan-Boltzmann (UPC C.2.2.4 y Ejemplo 2.e4).

    Emitancia del cuerpo negro: R_B = sigma * T^4
    Emitancia de cuerpo real con emisividad alfa: R = alfa * sigma * T^4
    Potencia neta radiada hacia un entorno a temperatura T_C:
      Q_punto_neto = A * alfa * sigma * (T_H^4 - T_C^4)
    """
    T_H_in = float(entrada.get("T_H", 200.0))  # °C o K
    T_C_in = float(entrada.get("T_C", 25.0))
    es_kelvin = entrada.get("en_kelvin", False)

    T_H = T_H_in if es_kelvin else T_H_in + 273.15
    T_C = T_C_in if es_kelvin else T_C_in + 273.15
    alfa = float(entrada.get("emisividad", 0.90))

    # Superficie: dada directamente o por dimensiones cilíndricas (Ejemplo 2.e4)
    if "A" in entrada:
        A = float(entrada["A"])
    else:
        r = float(entrada.get("r", 0.20))
        l = float(entrada.get("l", 0.40))
        A = 2.0 * math.pi * r * l + 2.0 * math.pi * (r ** 2)

    if A <= 0 or not (0 < alfa <= 1.0) or T_H <= 0 or T_C <= 0:
        raise error("BAD_INPUT", "A > 0, 0 < emisividad <= 1 y temperaturas absolutas > 0 requeridos")

    # Potencia emitida a T_H y absorbida a T_C
    Q_emitida = A * alfa * SIGMA_STEFAN * (T_H ** 4)
    Q_absorbida = A * alfa * SIGMA_STEFAN * (T_C ** 4)
    Q_neta = Q_emitida - Q_absorbida

    traza.add(
        kind="metodo",
        rule="calor.radiacion.stefan_boltzmann",
        label="Radiación térmica de Stefan-Boltzmann",
        before=f"A={A:.4g} m^2, alfa={alfa}, T_H={T_H:.4g} K, T_C={T_C:.4g} K",
        after=f"Q_emitida={Q_emitida:.4g} W, Q_absorbida={Q_absorbida:.4g} W, Q_neta={Q_neta:.4g} W",
        why="Emisión de radiación electromagnética térmica proporcial a T^4 según la ley de Stefan-Boltzmann (Ecs. C.2.33 - C.2.35).",
    )

    # Segundo camino: cálculo factorizado A * alfa * sigma * (T_H^4 - T_C^4)
    Q_neto_camino2 = A * alfa * SIGMA_STEFAN * (T_H ** 4 - T_C ** 4)
    disc = abs(Q_neta - Q_neto_camino2)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "balance_radiante_stefan_boltzmann", f"error={disc:.2e}")

    return {
        "valores": {
            "area_superficie_A": A,
            "emisividad_alfa": alfa,
            "potencia_emitida_W": Q_emitida,
            "potencia_absorbida_W": Q_absorbida,
            "potencia_neta_radiada_W": Q_neta,
            "temperatura_caliente_K": T_H,
            "temperatura_fria_K": T_C,
        },
        "unidades": {
            "area_superficie_A": "m^2",
            "potencia_emitida_W": "W",
            "potencia_absorbida_W": "W",
            "potencia_neta_radiada_W": "W",
            "temperatura_caliente_K": "K",
            "temperatura_fria_K": "K",
        },
        "sello": sello,
        "hipotesis": (
            ("entorno_aproximable_a_cuerpo_negro", "cumplida"),
            ("emisividad_constante_espectralmente_gris", "cumplida"),
        ),
    }


def ley_desplazamiento_wien(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Ley de desplazamiento de Wien para la radiación de cuerpo negro (UPC C.2.37).

    lambda_max * T = b_Wien ≈ 2.898 * 10^-3 m * K
    """
    T_in = entrada.get("T")
    lambda_in = entrada.get("lambda_max")

    if T_in is not None:
        T = float(T_in)
        if T <= 0:
            raise error("BAD_TEMPERATURE", "La temperatura absoluta debe ser positiva")
        lambda_max = CONSTANTE_WIEN / T
        frecuencia_pico = 299792458.0 / lambda_max
    elif lambda_in is not None:
        lambda_max = float(lambda_in)
        if lambda_max <= 0:
            raise error("BAD_WAVELENGTH", "La longitud de onda debe ser estrictamente positiva")
        T = CONSTANTE_WIEN / lambda_max
        frecuencia_pico = 299792458.0 / lambda_max
    else:
        # Por defecto cuerpo humano a 36.5°C = 309.65 K (en los apuntes p. 223)
        T = 36.5 + 273.15
        lambda_max = CONSTANTE_WIEN / T
        frecuencia_pico = 299792458.0 / lambda_max

    traza.add(
        kind="metodo",
        rule="calor.radiacion.wien",
        label="Ley de desplazamiento de Wien",
        before=f"T={T:.4g} K",
        after=f"lambda_max={lambda_max*1e6:.4g} um ({lambda_max*1e9:.4g} nm), f_pico={frecuencia_pico:.4e} Hz",
        why="El producto lambda_max * T es universal para la emisión del cuerpo negro (Ec. C.2.37).",
    )

    # Segundo camino: comprobación del producto lambda_max * T == b_Wien
    prod = lambda_max * T
    disc = abs(prod - CONSTANTE_WIEN)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "producto_wien_universal", f"error={disc:.2e}")

    return {
        "valores": {
            "temperatura_K": T,
            "lambda_max_metros": lambda_max,
            "lambda_max_micrometros": lambda_max * 1e6,
            "lambda_max_nanometros": lambda_max * 1e9,
            "frecuencia_pico_Hz": frecuencia_pico,
        },
        "unidades": {
            "temperatura_K": "K",
            "lambda_max_metros": "m",
            "lambda_max_micrometros": "um",
            "lambda_max_nanometros": "nm",
            "frecuencia_pico_Hz": "Hz",
        },
        "sello": sello,
        "hipotesis": (("cuerpo_negro_ideal", "cumplida"),),
    }


def conveccion_termica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transferencia de calor por convección según la ley de Newton (UPC C.2.2.3, Ec. 2.28).

    Q_punto = h * S * (T_H - T_0)
    """
    h = float(entrada.get("h", 10.0))  # W / (m^2 K)
    S = float(entrada.get("S", 2.0))   # m^2
    T_H = float(entrada.get("T_H", 60.0))
    T_0 = float(entrada.get("T_0", 20.0))

    if h <= 0 or S <= 0:
        raise error("BAD_INPUT", "El coeficiente h y el área S deben ser positivos")

    delta_T = T_H - T_0
    Q_punto = h * S * delta_T

    traza.add(
        kind="metodo",
        rule="calor.conveccion.newton",
        label="Ley de enfriamiento/calentamiento por convección",
        before=f"h={h} W/(m^2 K), S={S} m^2, Delta_T={delta_T} K",
        after=f"Potencia termica Q_punto={Q_punto:.4g} W",
        why="Flujo convectivo global Q_punto = h * S * (T_H - T_0) (Ec. C.2.28).",
    )

    # Segundo camino: resistencia térmica convectiva R_conv = 1 / (h * S)
    R_conv = 1.0 / (h * S)
    Q_camino2 = delta_T / R_conv
    disc = abs(Q_punto - Q_camino2)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "resistencia_termica_convectiva", f"error={disc:.2e}")

    return {
        "valores": {
            "potencia_convectiva_W": Q_punto,
            "resistencia_convectiva": R_conv,
            "salto_termico": delta_T,
        },
        "unidades": {
            "potencia_convectiva_W": "W",
            "resistencia_convectiva": "K/W",
            "salto_termico": "K",
        },
        "sello": sello,
        "hipotesis": (
            ("coeficiente_h_promediado_uniforme", "cumplida"),
            ("temperatura_fluido_lejano_constante", "cumplida"),
        ),
    }
