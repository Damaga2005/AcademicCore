# SPDX-License-Identifier: MIT
"""CI-9 (gate CI9-53): cotas rigurosas de los ceros de det de la matriz de Hill truncada.

El espectro completo de Floquet (CI9-51, `_Floquet.espectro`) sale de Aberth
en coma flotante; su completitud se comprueba con un cociente, pero no hay
cotas. Aquí se **encierran** todos los ceros de

    P(λ) = Π_k det A(λ + jkω) · det(I − D(λ)·T)  (= det de la matriz de Hill)

con aritmética de bolas complejas en Decimal:

1. **Bolas.** Cada número es `(re, im, radio)`. Las operaciones de Decimal
   (+, −, ×, ÷) redondean correctamente: el error de cada una es ≤ ½ ulp,
   y se acota con `u = 10^{1−p}` veces la suma de los módulos que entran.
   Los radios se calculan redondeando hacia +∞ (y los denominadores hacia
   −∞). `P(λ)` se evalúa con LU de pivote parcial en bolas; si un pivote
   contiene el cero, falla cerrado.
2. **Grado.** `P = det(𝒢 + λ·𝒞)` con `𝒞 = I ⊗ C`: `grado ≤ rango(𝒞) =
   (2K + 1)·rango(C)`, con el rango de `C` exacto (fracciones). El
   coeficiente de `λ^N` sale por diferencias divididas en `N + 1` nodos
   exactos (exacto si el grado no pasa de `N`); si su bola no contiene el
   cero, el grado es `N`.
3. **Inclusión** (Gerschgorin sobre la matriz de Weierstrass): con
   aproximaciones distintas `zᵢ` (las de Aberth) y
   `Wᵢ = P(zᵢ)/(c_N·Π_{j≠i}(zᵢ − zⱼ))`, `P/c_N` es el polinomio
   característico de `diag(z) − W·1ᵀ`; sus ceros están en la unión de los
   discos de centro `zᵢ − Wᵢ` y radio `(N − 1)·|Wᵢ|`, y cada componente
   conexa de `k` discos contiene exactamente `k` ceros.

**Qué es riguroso y qué no.** Lo riguroso es la posición de los ceros de
`P` para las matrices **tal como están guardadas** (las `G`, `C` del MNA en
Decimal, `q`, `r`, `1/β`, los coeficientes de Fourier `gₙ` de la órbita y
`ω`, todos tomados como exactos). No lo es: la truncación a `K` armónicos,
el error de la órbita del balance (Newton en Decimal), el redondeo al
guardar `1/R` o `gₙ`, ni la relación de esos ceros con los exponentes de
Floquet del circuito sin truncar.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, Context, Decimal
from fractions import Fraction

from academic_core.domain.engineering.math.trig import decimal_cos, decimal_sin, decimal_pi

__all__ = ["CotasEspectro", "cotas_espectro"]

_PREC = 60


class _Aritmetica:
    """Bolas complejas `(re, im, r)` con precisión `p` (Decimal)."""

    def __init__(self, prec: int = _PREC):
        self.c = Context(prec=prec, rounding=ROUND_HALF_EVEN)
        self.up = Context(prec=prec, rounding=ROUND_CEILING)
        self.dn = Context(prec=prec, rounding=ROUND_FLOOR)
        self.u = Decimal(10) ** (1 - prec)
        # Restas exactas de números de `prec` cifras (comparaciones de discos).
        self.exacta = Context(prec=4 * prec + 200)
        self.cero = (Decimal(0), Decimal(0), Decimal(0))
        self.uno = (Decimal(1), Decimal(0), Decimal(0))

    def exacto(self, re: Decimal, im: Decimal = Decimal(0)) -> tuple:
        """Bola de un número dado (exacta si cabe en la precisión)."""
        c, up = self.c, self.up
        re2, im2 = c.plus(re), c.plus(im)
        r = Decimal(0)
        if re2 != re or im2 != im:
            # Cota del redondeo de entrada (no se espera: las entradas tienen 50 cifras).
            r = up.multiply(self.u, up.add(re.copy_abs(), im.copy_abs()))
        return (re2, im2, r)

    def _mag(self, a: tuple) -> Decimal:
        """Cota superior de |centro|: |re| + |im|."""
        return self.up.add(a[0].copy_abs(), a[1].copy_abs())

    def mas(self, a: tuple, b: tuple) -> tuple:
        c, up = self.c, self.up
        re, im = c.add(a[0], b[0]), c.add(a[1], b[1])
        r = up.add(up.add(a[2], b[2]), up.multiply(self.u, up.add(re.copy_abs(), im.copy_abs())))
        return (re, im, r)

    def menos(self, a: tuple, b: tuple) -> tuple:
        return self.mas(a, (b[0].copy_negate(), b[1].copy_negate(), b[2]))

    def por(self, a: tuple, b: tuple) -> tuple:
        c, up = self.c, self.up
        re = c.subtract(c.multiply(a[0], b[0]), c.multiply(a[1], b[1]))
        im = c.add(c.multiply(a[0], b[1]), c.multiply(a[1], b[0]))
        ma, mb = self._mag(a), self._mag(b)
        r = up.add(up.add(up.multiply(ma, b[2]), up.multiply(a[2], mb)),
                   up.multiply(a[2], b[2]))
        r = up.add(r, up.multiply(up.multiply(2, self.u), up.multiply(ma, mb)))
        return (re, im, r)

    def inversa(self, a: tuple) -> tuple | None:
        """1/a; `None` si la bola puede contener el cero."""
        c, up, dn = self.c, self.up, self.dn
        cota = max(a[0].copy_abs(), a[1].copy_abs())          # ≤ |centro|
        if a[2] >= cota:
            return None
        den = c.add(c.multiply(a[0], a[0]), c.multiply(a[1], a[1]))
        re, im = c.divide(a[0], den), c.divide(a[1].copy_negate(), den)
        hueco = dn.subtract(cota, a[2])
        r = up.divide(a[2], dn.multiply(cota, hueco))
        r = up.add(r, up.divide(up.multiply(8, self.u), cota))
        return (re, im, r)

    def entre(self, a: tuple, b: tuple) -> tuple | None:
        inv = self.inversa(b)
        return None if inv is None else self.por(a, inv)

    def contiene_cero(self, a: tuple) -> bool:
        return a[2] >= max(a[0].copy_abs(), a[1].copy_abs())

    def det(self, m: list) -> tuple | None:
        """Determinante por LU con pivote parcial (por el centro); `None` si
        algún pivote puede ser cero."""
        n = len(m)
        a = [fila[:] for fila in m]
        d = self.uno
        for k in range(n):
            piv = max(range(k, n), key=lambda i: abs(a[i][k][0]) + abs(a[i][k][1]))
            if piv != k:
                a[k], a[piv] = a[piv], a[k]
                d = (d[0].copy_negate(), d[1].copy_negate(), d[2])
            inv = self.inversa(a[k][k])
            if inv is None:
                return None
            d = self.por(d, a[k][k])
            for i in range(k + 1, n):
                if a[i][k][0] == 0 and a[i][k][1] == 0 and a[i][k][2] == 0:
                    continue
                f = self.por(a[i][k], inv)
                fila_i, fila_k = a[i], a[k]
                for j in range(k + 1, n):
                    fila_i[j] = self.menos(fila_i[j], self.por(f, fila_k[j]))
        return d

    def resuelve(self, m: list, b: list) -> tuple:
        """(det, x) de m·x = b; (None, None) si un pivote puede ser cero."""
        n = len(m)
        a = [fila[:] + [b[i]] for i, fila in enumerate(m)]
        d = self.uno
        for k in range(n):
            piv = max(range(k, n), key=lambda i: abs(a[i][k][0]) + abs(a[i][k][1]))
            if piv != k:
                a[k], a[piv] = a[piv], a[k]
                d = (d[0].copy_negate(), d[1].copy_negate(), d[2])
            inv = self.inversa(a[k][k])
            if inv is None:
                return None, None
            d = self.por(d, a[k][k])
            for i in range(k + 1, n):
                if a[i][k][0] == 0 and a[i][k][1] == 0 and a[i][k][2] == 0:
                    continue
                f = self.por(a[i][k], inv)
                fila_i, fila_k = a[i], a[k]
                for j in range(k + 1, n + 1):
                    fila_i[j] = self.menos(fila_i[j], self.por(f, fila_k[j]))
        x = [self.cero] * n
        for i in range(n - 1, -1, -1):
            acc = a[i][n]
            for j in range(i + 1, n):
                acc = self.menos(acc, self.por(a[i][j], x[j]))
            x[i] = self.entre(acc, a[i][i])
            if x[i] is None:
                return None, None
        return d, x


def _rango_exacto(m: list) -> int:
    """Rango de una matriz de Decimal, en fracciones (exacto)."""
    a = [[Fraction(v) for v in fila] for fila in m]
    filas, cols = len(a), len(a[0]) if a else 0
    rango = 0
    for col in range(cols):
        piv = next((i for i in range(rango, filas) if a[i][col] != 0), None)
        if piv is None:
            continue
        a[rango], a[piv] = a[piv], a[rango]
        for i in range(filas):
            if i != rango and a[i][col] != 0:
                f = a[i][col] / a[rango][col]
                a[i] = [x - f * y for x, y in zip(a[i], a[rango])]
        rango += 1
    return rango


@dataclass(frozen=True)
class CotasEspectro:
    """Encierro riguroso de los ceros de `P` (ver el módulo)."""

    valido: bool                    # False: falla cerrado (motivo en `motivo`)
    motivo: str
    grado: int                      # N = (2K + 1)·rango(C)
    coef_principal: tuple           # bola de c_N (re, im, radio)
    discos: tuple                   # (centro complejo Decimal (re, im), radio Decimal)
    componentes: tuple              # (índices de los discos, k ceros, clase)
    w: Decimal

    def central(self) -> tuple:
        """Componentes con algún disco que toca la banda central |Im λ| ≤ ω/2."""
        ex = Context(prec=4 * _PREC + 200)
        mitad = ex.divide(self.w, 2)
        out = []
        for comp in self.componentes:
            if any(ex.subtract(self.discos[i][0][1].copy_abs(), self.discos[i][1]) <= mitad
                   for i in comp[0]):
                out.append(comp)
        return tuple(out)


def _clase(discos: list, idx: list) -> str:
    """«estable» si toda la componente está en Re < 0, «inestable» si en Re > 0;
    si no, «indeciso» (cruza o toca el eje imaginario). Con redondeo dirigido:
    el borde derecho hacia +∞ y el izquierdo hacia −∞."""
    up = Context(prec=_PREC, rounding=ROUND_CEILING)
    dn = Context(prec=_PREC, rounding=ROUND_FLOOR)
    if all(up.add(discos[i][0][0], discos[i][1]) < 0 for i in idx):
        return "estable"
    if all(dn.subtract(discos[i][0][0], discos[i][1]) > 0 for i in idx):
        return "inestable"
    return "indeciso"


def cotas_espectro(fl, raices: tuple, prec: int = _PREC) -> CotasEspectro:
    """Discos que encierran todos los ceros de `P` para el `_Floquet` `fl`,
    con las aproximaciones `raices` (complex, p. ej. las de `fl.espectro()`).

    Falla cerrado (`valido = False`) si el grado no se certifica, si alguna
    evaluación tiene un pivote que puede ser cero, si hay aproximaciones
    repetidas o si `len(raices)` no es el grado."""
    ar = _Aritmetica(prec)
    nb = fl.nb
    red = nb.red
    n = red.n
    k_ = fl.k
    w = fl.w
    L = 2 * k_ + 1
    rango = _rango_exacto(red.cap)
    grado = L * rango
    vacio = CotasEspectro(False, "", grado, (), (), (), w)
    if len(raices) != grado:
        return CotasEspectro(False, f"{len(raices)} aproximaciones para grado ≤ {grado}",
                             grado, (), (), (), w)
    gb = [[ar.exacto(v) for v in fila] for fila in red.g]
    cb = [[ar.exacto(v) for v in fila] for fila in red.cap]
    q = [Decimal(0)] * n
    r = [Decimal(0)] * n
    i_c, i_b, i_e = red._i("c"), red._i(nb.base), red._i(nb.emisor)
    ex = ar.exacta                                   # sumas exactas: q y r son los guardados
    for nudo, peso in ((i_c, Decimal(1)), (i_e, Decimal(-1)), (i_b, nb.inv_b),
                       (i_e, nb.inv_b.copy_negate())):
        if nudo is not None:
            q[nudo] = ex.add(q[nudo], peso)
    for nudo, peso in ((i_b, Decimal(1)), (i_e, Decimal(-1))):
        if nudo is not None:
            r[nudo] = ex.add(r[nudo], peso)
    menos_q = [ar.exacto(v.copy_negate()) for v in q]
    rb = [ar.exacto(v) for v in r]
    gn = {m_: ar.exacto(z.re, z.im) for m_, z in fl.g.items()}
    wb = ar.exacto(w)

    def p(lam: tuple) -> tuple | None:
        total = ar.uno
        hs = []
        for k in range(-k_, k_ + 1):
            s_ = ar.mas(lam, ar.por((Decimal(0), Decimal(k), Decimal(0)), wb))
            a = [[ar.mas(gb[i][j], ar.por(s_, cb[i][j])) if red.cap[i][j] != 0 else gb[i][j]
                  for j in range(n)] for i in range(n)]
            d, x = ar.resuelve(a, menos_q)
            if d is None:
                return None
            h = ar.cero
            for i in range(n):
                if r[i] != 0:
                    h = ar.mas(h, ar.por(rb[i], x[i]))
            hs.append(h)
            total = ar.por(total, d)
        mm = [[ar.menos(ar.uno if i == j else ar.cero, ar.por(hs[i], gn[i - j]))
               for j in range(L)] for i in range(L)]
        d = ar.det(mm)
        return None if d is None else ar.por(total, d)

    # 1. Coeficiente principal por diferencias divididas en N + 1 nodos exactos.
    # Fuera de todos los ceros (2·máx|zᵢ|): ahí manda c_N·λ^N y las diferencias
    # divididas no cancelan (con rbb pequeña hay ceros cerca de −1/(rbb·Cπ)).
    radio = max(Decimal(repr(0.83 * (k_ + 1.5))) * w,
                Decimal(repr(2 * max(abs(z) for z in raices))))
    dos_pi = 2 * decimal_pi()
    nodos = []
    for j in range(grado + 1):
        ang = dos_pi * j / (grado + 1) + Decimal("0.123")
        nodos.append((ar.c.plus(radio * decimal_cos(ang)), ar.c.plus(radio * decimal_sin(ang)),
                      Decimal(0)))
    valores = []
    for z in nodos:
        v = p(z)
        if v is None:
            return CotasEspectro(False, "un pivote puede ser cero en un nodo del coeficiente",
                                 grado, (), (), (), w)
        valores.append(v)
    c_n = ar.cero
    for j, z in enumerate(nodos):
        den = ar.uno
        for i, y in enumerate(nodos):
            if i != j:
                den = ar.por(den, ar.menos(z, y))
        t = ar.entre(valores[j], den)
        if t is None:
            return vacio
        c_n = ar.mas(c_n, t)
    if ar.contiene_cero(c_n):
        return CotasEspectro(False, f"el coeficiente de λ^{grado} puede ser cero: grado no "
                             "certificado", grado, c_n, (), (), w)
    return _discos_de_weierstrass(ar, p, c_n, grado, raices, w)


def _discos_de_weierstrass(ar: "_Aritmetica", p, c_n: tuple, grado: int, raices: tuple,
                           w: Decimal) -> CotasEspectro:
    """Discos de Gerschgorin sobre la matriz de Weierstrass para el polinomio `p` (evaluador
    en bolas), de grado exacto `grado` y coeficiente principal `c_n` (una bola sin el cero)."""
    # Correcciones de Weierstrass y discos de Gerschgorin.
    zs = [ar.exacto(Decimal(repr(z.real)), Decimal(repr(z.imag))) for z in raices]
    discos = []
    for i, z in enumerate(zs):
        v = p(z)
        if v is None:
            return CotasEspectro(False, f"un pivote puede ser cero en la aproximación {i}",
                                 grado, c_n, (), (), w)
        den = c_n
        for j, y in enumerate(zs):
            if j != i:
                den = ar.por(den, ar.menos(z, y))
        wi = ar.entre(v, den)
        if wi is None:
            return CotasEspectro(False, f"aproximaciones repetidas o un producto que puede "
                                 f"ser cero (raíz {i})", grado, c_n, (), (), w)
        centro = ar.menos(z, wi)
        mod_w = ar.up.add(ar.up.add(wi[0].copy_abs(), wi[1].copy_abs()), wi[2])   # ≥ |Wᵢ|
        rad = ar.up.add(ar.up.multiply(grado - 1, mod_w), centro[2])
        discos.append(((centro[0], centro[1]), rad))
    # 3. Componentes conexas (discos que se cortan).
    padre = list(range(grado))

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i
    # Restas exactas; |d|² hacia −∞ y (rᵢ + rⱼ)² hacia +∞: dos discos que
    # puedan cortarse se unen siempre (unir de más es conservador).
    ex = ar.exacta
    izq = [ex.subtract(discos[i][0][0], discos[i][1]) for i in range(grado)]
    der = [ex.add(discos[i][0][0], discos[i][1]) for i in range(grado)]
    orden = sorted(range(grado), key=lambda i: izq[i])
    for a_ in range(grado):
        i = orden[a_]
        (xi, yi), ri = discos[i]
        for b_ in range(a_ + 1, grado):
            j = orden[b_]
            (xj, yj), rj = discos[j]
            if izq[j] > der[i]:
                break
            dx, dy = ex.subtract(xi, xj), ex.subtract(yi, yj)
            if ar.dn.add(ar.dn.multiply(dx, dx), ar.dn.multiply(dy, dy)) <= \
                    ar.up.multiply(ar.up.add(ri, rj), ar.up.add(ri, rj)):
                padre[raiz(i)] = raiz(j)
    grupos: dict = {}
    for i in range(grado):
        grupos.setdefault(raiz(i), []).append(i)
    componentes = tuple((tuple(idx), len(idx), _clase(discos, idx)) for idx in grupos.values())
    return CotasEspectro(True, "", grado, c_n, tuple(discos), componentes, w)


def discos_complejos(cotas: CotasEspectro) -> list:
    """(centro complex, radio float) para mostrar o comparar (no riguroso)."""
    return [(complex(float(c[0]), float(c[1])), float(r)) for c, r in cotas.discos]

