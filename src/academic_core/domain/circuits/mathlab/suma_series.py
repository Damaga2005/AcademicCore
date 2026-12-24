# SPDX-License-Identifier: MIT
"""Suma de series numericas, en el bloque escindido de ``convergencia_series.py``.

Spec: MATH_LAB ML-2 (T11), series numéricas y de potencias (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``convergencia_series.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: suma, SumaNumerica, suma_euler, suma_numerica, suma_parcial, suma_ampliada, suma_por_cola_integral.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.convergencia_base import Termino, _error, _no
from academic_core.domain.circuits.mathlab.convergencia_potencias import (
    _factor_alterno,
    _num,
    _w,
    cociente,
    convergencia,
    suma_potencias,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _bernoulli(m: int) -> Fraction:
    """Bₘ por Akiyama–Tanigawa (B₁ = +1/2; solo se usan los pares)."""
    a = [Fraction(0)] * (m + 1)
    for k in range(m + 1):
        a[k] = Fraction(1, k + 1)
        for j in range(k, 0, -1):
            a[j - 1] = j * (a[j - 1] - a[j])
    return a[0]


def _zeta_par(p: int) -> mx.Expr:
    """ζ(p) para p par: (−1)^{p/2+1}·B_p·(2π)^p/(2·p!) = q·π^p, q racional."""
    q = (-1) ** (p // 2 + 1) * _bernoulli(p) * Fraction(2 ** p, 2 * math.factorial(p))
    return mx.Mul(mx.Num(q), mx.Pow(mx.Const("pi"), mx.Num(Fraction(p))))


def _catalogo(T: "Termino", n0: int, trace: Trace) -> mx.Expr | None:
    """Sumas clásicas exactas: Σ c/nᵖ (p par) = c·ζ(p); con (−1)ⁿ, η(p) = (1 − 2^{1−p})ζ(p)
    y η(1) = ln 2; Σ (−1)ⁿ·c/(2n+1) desde 0 = c·π/4. Se suman desde el índice natural
    (1, o 0 en la de Leibniz) y se restan exactamente los términos que sobran."""
    var = T.var
    a = T.expr
    alt = _factor_alterno(a, var)
    nucleo = alt[1] if alt is not None else a
    alterna = alt is not None and alt[2]
    n = mx.Sym(var)
    candidatos = []
    for pot in range(1, 13):
        c = LM._limpio(mx.Mul(nucleo, mx.Pow(n, mx.Num(Fraction(pot)))))
        if not mx.depends(c, var) and mx.exact_value(c) is not None:
            candidatos.append(("p", pot, mx.exact_value(c)))
            break
    c_leibniz = LM._limpio(mx.Mul(nucleo, mx.Add(mx.Mul(mx.Num(Fraction(2)), n), mx.Num(Fraction(1)))))
    if not mx.depends(c_leibniz, var) and mx.exact_value(c_leibniz) is not None and alterna:
        candidatos.append(("leibniz", 1, mx.exact_value(c_leibniz)))
    for tipo, pot, c in candidatos:
        inicio = 0 if tipo == "leibniz" else 1
        a_ini = mx.exact_value(LM._limpio(mx.substitute(a, var, mx.Num(Fraction(inicio)))))
        if a_ini is None or c == 0:
            continue
        # a_inicio = c/(inicio-esimo denominador)·ε con ε = ±1 el signo del primer término
        den_ini = Fraction(1) if tipo == "leibniz" else Fraction(1)
        eps = 1 if a_ini * den_ini / c > 0 else -1
        if tipo == "leibniz":
            base = mx.Mul(mx.Num(Fraction(1, 4)), mx.Const("pi"))
            nombre = "Σ (−1)ⁿ/(2n+1) = π/4 (Leibniz)"
        elif alterna:
            if pot == 1:
                base, nombre = mx.Call("ln", (mx.Num(Fraction(2)),)), "Σ (−1)ⁿ⁺¹/n = ln 2"
            elif pot % 2 == 0:
                base = mx.Mul(mx.Num(1 - Fraction(1, 2 ** (pot - 1))), _zeta_par(pot))
                nombre = f"η({pot}) = (1 − 2^{1 - pot})·ζ({pot})"
            else:
                continue
        else:
            if pot % 2 or pot < 2:
                continue
            base, nombre = _zeta_par(pot), f"ζ({pot}) por los números de Bernoulli"
        if n0 < inicio:
            continue
        total: mx.Expr = mx.Mul(mx.Num(Fraction(eps) * abs(c)), base)
        for j in range(inicio, n0):
            total = mx.Sub(total, LM._limpio(mx.substitute(a, var, mx.Num(Fraction(j)))))
        total = LM._limpio(total)
        trace.regla("suma.catalogo", f"{nombre}; desde n = {n0}: Σ = {mx.pretty(total)}",
                    why="suma clásica con valor cerrado conocido; los términos anteriores al "
                        "índice pedido se restan exactamente")
        return total
    return None


def suma(T: Termino, n0: int = 1, trace: Trace | None = None) -> mx.Expr:
    trace = trace if trace is not None else Trace()
    if T.factoriales:
        v_amp = suma_ampliada(T, n0, trace)
        if v_amp is not None:
            return v_amp
        raise _no("suma con factoriales: sin forma cerrada en este motor (se da la suma "
                  "numérica con su cota)")
    var = T.var
    cat = _catalogo(T, n0, trace)
    if cat is not None:
        return cat
    razon = LM._limpio(cociente(T))
    if mx.depends(razon, var):
        # 3/2ⁿ⁺¹ ÷ 3/2ⁿ does not fold by itself: a constant ratio is its limit, checked
        valores = [mx.valor_real(razon, {var: k}) for k in (n0 + 1, n0 + 2, n0 + 5, n0 + 9)]
        try:
            lim = LM.limite(razon, var, "oo")
        except Exception:  # noqa: BLE001
            lim = None
        if lim is not None and lim.expr is not None and all(
                v is not None and abs(v - mx.valor_real(lim.expr, {})) < 1e-12 for v in valores):
            razon = lim.expr
    if not mx.depends(razon, var):
        r = mx.valor_real(razon, {})
        if r is None or abs(r) >= 1:
            raise _error("DIVERGES", f"geométrica de razón {mx.text(razon)} con |r| ≥ 1: diverge")
        primero = LM._limpio(mx.substitute(T.expr, var, mx.Num(Fraction(n0))))
        s = LM._limpio(mx.Div(primero, mx.Sub(mx.Num(Fraction(1)), razon)))
        trace.regla("suma.geometrica", f"razón r = {mx.text(razon)}, primer término "
                                       f"{mx.text(primero)}: Σ = a/(1 − r) = {mx.text(s)}")
        return s
    try:
        return _telescopica(T.expr, var, n0, trace)
    except UnsupportedError:
        v_amp = suma_ampliada(T, n0, trace)
        if v_amp is not None:
            return v_amp
        raise



def _en_simples(a: mx.Expr, var: str, n0: int) -> list[tuple[Fraction, Fraction]]:
    """a(n) = Σ Aᵢ/(n − xᵢ), si se cancela al sumar: [(Aᵢ, xᵢ)]."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import raices as RZ

    razon = P.as_ratio(a, var)
    if razon is None:
        raise _no("no es geométrica ni racional en n: no sé sumarla en forma cerrada")
    num = RZ._polinomio_de(P.to_expr(razon.numerator), var)
    den = RZ._polinomio_de(P.to_expr(razon.denominator), var)
    if num is None or den is None or len(num) >= len(den) - 1:
        raise _no("el término racional no decrece como 1/n² o más: no es telescópica sumable")
    raices = RZ.raices_polinomio(den).raices
    if len(raices) != len(den) - 1 or any(r.multiplicidad > 1 or not r.exacta for r in raices):
        raise _no("el denominador no se descompone en factores lineales racionales simples")
    dden = [c * k for k, c in enumerate(den)][1:]
    sumandos = []
    for r in raices:
        x = mx.exact_value(r.valor)
        if x is None:
            raise _no("raíz irracional del denominador: no telescopa a un número racional")
        A = RZ._eval(num, x) / RZ._eval(dden, x)
        sumandos.append((A, x))                 # A/(n − x)
    if sum(A for A, _ in sumandos) != 0:
        raise _no("ΣAᵢ ≠ 0: la serie no telescopa")
    # telescopa si las raíces difieren en enteros (x = c + mᵢ con c común); con la
    # digamma, Σₙ Σᵢ Aᵢ/(n − xᵢ) = −Σᵢ Aᵢ·ψ(n₀ − xᵢ) y las diferencias ψ(b + k) − ψ(b)
    # = Σ_{j<k} 1/(b + j) son racionales (antes solo se admitían raíces enteras)
    frac = {x - math.floor(x) for _, x in sumandos}
    if len(frac) != 1:
        raise _no("las raíces no difieren en enteros: no telescopa")
    if any(n0 - x <= 0 for _, x in sumandos):
        raise _no("un término anula el denominador dentro del rango de la suma")
    return sumandos


