# SPDX-License-Identifier: MIT
"""CI-2 (L8): antitransformada exacta como **suma sobre las raíces** de un factor.

`laplace.fracciones_parciales` da cada raíz racional y cada cuadrática racional
en forma cerrada. Un factor `P` de grado ≥ 3 sin raíces racionales ni factores
cuadráticos racionales no tiene raíces que se escriban con racionales y una
raíz cuadrada, pero la antitransformada **sí** tiene forma exacta:

    L⁻¹{ parte de N/D en las raíces de P }(t)
        = Σ_{r: P(r) = 0}  e^{r·t} · Σ_{j=1..m} c_j(r) · t^{j−1}/(j−1)!

donde `m` es la multiplicidad de `P` en `D` y cada `c_j` es un **polinomio en
`r`** de grado < gr P cuyos coeficientes están en el cuerpo de los de N y D
(racionales, si lo son). Los `c_j` son los coeficientes de Laurent de `N/D` en
una raíz genérica, calculados en el anillo `K[r]/(P)`:

    D(s) = (s − r)^m · G_r(s),  G_r = E · (P/(s − r))^m,  E = D/P^m
    N(s)/G_r(s) = Σ_i a_i(r)·(s − r)^i   (serie de Taylor en el anillo)
    c_j = a_{m−j}

Los coeficientes de Taylor de un polinomio `A` en `r` son `A^{(i)}(r)/i!`, y los
de `P/(s − r)` son `P^{(i+1)}(r)/(i+1)!`: polinomios en `r` reducidos módulo `P`.
El único inverso que hace falta, el de `E(r)·P′(r)^m`, existe porque `P` es
libre de cuadrados y primo con `E` (no hace falta que sea irreducible).

Lo que es exacto y lo que no:

* **exacta** la fórmula: `P` y los `c_j`, con coeficientes exactos;
* **numérica** la evaluación en un `t`: hacen falta las raíces de `P`, que se
  hallan por Aberth y se **certifican** (discos de Smith disjuntos, 10⁻⁵⁵
  relativo; la precisión se dobla desde 70 cifras hasta que salen); además los
  modos guardados tienen que dar `x^{(k)}(0⁺) = h_k` para todo k < grado, con
  los `h_k` exactos. Con eso, `evalua` da el valor a la precisión del motor
  (50 cifras), igual que un `e^{−t}` exacto se evalúa en decimales; con `P` y
  los `c_j` racionales, `cota_error(t)` da una **cota demostrada** del error
  (encierro por aritmética de bolas con discos de Smith exactos,
  `laplace_certifica`; con π o algebraicos en los coeficientes, None). Con raíces
  casi múltiples los coeficientes se inflan y se cancelan: se miden las cifras
  que se pierden (`guarda`: el mayor |c| frente a la escala natural del bloque,
  `max |x^{(k)}(0⁺)|`), los modos se guardan con esas cifras de más y `evalua`
  suma con ellas. Los modos sueltos (`modos_complejos`, que usa el buscador de
  cruces) van a 50 cifras: con más de 20 cifras de cancelación no se dan
  (`InvarianteRota`), porque sumados perderían esas cifras.

Comprobación propia (falla cerrado, `InvarianteRota`), por un camino distinto
del que calcula los `c_j`: `Σ_r g(r)/(s − r) = ((g·P′) mod P)/P` (identidad de
la traza), derivada j − 1 veces, recompone el bloque como función racional
`B_n/P^m`; se exige que `P^m` divida exacto a `N − B_n·E`.

Coeficientes que no son racionales (la `ω = 100π` que antes se rehusaba): los
polinomios pueden llevar constantes exactas:

* `PI`: π como símbolo trascendente (`RacPi`, el cuerpo de las fracciones
  racionales en π sobre el cuerpo de abajo);
* `raiz_real(m, cerca)`, `raiz_cuadrada(n)`, `raiz_n(n, k)`: un irracional
  algebraico real, raíz de `m` (`Alg`, el cociente `K[x]/(m)`); se pueden
  combinar varios (el creado después va por encima del creado antes) y con π.

Con ellas no se factoriza nada: Yun (libre de cuadrados, exacto en cualquier
cuerpo de característica 0) y la suma sobre raíces de cada factor.

Límites, dichos aquí y no descubiertos después:

* `raiz_real` exige `m` con coeficientes **racionales** y **demuestra** que es
  irreducible sobre ℚ al crear la constante (`laplace_certifica.irreducible_q`);
  al combinar constantes de extensiones distintas demuestra que el compuesto
  tiene grado Π gr m (`compuesto_irreducible`), y si no (√2 junto a √8) se
  rehúsa. Con eso `K[x]/(m)` es un cuerpo y la igualdad es exacta (antes era
  una heurística numérica con umbral 10⁻⁴⁵, que se ha quitado). Topes: grado
  del compuesto ≤ 32 y 200 000 subconjuntos de raíces; por encima, o con `m`
  de coeficientes no racionales, se rehúsa (no demostrable, no «falso»).
* la raíz de `m` es aquella a la que converge Newton desde `cerca`, y se
  certifica solo que hay un cambio de signo de `m` a ±10⁻ᵖ de ella.
* otras trascendentes (e, ln 2) no tienen símbolo: no entran exactas.
* `modos`/`evalua` toman por real una raíz con parte imaginaria numérica
  < 10⁻⁴⁵; `cota_error` no se fía de eso (decide real o par conjugado por los
  discos exactos), así que el error de una clasificación equivocada queda
  cubierto por la cota (que acota el error real, venga de donde venga).
"""

from __future__ import annotations

import itertools
from decimal import ROUND_CEILING, Context, Decimal, getcontext, localcontext
from fractions import Fraction
from math import factorial

from academic_core.domain.circuits.circuits import laplace_certifica as _cert
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota

