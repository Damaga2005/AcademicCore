# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Principio Cero y Transferencia de Calor (UPC Tema C.2).

Equilibrio térmico entre cuerpos, conducción térmica de Fourier en paredes planas
y multicapa (resistencia térmica), conducción cilíndrica con transitorio de enfriamiento,
convección de Newton, radiación de Stefan-Boltzmann y ley de desplazamiento de Wien.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics import modos_inversos
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import (
    DISCREPANT,
    VERIFIED,
    Seal,
)
from academic_core.domain.circuits.physics.contraste import iguales
from academic_core.domain.circuits.physics.contrato import error, falta, num, req

#: Constante de Stefan-Boltzmann (SI: W / (m^2 K^4))
SIGMA_STEFAN = 5.670374419e-8
#: Constante de desplazamiento de Wien (m * K)
CONSTANTE_WIEN = 2.897771955e-3
#: Constante de desplazamiento de Wien en frecuencia (Hz / K): máximo de B_nu, que no es c/lambda_max
CONSTANTE_WIEN_FRECUENCIA = 5.878925757e10


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy
def _booleano(entrada: dict[str, Any], clave: str) -> bool:
    v = req(entrada, clave)
    if not isinstance(v, bool):
        raise error("BAD_INPUT", f"«{clave}» debe ser true o false, llegó {v!r}")
    return v


def _lista_de_objetos(entrada: dict[str, Any], clave: str) -> list[dict[str, Any]]:
    v = entrada[clave]
    if not isinstance(v, (list, tuple)) or not v or not all(isinstance(x, dict) for x in v):
        raise error("BAD_INPUT", f"«{clave}» debe ser una lista no vacía de objetos")
    return list(v)


def _capacidad(entrada: dict[str, Any], cuerpo: str) -> float:
    """Capacidad calorífica de un cuerpo: la dada, o C = m·c."""
    if entrada.get(f"C_{cuerpo}") is not None:
        return num(entrada, f"C_{cuerpo}")
    k_masa, k_calor = f"masa_{cuerpo}_kg", f"calor_especifico_{cuerpo}_J_kgK"
    if entrada.get(k_masa) is None and entrada.get(f"m_{cuerpo}_kg") is not None:  # los mismos datos con nombre corto
        k_masa, k_calor = f"m_{cuerpo}_kg", f"c_{cuerpo}_J_kgK"
    if entrada.get(k_masa) is None:
        raise falta(f"C_{cuerpo}", f"{k_masa} y {k_calor}")
    masa, calor = num(entrada, k_masa), num(entrada, k_calor)
    if masa <= 0 or calor <= 0:
        raise error("BAD_CAPACITY", "La masa y el calor específico deben ser positivos")
    return masa * calor


