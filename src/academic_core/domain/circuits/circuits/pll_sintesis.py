# SPDX-License-Identifier: MIT
"""PLL de síntesis con divisores/mezclador, filtro PI, captura y error de fase (CI-9 / C-10).

* ``calc_pll_sintesis``: analiza y sintetiza un PLL de segundo orden con:
  - divisores de referencia ``R`` y de realimentación ``N`` + desplazamiento de mezclador ``f_mix``
    (``f_out = (N / R)·f_ref + f_mix``);
  - filtro de lazo PI activo ``F(s) = (1 + s·τ_2)/(s·τ_1)`` (tipo 2) o pasivo de atraso-adelanto
    ``F(s) = (1 + s·τ_2)/(1 + s·(τ_1 + τ_2))`` (tipo 1);
  - síntesis inversa de ``R_1, R_2`` a partir de ``(ω_n, ζ, C_1)``;
  - error de fase estacionario ante escalón de fase, escalón de frecuencia y rampa de frecuencia;
  - rangos y tiempos de enganche/captura (``Δω_L ≈ 2ζω_n``, ``T_cap ≈ Δω²/(2ζω_n³)``).

Segundo camino independiente: reconstrucción de ``ω_n, ζ`` desde ``(R_1, R_2, C_1)`` y evaluación
directa del módulo ``|H(jω_{-3dB})| = 1/√2`` en aritmética ``Decimal`` de alta precisión.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.math.trig import decimal_pi, decimal_sqrt

registra(Calculadora(
    "CI-CALC-pll-sintesis", "analogico",
    "PLL sintetizador con divisores, filtro PI, error de fase y tiempo de captura",
    (("Kd", "V/rad"), ("Ko", "rad/s/V"), ("N", "1"), ("R_div", "1"),
     ("f_ref", "Hz"), ("filtro", "pi|atraso_adelanto")),
    ("f_out", "espaciado_canal", "wn", "fn", "zeta", "bw_3db",
     "r1", "r2", "tau1", "tau2", "error_fase_escalon_f", "error_fase_rampa_f",
     "rango_enganche", "t_captura"),
    "f_out = (N/R)·f_ref + f_mix; PI: ω_n = √(K_dK_o/(Nτ_1)), ζ = τ_2·ω_n/2; "
    "ω_{-3dB} = ω_n·√(c + √(c² + 1)), c = 1 + (ω_nτ_2)² − 2ζ² (en el PI, 1 + 2ζ²)",
    "modelo lineal de pequeña señal para el lazo; aproximación de Gardner/Best para "
    "rango de enganche (2ζω_n) y tiempo de captura (Δω²/(2ζω_n³))",
    "reconstrucción de (ω_n, ζ) desde (R_1, R_2, C_1) y verificación directa |H(jω_{-3dB})| = 1/√2",
    "CA"))


def _mod2_lazo(w: Decimal, kv: Decimal, t1: Decimal, t2: Decimal, flt: str) -> Decimal:
    """|H(jω)|² = |G|²/|1 + G|² desde el lazo abierto, sin pasar por ω_n ni ζ.

    PI: G = K_v(1 + τ_2 s)/(τ_1 s²). Atraso-adelanto: G = K_v(1 + τ_2 s)/(s(1 + (τ_1 + τ_2)s)).
    """
    nr, ni = kv, kv * t2 * w                      # K_v(1 + jωτ_2)
    dr, di = (-t1 * w * w, Decimal(0)) if flt == "pi" else (-(t1 + t2) * w * w, w)
    return (nr * nr + ni * ni) / ((dr + nr) ** 2 + (di + ni) ** 2)


def calc_pll_sintesis(
    kd: str,
    ko: str,
    n_div: str = "1",
    r_div: str = "1",
    f_ref: str | None = None,
    f_mix: str = "0 Hz",
    filtro: str = "pi",
    tau1: str | None = None,
    tau2: str | None = None,
    wn_obj: str | None = None,
    zeta_obj: str | None = None,
    c1: str | None = None,
    delta_f_step: str | None = None,
    delta_f_rampa: str | None = None,
):
    """Analiza o sintetiza un PLL con divisores, mezclador y filtro PI / atraso-adelanto."""
    calc = CALC["CI-CALC-pll-sintesis"]
    Kd = _num(str(kd).replace("V/rad", "").strip(), "Kd")
    Ko = _num(str(ko).replace("rad/s/V", "").strip(), "Ko")
    N = _num(n_div, "n_div")
    R = _num(r_div, "r_div")
    if min(Kd, Ko, N, R) <= 0:
        raise EntradaInvalida("Kd, Ko, n_div y r_div deben ser > 0")

    flt = str(filtro).strip().lower()
    if flt not in ("pi", "atraso_adelanto"):
        raise EntradaInvalida("filtro debe ser 'pi' o 'atraso_adelanto'")

    Fref = _q(f_ref, "Hz", "f_ref") if f_ref is not None else None
    Fmix = _q(f_mix, "Hz", "f_mix")
    if Fref is not None and Fref <= 0:
        raise EntradaInvalida("f_ref debe ser > 0")

    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        Kv = Kd * Ko / N  # ganancia de lazo referida a la fase de entrada

        # 1. Síntesis de frecuencia con divisores y mezclador
        f_out = (N / R) * Fref + Fmix if Fref is not None else None
        df_canal = Fref / R if Fref is not None else None
        if f_out is not None:
            tr.anade(
                "sintesis_frec", "f_out = (N/R)·f_ref + f_mix; Δf = f_ref/R",
                despues=f"f_out = {f_out} Hz, espaciado = {df_canal} Hz",
                motivo="el divisor N multiplica la frecuencia de comparación f_ref/R y el mezclador la traslada",
            )

        # 2. Parámetros dinámicos (análisis desde tau1/tau2 o síntesis inversa desde wn_obj/zeta_obj)
        r1_val = r2_val = None
        if wn_obj is not None and zeta_obj is not None:
            wn = _num(wn_obj, "wn_obj")
            zeta = _num(zeta_obj, "zeta_obj")
            if wn <= 0 or zeta <= 0:
                raise EntradaInvalida("wn_obj y zeta_obj deben ser > 0")
            t1 = Kv / (wn * wn)
            if flt == "pi":
                t2 = Decimal(2) * zeta / wn
            else:
                # atraso_adelanto: 2*zeta*wn = (1 + Kv*t2) / (t1 + t2) -> t1_tot = t1 + t2
                # En forma canónica ω_n = sqrt(Kv/(t1+t2)), 2ζω_n = (1 + Kv*t2)/(t1+t2)
                t_tot = Kv / (wn * wn)
                t2 = (Decimal(2) * zeta * wn * t_tot - Decimal(1)) / Kv
                if t2 <= 0 or t2 >= t_tot:
                    raise EntradaInvalida(
                        "especificación (wn_obj, zeta_obj) no realizable con filtro pasivo atraso-adelanto"
                    )
                t1 = t_tot - t2
            if c1 is not None:
                C1 = _q(c1, "F", "c1")
                if C1 <= 0:
                    raise EntradaInvalida("c1 debe ser > 0")
                r1_val = t1 / C1
                r2_val = t2 / C1
            tr.anade(
                "sintesis_filtro", "τ_1 = K_v/ω_n²; τ_2 = 2ζ/ω_n (PI)",
                despues=f"τ_1 = {t1} s, τ_2 = {t2} s"
                + (f", R_1 = {r1_val} Ω, R_2 = {r2_val} Ω" if r1_val is not None else ""),
                motivo="los valores de τ_1 y τ_2 fijan la frecuencia natural y el amortiguamiento del lazo",
            )
        elif tau1 is not None and tau2 is not None:
            t1 = _q(tau1, "s", "tau1")
            t2 = _q(tau2, "s", "tau2")
            if t1 <= 0 or t2 <= 0:
                raise EntradaInvalida("tau1 y tau2 deben ser > 0")
            if flt == "pi":
                wn = decimal_sqrt(Kv / t1)
                zeta = t2 * wn / Decimal(2)
            else:
                t_tot = t1 + t2
                wn = decimal_sqrt(Kv / t_tot)
                zeta = (Decimal(1) + Kv * t2) / (Decimal(2) * decimal_sqrt(Kv * t_tot))
            tr.anade(
                "analisis_filtro", "ω_n = √(K_v/τ_1); ζ = τ_2·ω_n/2 (PI)",
                despues=f"ω_n = {wn} rad/s, ζ = {zeta}",
                motivo="el cero del filtro PI añade amortiguamiento independiente de la ganancia de lazo",
            )
        else:
            raise EntradaInvalida("indica (tau1, tau2) para análisis o (wn_obj, zeta_obj) para síntesis")

        fn = wn / (Decimal(2) * pi)
        # Ancho de banda -3 dB exacto de H(s) = (ω_n²τ_2 s + ω_n²)/(s² + 2ζω_n s + ω_n²). En el PI, ω_n²τ_2 = 2ζω_n;
        # en el atraso-adelanto, no (2ζω_n − ω_n²/K_v).
        c_bw = (Decimal(2) + (wn * t2) ** 2 * Decimal(2) - (Decimal(2) * zeta) ** 2) / Decimal(2)
        w_3db = wn * decimal_sqrt(c_bw + decimal_sqrt(c_bw * c_bw + Decimal(1)))
        f_3db = w_3db / (Decimal(2) * pi)

        # Errores de fase estacionarios
        dw_step = (Decimal(2) * pi * _q(delta_f_step, "Hz", "delta_f_step")) if delta_f_step is not None else None
        dw_ramp = (Decimal(2) * pi * _num(delta_f_rampa, "delta_f_rampa")) if delta_f_rampa is not None else None

        if flt == "pi":
            err_step_f = Decimal(0) if dw_step is not None else Decimal(0)
            err_ramp_f = (dw_ramp / (wn * wn)) if dw_ramp is not None else None
        else:
            err_step_f = (dw_step / Kv) if dw_step is not None else None
            err_ramp_f = None  # tipo 1 diverge ante rampa de frecuencia

        # Rango de enganche aproximado (lock-in) y tiempo de captura
        rango_enganche = Decimal(2) * zeta * wn
        t_captura = None
        if dw_step is not None:
            t_captura = (dw_step * dw_step) / (Decimal(2) * zeta * (wn ** 3))
            tr.anade(
                "captura", "Δω_L ≈ 2ζω_n; T_cap ≈ Δω² / (2ζω_n³)",
                despues=f"Δω_L = {rango_enganche} rad/s, T_cap = {t_captura} s",
                motivo="estimación de enganche y tiempo de captura de segundo orden para el salto Δf",
            )

    # Segundo camino independiente: |H(jω_{-3dB})|² == 1/2 y reconstrucción de ω_n, ζ
    with con_precision():
        mod2_3db = _mod2_lazo(w_3db, Kv, t1, t2, flt)
        ok_bw = _cerca(mod2_3db, Decimal("0.5"), Decimal("1e-20"))
        if flt == "pi":
            wn_check = decimal_sqrt(Kv / t1)
            zeta_check = t2 * wn_check / Decimal(2)
        else:
            wn_check = decimal_sqrt(Kv / (t1 + t2))
            zeta_check = (Decimal(1) + Kv * t2) / (Decimal(2) * decimal_sqrt(Kv * (t1 + t2)))
        ok_dyn = _cerca(wn_check, wn, Decimal("1e-20")) and _cerca(zeta_check, zeta, Decimal("1e-20"))
        ok = ok_bw and ok_dyn
        detalle = f"|H(jω_-3dB)|²={mod2_3db} (esperado 0.5) ok={ok_bw}; reconstrucción (ω_n,ζ) ok={ok_dyn}"

    valor = {
        "filtro": flt,
        "Kv": Kv,
        "f_out": f_out,
        "espaciado_canal": df_canal,
        "wn": wn,
        "fn": fn,
        "zeta": zeta,
        "bw_3db_rad": w_3db,
        "bw_3db": f_3db,
        "tau1": t1,
        "tau2": t2,
        "r1": r1_val,
        "r2": r2_val,
        "error_fase_escalon_f": err_step_f,
        "error_fase_rampa_f": err_ramp_f,
        "rango_enganche": rango_enganche,
        "t_captura": t_captura,
    }
    return _res(
        calc,
        "f_out = (N/R)f_ref + f_mix; ω_n = √(K_v/τ_1); ζ = τ_2ω_n/2",
        valor,
        f"ω_n={wn} rad/s, ζ={zeta}, f_-3dB={f_3db} Hz",
        tr,
        ok,
        detalle,
        unidades="Hz",
        hipotesis=("lazo lineal de pequeña señal", f"filtro {flt}"),
    )


__all__ = ["calc_pll_sintesis"]