__all__ = ["PI", "Alg", "RacPi", "BloqueRaices", "bloque_raices",
           "inversa_por_raices", "raiz_real", "raiz_cuadrada", "raiz_n",
           "es_constante", "valor_numerico"]

_CERO = Fraction(0)
_UNO = Fraction(1)

#: cifras de las raíces guardadas y umbral con el que dos precisiones coinciden
_CIFRAS_MODO = 60
_DIGITOS_MODO = 55
#: cancelación (cifras) a partir de la cual los modos a 50 cifras no se dan
GUARDA_MAXIMA = 20
_PREC_INICIAL = 70
_PREC_TOPE = 2240
#: una parte imaginaria por debajo de esto (relativo) es de una raíz real
_TOL_REAL = Decimal("1e-45")
#: conjuntos de extensiones (por `orden`) cuyo compuesto tiene grado completo
_COMPUESTOS_OK: set = set()


# --------------------------------------------------------------------------- #
# Polinomios sobre un cuerpo cualquiera (tuplas de mayor a menor grado)
# --------------------------------------------------------------------------- #
def p_limpia(coefs) -> tuple:
    coefs = list(coefs)
    i = 0
    while i < len(coefs) - 1 and coefs[i] == 0:
        i += 1
    return tuple(coefs[i:]) if coefs else (_CERO,)


def p_cero(p) -> bool:
    return len(p) == 1 and p[0] == 0


def p_grado(p) -> int:
    return len(p) - 1


def p_suma(a, b) -> tuple:
    n = max(len(a), len(b))
    a = (_CERO,) * (n - len(a)) + tuple(a)
    b = (_CERO,) * (n - len(b)) + tuple(b)
    return p_limpia([x + y for x, y in zip(a, b)])


def p_esc(p, k) -> tuple:
    return p_limpia([x * k for x in p])


def p_resta(a, b) -> tuple:
    return p_suma(a, p_esc(b, -1))


def p_mul(a, b) -> tuple:
    out = [_CERO] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x == 0:
            continue
        for j, y in enumerate(b):
            out[i + j] = out[i + j] + x * y
    return p_limpia(out)


def p_divmod(num, den) -> tuple:
    num, den = p_limpia(num), p_limpia(den)
    if p_cero(den):
        raise EntradaInvalida("división por polinomio nulo")
    resto = list(num)
    coc = [_CERO] * max(0, len(num) - len(den) + 1)
    lc = den[0]
    for i in range(len(coc)):
        if resto[i] == 0:
            continue
        q = resto[i] / lc
        coc[i] = q
        for j in range(len(den)):
            resto[i + j] = resto[i + j] - q * den[j]
    return p_limpia(coc or [_CERO]), p_limpia(resto[len(coc):] or [_CERO])


def p_deriv(p) -> tuple:
    n = p_grado(p)
    if n <= 0:
        return (_CERO,)
    return p_limpia([c * (n - i) for i, c in enumerate(p[:-1])])


def p_eval(p, x):
    acc = _CERO
    for c in p:
        acc = acc * x + c
    return acc


def p_monico(p) -> tuple:
    return tuple(c / p[0] for c in p)


def p_mcd(a, b) -> tuple:
    """Máximo común divisor mónico (Euclides exacto); mcd(0, 0) = 1."""
    a, b = p_limpia(a), p_limpia(b)
    while not p_cero(b):
        a, b = b, p_divmod(a, b)[1]
    if p_cero(a):
        return (_UNO,)
    return p_monico(a)


def p_potencia(p, n: int) -> tuple:
    out = (_UNO,)
    for _ in range(n):
        out = p_mul(out, p)
    return out


class _NoInvertible(Exception):
    pass


def p_inv_mod(a, m) -> tuple:
    """`b` con `a·b ≡ 1 (mod m)`; `_NoInvertible` si mcd(a, m) no es constante."""
    r0, r1 = p_limpia(m), p_divmod(a, m)[1]
    s0, s1 = (_CERO,), (_UNO,)
    while not p_cero(r1):
        q, r = p_divmod(r0, r1)
        r0, r1 = r1, r
        s0, s1 = s1, p_resta(s0, p_mul(q, s1))
    if p_grado(r0) > 0 or p_cero(r0):
        raise _NoInvertible
    return p_divmod(p_esc(s0, _UNO / r0[0]), m)[1]


def p_yun(p) -> list:
    """`p = lc·Π f_i^i`, cada `f_i` mónico, libre de cuadrados y primos entre sí."""
    p = p_limpia(p)
    if p_grado(p) <= 0:
        return []
    p = p_monico(p)
    dp = p_deriv(p)
    a = p_mcd(p, dp)
    b = p_divmod(p, a)[0]
    c = p_divmod(dp, a)[0]
    d = p_resta(c, p_deriv(b))
    out, i = [], 1
    while p_grado(b) > 0:
        a = p_mcd(b, d)
        if p_grado(a) > 0:
            out.append((a, i))
        b = p_divmod(b, a)[0]
        c = p_divmod(d, a)[0]
        d = p_resta(c, p_deriv(b))
        i += 1
    return out


# --------------------------------------------------------------------------- #
# Constantes exactas que no son racionales
# --------------------------------------------------------------------------- #
def _es_racional(x) -> bool:
    return isinstance(x, (int, Fraction)) and not isinstance(x, bool)


def es_constante(x) -> bool:
    """¿Es una de las constantes exactas no racionales de este módulo?"""
    return isinstance(x, (Alg, RacPi))


