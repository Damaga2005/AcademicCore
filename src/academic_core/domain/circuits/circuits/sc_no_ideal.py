# SPDX-License-Identifier: MIT
"""No idealidades de circuitos de condensadores conmutados (CI-9 / C-08).

* ``calc_sc_no_ideal``: calcula los efectos no ideales declarados como límite en el
  modelo ideal de condensadores conmutados:
  - resistencia de encendido del interruptor ``R_on`` y error de establecimiento en medio
    periodo ``ε = exp(−1 / (2·f_clk·R_on·C))``;
  - resistencia equivalente efectiva con establecimiento incompleto
    ``R_eq,real = 1 / (f_clk·C·(1 − ε))``;
  - ruido térmico ``kT/C`` por fase (``√(k_B·T/C)``) y total de dos fases (``√(2·k_B·T/C)``);
  - capacidad mínima ``C_min`` para un suelo de ruido ``v_n,max`` objetivo y resistencia
    máxima ``R_on,max`` para un error de establecimiento ``ε_max``.

Segundo camino independiente: verificación inversa ``v_n(C_min) == v_n,max``,
``ε(R_on,max) == ε_max`` y consistencia ``R_eq,real ≥ R_eq,ideal``.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.calc_dispositivos import K_B, _num, _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.circuits.semiconductores import _temperatura
from academic_core.domain.circuits.math.trig import decimal_sqrt

registra(Calculadora(
    "CI-CALC-sc-no-ideal", "analogico",
    "Condensadores conmutados no ideales: R_on, establecimiento y ruido kT/C",
    (("C", "F"), ("f_clk", "Hz"), ("R_on", "ohm"), ("T", "K")),
    ("r_eq_ideal", "r_eq_real", "tau_on", "error_establecimiento",
     "vn_rms_1fase", "vn_rms_2fases", "c_min_ruido", "r_on_max"),
    "R_eq = 1/(f_clk·C); ε = exp(−1/(2·f_clk·R_on·C)); v_n,rms(2 fases) = √(2·k_B·T/C)",
    "reloj no solapado al 50 % de ciclo de trabajo; interruptor resistivo constante R_on; "
    "ruido térmico integrado hasta ∞ sobre ancho de banda RC",
    "inversión exacta de ε(R_on,max) y v_n(C_min) y comprobación R_eq,real ≥ R_eq,ideal", "CA"))


def calc_sc_no_ideal(
    c: str,
    f_clk: str,
    r_on: str,
    t: str = "300 K",
    vn_max: str | None = None,
    error_max: str | None = None,
):
    """Evalúa establecimiento por ``R_on`` y ruido ``kT/C`` de un condensador conmutado."""
    calc = CALC["CI-CALC-sc-no-ideal"]
    C = _q(c, "F", "C")
    Fclk = _q(f_clk, "Hz", "f_clk")
    Ron = _q(r_on, "ohm", "R_on")
    T = _temperatura(t, "T")
    if min(C, Fclk, Ron) <= 0:
        raise EntradaInvalida("C, f_clk y R_on deben ser > 0")

    vn_obj = _q(vn_max, "V", "vn_max") if vn_max is not None else None
    err_obj = _num(error_max, "error_max") if error_max is not None else None
    if vn_obj is not None and vn_obj <= 0:
        raise EntradaInvalida("vn_max debe ser > 0")
    if err_obj is not None and (err_obj <= 0 or err_obj >= 1):
        raise EntradaInvalida("error_max debe estar en (0, 1)")

    tr = Traza()
    with con_precision():
        r_eq_ideal = Decimal(1) / (Fclk * C)
        tau_on = Ron * C
        t_fase = Decimal(1) / (Decimal(2) * Fclk)
        ratio = t_fase / tau_on
        eps = (-ratio).exp()
        r_eq_real = r_eq_ideal / (Decimal(1) - eps) if eps < Decimal(1) else Decimal("Infinity")

        vn_1 = decimal_sqrt(K_B * T / C)
        vn_2 = decimal_sqrt(Decimal(2) * K_B * T / C)

        c_min = (Decimal(2) * K_B * T / (vn_obj * vn_obj)) if vn_obj is not None else None
        r_on_max = (t_fase / (C * (-err_obj.ln()))) if err_obj is not None else None

        tr.anade(
            "establecimiento", "τ_on = R_on·C; ε = exp(−T_s/(2·τ_on))",
            despues=f"τ_on = {tau_on} s, T_s/2 = {t_fase} s, ε = {eps}, R_eq,real = {r_eq_real} Ω",
            motivo="el interruptor con resistencia R_on impide la carga completa si T_s/(2τ_on) no es grande",
        )
        tr.anade(
            "ruido_ktc", "v_n,rms(1 fase) = √(k_B·T/C); v_n,rms(2 fases) = √(2·k_B·T/C)",
            despues=f"v_n(1f) = {vn_1} V, v_n(2f) = {vn_2} V",
            motivo="el ruido térmico muestreado del interruptor depende solo de k_B·T/C y no de R_on",
        )

    # Segundo camino independiente
    with con_precision():
        ok_req = r_eq_real >= r_eq_ideal
        ok_vn = _cerca(vn_2 / vn_1, decimal_sqrt(Decimal(2)), Decimal("1e-25"))
        ok_cmin = True
        if c_min is not None and vn_obj is not None:
            ok_cmin = _cerca(decimal_sqrt(Decimal(2) * K_B * T / c_min), vn_obj, Decimal("1e-20"))
        ok_rmax = True
        if r_on_max is not None and err_obj is not None:
            ok_rmax = _cerca((-t_fase / (r_on_max * C)).exp(), err_obj, Decimal("1e-20"))
        ok = ok_req and ok_vn and ok_cmin and ok_rmax
        detalle = f"R_eq,real≥ideal ok={ok_req}, relación √2 ok={ok_vn}, C_min ok={ok_cmin}, R_on,max ok={ok_rmax}"

    valor = {
        "r_eq_ideal": r_eq_ideal,
        "r_eq_real": r_eq_real,
        "tau_on": tau_on,
        "constantes_tiempo_por_fase": ratio,
        "error_establecimiento": eps,
        "vn_rms_1fase": vn_1,
        "vn_rms_2fases": vn_2,
        "c_min_ruido": c_min,
        "r_on_max": r_on_max,
    }
    return _res(
        calc,
        "ε = exp(−1/(2·f_clk·R_on·C)); v_n = √(2·k_B·T/C)",
        valor,
        f"R_eq={r_eq_real} Ω, ε={eps}, v_n(2f)={vn_2} V",
        tr,
        ok,
        detalle,
        unidades="V",
        hipotesis=("reloj 50 % no solapado", "R_on constante"),
    )


__all__ = ["calc_sc_no_ideal"]
