# SPDX-License-Identifier: MIT
"""CI-7 ola 43 (§8.9.1, «Nyquist: círculos M (opc.)»): los lugares de módulo
de lazo cerrado constante en el plano de Nyquist.

Con realimentación unitaria negativa, ``T = L/(1 + L)``. El lugar ``|T| = M``
en el plano ``L = x + jy`` sale de ``|L| = M·|1 + L|``:

* ``M ≠ 1``: la circunferencia de centro ``(−M²/(M² − 1), 0)`` y radio
  ``M/|M² − 1|`` (:func:`circulo_m`);
* ``M = 1`` (0 dB): la recta ``Re L = −1/2``.

:func:`trazos_m` los muestrea y los **recorta a una caja** (la de la
trayectoria con un margen, :func:`caja`): un círculo de M cerca de 0 dB tiene un
radio enorme y, entero, aplastaría la curva. Un círculo recortado puede quedar
en varios arcos; cada arco es un trazo. Los extremos de un arco son la última
muestra dentro de la caja (no el corte exacto con el borde).

:func:`m_r` es el máximo de ``|L/(1 + L)|`` sobre las **muestras**: no se
interpola entre ellas, así que es una cota inferior del pico real (como en el
Nichols de la ola 21). Todo esto solo vale si la curva es la ganancia de lazo
``L(jω)``; :data:`AVISO_LAZO` lo dice.

Aritmética ``Decimal`` con 50 cifras; ``float`` se rechaza.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores import _dec
from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin, make_context

_PRECISION = 50
_PI = Decimal("3.14159265358979323846264338327950288419716939937510")

#: Círculos por defecto, en dB.
M_DB = (Decimal(-6), Decimal(-3), Decimal(0), Decimal(2), Decimal(3), Decimal(6))

AVISO_LAZO = ("los círculos M y M_r solo valen si la curva es la ganancia de lazo L(jω) "
              "con realimentación unitaria negativa")


def _m(m_db) -> Decimal:
    m_db = _dec(m_db, "M (dB)")
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        return Decimal(10) ** (m_db / 20)


def circulo_m(m_db):
    """``("circulo", centro_x, radio)`` o ``("recta", −1/2)`` para M = 0 dB."""
    m_db = _dec(m_db, "M (dB)")
    if m_db == 0:
        return ("recta", Decimal("-0.5"))
    m = _m(m_db)
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        d = m * m - 1
        return ("circulo", -(m * m) / d, m / abs(d))


def parsea_m(texto: str) -> tuple:
    """``"-3, 0; 3"`` → ``(Decimal(-3), Decimal(0), Decimal(3))``, sin repetidos y
    en el orden escrito. Vacío: ``()``."""
    salida = []
    for parte in (texto or "").replace(";", ",").split(","):
        parte = parte.strip().replace(" ", "")
        if not parte:
            continue
        valor = _dec(parte.replace("−", "-"), "M (dB)")     # rechaza inf y nan
        if valor in salida:
            raise EntradaInvalida(f"M = {parte} dB está repetido")
        salida.append(valor)
    return tuple(salida)


@dataclass(frozen=True)
class Caja:
    x_min: Decimal
    x_max: Decimal
    y_min: Decimal
    y_max: Decimal

    def dentro(self, x, y) -> bool:
        return self.x_min <= x <= self.x_max and self.y_min <= y <= self.y_max


def caja(puntos, critico=(Decimal(-1), Decimal(0)), margen=Decimal("0.1")) -> Caja:
    """La caja de ``puntos`` y del punto crítico, ensanchada ``margen`` (relativo)
    por cada lado (y al menos 0,5 si la caja es plana)."""
    xs = [_dec(x, "x") for x, _y in puntos] + [_dec(critico[0], "x")]
    ys = [_dec(y, "y") for _x, y in puntos] + [_dec(critico[1], "y")]
    margen = _dec(margen, "margen")
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        ax = max((max(xs) - min(xs)) * margen, Decimal("0.5") if max(xs) == min(xs) else 0)
        ay = max((max(ys) - min(ys)) * margen, Decimal("0.5") if max(ys) == min(ys) else 0)
        return Caja(min(xs) - ax, max(xs) + ax, min(ys) - ay, max(ys) + ay)


def trazos_m(m_db, recorte: Caja, n: int = 361) -> tuple:
    """Los arcos (o el segmento de recta) del lugar ``|T| = M`` dentro de
    ``recorte``: ``(((x, y), ...), ...)``. Vacío si no entra."""
    forma = circulo_m(m_db)
    if forma[0] == "recta":
        x = forma[1]
        if not recorte.x_min <= x <= recorte.x_max:
            return ()
        return (((x, recorte.y_min), (x, recorte.y_max)),)
    _f, cx, r = forma
    ctx_t = make_context()
    trazos, actual, ks = [], [], []          # ks: (k del primero, k del último) de cada arco
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for k in range(n):
            th = 2 * _PI * Decimal(k) / Decimal(n)
            x = cx + r * decimal_cos(th, ctx_t)
            y = r * decimal_sin(th, ctx_t)
            if recorte.dentro(x, y):
                if not actual:
                    ks.append([k, k])
                actual.append((x, y))
                ks[-1][1] = k
            elif actual:
                trazos.append(tuple(actual))
                actual = []
        if actual:
            trazos.append(tuple(actual))
    if len(trazos) == 1 and ks[0] == [0, n - 1]:
        trazos[0] = trazos[0] + (trazos[0][0],)          # el círculo entero: se cierra
    elif len(trazos) > 1 and ks[0][0] == 0 and ks[-1][1] == n - 1:
        # el arco que pasa por θ = 0 sale partido en el primero y el último: se unen
        trazos[0] = trazos[-1] + trazos[0]
        trazos.pop()
    return tuple(t for t in trazos if len(t) >= 2)


@dataclass(frozen=True)
class PicoM:
    m_db: object          # Decimal | None (None: alguna muestra en −1, pico no finito)
    indice: int
    x: Decimal
    y: Decimal


def m_r(puntos):
    """El máximo de ``|L/(1 + L)|`` sobre las muestras ``(x, y)``, en dB, con su
    índice (el primero si hay empate). ``None`` si no hay puntos."""
    mejor = None
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for i, (x, y) in enumerate(puntos):
            x, y = _dec(x, "x"), _dec(y, "y")
            den = (1 + x) ** 2 + y ** 2
            if den == 0:
                return PicoM(None, i, x, y)
            m2 = (x * x + y * y) / den
            if mejor is None or m2 > mejor[0]:
                mejor = (m2, i, x, y)
        if mejor is None:
            return None
        m2, i, x, y = mejor
        db = None if m2 == 0 else 10 * m2.log10()
        return PicoM(db if db is not None else Decimal("-Infinity"), i, x, y)


__all__ = ["AVISO_LAZO", "Caja", "M_DB", "PicoM", "caja", "circulo_m", "m_r", "parsea_m",
           "trazos_m"]