def valor_numerico(x, prec: int = 50) -> Decimal:
    """El valor real de un coeficiente (racional, `Alg` o `RacPi`) a `prec` cifras."""
    if isinstance(x, (Alg, RacPi)):
        return x.valor(prec)
    if isinstance(x, float):
        raise EntradaInvalida("un float no entra: Fraction, Decimal o una constante exacta")
    f = Fraction(x)
    with localcontext() as ctx:
        ctx.prec = prec
        return Decimal(f.numerator) / Decimal(f.denominator)


def _txt(x) -> str:
    return str(x)


def _poli_txt(p, var: str) -> str:
    """Polinomio como texto, de mayor a menor grado."""
    n = p_grado(p)
    partes = []
    for i, c in enumerate(p):
        if c == 0 and n > 0:
            continue
        g = n - i
        ct = _txt(c)
        if not _es_racional(c) or "/" in ct:
            ct = f"({ct})"
        if g == 0:
            partes.append(ct)
        else:
            v = var if g == 1 else f"{var}^{g}"
            partes.append(v if c == 1 else f"{ct}·{v}")
    return " + ".join(partes).replace("+ -", "− ") if partes else "0"


class _Extension:
    """`K(α)` con `α` la raíz real de `m` (mónico, sobre `K`) cerca de `cerca`."""

    _cuenta = itertools.count(1)

    def __init__(self, m, cerca, nombre: str):
        m = p_limpia(m)
        if p_grado(m) < 2:
            raise EntradaInvalida("el polinomio de un irracional es de grado ≥ 2")
        if any(isinstance(c, RacPi) for c in m):
            raise EntradaInvalida("π va por encima de los algebraicos: m sin π")
        if not all(_es_racional(c) for c in m):
            raise EntradaInvalida(
                f"{nombre}: m con coeficientes no racionales no entra: su "
                f"irreducibilidad no se demuestra (solo sobre ℚ)")
        self.m = p_monico(m)
        try:
            irred, factor = _cert.irreducible_q(self.m)
        except _cert.NoDemostrable as e:
            raise EntradaInvalida(
                f"{nombre}: no se demuestra que {_poli_txt(self.m, 'x')} sea "
                f"irreducible sobre ℚ ({e}); no entra") from None
        if not irred:
            raise EntradaInvalida(
                f"{nombre}: {_poli_txt(self.m, 'x')} no es irreducible sobre ℚ: "
                f"tiene el factor {_poli_txt(factor, 'x')}")
        self.orden = next(self._cuenta)
        #: extensiones con las que se ha combinado (su compuesto está demostrado)
        self.base: frozenset = frozenset()
        if isinstance(cerca, float):
            raise EntradaInvalida("`cerca` como float no entra: Decimal o Fraction")
        self.cerca = cerca if isinstance(cerca, Decimal) else valor_numerico(cerca, 40)
        self.nombre = nombre
        self._valores: dict = {}
        self.valor(_CIFRAS_MODO)            # falla ya si no hay raíz real ahí

    def valor(self, prec: int) -> Decimal:
        if prec in self._valores:
            return self._valores[prec]
        p = prec + 15
        with localcontext() as ctx:
            ctx.prec = p
            m = [valor_numerico(c, p) for c in self.m]
            dm = [c * (len(m) - 1 - i) for i, c in enumerate(m[:-1])]

            def ev(q, x):
                acc = Decimal(0)
                for c in q:
                    acc = acc * x + c
                return acc

            x = +self.cerca
            tol = Decimal(10) ** -(prec + 8)
            for _ in range(400):
                d = ev(dm, x)
                if d == 0:
                    raise EntradaInvalida(
                        f"{self.nombre}: Newton se para (derivada nula) desde {self.cerca}")
                paso = ev(m, x) / d
                x = x - paso
                if abs(paso) <= tol * max(Decimal(1), abs(x)):
                    break
            else:
                raise EntradaInvalida(
                    f"{self.nombre}: Newton no converge desde {self.cerca}: da un "
                    f"valor más cercano a la raíz")
            eps = Decimal(10) ** -prec * max(Decimal(1), abs(x))
            if ev(m, x - eps) * ev(m, x + eps) >= 0:
                raise EntradaInvalida(
                    f"{self.nombre}: sin cambio de signo en {x:.20g}: no es una raíz "
                    f"real simple del polinomio dado")
        with localcontext() as ctx:
            ctx.prec = prec
            x = +x
        self._valores[prec] = x
        return x


def _une(nueva: _Extension, vieja: _Extension) -> None:
    """Antes de meter un elemento de `vieja` como coeficiente de `nueva`:
    demuestra que el compuesto de todas las extensiones que quedan juntas tiene
    grado Π gr m (= cada m es irreducible sobre el cuerpo de las otras), por el
    polinomio de un elemento primitivo y su irreducibilidad sobre ℚ."""
    if vieja in nueva.base:
        return
    juntas = {nueva, vieja} | nueva.base | vieja.base
    clave = frozenset(e.orden for e in juntas)
    if clave not in _COMPUESTOS_OK:
        orden = sorted(juntas, key=lambda e: e.orden)
        nombres = ", ".join(e.nombre for e in orden)
        try:
            irred, _f = _cert.compuesto_irreducible([e.m for e in orden])
        except _cert.NoDemostrable as e:
            raise EntradaInvalida(
                f"no se demuestra que las constantes {nombres} sean independientes "
                f"({e}); no se combinan") from None
        if not irred:
            raise EntradaInvalida(
                f"las constantes {nombres} no son independientes (p. ej. √2 junto a "
                f"√8): el compuesto no tiene grado Π gr m")
        _COMPUESTOS_OK.add(clave)
    nueva.base = frozenset(juntas - {nueva})


