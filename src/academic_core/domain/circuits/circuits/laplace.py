# SPDX-License-Identifier: MIT
"""CI-2 ola 4 (§4.8, base): tabla de Laplace, fracciones parciales y vuelta.

Polinomios con coeficientes `Fraction` exactos (tuplas de mayor a menor
grado), nunca Decimal ni float: las raíces racionales salen por divisores
del término independiente, los residuos por cover-up y derivadas, y las
cuadráticas irreducibles por completar cuadrados. Lo que no sale exacto
(grado alto sin raíces racionales, impropia más allá de δ) se rehúsa con
motivo, no se aproxima en silencio.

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


def factoriza(den: Poli):
    """Lineales (con multiplicidad) + como mucho una cuadrática irreducible.

    Devuelve ([(raíz, mult)], cuadrática|None). Sin raíces racionales y
    grado > 2: se rehúsa (motivo + alternativa numérica).
    """
    resto = list(den)
    lineales: list[tuple[Fraction, int]] = []
    # Se buscan de nuevo solo cuando se agotan las encontradas: con término
    # independiente 0 el método de divisores solo propone 0 y el resto aparece
    # tras dividir por s (como antes); por Sturm salen todas de una vez y la
    # búsqueda cara no se repite por cada raíz
    pendientes: list[Fraction] = []
    while len(resto) > 1:
        if not pendientes:
            pendientes = list(_raices_racionales(tuple(resto)))
            if not pendientes:
                break
        r = pendientes.pop(0)
        if _eval(tuple(resto), r) != 0:
            continue
        mult = 0
        while len(resto) > 1 and _eval(tuple(resto), r) == 0:
            coc, rem = _divmod(tuple(resto), (_UNO, -r))
            if any(rem):
                break
            resto = list(coc)
            mult += 1
        lineales.append((r, mult))
    if len(resto) - 1 > 2:
        raise EntradaInvalida(
            f"grado {len(resto) - 1} sin raíces racionales: no factoriza "
            f"exacto (alternativa: raíces numéricas de control/poly)")
    if len(resto) - 1 == 2:
        a, b, c = resto
        if b * b - 4 * a * c >= 0:
            raise EntradaInvalida("cuadrática con raíces reales no vistas")
        return lineales, (a, b, c)
    if len(resto) - 1 == 1:
        # lineal sin raíz racional aparente: imposible salvo degeneración
        raise EntradaInvalida("lineal residual sin raíz: degenerado")
    return lineales, None


@dataclass(frozen=True)
class Termino:
    """Un sumando de la antitransformada, evaluable en Decimal."""

    kind: str       # "exp" | "t_exp" | "sen_cos" | "delta"
    params: tuple   # Fractions según kind
    formula: str = ""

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
            if self.kind == "delta":
                return Decimal(0)  # δ solo pesa en t = 0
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
        raise EntradaInvalida(f"término {self.kind!r}")


def fracciones_parciales(num: Poli, den: Poli, traza=None
                         ) -> tuple[list, Poli]:
    """Descompone N/D en términos + resto polinómico (δ si es constante).

    Cada residuo por cover-up o derivadas, cada cuadrática por coeficientes
    indeterminados. Devuelve ([Termino], resto).
    """
    num = _limpia([Fraction(c) for c in num])
    den = _limpia([Fraction(c) for c in den])
    if den == (Fraction(0),):
        raise EntradaInvalida("denominador nulo")
    coc, resto = _divmod(num, den)
    if _grado(coc) > 0:
        raise EntradaInvalida(
            f"impropia con cociente de grado {_grado(coc)}: deltas de orden "
            f"superior fuera de alcance")
    terminos: list[Termino] = []
    if coc and coc != (Fraction(0),):
        k = coc[0]
        terminos.append(Termino("delta", (k,), f"{k}·δ(t)"))
        if traza is not None:
            traza.anade("FORMULATE", "LAPLACE", "parte polinómica",
                        despues=f"{k}·δ(t)",
                        motivo="impropia en una constante")
    resto = resto if any(resto) else (Fraction(0),)
    if resto == (Fraction(0),):
        return terminos, resto
    lineales, cuad = factoriza(den)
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
    if cuad is not None:
        a, b, c = cuad
        # (A·s+B)/(a·s²+b·s+c) por coeficientes indeterminados sobre lo
        # que queda tras quitar las partes lineales ya emitidas
        resto2 = _resta_emitidos(resto, den, terminos)
        A, B = _ajusta_cuadratica(resto2, den, cuad)
        sig = -b / (2 * a)
        w2 = c / a - sig * sig
        if w2 <= 0:  # pragma: no cover - factoriza la declara irreducible
            raise EntradaInvalida("cuadrática degenerada")
        # (A/a)(s−σ)/((s−σ)²+ω²) + (B/a+(A/a)σ)/((s−σ)²+ω²)
        k_cos = A / a
        k_sin = B / a + k_cos * sig
        # ω = √(w2); si w2 no es entero, el paréntesis evita leer √3/4.
        w = f"√{w2}" if w2.denominator == 1 else f"√({w2})"
        terminos.append(Termino(
            "sen_cos", (k_cos, k_sin, sig, w2),
            f"e^({sig}·t)·({k_cos}·cos({w}·t)"
            f"+({k_sin}/{w})·sin({w}·t))"))
        if traza is not None:
            traza.anade("SOLVE", "LAPLACE", "cuadrática irreducible",
                        despues=f"({A}·s+{B})/({a}·s²+{b}·s+{c})",
                        motivo="coeficientes indeterminados + completar "
                               "cuadrado")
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


def _resta_emitidos(resto: Poli, den: Poli, terminos: list) -> Poli:
    """Lo que queda del numerador tras quitar todo lo emitido.

    Cada término vuelve a su forma racional exacta: exp k/(s+a) resta
    k·D/(s+a); t_exp con k·t^p·e^(−at) resta k·p!·D/(s+a)^(p+1).
    """
    num = list(resto)
    for t in terminos:
        if t.kind == "exp":
            k, a = t.params
            q, _rr = _divmod(den, (_UNO, a))
            num = list(_resta(tuple(num), _por_esc(q, k)))
        elif t.kind == "t_exp":
            from math import factorial
            k, a, pot = t.params
            q, _rr = _divmod(den, _potencia((_UNO, a), int(pot) + 1))
            num = list(_resta(
                tuple(num),
                _por_esc(q, k * Fraction(factorial(int(pot))))))
    return _limpia(num)


def _potencia(p: Poli, n: int) -> Poli:
    out: Poli = (_UNO,)
    for _ in range(n):
        out = _mul(out, p)
    return out


def _ajusta_cuadratica(resto: Poli, den: Poli, cuad: tuple
                       ) -> tuple[Fraction, Fraction]:
    """A, B de (A·s+B)/(a·s²+b·s+c) sabiendo que el resto solo la contiene
    a ella: iguala A·s+B con resto/M donde M = D/cuadrática."""
    a, b, c = cuad
    m, rr = _divmod(den, cuad)
    if any(rr):
        raise EntradaInvalida("la cuadrática no divide al denominador")
    # resto = (A·s+B)·M  →  sistema 2×2 en dos puntos exactos (0 y 1)
    import itertools
    r0 = _eval(resto, Fraction(0))
    r1 = _eval(resto, Fraction(1))
    m0 = _eval(m, Fraction(0))
    m1 = _eval(m, Fraction(1))
    # B·m0 = r0 ; (A+B)·m1 = r1
    if m0 == 0:
        # M(0) = 0: usa s = 2 en vez de 0
        r0 = _eval(resto, Fraction(2))
        m0 = _eval(m, Fraction(2))
        # 2A+B = r0/m0 ; A+B = r1/m1
        A = r0 / m0 - r1 / m1
        B = r1 / m1 - A
    else:
        B = r0 / m0
        A = r1 / m1 - B
    return A, B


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
    """f(∞) = lim s→0 s·F(s). Exige polos estables (Routh certificado);
    con integrador doble o más no hay valor finito."""
    from decimal import Decimal as D
    from academic_core.domain.circuits.control.poly import Polynomial
    from academic_core.domain.circuits.control.stability import (
        routh_of_poly,
    )
    num = _limpia([Fraction(c) for c in num])
    den = _limpia([Fraction(c) for c in den])
    dec = tuple(D(c.numerator) / D(c.denominator) for c in den)
    if routh_of_poly(Polynomial(dec)).verdict != "STABLE":
        raise EntradaInvalida(
            "valor final sin polos estables: el teorema no aplica")
    # s·N/D en s = 0: quita factores s del denominador
    d = list(den)
    while len(d) > 1 and d[-1] == 0:
        d.pop()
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


__all__ = ["divide", "deriva", "evalua", "factoriza", "fracciones_parciales",
           "grado", "limpia", "mcd", "multiplica", "resta", "suma",
           "valor_final", "valor_inicial", "Poli", "Termino", "TABLA"]