def telescopica_hasta(a: mx.Expr, var: str, n0: int, hasta: mx.Expr, trace: Trace) -> mx.Expr:
    """Σ_{n=n0}^{N} a(n) = un número − lo que queda sin cancelar al final."""
    sumandos = _en_simples(a, var, n0)
    c = max(x for _, x in sumandos)
    fijo, cola = Fraction(0), {}
    for coef, x in sumandos:
        for j in range(int(c - x)):
            fijo += -coef / (n0 + j - c)
            cola[j + 1 - c] = cola.get(j + 1 - c, Fraction(0)) + coef
    suma: mx.Expr = _num(fijo)
    for d, coef in sorted(cola.items()):
        if coef:
            suma = mx.Sub(suma, mx.Div(_num(-coef), mx.Add(hasta, _num(d))))
    trace.regla("suma.fracciones", "El término se parte: " + " + ".join(f"{mx.pretty(_num(A)) if A > 0 else f'({mx.pretty(_num(A))})'}/{f'({var} {chr(45) if x > 0 else chr(43)} {abs(x)})' if x else var}" for A, x in sorted(sumandos, key=lambda s: -s[1])), why="en fracciones simples se ve qué se cancela")
    trace.regla("suma.telescopica", f"Quedan los primeros, {fijo}, y los últimos: {mx.pretty(suma)}", why="cada resta se cancela con la suma de un término posterior")
    return suma


