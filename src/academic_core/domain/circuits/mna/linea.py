# SPDX-License-Identifier: MIT
"""Línea de transmisión `Z` (CI-6 §8.13): parámetros y matriz ABCD exacta.

Una línea `Z` tiene el puerto 1 en los pines ``1``/``2`` y el puerto 2 en
``3``/``4``, sin `value`, y en `parameters`:

* ``Z0`` (Ω, > 0): impedancia característica **sin pérdidas**, √(L/C);
* ``TD`` (s, > 0): retardo, √(LC) por la longitud; **o** bien la longitud
  eléctrica ``NL`` (en longitudes de onda, adimensional, > 0) a la
  frecuencia ``F`` (Hz, > 0): ``TD = NL / F``, como el elemento T de SPICE
  (2026-12-02; antes se rehusaba). ``F`` sin ``NL`` toma ``NL = 0,25``, el
  valor por defecto de SPICE;
* ``R`` (Ω, ≥ 0) y ``G`` (S, ≥ 0), opcionales: resistencia serie y
  conductancia paralelo **totales** de la línea (pérdidas, 2026-12-02). Con
  ellas la línea es RLGC con L = Z0·TD y C = TD/Z0 totales.

Matriz ABCD (puerto 2 con la corriente saliendo por el pin 3):
``A = D = cosh(γℓ)``, ``B = Zc·sinh(γℓ)``, ``C = sinh(γℓ)/Zc`` con
``γℓ = √((R + jωL)(G + jωC))`` y ``Zc = √((R + jωL)/(G + jωC))`` (rama
principal: parte real ≥ 0). Sin pérdidas, ``γℓ = jωTD`` y ``Zc = Z0`` exactos.
En continua (ω = 0): sin pérdidas, A = D = 1 y B = C = 0 (el transformador
1:1); con R > 0 y G = 0, B = R; con G > 0, el cosh/sinh real de √(RG).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
from academic_core.domain.circuits.mna.errors import (
    DimensionalityError,
    InvalidCircuitError,
)
from academic_core.domain.circuits.units import (
    ADMITTANCE,
    DIMENSIONLESS,
    RESISTANCE,
    Quantity,
)

#: parámetros que admite una línea `Z`
PARAMETROS = frozenset({"Z0", "TD", "NL", "F", "R", "G"})

#: longitud eléctrica por defecto de SPICE cuando se da F sin NL
NL_POR_DEFECTO = Decimal("0.25")


@dataclass(frozen=True)
class ParametrosLinea:
    z0: Decimal       # Ω, sin pérdidas
    td: Decimal       # s
    r: Decimal        # Ω, total
    g: Decimal        # S, total

    @property
    def con_perdidas(self) -> bool:
        return self.r > 0 or self.g > 0

    @property
    def sin_distorsion(self) -> bool:
        """R/L = G/C (Heaviside): Zc = Z0 real y constante y e^(−γℓ) =
        e^(−αℓ)·e^(−s·TD), con αℓ = √(R·G) totales. Branin es exacto con la
        onda atenuada. Sin pérdidas también lo es (αℓ = 0)."""
        a, b = self.r, self.g * self.z0 * self.z0
        return a == b or abs(a - b) <= Decimal("1e-12") * max(abs(a), abs(b))

    @property
    def atenuacion(self) -> Decimal:
        """e^(−αℓ) de una línea sin distorsión (1 sin pérdidas)."""
        from decimal import Context
        ctx = Context(prec=50)
        return ctx.exp(-ctx.sqrt(self.r * self.g)) if self.r > 0 else Decimal(1)

    @property
    def l_total(self) -> Decimal:
        return self.z0 * self.td

    @property
    def c_total(self) -> Decimal:
        return self.td / self.z0


def _magnitud(c, k: str, dim, *, positiva: bool) -> Decimal | None:
    q = (c.parameters or {}).get(k)
    if q is None:
        return None
    if not isinstance(q, Quantity):
        raise InvalidCircuitError(f"{c.ref}: line parameter {k} must be a quantity")
    if q.dimension != dim:
        raise DimensionalityError(f"{c.ref}: {k} = {q.format()} has the wrong dimension")
    v = q.to_base()
    if not v.is_finite() or (v <= 0 if positiva else v < 0):
        raise InvalidCircuitError(
            f"{c.ref}: {k} must be finite and {'> 0' if positiva else '>= 0'}, "
            f"got {q.format()}")
    return v


def parametros(c) -> ParametrosLinea:
    """Valida una línea `Z` y da sus parámetros en unidades base."""
    from academic_core.domain.circuits.units import FREQUENCY, TIME
    if c.value is not None:
        raise InvalidCircuitError(f"{c.ref}: a transmission line takes no value "
                                  f"(Z0 and TD go in parameters)")
    extra = set(c.parameters or {}) - PARAMETROS
    if extra:
        raise InvalidCircuitError(f"{c.ref}: unknown line parameters {sorted(extra)}")
    z0 = _magnitud(c, "Z0", RESISTANCE, positiva=True)
    if z0 is None:
        raise InvalidCircuitError(f"{c.ref}: missing line parameter Z0")
    td = _magnitud(c, "TD", TIME, positiva=True)
    nl = _magnitud(c, "NL", DIMENSIONLESS, positiva=True)
    f = _magnitud(c, "F", FREQUENCY, positiva=True)
    if td is not None and (nl is not None or f is not None):
        raise InvalidCircuitError(f"{c.ref}: give TD or NL/F, not both")
    if td is None:
        if f is None:
            raise InvalidCircuitError(
                f"{c.ref}: missing line parameter TD (or the electrical length NL at F)")
        td = (nl if nl is not None else NL_POR_DEFECTO) / f
    r = _magnitud(c, "R", RESISTANCE, positiva=False) or Decimal(0)
    g = _magnitud(c, "G", ADMITTANCE, positiva=False) or Decimal(0)
    return ParametrosLinea(z0, td, r, g)


def _cmul(a: DecimalComplex, b: DecimalComplex, ctx) -> DecimalComplex:
    return DecimalComplex(ctx.subtract(ctx.multiply(a.re, b.re), ctx.multiply(a.im, b.im)),
                          ctx.add(ctx.multiply(a.re, b.im), ctx.multiply(a.im, b.re)))


def _cdiv(a: DecimalComplex, b: DecimalComplex, ctx) -> DecimalComplex:
    den = ctx.add(ctx.multiply(b.re, b.re), ctx.multiply(b.im, b.im))
    return DecimalComplex(
        ctx.divide(ctx.add(ctx.multiply(a.re, b.re), ctx.multiply(a.im, b.im)), den),
        ctx.divide(ctx.subtract(ctx.multiply(a.im, b.re), ctx.multiply(a.re, b.im)), den))


def _csqrt(z: DecimalComplex, ctx) -> DecimalComplex:
    """Raíz principal (parte real ≥ 0)."""
    m = ctx.sqrt(ctx.add(ctx.multiply(z.re, z.re), ctx.multiply(z.im, z.im)))
    re = ctx.sqrt(ctx.divide(ctx.add(m, z.re), Decimal(2)))
    im = ctx.sqrt(ctx.divide(ctx.subtract(m, z.re), Decimal(2)))
    if z.im < 0:
        im = -im
    return DecimalComplex(re, im)


def _sinh_cosh(z: DecimalComplex, ctx) -> tuple:
    from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin
    ea = ctx.exp(z.re)
    ei = ctx.divide(Decimal(1), ea)
    sh = ctx.divide(ctx.subtract(ea, ei), Decimal(2))
    ch = ctx.divide(ctx.add(ea, ei), Decimal(2))
    cb, sb = decimal_cos(z.im, ctx), decimal_sin(z.im, ctx)
    return (DecimalComplex(ctx.multiply(sh, cb), ctx.multiply(ch, sb)),
            DecimalComplex(ctx.multiply(ch, cb), ctx.multiply(sh, sb)))


def abcd_s(p: ParametrosLinea, s: DecimalComplex, ctx) -> tuple:
    """(A, B, C, D) en una frecuencia compleja `s` cualquiera (el ruido y el MNA
    en s la evalúan en s = jω; la forma vale en todo el plano):
    γℓ = √((R + sL)(G + sC)), Zc = √((R + sL)/(G + sC)), rama principal."""
    cero, uno = Decimal(0), Decimal(1)
    zs = DecimalComplex(ctx.add(p.r, ctx.multiply(s.re, p.l_total)),
                        ctx.multiply(s.im, p.l_total))
    yp = DecimalComplex(ctx.add(p.g, ctx.multiply(s.re, p.c_total)),
                        ctx.multiply(s.im, p.c_total))
    if yp.re == 0 and yp.im == 0:
        return (DecimalComplex(uno, cero), zs, DecimalComplex(cero, cero),
                DecimalComplex(uno, cero))
    if zs.re == 0 and zs.im == 0:
        return (DecimalComplex(uno, cero), DecimalComplex(cero, cero), yp,
                DecimalComplex(uno, cero))
    if not p.con_perdidas:
        gl = DecimalComplex(ctx.multiply(s.re, p.td), ctx.multiply(s.im, p.td))
        zc = DecimalComplex(p.z0, cero)
    else:
        gl = _csqrt(_cmul(zs, yp, ctx), ctx)
        zc = _csqrt(_cdiv(zs, yp, ctx), ctx)
    sh, ch = _sinh_cosh(gl, ctx)
    return ch, _cmul(zc, sh, ctx), _cdiv(sh, zc, ctx), ch


def abcd(p: ParametrosLinea, omega: Decimal, ctx) -> tuple:
    """(A, B, C, D) de la línea a la pulsación `omega` (rad/s), DecimalComplex."""
    cero, uno = Decimal(0), Decimal(1)
    if not p.con_perdidas:
        if omega == 0:
            return (DecimalComplex(uno, cero), DecimalComplex(cero, cero),
                    DecimalComplex(cero, cero), DecimalComplex(uno, cero))
        from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin
        th = ctx.multiply(omega, p.td)
        c, s = decimal_cos(th, ctx), decimal_sin(th, ctx)
        return (DecimalComplex(c, cero), DecimalComplex(cero, ctx.multiply(p.z0, s)),
                DecimalComplex(cero, ctx.divide(s, p.z0)), DecimalComplex(c, cero))
    zs = DecimalComplex(p.r, ctx.multiply(omega, p.l_total))     # R + jωL
    yp = DecimalComplex(p.g, ctx.multiply(omega, p.c_total))     # G + jωC
    if yp.re == 0 and yp.im == 0:
        # ω = 0 y G = 0: la línea es su resistencia serie
        return (DecimalComplex(uno, cero), DecimalComplex(p.r, cero),
                DecimalComplex(cero, cero), DecimalComplex(uno, cero))
    gl = _csqrt(_cmul(zs, yp, ctx), ctx)
    if zs.re == 0 and zs.im == 0:
        # ω = 0 y R = 0: conductancia paralelo sin caída serie
        return (DecimalComplex(uno, cero), DecimalComplex(cero, cero),
                DecimalComplex(p.g, cero), DecimalComplex(uno, cero))
    zc = _csqrt(_cdiv(zs, yp, ctx), ctx)
    sh, ch = _sinh_cosh(gl, ctx)
    return ch, _cmul(zc, sh, ctx), _cdiv(sh, zc, ctx), ch


__all__ = ["PARAMETROS", "NL_POR_DEFECTO", "ParametrosLinea", "parametros", "abcd", "abcd_s"]
