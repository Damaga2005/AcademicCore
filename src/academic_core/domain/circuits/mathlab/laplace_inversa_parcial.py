# SPDX-License-Identifier: MIT
"""Inversa por fracciones, raices y racional, en el bloque escindido de ``laplace.py``.

Spec: MATH_LAB ML-8 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``laplace_inversa_parcial.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Simple, simples, inversa_raices_reales, inversa_racional, inversa_numerica, inversa_simple, Inversa.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.laplace_base import (
    _como_q,
    _error,
    _no,
    _p_expr,
    _p_mul,
    _p_suma,
    decimales,
    limpio,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


def _gauss_legendre(n: int) -> tuple[list[float], list[float]]:
    """Nodos y pesos de Gauss-Legendre por Newton sobre Pₙ (recurrencia de Bonnet)."""
    xs, ws = [], []
    for i in range(1, n + 1):
        x = math.cos(math.pi * (i - 0.25) / (n + 0.5))
        for _ in range(100):
            p0, p1 = 1.0, x
            for k in range(2, n + 1):
                p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
            dp = n * (x * p1 - p0) / (x * x - 1)
            dx = p1 / dp
            x -= dx
            if abs(dx) < 1e-16:
                break
        xs.append(x)
        ws.append(2 / ((1 - x * x) * dp * dp))
    return xs, ws


_GL = _gauss_legendre(20)


def _cuadratura(f, a: float, b: float, n: int = 400) -> float:
    """Gauss-Legendre compuesta (40 trozos de 20 nodos)."""
    x, w = _GL
    total = 0.0
    trozos = 40
    h = (b - a) / trozos
    for k in range(trozos):
        m = a + (k + 0.5) * h
        for xi, wi in zip(x, w):
            total += wi * f(m + 0.5 * h * xi) * 0.5 * h
    return total


# ---------------------------------------------------------------------------
# fracciones simples sobre ℚ
# ---------------------------------------------------------------------------


@dataclass
class Simple:
    """A(s)/q(s)^k con q irreducible de grado 1 o 2 y A de grado < grado q."""

    q: list                 # list[Fraction] mónico
    k: int
    A: list                 # coeficientes (expresión) de A


def _divmod_q(a: list[Fraction], b: list[Fraction]):
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL

    return AL._p_divmod(a, b)


def _resuelve_q(M: list[list[Fraction]], v: list[Fraction]) -> list[Fraction]:
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    K = L.cuerpo("Q")
    sol = L.resolver_sistema([list(f) for f in M], list(v), K, Trace())
    if sol.particular is None or sol.nucleo:
        raise _error("INTERNAL", "el sistema de las fracciones simples no es determinado")
    return [Fraction(x) for x in sol.particular]


def simples(num: list, den: list[Fraction]) -> tuple[list, list[Simple]]:
    """num/den = parte entera + Σ simples. num con coeficientes expresión, den ∈ ℚ[s]."""
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL

    den = AL._p_recorta(list(den))
    lider = den[-1]
    den = [c / lider for c in den]
    num = [limpio(mx.Div(c, mx.Num(lider))) for c in num]
    factores = AL.factores_irreducibles(den)
    for q, _ in factores:
        if len(q) - 1 > 2:
            raise _no(f"el denominador tiene el factor irreducible {AL._texto_poli(q)} de "
                      "grado ≥ 3: sus raíces no tienen forma exacta sencilla")
    n = len(den) - 1
    # base: para cada factor q^j y cada sᵗ (t < grado q): sᵗ·den/q^j
    base: list[tuple[int, int, int]] = []
    columnas: list[list[Fraction]] = []
    for i, (q, m) in enumerate(factores):
        for j in range(1, m + 1):
            cociente = den
            for _ in range(j):
                cociente, resto = AL._p_divmod(cociente, q)
            for t in range(len(q) - 1):
                col = [Fraction(0)] * t + list(cociente)
                columnas.append((col + [Fraction(0)] * n)[:n])
                base.append((i, j, t))
    if len(columnas) != n:
        raise _error("INTERNAL", "la base de fracciones simples no tiene grado(den) elementos")
    M = [[columnas[c][r] for c in range(n)] for r in range(n)]
    # parte entera y resto, monomio a monomio del numerador
    entera: list = [mx.Num(Fraction(0))]
    coefs: list[mx.Expr] = [mx.Num(Fraction(0))] * n
    for grado, c in enumerate(num):
        if Q.es_cero(c):
            continue
        mono = [Fraction(0)] * grado + [Fraction(1)]
        if grado >= n:
            cociente, resto = AL._p_divmod(mono, den)
            entera = _p_suma(entera, [limpio(mx.Mul(c, mx.Num(x))) for x in cociente])
            mono = (list(resto) + [Fraction(0)] * n)[:n] if resto else [Fraction(0)] * n
        else:
            mono = (mono + [Fraction(0)] * n)[:n]
        if all(x == 0 for x in mono):
            continue
        sol = _resuelve_q(M, mono)
        coefs = [limpio(mx.Add(a, mx.Mul(c, mx.Num(x)))) for a, x in zip(coefs, sol)]
    out: list[Simple] = []
    for i, (q, m) in enumerate(factores):
        for j in range(1, m + 1):
            A = [coefs[k] for k, (ii, jj, _) in enumerate(base) if ii == i and jj == j]
            if all(Q.es_cero(a) for a in A):
                continue
            out.append(Simple(list(q), j, A))
    return entera, out


def _factores_grado_alto(den: list[Fraction]) -> list:
    """Factores irreducibles de grado ≥ 5 del denominador (lista de coeficientes ℚ)."""
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL

    recortado = AL._p_recorta([Fraction(c) for c in den])
    return [q for q, _m in AL.factores_irreducibles(recortado) if len(q) - 1 >= 5]


def _numeraliza_raices(e, mapa: dict):
    """Sustituye cada ``mx.RealRoot`` por su float certificado ya calculado.

    Solo para la comprobación numérica interna: evita volver a aislar la misma
    raíz por Sturm en cada aparición y en cada punto de evaluación.
    """
    import dataclasses

    if isinstance(e, mx.RealRoot):
        return mapa.get((mx.text(e.poli), e.var, e.indice), e)
    if not dataclasses.is_dataclass(e) or isinstance(e, (mx.Num, mx.Sym)):
        return e
    cambios = {}
    for campo in dataclasses.fields(e):
        v = getattr(e, campo.name)
        if isinstance(v, mx.Expr):
            cambios[campo.name] = _numeraliza_raices(v, mapa)
        elif isinstance(v, tuple):
            cambios[campo.name] = tuple(_numeraliza_raices(x, mapa)
                                        if isinstance(x, mx.Expr) else x for x in v)
    return dataclasses.replace(e, **cambios) if cambios else e


def _renombra_raices(simb: list, defs: list, desplazamiento: int) -> tuple[list, list]:
    """Corre los nombres r₁, r₂… del resto de la fracción para no chocar con los del factor grande."""
    if desplazamiento <= 0:
        return simb, defs
    import re

    mapa = {}
    defs2 = []
    for nombre, expr in defs:
        if re.fullmatch(r"r\d+", nombre):
            nuevo = f"r{int(nombre[1:]) + desplazamiento}"
            mapa[mx.Sym(nombre)] = mx.Sym(nuevo)
            defs2.append((nuevo, expr))
        else:
            defs2.append((nombre, expr))

    def cambia(e):
        for viejo, nuevo in mapa.items():
            e = mx.substitute(e, viejo.name, nuevo)
        return e

    simb2 = [Q.Termino(cambia(x.coef), x.n, cambia(x.alfa), x.tipo, cambia(x.beta))
             for x in simb]
    return simb2, defs2


def inversa_raices_reales(num: list, den: list[Fraction]):
    """L⁻¹{num/den} con factor irreducible de grado ≥ 5, escrita con raíces exactas.

    Si q es ese factor (libre de repeticiones y con todas sus raíces reales), la
    identidad de Bézout separa num/den = num₁/q + num₂/R y, en ℚ[r]/(q),

        A(r) = num₁(r)/q′(r) = num₁(r)·(q′)⁻¹ mod q,

    de modo que L⁻¹{num₁/q} = Σ_r A(r)·e^{rt} con r la k-ésima raíz real de q
    (:class:`mx.RealRoot`, índice certificado por Sturm en :mod:`raices`). No hay
    fórmula por radicales (Abel–Ruffini), pero «la k-ésima raíz real de q» es el
    número exacto. Si q tiene raíces complejas, está repetido, o la verificación
    (identidad de Bézout, congruencia en el cociente o acuerdo con el camino
    numérico en puntos nombrados) falla, se cierra con UnsupportedError: nunca se
    devuelve un resultado numérico etiquetado como exacto.
    """
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL
    from academic_core.domain.circuits.mathlab import cubica as CU
    from academic_core.domain.circuits.mathlab import raices as RZ

    VAR = "x"          # ligada dentro de mx.RealRoot; no choca con s (frecuencia) ni t
    cero = mx.Num(Fraction(0))
    denq = AL._p_recorta([Fraction(c) for c in den])
    if len(denq) < 2:
        raise _no("el denominador no tiene raíces (no hay inversa modal)")
    lider = denq[-1]
    denm = [c / lider for c in denq]
    nume = [limpio(mx.Div(c, Q.num(lider))) for c in num]
    factores = [(q, m) for q, m in AL.factores_irreducibles(denm) if len(q) - 1 >= 5]
    if not factores:
        raise _no("el denominador no tiene factores irreducibles de grado ≥ 5")
    q, m = factores[0]
    q = [c / q[-1] for c in q]
    grado = len(q) - 1
    if m != 1:
        raise _no(f"el factor irreducible {AL._texto_poli(q)} de grado {grado} aparece "
                  "repetido: los residuos de raíz múltiple no están en este alcance exacto")
    division, resto = AL._p_divmod(denm, q)
    R = AL._p_recorta(division)
    if any(x != 0 for x in resto):
        raise _no("la factorización del denominador no pasa la comprobación exacta")

    # raíces certificadas: el índice de cada RealRoot lo fija Sturm en raices.py
    ceros = RZ.raices_polinomio(q, var=VAR)
    if len(ceros.raices) != grado or any(not isinstance(r.valor, mx.RealRoot)
                                         for r in ceros.raices):
        raise _no(f"{AL._texto_poli(q)} de grado {grado} tiene raíces complejas: no son "
                  "mx.RealRoot y el motor no las representa exactamente")

    # separación por Bézout: num/den = num₁/q + num₂/R
    u, v = CU._bezout(q, R)
    uq_p, vr_p = AL._p_mul(u, q), AL._p_mul(v, R)
    tam = max(len(uq_p), len(vr_p))
    identidad = AL._p_recorta([
        (uq_p[i] if i < len(uq_p) else Fraction(0)) +
        (vr_p[i] if i < len(vr_p) else Fraction(0)) for i in range(tam)])
    if len(identidad) != 1 or identidad[0] != 1:
        raise _no("Bézout no certifica que el factor grande es primo con el resto")
    vq = [Q.num(c) for c in v]
    uq = [Q.num(c) for c in u]
    _coc, num1 = CU._divmod_expr(_p_mul(nume, vq), q)
    num2 = _p_suma(_p_mul(nume, uq), _p_mul(_coc, [Q.num(c) for c in R]))
    recon = _p_suma(_p_mul(num1, [Q.num(c) for c in R]),
                    _p_mul(num2, [Q.num(c) for c in q]))
    rec = [limpio(c) for c in recon]
    if any(not Q.es_cero(limpio(mx.Sub(rec[i] if i < len(rec) else cero, c)))
           for i, c in enumerate(nume)) or \
            any(not Q.es_cero(c) for c in rec[len(nume):]):
        raise _no("la descomposición en fracciones simples no pasa la comprobación exacta")

    # inverso de q′ en el cociente ℚ[r]/(q): A·q′ ≡ num₁ (mod q)
    num1q = _como_q(num1)
    if num1q is None:
        raise _no("el numerador del factor grande no tiene coeficientes racionales")
    dq = [k * q[k] for k in range(1, len(q))]
    inv_dq, _ = CU._bezout(dq, q)
    _, A = AL._p_divmod(AL._p_mul(num1q, inv_dq), q)
    if AL._p_divmod(AL._p_mul(A, dq), q)[1] != AL._p_recorta(list(num1q)):
        raise _no("A(r)·q′(r) ≢ num₁(r) (mod q): falla la verificación en el cociente ℚ[r]/(q)")
    Acuerpo = _p_expr([Q.num(c) for c in A], VAR)

    exacto: Q.Cuasi = []
    simb: Q.Cuasi = []
    defs: list = []
    for r in ceros.raices:
        nombre = f"r{1 + sum(1 for d in defs if d[0].startswith('r'))}"
        simb.append(Q.Termino(limpio(mx.substitute(Acuerpo, VAR, mx.Sym(nombre))),
                              0, mx.Sym(nombre), "1", cero))
        defs.append((nombre, r.valor))
        exacto.append(Q.Termino(limpio(mx.substitute(Acuerpo, VAR, r.valor)),
                                0, r.valor, "1", cero))
    exacto = Q.normaliza(exacto)

    resto_exacto, simb2, defs2, entera, aprox = inversa_racional(num2, R)
    if aprox:
        raise _no("el resto del denominador solo tiene raíces numéricas: no se puede "
                  "etiquetar la inversa completa como exacta")
    desplazamiento = sum(1 for d in defs if d[0].startswith("r"))
    simb2, defs2 = _renombra_raices(simb2 or [], defs2 or [], desplazamiento)
    g = Q.suma(exacto, resto_exacto)

    # oráculo independiente: la inversa numérica antigua en puntos nombrados
    try:
        gnum = inversa_numerica(num, den)
    except UnsupportedError as exc:
        raise _no(f"verificación numérica no disponible para {AL._texto_poli(denq)}: {exc}") from None
    mapa = {(mx.text(r.valor.poli), r.valor.var, r.valor.indice): mx.num(r.x)
            for r in ceros.raices}
    ge = _numeraliza_raices(Q.a_expr(g, "t"), mapa)
    gn = Q.a_expr(gnum, "t")
    for tv in (0.3, 1.1, 2.3):
        a, b = mx.valor_real(ge, {"t": tv}), mx.valor_real(gn, {"t": tv})
        if a is None or b is None or abs(a - b) > 1e-6 * max(1.0, abs(b)):
            raise _no(f"la inversa exacta y la numérica no concuerdan en t = {tv}")
    return g, simb + simb2, defs + defs2, entera, False


def inversa_racional(num: list, den: list[Fraction]):
    """(exacto, simbólico | None, definiciones, entera, aproximada) de L⁻¹{num/den}:
    fracciones simples; cúbicas irreducibles por Cardano exacto; grado ≥ 4 irreducible
    por residuos en raíces reales exactas (Abel–Ruffini, ``mx.RealRoot``)."""
    from academic_core.domain.circuits.mathlab import cubica as CU

    try:
        entera, fs = simples(num, den)
        g: Q.Cuasi = []
        for f in fs:
            g = Q.suma(g, inversa_simple(f))
        return g, None, [], entera, False
    except UnsupportedError as exc:
        if "grado ≥ 3" not in str(exc):
            raise
    if _factores_grado_alto(den):
        try:
            return inversa_raices_reales(num, den)
        except UnsupportedError as exc:
            # Raíces complejas: no hay forma exacta con mx.RealRoot, pero sí la inversa por
            # residuos numéricos, marcada como aproximada (nunca como exacta). Decisión del
            # usuario, 2026-11-22: se recupera el camino numérico que 9c36c7d había cerrado.
            # Factores repetidos y fallos de verificación siguen fallando cerrado.
            if "raíces complejas" not in str(exc) or len(num) >= len(den):
                raise
            return inversa_numerica(num, den), None, [], [], True
    try:
        sep = CU.separa(num, den)
    except UnsupportedError:
        sep = None
    if sep is not None:
        cubicas, num1, P, num2, R = sep
        exacto, simb, defs = CU.inversa_residuos(num1, P, cubicas)
        entera: list = []
        if len(R) > 1:
            entera, fs = simples(num2, R)
            resto: Q.Cuasi = []
            for f in fs:
                resto = Q.suma(resto, inversa_simple(f))
            exacto = Q.suma(exacto, resto)
            simb = list(simb) + list(resto)
        else:
            entera = [limpio(mx.Div(c, Q.num(R[0]))) for c in num2]
        return exacto, simb, defs, entera, False
    if len(num) >= len(den):
        raise _no("parte entera con un denominador sin raíces exactas")
    return inversa_numerica(num, den), None, [], [], True


def inversa_con_decimales(num: list, den: list[Fraction]):
    """Como :func:`inversa_racional`, con las raíces de las cúbicas irreducibles en decimales y lo demás exacto."""
    from academic_core.domain.circuits.mathlab import cubica as CU

    sep = CU.separa(num, den)
    if sep is None:
        return inversa_racional(num, den)
    _cubicas, num1, P, num2, R = sep
    g = inversa_numerica(num1, P)
    if len(R) <= 1:
        return g, None, [], [limpio(mx.Div(c, Q.num(R[0]))) for c in num2], True
    entera, fs = simples(num2, R)
    for f in fs:
        g = Q.suma(g, inversa_simple(f))
    return g, None, [], entera, True


def inversa_numerica(num: list, den: list[Fraction]) -> Q.Cuasi:
    """L⁻¹{num/den} por residuos en raíces numéricas simples (Durand-Kerner):
    A = num(p)/den′(p); un par conjugado da e^{at}(2Re A·cos bt − 2Im A·sen bt).
    Los coeficientes son decimales: el resultado es solo numérico."""
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL

    den = AL._p_recorta(list(den))
    raices = AL._raices_complejas([c / den[-1] for c in den])
    for i, a in enumerate(raices):
        for b in raices[i + 1:]:
            if abs(a - b) < 1e-7:
                raise _no("raíces múltiples sin forma exacta: fuera del alcance numérico")
    numf = [complex(mx.valor_real(c, {})) for c in num]
    dpf = [float(k * den[k]) for k in range(1, len(den))]

    def ev(p, z):
        tot = 0j
        for c in reversed(p):
            tot = tot * z + c
        return tot
    cero = mx.Num(Fraction(0))
    out: Q.Cuasi = []
    usados = set()
    for i, r in enumerate(raices):
        if i in usados:
            continue
        A = ev(numf, r) / ev(dpf, r)
        if abs(r.imag) < 1e-12:
            out.append(Q.Termino(mx.Num(Fraction(A.real)), 0, mx.Num(Fraction(r.real)), "1", cero))
            continue
        j = min((k for k in range(len(raices)) if k != i and k not in usados),
                key=lambda k: abs(raices[k] - r.conjugate()))
        usados.update((i, j))
        a, b = r.real, abs(r.imag)
        if r.imag < 0:
            A = A.conjugate()
        out.append(Q.Termino(mx.Num(Fraction(2 * A.real)), 0, mx.Num(Fraction(a)), "cos",
                             mx.Num(Fraction(b))))
        out.append(Q.Termino(mx.Num(Fraction(-2 * A.imag)), 0, mx.Num(Fraction(a)), "sin",
                             mx.Num(Fraction(b))))
    return Q.normaliza(out)


# ---------------------------------------------------------------------------
# inversa
# ---------------------------------------------------------------------------


def _cuad_base(omega: mx.Expr, k: int, sigma: int = 1) -> tuple[Q.Cuasi, Q.Cuasi]:
    """(L⁻¹{1/(s²+σω²)^k}, L⁻¹{s/(s²+σω²)^k}) como cuasipolinomios (σ = ±1)."""
    cero = mx.Num(Fraction(0))
    t = [Q.Termino(mx.Num(Fraction(1)), 1, cero, "1", cero)]
    if sigma > 0:
        uno_ = [Q.Termino(limpio(mx.Div(mx.Num(1), omega)), 0, cero, "sin", omega)]  # sen ωt/ω
        s_ = [Q.Termino(mx.Num(Fraction(1)), 0, cero, "cos", omega)]                 # cos ωt
    else:
        medio = mx.Num(Fraction(1, 2))
        mw = limpio(mx.Neg(omega))
        dw = limpio(mx.Div(medio, omega))
        uno_ = Q.normaliza([Q.Termino(dw, 0, omega, "1", cero),                      # senh ωt/ω
                            Q.Termino(limpio(mx.Neg(dw)), 0, mw, "1", cero)])
        s_ = Q.normaliza([Q.Termino(medio, 0, omega, "1", cero),                     # cosh ωt
                          Q.Termino(medio, 0, mw, "1", cero)])
    w2 = limpio(mx.Mul(Q.num(sigma), mx.Pow(omega, mx.Num(2))))
    for kk in range(1, k):
        nuevo_s = Q.escala(Q.producto(t, uno_), mx.Num(Fraction(1, 2 * kk)))
        # 1/(…)^{k+1} = [1/(…)^k − s·(s/(…)^{k+1})]/ω²; L⁻¹{s·G} = g′ (g(0) = 0)
        nuevo_1 = Q.escala(Q.suma(uno_, Q.escala(Q.deriva(nuevo_s), mx.Num(-1))),
                           limpio(mx.Div(mx.Num(1), w2)))
        uno_, s_ = nuevo_1, nuevo_s
    return uno_, s_


def inversa_simple(f: Simple) -> Q.Cuasi:
    cero = mx.Num(Fraction(0))
    if len(f.q) == 2:
        r = -f.q[0]
        c = limpio(mx.Div(f.A[0], mx.Num(Fraction(math.factorial(f.k - 1)))))
        return Q.normaliza([Q.Termino(c, f.k - 1, Q.num(r), "1", cero)])
    c0, b = f.q[0], f.q[1]
    p = -b / 2
    w2 = c0 - b * b / 4
    if w2 == 0:
        raise _error("INTERNAL", "un factor cuadrático «irreducible» que es un cuadrado")
    sigma = 1 if w2 > 0 else -1          # σ = −1: raíces reales irracionales p ± ω
    omega = limpio(mx.Root(2, Q.num(abs(w2))))
    B = f.A[1] if len(f.A) > 1 else cero
    C = f.A[0]
    D = limpio(mx.Add(C, mx.Mul(B, Q.num(p))))     # B·s + C = B·X + (C + B·p), X = s − p
    uno_, s_ = _cuad_base(omega, f.k, sigma)
    g = Q.suma(Q.escala(s_, B), Q.escala(uno_, D))
    return Q.producto(g, [Q.Termino(mx.Num(Fraction(1)), 0, Q.num(p), "1", cero)])


@dataclass
class Inversa:
    piezas: list           # list[(retardo, cuasi, impulsos)]; impulsos = [(orden, coef)]
    t: str = "t"
    texto_simples: list = field(default_factory=list)
    aproximada: bool = False
    simbolicas: list = field(default_factory=list)    # cuasi con raíces nombradas (o None)
    definiciones: list = field(default_factory=list)  # [(nombre, raíz exacta)]
    periodo: mx.Expr | None = None
    dividido_por_t: bool = False

    def expr(self) -> mx.Expr:
        total = None
        T = mx.Sym(self.t)
        for a, cuasi, imp in self.piezas:
            g = Q.a_expr(cuasi, self.t)
            if not Q.es_cero(a):
                g = mx.Mul(mx.Call("heaviside", (limpio(mx.Sub(T, a)),)),
                           limpio(mx.substitute(g, self.t, mx.Sub(T, a))))
            for orden, c in imp:
                d = mx.Call("delta" + "1" * 0, (limpio(mx.Sub(T, a)),))
                g = mx.Add(g, mx.Mul(c, d)) if orden == 0 else g
            total = g if total is None else mx.Add(total, g)
        total_e = limpio(total) if total is not None else mx.Num(Fraction(0))
        if self.dividido_por_t:
            return limpio(mx.Div(total_e, mx.Sym(self.t)))
        return total_e

    def texto(self) -> str:
        partes = []
        for i, (a, cuasi, imp) in enumerate(self.piezas):
            simb = self.simbolicas[i] if i < len(self.simbolicas) else None
            g = Q.a_expr(simb if simb else cuasi, self.t)
            desplazado = "(t)" if Q.es_cero(a) else f"(t − {mx.pretty(a)})"
            if not Q.es_cero(g):
                gt = mx.pretty(g) if Q.es_cero(a) else mx.pretty(limpio(mx.substitute(
                    g, self.t, mx.Sub(mx.Sym(self.t), a))))
                partes.append(gt if Q.es_cero(a) else f"u{desplazado}·({gt})")
            for orden, c in imp:
                d = f"δ{'′' * orden}{desplazado}"
                partes.append(d if mx.exact_value(c) == 1 else f"{mx.pretty(c)}·{d}")
        cuerpo = " + ".join(partes) if partes else "0"
        if self.periodo is not None:
            texto = f"f(t) periódica de período T = {mx.pretty(self.periodo)}, con f₀(t) = {cuerpo} en [0, {mx.pretty(self.periodo)}) (t ≥ 0)"
        elif self.dividido_por_t:
            texto = f"f(t) = ({cuerpo}) / {self.t} (t > 0)"
        else:
            texto = f"f(t) = {cuerpo} (t ≥ 0)"
        if self.definiciones:
            texto += " donde " + "; ".join(f"{n} = {mx.pretty(e)}" for n, e in self.definiciones)
        return decimales(texto) + (" (coeficientes numéricos)" if self.aproximada else "")