class Alg:
    """Elemento de `K(α) = K[x]/(m)`: un polinomio en `α` de grado < gr m.

    Aritmética exacta con `+ − · /` y con racionales. Entre dos extensiones, la
    creada después contiene a la creada antes.
    """

    __slots__ = ("ext", "c")
    __hash__ = None

    def __init__(self, ext: _Extension, c):
        self.ext = ext
        self.c = p_divmod(p_limpia(c), ext.m)[1]

    # -- coerción ---------------------------------------------------------- #
    def _par(self, o):
        """`(a, b)` en la misma extensión (la creada después), o None si `o` es
        de π, que va por encima y opera con su método reflejado."""
        if isinstance(o, RacPi):
            return None
        if isinstance(o, Alg):
            if o.ext is self.ext:
                return self, o
            if o.ext.orden < self.ext.orden:
                _une(self.ext, o.ext)
                return self, Alg(self.ext, (o,))
            _une(o.ext, self.ext)
            return Alg(o.ext, (self,)), o
        if _es_racional(o) or isinstance(o, Decimal):
            return self, Alg(self.ext, (Fraction(o),))
        raise EntradaInvalida(
            f"{type(o).__name__} no opera con una constante exacta: Fraction o Decimal")

    def __add__(self, o):
        par = self._par(o)
        if par is None:
            return NotImplemented
        return Alg(par[0].ext, p_suma(par[0].c, par[1].c))

    __radd__ = __add__

    def __neg__(self):
        return Alg(self.ext, p_esc(self.c, -1))

    def __sub__(self, o):
        par = self._par(o)
        if par is None:
            return NotImplemented
        return Alg(par[0].ext, p_resta(par[0].c, par[1].c))

    def __rsub__(self, o):
        par = self._par(o)
        if par is None:
            return NotImplemented
        return Alg(par[0].ext, p_resta(par[1].c, par[0].c))

    def __mul__(self, o):
        par = self._par(o)
        if par is None:
            return NotImplemented
        return Alg(par[0].ext, p_mul(par[0].c, par[1].c))

    __rmul__ = __mul__

    def inverso(self) -> "Alg":
        if p_cero(self.c):
            raise EntradaInvalida("división por cero")
        try:
            return Alg(self.ext, p_inv_mod(self.c, self.ext.m))
        except _NoInvertible:
            raise InvarianteRota(
                f"{self.ext.nombre}: divisor de cero en un cuerpo cuya "
                f"irreducibilidad estaba demostrada") from None

    def __truediv__(self, o):
        par = self._par(o)
        if par is None:
            return NotImplemented
        return par[0] * par[1].inverso()

    def __rtruediv__(self, o):
        par = self._par(o)
        if par is None:
            return NotImplemented
        return par[1] * par[0].inverso()

    def __pow__(self, n):
        if not isinstance(n, int) or isinstance(n, bool):
            raise EntradaInvalida("exponente entero")
        base = self.inverso() if n < 0 else self
        out = Alg(self.ext, (_UNO,))
        for _ in range(abs(n)):
            out = out * base
        return out

    # -- cero e igualdad --------------------------------------------------- #
    def es_cero(self) -> bool:
        """Exacto: `m` es irreducible sobre ℚ y el compuesto con las
        extensiones de los coeficientes tiene grado completo (demostrado al
        crear y al combinar), así que `K[x]/(m)` es un cuerpo y un elemento
        es 0 si y solo si su resto módulo `m` es el polinomio nulo."""
        return p_cero(self.c)

    def __eq__(self, o):
        if isinstance(o, RacPi):
            return NotImplemented
        if not (isinstance(o, (Alg, Decimal)) or _es_racional(o)):
            return NotImplemented
        d = self - o
        return d.es_cero() if isinstance(d, Alg) else d == 0

    def __ne__(self, o):
        r = self.__eq__(o)
        return r if r is NotImplemented else not r

    def __bool__(self):
        return not self.es_cero()

    # -- número y texto ---------------------------------------------------- #
    def valor(self, prec: int = 50) -> Decimal:
        p = prec + 10
        with localcontext() as ctx:
            ctx.prec = p
            a = self.ext.valor(p)
            v = Decimal(0)
            for c in self.c:
                v = v * a + valor_numerico(c, p)
        with localcontext() as ctx:
            ctx.prec = prec
            return +v

    def __str__(self):
        return _poli_txt(self.c, self.ext.nombre)

    __repr__ = __str__


