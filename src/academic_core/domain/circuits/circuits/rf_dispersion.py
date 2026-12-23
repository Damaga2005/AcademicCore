# SPDX-License-Identifier: MIT
"""Dispersión en frecuencia de microstrip y guía rectangular con pérdidas (CI-10 / C-11).

* ``calc_microstrip_dispersion``: dispersión en frecuencia mediante el modelo de Getsinger
  ``ε_eff(f) = ε_r − (ε_r − ε_eff0) / (1 + G·(f/f_p)²)``, ``Z_0(f)``, ``λ_g(f)`` y ``v_p(f)``.
* ``calc_guia_dispersion``: dispersión en guía rectangular ``TE_10`` (``v_p``, ``v_g``, ``β``,
  ``λ_g``) y atenuación por conductividad finita de las paredes ``α_c`` (en Np/m y dB/m).

Cada calculadora incluye un segundo camino independiente en aritmética ``Decimal``.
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

_C0 = Decimal("299792458")
_MU0 = Decimal("1.25663706212e-6")
_ETA0 = Decimal("376.730313668")

registra(Calculadora(
    "CI-CALC-microstrip-dispersion", "rf",
    "Microstrip con dispersión en frecuencia (Getsinger)",
    (("z0_dc", "ohm"), ("eps_r", "1"), ("eps_eff0", "1"), ("h", "m"), ("f", "Hz")),
    ("f_p", "G", "eps_eff_f", "z0_f", "lambda_g", "v_p"),
    "f_p = Z_0/(2μ_0 h); G = 0,6 + 0,009·Z_0; ε_eff(f) = ε_r − (ε_r − ε_eff0)/(1 + G·(f/f_p)²)",
    "modelo empírico de Getsinger para modo cuasi-TEM; ε_eff0 ∈ [1, ε_r]",
    "límites asintóticos ε_eff0 ≤ ε_eff(f) < ε_r e identidad v_p = c / √ε_eff(f) = λ_g·f", "RF"))


def calc_microstrip_dispersion(
    z0_dc: str,
    eps_r: str,
    eps_eff0: str,
    h: str,
    f: str,
):
    """Calcula la dispersión en frecuencia de una línea microstrip (modelo de Getsinger)."""
    calc = CALC["CI-CALC-microstrip-dispersion"]
    Z0 = _q(z0_dc, "ohm", "z0_dc")
    er = _num(eps_r, "eps_r")
    ee0 = _num(eps_eff0, "eps_eff0")
    H = _q(h, "m", "h")
    F = _q(f, "Hz", "f")
    if min(Z0, H, F) <= 0 or er < Decimal(1) or ee0 < Decimal(1) or ee0 > er:
        raise EntradaInvalida("z0_dc, h, f > 0 y 1 ≤ eps_eff0 ≤ eps_r son obligatorios")

    tr = Traza()
    with con_precision():
        fp = Z0 / (Decimal(2) * _MU0 * H)
        G = Decimal("0.6") + Decimal("0.009") * Z0
        ratio2 = (F / fp) ** 2
        ee_f = er - (er - ee0) / (Decimal(1) + G * ratio2)
        z0_f = Z0 * decimal_sqrt(ee0 / ee_f)
        vp = _C0 / decimal_sqrt(ee_f)
        lg = vp / F
        tr.anade(
            "getsinger", "ε_eff(f) = ε_r − (ε_r − ε_eff0)/(1 + G·(f/f_p)²)",
            despues=f"f_p = {fp} Hz, ε_eff(f) = {ee_f}, Z_0(f) = {z0_f} Ω",
            motivo="al subir la frecuencia el campo se concentra más en el sustrato y ε_eff tiende a ε_r",
        )

    # Segundo camino independiente: acotación física e identidad λ_g·f = v_p = c/√ε_eff(f)
    with con_precision():
        ok_acot = ee0 <= ee_f <= er
        ok_vel = _cerca(lg * F, vp, Decimal("1e-20"))
        ok_z0 = _cerca(z0_f * decimal_sqrt(ee_f), Z0 * decimal_sqrt(ee0), Decimal("1e-20"))
        ok = ok_acot and ok_vel and ok_z0
        detalle = f"ε_eff0≤ε_eff(f)≤ε_r ok={ok_acot}, λ_g·f=v_p ok={ok_vel}, Z_0√ε_eff invariante ok={ok_z0}"

    valor = {
        "f_p": fp,
        "G": G,
        "eps_eff_f": ee_f,
        "z0_f": z0_f,
        "v_p": vp,
        "lambda_g": lg,
    }
    return _res(
        calc,
        "ε_eff(f) = ε_r − (ε_r − ε_eff0)/(1 + G·(f/f_p)²)",
        valor,
        f"ε_eff({F} Hz)={ee_f}, Z_0={z0_f} Ω, λ_g={lg} m",
        tr,
        ok,
        detalle,
        unidades="ohm",
        hipotesis=("modelo de Getsinger", "modo cuasi-TEM"),
    )


registra(Calculadora(
    "CI-CALC-guia-dispersion", "rf",
    "Guía rectangular TE10: dispersión (v_p, v_g) y pérdidas de pared (α_c)",
    (("a", "m"), ("b", "m"), ("f", "Hz"), ("sigma", "S/m"), ("eps_r", "1")),
    ("f_c", "v_p", "v_g", "beta", "lambda_g", "rs", "alpha_c_np_m", "alpha_c_db_m"),
    "f_c = c/(2a√ε_r); v_p·v_g = c²/ε_r; α_c = R_s/(a³·b·β·k·η)·(2bπ² + a³k²)",
    "modo dominante TE_10 propagante (f > f_c); dieléctrico sin pérdidas; buen conductor en paredes",
    "identidad exacta v_p·v_g = c²/ε_r y conversión Np/m ↔ dB/m (20·log10(e))", "RF"))


def calc_guia_dispersion(
    a: str,
    b: str,
    f: str,
    sigma: str = "5.8e7",
    eps_r: str = "1",
):
    """Calcula dispersión (v_p, v_g, λ_g) y atenuación de conductor α_c en guía rectangular TE_10."""
    calc = CALC["CI-CALC-guia-dispersion"]
    A = _q(a, "m", "a")
    B = _q(b, "m", "b")
    F = _q(f, "Hz", "f")
    sig = _num(str(sigma).replace("S/m", "").strip(), "sigma")
    er = _num(eps_r, "eps_r")
    if min(A, B, F, sig) <= 0 or er < Decimal(1):
        raise EntradaInvalida("a, b, f, sigma > 0 y eps_r ≥ 1 son obligatorios")

    tr = Traza()
    with con_precision():
        pi = decimal_pi()
        v_med = _C0 / decimal_sqrt(er)
        fc = v_med / (Decimal(2) * A)
        if F <= fc:
            raise EntradaInvalida(f"f = {F} Hz ≤ f_c = {fc} Hz: el modo TE_10 está en corte (evanescente)")

        rad = decimal_sqrt(Decimal(1) - (fc / F) ** 2)
        vp = v_med / rad
        vg = v_med * rad
        k = Decimal(2) * pi * F / v_med
        beta = k * rad
        lg = (Decimal(2) * pi) / beta

        # Pérdidas de pared (Pozar §3.3, modo TE_10):
        # α_c = R_s / (a^3 * b * beta * k * eta) * (2*b*pi^2 + a^3*k^2)
        eta = _ETA0 / decimal_sqrt(er)
        rs = decimal_sqrt(pi * F * _MU0 / sig)
        alpha_np = (rs / (A**3 * B * beta * k * eta)) * (Decimal(2) * B * pi * pi + A**3 * k * k)
        np_a_db = Decimal(20) * Decimal(1).exp().log10()
        alpha_db = alpha_np * np_a_db

        tr.anade(
            "dispersion_te10", "f_c = v/(2a); v_p = v/√(1−(f_c/f)²); v_g = v·√(1−(f_c/f)²)",
            despues=f"f_c = {fc} Hz, v_p = {vp} m/s, v_g = {vg} m/s, λ_g = {lg} m",
            motivo="la guía es dispersiva: v_p supera c/√ε_r mientras v_g transporta la energía por debajo",
        )
        tr.anade(
            "atenuacion_pared", "R_s = √(πfμ_0/σ); α_c(TE_10) por perturbación de corrientes superficiales",
            despues=f"R_s = {rs} Ω, α_c = {alpha_np} Np/m ({alpha_db} dB/m)",
            motivo="la conductividad finita σ de las paredes disipa potencia por efecto pelicular",
        )

    # Segundo camino independiente: v_p * v_g == v_med^2 y k^2 == beta^2 + (pi/a)^2
    with con_precision():
        ok_vg = _cerca(vp * vg, v_med * v_med, Decimal("1e-20"))
        ok_disp = _cerca(beta * beta + (pi / A) ** 2, k * k, Decimal("1e-20"))
        ok_db = _cerca(alpha_db / np_a_db, alpha_np, Decimal("1e-20"))
        ok = ok_vg and ok_disp and ok_db
        detalle = f"v_p·v_g=c²/ε_r ok={ok_vg}, β²+(π/a)²=k² ok={ok_disp}, Np↔dB ok={ok_db}"

    valor = {
        "f_c": fc,
        "v_p": vp,
        "v_g": vg,
        "beta": beta,
        "lambda_g": lg,
        "rs": rs,
        "alpha_c_np_m": alpha_np,
        "alpha_c_db_m": alpha_db,
    }
    return _res(
        calc,
        "v_p·v_g = c²/ε_r; α_c(TE_10)",
        valor,
        f"f_c={fc} Hz, λ_g={lg} m, α_c={alpha_db} dB/m",
        tr,
        ok,
        detalle,
        unidades="dB/m",
        hipotesis=("modo TE_10 propagante", "buen conductor en paredes"),
    )


__all__ = ["calc_microstrip_dispersion", "calc_guia_dispersion"]