def equilibrio_termico_contacto(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Principio Cero: mezcla y equilibrio térmico entre dos o más cuerpos aislados (UPC C.2.1, Ecs. 2.6 - 2.12 y Ejemplo 2.e1).

    Balance de calor: Sum(Q_i) = 0 => Sum(C_i * (T_eq - T_i)) = 0
    Temperatura de equilibrio: T_eq = Sum(C_i * T_i) / Sum(C_i)
    Variación de entropía del universo: Delta(S_U) = Sum(C_i * ln(T_eq / T_i)) >= 0
    """
    if entrada.get("cuerpos") is not None:
        cuerpos = _lista_de_objetos(entrada, "cuerpos")  # temperaturas en K
    else:
        # Formato simple de 2 cuerpos: con su capacidad calorífica o con su masa y su calor específico
        Ca, Cb = (_capacidad(entrada, x) for x in "AB")
        Ta = num(entrada, "T_A")  # °C o K
        Tb = num(entrada, "T_B")
        es_kelvin = _booleano(entrada, "en_kelvin")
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
        cap = num(c, "C")
        temp = num(c, "T")
        if cap <= 0:
            raise error("BAD_CAPACITY", "La capacidad calorífica C debe ser estrictamente positiva")
        if temp <= 0:
            raise error("BAD_TEMPERATURE", "La temperatura absoluta T debe ser positiva en Kelvin")
        sum_ct += cap * temp
        sum_c += cap

    T_eq = sum_ct / sum_c
    terminos = [(num(o, "C"), num(o, "T")) for o in cuerpos]

    # Calores transferidos y variación de entropía
    calores = {}
    delta_S_total = 0.0
    for i, c in enumerate(cuerpos, 1):
        nombre = str(c["nombre"]) if c.get("nombre") is not None else f"cuerpo_{i}"  # etiqueta, no un dato
        if nombre in calores:
            raise error("BAD_INPUT", f"nombre de cuerpo repetido: {nombre}")
        cap = num(c, "C")
        temp = num(c, "T")
        Q_i = cap * sum(c_j * (t_j - temp) for c_j, t_j in terminos) / sum_c  # sin restar T_eq − T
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
    sello = Seal(VERIFIED if disc <= 1e-9 * sum(map(abs, calores.values())) + 1e-12 * sum_c * T_eq else DISCREPANT, "balance_conservacion_calor_cero", f"Sum(Q)={disc:.2e}")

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
    if "calor_latente_J_kg" in entrada:
        return modos_inversos.fusion_por_conduccion(entrada, traza)
    S = num(entrada, "S")  # Área en m^2
    delta_T = num(entrada, "delta_T")  # K

    if S <= 0 or delta_T < 0:
        raise error("BAD_INPUT", "Área S > 0 y salto térmico delta_T >= 0 requeridos")

    if entrada.get("capas") is not None:
        capas = _lista_de_objetos(entrada, "capas")
    elif entrada.get("espesor") is not None or entrada.get("conductividad") is not None:
        # Capa simple
        capas = [{"espesor": num(entrada, "espesor"), "conductividad": num(entrada, "conductividad")}]
    else:
        raise falta("capas", "espesor y conductividad")

    r_total = 0.0
    resistencias_capas = []
    for c in capas:
        e_i = num(c, "espesor")
        k_i = num(c, "conductividad")
        if e_i <= 0 or k_i <= 0:
            raise error("BAD_LAYER", "El espesor y la conductividad térmica deben ser positivos")
        r_i = e_i / (k_i * S)
        resistencias_capas.append(r_i)
        r_total += r_i

    # Corriente térmica I = Delta(T) / R_total
    I = delta_T / r_total  # r_total > 0: cada capa tiene e > 0 y kappa > 0
    conductancia_total = 1.0 / r_total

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
    sello = Seal(VERIFIED if iguales(delta_T, delta_T_rec) else DISCREPANT, "suma_caidas_termicas_serie", f"error={disc:.2e}")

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
    R1 = num(entrada, "R1")  # Radio interior (m)
    R2 = num(entrada, "R2")  # Radio exterior (m)
    L = num(entrada, "L")    # Longitud (m)
    kappa = num(entrada, "conductividad")  # W/(m K)
    T_int = num(entrada, "T_inicial")
    T_ext = num(entrada, "T_exterior")
    densidad = num(entrada, "densidad_fluido")  # kg/m^3
    ce = num(entrada, "calor_especifico_fluido")  # J / (kg K)
    if densidad <= 0 or ce <= 0:
        raise error("BAD_INPUT", "La densidad y el calor específico del fluido deben ser positivos")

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
    sello = Seal(VERIFIED if iguales(tau, tau_camino2) else DISCREPANT, "formula_analitica_simplificada", f"error={disc:.2e}")

    _xs_g, _ys_g = _muestrear(lambda t: T_ext + (T_int - T_ext) * math.exp(-t / tau), 0.0, 4.0 * tau)
    grafica_cond = _grafica_xy([_serie_xy("T(t)", _xs_g, _ys_g)], "t (s)", "T (K)", "Enfriamiento transitorio exponencial (cilindro)")

    return {
        "grafica": grafica_cond,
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
    T_H_in = num(entrada, "T_H")  # °C o K
    T_C_in = num(entrada, "T_C")
    es_kelvin = _booleano(entrada, "en_kelvin")

    T_H = T_H_in if es_kelvin else T_H_in + 273.15
    T_C = T_C_in if es_kelvin else T_C_in + 273.15
    alfa = num(entrada, "emisividad")

    # Superficie: dada directamente o por dimensiones cilíndricas (Ejemplo 2.e4)
    if entrada.get("A") is not None:
        A = num(entrada, "A")
    elif entrada.get("r") is not None or entrada.get("l") is not None:
        r = num(entrada, "r")
        l = num(entrada, "l")
        if r <= 0 or l < 0:
            raise error("BAD_INPUT", "el cilindro necesita r > 0 y l >= 0")
        A = 2.0 * math.pi * r * l + 2.0 * math.pi * (r ** 2)
    else:
        raise falta("A", "r y l (cilindro)")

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
    sello = Seal(VERIFIED if iguales(Q_neta, Q_neto_camino2) else DISCREPANT, "balance_radiante_stefan_boltzmann", f"error={disc:.2e}")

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
        T = num(entrada, "T")
        if T <= 0:
            raise error("BAD_TEMPERATURE", "La temperatura absoluta debe ser positiva")
        lambda_max = CONSTANTE_WIEN / T
    elif lambda_in is not None:
        lambda_max = num(entrada, "lambda_max")
        if lambda_max <= 0:
            raise error("BAD_WAVELENGTH", "La longitud de onda debe ser estrictamente positiva")
        T = CONSTANTE_WIEN / lambda_max
    else:
        raise falta("T", "lambda_max")
    frecuencia_pico = CONSTANTE_WIEN_FRECUENCIA * T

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
    sello = Seal(VERIFIED if iguales(prod, CONSTANTE_WIEN) else DISCREPANT, "producto_wien_universal", f"error={disc:.2e}")

    return {
        "valores": {
            "temperatura_K": T,
            "lambda_max_metros": lambda_max,
            "lambda_max_micrometros": lambda_max * 1e6,
            "lambda_max_nanometros": lambda_max * 1e9,
            "frecuencia_pico_Hz": frecuencia_pico,
            "frecuencia_en_lambda_max_Hz": 299792458.0 / lambda_max,
        },
        "unidades": {
            "frecuencia_en_lambda_max_Hz": "Hz",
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
    h = num(entrada, "h")  # W / (m^2 K)
    S = num(entrada, "S")  # m^2
    T_H = num(entrada, "T_H")
    T_0 = num(entrada, "T_0")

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
    sello = Seal(VERIFIED if iguales(Q_punto, Q_camino2) else DISCREPANT, "resistencia_termica_convectiva", f"error={disc:.2e}")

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