class RacPi:
    """Fracción racional en π, `n(π)/d(π)`, con coeficientes en el cuerpo de abajo.

    π es trascendente: `Q(π)` es el cuerpo de fracciones racionales en un
    símbolo, y la igualdad es la de polinomios (exacta). Forma normal: `n` y `d`
    sin factor común y `d` mónico.
    """

    __slots__ = ("n", "d")
    __hash__ = None

    def __init__(self, n, d=(_UNO,)):
        n, d = p_limpia(n), p_limpia(d)
        if p_cero(d):
            raise EntradaInvalida("división por cero")
        if p_cero(n):
            self.n, self.d = (_CERO,), (_UNO,)
            return
        g = p_mcd(n, d)
        if p_grado(g) > 0:
            n, d = p_divmod(n, g)[0], p_divmod(d, g)[0]
        lc = d[0]
        self.n = tuple(c / lc for c in n)
        self.d = tuple(c / lc for c in d)

    @staticmethod
    def _de(o) -> "RacPi":
        if isinstance(o, RacPi):
            return o
        if isinstance(o, Alg):
            return RacPi((o,))
        if _es_racional(o) or isinstance(o, Decimal):
            return RacPi((Fraction(o),))
        raise EntradaInvalida(
            f"{type(o).__name__} no opera con una constante exacta: Fraction o Decimal")

    def __add__(self, o):
        o = self._de(o)
        return RacPi(p_suma(p_mul(self.n, o.d), p_mul(o.n, self.d)), p_mul(self.d, o.d))

    __radd__ = __add__

    def __neg__(self):
        return RacPi(p_esc(self.n, -1), self.d)

    def __sub__(self, o):
        return self + (-self._de(o))

    def __rsub__(self, o):
        return self._de(o) + (-self)

    def __mul__(self, o):
        o = self._de(o)
        return RacPi(p_mul(self.n, o.n), p_mul(self.d, o.d))

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = self._de(o)
        return RacPi(p_mul(self.n, o.d), p_mul(self.d, o.n))

    def __rtruediv__(self, o):
        return self._de(o) / self

    def __pow__(self, n):
        if not isinstance(n, int) or isinstance(n, bool):
            raise EntradaInvalida("exponente entero")
        base = (_UNO / self) if n < 0 else self
        out = RacPi((_UNO,))
        for _ in range(abs(n)):
            out = out * base
        return out

    def __eq__(self, o):
        if not (isinstance(o, (Alg, RacPi, Decimal)) or _es_racional(o)):
            return NotImplemented
        return p_cero((self - o).n)

    def __ne__(self, o):
        r = self.__eq__(o)
        return r if r is NotImplemented else not r

    def __bool__(self):
        return not p_cero(self.n)

    def valor(self, prec: int = 50) -> Decimal:
        from academic_core.domain.circuits.circuits.laplace_numerico import _pi
        p = prec + 10
        with localcontext() as ctx:
            ctx.prec = p
            pi = _pi()
            num = den = Decimal(0)
            for c in self.n:
                num = num * pi + valor_numerico(c, p)
            for c in self.d:
                den = den * pi + valor_numerico(c, p)
            v = num / den
        with localcontext() as ctx:
            ctx.prec = prec
            return +v

    def __str__(self):
        n = _poli_txt(self.n, "π")
        if self.d == (_UNO,):
            return n
        return f"({n})/({_poli_txt(self.d, 'π')})"

    __repr__ = __str__


#: π como constante exacta: `100 * PI` es la ω de 50 Hz
PI = RacPi((_UNO, _CERO))


def raiz_real(m, cerca, nombre: str | None = None) -> Alg:
    """La raíz real de `m` (coeficientes de mayor a menor grado) cerca de `cerca`."""
    m = tuple(c if es_constante(c) else Fraction(c) for c in m)
    ext = _Extension(m, cerca, nombre or f"α{next(_nombres)}")
    return Alg(ext, (_UNO, _CERO))


_nombres = itertools.count(1)


def raiz_n(n, k: int) -> Alg:
    """`n^(1/k)` real y positivo, con `n` racional > 0 y `k ≥ 2`."""
    n = Fraction(n)
    if n <= 0 or not isinstance(k, int) or k < 2:
        raise EntradaInvalida("raíz k-ésima de un racional > 0, k ≥ 2")
    with localcontext() as ctx:
        ctx.prec = 40
        cerca = (Decimal(n.numerator) / Decimal(n.denominator)).ln() / k
        cerca = cerca.exp()
    marca = "√" if k == 2 else f"{k}√"
    nombre = f"{marca}{n}" if n.denominator == 1 else f"{marca}({n})"
    return raiz_real((_UNO,) + (_CERO,) * (k - 1) + (-n,), cerca, nombre)


def raiz_cuadrada(n) -> Alg:
    """`√n` positivo, exacto (`n` racional > 0 que no sea un cuadrado perfecto)."""
    return raiz_n(n, 2)


def _frac(c, prec: int) -> Fraction:
    """El coeficiente como racional: él mismo, o su valor a `prec` cifras."""
    if es_constante(c):
        return Fraction(c.valor(prec))
    return Fraction(c)


# --------------------------------------------------------------------------- #
# El bloque de un factor: Σ_r e^{rt}·Σ_j c_j(r)·t^{j−1}/(j−1)!
# --------------------------------------------------------------------------- #
_RAICES: dict = {}      # (P racional, precisión, cifras) → raíces: P se repite entre trozos


def _raices_num(pn: tuple, prec: int, cifras: int):
    """Raíces de `pn` (racional, libre de cuadrados) **certificadas** a `cifras`
    cifras relativas, trabajando a `prec`; None si a esa precisión no se llega.

    Certificado (Smith, 1970): con aproximaciones `z_k` distintas, los discos de
    centro `z_k` y radio `n·|P(z_k)| / (|a_0|·Π_{j≠k}|z_k − z_j|)` contienen
    todas las raíces, y un disco disjunto de los demás contiene exactamente
    una. Se exige radio ≤ 10^−cifras·max(1, |z_k|) y discos disjuntos; a
    `|P(z_k)|` se le suma una cota del redondeo de su evaluación.
    """
    from academic_core.domain.circuits.circuits import laplace_numerico as N
    clave = (pn, prec, cifras)
    if clave in _RAICES:
        return _RAICES[clave]
    n = len(pn) - 1
    salida = None
    with localcontext() as ctx:
        ctx.prec = prec
        zs = N._aberth(pn)
        if zs is not None:
            dp = N._deriv(pn)
            a0 = abs(N._dec(pn[0]))
            mods = [abs(N._dec(c)) for c in pn]
            ruido = Decimal(10) ** -(prec - 5)
            tol = Decimal(10) ** -cifras
            uno = N._C(Decimal(1))
            for _ in range(60):
                radios, bien = [], True
                for k, z in enumerate(zs):
                    az = z.modulus()
                    cota_p = Decimal(0)
                    for m in mods:                       # Σ |a_i|·|z|^(n−i)
                        cota_p = cota_p * az + m
                    prod = a0
                    for j, w in enumerate(zs):
                        if j != k:
                            prod *= (z - w).modulus()
                    if prod == 0:
                        bien = False
                        radios.append(None)
                        continue
                    r = n * (N._horner(pn, z).modulus() + ruido * cota_p) / prod
                    radios.append(r)
                    if r > tol * max(Decimal(1), az):
                        bien = False
                if bien:
                    for k in range(n):
                        for j in range(k + 1, n):
                            if (zs[k] - zs[j]).modulus() <= radios[k] + radios[j]:
                                bien = False
                if bien:
                    salida = zs
                    break
                nuevos = []                              # otro barrido de Aberth
                for k, z in enumerate(zs):
                    d = N._horner(dp, z)
                    if d.is_zero_exact():
                        nuevos.append(z)
                        continue
                    w = N._horner(pn, z) / d
                    suma = N._C(Decimal(0))
                    for j, v in enumerate(zs):
                        if j != k and not (z - v).is_zero_exact():
                            suma = suma + uno / (z - v)
                    den = uno - w * suma
                    nuevos.append(z if den.is_zero_exact() else z - w / den)
                zs = nuevos
    if len(_RAICES) > 256:
        _RAICES.clear()
    _RAICES[clave] = salida
    return salida


