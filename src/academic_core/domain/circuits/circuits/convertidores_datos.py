# SPDX-License-Identifier: MIT
"""Diseño inverso de convertidores ADC/DAC y temporización SAR (CI-9 / C-10).

* ``calc_diseno_adc_dac``:
  - Bits mínimos ``N`` desde resolución objetivo ``ΔV`` y ``V_ref`` (``N = ceil(log2(V_ref / ΔV))``);
  - Bits mínimos ``N`` desde ``SQNR`` objetivo en dB (``N = ceil((SQNR - 1.76)/6.02)``);
  - ``V_ref`` necesaria dados ``N`` y ``ΔV``;
  - Reloj mínimo del ADC SAR ``f_clk = (N + k_muestreo)·f_s`` y tiempo de conversión ``T_conv``.

Segundo camino independiente: comprobación directa de que ``N`` cumple las especificaciones
y ``N − 1`` las incumple (prueba de minimalidad exacta).
"""

from __future__ import annotations

import math
from decimal import Decimal

from academic_core.domain.circuits.circuits.calc_dispositivos import _entero, _num, _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.etapas import _cerca

registra(Calculadora(
    "CI-CALC-diseno-adc-dac", "analogico",
    "Diseño inverso de ADC/DAC: bits ↔ resolución, V_ref y reloj SAR",
    (("resolucion_obj", "V"), ("vref", "V"), ("sqnr_obj", "dB"),
     ("n_bits", "1"), ("f_muestreo", "Hz"), ("ciclos_muestreo", "1")),
    ("n_bits", "vref", "lsb_real", "sqnr_real_db", "f_clk_sar", "t_conversion"),
    "N = ⌈log2(V_ref / ΔV)⌉; N = ⌈(SQNR − 1,76)/6,02⌉; f_clk,SAR = (N + k_s)·f_s",
    "cuantizador uniforme ideal; arquitectura SAR de 1 bit por ciclo de reloj tras k_s ciclos de muestreo",
    "verificación directa de cumplimiento en N e incumplimiento en N − 1 (minimalidad exacta)", "CA"))


def _ceil_log2_ratio(num: Decimal, den: Decimal) -> int:
    """Menor entero N ≥ 1 tal que den * 2^N >= num (exacto, sin error de redondeo)."""
    n = 1
    pot = Decimal(2)
    while den * pot < num:
        n += 1
        pot *= 2
        if n > 64:
            raise EntradaInvalida("la resolución pedida supera 64 bits")
    return n


