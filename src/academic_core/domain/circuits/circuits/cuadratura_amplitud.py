# SPDX-License-Identifier: MIT
"""CI-AN-37: amplitud del oscilador de cuadratura con control explícito (limitador en un integrador).

Modelo (equivalente de comportamiento, ``τ = R·C``)::

    integrador 1 (no inversor, con amortiguamiento negativo de arranque):  τ·x₁' =  x₂ + (R/Rn)·x₁
    integrador 2 (Miller, limitador en paralelo con C):                     τ·x₂' = −x₁ − R·i_L(x₂)

``R/Rn`` representa el amortiguamiento negativo con que se hace arrancar el oscilador (por ejemplo,
el desajuste de resistencias del integrador no inversor); el limitador son dos diodos de Shockley
en antiparalelo con ``Rd`` en serie: ``v = i·Rd + n·V_T·asinh(i/(2·I_s))``.

Balance de primer armónico con ``x₂ = A·sin ωt``: el limitador equivale a la conductancia
``G(A) = (4/(π·A))·∫₀^{π/2} i_L(A sin θ)·sin θ dθ`` y la ecuación característica
``(sτ − R/Rn)(sτ + R·G) + 1 = 0`` exige, para una oscilación sostenida, **dos** condiciones
(parte imaginaria y real), que ya determinan las dos incógnitas::

    G(A) = 1/Rn          (amplitud)          ω·τ = √(1 − (R/Rn)²)          (frecuencia)

Arranca si ``G(0) = 1/(Rd + n·V_T/(2·I_s)) < 1/Rn`` y limita si ``1/Rd > 1/Rn`` (``Rd < Rn``); hace
falta ``R < Rn``. ``G`` crece con ``A``, así que la raíz es única y estable. Las dos salidas tienen
la misma amplitud (``|jωτ + R/Rn| = 1``) y un desfase de ``atan2(ωτ, R/Rn)`` (algo menos de 90°).

No modela el op-amp real (GBW, slew, saturación), el desajuste exacto de componentes que fija Rn
ni el corrimiento de frecuencia por armónicos.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.math.trig import decimal_atan2, decimal_pi, decimal_sqrt

from .contrato import EntradaInvalida, con_precision
from .wien_amplitud import _balance, _num

__all__ = ["amplitud_cuadratura_limitador", "corriente_limitador"]

_UNO, _CERO = Decimal(1), Decimal(0)


def _asinh(x: Decimal) -> Decimal:
    a = abs(x)
    r = (a + (a * a + 1).sqrt()).ln()
    return r if x >= 0 else -r


def _i_lim(v: Decimal, rd: Decimal, is_: Decimal, nvt: Decimal) -> Decimal:
    """Corriente del limitador (diodos en antiparalelo + Rd) con tensión ``v``."""
    if v == 0:
        return _CERO
    if rd == 0:
        return is_ * ((v / nvt).exp() - (-v / nvt).exp())       # 2·Is·sinh(v/nVt)
    s, a = (1 if v > 0 else -1), abs(v)
    h = lambda i: i * rd + nvt * _asinh(i / (2 * is_)) - a
    lo, hi = _CERO, a / rd                                       # h(0) < 0 ≤ h(a/Rd)
    i = min(hi, 2 * is_ * ((a / nvt).exp() - 1))
    for _ in range(300):                                         # Newton con salvaguarda
        f = h(i)
        if f > 0:
            hi = i
        else:
            lo = i
        d = rd + nvt / decimal_sqrt(i * i + 4 * is_ * is_)
        nuevo = i - f / d
        if not (lo < nuevo < hi):
            nuevo = (lo + hi) / 2
        if abs(nuevo - i) <= Decimal("1e-40") * max(abs(i), is_):
            i = nuevo
            break
        i = nuevo
    return s * i


def corriente_limitador(v, rd="0", is_="1e-14", n="1", vt="0.025852") -> Decimal:
    """``i_L(v)`` del limitador (dos diodos en antiparalelo con ``Rd`` en serie)."""
    v, rd, is_, nvt = _num(v, "v"), _num(rd, "Rd"), _num(is_, "Is"), _num(n, "n") * _num(vt, "VT")
    if rd < 0 or is_ <= 0 or nvt <= 0:
        raise EntradaInvalida("Rd ≥ 0; Is, n y VT positivos")
    with con_precision():
        return _i_lim(v, rd, is_, nvt)


def amplitud_cuadratura_limitador(r, c, rn, *, rd="0", is_="1e-14", n="1", vt="0.025852",
                                  paneles: int = 48) -> dict:
    """Amplitud y frecuencia del oscilador de cuadratura con limitador por balance armónico."""
    R, C, RN, RD = _num(r, "R"), _num(c, "C"), _num(rn, "Rn"), _num(rd, "Rd")
    IS, N, VT = _num(is_, "Is"), _num(n, "n"), _num(vt, "VT")
    if min(R, C, RN, IS, N, VT) <= 0 or RD < 0:
        raise EntradaInvalida("R, C, Rn, Is, n y VT positivos; Rd ≥ 0")
    if paneles < 4:
        raise EntradaInvalida("al menos 4 paneles")
    if R >= RN:
        raise EntradaInvalida(f"R/Rn = {R / RN} ≥ 1: no hay oscilación (ω·τ = √(1 − (R/Rn)²))")
    with con_precision():
        nvt = N * VT
        g0 = _UNO / (RD + nvt / (2 * IS))
        if g0 >= 1 / RN:
            raise EntradaInvalida(f"no arranca: G(0) = {g0} S ≥ 1/Rn = {1 / RN} S")
        if RD > 0 and RD >= RN:
            raise EntradaInvalida(f"no limita: Rd = {RD} ≥ Rn = {RN} (G(∞) = 1/Rd ≤ 1/Rn)")
        # N(A) = G(A)·Rn crece con A; _balance busca una raíz de una función decreciente,
        # así que se le pasa −i_L·Rn y el objetivo −1.
        gneg = lambda v: -_i_lim(v, RD, IS, nvt) * RN
        A, b1, armonicos, thd, _pico, n_doble, dN = _balance(gneg, Decimal(-1), nvt, paneles)
        a1 = R / RN
        wt = decimal_sqrt(1 - a1 * a1)
        tau = R * C
        f0 = wt / (2 * decimal_pi() * tau)
        desfase = decimal_atan2(wt, a1) * 180 / decimal_pi()
        ok_conv = abs(n_doble + 1) <= Decimal("1e-12")
        # segundo camino: la ecuación característica evaluada en s = jω con a2 = R·G(A)
        a2 = -b1 / A / RN * R                                     # b1 = −G·Rn·A  ⇒  R·G = −b1·R/(A·Rn)
        re = -(wt * wt) - a1 * a2 + 1
        im = wt * (a2 - a1)
        ok_car = abs(re) <= Decimal("1e-12") and abs(im) <= Decimal("1e-12")
    return {
        "f0": f0, "A": A, "A_x1": A, "desfase_grados": desfase, "omega_tau": wt,
        "G_A": -b1 / A / RN, "THD_corriente_limitador": thd,
        "armonicos_corriente": tuple(zip((3, 5, 7, 9), (-x / RN for x in armonicos))),
        "dG_dA": -dN / RN,
        "verificacion": (
            ("arranca y limita", True, f"G(0) = {g0} < 1/Rn = {1 / RN}" + (f" < 1/Rd = {1 / RD}" if RD else "")),
            ("G(A)·Rn = 1 con el doble de paneles (cuadratura convergida)", ok_conv, f"−N = {-n_doble}"),
            ("la ecuación característica se anula en s = jω₀", ok_car, f"re = {re}, im = {im}"),
            ("la amplitud es estable (dG/dA > 0)", dN < 0, f"dG/dA = {-dN / RN} S/V"),
        ),
        "convencion": ("balance de primer armónico con x₂ sinusoidal; integradores con op-amp ideal; "
                       "amortiguamiento negativo equivalente R/Rn; limitador de diodos de Shockley "
                       "iguales con Rd en serie en paralelo con el condensador del integrador 2; "
                       "f0 del primer armónico, sin el corrimiento por armónicos"),
    }
