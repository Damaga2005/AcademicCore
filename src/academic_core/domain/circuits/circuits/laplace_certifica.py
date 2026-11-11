# SPDX-License-Identifier: MIT
"""CI-2 (L8): certificados para `laplace_raices` (2026-11-11, vigesimosegunda tanda).

Dos cosas que `laplace_raices` no demostraba y que aquí se demuestran, con las
hipótesis dichas y por un camino distinto del que calcula (este módulo no usa
los polinomios `p_*` de `laplace_raices` ni su certificado de Smith, que se
hace en `Decimal` con redondeo al más cercano):

1. **Cota del error de una suma sobre raíces** (`encierra_bloque`): encierro
   riguroso del valor verdadero `Σ_r Σ_j c_j(r)·t^{j−1}/(j−1)!·e^{r·t}` con
   aritmética de bolas (centro `Decimal`, radio que acota todo redondeo, los
   radios se suman y multiplican con redondeo hacia +∞). Las raíces entran como
   discos de Smith con radio calculado en **aritmética racional exacta**
   (`discos_exactos`). La cota de `evalua` sale a posteriori: `|v − centro| +
   radio` acota `|v − valor verdadero|`.

2. **Irreducibilidad sobre ℚ** (`irreducible_q`) de un polinomio racional y del
   compuesto de varias extensiones (`compuesto_irreducible`: el polinomio de un
   elemento primitivo, por resultantes, y su irreducibilidad).
   La prueba es exacta salvo por los encierros de raíces:

   * los grados posibles de un factor se acotan con la factorización módulo
     varios primos (un factor de grado d sobre ℚ da, módulo un primo bueno, un
     producto de factores irreducibles cuyos grados suman d); si no queda
     ninguno, irreducible;
   * si queda alguno, se prueban **todos** los subconjuntos de raíces cerrados
     por conjugación con ese tamaño: un factor mónico entero tiene por
     coeficientes las funciones simétricas de sus raíces, y si alguna bola no
     contiene un entero el subconjunto no es un factor; si todas lo contienen,
     la división exacta decide.

Hipótesis de las que depende (no se demuestran aquí):

* el teorema de inclusión de Smith (1970): con aproximaciones distintas
  `z_k` de las raíces de un polinomio de grado n, los discos de centro `z_k` y
  radio `n·|P(z_k)| / (|a_n|·Π_{j≠k}|z_k − z_j|)` contienen todas las raíces y
  un disco disjunto de los demás contiene exactamente una;
* que `decimal` redondea correctamente `+ − · /` (estándar de aritmética
  decimal de IBM, que sigue el módulo) y que `Decimal.exp` está correctamente
  redondeado (lo dice la documentación de Python);
* para la cota de `evalua`: que los `c_j` exactos son los de la fórmula (lo
  comprueba `laplace_raices` por la identidad de la traza, exacta).

Fuera de alcance (se dice, no se descubre después): polinomios con
coeficientes no racionales (π, algebraicos) — ni cota ni prueba de
irreducibilidad; grados de compuesto por encima de `GRADO_MAXIMO`; más de
`SUBCONJUNTOS_MAXIMOS` subconjuntos que probar. En los tres casos se falla
cerrado (`NoDemostrable` o `None`), nunca se da por bueno.
"""

from __future__ import annotations

from decimal import (
    ROUND_CEILING,
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    Inexact,
)
from fractions import Fraction
from math import gcd

__all__ = ["NoDemostrable", "Arit", "discos_exactos", "parejas",
           "encierra_bloque", "irreducible_q", "compuesto_irreducible",
           "GRADO_MAXIMO", "SUBCONJUNTOS_MAXIMOS"]

#: grado máximo del polinomio (o del compuesto) cuya irreducibilidad se intenta
GRADO_MAXIMO = 32
#: subconjuntos de raíces cerrados por conjugación que se prueban como mucho
SUBCONJUNTOS_MAXIMOS = 200_000
_PRIMOS = [p for p in range(3, 400) if all(p % q for q in range(2, int(p ** 0.5) + 1))]


class NoDemostrable(Exception):
    """La propiedad no se ha podido demostrar (no quiere decir que sea falsa)."""


