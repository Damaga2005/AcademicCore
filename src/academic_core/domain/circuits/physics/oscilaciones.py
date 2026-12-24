# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Osciladores y Fenómenos Resonantes (UPC Temas 3.4, 3.5, 3.6).

Movimiento armónico simple (MAS), oscilador armónico amortiguado (regímenes sobreamortiguado,
crítico e infra-amortiguado, decaimiento logarítmico, factor Q), y oscilador forzado en
régimen estacionario (impedancia mecánica compleja Z, resonancia de velocidad y posición,
potencia media absorbida y frecuencias de corte a mitad de potencia).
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
from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contraste import avanzar, contraste, iguales
from academic_core.domain.circuits.physics.contrato import (
    error,
    falta,
    num,
)


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy
def oscilador_armonico_simple(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Movimiento Armónico Simple (MAS) (UPC Tema 3.4 y Ejemplo 3.e7).

    Ecuación diferencial: d2x/dt2 + omega0^2 * x = 0
    Parámetros característicos:
      omega0 = sqrt(k / m)
      T0 = 2*pi / omega0
      f0 = omega0 / (2*pi)
    Evolución temporal:
      x(t) = A * cos(omega0 * t + phi)
      v(t) = -A * omega0 * sin(omega0 * t + phi) = v0 * cos(omega0 * t + phi + pi/2)
      a(t) = -A * omega0^2 * cos(omega0 * t + phi)
    Energía y equipartición:
      E = 0.5 * k * A^2 = 0.5 * m * v0^2
      <Ek> = <U> = 0.5 * E = 0.25 * k * A^2
    """
    m = num(entrada, "m")
    k = entrada.get("k")
    omega0_in = entrada.get("omega0")
    A_in = entrada.get("A")
    v0_in = entrada.get("v0")
    a0_in = entrada.get("a0")

    if m <= 0:
        raise error("BAD_MASS", "La masa m debe ser estrictamente positiva")

    # Deducción de parámetros base
    if k is not None:
        k_val = float(k)
        if k_val <= 0:
            raise error("BAD_INPUT", "k debe ser positiva")
        omega0 = math.sqrt(k_val / m)
    elif omega0_in is not None:
        omega0 = float(omega0_in)
        if omega0 <= 0:
            raise error("BAD_INPUT", "omega0 debe ser positiva")
        k_val = m * (omega0 ** 2)
    elif v0_in is not None and a0_in is not None:
        # Ejemplo 3.e7: v0 = 0.808 m/s, a0 = 6.53 m/s^2 => omega0 = a0 / v0
        v_max = float(v0_in)
        a_max = float(a0_in)
        if v_max <= 0 or a_max <= 0:
            raise error("BAD_INPUT", "v0 y a0 deben ser positivas")
        omega0 = a_max / v_max
        k_val = m * (omega0 ** 2)
        A_in = v_max / omega0
    else:
        raise falta("k", "omega0", "v0 y a0")

    # Amplitud
    if A_in is not None:
        A = float(A_in)
        v_max = omega0 * A
        a_max = (omega0 ** 2) * A
    elif v0_in is not None:
        v_max = float(v0_in)
        A = v_max / omega0
        a_max = omega0 * v_max
    else:
        raise falta("A", "v0")

    T0 = 2.0 * math.pi / omega0
    f0 = 1.0 / T0

    # Energías
    E_total = 0.5 * k_val * (A ** 2)
    Ek_media = 0.5 * E_total
    U_media = 0.5 * E_total

    # Puntos específicos de Ejemplo 3.e7:
    # 1. En x = A / 2: U = 0.25 * E, Ek = 0.75 * E
    U_mitad_amplitud = 0.5 * k_val * ((A / 2.0) ** 2)
    Ek_mitad_amplitud = E_total - U_mitad_amplitud
    # 2. Desplazamiento para Ek == U: x = A / sqrt(2)
    x_equiparticion = A / math.sqrt(2.0)

    traza.add(
        kind="metodo",
        rule="oscilaciones.mas.parametros",
        label="Cálculo analítico de oscilador armónico simple",
        before=f"m={m} kg, k={k_val:.4g} N/m, A={A:.4g} m",
        after=f"omega0={omega0:.4g} rad/s, T0={T0:.4g} s, v_max={v_max:.4g} m/s, E={E_total:.4g} J",
        why="Ecuación del MAS d2x/dt2 + (k/m)x = 0 con leyes de conservación de energía mecánica (Ecs. 3.51 y 3.61).",
        latex=LF.sistema(
            LF.ec(r"\omega_{0}", r"\sqrt{\frac{«k»}{«m»}}", {"k": ("k", k_val), "m": ("m", m)}, omega0, "rad/s"),
            LF.ec("T_{0}", r"\frac{2\pi}{«w»}", {"w": (r"\omega_{0}", omega0)}, T0, "s"),
            LF.ec(r"v_{\max}", r"«w»·«A»", {"w": (r"\omega_{0}", omega0), "A": ("A", A)}, v_max, "m/s"),
            LF.ec("E", r"\frac{1}{2}·«k»·«A»^{2}", {"k": ("k", k_val), "A": ("A", A)}, E_total, "J"),
        ),
    )

    # Segundo camino: coherencia por velocidad máxima E = 0.5 * m * v_max^2
    E_camino2 = 0.5 * m * (v_max ** 2)
    disc = abs(E_total - E_camino2)
    sello = Seal(VERIFIED if iguales(E_total, E_camino2) else DISCREPANT, "equivalencia_energia_potencial_cinetica_maxima", f"error={disc:.2e}")

    _xs_g, _ys_g = _muestrear(lambda t: A * math.cos(omega0 * t), 0.0, T0)
    grafica_osc = _grafica_xy([_serie_xy("x(t)", _xs_g, _ys_g)], "t (s)", "x (m)", "Posición del MAS en un periodo")

    return {
        "grafica": grafica_osc,
        "valores": {
            "m": m,
            "k": k_val,
            "omega0": omega0,
            "frecuencia_f0": f0,
            "periodo_T0": T0,
            "amplitud_A": A,
            "velocidad_maxima_v0": v_max,
            "aceleracion_maxima_a0": a_max,
            "energia_mecanica_total": E_total,
            "energia_cinetica_media": Ek_media,
            "energia_potencial_media": U_media,
            "U_a_mitad_amplitud": U_mitad_amplitud,
            "Ek_a_mitad_amplitud": Ek_mitad_amplitud,
            "x_donde_Ek_igual_U": x_equiparticion,
        },
        "unidades": {
            "m": "kg",
            "k": "N/m",
            "omega0": "rad/s",
            "frecuencia_f0": "Hz",
            "periodo_T0": "s",
            "amplitud_A": "m",
            "velocidad_maxima_v0": "m/s",
            "aceleracion_maxima_a0": "m/s^2",
            "energia_mecanica_total": "J",
            "U_a_mitad_amplitud": "J",
            "Ek_a_mitad_amplitud": "J",
            "x_donde_Ek_igual_U": "m",
        },
        "sello": sello,
        "hipotesis": (
            ("sistema_conservativo_lineal", "cumplida"),
            ("aproximacion_pequenas_oscilaciones", "cumplida"),
        ),
    }


def _latex_amortiguado(m, k, b, omega0, tau, Q, b_crit, regimen, beta, omega_prime) -> str:
    val = {"m": ("m", m), "k": ("k", k), "b": ("b", b), "w": (r"\omega_{0}", omega0), "tau": (r"\tau", tau),
           "Q": ("Q", Q)}
    lineas = [
        LF.ec(r"\omega_{0}", r"\sqrt{\frac{«k»}{«m»}}", val, omega0, "rad/s"),
        LF.ec(r"\tau", r"\frac{«m»}{«b»}", val, tau, "s"),
        LF.ec("Q", r"«w»·«tau»", val, Q),
        LF.ec(r"b_{c}", r"2·«m»·«w»", val, b_crit, "kg/s"),
    ]
    if regimen == "infraamortiguado":
        lineas += [r"Q > \frac{1}{2} \;\Longrightarrow\; \text{infraamortiguado}",
                   LF.ec(r"\omega'", r"«w»·\sqrt{1 - \frac{1}{4·«Q»^{2}}}", val, omega_prime, "rad/s")]
    elif regimen == "sobreamortiguado":
        lineas += [r"Q < \frac{1}{2} \;\Longrightarrow\; \text{sobreamortiguado}",
                   LF.ec(r"\beta", r"\sqrt{\frac{1}{4·«tau»^{2}} - «w»^{2}}", val, beta, "s^{-1}")]
    else:
        lineas.append(r"Q = \frac{1}{2} \;\Longrightarrow\; \text{amortiguamiento crítico}")
    return LF.sistema(*lineas)


def oscilador_amortiguado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Oscilador armónico amortiguado en régimen libre (UPC Tema 3.5, Ecs. 3.65 - 3.75, Ejemplos 3.e8, 3.e9, 3.e10).

    Ecuación diferencial: m * d2x/dt2 + b * dx/dt + k * x = 0
    Parámetros:
      omega0 = sqrt(k / m)
      tau = m / b
      Q = omega0 * tau
      b_crit = 2 * m * omega0 = 2 * sqrt(m * k)
    Regímenes:
      - Q < 0.5 (Sobreamortiguado): raices reales beta = sqrt(1/(4*tau^2) - omega0^2)
      - Q == 0.5 (Amortiguamiento crítico): b = b_crit
      - Q > 0.5 (Infra-amortiguado): oscilaciones con omega' = omega0 * sqrt(1 - 1/(4*Q^2))
        pseudoperiodo T' = 2*pi / omega'
        envolvente efectiva A_ef(t) = A * exp(-t / (2*tau))
        decaimiento logarítmico delta = T' / (2*tau) = pi / sqrt(Q^2 - 1/4)
        pérdida relativa de energía por ciclo: -Delta(E)/E = 1 - exp(-T'/tau) ≈ 2*pi / Q
    """
    m = num(entrada, "m")
    k = num(entrada, "k")
    b = num(entrada, "b")

    if m <= 0 or k <= 0 or b <= 0:
        raise error("BAD_INPUT", "m, k y b deben ser estrictamente positivos")

    omega0 = math.sqrt(k / m)
    tau = m / b
    Q = omega0 * tau
    b_crit = 2.0 * m * omega0

    if Q < 0.5 - 1e-12:
        regimen = "sobreamortiguado"
        beta = math.sqrt((1.0 / (4.0 * tau * tau)) - (omega0 ** 2))
        omega_prime = 0.0
        T_prime = float("inf")
        delta_log = float("inf")
        frac_perdida_ciclo = 1.0
    elif abs(Q - 0.5) <= 1e-12:
        regimen = "critico"
        beta = 0.0
        omega_prime = 0.0
        T_prime = float("inf")
        delta_log = float("inf")
        frac_perdida_ciclo = 1.0
    else:
        regimen = "infraamortiguado"
        beta = 0.0
        # Frecuencia exacta de oscilación (Ec. 3.69)
        omega_prime = omega0 * math.sqrt(1.0 - 1.0 / (4.0 * Q * Q))
        T_prime = 2.0 * math.pi / omega_prime
        # Decaimiento logarítmico exacto (Ec. 3.75)
        delta_log = math.pi / math.sqrt(Q * Q - 0.25)
        # Pérdida de energía por ciclo (Ec. 3.90)
        frac_perdida_ciclo = 1.0 - math.exp(-T_prime / tau)

    # Estimación de pérdida aproximada para alta Q: 2*pi / Q (Ec. 3.91)
    frac_perdida_alta_Q = (2.0 * math.pi / Q) if Q > 0 else 0.0

    traza.add(
        kind="metodo",
        rule="oscilaciones.amortiguado.regimen",
        label=f"Análisis del oscilador amortiguado: régimen {regimen}",
        before=f"m={m} kg, k={k} N/m, b={b} kg/s",
        after=f"omega0={omega0:.4g} rad/s, tau={tau:.4g} s, Q={Q:.4g}, b_crit={b_crit:.4g} kg/s, omega'={omega_prime:.4g} rad/s",
        why="Raíces de la ecuación característica alpha^2 + (1/tau)*alpha + omega0^2 = 0 clasificadas por el factor de calidad Q = omega0*tau (Ecs. 3.66 y 3.67).",
        latex=_latex_amortiguado(m, k, b, omega0, tau, Q, b_crit, regimen, beta, omega_prime),
    )

    # Segundo camino independiente: comprobación de consistencia del decaimiento logarítmico
    # delta = T' / (2*tau)
    if regimen == "infraamortiguado":
        delta_camino2 = T_prime / (2.0 * tau)
        pares = [(delta_log, delta_camino2)]
        if T_prime * omega0 < 200.0:                         # y el movimiento, paso a paso: tras un ciclo, la amplitud ha bajado e^−δ
            tras = avanzar(lambda _t, y: (y[1], -(k * y[0] + b * y[1]) / m), (1.0, -0.5 / tau), T_prime, 4000)[0]
            pares.append((math.exp(-delta_log), tras, 1.0))
        sello = contraste("consistencia_delta_logaritmico", f"delta={delta_log:.6g}", *pares, rel=1e-7)
    else:
        raices = (-0.5 / tau + beta, -0.5 / tau - beta)      # tienen que anular m·s² + b·s + k
        sello = contraste("análisis_raices_caracteristicas", f"régimen={regimen}", *((m * s * s + b * s + k, 0.0, b * abs(raices[1])) for s in raices))

    return {
        "valores": {
            "regimen": regimen,
            "frecuencia_propia_omega0": omega0,
            "constante_tiempo_tau": tau,
            "factor_calidad_Q": Q,
            "coeficiente_amortiguamiento_critico_bcrit": b_crit,
            "frecuencia_exacta_omega_prime": omega_prime,
            "pseudoperiodo_T_prime": T_prime,
            "decaimiento_logaritmico_delta": delta_log,
            "perdida_energia_por_ciclo_exacta": frac_perdida_ciclo,
            "perdida_energia_por_ciclo_aprox_alta_Q": frac_perdida_alta_Q,
        },
        "unidades": {
            "frecuencia_propia_omega0": "rad/s",
            "constante_tiempo_tau": "s",
            "coeficiente_amortiguamiento_critico_bcrit": "kg/s",
            "frecuencia_exacta_omega_prime": "rad/s",
            "pseudoperiodo_T_prime": "s",
        },
        "sello": sello,
        "hipotesis": (
            ("rozamiento_viscoso_lineal", "cumplida"),
            ("regimen_identificado", regimen),
            ("aproximacion_alta_Q", "valida" if Q > 4.0 else "usar_formulas_exactas"),
        ),
    }


def _latex_forzado(m, k, b, F0, omega, Z0, phi_Z, v0, A, P) -> str:
    val = {"m": ("m", m), "k": ("k", k), "b": ("b", b), "F0": ("F_{0}", F0), "w": (r"\omega", omega),
           "Z": ("|Z|", Z0), "v0": ("v_{0}", v0)}
    return LF.sistema(
        r"Z(\omega) = b + \mathrm{j}\left(m\omega - \frac{k}{\omega}\right)",
        LF.ec("|Z|", r"\sqrt{«b»^{2} + \left(«m»·«w» - \frac{«k»}{«w»}\right)^{2}}", val, Z0, r"N\cdot s/m"),
        LF.ec(r"\varphi_{Z}", r"\arctan\frac{«m»·«w» - \frac{«k»}{«w»}}{«b»}", val, phi_Z, "rad"),
        LF.ec("v_{0}", r"\frac{«F0»}{«Z»}", val, v0, "m/s"),
        LF.ec("A", r"\frac{«v0»}{«w»}", val, A, "m"),
        LF.ec(r"\langle P\rangle", r"\frac{1}{2}·\frac{«F0»^{2}}{«Z»^{2}}·«b»", val, P, "W"),
    )


def oscilador_forzado_estacionario(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Oscilador armónico forzado y resonancia mecánica (UPC Tema 3.6, Ecs. 3.93 - 3.128, Ejemplos 3.e11, 3.e12).

    Fuerza excitadora: F(t) = F0 * cos(omega * t)
    Impedancia mecánica compleja: Z(omega) = b + j * (m * omega - k / omega) = Z0 * exp(j * phi_Z)
    Respuesta estacionaria:
      v(t) = (F0 / Z0) * cos(omega * t - phi_Z)
      x(t) = (F0 / (omega * Z0)) * cos(omega * t - phi_Z - pi/2)
    Resonancia de velocidad: omega = omega0 = sqrt(k/m), Z0_min = b, v0_max = F0 / b, phi_Z = 0
    Resonancia de posición: omega_r = omega0 * sqrt(1 - 1/(2*Q^2)) (si Q > 1/sqrt(2))
    Potencia media absorbida: <P>(omega) = 0.5 * (F0^2 / Z0^2) * b
    Frecuencias de corte a mitad de potencia: omega_c = omega0 * sqrt(1 + 1/(4*Q^2)) +- 1/(2*tau)
    Ancho de banda: Delta_omega = B = 1 / tau = b / m
    Relación de calidad: Q = omega0 / Delta_omega = omega0 * tau
    """
    m = num(entrada, "m")
    k = num(entrada, "k")
    b = num(entrada, "b")
    F0 = num(entrada, "F0")
    omega = num(entrada, "omega")

    if m <= 0 or k <= 0 or b <= 0 or F0 <= 0 or omega <= 0:
        raise error("BAD_INPUT", "m, k, b, F0 y omega deben ser estrictamente positivos")

    omega0 = math.sqrt(k / m)
    tau = m / b
    Q = omega0 * tau

    # Impedancia mecánica compleja en la frecuencia de excitación omega (Ec. 3.99 - 3.100)
    parte_real_Z = b
    parte_imag_Z = m * omega - k / omega
    Z0 = math.hypot(parte_real_Z, parte_imag_Z)
    phi_Z = math.atan2(parte_imag_Z, parte_real_Z)

    # Amplitudes estacionarias
    v0 = F0 / Z0
    A = v0 / omega
    a0 = omega * v0

    # Potencia media absorbida a la frecuencia dada (Ec. 3.118)
    P_media = 0.5 * (F0 ** 2 / (Z0 ** 2)) * b

    # Condición de resonancia de velocidad (omega = omega0)
    Z0_min = b
    v0_res = F0 / b
    P_max_res = 0.5 * (F0 ** 2) / b
    A_res_aprox = Q * (F0 / k)

    # Resonancia en posición (Ec. 3.107)
    if Q > 1.0 / math.sqrt(2.0):
        omega_res_pos = omega0 * math.sqrt(1.0 - 1.0 / (2.0 * Q * Q))
        A_max_exacta = F0 / (b * omega0 * math.sqrt(1.0 - 1.0 / (4.0 * Q * Q)))
    else:
        omega_res_pos = 0.0
        A_max_exacta = F0 / k

    # Frecuencias de corte a mitad de potencia (Ec. 3.125)
    radicando_corte = 1.0 + 1.0 / (4.0 * Q * Q)
    term_omega0 = omega0 * math.sqrt(radicando_corte)
    omega_c1 = term_omega0 - 1.0 / (2.0 * tau)
    omega_c2 = term_omega0 + 1.0 / (2.0 * tau)
    ancho_banda = 1.0 / tau  # = omega_c2 - omega_c1 = b/m, sin restar dos frecuencias casi iguales

    traza.add(
        kind="metodo",
        rule="oscilaciones.forzado.impedancia",
        label="Cálculo mediante impedancia mecánica compleja Z(omega)",
        before=f"m={m} kg, k={k} N/m, b={b} kg/s, F0={F0} N, omega={omega} rad/s",
        after=f"Z0={Z0:.4g} Ns/m, phi_Z={phi_Z:.4g} rad, v0={v0:.4g} m/s, A={A:.4g} m, <P>={P_media:.4g} W",
        why="En régimen permanente sinusoidal, la fuerza compleja F0*e^(jwt) y la velocidad v0*e^(jwt) se relacionan mediante Z = b + j(m*omega - k/omega) (Ecs. 3.98 y 3.100).",
        latex=_latex_forzado(m, k, b, F0, omega, Z0, phi_Z, v0, A, P_media),
    )

    # Segundo camino independiente: comprobar que en las frecuencias de corte <P> == 0.5 * P_max_res
    Z0_corte1 = math.hypot(b, m * omega_c1 - k / omega_c1)
    P_corte1 = 0.5 * (F0 ** 2 / (Z0_corte1 ** 2)) * b
    disc_corte = abs(P_corte1 - 0.5 * P_max_res) / P_max_res

    sello = Seal(
        VERIFIED if (disc_corte < 1e-4 and iguales(omega_c2 - omega_c1, ancho_banda, escala=omega_c2)) else DISCREPANT,
        "frecuencias_corte_mitad_potencia_y_ancho_banda",
        f"err_corte={disc_corte*100:.2e}%",
    )

    return {
        "valores": {
            "frecuencia_excitacion_omega": omega,
            "frecuencia_propia_omega0": omega0,
            "factor_calidad_Q": Q,
            "constante_tiempo_tau": tau,
            "modulo_impedancia_Z0": Z0,
            "fase_impedancia_phi_Z": phi_Z,
            "amplitud_velocidad_v0": v0,
            "amplitud_posicion_A": A,
            "amplitud_aceleracion_a0": a0,
            "potencia_media_absorbida": P_media,
            "potencia_maxima_resonancia": P_max_res,
            "velocidad_maxima_resonancia": v0_res,
            "frecuencia_resonancia_posicion": omega_res_pos,
            "amplitud_maxima_posicion": A_max_exacta,
            "frecuencia_corte_inferior_wc1": omega_c1,
            "frecuencia_corte_superior_wc2": omega_c2,
            "ancho_de_banda_Delta_omega": ancho_banda,
            "desfase_velocidad_grados": -math.degrees(phi_Z),
        },
        "unidades": {
            "frecuencia_excitacion_omega": "rad/s",
            "frecuencia_propia_omega0": "rad/s",
            "constante_tiempo_tau": "s",
            "modulo_impedancia_Z0": "N*s/m",
            "fase_impedancia_phi_Z": "rad",
            "amplitud_velocidad_v0": "m/s",
            "amplitud_posicion_A": "m",
            "amplitud_aceleracion_a0": "m/s^2",
            "potencia_media_absorbida": "W",
            "potencia_maxima_resonancia": "W",
            "velocidad_maxima_resonancia": "m/s",
            "frecuencia_resonancia_posicion": "rad/s",
            "amplitud_maxima_posicion": "m",
            "frecuencia_corte_inferior_wc1": "rad/s",
            "frecuencia_corte_superior_wc2": "rad/s",
            "ancho_de_banda_Delta_omega": "rad/s",
        },
        "sello": sello,
        "hipotesis": (
            ("regimen_permanente_estacionario", "cumplida"),
            ("fuerza_excitadora_armonica_pura", "cumplida"),
            ("linealidad_parametros_constantes", "cumplida"),
        ),
    }