def _telescopica(a: mx.Expr, var: str, n0: int, trace: Trace) -> mx.Expr:
    sumandos = _en_simples(a, var, n0)
    trace.regla("suma.fracciones", "aₙ = " + " + ".join(f"({A})/(n − ({x}))" for A, x in sumandos),
                why="fracciones simples sobre las raíces del denominador")
    b = min(n0 - x for _, x in sumandos)
    total = Fraction(0)
    for A, x in sumandos:
        k = int(n0 - x - b)
        total -= A * sum((1 / (b + j) for j in range(k)), Fraction(0))
    trace.regla("suma.telescopica", f"Σ = −Σ Aᵢ·[ψ(n₀ − xᵢ) − ψ(b)] = {total}",
                why="las colas se cancelan al tender N a ∞ porque ΣAᵢ = 0")
    return _num(total)


@dataclass(frozen=True)
class SumaNumerica:
    valor: float
    cota: float          # |S − S_N| ≤ cota
    N: int
    q: float             # |aₙ₊₁/aₙ| ≤ q < 1 desde N

    def texto(self) -> str:
        if self.q >= 1:
            return (f"Σ ≈ {self.valor:.12g} (error estimado ≈ {self.cota:.2g}: S_N con "
                    f"N = {self.N} y la cola por su integral)")
        return (f"Σ ≈ {self.valor:.12g} (|error| ≤ {self.cota:.2g}: S_N con N = {self.N} "
                f"y la cola mayorada por la geométrica de razón {self.q:.3g})")


