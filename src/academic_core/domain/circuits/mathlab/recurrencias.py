# SPDX-License-Identifier: MIT
"""Recurrencias lineales, teorema maestro y ruina, en el bloque escindido de ``discreta.py`` (§17).

Spec: MATH_LAB ML-17, bloque 8 (§8.2 G) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``discreta.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: recurrencia_lineal, teorema_maestro, ruina.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab.discreta_base import _Q, _error, _no
from academic_core.domain.circuits.mathlab.trace import Trace


def recurrencia_lineal(a, b, c, f0, f1, n, trace: Trace | None = None) -> dict:
    """f_n = a·f_{n−1} + b·f_{n−2} + c, con f_0, f_1: forma cerrada + iteración.

    Forma cerrada por la ecuación característica r² = a·r + b más una solución
    particular de la constante c; la iteración es el segundo camino. Con raíces
    racionales la comprobación es exacta; si no, numérica.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.rec_caracteristica",
                 "característica r² − a·r − b = 0 → solución general + particular "
                 "de la constante → α, β por f₀ y f₁",
                 why="una recurrencia lineal de coeficientes constantes se resuelve "
                     "como una EDO lineal: homogénea por raíces, particular por "
                     "tanteo (§4.12)")
    a, b, c = _Q(a), _Q(b), _Q(c)
    f0, f1 = _Q(f0), _Q(f1)
    n = int(_Q(n))
    if n < 0:
        raise _error("BAD_INPUT", "n ≥ 0")
    if b == 0:
        raise _error("BAD_INPUT", "b = 0: es de primer orden, no de segundo")
    it = [f0, f1]
    for _ in range(max(0, n - 1)):
        it.append(a * it[-1] + b * it[-2] + c)
    # solución particular de la constante c (resonancia si r = 1 es raíz)
    if 1 - a - b != 0:
        cp, fp = c / (1 - a - b), ""
        part = lambda k: cp                                    # noqa: E731
    elif a + 2 * b != 0:
        cp, fp = c / (a + 2 * b), "n"
        part = lambda k: cp * k                                # noqa: E731
    else:
        cp, fp = c / 2, "n²"
        part = lambda k: cp * k * k                            # noqa: E731
    D = a * a + 4 * b
    raiz = _raiz_racional(D)
    exacta = raiz is not None
    if exacta:
        r1, r2 = (a + raiz) / 2, (a - raiz) / 2
    else:
        import cmath
        rr = cmath.sqrt(complex(float(D)))
        r1, r2 = (float(a) + rr) / 2, (float(a) - rr) / 2
    g0, g1 = f0 - part(0), f1 - part(1)
    if D == 0:                                  # raíz doble: (α + β·n)·rⁿ
        al = g0
        be = g1 / r1 - al
        hom = lambda k: (al + be * k) * r1 ** k            # noqa: E731
        pot = "" if r1 == 1 else f"({_fq(r1)})ⁿ"
        terminos = [(al, pot), (be, ("n·" + pot) if pot else "n")]
    else:
        be = (g1 - g0 * r1) / (r2 - r1)
        al = g0 - be
        hom = lambda k: al * r1 ** k + be * r2 ** k        # noqa: E731
        if exacta:
            terminos = [(al, "" if r1 == 1 else f"({_fq(r1)})ⁿ"),
                        (be, "" if r2 == 1 else f"({_fq(r2)})ⁿ")]
        else:
            terminos = []
    if exacta:
        cerrada = _suma_texto(terminos + [(cp, fp)])
    else:
        rad = f"√{_fq(D)}" if D > 0 else f"i·√{_fq(-D)}"
        cerrada = ("α·r₁ⁿ + β·r₂ⁿ" + (f" + {_fq(cp)}" + (f"·{fp}" if fp else "") if cp else "")
                   + f", con r₁,₂ = ({_fq(a)} ± {rad})/2, α ≈ {_c(al)}, "
                     f"β ≈ {_c(be)}").replace("+ -", "− ")
    trace.regla("sen.rec_cerrada", f"f_n = {cerrada}",
                why="α y β salen de imponer f₀ y f₁ a la solución general")
    # segundo camino: la iteración, término a término
    for k in range(min(n, 60) + 1):
        v = hom(k) + part(k)
        if exacta:
            if v != it[k]:
                raise _error("DISCREPANT", f"forma cerrada ≠ iteración en n = {k}")
        elif abs(complex(v) - float(it[k])) > 1e-6 * max(1.0, abs(float(it[k]))):
            raise _error("DISCREPANT", f"forma cerrada ≠ iteración en n = {k}")
    trace.verificacion("sen.rec_iteracion",
                       f"f_{n} = {it[n]}: la forma cerrada coincide con la iteración "
                       f"en n = 0…{min(n, 60)}")
    vals = (r1, r2) if exacta else None
    return {"f_n": it[n], "raices": vals, "cerrada": cerrada}


