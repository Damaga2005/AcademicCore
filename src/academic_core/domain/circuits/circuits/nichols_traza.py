# SPDX-License-Identifier: MIT
"""CI-7 ola 21 (§8.9.1): el diagrama de Nichols del laboratorio, desde la traza.

El catálogo §8.9.1 pide **Nichols** de ``T(jω)`` con **rejilla M/N**. La
página de control ya tiene ``control.margins.nichols``, que parte de una
función de transferencia; el laboratorio tiene la **traza** (``BodeData``: dB
y fase desenvuelta), así que aquí se parte de ella (§8.9.2: toda gráfica sale
de la traza), como el Bode (``bode_marcas``) y el Nyquist (``nyquist``).

* La curva es ``(fase desenvuelta en grados, dB)`` muestra a muestra.
* La rejilla son los lugares de **lazo cerrado constante** con realimentación
  unitaria negativa, ``T_cl = L/(1 + L)``: un contorno **M** es
  ``|T_cl| = M`` y uno **N** es ``∠T_cl = N``. Se trazan parametrizando el
  lazo cerrado y despejando el abierto, ``L = T_cl/(1 − T_cl)``; la fase de
  ``L`` se lleva a la franja ``(−360°, 0°]``, donde vive la curva de un lazo
  habitual.
* La lectura ``M_r`` es el máximo de ``|L/(1 + L)|`` sobre las **muestras**
  (con la frecuencia en que ocurre): no se interpola entre muestras, así que
  es una cota inferior del pico real y se dice.

Como MF/MG, todo esto solo tiene sentido si la curva **es** la ganancia de
lazo ``L(jω)``: la vista lo pregunta y, si no, lo avisa.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext

from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
from academic_core.domain.circuits.math.trig import (
    decimal_atan2, decimal_cos, decimal_sin, make_context,
)

_PI = Decimal("3.14159265358979323846264338327950288419716939937510")
_CIFRAS = 40

#: Contornos por defecto: M en dB y N en grados.
M_DB = (Decimal(-3), Decimal(-1), Decimal(0), Decimal("0.5"), Decimal(1),
        Decimal(3), Decimal(6))
N_GRADOS = (Decimal(-150), Decimal(-120), Decimal(-90), Decimal(-60),
            Decimal(-30), Decimal(-10))

AVISO_LAZO = ("la rejilla M/N y M_r solo valen si la curva es la ganancia de "
              "lazo L(jω) con realimentación unitaria negativa")


@dataclass(frozen=True)
class Nichols:
    curva: tuple = ()               # ((fase°, dB), ...)
    frecuencias: tuple = ()
    contornos_m: tuple = ()         # ((M_dB, ((fase°, dB), ...)), ...)
    contornos_n: tuple = ()         # ((N°, ((fase°, dB), ...)), ...)
    m_r_db: object = None           # Decimal | None
    f_m_r: object = None
    avisos: tuple = field(default_factory=tuple)


def _grados(rad):
    return rad * 180 / _PI


def _a_franja(fase):
    """Lleva una fase en grados a ``(−360, 0]``."""
    while fase > 0:
        fase -= 360
    while fase <= -360:
        fase += 360
    return fase


def _punto_l(t: DecimalComplex, ctx):
    """``(fase°, dB)`` de ``L = T/(1 − T)``, o ``None`` si L es 0 o ∞."""
    den = DecimalComplex(1 - t.re, -t.im)
    d2 = den.re * den.re + den.im * den.im
    if d2 == 0:
        return None
    # L = T·conj(den)/|den|²
    re = (t.re * den.re + t.im * den.im) / d2
    im = (t.im * den.re - t.re * den.im) / d2
    m2 = re * re + im * im
    if m2 == 0:
        return None
    fase = _a_franja(_grados(decimal_atan2(im, re, ctx)))
    return fase, 10 * m2.log10()


def contorno_m(m_db, n: int = 181) -> tuple:
    """El contorno ``|T_cl| = M`` (``m_db`` en dB), ordenado por fase."""
    ctx = make_context()
    with localcontext() as lc:
        lc.prec = _CIFRAS
        m = Decimal(10) ** (Decimal(m_db) / 20)
        puntos = []
        for k in range(1, n):
            th = 2 * _PI * Decimal(k) / Decimal(n)
            t = DecimalComplex(m * decimal_cos(th, ctx), m * decimal_sin(th, ctx))
            p = _punto_l(t, ctx)
            if p is not None:
                puntos.append(p)
        return tuple(sorted(puntos))


def contorno_n(n_grados, n: int = 161, rho_min=Decimal("0.01"),
               rho_max=Decimal("100")) -> tuple:
    """El contorno ``∠T_cl = N`` (``|T_cl|`` de ``rho_min`` a ``rho_max``)."""
    ctx = make_context()
    with localcontext() as lc:
        lc.prec = _CIFRAS
        ang = Decimal(n_grados) * _PI / 180
        c, s = decimal_cos(ang, ctx), decimal_sin(ang, ctx)
        la, lb = rho_min.log10(), rho_max.log10()
        puntos = []
        for k in range(n):
            rho = Decimal(10) ** (la + (lb - la) * Decimal(k) / Decimal(n - 1))
            p = _punto_l(DecimalComplex(rho * c, rho * s), ctx)
            if p is not None:
                puntos.append(p)
        return tuple(puntos)


def nichols_desde_bode(bode, *, m_db=M_DB, n_grados=N_GRADOS) -> Nichols:
    """El Nichols de un ``BodeData`` con su rejilla y la lectura ``M_r``."""
    ctx = make_context()
    curva, frecs, avisos = [], [], [AVISO_LAZO]
    m_r = f_r = None
    with localcontext() as lc:
        lc.prec = _CIFRAS
        for p in getattr(bode, "points", ()) or ():
            db = getattr(p, "db", None)
            fase = getattr(p, "unwrapped_rad", None)
            if db is None or fase is None:
                continue
            db, fase = Decimal(str(db)), Decimal(str(fase))
            curva.append((_grados(fase), db))
            frecs.append(Decimal(str(p.frequency_hz)))
            # lazo cerrado en esta muestra: |L/(1+L)|
            mod = Decimal(10) ** (db / 20)
            l_ = DecimalComplex(mod * decimal_cos(fase, ctx), mod * decimal_sin(fase, ctx))
            den2 = (1 + l_.re) ** 2 + l_.im ** 2
            if den2 == 0:
                avisos.append(f"L = −1 en {frecs[-1]} Hz: lazo cerrado no acotado")
                continue
            cl_db = 10 * ((l_.re ** 2 + l_.im ** 2) / den2).log10()
            if m_r is None or cl_db > m_r:
                m_r, f_r = cl_db, frecs[-1]
        if not curva:
            return Nichols(avisos=("la traza no tiene dB y fase: no hay Nichols",))
        if m_r is not None:
            avisos.append("M_r es el máximo sobre las muestras (cota inferior del pico)")
        return Nichols(tuple(curva), tuple(frecs),
                       tuple((m, contorno_m(m)) for m in m_db),
                       tuple((n, contorno_n(n)) for n in n_grados),
                       m_r, f_r, tuple(avisos))