class BloqueRaices:
    """La parte de `N/D` en las raíces de un factor `P` de multiplicidad `m`.

    `P` es mónico y libre de cuadrados; `cs[j−1]` es `c_j`, polinomio en `r` de
    grado < gr P. `bn/pm` es el mismo bloque como función racional de `s`
    (recompuesto por la identidad de la traza y comprobado contra `N/D`).
    """

    def __init__(self, P, m: int, cs, bn, pm):
        self.P, self.m, self.cs = tuple(P), int(m), tuple(tuple(c) for c in cs)
        self.bn, self.pm = tuple(bn), tuple(pm)
        self._modos = None
        self._zs = None         # aproximaciones de las raíces de las que salen los modos
        self.cifras = None      # precisión a la que coincidieron las raíces
        self.guarda = 0         # cifras que se lleva la cancelación entre modos

    # -- exacto ------------------------------------------------------------ #
    def en_s(self, s):
        """El bloque en un `s` exacto que no sea raíz de `P`."""
        den = p_eval(self.pm, s)
        if den == 0:
            raise ZeroDivisionError("s es un polo del bloque")
        return p_eval(self.bn, s) / den

    @property
    def formula(self) -> str:
        partes = []
        for j, c in enumerate(self.cs, 1):
            if p_cero(c):
                continue
            ct = f"({_poli_txt(c, 'r')})"
            if j == 2:
                ct += "·t"
            elif j > 2:
                ct += f"·t^{j - 1}/{factorial(j - 1)}"
            partes.append(ct)
        dentro = " + ".join(partes) or "0"
        if len(partes) > 1:
            dentro = f"[{dentro}]"
        return f"Σ_{{r: {_poli_txt(self.P, 'r')} = 0}} {dentro}·e^(r·t)"

    # -- numérico ---------------------------------------------------------- #
    def _a_precision(self, prec: int, cifras: int):
        from academic_core.domain.circuits.circuits import laplace_numerico as N
        pn = tuple(_frac(c, prec) for c in self.P)
        zs = _raices_num(pn, prec, cifras)
        if zs is None:
            return None
        with localcontext() as ctx:
            ctx.prec = prec
            cn = [tuple(_frac(c, prec) for c in cj) for cj in self.cs]
            return [(z, [N._horner(cj, z) for cj in cn]) for z in zs]

    def _momentos(self) -> list:
        """`h_k = x^{(k)}(0⁺)` exactos, k < grado: `B_n/P^m = Σ h_k/s^{k+1}`."""
        den = self.pm
        n = p_grado(den)
        b = (_CERO,) * (n - len(self.bn)) + tuple(self.bn)
        h = []
        for k in range(n):
            acc = b[k]
            for i in range(1, k + 1):
                acc = acc - den[i] * h[k - i]
            h.append(acc / den[0])
        return h

    @staticmethod
    def _pliega(crudos, guarda: int) -> list:
        out, arriba, abajo = [], 0, 0
        with localcontext() as ctx:
            ctx.prec = _CIFRAS_MODO + guarda
            for z, cs in crudos:
                real = abs(z.im) <= _TOL_REAL * max(Decimal(1), z.modulus())
                if not real and z.im < 0:
                    abajo += 1
                    continue
                arriba += 0 if real else 1
                doble = 1 if real else 2
                for j, c in enumerate(cs, 1):
                    k = doble / Decimal(factorial(j - 1))
                    cre = +(c.re * k)
                    cim = Decimal(0) if real else +(c.im * k)
                    if cre == 0 and cim == 0:
                        continue
                    out.append(((cre, cim),
                                (+z.re, Decimal(0) if real else +z.im), j - 1))
        if arriba != abajo:
            raise InvarianteRota(
                "las raíces complejas no salen en pares conjugados: los "
                "coeficientes no son reales o las raíces están mal separadas")
        return out

    @staticmethod
    def _desvio_momentos(modos, h, guarda: int) -> Decimal:
        """`max_k |Σ_modos d^k/dt^k Re(c·t^p·e^{zt})|_{t=0} − h_k|`, con los modos
        ya redondeados (los que se usan): `Re(c·k!/(k−p)!·z^{k−p})` si k ≥ p."""
        from academic_core.domain.circuits.circuits.laplace_numerico import _C
        peor = Decimal(0)
        with localcontext() as ctx:
            ctx.prec = _CIFRAS_MODO + guarda + 15
            pots = [_C(Decimal(1)) for _ in modos]       # z^(k − p), se va multiplicando
            for k, hk in enumerate(h):
                total = Decimal(0)
                for i, ((cre, cim), (pre, pim), p) in enumerate(modos):
                    if k < p:
                        continue
                    if k > p:
                        pots[i] = pots[i] * _C(pre, pim)
                    total += (factorial(k) // factorial(k - p)) * (
                        cre * pots[i].re - cim * pots[i].im)
                peor = max(peor, abs(total - valor_numerico(hk, ctx.prec)))
        return peor

    def modos(self) -> list:
        """`[((c_re, c_im), (p_re, p_im), potencia)]`, el bloque como
        `Σ Re(c·t^potencia·e^{p·t})`: una raíz real una vez, y de cada par
        conjugado la de parte imaginaria > 0 con el coeficiente doblado.

        Dos comprobaciones, las dos a posteriori y sobre los números que se
        guardan (falla cerrado):

        1. las raíces, **certificadas** por discos de Smith disjuntos;
        2. los **momentos**: `x^{(k)}(0⁺) = h_k` para todo k < grado, con los
           `h_k` exactos (división de `B_n/P^m` en 1/s), a 10⁻⁵⁵ de la escala
           `max |h_k|`. Raíces certificadas más momentos fijan la solución de la
           EDO de la que el bloque es solución.

        Con raíces casi múltiples los coeficientes son enormes y se cancelan:
        `guarda` son las cifras que se pierden (el mayor |c| frente a
        `max |h_k|`); los modos se guardan con esas cifras de más.
        """
        if self._modos is not None:
            return self._modos
        h = self._momentos()
        with localcontext() as ctx:
            ctx.prec = _CIFRAS_MODO
            escala = max(abs(valor_numerico(x, _CIFRAS_MODO)) for x in h)
        if escala == 0:
            self._modos, self.cifras, self.guarda = [], 0, 0
            return self._modos
        cifras, prec = _DIGITOS_MODO, _PREC_INICIAL
        while True:
            crudos = self._a_precision(prec, cifras)
            if crudos is not None:
                mayor = max(c.modulus() for _z, cs in crudos for c in cs)
                guarda = 0 if mayor == 0 else max(0, mayor.adjusted() - escala.adjusted() + 1)
                modos = self._pliega(crudos, guarda)
                if self._desvio_momentos(modos, h, guarda) <= \
                        Decimal(10) ** -_DIGITOS_MODO * escala:
                    break
                cifras = max(cifras + 20, _DIGITOS_MODO + 2 * guarda)
            if prec >= _PREC_TOPE:
                raise InvarianteRota(
                    f"las raíces de {_poli_txt(self.P, 'r')} no se certifican a "
                    f"10^-{cifras}, o no reproducen x^(k)(0⁺), ni con {prec} cifras")
            prec = max(2 * prec, cifras + 40) if crudos is None or prec < cifras + 40 \
                else 2 * prec
        self._modos, self.cifras, self.guarda = modos, prec, guarda
        self._zs = [z for z, _cs in crudos]
        return modos

    def evalua(self, td: Decimal) -> Decimal:
        """El bloque en `t ≥ 0` (Decimal), a la precisión del contexto en curso
        (se suma con `guarda` cifras de más, las que se lleva la cancelación).
        La cota demostrada del error la da `cota_error` (o `evalua_con_cota`)."""
        from academic_core.domain.circuits.circuits.laplace_numerico import _cos_sen
        modos = self.modos()
        with localcontext() as ctx:
            ctx.prec += self.guarda + 5
            total = Decimal(0)
            for (cre, cim), (pre, pim), pot in modos:
                env = (pre * td).exp()
                if pot:
                    env *= td ** pot
                if pim == 0:
                    total += env * cre
                else:
                    c, s = _cos_sen(pim * td)
                    total += env * (cre * c - cim * s)
        return +total


    def racional(self) -> bool:
        """¿`P` y los `c_j` tienen coeficientes racionales? (sin `PI` ni `Alg`)"""
        return all(_es_racional(c) for c in self.P) and \
            all(_es_racional(c) for cj in self.cs for c in cj)

    def cota_error(self, td: Decimal, valor: Decimal | None = None) -> Decimal | None:
        """Cota **demostrada** de `|valor − bloque verdadero en td|`, con `valor`
        el que da `evalua(td)` en el contexto en curso si no se pasa.

        Encierro riguroso (`laplace_certifica.encierra_bloque`) del valor
        verdadero con aritmética de bolas, las raíces en discos de Smith de
        radio calculado en aritmética racional exacta, y la cota es `|valor −
        centro| + radio`. Hipótesis: el teorema de Smith, el redondeo correcto
        de `decimal` (`+ − · /` y `exp`) y la fórmula exacta de los `c_j` (que
        `bloque_raices` comprueba por la identidad de la traza).

        None si `P` o los `c_j` llevan constantes no racionales (π, `Alg`): ahí
        no hay cota demostrada. `InvarianteRota` si los discos no se certifican.
        """
        if td < 0:
            raise EntradaInvalida("el bloque se evalúa en t ≥ 0")
        if not self.racional():
            return None
        if valor is None:
            valor = self.evalua(td)
        self.modos()
        if self._zs is None:                     # bloque nulo (todos los h_k = 0)
            return abs(valor)
        P = tuple(Fraction(c) for c in self.P)
        zs, prec = self._zs, self.cifras
        for _ in range(3):
            radios = _cert.discos_exactos(P, zs)
            pares = _cert.parejas(True, zs, radios) if radios is not None else None
            if pares is not None:
                break
            prec *= 2
            if prec > _PREC_TOPE:
                break
            zs = _raices_num(P, prec, prec - 30)
            if zs is None:
                break
        else:
            pares = None
        if pares is None:
            raise InvarianteRota(
                f"los discos de Smith exactos de {_poli_txt(self.P, 'r')} no se "
                f"separan: no hay cota demostrada")
        alcance = max((max(abs(z.re), abs(z.im)) * td).adjusted() for z in zs)
        prec_b = getcontext().prec + self.guarda + 30 + max(0, alcance)
        # el radio de la bola crece con la cancelación entre modos (la
        # dependencia de la aritmética de bolas): se doblan las cifras mientras
        # pase de 10^-(prec+5) de la escala, hasta 4 veces. La cota vale igual
        # si se para antes: solo es más ancha
        objetivo = Decimal(10) ** -(getcontext().prec + 5) * max(Decimal(1), abs(valor))
        for _ in range(4):
            bola = _cert.encierra_bloque(self.cs, zs, radios, pares, td, prec_b)
            if bola.r <= objetivo:
                break
            prec_b *= 2
        exacta = abs(Fraction(valor) - Fraction(bola.c)) + Fraction(bola.r)
        arriba = Context(prec=6, rounding=ROUND_CEILING)
        return arriba.divide(Decimal(exacta.numerator), Decimal(exacta.denominator))

    def evalua_con_cota(self, td: Decimal) -> tuple:
        """`(evalua(td), cota_error(td))` a la precisión del contexto en curso."""
        v = self.evalua(td)
        return v, self.cota_error(td, v)


