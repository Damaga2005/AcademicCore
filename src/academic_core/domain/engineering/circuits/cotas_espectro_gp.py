# SPDX-License-Identifier: MIT
"""CI-9 (gate CI9-54): cotas rigurosas de los ceros de la matriz de Hill del motor de Gummel–Poon.

El espectro del GP (`osciladores_rf_gp._FloquetGP.espectro`) sale de Aberth en
coma flotante. Aquí se encierran los ceros de

    P(λ) = Π_k det A(λ + jkω) · det(I − M(λ))

para las matrices **tal como están guardadas**, con otro camino que el de
`cotas_espectro` (el del Floquet de parásitos constantes), porque `P` del GP no
es `det(𝒢 + λ𝒞)` de un pencil de esa forma:

1. **`P` es un polinomio de grado ≤ D = n·L + g·L** (L = 2K + 1 armónicos, n nudos
   del MNA, g = 1 o 2 puertas). `I − M` es el complemento de Schur de

       Ĥ(λ) = [[A_blk(λ), E·J(λ)], [Pᵀ, I + V(λ)]]

   con `A_blk`, `J` (`Tg`, `Tgb + S·Tcbe`, `S·Tcbc`) y `V` (`T_rgb + Tr·S·Tc`)
   afines en λ (`S = diag(λ + jkω)`); `det Ĥ = Π det A · det(I − M)`. Es un pencil
   de dimensión D, luego el grado no pasa de D (la pruebas lo comprueban
   también numéricamente, 10⁻¹³, y con un nodo de control exacto).
2. **`P` exacto.** Las matrices guardadas son decimales: se evalúa `P` en
   fracciones (números complejos racionales, sin redondeo) en D + 1 nodos racionales
   distintos y se interpola (diferencias divididas exactas): los coeficientes son
   **exactos** y el grado es el del último coeficiente no nulo (sin diferencias
   divididas en bolas ni «coeficiente que no contiene el cero»). Un nodo de
   control más debe reproducirse exactamente con la interpolación.
3. **Inclusión.** Los discos de Gerschgorin sobre la matriz de Weierstrass de
   `cotas_espectro` (`_discos_de_weierstrass`), con `P` evaluado por Horner en
   bolas sobre los coeficientes exactos.

**Qué es riguroso y qué no.** Lo mismo que en `cotas_espectro`: la posición de los
ceros de `P` para las matrices guardadas (los `gₙ`, `C_be`, `C_bc`, `R`, `R·g/β`
de la órbita y `G`, `C`, `ω` del MNA, tomados como exactos). **No**: la truncación
a K armónicos, el error de la órbita del balance, el redondeo al guardar esos
coeficientes, ni la relación de esos ceros con los exponentes del circuito sin
truncar. En la banda de borde (|Im λ| ≈ Kω) hay ceros de la truncación (p. ej. con
Re > 0) que no son exponentes de Floquet.

Coste: D + 1 evaluaciones exactas (segundos cada una con K pequeño; minutos con K = 6).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from .cotas_espectro import CotasEspectro, _Aritmetica, _discos_de_weierstrass

__all__ = ["cotas_espectro_gp", "polinomio_exacto_gp"]

_PREC = 60


class _Q:
    """Complejo racional exacto."""

    __slots__ = ("re", "im")

    def __init__(self, re, im=Fraction(0)):
        self.re, self.im = Fraction(re), Fraction(im)

    def __add__(a, b):
        return _Q(a.re + b.re, a.im + b.im)

    def __sub__(a, b):
        return _Q(a.re - b.re, a.im - b.im)

    def __mul__(a, b):
        return _Q(a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re)

    def inv(a):
        d = a.re * a.re + a.im * a.im
        return _Q(a.re / d, -a.im / d)

    def es_cero(a) -> bool:
        return a.re == 0 and a.im == 0


_CERO, _UNO = _Q(0), _Q(1)


def _gauss(m: list, rhs: list | None = None):
    """`(det, soluciones)` de `m` (lista de filas de `_Q`) por Gauss exacto; `rhs`: lista de
    columnas (cada una de longitud n). `det = 0` y `None` si es singular."""
    n = len(m)
    a = [fila[:] + ([c[i] for c in rhs] if rhs else []) for i, fila in enumerate(m)]
    det = _UNO
    for k in range(n):
        piv = next((i for i in range(k, n) if not a[i][k].es_cero()), None)
        if piv is None:
            return _CERO, None
        if piv != k:
            a[k], a[piv] = a[piv], a[k]
            det = _Q(-det.re, -det.im)
        det = det * a[k][k]
        inv = a[k][k].inv()
        for i in range(k + 1, n):
            if a[i][k].es_cero():
                continue
            f = a[i][k] * inv
            for j in range(k + 1, len(a[i])):
                a[i][j] = a[i][j] - f * a[k][j]
    if not rhs:
        return det, None
    xs = []
    for r in range(len(rhs)):
        x = [_CERO] * n
        for i in range(n - 1, -1, -1):
            acc = a[i][n + r]
            for j in range(i + 1, n):
                acc = acc - a[i][j] * x[j]
            x[i] = acc * a[i][i].inv()
        xs.append(x)
    return det, xs


def _datos(fl) -> dict:
    """Matrices guardadas del `_FloquetGP`, en fracciones exactas."""
    nb = fl.nb
    red = nb.red
    n = red.n
    e = nb.emisor
    iny = []
    for desde, hacia in (("c", e), ("b", e), ("b", "c")):
        v = [0] * n
        i, j = red._i(desde), red._i(hacia)
        if i is not None:
            v[i] -= 1
        if j is not None:
            v[j] += 1
        iny.append(v)
    sal = []
    for a, b in (("b", e), ("b", "c")):
        v = [0] * n
        i, j = red._i(a), red._i(b)
        if i is not None:
            v[i] += 1
        if j is not None:
            v[j] -= 1
        sal.append(v)
    return dict(
        n=n, k=fl.k, w=Fraction(fl.w), con_bc=fl.con_bc, con_rb=fl.con_rb,
        g=[[Fraction(z) for z in fila] for fila in red.g],
        cap=[[Fraction(z) for z in fila] for fila in red.cap],
        iny=iny, sal=sal,
        c={nombre: {m_: _Q(Fraction(z.re), Fraction(z.im)) for m_, z in coef.items()}
           for nombre, coef in fl.c.items()})


def _p_exacto(d: dict, lam: _Q) -> _Q:
    """`P(λ) = Π det A(λ + jkω)·det(I − M(λ))` en fracciones."""
    from .osciladores_rf_gp import _hill
    n, k_ = d["n"], d["k"]
    s, zs, total = [], [], _UNO
    for k in range(-k_, k_ + 1):
        s_ = _Q(lam.re, lam.im + k * d["w"])
        a = [[_Q(d["g"][i][j]) + s_ * _Q(d["cap"][i][j]) for j in range(n)] for i in range(n)]
        rhs = [[_Q(v[i]) for i in range(n)] for v in d["iny"]]
        det, xs = _gauss(a, rhs)
        if xs is None:
            raise ValueError("A(s) singular en un nodo de interpolación")
        zs.append(tuple(tuple(sum((_Q(o[i]) * x[i] for i in range(n)), _CERO) for x in xs)
                        for o in d["sal"]))
        s.append(s_)
        total = total * det
    mm = _hill(d["c"], s, zs, k_, d["con_bc"], d["con_rb"], _UNO, _CERO)
    det, _ = _gauss(mm)
    return total * det


def _horner(coefs: list, z: _Q) -> _Q:
    acc = _CERO
    for c in reversed(coefs):
        acc = acc * z + c
    return acc


def polinomio_exacto_gp(fl) -> tuple:
    """`(coeficientes, grado)` de `P` exacto (lista de `_Q`, de λ⁰ a λ^D) para el
    `_FloquetGP` `fl`; el grado es el del último no nulo. Lanza `ValueError` si el nodo
    de control no se reproduce exactamente (el grado superaría D) o si `A(s)` es singular."""
    d = _datos(fl)
    L = 2 * d["k"] + 1
    dim = d["n"] * L + (2 if d["con_bc"] else 1) * L
    w = d["w"]
    # Re λ ≠ 0 siempre: con λ = −jkω, A(s) = G es singular (CB bloquea la continua).
    nodos = [_Q((Fraction(m - dim // 2, 7) + Fraction(1, 11)) * w, Fraction(m % 5 - 2, 3) * w)
             for m in range(dim + 2)]
    valores = [_p_exacto(d, z) for z in nodos]
    # El último nodo es de control: la interpolación con los dim + 1 primeros lo reproduce.
    x_c, v_c = nodos[-1], valores[-1]
    nodos, valores = nodos[:-1], valores[:-1]
    dd = valores[:]
    newton = [dd[0]]
    for j in range(1, dim + 1):
        dd = [(dd[i + 1] - dd[i]) * (nodos[i + j] - nodos[i]).inv() for i in range(len(dd) - 1)]
        newton.append(dd[0])
    poli = [_CERO] * (dim + 1)
    base = [_UNO]
    for j in range(dim + 1):
        for i, c in enumerate(base):
            poli[i] = poli[i] + newton[j] * c
        nuevo = [_CERO] * (len(base) + 1)
        for i, c in enumerate(base):
            nuevo[i + 1] = nuevo[i + 1] + c
            nuevo[i] = nuevo[i] - c * nodos[j]
        base = nuevo
    r = _horner(poli, x_c) - v_c
    if not r.es_cero():
        raise ValueError("el nodo de control no se reproduce: el grado de P supera D")
    grado = max((i for i, c in enumerate(poli) if not c.es_cero()), default=-1)
    return tuple(poli[:grado + 1]), grado


def _bola(ar: _Aritmetica, f: Fraction) -> tuple:
    """Bola `(valor, 0, radio)` que contiene a la fracción `f` (redondeo a `prec` cifras)."""
    c, up = ar.c, ar.up
    v = c.divide(Decimal(f.numerator), Decimal(f.denominator))
    return v, up.multiply(ar.u, v.copy_abs())


def _bola_compleja(ar: _Aritmetica, q: _Q) -> tuple:
    re, r1 = _bola(ar, q.re)
    im, r2 = _bola(ar, q.im)
    return (re, im, ar.up.add(r1, r2))


def cotas_espectro_gp(fl, raices: tuple, prec: int = _PREC) -> CotasEspectro:
    """Discos que encierran todos los ceros de `P` (ver el módulo) para el `_FloquetGP`
    `fl`, con las aproximaciones `raices` (complex, p. ej. `fl.espectro(...).raices`).

    Falla cerrado (`valido = False`) si hay aproximaciones repetidas o un producto que
    puede ser cero, o si `len(raices)` no es el grado exacto de `P`."""
    ar = _Aritmetica(prec)
    coefs, grado = polinomio_exacto_gp(fl)
    w = fl.w
    if len(raices) != grado:
        return CotasEspectro(False, f"{len(raices)} aproximaciones para grado exacto {grado}",
                             grado, (), (), (), w)
    bolas = [_bola_compleja(ar, c) for c in coefs]

    def p(lam: tuple) -> tuple:
        acc = ar.cero
        for c in reversed(bolas):
            acc = ar.mas(ar.por(acc, lam), c)
        return acc

    return _discos_de_weierstrass(ar, p, bolas[-1], grado, raices, w)