def suma_euler(T: Termino, n0: int, trace: Trace, tol: float = 1e-12) -> SumaNumerica | None:
    """Aceleración de Euler para series alternadas: Σ(−1)ⁿ·aₙ = Σ Δᵏa₀/2ᵏ⁺¹.

    La cota de Leibniz (|a_{N+1}|) no sirve como tolerancia: el cociente de una
    alternada tiende a 1, así que llegar a 1e-12 por términos pediría ~10¹² de
    ellos. La transformación de Euler convierte la alternada en una serie de
    razón 1/2, y entonces |cola| ≤ a₀/2^K con K transformaciones: cuarenta y
    pico bastan para 1e-12, y además con signo positivo.

    Se exige alternancia estricta y |aₙ| no creciente; la cota usa que, con aₙ
    decreciente y convexa, |Δᵏa₀| ≤ a₀ —igual que la vía geométrica, el criterio
    se comprueba sobre una ventana y no se demuestra, así que el sello sigue
    siendo «solo numérico».
    """
    # ventana inicial: |aₙ|, que es lo que la transformación consume
    seq: list[float] = []
    for n in range(n0, n0 + 220):
        v = T.valor(n)
        if v is None or v == 0:
            break
        seq.append(v)
    if len(seq) < 30:
        return None
    # alternancia estricta y |aₙ| no creciente
    for i in range(len(seq) - 1):
        if seq[i] * seq[i + 1] >= 0:
            return None
        if abs(seq[i + 1]) > abs(seq[i]):
            return None
    magnitudes = [abs(v) for v in seq]

    fila = list(magnitudes)      # Δ⁰aⱼ = aⱼ
    total, K, cota = 0.0, 0, float("inf")
    for k in range(len(fila)):
        d = fila[0]
        total += d / 2 ** (k + 1)
        K = k + 1
        cota = magnitudes[0] / 2 ** K     # |cola| ≤ a₀/2^K
        if cota <= tol:
            break
        fila = [fila[i] - fila[i + 1] for i in range(len(fila) - 1)]
        if not fila:
            return None
    if cota > tol:
        return None
    # el signo: la serie empieza por el signo del primer término
    if seq[0] < 0:
        total = -total
    trace.regla("suma.euler",
                f"Σ(−1)ⁿ·aₙ por transformación de Euler con K = {K}: "
                f"S ≈ {total:.15g}; |cola| ≤ a₀/2^K = {magnitudes[0]:.4g}/{2 ** K} "
                f"= {cota:.2g}",
                why="aceleración de Euler: una alternada se reescribe como serie de "
                    "razón 1/2 con diferencias finitas, y así la cota de la cola es "
                    "geométrica en vez de tener que esperar a que aₙ sea diminuto")
    return SumaNumerica(total, cota, n0 + K - 1, 0.5)


def suma_numerica(T: Termino, n0: int = 1, trace: Trace | None = None,
                  tol: float = 1e-12) -> SumaNumerica:
    """S_N más una cota de la cola. Primero la aceleración de Euler (alternadas, con
    cota a₀/2^K); si no, la geométrica |a_{N+1}|/(1 − q) con |aₙ₊₁/aₙ| → q < 1. El
    límite del cociente se calcula exacto (tiene que ser < 1); que el cociente no
    crezca desde N se comprueba en una ventana de 200 términos, no se demuestra: el
    resultado es solo numérico."""
    trace = trace if trace is not None else Trace()
    euler = suma_euler(T, n0, trace, tol)
    if euler is not None:
        return euler
    try:
        lim = LM.limite(cociente(T), T.var, "oo")
        L = abs(float(mx.valor_real(lim.expr, {}))) if lim.expr is not None else None
    except (UnsupportedError, ValidationError, TypeError, ValueError):
        L = None
    if L is None or not L < 1:
        raise _no("sin forma cerrada y sin cociente que tienda a un valor < 1: no hay "
                  "cota de la cola que dar")
    s, n = 0.0, n0
    terminos = []
    while n < n0 + 5000:
        v = T.valor(n)
        if v is None:
            break
        terminos.append(v)
        s += v
        if len(terminos) >= 2 and terminos[-2] != 0:
            q = abs(terminos[-1] / terminos[-2])
            # la ventana solo se mira cuando la cola ya parece pequeña
            ventana: list[float] = []
            if q < 1 and abs(v) * q / (1 - q) <= tol * max(1.0, abs(s)):
                # hasta 200 términos, o hasta donde se pueden evaluar (Γ desborda en 171!)
                for k in range(n, n + 201):
                    w = T.valor(k)
                    if w is None:
                        break
                    ventana.append(w)
            if len(ventana) > 20:
                razones = [abs(ventana[i + 1] / ventana[i]) if ventana[i] else 0.0
                           for i in range(len(ventana) - 1)]
                if all(r <= q * (1 + 1e-12) for r in razones):
                    cota = abs(ventana[1]) / (1 - q)
                    if cota <= tol * max(1.0, abs(s)):
                        trace.regla("suma.numerica",
                                    f"S_{n} ≈ {s:.15g}; |aₙ₊₁/aₙ| ≤ {q:.4g} desde n = {n} "
                                    f"(comprobado en {len(razones)} términos) "
                                    f"⇒ |cola| ≤ |a_{n + 1}|/(1 − q) ≤ {cota:.2g}",
                                    why="sin forma cerrada: la suma parcial más una cota "
                                        "de lo que falta, mayorado por una geométrica "
                                        f"(el cociente tiende a {L:.4g} < 1)")
                        return SumaNumerica(s, cota, n, q)
        n += 1
    raise _no("la cola no baja de la tolerancia en los términos que se pueden evaluar")