def bloque_raices(resto, den, P, m: int) -> BloqueRaices:
    """El bloque de `resto/den` en las raíces de `P`, con `P^m` el factor exacto
    de `den` (mónico, libre de cuadrados, primo con `den/P^m`) y gr resto < gr den."""
    resto, den, P = p_limpia(resto), p_limpia(den), p_monico(p_limpia(P))
    pm = p_potencia(P, m)
    E, sobra = p_divmod(den, pm)
    if not p_cero(sobra):
        raise InvarianteRota("P^m no divide al denominador")

    def mod(a):
        return p_divmod(a, P)[1]

    def rmul(a, b):
        return mod(p_mul(a, b))

    def taylor(A, n):
        out, cur = [], A
        for i in range(n):
            out.append(mod(cur))
            cur = p_esc(p_deriv(cur), Fraction(1, i + 1))
        return out

    def smul(a, b):
        out = []
        for i in range(m):
            acc = (_CERO,)
            for k in range(i + 1):
                acc = p_suma(acc, rmul(a[k], b[i - k]))
            out.append(acc)
        return out

    n_ser = taylor(resto, m)
    q_ser = taylor(P, m + 1)[1:]            # P/(s − r): P^{(i+1)}(r)/(i+1)!
    g_ser = taylor(E, m)
    for _ in range(m):
        g_ser = smul(g_ser, q_ser)
    try:
        g0_inv = p_inv_mod(g_ser[0], P)
    except _NoInvertible:
        raise InvarianteRota(
            "E(r)·P′(r)^m no es invertible módulo P: P no es libre de cuadrados o "
            "comparte raíces con el resto del denominador") from None
    a = []
    for i in range(m):
        acc = n_ser[i]
        for k in range(1, i + 1):
            acc = p_resta(acc, rmul(g_ser[k], a[i - k]))
        a.append(rmul(acc, g0_inv))
    cs = [a[m - j] for j in range(1, m + 1)]

    # segundo camino: Σ_r g(r)/(s − r) = ((g·P′) mod P)/P, derivado j − 1 veces
    dP = p_deriv(P)
    bn = (_CERO,)
    for j, cj in enumerate(cs, 1):
        x, k = rmul(cj, dP), 1
        for _ in range(j - 1):
            x = p_resta(p_mul(p_deriv(x), P), p_esc(p_mul(x, dP), k))
            k += 1
        signo = Fraction((-1) ** (j - 1), factorial(j - 1))
        bn = p_suma(bn, p_esc(p_mul(x, p_potencia(P, m - j)), signo))
    _coc, falta = p_divmod(p_resta(resto, p_mul(bn, E)), pm)
    if not p_cero(falta):
        raise InvarianteRota(
            "el bloque de raíces no recompone N/D: la identidad de la traza y la "
            "serie de Laurent no coinciden")
    return BloqueRaices(P, m, cs, bn, pm)


