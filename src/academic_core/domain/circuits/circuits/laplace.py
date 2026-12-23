# SPDX-License-Identifier: MIT
"""CI-2 ola 4 (§4.8, base): tabla de Laplace, fracciones parciales y vuelta.

Polinomios con coeficientes `Fraction` exactos (tuplas de mayor a menor
grado), nunca Decimal ni float: las raíces racionales salen por divisores
del término independiente, los residuos por cover-up y derivadas, y las
cuadráticas (todas, repetidas o no, de raíces complejas o reales irracionales;
desde el 2026-11-08) por Taylor exacto en Q(√d). Un factor de grado ≥ 3 sin
raíces racionales ni factores cuadráticos racionales va, desde el 2026-11-11,
como **suma exacta sobre sus raíces** (`laplace_raices`: la fórmula es exacta,
la evaluación en un t usa las raíces numéricas certificadas); con
`raices=False` se rehúsa con motivo, como antes. La impropia más allá de δ da
los impulsos `δ^(k)(t)` exactos del cociente (2026-11-10; por defecto desde el
2026-11-11, con `impulsos=False` se rehúsa). Los coeficientes pueden llevar π
e irracionales algebraicos exactos (`laplace_raices.PI`, `raiz_real`).

Verificación: recombinar en puntos sembrados (igualdad exacta), teoremas de
valor inicial/final (el final exige polos estables por Routh certificado)
y la respuesta al escalón de 1/(s(τs+1)) contra el canónico `rc_escalon`.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from math import factorial

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

#: coeficientes de mayor a menor grado
Poli = tuple

_CERO = Fraction(0)
_UNO = Fraction(1)


def _limpia(coefs: list[Fraction]) -> Poli:
    i = 0
    while i < len(coefs) - 1 and coefs[i] == 0:
        i += 1
    return tuple(coefs[i:])


def _grado(p: Poli) -> int:
    return len(p) - 1


def _suma(a: Poli, b: Poli) -> Poli:
    n = max(len(a), len(b))
    a = (Fraction(0),) * (n - len(a)) + tuple(a)
    b = (Fraction(0),) * (n - len(b)) + tuple(b)
    return _limpia([x + y for x, y in zip(a, b)])


def _por_esc(p: Poli, k: Fraction) -> Poli:
    return tuple(x * k for x in p)


def _mul(a: Poli, b: Poli) -> Poli:
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return _limpia(out)


def _divmod(num: Poli, den: Poli):
    """Cociente y resto exactos (den mónico o no)."""
    if den == (Fraction(0),):
        raise EntradaInvalida("división por polinomio nulo")
    resto = list(num)
    coc = [Fraction(0)] * max(0, len(num) - len(den) + 1)
    lc = den[0]
    for i in range(len(coc)):
        if resto[i] == 0:
            continue
        q = resto[i] / lc
        coc[i] = q
        for j in range(len(den)):
            resto[i + j] -= q * den[j]
    return _limpia(coc), _limpia(resto[len(coc):] or [Fraction(0)])


def _eval(p: Poli, x: Fraction) -> Fraction:
    acc = Fraction(0)
    for c in p:
        acc = acc * x + c
    return acc


def _deriv(p: Poli) -> Poli:
    n = _grado(p)
    if n <= 0:
        return (Fraction(0),)
    return _limpia([c * (n - i) for i, c in enumerate(p[:-1])])


def _divisores(n: int) -> list[int]:
    n = abs(n)
    if n == 0:
        return [0]
    out = set()
    k = 1
    while k * k <= n:
        if n % k == 0:
            out.update((k, -k, n // k, -(n // k)))
        k += 1
    return sorted(out)


#: por encima de este tamaño de coeficiente, enumerar divisores (división por
#: tentativa hasta √n) no acaba: se usa el aislamiento exacto por Sturm
_TOPE_DIVISORES = 10 ** 12


def _raices_racionales(p: Poli) -> list[Fraction]:
    """Todas las raíces racionales con su álgebra exacta (teorema de la
    raíz racional sobre denominador común)."""
    den = 1
    for c in p:
        den = den * c.denominator // _mcd(den, c.denominator)
    enteros = tuple(c * den for c in p)
    if enteros[0] == 0:
        return [Fraction(0)]
    if abs(enteros[0]) > _TOPE_DIVISORES or abs(enteros[-1]) > _TOPE_DIVISORES:
        return _raices_racionales_sturm(p)
    cand = {Fraction(p_, q_) for p_ in _divisores(int(enteros[-1]))
            for q_ in _divisores(int(enteros[0])) if q_ != 0}
    return sorted(r for r in cand if _eval(p, r) == 0)


def _primitivo_entero(p: Poli) -> tuple:
    """`p` por el mcm de sus denominadores y entre el mcd de los numeradores."""
    den = 1
    for c in p:
        den = den * c.denominator // _mcd(den, c.denominator)
    ent = [int(c * den) for c in p]
    g = 0
    for c in ent:
        g = _mcd(g, c) if g else abs(c)
    return tuple(c // g for c in ent)


def _ent(p: Poli) -> Poli:
    """`p` por un factor **positivo** hasta primitiva entera (en Fraction)."""
    return tuple(Fraction(c) for c in _primitivo_entero(p))


def _signo(x) -> int:
    return (x > 0) - (x < 0)


def _cambios(cadena, x: Fraction) -> int:
    signos = [_signo(_eval(q, x)) for q in cadena]
    signos = [v for v in signos if v != 0]
    return sum(1 for a, b in zip(signos, signos[1:]) if a != b)


def _raices_racionales_sturm(p: Poli) -> list[Fraction]:
    """Raíces racionales sin factorizar enteros, exacto y completo.

    1. `f` = parte libre de cuadrados de `p` (`p / mcd(p, p′)`), primitiva entera
       de coeficiente líder `a`: toda raíz racional de `p` lo es de `f`, con
       denominador que divide a `a`.
    2. La cadena de Sturm de `f` cuenta **exactamente** las raíces reales en cada
       intervalo, con fracciones; se aíslan en intervalos `(lo, hi]` con una sola.
    3. Cada intervalo se biseca (por signo de `f`, que cambia porque la raíz es
       simple) hasta un ancho `< 1/(2·a²)`. Dos racionales distintos de
       denominador ≤ `a` distan ≥ `1/a²`, así que el único candidato posible es
       el más cercano al centro con denominador ≤ `a` (`limit_denominator`).
    4. El candidato se comprueba **exacto** en `p`; si no anula, esa raíz real
       es irracional y no se devuelve.
    """
    f = p
    g = mcd(p, _deriv(p))
    if len(g) > 1:
        f, _r = _divmod(p, g)
    f = _primitivo_entero(f)
    a = abs(f[0])
    if len(f) == 2:
        return [r for r in [Fraction(-f[1], f[0])] if _eval(p, r) == 0]
    fq = tuple(Fraction(c) for c in f)
    cadena = [fq, _ent(_deriv(fq))]
    while True:  # p_{k+1} = −resto(p_{k−1}, p_k); f libre de cuadrados: acaba en constante ≠ 0
        _q, r = _divmod(cadena[-2], cadena[-1])
        if not any(r):
            break
        # primitiva entera: un factor positivo no cambia ningún signo (el recuento
        # de Sturm es el mismo) y evita que los coeficientes exploten
        cadena.append(_ent(tuple(-c for c in r)))
    cota = 1 + max(abs(Fraction(c, f[0])) for c in f[1:])
    # (lo, hi] con lo, hi no raíces: se desplaza un poco si caen en una
    pila = [(-cota - 1, cota + 1)]
    intervalos = []
    while pila:
        lo, hi = pila.pop()
        n = _cambios(cadena, lo) - _cambios(cadena, hi)
        if n == 0:
            continue
        if n == 1:
            intervalos.append((lo, hi))
            continue
        m = (lo + hi) / 2
        if _eval(f, m) == 0:
            if _eval(p, m) == 0:
                intervalos.append((m, m))
            m += (hi - lo) / 7  # fuera de la raíz, dentro del intervalo
        pila.extend([(lo, m), (m, hi)])
    raices = set()
    ancho = Fraction(1, 2 * a * a)
    for lo, hi in intervalos:
        if lo == hi:
            raices.add(lo)
            continue
        if _eval(f, hi) == 0:
            if _eval(p, hi) == 0:
                raices.add(hi)
            continue
        slo = _signo(_eval(f, lo))
        while hi - lo >= ancho:
            m = (lo + hi) / 2
            sm = _signo(_eval(f, m))
            if sm == 0:
                lo = hi = m
                break
            if sm == slo:
                lo = m
            else:
                hi = m
        cand = ((lo + hi) / 2).limit_denominator(a)
        if _eval(p, cand) == 0:
            raices.add(cand)
    return sorted(raices)


def _mcd(a: int, b: int) -> int:
    while b:
        a, b = b, a % b
    return abs(a) or 1


def _yun(p: Poli) -> list[tuple[Poli, int]]:
    """Descomposición libre de cuadrados exacta (Yun): `p = lc·Π f_i^i` con cada
    `f_i` mónico, libre de cuadrados y primos entre sí dos a dos."""
    p = _limpia([Fraction(c) for c in p])
    p = tuple(c / p[0] for c in p)
    if _grado(p) <= 0:
        return []
    dp = _deriv(p)
    a = mcd(p, dp)
    b, _r = _divmod(p, a)
    c, _r = _divmod(dp, a)
    d = _resta(c, _deriv(b))
    out: list[tuple[Poli, int]] = []
    i = 1
    while _grado(b) > 0:
        a = mcd(b, d)
        if _grado(a) > 0:
            out.append((a, i))
        b, _r = _divmod(b, a)
        c, _r = _divmod(d, a)
        d = _resta(c, _deriv(b))
        i += 1
    return out


def _quita_racionales(q: Poli) -> tuple[list[Fraction], Poli]:
    """Raíces racionales de `q` libre de cuadrados y el cofactor sin ellas."""
    raices: list[Fraction] = []
    resto = q
    while _grado(resto) > 0:
        nuevas = [r for r in _raices_racionales(resto) if _eval(resto, r) == 0]
        if not nuevas:
            break
        for r in nuevas:
            resto, _rr = _divmod(resto, (_UNO, -r))
            raices.append(r)
    return raices, resto


def _parte_en_cuadraticas(q: Poli) -> tuple[list[Poli], list[Poli]]:
    """Separa de `q` (libre de cuadrados, sin raíces racionales) los factores
    cuadráticos con coeficientes racionales que tenga.

    Por Gauss, un factor de un polinomio primitivo entero de líder `l` cumple que
    `l·(s² − (r_i + r_j)·s + r_i·r_j)` es entero para el par de raíces que lo
    forma: el candidato sale de las raíces numéricas (mpmath, con precisión de
    sobra para redondear al entero), se redondea **y se comprueba dividiendo
    exacto**. Un candidato falso no pasa la división, así que nada de lo
    devuelto depende del redondeo; lo que no se separe así (un factor irreducible
    de grado ≥ 3, o que las raíces no salgan) se devuelve aparte y el llamante
    lo rehúsa. Devuelve (cuadráticas, resto_sin_separar).
    """
    if _grado(q) <= 2:
        return ([q] if _grado(q) == 2 else []), []
    try:
        import mpmath as mp
    except ImportError:   # CI-16 D10 (§19.1): mpmath es opcional; sin él se rehúsa, como sin raíces
        return [], [q]
    ent = _primitivo_entero(q)
    lc = abs(ent[0])
    cota = 1 + max(abs(Fraction(c, ent[0])) for c in ent[1:])
    cifras = 40 + len(str(int(lc * (1 + cota) ** 2))) + 2 * len(ent)
    with mp.workdps(cifras):
        try:
            raices = mp.polyroots([int(c) for c in ent], maxsteps=400,
                                  extraprec=4 * cifras)
        except mp.libmp.NoConvergence:
            return [], [q]
        n = len(raices)
        for i in range(n):
            for j in range(i + 1, n):
                sm, pr = raices[i] + raices[j], raices[i] * raices[j]
                cand = []
                for v in (mp.mpf(lc), -lc * sm, lc * pr):
                    v = mp.mpc(v)
                    r = mp.nint(v.real)
                    if abs(v.imag) > mp.mpf("0.25") or abs(v.real - r) > mp.mpf("0.25"):
                        cand = None
                        break
                    cand.append(Fraction(int(r)))
                if not cand or cand[0] == 0:
                    continue
                cand = _ent(tuple(cand))
                coc, rr = _divmod(q, cand)
                if any(rr):
                    continue
                if _raices_racionales(cand):  # pragma: no cover - q no tiene
                    continue
                otras, resto = _parte_en_cuadraticas(coc)
                return [cand] + otras, resto
    return [], [q]


def factoriza_total(den: Poli):
    """`den = lc·Π (s − r)^m · Π q^m · Π P^m`: raíces racionales, cuadráticas
    racionales y **lo demás** (`P` libre de cuadrados, de grado ≥ 3, sin raíces
    racionales ni factores cuadráticos racionales que se hayan podido separar).

    Devuelve ([(r, m)], [((a, b, c), m)], [(P, m)]). Nada se rehúsa: lo que no
    tiene raíces con forma cerrada va a la suma sobre raíces
    (`laplace_raices`, 2026-11-11).
    """
    den = _limpia([Fraction(c) for c in den])
    lineales: list[tuple[Fraction, int]] = []
    cuads: list[tuple[Poli, int]] = []
    otros: list[tuple[Poli, int]] = []
    for q, m in _yun(den):
        raices, resto = _quita_racionales(q)
        lineales += [(r, m) for r in raices]
        if _grado(resto) <= 0:
            continue
        if _grado(resto) == 1:  # pragma: no cover - una lineal racional sale arriba
            raise EntradaInvalida("lineal residual sin raíz: degenerado")
        sep, sin = _parte_en_cuadraticas(resto)
        cuads += [(tuple(c), m) for c in sep]
        otros += [(tuple(c / p[0] for c in p), m) for p in sin]
    lineales.sort(key=lambda rm: (rm[0] != 0, rm[0]))  # el orden de antes: 0 y luego creciente
    return lineales, cuads, otros


def factoriza_completa(den: Poli):
    """`den = lc·Π (s − r)^m · Π q^m` con `r` racionales y `q` cuadráticas
    racionales sin raíces racionales (complejas, o reales irracionales), **todas**.

    Exacto: libre de cuadrados por Yun, raíces racionales por divisores o Sturm,
    cuadráticas separadas por un candidato redondeado y comprobado dividiendo.
    Devuelve ([(r, m)], [((a, b, c), m)]). Un factor de grado ≥ 3 sin raíces
    racionales que no se separa en cuadráticas no cabe en esta forma: aquí se
    rehúsa (lo dan `factoriza_total` y, en la antitransformada, la suma sobre
    raíces de `fracciones_parciales`).
    """
    lineales, cuads, otros = factoriza_total(den)
    if otros:
        g = _grado(otros[0][0])
        raise EntradaInvalida(
            f"factor de grado {g} sin raíces racionales ni factores "
            f"cuadráticos racionales: no factoriza exacto (alternativa: "
            f"raíces numéricas de control/poly)")
    return lineales, cuads


def factoriza(den: Poli):
    """Forma antigua: lineales (con multiplicidad) + como mucho una cuadrática
    irreducible simple. Devuelve ([(raíz, mult)], cuadrática|None); lo que no
    cabe en esa forma (varias cuadráticas, repetidas o de raíces reales
    irracionales) lo da `factoriza_completa` y aquí se rehúsa con ese motivo.
    """
    lineales, cuads = factoriza_completa(den)
    if not cuads:
        return lineales, None
    if len(cuads) == 1 and cuads[0][1] == 1:
        a, b, c = cuads[0][0]
        if b * b - 4 * a * c < 0:
            return lineales, cuads[0][0]
    raise EntradaInvalida(
        "el denominador tiene más de una cuadrática, una repetida o una de raíces "
        "reales irracionales: usa factoriza_completa")


# --------------------------------------------------------------------------- #
# Q(√d): la aritmética exacta de un par de raíces σ ± √d de una cuadrática
# --------------------------------------------------------------------------- #

def _k_mul(x, y, d):
    return (x[0] * y[0] + x[1] * y[1] * d, x[0] * y[1] + x[1] * y[0])


def _k_inv(x, d):
    n = x[0] * x[0] - d * x[1] * x[1]
    if n == 0:  # pragma: no cover - √d irracional: solo el 0 tiene norma 0
        raise EntradaInvalida("división por cero en Q(√d)")
    return (x[0] / n, -x[1] / n)


def _k_taylor(p: Poli, alfa, d, n: int) -> list:
    """Los `n` primeros coeficientes de `p(α + u)` en `u` (Horner repetido)."""
    coefs = [(Fraction(c), _CERO) for c in p]
    out = []
    for _ in range(n):
        if not coefs:
            out.append((_CERO, _CERO))
            continue
        acc = (_CERO, _CERO)
        coc = []
        for c in coefs:
            acc = _k_mul(acc, alfa, d)
            acc = (acc[0] + c[0], acc[1] + c[1])
            coc.append(acc)
        out.append(coc[-1])
        coefs = coc[:-1]
    return out


def _k_serie_div(a: list, b: list, d) -> list:
    """`a/b` como serie de potencias truncada al largo de `a` (`b[0] ≠ 0`)."""
    inv0 = _k_inv(b[0], d)
    out = []
    for k in range(len(a)):
        acc = a[k]
        for j in range(1, k + 1):
            if j < len(b):
                pr = _k_mul(b[j], out[k - j], d)
                acc = (acc[0] - pr[0], acc[1] - pr[1])
        out.append(_k_mul(acc, inv0, d))
    return out


def _bloque_cuadratico(resto: Poli, den: Poli, cuad: Poli, m: int) -> list:
    """Los sumandos de `resto/den` que vienen del factor `cuad^m`.

    `cuad = a·(s − α)(s − ᾱ)`, `α = σ + √d`. Con `P = den/cuad^m` y
    `g(s) = resto/(P·a^m·(s − ᾱ)^m)`, la parte de `(s − α)^{−m}` es
    `Σ_k g_k·u^{k−m}` (`g_k` de la serie de Taylor de `g` en α, en Q(√d)), y su
    antitransformada `e^{αt}·Σ_k g_k·t^p/p!` (`p = m − 1 − k`). Con su conjugada,
    `g_k = x + y√d` da `e^{σt}·t^p·(2x·C(t) + 2y·d·S(t)/√|d|)/p!`, con C, S =
    cos, sin si `d < 0` y cosh, sinh si `d > 0`: coeficientes racionales.
    Devuelve [(kc, ks, σ, w2, p)] con `w2 = −d`.
    """
    a, b, c = cuad
    sig = -b / (2 * a)
    d = (b * b - 4 * a * c) / (4 * a * a)
    P = den
    for _ in range(m):
        P, rr = _divmod(P, cuad)
        if any(rr):
            raise EntradaInvalida("la cuadrática no divide al denominador")
    alfa = (sig, _UNO)
    num = _k_taylor(resto, alfa, d, m)
    ps = _k_taylor(P, alfa, d, m)
    # (s − ᾱ)^m = (2√d + u)^m, por a^m
    from math import comb
    dos = (_CERO, Fraction(2))
    pot = [(_UNO, _CERO)]
    for _ in range(m):
        pot.append(_k_mul(pot[-1], dos, d))
    bs = [(a ** m * comb(m, k) * pot[m - k][0], a ** m * comb(m, k) * pot[m - k][1])
          for k in range(m)]
    den_serie = []
    for k in range(m):
        acc = (_CERO, _CERO)
        for j in range(k + 1):
            pr = _k_mul(ps[j], bs[k - j], d)
            acc = (acc[0] + pr[0], acc[1] + pr[1])
        den_serie.append(acc)
    g = _k_serie_div(num, den_serie, d)
    out = []
    for k, (x, y) in enumerate(g):
        p = m - 1 - k
        f = Fraction(factorial(p))
        kc, ks = 2 * x / f, 2 * y * d / f
        if kc == 0 and ks == 0:
            continue
        out.append((kc, ks, sig, -d, p))
    return out


@dataclass(frozen=True)
class Termino:
    """Un sumando de la antitransformada, evaluable en Decimal."""

    kind: str       # "exp" | "t_exp" | "sen_cos" | "modo" | "delta" | "delta_n" | "raices"
    params: tuple   # Fractions según kind ("delta_n": (peso, orden ≥ 1));
                    # "raices": (laplace_raices.BloqueRaices,)
    formula: str = ""

    # "modo" (kc, ks, σ, w2, p): t^p·e^{σt}·(kc·C(ωt) + ks·S(ωt)/ω) con
    # ω = √|w2| y C, S = cos, sin si w2 > 0 o cosh, sinh si w2 < 0 (raíces reales
    # irracionales σ ± ω). "sen_cos" es el caso p = 0, w2 > 0, con 4 parámetros.

    def modos_complejos(self) -> list:
        """`[((c_re, c_im), (p_re, p_im), m)]` en Decimal: el sumando es
        `Σ Re(c·t^m·e^{p·t})` (para t ≥ 0). La δ y sus derivadas no tienen modos."""
        from academic_core.domain.circuits.circuits.contrato import con_precision
        out = []
        if self.kind == "raices":
            from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
            from academic_core.domain.circuits.circuits.laplace_raices import GUARDA_MAXIMA
            bloque = self.params[0]
            modos = bloque.modos()
            if bloque.guarda > GUARDA_MAXIMA:
                raise InvarianteRota(
                    f"raíces casi múltiples: los modos se cancelan en {bloque.guarda} "
                    f"cifras y a 50 no bastan para sumarlos; `evalua` sí las lleva")
            with con_precision():
                return [((+cr, +ci), (+pr, +pi), m) for (cr, ci), (pr, pi), m in modos]
        with con_precision():
            d = lambda f: Decimal(f.numerator) / Decimal(f.denominator)
            z = Decimal(0)
            if self.kind == "exp":
                k, a = self.params
                out.append(((d(k), z), (-d(a), z), 0))
            elif self.kind == "t_exp":
                k, a, pot = self.params
                out.append(((d(k), z), (-d(a), z), int(pot)))
            elif self.kind in ("sen_cos", "modo"):
                kc, ks, sig, w2 = self.params[:4]
                m = int(self.params[4]) if self.kind == "modo" else 0
                w = abs(d(w2)).sqrt()
                if w2 > 0:
                    out.append(((d(kc), -d(ks) / w), (d(sig), w), m))
                else:
                    out.append((((d(kc) + d(ks) / w) / 2, z), (d(sig) + w, z), m))
                    out.append((((d(kc) - d(ks) / w) / 2, z), (d(sig) - w, z), m))
        return out

    def evalua(self, t) -> Decimal:
        from academic_core.domain.circuits.circuits.contrato import (
            con_precision,
        )
        from academic_core.domain.circuits.math.trig import (
            decimal_cos, decimal_sin, make_context,
        )
        if isinstance(t, float):
            raise EntradaInvalida("t como float no entra")
        td = t if isinstance(t, Decimal) else Decimal(t.numerator) / Decimal(
            t.denominator) if isinstance(t, Fraction) else Decimal(t)
        if td < 0:
            return Decimal(0)
        with con_precision():
            ctx = make_context()
            d = lambda f: Decimal(f.numerator) / Decimal(f.denominator)
            if self.kind in ("delta", "delta_n"):
                return Decimal(0)  # δ y sus derivadas solo pesan en t = 0
            if self.kind == "raices":
                return +self.params[0].evalua(td)
            if self.kind == "exp":
                k, a = self.params
                return d(k) * (-d(a) * td).exp()
            if self.kind == "t_exp":
                k, a, pot = self.params
                return d(k) * td ** int(pot) * (-d(a) * td).exp()
            if self.kind == "sen_cos":
                k_cos, k_sin, sig, w2 = self.params
                w = ctx.sqrt(d(w2))
                wt = w * td
                att = (d(sig) * td).exp()
                return att * (d(k_cos) * decimal_cos(wt, ctx)
                              + ctx.divide(d(k_sin), w)
                              * decimal_sin(wt, ctx))
            if self.kind == "modo":
                k_cos, k_sin, sig, w2, pot = self.params
                w = ctx.sqrt(abs(d(w2)))
                wt = w * td
                att = (d(sig) * td).exp() * (td ** int(pot) if pot else 1)
                if w2 > 0:
                    cc, ss = decimal_cos(wt, ctx), decimal_sin(wt, ctx)
                else:
                    # los dos exponentes se suman antes de la exponencial: con polos muy
                    # separados e^(wt) desborda aunque el producto sea pequeño
                    pt = td ** int(pot) if pot else 1
                    ep, em = (d(sig) * td + wt).exp(), (d(sig) * td - wt).exp()
                    att, cc, ss = pt, (ep + em) / 2, (ep - em) / 2
                return att * (d(k_cos) * cc + ctx.divide(d(k_sin), w) * ss)
        raise EntradaInvalida(f"término {self.kind!r}")


def fracciones_parciales(num: Poli, den: Poli, traza=None,
                         impulsos: bool = True,
                         raices: bool = True) -> tuple[list, Poli]:
    """Descompone N/D en términos + resto polinómico (δ si es constante).

    Cada residuo por cover-up o derivadas, cada cuadrática por coeficientes
    indeterminados. Devuelve ([Termino], resto).

    Desde el 2026-11-11 **no rehúsa ninguna N/D con D ≠ 0** (por defecto):

    * una impropia con cociente de grado ≥ 1 da `q_0·δ(t)` (término `delta`) y
      `q_k·δ^(k)(t)` para k ≥ 1 (términos `delta_n`, parámetros `(q_k, k)`), del
      cociente exacto `Σ q_k·s^k`. Son distribuciones con soporte en t = 0:
      valen 0 en t > 0 y `evalua` no las suma. Con `impulsos=False` se rehúsa,
      como antes (lo piden los llamadores que cuentan con el rechazo);
    * un factor de grado ≥ 3 sin raíces racionales ni factores cuadráticos
      racionales da un término `raices`: la suma exacta sobre sus raíces
      (`laplace_raices.BloqueRaices`: fórmula exacta, evaluación numérica con las
      raíces a dos precisiones). Con `raices=False` se rehúsa, como antes;
    * coeficientes con constantes exactas no racionales (`laplace_raices.PI`,
      `raiz_real`, …: la ω = 100π que no es un `Fraction`) van enteros por
      `laplace_raices.inversa_por_raices` (sin factorizar).
    """
    from academic_core.domain.circuits.circuits import laplace_raices as LR
    if any(LR.es_constante(c) for c in tuple(num) + tuple(den)):
        if not (impulsos and raices):
            raise EntradaInvalida(
                "con constantes exactas no racionales la descomposición va por la "
                "suma sobre raíces: no admite impulsos=False ni raices=False")
        return LR.inversa_por_raices(num, den, traza)
    num = _limpia([Fraction(c) for c in num])
    den = _limpia([Fraction(c) for c in den])
    if den == (Fraction(0),):
        raise EntradaInvalida("denominador nulo")
    coc, resto = _divmod(num, den)
    if _grado(coc) > 0 and not impulsos:
        raise EntradaInvalida(
            f"impropia con cociente de grado {_grado(coc)}: deltas de orden "
            f"superior fuera de alcance")
    terminos: list[Termino] = []
    if coc and coc != (Fraction(0),):
        g = _grado(coc)
        # coc va de mayor a menor grado: coc[i] es el coeficiente de s^(g − i)
        for i, k in enumerate(coc):
            orden = g - i
            if k == 0:
                continue
            if orden == 0:
                terminos.append(Termino("delta", (k,), f"{k}·δ(t)"))
            else:
                marca = "'" * orden if orden <= 3 else f"^({orden})"
                terminos.append(Termino("delta_n", (k, orden), f"{k}·δ{marca}(t)"))
            if traza is not None:
                traza.anade("FORMULATE", "LAPLACE", "parte polinómica",
                            despues=terminos[-1].formula,
                            motivo="impropia en una constante" if orden == 0 else
                            f"impropia: s^{orden} ↔ δ^({orden})(t), cociente exacto")
    resto = resto if any(resto) else (Fraction(0),)
    if resto == (Fraction(0),):
        return terminos, resto
    lineales, cuads, otros = factoriza_total(den)
    if otros and not raices:
        factoriza_completa(den)             # rehúsa con el motivo de siempre
    for (r, m) in lineales:
        # M = D/(s−r)^m por deflación repetida del denominador
        base = den
        for _ in range(m):
            base, _rr = _divmod(base, (_UNO, -r))
        for j in range(1, m + 1):
            # c_j de (s−r)^−j: 1/(m−j)! · D^(m−j)[N/M](r), exacto
            mm = m - j
            val = _taylor_en(resto, base, r, mm)
            coef = val / Fraction(factorial(mm))
            if coef == 0:
                continue
            # El polo está en s = r, así que el par de la tabla es e^(r·t)
            # (en `params` va −r, que es el decaimiento que usa `Termino.evalua`);
            # con r = 0 el exponencial es 1 y no se escribe.
            expo = "" if r == 0 else f"·e^({r}·t)"
            if j == 1:
                terminos.append(Termino(
                    "exp", (coef, -r), f"{coef}{expo}"))
            else:
                k2 = coef / Fraction(factorial(j - 1))
                terminos.append(Termino(
                    "t_exp", (k2, -r, j - 1),
                    f"{k2}·t^{j - 1}{expo}"))
            if traza is not None:
                traza.anade("SOLVE", "LAPLACE",
                            f"residuo en s = {r} (orden {j})",
                            despues=f"{coef}/(s−({r}))^{j}",
                            motivo="cover-up y derivadas" if j > 1
                            else "cover-up")
    for cuad, m in cuads:
        a, b, c = cuad
        for kc, ks, sig, w2, p in _bloque_cuadratico(resto, den, cuad, m):
            w = f"√{abs(w2)}" if w2.denominator == 1 else f"√({abs(w2)})"
            if w2 > 0:
                cs, sn = f"cos({w}·t)", f"sin({w}·t)"
            else:
                cs, sn = f"cosh({w}·t)", f"sinh({w}·t)"
            tp = "" if p == 0 else (f"t·" if p == 1 else f"t^{p}·")
            formula = f"{tp}e^({sig}·t)·({kc}·{cs}+({ks}/{w})·{sn})"
            if p == 0 and w2 > 0:
                terminos.append(Termino("sen_cos", (kc, ks, sig, w2), formula))
            else:
                terminos.append(Termino("modo", (kc, ks, sig, w2, p), formula))
        if traza is not None:
            raices = "complejas" if b * b - 4 * a * c < 0 else "reales irracionales"
            traza.anade("SOLVE", "LAPLACE",
                        f"cuadrática ({a}·s²+{b}·s+{c})"
                        + (f"^{m}" if m > 1 else "") + f", raíces {raices}",
                        despues=f"σ = {-b / (2 * a)}, ω² = {c / a - (b / (2 * a)) ** 2}",
                        motivo="Taylor exacto en Q(√d) en la raíz y su conjugada")
    for pol, m in otros:
        bloque = LR.bloque_raices(resto, den, pol, m)
        terminos.append(Termino("raices", (bloque,), bloque.formula))
        if traza is not None:
            traza.anade("SOLVE", "LAPLACE",
                        f"factor de grado {_grado(pol)} sin raíces racionales ni "
                        f"cuadráticas racionales" + (f", multiplicidad {m}" if m > 1 else ""),
                        despues=bloque.formula,
                        motivo="suma exacta sobre sus raíces: coeficientes de Laurent "
                               "en Q[r]/(P), comprobados por la identidad de la traza")
    return terminos, resto


def _taylor_en(num: Poli, den_sin: Poli, r: Fraction, orden: int) -> Fraction:
    """d^orden/ds^orden [num/den_sin] en s=r, exacto por derivadas.

    den_sin(r) ≠ 0 por construcción (r no es su raíz).
    """
    if _eval(den_sin, r) == 0:
        raise EntradaInvalida("polo múltiple mal separado")
    h_num, h_den = list(num), list(den_sin)
    for _ in range(orden):
        # (N/D)' = (N'D − ND')/D²
        dn = _deriv(tuple(h_num))
        dd = _deriv(tuple(h_den))
        h_num = _resta(_mul(dn, tuple(h_den)), _mul(tuple(h_num), dd))
        h_den = _mul(tuple(h_den), tuple(h_den))
    return _eval(tuple(h_num), r) / _eval(tuple(h_den), r)


def _resta(a: Poli, b: Poli) -> Poli:
    return _suma(a, _por_esc(b, Fraction(-1)))


def _potencia(p: Poli, n: int) -> Poli:
    out: Poli = (_UNO,)
    for _ in range(n):
        out = _mul(out, p)
    return out


def valor_inicial(num: Poli, den: Poli) -> Fraction:
    """f(0+) = lim s→∞ s·F(s): cociente de líderes si grados coinciden."""
    num = _limpia([Fraction(c) for c in num])
    den = _limpia([Fraction(c) for c in den])
    if _grado(num) + 1 < _grado(den):
        return Fraction(0)
    if _grado(num) + 1 == _grado(den):
        return num[0] / den[0]
    raise EntradaInvalida("impropia: sin valor inicial finito")


def valor_final(num: Poli, den: Poli) -> Fraction:
    """f(∞) = lim s→0 s·F(s). Exige estables los polos de s·F(s) (Routh certificado);
    con integrador doble o más no hay valor finito."""
    from decimal import Decimal as D
    from academic_core.domain.circuits.control.poly import Polynomial
    from academic_core.domain.circuits.control.stability import (
        routh_of_poly,
    )
    num = _limpia([Fraction(c) for c in num])
    den = _limpia([Fraction(c) for c in den])
    # quita los factores s del denominador: el polo en el origen lo cancela la s del teorema,
    # y el que tiene que ser estable es el resto
    d = list(den)
    while len(d) > 1 and d[-1] == 0:
        d.pop()
    dec = tuple(D(c.numerator) / D(c.denominator) for c in d)
    if len(d) > 1 and routh_of_poly(Polynomial(dec)).verdict != "STABLE":
        raise EntradaInvalida(
            "valor final sin polos estables: el teorema no aplica")
    m = _grado(tuple(den)) - _grado(tuple(d))
    if m == 0:
        return Fraction(0)
    if m == 1:
        n0 = _eval(num, Fraction(0))
        d0 = _eval(tuple(d), Fraction(0))
        if d0 == 0:
            raise EntradaInvalida("0/0 en el valor final")
        return n0 / d0
    raise EntradaInvalida(
        f"integrador de orden {m}: sin valor final finito")


# --------------------------------------------------------------------------- #
# Álgebra de polinomios, pública para el resto de CI-2 (§4.8, ola 10)
# --------------------------------------------------------------------------- #

#: Los mismos exactos de arriba, con nombre público: la ola 10 (`laplace_circuito`)
#: construye funciones racionales en `s` (V(s) de un circuito) sobre ellos.
suma = _suma
resta = _resta
multiplica = _mul
divide = _divmod
evalua = _eval
deriva = _deriv
grado = _grado
limpia = _limpia


def mcd(a: Poli, b: Poli) -> Poli:
    """Máximo común divisor **mónico** de dos polinomios (Euclides exacto).

    El divisor de cero es el polinomio 1: simplificar por él no cambia nada.
    """
    a, b = _limpia(list(a)), _limpia(list(b))
    while not (len(b) == 1 and b[0] == 0):
        _coc, resto = _divmod(a, b)
        a, b = b, resto
    if len(a) == 1 and a[0] == 0:  # pragma: no cover - no ocurre con den ≠ 0
        return (_UNO,)
    return tuple(c / a[0] for c in a)


#: tabla de consulta (documentación con forma canónica, no motor: los
#: pares con parámetros simbólicos no se evalúan; lo evaluable va por
#: `fracciones_parciales` + `Termino.evalua`)
TABLA = (
    ("escalon", "1", "1/s"),
    ("rampa", "t", "1/s^2"),
    ("exponencial", "e^(-a·t)", "1/(s+a)"),
    ("t por exponencial", "t·e^(-a·t)", "1/(s+a)^2"),
    ("seno", "sin(w·t)", "w/(s^2+w^2)"),
    ("coseno", "cos(w·t)", "s/(s^2+w^2)"),
)


__all__ = ["divide", "deriva", "evalua", "factoriza", "factoriza_completa",
           "factoriza_total", "fracciones_parciales",
           "grado", "limpia", "mcd", "multiplica", "resta", "suma",
           "valor_final", "valor_inicial", "Poli", "Termino", "TABLA"]