def _raiz_racional(q):
    """√q si es racional (q ≥ 0 con numerador y denominador cuadrados); si no, None."""
    if q < 0:
        return None
    rn, rd = math.isqrt(q.numerator), math.isqrt(q.denominator)
    if rn * rn == q.numerator and rd * rd == q.denominator:
        return Fraction(rn, rd)
    return None


def _c(v) -> str:
    v = complex(v)
    return f"{v.real:.6g}" if abs(v.imag) < 1e-12 * max(1.0, abs(v)) else f"{v:.6g}"


def _suma_texto(terminos) -> str:
    """Σ coef·factor sin ceros, sin «1·», sin «+ −» y sin «(1)ⁿ»."""
    partes = []
    for coef, factor in terminos:
        coef = Fraction(coef)
        if coef == 0:
            continue
        mag = _fq(abs(coef))
        cuerpo = mag if not factor else factor if mag == "1" else f"{mag}·{factor}"
        signo = ("−" if coef < 0 else "") if not partes else (" − " if coef < 0 else " + ")
        partes.append(signo + cuerpo)
    return "".join(partes) or "0"


def _fq(q) -> str:
    q = Fraction(q)
    return str(q.numerator) if q.denominator == 1 else f"{q.numerator}/{q.denominator}"


def teorema_maestro(a, b, f_desc: str, trace: Trace | None = None) -> dict:
    """a·T(n/b) + f(n) con f = Θ(n^k·log^j n): teorema maestro extendido.

    ``f_desc``: «1», «n», «n2», «n3», «nlogn» o la forma general «n^k», «n^k*log(n)»,
    «n^k*log(n)^j». La cota se comprueba desarrollando la recurrencia de verdad.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.maestro", "comparar f(n) = n^k·log^j n con n^(log_b a)",
                 why="el árbol de recursión reparte el trabajo entre las hojas "
                     "(n^(log_b a)) y la raíz (f): gana el mayor (§4.12)")
    a, b = int(_Q(a)), int(_Q(b))
    if not (a >= 1 and b > 1):
        raise _error("BAD_INPUT", "a ≥ 1, b > 1")
    forma = _forma_f(f_desc)
    if forma is None:
        trace.aviso("sen.maestro_forma",
                    "f(n) no es de la forma n^k·log^j n: el teorema no aplica")
        raise _no(f"f(n) = {f_desc} no es n^k·log^j n: iteración o característica")
    k, j = forma
    e = math.log(a) / math.log(b)
    trace.regla("sen.maestro_exponente", f"log_{b}({a}) = {e:.6g}; f = n^{_fq(k)}"
                + (f"·log^{j}(n)" if j else ""),
                why="el exponente crítico decide el caso")
    def texto(p, q):
        base = "1" if p == 0 else "n" if p == 1 else f"n^{p:.4g}"
        lg = "" if q == 0 else "·log n" if q == 1 else             "·log" + str(q).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) + "n"
        return f"Θ({base}{lg})" if base != "1" or not lg else f"Θ({lg[1:]})"
    if float(k) < e - 1e-12:
        caso, cota = f"caso 1: {texto(e, 0)}", (e, 0)
    elif abs(float(k) - e) <= 1e-12:
        caso, cota = f"caso 2: {texto(e, j + 1)}", (e, j + 1)
    else:
        caso, cota = f"caso 3: {texto(float(k), j)} (regularidad: a/b^k < 1, se cumple)", \
            (float(k), j)
    # segundo camino: desarrollar T(bᵐ) = a·T(bᵐ⁻¹) + f(bᵐ) y ver que T/cota se
    # estabiliza (acotada y sin derivar) — los tres casos lo exigen
    def f(m):
        return b ** (k * m) * (m * math.log(b)) ** j if m else 1.0
    # cuántos niveles caben sin desbordar el float: b^(exponente·M) < 1e250
    M = max(12, min(60, int(250 / (max(float(k), e, 0.5) * math.log10(b)))))
    T, razones = 1.0, {}
    for m in range(1, M + 1):
        T = a * T + f(m)
        g = b ** (cota[0] * m) * (m * math.log(b)) ** cota[1]
        razones[m] = T / g
    r1, r2 = razones[2 * M // 3], razones[M]
    if not (r2 > 0 and 0.5 < r2 / r1 < 2):
        raise _error("DISCREPANT", f"T(n)/cota no se estabiliza: {r1:.4g} → {r2:.4g}")
    trace.verificacion("sen.maestro_desarrollo",
                       f"desarrollando la recurrencia, T(n)/cota = {r1:.4g} → {r2:.4g} "
                       f"(n = {b}^{2 * M // 3} → {b}^{M}): acotada")
    return {"caso": caso}


def _forma_f(f_desc: str):
    """(k, j) con f = n^k·log^j n, o None si no tiene esa forma."""
    import re
    t = str(f_desc).replace(" ", "").replace("·", "*").lower()
    atajos = {"1": "n^0", "n": "n^1", "nlogn": "n^1*log(n)", "n2": "n^2", "n3": "n^3",
              "n^2logn": "n^2*log(n)", "logn": "n^0*log(n)"}
    t = re.sub(r"\bln\b|log(?:2|_2)(?=\()", "log", t)
    t = re.sub(r"log\(n\)\*(n(?:\^[0-9/.]+)?)$", r"\1*log(n)", t)
    t = re.sub(r"sqrt\(n\)|√n", "n^1/2", t).replace("(1/2)", "1/2")
    t = atajos.get(t, t)
    t = re.sub(r"^n(?=\*|$)", "n^1", t)
    m = re.fullmatch(r"n\^([0-9]+(?:/[0-9]+|\.[0-9]+)?)(?:\*?log\(?n\)?(?:\^([0-9]+))?)?", t)
    if m is None:
        return None
    k = Fraction(m.group(1))
    j = 0 if "log" not in t else int(m.group(2) or 1)
    return k, j


def ruina(p, N, trace: Trace | None = None) -> dict:
    """Ruina del jugador: p_k exacta; con p = 1/2, p_k = k/N."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.ruina", "ecuación en diferencias con fronteras p₀ = 0, "
                 "p_N = 1 por la raíz característica",
                 why="pasos independientes con barreras absorbentes: la "
                     "característica la cierra (§4.8)")
    p = _Q(p)
    N = int(_Q(N))
    if not (0 < p < 1 and N >= 1):
        raise _error("BAD_INPUT", "0 < p < 1, N ≥ 1")
    trace.hipotesis("sen.ruina_barreas", "barreras absorbentes en 0 y N", "cumple")
    if p == Fraction(1, 2):
        ps = [Fraction(k, N) for k in range(N + 1)]
        trace.verificacion("sen.ruina_simétrica", "p_k = k/N")
    else:
        q = 1 - p
        r = q / p
        ps = [(1 - r ** k) / (1 - r ** N) for k in range(N + 1)]
    # segundo camino: la recurrencia con los valores
    for k in range(1, N):
        if abs(float(ps[k]) - (float(p) * float(ps[k + 1]) + float(1 - p) * float(ps[k - 1]))) > 1e-9:
            raise _error("DISCREPANT", "no cumple la recurrencia")
    trace.verificacion("sen.ruina_recurre", "p_k = p·p_{k+1} + q·p_{k−1} en todo k")
    return {"p_k": ps}