def suma_parcial(T: Termino, n0: int, N: int) -> float | None:
    """S_N; stops early once the terms are below rounding (a geometric series would
    overflow 2ⁿ long before N = 10⁵, after its terms stopped mattering)."""
    s, pequenos = 0.0, 0
    for n in range(n0, N + 1):
        v = T.valor(n)
        if v is None:
            return s if pequenos >= 20 else None
        s += v
        pequenos = pequenos + 1 if abs(v) < 1e-17 * max(1.0, abs(s)) else 0
        if pequenos >= 50:
            break
    return s


# ---------------------------------------------------------------------------
# auditoría 2026-10-12: más sumas exactas, divergencia dicha y p-series numéricas
# ---------------------------------------------------------------------------

def _exacto_en(T: Termino, n: int) -> Fraction | None:
    try:
        v = mx.exact_value(LM._limpio(mx.substitute(T.expr, T.var, mx.Num(Fraction(n)))))
    except (ArithmeticError, ValueError, TypeError, UnsupportedError, ValidationError):
        return None
    return v if isinstance(v, Fraction) else None


def _polinomio_por_geometrica(T: Termino, n0: int, trace: Trace) -> mx.Expr | None:
    """Σ_{n≥n0} P(n)·rⁿ con P polinomio (grado ≤ 8) y r racional, |r| < 1.

    Con P en la base de Newton, P(n) = Σⱼ Δʲq(n0)·C(n − n0, j), y
    Σ_{m≥0} C(m, j)·rᵐ = rʲ/(1 − r)ʲ⁺¹ (derivar j veces la geométrica), así que
    Σ = r^{n0}·Σⱼ Δʲq(n0)·rʲ/(1 − r)ʲ⁺¹, exacta en racionales."""
    if T.factoriales:
        return None
    try:
        lim = LM.limite(cociente(T), T.var, "oo")
        r = mx.exact_value(lim.expr) if lim.expr is not None else None
    except Exception:  # noqa: BLE001 - sin razón límite no es este caso
        return None
    if not isinstance(r, Fraction) or r == 0 or abs(r) >= 1:
        return None
    q = []
    for n in range(n0, n0 + 12):
        a = _exacto_en(T, n)
        if a is None:
            return None
        q.append(a / r ** n)
    # diferencias finitas: la de orden d + 1 se anula en toda la ventana
    filas = [q]
    while len(filas) <= 9 and any(filas[-1]):
        f = filas[-1]
        filas.append([f[i + 1] - f[i] for i in range(len(f) - 1)])
    if any(filas[-1]) or len(filas[-1]) < 3:
        return None
    grado = len(filas) - 2
    total = sum((filas[j][0] * r ** j / (1 - r) ** (j + 1) for j in range(grado + 1)),
                Fraction(0)) * r ** n0
    trace.regla("suma.polinomio_geometrica",
                f"aₙ = P(n)·({r})ⁿ con P de grado {grado}: Σ = r^n₀·Σⱼ Δʲq·rʲ/(1 − r)ʲ⁺¹ "
                f"= {total}",
                why="derivar la geométrica Σrⁿ = 1/(1 − r) da Σ C(n, j)·rⁿ = rʲ/(1 − r)ʲ⁺¹; "
                    "P en la base de Newton se suma término a término")
    return _num(total)


def _reindexada(T: Termino, n0: int, trace: Trace) -> mx.Expr | None:
    """Prueba el catálogo con n → n + k: Σ_{n≥1} (−1)ⁿ⁺¹/(2n − 1) es Leibniz desde 0."""
    if T.factoriales:
        return None
    for k in (1, 2, 3, -1, -2):
        if n0 - k < 0:
            continue
        nueva = LM._limpio(mx.substitute(T.expr, T.var, mx.Add(mx.Sym(T.var), mx.Num(Fraction(k)))))
        t = Trace()
        cat = _catalogo(Termino(nueva, (), T.var), n0 - k, t)
        if cat is not None:
            trace.regla("suma.reindexa", f"m = n − {k}: Σ_{{m≥{n0 - k}}} {mx.text(nueva)}",
                        why="el mismo sumatorio con el índice desplazado cae en una suma "
                            "clásica del catálogo")
            trace.steps.extend(t.steps)
            return cat
    return None