def inversa_por_raices(num, den, traza=None) -> tuple:
    """`N/D` → `([Termino], resto)` sin factorizar: libre de cuadrados (Yun) y la
    suma sobre las raíces de cada factor. Vale con coeficientes racionales y con
    las constantes exactas de este módulo (`PI`, `raiz_real`, …).

    La parte polinómica de una impropia da `δ` y `δ^(k)` con pesos exactos.
    """
    from academic_core.domain.circuits.circuits.laplace import Termino

    def coef(c):
        if es_constante(c):
            return c
        if isinstance(c, float):
            raise EntradaInvalida("un float no entra: Fraction o una constante exacta")
        return Fraction(c)

    num = p_limpia([coef(c) for c in num])
    den = p_limpia([coef(c) for c in den])
    if p_cero(den):
        raise EntradaInvalida("denominador nulo")
    coc, resto = p_divmod(num, den)
    terminos = []
    if not p_cero(coc):
        g = p_grado(coc)
        for i, k in enumerate(coc):
            orden = g - i
            if k == 0:
                continue
            if orden == 0:
                terminos.append(Termino("delta", (k,), f"{k}·δ(t)"))
            else:
                marca = "'" * orden if orden <= 3 else f"^({orden})"
                terminos.append(Termino("delta_n", (k, orden), f"{k}·δ{marca}(t)"))
    if p_cero(resto):
        return terminos, (_CERO,)
    for P, m in p_yun(den):
        bloque = bloque_raices(resto, den, P, m)
        terminos.append(Termino("raices", (bloque,), bloque.formula))
        if traza is not None:
            traza.anade("SOLVE", "LAPLACE",
                        f"factor ({_poli_txt(P, 's')})" + (f"^{m}" if m > 1 else ""),
                        despues=bloque.formula,
                        motivo="suma sobre sus raíces: coeficientes de Laurent en "
                               "K[r]/(P), comprobados por la identidad de la traza")
    return terminos, resto
