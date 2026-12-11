# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: fotonica de enlace (oleada 2, §9.37 paso 4).

Dispersion modal/cromatica de una fibra escalonada y presupuesto de un
enlace optico con modulacion de intensidad y fotodetector. Cada
operacion lleva segundo camino independiente y sello honesto.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num


def fibra_dispersion_modal(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Ensanchamiento temporal por dispersion modal y cromatica en fibra escalonada (PHY-PHO-002).

    tau_modal ~ L*n1*Delta/c con Delta=(n1-n2)/n1; tau_crom = |D|*dLambda*L.
    Segundo camino: retardo del rayo meridional extremo (angulo maximo de guiado).
    """
    n1 = num(entrada, "n1")
    n2 = num(entrada, "n2")
    radio = num(entrada, "radio_nucleo_m")
    lam = num(entrada, "lambda_vacio_m")
    longitud = num(entrada, "longitud_m")
    d_lambda = num(entrada, "delta_lambda_nm")
    d_crom = num(entrada, "D_cromatica_ps_nm_km")
    if not (n1 > n2 > 0) or radio <= 0 or lam <= 0 or longitud <= 0 or d_lambda < 0:
        raise error("BAD_INPUT", "n1 > n2 > 0, radio/lambda/longitud > 0 y delta_lambda_nm >= 0 requeridos")
    c_luz = _cte("c")
    apertura = math.sqrt(n1 * n1 - n2 * n2)
    parametro_v = 2.0 * math.pi * radio * apertura / lam
    delta_rel = (n1 - n2) / n1
    tau_modal = longitud * n1 * delta_rel / c_luz
    tau_crom = abs(d_crom) * d_lambda * (longitud / 1000.0) * 1e-12
    tau_total = math.sqrt(tau_modal ** 2 + tau_crom ** 2)
    if tau_total <= 0:
        raise error("BAD_INPUT", "ensanchamiento total nulo: revisa delta_lambda_nm / D_cromatica_ps_nm_km")
    tasa_max = 1.0 / (2.0 * tau_total)
    sin_theta = min(apertura / n1, 1.0)
    cos_theta = math.sqrt(1.0 - sin_theta * sin_theta)
    tau_rayo = (longitud * n1 / c_luz) * (1.0 / cos_theta - 1.0)
    cercano = math.isclose(tau_rayo, tau_modal, rel_tol=0.05, abs_tol=0.0)
    traza.add(
        kind="metodo", rule="fibra.dispersion_modal_cromatica",
        label="Dispersion modal y cromática de fibra escalonada",
        before=f"L={longitud:g} m, n1={n1:g}, n2={n2:g}, dLambda={d_lambda:g} nm",
        after=f"tau_modal={tau_modal:.6g} s, tau_crom={tau_crom:.6g} s, tau_total={tau_total:.6g} s",
        why="Retardos modal (rayos extremos) y cromático (D*dLambda*L); segundo camino por el rayo meridional maximo.",
    )
    return {
        "valores": {
            "apertura_numerica": apertura,
            "parametro_V": parametro_v,
            "tau_modal_s": tau_modal,
            "tau_cromatica_s": tau_crom,
            "tau_total_s": tau_total,
            "tasa_maxima_Hz": tasa_max,
        },
        "unidades": {
            "apertura_numerica": "1", "parametro_V": "1",
            "tau_modal_s": "s", "tau_cromatica_s": "s", "tau_total_s": "s",
            "tasa_maxima_Hz": "Hz",
        },
        "sello": Seal(
            VERIFIED if cercano else NUMERIC_ONLY,
            "tau_modal_rayo_extremo",
            f"tau_modal={tau_modal:.6g}, tau_rayo={tau_rayo:.6g}",
        ),
        "hipotesis": (
            ("fibra_escalonada", "asumida"),
            ("criterio_tasa_1_sobre_2_tau_total", "asumido"),
        ),
    }


def enlace_optico_modulado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Presupuesto de potencia de un enlace optico con modulacion de intensidad y fotodetector (PHY-PHO-001).

    P_out(dBm) = P_in(dBm) - atenuacion - insercion + ganancia; la corriente
    media del fotodetector es R * P_out y la modulacion sinusoidal de
    profundidad m genera pico/valle I*(1±m). Segundo camino: el mismo
    balance en milivatios lineales.
    """
    p_in_dbm = num(entrada, "potencia_fuente_dBm")
    atenuacion = num(entrada, "atenuacion_fibra_dB")
    insercion = num(entrada, "perdida_insercion_dB")
    ganancia = num(entrada, "ganancia_dB")
    profundidad = num(entrada, "profundidad_modulacion")
    responsividad = num(entrada, "responsividad_A_W")
    if atenuacion < 0 or insercion < 0 or not (0.0 <= profundidad <= 1.0) or responsividad <= 0:
        raise error("BAD_INPUT", "atenuacion/perdida >= 0, 0 <= profundidad_modulacion <= 1 y responsividad_A_W > 0")
    p_out_dbm = p_in_dbm - atenuacion - insercion + ganancia
    p_out_mw = 10.0 ** (p_out_dbm / 10.0)
    p_lineal_mw = (10.0 ** (p_in_dbm / 10.0)) * (10.0 ** (-atenuacion / 10.0)) \
        * (10.0 ** (-insercion / 10.0)) * (10.0 ** (ganancia / 10.0))
    verificado = math.isclose(p_out_mw, p_lineal_mw, rel_tol=1e-9, abs_tol=1e-15)
    corriente_media = (p_out_mw / 1000.0) * responsividad
    traza.add(
        kind="metodo", rule="enlace_optico.presupuesto_modulado",
        label="Presupuesto de enlace óptico modulado con fotodetector",
        before=f"P_in={p_in_dbm:g} dBm, perdidas={atenuacion + insercion:g} dB, ganancia={ganancia:g} dB",
        after=f"P_out={p_out_dbm:.6g} dBm ({p_out_mw:.6g} mW), I_media={corriente_media:.6g} A",
        why="Balance de potencia en dB; segundo camino en milivatios lineales y corriente por responsividad.",
    )
    return {
        "valores": {
            "potencia_salida_dBm": p_out_dbm,
            "potencia_salida_mW": p_out_mw,
            "corriente_media_A": corriente_media,
            "corriente_pico_A": corriente_media * (1.0 + profundidad),
            "corriente_valle_A": corriente_media * (1.0 - profundidad),
        },
        "unidades": {
            "potencia_salida_dBm": "dBm", "potencia_salida_mW": "mW",
            "corriente_media_A": "A", "corriente_pico_A": "A", "corriente_valle_A": "A",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "balance_dbm_lineal", f"P_out={p_out_mw:.6g} mW, lineal={p_lineal_mw:.6g} mW"),
        "hipotesis": (
            ("detector_lineal_no_saturado", "asumida"),
            ("modulacion_sinusoidal_de_intensidad", "asumida"),
        ),
    }