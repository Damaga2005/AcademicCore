# SPDX-License-Identifier: MIT
"""CI-2 ola 6 (§5, Bode): asíntotas y curva real con errores explícitos.

H(s) en forma de Bode: K·∏(1+s/ωz)/∏(1+s/ωp)·s^n (más pares de segundo
orden con Q). La magnitud asintótica suma contribuciones por tramos, la
fase reparte ±90° en [ωi/10, 10ωi], y la curva real sale de evaluar el
complejo en Decimal de 50 dígitos. El error máximo entre ambas se calcula,
no se afirma: en esquina simple ∓3 dB, en segundo orden 20·log10(Q).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.math.decimal_complex import (
    DecimalComplex,
)
from academic_core.domain.circuits.math.logarithm import decimal_log10
from academic_core.domain.circuits.math.trig import make_context


@dataclass(frozen=True)
class Esquina:
    """Un polo/cero: pulsación, orden y signo (+cero, −polo)."""

    w: Fraction       # rad/s, > 0
    orden: int = 1
    cero: bool = False  # True = cero, False = polo
    q: Fraction | None = None  # par de 2.º orden (None = simple)

    def __post_init__(self):
        if self.w <= 0:
            raise EntradaInvalida("la esquina necesita ω > 0")
        if self.orden < 1:
            raise EntradaInvalida("el orden es ≥ 1")
        if self.q is not None and self.q <= 0:
            raise EntradaInvalida("Q > 0")
        if self.q is not None and self.orden % 2:
            # 2026-11-09: `orden` cuenta factores de primer orden (la pendiente es
            # ±20·orden); un par con Q son dos: el orden va par
            raise EntradaInvalida("un par con Q tiene orden par (2 por par)")


@dataclass(frozen=True)
class FormaBode:
    """H(s) factorizada estilo Bode."""

    k: Fraction
    esquinas: tuple = ()
    integradores: int = 0  # s^n (n < 0: integradores puros)

    def __post_init__(self):
        if self.k == 0:
            raise EntradaInvalida("ganancia K nula: H(s) ≡ 0 no dibuja Bode")


def _raiz_exacta(x: Fraction) -> Fraction:
    import math
    n, d = math.isqrt(x.numerator), math.isqrt(x.denominator)
    if n * n != x.numerator or d * d != x.denominator:
        raise EntradaInvalida(f"√{x} no es racional: ω₀ de la forma de Bode tiene que ser exacta")
    return Fraction(n, d)


def forma_de_raices(ganancia, ceros=(), polos=(), pares_ceros=(), pares_polos=()) -> FormaBode:
    """2026-11-29: la forma de Bode de ``H(s) = ganancia·Π(s − z)/Π(s − p)`` con raíces **reales**
    en el semiplano izquierdo o en el origen (lo que da un enunciado: «10⁴(s+10)/(s(s+10³))» son
    ``ganancia = 10⁴``, ``ceros = (−10,)``, ``polos = (0, −1000)``). El motor normaliza:
    ``s + a = a·(1 + s/a)``, así que ``K = ganancia·Π a_cero/Π a_polo``; cada raíz en 0 es un
    derivador (cero) o un integrador (polo). Raíces repetidas suben el orden. Raíces en el
    semiplano derecho o complejas sueltas: ``EntradaInvalida``. Un par complejo se da como factor
    ``s² + a1·s + a0`` en ``pares_ceros``/``pares_polos`` (``(a1, a0)``): ``ω0 = √a0`` (tiene que
    ser racional) y ``Q = ω0/a1``."""
    k = Fraction(ganancia)
    if k == 0:
        raise EntradaInvalida("ganancia nula")
    cuentas: dict = {}
    integ = 0
    for lista, es_cero in ((ceros, True), (polos, False)):
        for r in lista:
            if isinstance(r, complex):
                raise EntradaInvalida("raíces complejas: da el par con su Q en Esquina")
            r = Fraction(r)
            if r > 0:
                raise EntradaInvalida(f"raíz {r} en el semiplano derecho")
            if r == 0:
                integ += 1 if es_cero else -1
                continue
            a = -r
            k = k * a if es_cero else k / a
            cuentas[(a, es_cero)] = cuentas.get((a, es_cero), 0) + 1
    esquinas = list(Esquina(a, n, cero=c) for (a, c), n in sorted(cuentas.items()))
    # factores de segundo orden s² + a1·s + a0 = a0·(1 + s/(Q·ω0) + s²/ω0²), ω0 = √a0, Q = ω0/a1
    for lista, es_cero in ((pares_ceros, True), (pares_polos, False)):
        for a1, a0 in lista:
            a1, a0 = Fraction(a1), Fraction(a0)
            if a0 <= 0 or a1 <= 0:
                raise EntradaInvalida("par de segundo orden con a0 > 0 y a1 > 0 (semiplano izquierdo)")
            w0 = _raiz_exacta(a0)
            k = k * a0 if es_cero else k / a0
            esquinas.append(Esquina(w0, 2, cero=es_cero, q=w0 / a1))
    return FormaBode(k, tuple(sorted(esquinas, key=lambda e: (e.w, e.cero))), integ)


def _ctx():
    return make_context()


def _db(x: Decimal) -> Decimal:
    return Decimal(20) * decimal_log10(x, _ctx())


def magnitud_asintotica(h: FormaBode, w) -> Decimal:
    """Suma de contribuciones en dB (amplitud, 20·log10)."""
    from decimal import Decimal as D
    w = D(w.numerator) / D(w.denominator) if isinstance(w, Fraction) else D(w)
    ctx = _ctx()
    total = D(h.k.numerator) / D(h.k.denominator)
    total = total.copy_abs()
    if total == 0:
        raise EntradaInvalida("K = 0")
    mag = _db(total) + D(h.integradores * 20) * decimal_log10(w, ctx)
    for e in h.esquinas:
        we = D(e.w.numerator) / D(e.w.denominator)
        s = 1 if e.cero else -1
        if w > we:
            mag += D(s * e.orden * 20) * decimal_log10(w / we, ctx)
    return +mag


def fase_asintotica(h: FormaBode, w) -> Decimal:
    """Suma de fases en grados: ±90° por polo/cero repartidos en
    [ωi/10, 10ωi] (±45°/década en torno a la esquina)."""
    from decimal import Decimal as D
    w = D(w.numerator) / D(w.denominator) if isinstance(w, Fraction) else D(w)
    ctx = _ctx()
    fase = D(h.integradores * 90)
    for e in h.esquinas:
        we = D(e.w.numerator) / D(e.w.denominator)
        s = 1 if e.cero else -1
        lo, hi = we / 10, we * 10
        if w <= lo:
            contrib = D(0)
        elif w >= hi:
            contrib = D(s * e.orden * 90)
        else:
            contrib = D(s * e.orden * 45) * (
                decimal_log10(w / we, ctx) + 1)
        fase += contrib
    return +fase


def _h_compleja(h: FormaBode, w: Decimal):
    """H(jω) exacta en complejos Decimal."""
    jw = DecimalComplex(Decimal(0), w)
    uno = DecimalComplex(Decimal(1), Decimal(0))
    out = DecimalComplex(
        Decimal(h.k.numerator) / Decimal(h.k.denominator), Decimal(0))
    if h.integradores:
        out = out * _pot(jw, h.integradores)
    for e in h.esquinas:
        we = Decimal(e.w.numerator) / Decimal(e.w.denominator)
        if e.q is not None:
            # 2026-11-09: antes se ignoraba Q (un par se evaluaba como dos
            # polos reales en ω): 1 + s/(Q·ω) + (s/ω)², orden/2 veces
            qe = Decimal(e.q.numerator) / Decimal(e.q.denominator)
            u = jw / DecimalComplex(we, Decimal(0))
            term = uno + u / DecimalComplex(qe, Decimal(0)) + u * u
            for _ in range(e.orden // 2):
                out = out * term if e.cero else out / term
            continue
        for _ in range(e.orden):
            term = uno + jw / DecimalComplex(we, Decimal(0))
            out = out * term if e.cero else out / term
    return out


def _pot(z: DecimalComplex, n: int) -> DecimalComplex:
    if n == 0:
        return DecimalComplex(Decimal(1), Decimal(0))
    out = z if n > 0 else DecimalComplex(Decimal(1), Decimal(0)) / z
    for _ in range(abs(n) - 1):
        out = out * (z if n > 0 else DecimalComplex(Decimal(1), Decimal(0)) / z)
    return out


def magnitud_real(h: FormaBode, w) -> tuple[Decimal, Decimal]:
    """(|H| en dB, fase en grados) evaluando el complejo."""
    from decimal import Decimal as D
    w = D(w.numerator) / D(w.denominator) if isinstance(w, Fraction) else D(w)
    z = _h_compleja(h, w)
    mod = z.modulus()
    if not isinstance(mod, Decimal):
        mod = D(mod.numerator) / D(mod.denominator)
    fase = z.phase()
    if not isinstance(fase, Decimal):
        fase = D(fase.numerator) / D(fase.denominator)
    return +_db(mod), +fase * D(180) / _pi()


def _pi() -> Decimal:
    from academic_core.domain.circuits.math.trig import decimal_pi
    return decimal_pi()


def errores(h: FormaBode, traza: Traza | None = None) -> dict:
    """Error máximo asintótica vs real por esquina: simple ∓3 dB en la
    esquina (∓1 dB en ω/2 y 2ω); 2.º orden con pico 20·log10(Q) en ω0."""
    from decimal import Decimal as D
    out = {}
    for e in h.esquinas:
        ma = magnitud_asintotica(h, e.w)
        mr, _f = magnitud_real(h, e.w)
        err = abs(ma - mr)
        if e.q is None:
            esperado = D(3)
            ok = err <= esperado + D("0.05")
        else:
            esperado = abs(D(20) * decimal_log10(
                D(e.q.numerator) / D(e.q.denominator), _ctx()))
            ok = err <= esperado + D("0.05")
        out[(e.w, e.orden, e.cero)] = (err, esperado, ok)
        if traza is not None:
            traza.anade("SOLVE", "BODE",
                        f"error en esquina {e.w}",
                        despues=f"asintótica {ma:.3f} dB, real {mr:.3f} dB: "
                                f"error {err:.3f} (esperado {esperado:.3f})",
                        motivo="la aproximación declara su error")
    return out


__all__ = ["Esquina", "FormaBode", "magnitud_asintotica", "fase_asintotica",
           "magnitud_real", "errores"]
