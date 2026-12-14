# SPDX-License-Identifier: MIT
"""Extremos de intervalo y semirrecta, en el bloque escindido de ``grandes_numeros.py``.

Procedencia: escisión por tema de ``grandes_numeros.py`` (regla de organización
de AGENTS.md); el código se mueve sin cambios. Helpers compartidos en
``grandes_numeros_base``; el módulo original queda como shim de compatibilidad.

Spec: MATH_LAB ML-25/ML-26, ley de los grandes números (`docs/labs/MATH_LAB.md`).
Incluye: Helpers compartidos: _comprueba_ley, _texto_ley, _g_cuadrado, _g_min, _g_esperanza, _certifica, _fuera_interior, _extremos_intervalo, _es_infinito, _extremos_semirrecta.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import probabilidad_base


def _comprueba_ley(puntos: list[tuple[Fraction, Fraction]], mu: Fraction, s2: Fraction,
                   a: Fraction, b: Fraction, cerrado: bool = False) -> Fraction:
    """Comprobación exacta de un testigo: probabilidades ≥ 0 que suman 1, media μ,
    varianza σ². Devuelve P(X ∈ I), con I = (a, b) o [a, b]."""
    if any(q < 0 for _, q in puntos) or sum(q for _, q in puntos) != 1:
        raise C.error("INTERNAL", "testigo con probabilidades inválidas")
    media = sum(x * q for x, q in puntos)
    var = sum((x - mu) ** 2 * q for x, q in puntos)
    if media != mu or var != s2:
        raise C.error("INTERNAL", "el testigo no tiene la media o la varianza pedidas")
    return sum(q for x, q in puntos if (a <= x <= b if cerrado else a < x < b))


def _texto_ley(puntos) -> str:
    return ", ".join(f"P(X = {x}) = {q}" for x, q in puntos if q)


# --- certificados duales: g(x) = α + βx + γx² con γ ≥ 0 ---------------------------

def _g_cuadrado(c: Fraction, s: Fraction) -> tuple[Fraction, Fraction, Fraction]:
    """g(x) = ((x − c)/s)²."""
    return (c * c / (s * s), -2 * c / (s * s), 1 / (s * s))


def _g_min(g, lo, hi) -> Fraction:
    """Mínimo exacto de g convexa en [lo, hi] (None = ±∞)."""
    al, be, ga = g
    if ga == 0:
        if be != 0 and (lo is None or hi is None):
            return Fraction(-10 ** 30)  # recta no constante: no acotada
        cand = [x for x in (lo, hi) if x is not None] or [Fraction(0)]
        return min(al + be * x for x in cand)
    v = -be / (2 * ga)
    if lo is not None and v < lo:
        v = lo
    if hi is not None and v > hi:
        v = hi
    return al + be * v + ga * v * v


def _g_esperanza(g, mu: Fraction, s2: Fraction) -> Fraction:
    al, be, ga = g
    return al + be * mu + ga * (s2 + mu * mu)


def _certifica(g, mu, s2, a, b, *, dentro: bool, valor: Fraction) -> str:
    """Comprueba que g ≥ 0 en ℝ, g ≥ 1 en el conjunto (I si «dentro», su complemento
    si no) y E[g] = valor: entonces P(X ∈ conjunto) ≤ valor para toda ley con esos
    momentos (dualidad del problema de momentos; P ≤ E[g] porque g ≥ indicatriz)."""
    if g[2] < 0 or _g_min(g, None, None) < 0:
        raise C.error("INTERNAL", "certificado dual negativo")
    if dentro:
        ok = _g_min(g, a, b) >= 1
    else:
        ok = _g_min(g, None, a) >= 1 and _g_min(g, b, None) >= 1
    if not ok or _g_esperanza(g, mu, s2) != valor:
        raise C.error("INTERNAL", "el certificado dual no acota o no da el valor")
    al, be, ga = g
    return f"g(x) = {al} + ({be})·x + ({ga})·x², E[g] = {valor}"


def _fuera_interior(mu, s2, a, b):
    """máx P(X ∉ (a, b)) con a < μ < b, 0 < σ² < (μ − a)(b − μ): valor, testigo
    (puntos en a, b y uno interior) y certificado g ≥ 1 fuera."""
    d1, d2 = mu - a, b - mu
    m, h = (a + b) / 2, (b - a) / 2
    cL, cR = mu + s2 / d1, mu - s2 / d2
    if cL <= m:
        V = s2 / (s2 + d1 * d1)
        return V, [(a, V), (cL, 1 - V)], _g_cuadrado(cL, cL - a), "a un lado (Cantelli)"
    if cR >= m:
        V = s2 / (s2 + d2 * d2)
        return V, [(cR, 1 - V), (b, V)], _g_cuadrado(cR, b - cR), "a un lado (Cantelli)"
    u = mu - m
    V = (s2 + u * u) / (h * h)
    pa, pb = (V - u / h) / 2, (V + u / h) / 2
    return V, [(a, pa), (m, 1 - V), (b, pb)], _g_cuadrado(m, h), "a los dos lados (Selberg)"


def _extremos_intervalo(entrada: dict, s2: Fraction) -> dict:
    """Ínfimo y supremo de P(X ∈ I), I = (a, b) o [a, b] («cerrado»), sobre TODAS las
    leyes con E[X] = μ y Var(X) = σ² > 0 (2026-12-07; general desde la tercera pasada).

    Cada extremo sale con dos pruebas exactas independientes:
    * primal: una ley testigo (2-3 puntos) comprobada en ``Fraction`` (suma 1, media,
      varianza) cuya probabilidad es el valor, o una familia que se acerca a él;
    * dual: una cuadrática g ≥ 0 con g ≥ 1 en el conjunto y E[g] = valor (P ≤ E[g]
      para toda ley con esos momentos).
    Si coinciden, el valor es el óptimo. «Alcanzado» se decide por la teoría del caso
    (dónde g toca a la indicatriz) y se dice en ``detalle``.
    """
    mu = probabilidad_base.fraccion(entrada.get("media"), "media")
    cerrado = bool(entrada.get("cerrado"))
    inf_a = _es_infinito(entrada.get("a"), -1)
    inf_b = _es_infinito(entrada.get("b"), 1)
    if inf_a and inf_b:
        raise C.error("BAD_INPUT", "I = ℝ: P(X ∈ ℝ) = 1, no hay nada que optimizar")
    if s2 <= 0:
        raise C.unsupported("varianza nula: X = μ casi seguro, no hay nada que optimizar")
    if inf_b:
        return _extremos_semirrecta(mu, s2, probabilidad_base.fraccion(entrada.get("a"), "a"), cerrado, 1)
    if inf_a:
        # reflexión X → −X: (−∞, b) pasa a (−b, ∞)
        return _extremos_semirrecta(-mu, s2, -probabilidad_base.fraccion(entrada.get("b"), "b"), cerrado, -1)
    a = probabilidad_base.fraccion(entrada.get("a"), "a")
    b = probabilidad_base.fraccion(entrada.get("b"), "b")
    if not a < b:
        raise C.error("BAD_INPUT", "el intervalo necesita a < b")
    if s2 <= 0:
        raise C.unsupported("varianza nula: X = μ casi seguro, no hay nada que optimizar")
    texto_I = f"[{a}, {b}]" if cerrado else f"({a}, {b})"
    en_I = (a <= mu <= b) if cerrado else (a < mu < b)
    ley = lambda pts: _comprueba_ley(pts, mu, s2, a, b, cerrado)
    certificados = []
    notas = []
    fam_inf: list = []
    familia: list = []
    ks = (10, 100, 1000)

    if en_I:
        d1, d2 = mu - a, b - mu
        tope = d1 * d2
        # --- supremo: 1 (g ≡ 1); alcanzado si cabe una ley dentro de I
        sup = Fraction(1)
        sup_alcanzado = s2 < tope or (cerrado and s2 == tope)
        if s2 < tope:
            r = s2 / tope
            e1 = d1 * (1 + r) / 2
            e2 = s2 / e1
            ley_sup = [(mu - e1, e2 / (e1 + e2)), (mu + e2, e1 / (e1 + e2))]
        elif sup_alcanzado:
            ley_sup = [(a, d2 / (d1 + d2)), (b, d1 / (d1 + d2))]
        else:
            ley_sup = None
            base = max(d1, d2)
            for k in (2, 10, 100):
                L = base * k
                q = s2 / (2 * L * L)
                pts = [(mu - L, q), (mu, 1 - 2 * q), (mu + L, q)]
                familia.append({"L": str(L), "P": str(ley(pts)), "ley": _texto_ley(pts)})
            notas.append(f"supremo 1 no alcanzado: σ² = {s2} "
                         + ("≥" if not cerrado else ">")
                         + f" (b − μ)(μ − a) = {tope} (Bhatia–Davis)")
        if ley_sup is not None and ley(ley_sup) != 1:
            raise C.error("INTERNAL", "el testigo del supremo no queda dentro")
        testigo_sup = _texto_ley(ley_sup) if ley_sup else None
        # --- ínfimo
        if s2 > tope or (not cerrado and s2 == tope):
            inf, inf_alcanzado = Fraction(0), True
            if s2 == tope:
                ley_inf = [(a, d2 / (d1 + d2)), (b, d1 / (d1 + d2))]
            else:
                e2 = d2 + (s2 / d1 - d2) / 2 if d1 > 0 else d2 + (b - a)
                e1 = s2 / e2
                ley_inf = [(mu - e1, e2 / (e1 + e2)), (mu + e2, e1 / (e1 + e2))]
            notas.append("ínfimo 0 alcanzado: toda la masa fuera de I")
        elif s2 == tope:          # cerrado, σ² = (μ − a)(b − μ): masa en a, b cuenta dentro
            inf, inf_alcanzado, ley_inf = Fraction(0), False, None
            for k in ks:
                eps = (b - a) / k
                V, pts, _, _ = _fuera_interior(mu, s2, a - eps, b + eps)
                fam_inf.append({"eps": str(eps), "P": str(ley(pts)), "ley": _texto_ley(pts)})
            notas.append("ínfimo 0 no alcanzado: con σ² = (b − μ)(μ − a) la única ley sin "
                         "masa en el interior vive en {a, b} ⊂ [a, b]")
        else:
            V, pts, g, regimen = _fuera_interior(mu, s2, a, b)
            certificados.append("P(X ∉ I) ≤ E[g]: " + _certifica(g, mu, s2, a, b,
                                                                   dentro=False, valor=V))
            inf = 1 - V
            if not cerrado:
                inf_alcanzado, ley_inf = True, pts
            else:
                inf_alcanzado, ley_inf = False, None
                for k in ks:
                    eps = (b - a) / k
                    _, pk, _, _ = _fuera_interior(mu, s2, a - eps, b + eps)
                    fam_inf.append({"eps": str(eps), "P": str(ley(pk)), "ley": _texto_ley(pk)})
                notas.append("ínfimo no alcanzado con I cerrado: g = 1 solo en a y b, "
                             "que están dentro")
            notas.append(f"ínfimo 1 − {V} = {inf}, masa fuera {regimen}")
        if ley_inf is not None and ley(ley_inf) != inf:
            raise C.error("INTERNAL", "el testigo del ínfimo no da el valor")
    else:
        # μ fuera de I: ínfimo 0 alcanzado; supremo de Cantelli por el lado de μ
        izq = mu <= a
        d = (a - mu) if izq else (mu - b)
        borde = a if izq else b
        signo = 1 if izq else -1               # hacia dentro de I
        # ínfimo: dos puntos fuera de I
        if d > 0:
            t = d if not cerrado else d / 2
        else:
            t = (b - a) + 1                    # μ en el borde (abierto): saltar al otro lado
        e1 = s2 / t
        ley_inf = [(mu + signo * t, e1 / (e1 + t)), (mu - signo * e1, t / (e1 + t))]
        inf, inf_alcanzado = Fraction(0), True
        if ley(ley_inf) != 0:
            raise C.error("INTERNAL", "el testigo del ínfimo no queda fuera")
        # supremo
        sup = s2 / (s2 + d * d)
        if d > 0:
            c = mu - signo * s2 / d
            g = _g_cuadrado(c, borde - c)
        else:
            g = (Fraction(1), Fraction(0), Fraction(0))
        certificados.append("P(X ∈ I) ≤ E[g]: " + _certifica(g, mu, s2, a, b,
                                                            dentro=True, valor=sup))
        if cerrado:
            c = mu - signo * s2 / d
            ley_sup = [(borde, sup), (c, 1 - sup)]
            sup_alcanzado, testigo_sup = True, _texto_ley(ley_sup)
            if ley(ley_sup) != sup:
                raise C.error("INTERNAL", "el testigo del supremo no da la cota")
        else:
            sup_alcanzado, testigo_sup = False, None
            for k in ks:
                x_in = borde + signo * (b - a) / k
                e = abs(x_in - mu)
                c = mu - signo * s2 / e
                q = s2 / (s2 + e * e)
                pts = [(x_in, q), (c, 1 - q)]
                familia.append({"eps": str((b - a) / k), "P": str(ley(pts)),
                                "ley": _texto_ley(pts)})
            notas.append(f"supremo {sup} no alcanzado: g = 1 solo en {borde}, fuera de I")
        notas.insert(0, f"μ fuera de I: ínfimo 0 alcanzado; supremo σ²/(σ² + d²) con "
                        f"d = {d} (Cantelli)")
    # las familias se acercan al extremo sin pasarlo
    for f in familia:
        if not Fraction(f["P"]) < sup:
            raise C.error("INTERNAL", "la familia del supremo lo supera")
    for f in fam_inf:
        if not Fraction(f["P"]) > inf:
            raise C.error("INTERNAL", "la familia del ínfimo lo supera")

    return {"calculo": "extremos_intervalo", "media": str(mu), "varianza": str(s2),
            "intervalo": texto_I,
            "infimo": str(inf), "infimo_alcanzado": inf_alcanzado,
            "testigo_infimo": _texto_ley(ley_inf) if ley_inf else None,
            "familia_infimo": fam_inf,
            "supremo": str(sup), "supremo_alcanzado": sup_alcanzado,
            "testigo_supremo": testigo_sup, "familia_supremo": familia,
            "certificados": certificados,
            "detalle": "; ".join([f"ínfimo {inf}" + (" (alcanzado)" if inf_alcanzado else ""),
                                  f"supremo {sup}" + (" (alcanzado)" if sup_alcanzado else "")]
                                 + notas)}


def _es_infinito(v, signo: int) -> bool:
    t = str(v).replace(" ", "").lower()
    if signo > 0:
        return t in ("oo", "+oo", "inf", "+inf", "∞", "+∞", "infinito")
    return t in ("-oo", "-inf", "-∞", "-infinito")


def _extremos_semirrecta(mu: Fraction, s2: Fraction, a: Fraction, cerrado: bool,
                         refl: int) -> dict:
    """Extremos de P(X ∈ I) con I = (a, ∞) o [a, ∞) (con ``refl`` = −1 se trabaja con −X
    y el resultado se escribe para I = (−∞, −a) o (−∞, −a]). Cantelli es el óptimo:
    testigo de dos puntos y certificado g = ((x − c)/(a − c))² comprobados exactos."""
    def en_I(x):
        return x >= a if cerrado else x > a

    def ley(pts):
        if any(q < 0 for _, q in pts) or sum(q for _, q in pts) != 1:
            raise C.error("INTERNAL", "testigo con probabilidades inválidas")
        m = sum(x * q for x, q in pts)
        if m != mu or sum((x - mu) ** 2 * q for x, q in pts) != s2:
            raise C.error("INTERNAL", "el testigo no tiene la media o la varianza pedidas")
        return sum(q for x, q in pts if en_I(x))

    def texto(pts):
        return _texto_ley([(refl * x, q) for x, q in sorted(pts, key=lambda p: refl * p[0])])

    def certifica(g, dentro: bool, valor: Fraction) -> str:
        ok = g[2] >= 0 and _g_min(g, None, None) >= 0
        ok = ok and (_g_min(g, a, None) >= 1 if dentro else _g_min(g, None, a) >= 1)
        if not ok or _g_esperanza(g, mu, s2) != valor:
            raise C.error("INTERNAL", "el certificado dual no acota o no da el valor")
        al, be, ga = g
        return f"g(y) = {al} + ({be})·y + ({ga})·y², y = {'X' if refl > 0 else '−X'}, E[g] = {valor}"

    d = mu - a
    ks = (10, 100, 1000)
    certificados, notas, fam_inf, familia = [], [], [], []
    testigo_inf = testigo_sup = None
    if d > 0:
        # --- μ dentro: supremo 1 alcanzado
        s_ = d / 2
        t_ = s2 / s_
        pts = [(mu - s_, t_ / (s_ + t_)), (mu + t_, s_ / (s_ + t_))]
        if ley(pts) != 1:
            raise C.error("INTERNAL", "el testigo del supremo no queda dentro")
        sup, sup_alc, testigo_sup = Fraction(1), True, texto(pts)
        # --- ínfimo: 1 − σ²/(σ² + d²) (Cantelli por debajo)
        V = s2 / (s2 + d * d)
        c = mu + s2 / d
        certificados.append("P(X ∉ I) ≤ E[g]: " + certifica(_g_cuadrado(c, c - a), False, V))
        inf = 1 - V
        if not cerrado:
            pts = [(a, V), (c, 1 - V)]
            if ley(pts) != inf:
                raise C.error("INTERNAL", "el testigo del ínfimo no da el valor")
            inf_alc, testigo_inf = True, texto(pts)
        else:
            inf_alc = False
            for k in ks:
                eps = max(Fraction(1), d) / k
                e = d + eps
                Ve = s2 / (s2 + e * e)
                pts = [(a - eps, Ve), (mu + s2 / e, 1 - Ve)]
                fam_inf.append({"eps": str(eps), "P": str(ley(pts)), "ley": texto(pts)})
            notas.append("ínfimo no alcanzado con I cerrado: g = 1 solo en el borde, que está dentro")
        notas.append(f"ínfimo 1 − σ²/(σ² + d²) con d = {d} (Cantelli)")
    elif d == 0:
        # μ en el borde: supremo 1 si cerrado no alcanzado; ínfimo 0 no alcanzado si cerrado
        sup = Fraction(1)
        inf = Fraction(0)
        sup_alc = inf_alc = False
        for k in ks:
            eps = Fraction(1, k)
            p = eps * eps / (s2 + eps * eps)
            L = s2 / eps
            arriba = [(a + eps, 1 - p), (a - L, p)]      # casi todo dentro
            abajo = [(a - eps, 1 - p), (a + L, p)]       # casi todo fuera
            familia.append({"eps": str(eps), "P": str(ley(arriba)), "ley": texto(arriba)})
            fam_inf.append({"eps": str(eps), "P": str(ley(abajo)), "ley": texto(abajo)})
        notas.append("μ en el borde: supremo 1 e ínfimo 0, ninguno alcanzado "
                     "(una ley a un solo lado de μ con media μ es constante)")
        certificados.append("sin certificado: los valores son los triviales 0 y 1")
    else:
        e = -d
        # --- ínfimo 0 alcanzado: toda la masa fuera de I
        t_ = e if not cerrado else e / 2
        s_ = s2 / t_
        pts = [(mu + t_, s_ / (s_ + t_)), (mu - s_, t_ / (s_ + t_))]
        if ley(pts) != 0:
            raise C.error("INTERNAL", "el testigo del ínfimo no queda fuera")
        inf, inf_alc, testigo_inf = Fraction(0), True, texto(pts)
        # --- supremo de Cantelli
        sup = s2 / (s2 + e * e)
        c = mu - s2 / e
        certificados.append("P(X ∈ I) ≤ E[g]: " + certifica(_g_cuadrado(c, a - c), True, sup))
        if cerrado:
            pts = [(a, sup), (c, 1 - sup)]
            if ley(pts) != sup:
                raise C.error("INTERNAL", "el testigo del supremo no da la cota")
            sup_alc, testigo_sup = True, texto(pts)
        else:
            sup_alc = False
            for k in ks:
                eps = max(Fraction(1), e) / k
                ee = e + eps
                q = s2 / (s2 + ee * ee)
                pts = [(a + eps, q), (mu - s2 / ee, 1 - q)]
                familia.append({"eps": str(eps), "P": str(ley(pts)), "ley": texto(pts)})
            notas.append("supremo no alcanzado con I abierto: g = 1 solo en el borde, fuera de I")
        notas.insert(0, f"μ fuera de I: ínfimo 0 alcanzado; supremo σ²/(σ² + d²) con "
                        f"d = {e} (Cantelli)")
    for f in familia:
        if not Fraction(f["P"]) < sup:
            raise C.error("INTERNAL", "la familia del supremo lo supera")
    for f in fam_inf:
        if not Fraction(f["P"]) > inf:
            raise C.error("INTERNAL", "la familia del ínfimo lo supera")
    borde = refl * a
    if refl > 0:
        texto_I = f"[{borde}, ∞)" if cerrado else f"({borde}, ∞)"
    else:
        texto_I = f"(−∞, {borde}]" if cerrado else f"(−∞, {borde})"
    return {"calculo": "extremos_intervalo", "media": str(refl * mu), "varianza": str(s2),
            "intervalo": texto_I,
            "infimo": str(inf), "infimo_alcanzado": inf_alc, "testigo_infimo": testigo_inf,
            "familia_infimo": fam_inf,
            "supremo": str(sup), "supremo_alcanzado": sup_alc,
            "testigo_supremo": testigo_sup, "familia_supremo": familia,
            "certificados": certificados,
            "detalle": "; ".join([f"ínfimo {inf}" + (" (alcanzado)" if inf_alc else ""),
                                  f"supremo {sup}" + (" (alcanzado)" if sup_alc else "")]
                                 + notas)}