def _base_geometrica(T: Termino) -> Fraction | None:
    """b si aₙ lleva un factor bⁿ con b racional (2ⁿ/n! → 2)."""
    for nodo in _todos(T.expr):
        if isinstance(nodo, mx.Pow) and nodo.exponent == mx.Sym(T.var):
            b = mx.exact_value(nodo.base)
            if isinstance(b, Fraction) and b not in (0, 1, -1):
                return b
    return None


def _todos(e):
    yield e
    for h in ("left", "right", "arg", "base", "exponent"):
        c = getattr(e, h, None)
        if isinstance(c, mx.Expr):
            yield from _todos(c)
    for a in getattr(e, "args", ()) or ():
        if isinstance(a, mx.Expr):
            yield from _todos(a)


def _quita_factor_geometrico(e: mx.Expr, base: Fraction, var: str) -> mx.Expr:
    """Elimina el factor base^n de la expresión reemplazándolo por 1."""
    if isinstance(e, mx.Pow) and e.exponent == mx.Sym(var):
        b = mx.exact_value(e.base)
        if b == base:
            return mx.Num(Fraction(1))
    if isinstance(e, mx.Mul):
        return mx.Mul(_quita_factor_geometrico(e.left, base, var), _quita_factor_geometrico(e.right, base, var))
    if isinstance(e, mx.Div):
        return mx.Div(_quita_factor_geometrico(e.left, base, var), _quita_factor_geometrico(e.right, base, var))
    if isinstance(e, mx.Add):
        return mx.Add(_quita_factor_geometrico(e.left, base, var), _quita_factor_geometrico(e.right, base, var))
    if isinstance(e, mx.Sub):
        return mx.Sub(_quita_factor_geometrico(e.left, base, var), _quita_factor_geometrico(e.right, base, var))
    if isinstance(e, mx.Neg):
        return mx.Neg(_quita_factor_geometrico(e.arg, base, var))
    return e


def _como_potencias_en_1(T: Termino, n0: int, trace: Trace) -> mx.Expr | None:
    """Σ aₙ = f(x₀) con f(x) = Σ cₙ·xⁿ cuando f es una serie de Taylor reconocida
    (Σ1/n! = e, Σ(−1)ⁿ/(2n+1)! = sen 1, Σ1/(n·5ⁿ) = −ln(4/5)...).
    Solo si la serie numérica converge (teorema de Abel)."""
    x = "x" if "x" not in mx.variables(T.expr) else "ξ"
    try:
        if not convergencia(T, n0, Trace()).converge:
            return None
    except (UnsupportedError, ValidationError):
        return None
    n = mx.Sym(T.var)
    base_b = _base_geometrica(T)
    puntos = [Fraction(1)]
    if base_b is not None:
        puntos.extend([base_b, Fraction(1, base_b)])
        if -base_b != base_b:
            puntos.extend([-base_b, -Fraction(1, base_b)])

    # Si hay cociente límite racional no nulo con |r| < 1
    try:
        lim = LM.limite(cociente(T), T.var, "oo")
        r_lim = mx.exact_value(lim.expr) if lim.expr is not None else None
        if isinstance(r_lim, Fraction) and r_lim != 0 and abs(r_lim) < 1 and r_lim not in puntos:
            puntos.append(r_lim)
            if -r_lim not in puntos:
                puntos.append(-r_lim)
    except Exception:
        pass

    intentos = []
    for punto in puntos:
        for p_exp in (
            n,
            mx.Mul(mx.Num(Fraction(2)), n),
            mx.Add(mx.Mul(mx.Num(Fraction(2)), n), mx.Num(Fraction(1))),
        ):
            intentos.append((mx.Pow(mx.Sym(x), p_exp), punto))

    f = v = punto_exito = None
    for potencia, punto in intentos:
        if punto == 1:
            expr = T.expr
        elif punto.numerator == 1:
            expr = LM._limpio(_quita_factor_geometrico(T.expr, Fraction(1, punto), T.var))
        elif punto.denominator == 1:
            expr = LM._limpio(_quita_factor_geometrico(T.expr, punto, T.var))
        else:
            expr = LM._limpio(mx.Div(T.expr, mx.Pow(mx.Num(punto), n)))
        Tx = Termino(mx.Mul(expr, potencia), T.factoriales, T.var)
        t = Trace()
        try:
            f = suma_potencias(Tx, x, n0, t)
            v = LM._limpio(mx.substitute(f, x, mx.Num(punto)))
        except (UnsupportedError, ValidationError, ArithmeticError, ValueError, TypeError):
            f = v = None
            continue
        if mx.valor_real(v, {}) is not None:
            punto_exito = punto
            break
        f = v = None
    if v is None:
        return None
    trace.steps.extend(t.steps)
    trace.regla("suma.abel", f"Σ aₙ·xⁿ = {mx.text(f)}; en x = {punto_exito}: Σ aₙ = {mx.pretty(v)}",
                why=f"la serie numérica es la de potencias evaluada en x = {punto_exito} dentro de su intervalo de convergencia")
    return v



