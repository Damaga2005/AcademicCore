"""CI-RF-04: ondas V+, V-, I+, I- y balance de potencias de una línea con pérdidas.

Convenciones (declaradas, no supuestas):

- ``d`` es la distancia a la carga, hacia el generador: ``d = 0`` es la carga y
  ``d = l`` la entrada de la línea.
- Los fasores son de **pico**; la potencia activa es ``P = ½·Re(V·I*)``.
- ``V(d) = V⁺(0)·[e^{γd} + Γ_L·e^{−γd}]`` e ``I(d) = V⁺(0)/Z0·[e^{γd} − Γ_L·e^{−γd}]``;
  ``V⁺(0)`` sale del divisor del generador, ``V_in = V_g·Z_in/(Z_g + Z_in)``.
- Con ``Z0`` complejo (línea con pérdidas) la potencia **de cada onda por separado**
  no está definida de forma única; por eso el balance se hace con la potencia
  neta ``½·Re(V·I*)`` en cada extremo, y el porcentaje reflejado ``|Γ_L|²``
  solo se da si ``Z0`` es real.

Fuera de alcance, y por eso fallan cerrado (``status != "FINITE"``): ``Z_in``
infinito o singular y ``Z_g + Z_in = 0``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.response import decimal_exp
from academic_core.domain.engineering.math import DecimalComplex, decimal_cos, decimal_sin, make_context
from academic_core.domain.engineering.rf.lines import (
    LineLike,
    Load,
    gamma_length,
    input_impedance,
    reflection_coefficient,
)


@dataclass(frozen=True)
class WaveSet:
    """Tensiones y corrientes en una posición ``d`` (m desde la carga)."""

    d: Decimal
    v_inc: DecimalComplex
    v_ref: DecimalComplex
    i_inc: DecimalComplex
    i_ref: DecimalComplex

    @property
    def v_total(self) -> DecimalComplex:
        return self.v_inc + self.v_ref

    @property
    def i_total(self) -> DecimalComplex:
        return self.i_inc + self.i_ref

    def potencia_neta(self) -> Decimal:
        """``½·Re(V·I*)`` con V = V⁺+V⁻ e I = I⁺+I⁻."""
        ctx = make_context()
        return ctx.divide((self.v_total * self.i_total.conjugate()).re, Decimal(2))


@dataclass(frozen=True)
class LinePowerBalance:
    status: str  # "FINITE" | "SINGULAR" | "INFINITE"
    motivo: str = ""
    z_in: DecimalComplex | None = None
    gamma_load: DecimalComplex | None = None
    v_in: DecimalComplex | None = None
    i_in: DecimalComplex | None = None
    at_load: WaveSet | None = None
    at_input: WaveSet | None = None
    p_gen: Decimal | None = None
    p_zg: Decimal | None = None
    p_in: Decimal | None = None
    p_line: Decimal | None = None
    p_load: Decimal | None = None
    residuo_balance: Decimal | None = None
    pct_entregada: Decimal | None = None
    pct_disipada_linea: Decimal | None = None
    pct_reflejada_en_carga: Decimal | None = None

    def require_finite(self) -> "LinePowerBalance":
        if self.status != "FINITE":
            raise ControlError(ControlStatus.UNSUPPORTED, f"balance no finito ({self.status}): {self.motivo}")
        return self


def _cexp(a: Decimal, b: Decimal, ctx) -> DecimalComplex:
    """``e^{a+jb}`` con ``exp``/``cos``/``sin`` reales del núcleo certificado."""
    mod = decimal_exp(a, ctx)
    return DecimalComplex(ctx.multiply(mod, decimal_cos(b, ctx)),
                          ctx.multiply(mod, decimal_sin(b, ctx)))


def _ondas(v_plus0: DecimalComplex, gamma_l: DecimalComplex, z0: DecimalComplex,
           alpha: Decimal, beta: Decimal, d: Decimal, ctx) -> WaveSet:
    adelante = _cexp(ctx.multiply(alpha, d), ctx.multiply(beta, d), ctx)
    atras = _cexp(ctx.minus(ctx.multiply(alpha, d)), ctx.minus(ctx.multiply(beta, d)), ctx)
    v_inc = v_plus0 * adelante
    v_ref = v_plus0 * gamma_l * atras
    return WaveSet(d, v_inc, v_ref, v_inc / z0, -(v_ref / z0))


def line_power_balance(line: LineLike, load: Load, v_g: DecimalComplex,
                       z_g: DecimalComplex, ctx=None) -> LinePowerBalance:
    """Ondas en ``d = 0`` y ``d = l`` y balance ``P_gen = P_Zg + P_línea + P_carga``."""
    c = ctx or make_context()
    if not isinstance(v_g, DecimalComplex) or not isinstance(z_g, DecimalComplex):
        raise ControlError(ControlStatus.INVALID, "Vg y Zg deben ser DecimalComplex")
    if z_g.re < 0:
        raise ControlError(ControlStatus.INVALID, "Re(Zg) debe ser >= 0 (un generador activo no es una impedancia pasiva)")
    z0 = line.characteristic_impedance(c)
    gamma = line.propagation_constant(c)

    zin = input_impedance(line, load, c)
    if zin.status != "FINITE" or zin.value is None:
        return LinePowerBalance(zin.status, "Z_in no finita: el divisor del generador queda fuera de alcance")
    gl = reflection_coefficient(load, z0, c)
    if gl.status != "FINITE" or gl.value is None:
        return LinePowerBalance("SINGULAR", "Z_L + Z0 = 0")
    gamma_l = gl.value

    suma = z_g + zin.value
    if suma.is_zero_exact():
        return LinePowerBalance("SINGULAR", "Z_g + Z_in = 0")
    v_in = v_g * zin.value / suma

    g_len = gamma_length(line, c)
    e_mas = _cexp(g_len.re, g_len.im, c)
    e_menos = _cexp(c.minus(g_len.re), c.minus(g_len.im), c)
    den = e_mas + gamma_l * e_menos
    if den.is_zero_exact():
        return LinePowerBalance("SINGULAR", "e^{γl} + Γ_L·e^{−γl} = 0")
    v_plus0 = v_in / den

    largo = line.length
    en_carga = _ondas(v_plus0, gamma_l, z0, gamma.alpha, gamma.beta, Decimal(0), c)
    en_entrada = _ondas(v_plus0, gamma_l, z0, gamma.alpha, gamma.beta, largo, c)

    i_in = en_entrada.i_total
    p_in = en_entrada.potencia_neta()
    p_load = en_carga.potencia_neta()
    p_zg = c.divide(c.multiply(i_in.squared_modulus(), z_g.re), Decimal(2))
    p_gen = c.divide((v_g * i_in.conjugate()).re, Decimal(2))
    residuo = p_gen - p_in - p_zg
    p_line = p_in - p_load

    entregada = disipada = reflejada = None
    if p_in != 0:
        entregada = c.divide(c.multiply(p_load, Decimal(100)), p_in)
        disipada = c.divide(c.multiply(p_line, Decimal(100)), p_in)
    if z0.im == 0:
        reflejada = c.multiply(gamma_l.squared_modulus(), Decimal(100))

    return LinePowerBalance(
        "FINITE", "", zin.value, gamma_l, v_in, i_in, en_carga, en_entrada,
        p_gen, p_zg, p_in, p_line, p_load, residuo, entregada, disipada, reflejada)


__all__ = ["LinePowerBalance", "WaveSet", "line_power_balance"]