def calc_diseno_adc_dac(
    resolucion_obj: str | None = None,
    vref: str | None = None,
    sqnr_obj: str | None = None,
    n_bits: str | None = None,
    f_muestreo: str | None = None,
    ciclos_muestreo: str = "2",
):
    """Diseño inverso de ADC/DAC (bits mínimos, V_ref, LSB real y reloj SAR)."""
    calc = CALC["CI-CALC-diseno-adc-dac"]
    res_obj = _q(resolucion_obj, "V", "resolucion_obj") if resolucion_obj is not None else None
    vref_val = _q(vref, "V", "vref") if vref is not None else None
    sqnr_val = _num(sqnr_obj, "sqnr_obj") if sqnr_obj is not None else None
    fs_val = _q(f_muestreo, "Hz", "f_muestreo") if f_muestreo is not None else None
    ks = _entero(ciclos_muestreo, "ciclos_muestreo", 0)

    if res_obj is not None and res_obj <= 0:
        raise EntradaInvalida("resolucion_obj debe ser > 0")
    if vref_val is not None and vref_val <= 0:
        raise EntradaInvalida("vref debe ser > 0")
    if sqnr_val is not None and sqnr_val <= 0:
        raise EntradaInvalida("sqnr_obj debe ser > 0")
    if fs_val is not None and fs_val <= 0:
        raise EntradaInvalida("f_muestreo debe ser > 0")
    if ks < 0:
        raise EntradaInvalida("ciclos_muestreo debe ser ≥ 0")

    tr = Traza()
    n_req_res = n_req_sqnr = None

    with con_precision():
        if n_bits is not None:
            N_in = _num(n_bits, "n_bits")
            if N_in != int(N_in) or N_in < 1 or N_in > 64:
                raise EntradaInvalida("n_bits debe ser entero en [1, 64]")
            N = int(N_in)
            if vref_val is None and res_obj is not None:
                vref_val = res_obj * (Decimal(2) ** N)
                tr.anade(
                    "vref_desde_n", "V_ref = ΔV · 2^N",
                    despues=f"V_ref = {vref_val} V",
                    motivo="con N bits y paso LSB dado queda fijado el fondo de escala",
                )
        else:
            candidatos = []
            if res_obj is not None and vref_val is not None:
                n_req_res = _ceil_log2_ratio(vref_val, res_obj)
                candidatos.append(n_req_res)
                tr.anade(
                    "bits_resolucion", "N ≥ log2(V_ref / ΔV_obj)",
                    despues=f"N_res = {n_req_res} bits",
                    motivo="se toma el menor entero que garantiza LSB ≤ resolución pedida",
                )
            if sqnr_val is not None:
                n_cont = (sqnr_val - Decimal("1.76")) / Decimal("6.02")
                if n_cont > 64:
                    raise EntradaInvalida("sqnr_obj pide más de 64 bits")
                n_req_sqnr = max(1, math.ceil(float(n_cont)))
                # Ajuste exacto en Decimal por si float redondeó en frontera
                while Decimal("6.02") * n_req_sqnr + Decimal("1.76") < sqnr_val:
                    n_req_sqnr += 1
                while n_req_sqnr > 1 and Decimal("6.02") * (n_req_sqnr - 1) + Decimal("1.76") >= sqnr_val:
                    n_req_sqnr -= 1
                candidatos.append(n_req_sqnr)
                tr.anade(
                    "bits_sqnr", "N ≥ (SQNR_obj − 1,76) / 6,02",
                    despues=f"N_sqnr = {n_req_sqnr} bits",
                    motivo="cada bit adicional aporta 6,02 dB de relación señal a ruido de cuantización",
                )
            if not candidatos:
                raise EntradaInvalida(
                    "indica (resolucion_obj y vref), sqnr_obj o n_bits para dimensionar el convertidor"
                )
            N = max(candidatos)

        lsb_real = (vref_val / (Decimal(2) ** N)) if vref_val is not None else None
        sqnr_real = Decimal("6.02") * N + Decimal("1.76")

        f_clk_sar = t_conv = None
        if fs_val is not None:
            ciclos_tot = Decimal(N + ks)
            f_clk_sar = ciclos_tot * fs_val
            t_conv = Decimal(1) / fs_val
            tr.anade(
                "reloj_sar", "f_clk,SAR = (N + k_s)·f_s; T_conv = 1/f_s",
                despues=f"f_clk,SAR = {f_clk_sar} Hz ({N}+{ks} ciclos/muestra), T_conv = {t_conv} s",
                motivo="un ADC de aproximaciones sucesivas necesita 1 ciclo por bit más los ciclos de muestreo",
            )

    # Segundo camino independiente: cumplimiento en N y minimalidad en N - 1
    with con_precision():
        ok_res = True
        if res_obj is not None and vref_val is not None:
            lsb_n = vref_val / (Decimal(2) ** N)
            ok_res = lsb_n <= res_obj
            if n_bits is None and n_req_res is not None and N == n_req_res and N > 1:
                ok_res = ok_res and (vref_val / (Decimal(2) ** (N - 1)) > res_obj)

        ok_sqnr = True
        if sqnr_val is not None:
            ok_sqnr = sqnr_real >= sqnr_val
            if n_bits is None and n_req_sqnr is not None and N == n_req_sqnr and N > 1:
                ok_sqnr = ok_sqnr and (Decimal("6.02") * (N - 1) + Decimal("1.76") < sqnr_val)

        ok_sar = True
        if fs_val is not None and f_clk_sar is not None:
            ok_sar = _cerca(f_clk_sar / Decimal(N + ks), fs_val, Decimal("1e-25"))

        ok = ok_res and ok_sqnr and ok_sar
        detalle = f"resolución ok={ok_res}, SQNR ok={ok_sqnr}, reloj SAR ok={ok_sar}"

    valor = {
        "n_bits": N,
        "vref": vref_val,
        "lsb_real": lsb_real,
        "sqnr_real_db": sqnr_real,
        "f_clk_sar": f_clk_sar,
        "t_conversion": t_conv,
        "ciclos_por_muestra": N + ks,
    }
    return _res(
        calc,
        "N = ⌈log2(V_ref/ΔV)⌉; f_clk,SAR = (N+k_s)·f_s",
        valor,
        f"N={N} bits, V_ref={vref_val} V, LSB={lsb_real} V, f_clk={f_clk_sar} Hz",
        tr,
        ok,
        detalle,
        unidades="bits",
        hipotesis=("cuantizador uniforme ideal", "SAR de 1 bit/ciclo"),
    )


__all__ = ["calc_diseno_adc_dac"]