def suma_ampliada(T: Termino, n0: int, trace: Trace) -> mx.Expr | None:
    for via in (_polinomio_por_geometrica, _reindexada, _como_potencias_en_1):
        try:
            v = via(T, n0, trace)
        except (UnsupportedError, ValidationError, ArithmeticError, ValueError, TypeError):
            v = None
        if v is not None:
            return v
    return None


def suma_por_cola_integral(T: Termino, n0: int, trace: Trace) -> SumaNumerica:
    """aₙ ~ c·nᵖ con p < −1 (Σ1/n³, Σ1/(n²+ln n)…): S_N + ∫_{N+½}^∞ c·xᵖ dx, con N y
    2N; la diferencia entre ambas estimaciones es el error que se declara."""
    if T.factoriales:
        raise _no("p-serie con factoriales")
    t = LM.principal(_w(T.expr, T.var))
    if not isinstance(t, LM.Termino) or isinstance(t, LM._CeroAcotado):
        raise _no("no sé el comportamiento asintótico del término")
    q, p, r, s = t.escala
    if q != 0 or s != 0 or p > -1 or (p == -1 and r >= -1):
        raise _no("sin cota de la cola: el término no es c·nᵖ·(ln n)ʳ con p < −1, "
                  "o p = −1 y r < −1")
    c, pf, rf = t.valor_c, float(p), float(r)

    def cola(M: float) -> float:
        if pf == -1:  # ∫ c/(x·lnʳ x) = c·ln(M)^{r+1}/(−(r+1))
            return c * math.log(M) ** (rf + 1) / -(rf + 1)
        if rf == 0:
            return c * M ** (pf + 1) / -(pf + 1)
        # x = M·eᵘ: ∫₀^∞ c·Mᵖ⁺¹·e^{(p+1)u}·(ln M + u)ʳ du, Simpson (decae exponencialmente)
        U = 40.0 / -(pf + 1)
        k = 4000
        h = U / k
        g = [c * M ** (pf + 1) * math.exp((pf + 1) * i * h) * (math.log(M) + i * h) ** rf
             for i in range(k + 1)]
        return h / 3 * (g[0] + g[-1] + 4 * sum(g[1:-1:2]) + 2 * sum(g[2:-1:2]))

    def estimacion(N: int) -> float | None:
        S = 0.0
        for n in range(n0, N + 1):
            v = T.valor(n)
            if v is None:
                return None
            S += v
        return S + cola(N + 0.5)

    N = n0 + 4000
    e1, e2 = estimacion(N // 2), estimacion(N)
    if e1 is None or e2 is None:
        raise _no("el término no se puede evaluar en la ventana")
    err = max(abs(e2 - e1), 1e-15 * abs(e2))
    trace.regla("suma.cola_integral",
                f"aₙ ~ {t.valor_c:.6g}·n^{p}·(ln n)^{r}: S_N + ∫_(N+½)^∞ c·xᵖ dx con N = {N} ≈ {e2:.15g}; "
                f"con N = {N // 2}: {e1:.15g}",
                why="sin forma cerrada: la cola de una p-serie se aproxima por su integral "
                    "(regla del punto medio) y el cambio al doblar N estima el error")
    return SumaNumerica(e2, err, N, 1.0)