# --------------------------------------------------------------------------- #
# Aritmética de bolas reales: [c − r, c + r]
# --------------------------------------------------------------------------- #
class _Bola:
    __slots__ = ("c", "r")

    def __init__(self, c: Decimal, r: Decimal):
        self.c, self.r = c, r

    def __repr__(self):
        return f"[{self.c} ± {self.r}]"


class Arit:
    """Bolas a `prec` cifras: los centros se redondean al más cercano y cada
    redondeo inexacto suma `|c|·10^(1−prec)` al radio (cota de medio ulp, con
    holgura); los radios van a 30 cifras redondeando hacia +∞."""

    def __init__(self, prec: int):
        self.prec = prec
        self.cc = Context(prec=prec, rounding=ROUND_HALF_EVEN,
                          Emin=-10 ** 8, Emax=10 ** 8)
        self.rr = Context(prec=30, rounding=ROUND_CEILING,
                          Emin=-10 ** 8, Emax=10 ** 8)
        self._ulp = Decimal(10) ** (1 - prec)
        self._pi = None

    # -- utilidades ------------------------------------------------------- #
    def _err(self, c: Decimal) -> Decimal:
        return self.rr.multiply(self.rr.abs(c), self._ulp)

    def _hecho(self, c: Decimal, r: Decimal) -> _Bola:
        if self.cc.flags[Inexact]:
            r = self.rr.add(r, self._err(c))
        return _Bola(c, r)

    def _op(self, f, *args):
        self.cc.clear_flags()
        return f(*args)

    def de(self, x, r=Decimal(0)) -> _Bola:
        """Bola de un racional, entero o `Decimal` (más un radio `r` ≥ 0)."""
        if isinstance(x, Fraction):
            c = self._op(self.cc.divide, Decimal(x.numerator), Decimal(x.denominator))
        else:
            c = self._op(self.cc.plus, Decimal(x))
        return self._hecho(c, Decimal(r))

    def suma(self, a: _Bola, b: _Bola) -> _Bola:
        c = self._op(self.cc.add, a.c, b.c)
        return self._hecho(c, self.rr.add(a.r, b.r))

    def resta(self, a: _Bola, b: _Bola) -> _Bola:
        c = self._op(self.cc.subtract, a.c, b.c)
        return self._hecho(c, self.rr.add(a.r, b.r))

    def neg(self, a: _Bola) -> _Bola:
        c = self._op(self.cc.minus, a.c)
        return self._hecho(c, a.r)

    def mul(self, a: _Bola, b: _Bola) -> _Bola:
        c = self._op(self.cc.multiply, a.c, b.c)
        rr = self.rr
        r = rr.add(rr.add(rr.multiply(rr.abs(a.c), b.r), rr.multiply(rr.abs(b.c), a.r)),
                   rr.multiply(a.r, b.r))
        return self._hecho(c, r)

    def mul_ent(self, a: _Bola, k: int) -> _Bola:
        c = self._op(self.cc.multiply, a.c, Decimal(k))
        return self._hecho(c, self.rr.multiply(a.r, Decimal(abs(k))))

    def div_ent(self, a: _Bola, k: int) -> _Bola:
        if k == 0:
            raise ZeroDivisionError
        c = self._op(self.cc.divide, a.c, Decimal(k))
        return self._hecho(c, self.rr.divide(a.r, Decimal(abs(k))))

    def ensancha(self, a: _Bola, r: Decimal) -> _Bola:
        return _Bola(a.c, self.rr.add(a.r, r))

    def cota(self, a: _Bola) -> Decimal:
        """Cota superior de |x| para todo x de la bola."""
        return self.rr.add(self.rr.abs(a.c), a.r)

    # -- funciones -------------------------------------------------------- #
    def exp(self, a: _Bola) -> _Bola:
        """e^x: `Decimal.exp` está correctamente redondeado (≤ ½ ulp)."""
        e = self._op(self.cc.exp, a.c)
        r = self._err(e) if self.cc.flags[Inexact] else Decimal(0)
        if a.r:
            rr = self.rr
            sube = rr.add(Decimal(1), Decimal(10) ** -25)      # holgura del redondeo
            eu = rr.multiply(rr.add(e, r), sube)
            er = rr.multiply(rr.exp(a.r), sube)                # e^r ≥ 1
            # |e^{c+δ} − e^c| ≤ e^c·(e^r − 1) ≤ e^c·r·e^r
            r = rr.add(r, rr.multiply(rr.multiply(eu, a.r), er))
        return _Bola(e, r)

    def pi(self) -> _Bola:
        """π por Machin, con la cola de cada arctan acotada (serie alternada)."""
        if self._pi is not None:
            return self._pi

        def arctan_inv(x: int) -> _Bola:
            u = self.div_ent(self.de(1), x)         # 1/x^(2k+1)
            total = u
            k, x2 = 0, x * x
            tope = Decimal(10) ** -(self.prec + 5)
            while True:
                k += 1
                u = self.div_ent(u, x2)
                term = self.div_ent(u, 2 * k + 1)
                total = self.resta(total, term) if k % 2 else self.suma(total, term)
                if self.cota(u) < tope:
                    break
            # cola de la serie alternada decreciente: ≤ el primer término omitido
            return self.ensancha(total, self.rr.divide(self.cota(u), Decimal(x2)))

        self._pi = self.resta(self.mul_ent(arctan_inv(5), 16),
                              self.mul_ent(arctan_inv(239), 4))
        return self._pi

    def cos_sen(self, a: _Bola) -> tuple:
        """(cos x, sen x) para x en la bola: reducción por 2π (bola), Taylor en
        el centro reducido con la cola de Lagrange, y |cos′|, |sen′| ≤ 1."""
        dos_pi = self.mul_ent(self.pi(), 2)
        ctx = Context(prec=max(30, a.c.adjusted() + 30))
        k = int(ctx.divide(a.c, dos_pi.c).to_integral_value())
        y = self.resta(a, self.mul_ent(dos_pi, k)) if k else a
        punto = _Bola(y.c, Decimal(0))
        cos, sen = self.de(1), self.de(0)
        term = self.de(1)                                       # y^i/i!
        tope = Decimal(10) ** -(self.prec + 3)
        i = 0
        while True:
            i += 1
            term = self.div_ent(self.mul(term, punto), i)
            if i % 2 == 0:
                cos = self.resta(cos, term) if (i // 2) % 2 else self.suma(cos, term)
            else:
                sen = self.resta(sen, term) if (i // 2) % 2 else self.suma(sen, term)
            if i > 4 and self.cota(term) < tope:
                break
        # cola: |resto tras el término i| ≤ |y|^(i+1)/(i+1)! ≤ |término i| (|y| ≤ 4 < i+1)
        if y.c.copy_abs() > 4:
            raise NoDemostrable("la reducción de argumento no dejó |y| ≤ 4")
        cola = self.rr.add(self.cota(term), y.r)
        return self.ensancha(cos, cola), self.ensancha(sen, cola)

    # -- complejos (pares de bolas, rectangulares) ------------------------ #
    def cmul(self, a: tuple, b: tuple) -> tuple:
        (ar, ai), (br, bi) = a, b
        return (self.resta(self.mul(ar, br), self.mul(ai, bi)),
                self.suma(self.mul(ar, bi), self.mul(ai, br)))

    def csuma(self, a: tuple, b: tuple) -> tuple:
        return (self.suma(a[0], b[0]), self.suma(a[1], b[1]))


# --------------------------------------------------------------------------- #
# Discos de Smith en aritmética racional exacta
# --------------------------------------------------------------------------- #
def _fr(x) -> Fraction:
    return Fraction(x)


def _raiz_por_arriba(q: Fraction) -> Decimal:
    """`s` Decimal con `s² ≥ q` (q ≥ 0), comprobado exacto."""
    if q <= 0:
        return Decimal(0)
    ctx = Context(prec=30, rounding=ROUND_CEILING, Emin=-10 ** 8, Emax=10 ** 8)
    s = ctx.divide(Decimal(q.numerator), Decimal(q.denominator)).sqrt(ctx)
    for _ in range(100):
        if Fraction(s) ** 2 >= q:
            return s
        s = ctx.next_plus(ctx.multiply(s, Decimal("1.000000000000000000000000001")))
    raise NoDemostrable("no sale una raíz cuadrada por arriba")   # pragma: no cover


def discos_exactos(coefs, zs) -> list | None:
    """Radios (Decimal, por arriba) de los discos de Smith de `coefs` (racionales,
    de mayor a menor grado) en las aproximaciones `zs` (con `.re`, `.im`
    Decimal), calculados en aritmética racional exacta; None si dos coinciden
    o los discos no son disjuntos dos a dos."""
    a = [Fraction(c) for c in coefs]
    n = len(a) - 1
    if n < 1 or len(zs) != n or a[0] == 0:
        return None
    pts = [(_fr(z.re), _fr(z.im)) for z in zs]
    d2 = {}
    for k in range(n):
        for j in range(k + 1, n):
            dx, dy = pts[k][0] - pts[j][0], pts[k][1] - pts[j][1]
            d2[k, j] = d2[j, k] = dx * dx + dy * dy
            if d2[k, j] == 0:
                return None
    radios = []
    for k, (x, y) in enumerate(pts):
        pr, pi = Fraction(0), Fraction(0)
        for c in a:                                   # Horner complejo exacto
            pr, pi = pr * x - pi * y + c, pr * y + pi * x
        prod = a[0] * a[0]
        for j in range(n):
            if j != k:
                prod *= d2[k, j]
        radios.append(_raiz_por_arriba(n * n * (pr * pr + pi * pi) / prod))
    for k in range(n):
        for j in range(k + 1, n):
            s = Fraction(radios[k]) + Fraction(radios[j])
            if d2[k, j] <= s * s:
                return None
    return radios


def parejas(coefs_reales: bool, zs, radios) -> list | None:
    """Para coeficientes reales: el índice del disco que contiene la conjugada
    de la raíz de cada disco (el único que corta al disco conjugado); el
    propio índice si la raíz es real. None si es ambiguo."""
    if not coefs_reales:
        return None
    pts = [(_fr(z.re), _fr(z.im)) for z in zs]
    out = []
    for k, (x, y) in enumerate(pts):
        cortan = []
        for j, (u, v) in enumerate(pts):
            s = Fraction(radios[k]) + Fraction(radios[j])
            if (x - u) ** 2 + (-y - v) ** 2 <= s * s:
                cortan.append(j)
        if len(cortan) != 1:
            return None
        out.append(cortan[0])
    if any(out[out[k]] != k for k in range(len(out))):
        return None
    return out


# --------------------------------------------------------------------------- #
# Encierro de la suma sobre raíces
# --------------------------------------------------------------------------- #
def encierra_bloque(cs, zs, radios, pares, t: Decimal, prec: int) -> _Bola:
    """Bola que contiene `Σ_r Σ_j c_j(r)·t^{j−1}/(j−1)!·e^{r·t}` (valor real),
    con las raíces verdaderas en los discos (`zs`, `radios`) y `pares` de
    `parejas`. `cs`: polinomios en r de coeficientes racionales (mayor a menor)."""
    A = Arit(prec)
    tb = A.de(t)
    pot_t = [A.de(1)]
    for j in range(1, len(cs)):
        pot_t.append(A.div_ent(A.mul(pot_t[-1], tb), j))     # t^j/j!
    total = A.de(0)
    for k, z in enumerate(zs):
        j = pares[k]
        real = j == k
        if not real and not (z.im > 0 and zs[j].im < 0):
            continue                     # la de abajo de un par: va con su pareja
        rho = radios[k]
        re = A.de(z.re, rho)
        im = A.de(0) if real else A.de(z.im, rho)
        r = (re, im)
        g = (A.de(0), A.de(0))
        for cj, tp in zip(cs, pot_t):
            acc = (A.de(0), A.de(0))
            for c in cj:                                         # Horner en la bola
                acc = A.cmul(acc, r)
                acc = (A.suma(acc[0], A.de(Fraction(c))), acc[1])
            g = A.csuma(g, (A.mul(acc[0], tp), A.mul(acc[1], tp)))
        env = A.exp(A.mul(re, tb))
        if real:
            total = A.suma(total, A.mul(g[0], env))
        else:
            co, se = A.cos_sen(A.mul(im, tb))
            e = (A.mul(env, co), A.mul(env, se))
            total = A.suma(total, A.mul_ent(A.cmul(g, e)[0], 2))
    return total


# --------------------------------------------------------------------------- #
# Polinomios enteros / racionales (listas de menor a mayor grado) y módulo p
# --------------------------------------------------------------------------- #
def _limpia(p: list) -> list:
    p = list(p)
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return p


def _deriv(p: list) -> list:
    return _limpia([i * p[i] for i in range(1, len(p))] or [0])


def _divmod_q(a: list, b: list) -> tuple:
    a, b = [Fraction(x) for x in _limpia(a)], [Fraction(x) for x in _limpia(b)]
    if len(b) == 1 and b[0] == 0:
        raise ZeroDivisionError
    q = [Fraction(0)] * max(1, len(a) - len(b) + 1)
    r = a[:]
    while len(r) >= len(b) and not (len(r) == 1 and r[0] == 0):
        k = len(r) - len(b)
        f = r[-1] / b[-1]
        q[k] = f
        for i, x in enumerate(b):
            r[i + k] -= f * x
        r = _limpia(r[:-1] or [Fraction(0)])
    return _limpia(q), _limpia(r)


def _mcd_q(a: list, b: list) -> list:
    a, b = _limpia(a), _limpia(b)
    while not (len(b) == 1 and b[0] == 0):
        a, b = b, _divmod_q(a, b)[1]
    return [Fraction(x) / a[-1] for x in a] if a[-1] != 0 else [Fraction(1)]


def _mul_q(a: list, b: list) -> list:
    out = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                out[i + j] += x * y
    return _limpia(out)


def _primitivo(f: list) -> list:
    """Racional → entero primitivo con coeficiente principal > 0."""
    f = [Fraction(x) for x in _limpia(f)]
    den = 1
    for x in f:
        den = den * x.denominator // gcd(den, x.denominator)
    e = [int(x * den) for x in f]
    g = 0
    for x in e:
        g = gcd(g, x)
    e = [x // g for x in e]
    return [-x for x in e] if e[-1] < 0 else e


def _mod(p: list, q: int) -> list:
    return _limpia([x % q for x in p])


def _divmod_p(a: list, b: list, q: int) -> tuple:
    a, b = _mod(a, q), _mod(b, q)
    inv = pow(b[-1], -1, q)
    r = a[:]
    coc = [0] * max(1, len(a) - len(b) + 1)
    while len(r) >= len(b) and not (len(r) == 1 and r[0] == 0):
        k = len(r) - len(b)
        f = r[-1] * inv % q
        coc[k] = f
        for i, x in enumerate(b):
            r[i + k] = (r[i + k] - f * x) % q
        r = _limpia(r[:-1] or [0])
    return _limpia(coc), r


def _mcd_p(a: list, b: list, q: int) -> list:
    a, b = _mod(a, q), _mod(b, q)
    while not (len(b) == 1 and b[0] == 0):
        a, b = b, _divmod_p(a, b, q)[1]
    inv = pow(a[-1], -1, q)
    return [x * inv % q for x in a]


def _mulmod_p(a: list, b: list, f: list, q: int) -> list:
    out = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                out[i + j] = (out[i + j] + x * y) % q
    return _divmod_p(_limpia(out), f, q)[1]


def _powmod_p(base: list, e: int, f: list, q: int) -> list:
    out, b = [1], _divmod_p(base, f, q)[1]
    while e:
        if e & 1:
            out = _mulmod_p(out, b, f, q)
        b = _mulmod_p(b, b, f, q)
        e >>= 1
    return out


def _grados_mod_p(f: list, q: int) -> list | None:
    """Grados de los factores irreducibles de `f` módulo q (factorización por
    grados distintos); None si q no es bueno (divide al principal o f mod q no
    es libre de cuadrados)."""
    if f[-1] % q == 0:
        return None
    fm = _mod(f, q)
    if len(_mcd_p(fm, _deriv(fm), q)) > 1:
        return None
    grados, h, d = [], [0, 1], 0
    while len(fm) - 1 >= 2 * (d + 1):
        d += 1
        h = _powmod_p(h, q, fm, q)
        hx = h[:] + [0] * max(0, 2 - len(h))
        hx[1] = (hx[1] - 1) % q
        g = _mcd_p(fm, _limpia(hx), q)
        if len(g) > 1:
            grados += [d] * ((len(g) - 1) // d)
            fm = _divmod_p(fm, g, q)[0]
            h = _divmod_p(h, fm, q)[1]
    if len(fm) > 1:
        grados.append(len(fm) - 1)
    return grados


def _sumas(grados: list) -> set:
    s = {0}
    for d in grados:
        s |= {x + d for x in s}
    return s


# --------------------------------------------------------------------------- #
# Irreducibilidad sobre ℚ
# --------------------------------------------------------------------------- #
def _raices_certificadas(g_alto: tuple):
    """Raíces de `g` (racional, mayor a menor) con discos exactos y parejas."""
    from academic_core.domain.circuits.circuits.laplace_raices import _raices_num
    prec, cifras = 70, 40
    while prec <= 2240:
        zs = _raices_num(g_alto, prec, cifras)
        if zs is not None:
            radios = discos_exactos(g_alto, zs)
            if radios is not None:
                pares = parejas(True, zs, radios)
                if pares is not None:
                    return zs, radios, pares
        prec *= 2
        cifras = prec - 30
    raise NoDemostrable("las raíces no se certifican (discos de Smith exactos)")


def irreducible_q(f) -> tuple:
    """`(True, None)` si `f` (racionales, **de mayor a menor grado**) es
    irreducible sobre ℚ; `(False, factor)` con un factor propio (de mayor a
    menor, entero primitivo) si no; `NoDemostrable` si no se puede decidir
    dentro de los topes."""
    f = _primitivo(list(reversed([Fraction(c) for c in f])))
    n = len(f) - 1
    if n <= 1:
        return True, None
    if n > GRADO_MAXIMO:
        raise NoDemostrable(f"grado {n} > {GRADO_MAXIMO}")
    g = _mcd_q(f, _deriv(f))
    if len(g) > 1:                                          # no libre de cuadrados
        return False, tuple(reversed(_primitivo(g)))
    posibles = set(range(1, n))
    buenos = 0
    for q in _PRIMOS:
        gr = _grados_mod_p(f, q)
        if gr is None:
            continue
        buenos += 1
        posibles &= _sumas(gr)
        if not posibles or buenos >= 25:
            break
    posibles = sorted(d for d in posibles if d <= n // 2)
    if not posibles:
        return True, None
    # mónico entero: g(y) = a^{n−1}·f(y/a); los factores de f ↔ los de g
    a = f[-1]
    gm = [f[i] * a ** (n - 1 - i) for i in range(n)] + [1]
    zs, radios, pares = _raices_certificadas(tuple(Fraction(c) for c in reversed(gm)))
    unidades = []                                   # (tamaño, índices)
    for k in range(n):
        if pares[k] == k:
            unidades.append((1, (k,)))
        elif zs[k].im > 0:
            unidades.append((2, (k, pares[k])))
    A = Arit(max(80, 30 + max(len(str(abs(c))) for c in gm)))

    def factor(sub):
        poli = [A.de(1)]                             # de menor a mayor
        for tam, idx in sub:
            k = idx[0]
            re = A.de(zs[k].re, radios[k])
            if tam == 1:
                lin = [A.neg(re), A.de(1)]
            else:
                im = A.de(zs[k].im, radios[k])
                lin = [A.suma(A.mul(re, re), A.mul(im, im)),
                       A.neg(A.mul_ent(re, 2)), A.de(1)]
            out = [A.de(0) for _ in range(len(poli) + len(lin) - 1)]
            for i, x in enumerate(poli):
                for j, y in enumerate(lin):
                    out[i + j] = A.suma(out[i + j], A.mul(x, y))
            poli = out
        ent = []
        for b in poli:
            lo = -((-(Fraction(b.c) - Fraction(b.r))) // 1)      # techo, exacto
            hi = (Fraction(b.c) + Fraction(b.r)) // 1             # suelo, exacto
            if lo > hi:
                return None
            if lo != hi:
                raise NoDemostrable("bolas demasiado anchas para separar enteros")
            ent.append(lo)
        return ent

    def de_tamano(i, falta):
        """Subconjuntos de `unidades[i:]` cuyos tamaños suman `falta`."""
        if falta == 0:
            yield ()
            return
        for j in range(i, len(unidades)):
            tam = unidades[j][0]
            if tam <= falta:
                for resto in de_tamano(j + 1, falta - tam):
                    yield (unidades[j],) + resto

    vistos = 0
    for d in posibles:
        for sub in de_tamano(0, d):
            vistos += 1
            if vistos > SUBCONJUNTOS_MAXIMOS:
                raise NoDemostrable(f"más de {SUBCONJUNTOS_MAXIMOS} subconjuntos")
            h = factor(sub)
            if h is None:
                continue
            _q, resto = _divmod_q(gm, h)
            if resto == [0]:
                # h(y) divide a g(y) = a^{n−1} f(y/a) → h(a·x) divide a f(x)
                hx = [h[i] * a ** i for i in range(len(h))]
                return False, tuple(reversed(_primitivo(hx)))
    return True, None


# --------------------------------------------------------------------------- #
# Compuesto de extensiones: elemento primitivo por resultantes
# --------------------------------------------------------------------------- #
def _resultante(a: list, b: list) -> Fraction:
    a, b = _limpia(a), _limpia(b)
    da, db = len(a) - 1, len(b) - 1
    if (da == 0 and a[0] == 0) or (db == 0 and b[0] == 0):
        return Fraction(0)
    if da < db:
        return (-1) ** (da * db) * _resultante(b, a)
    if db == 0:
        return Fraction(b[0]) ** da
    _q, r = _divmod_q(a, b)
    if len(r) == 1 and r[0] == 0:
        return Fraction(0)
    dr = len(r) - 1
    return (-1) ** (da * db) * Fraction(b[-1]) ** (da - dr) * _resultante(b, r)


def _compone_lineal(M: list, x0: Fraction, c: int) -> list:
    """M(x0 − c·y) como polinomio en y (menor a mayor)."""
    out = [Fraction(0)]
    lin = [Fraction(x0), Fraction(-c)]
    for coef in reversed(M):
        out = _mul_q(out, lin)
        out[0] += coef
    return _limpia(out)


def _interpola(xs: list, ys: list) -> list:
    """Coeficientes (menor a mayor) del polinomio que pasa por (xs, ys)."""
    n = len(xs)
    dd = [Fraction(y) for y in ys]
    for j in range(1, n):
        for i in range(n - 1, j - 1, -1):
            dd[i] = (dd[i] - dd[i - 1]) / (xs[i] - xs[i - j])
    out = [Fraction(0)]
    for i in range(n - 1, -1, -1):
        out = _mul_q(out, [Fraction(-xs[i]), Fraction(1)])
        out[0] += dd[i]
    return _limpia(out)


def _primitivo_de_dos(M: list, m: list) -> list:
    """El polinomio mínimo candidato de θ + c·β (θ raíz de M, β de m), con c
    tal que sea libre de cuadrados: `Res_y(M(x − c·y), m(y))`."""
    N = (len(M) - 1) * (len(m) - 1)
    for c in range(1, 60):
        xs = [Fraction(i) for i in range(N + 1)]
        ys = [_resultante(_compone_lineal(M, x0, c), m) for x0 in xs]
        R = _interpola(xs, ys)
        if len(R) - 1 != N:
            continue                                         # pragma: no cover
        if len(_mcd_q(R, _deriv(R))) == 1:
            return [x / R[-1] for x in R]
    raise NoDemostrable("no sale un elemento primitivo libre de cuadrados")  # pragma: no cover


def compuesto_irreducible(polis) -> tuple:
    """¿Tiene ℚ(β_1, …, β_k) grado Π gr m_i? (`polis`: mínimos racionales, de
    mayor a menor). Equivale a que cada m_i sea irreducible sobre el cuerpo
    de los anteriores, en cualquier orden. `(True, None)`, `(False, factor del
    polinomio del primitivo)` o `NoDemostrable`."""
    polis = [list(reversed([Fraction(c) for c in p])) for p in polis]
    total = 1
    for p in polis:
        total *= len(p) - 1
    if total > GRADO_MAXIMO:
        raise NoDemostrable(f"grado del compuesto {total} > {GRADO_MAXIMO}")
    M = [x / polis[0][-1] for x in polis[0]]
    for m in polis[1:]:
        M = _primitivo_de_dos(M, [x / m[-1] for x in m])
    return irreducible_q(tuple(reversed(M)))
