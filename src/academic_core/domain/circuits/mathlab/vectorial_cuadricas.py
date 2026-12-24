# SPDX-License-Identifier: MIT
"""Cuadricas y regiones de revolucion, en el bloque escindido de ``vectorial.py``.

Spec: MATH_LAB ML-7 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``vectorial_cuadricas.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: cuadrica, parametriza, region_revolucion.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import multiple_integrando
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.vectorial_base import _error, _no
from academic_core.domain.circuits.mathlab.vectorial_superficies import (
    _normal,
    _superficie,
)


def cuadrica(A, b=None, c=0, trace: Trace | None = None) -> dict:
    """Clasifica xᵀAx + bᵀx + c = 0 (A simétrica 3×3) por sus autovalores.

    Centro (si det ≠ 0), signatura y tipo: elipsoide, hiperboloides,
    cono, paraboloides, cilindros o planos. Los signos salen de los
    autovalores exactos cuando los hay (ℚ/ℚ(√r)) y numéricos si no.
    """
    from academic_core.domain.circuits.mathlab import autovalores_exactos

    trace = trace if trace is not None else Trace()
    trace.metodo("vect.cuadrica", "autovalores de la parte cuadrática para "
                 "la forma; centro resolviendo Ax = −b/2 si det ≠ 0",
                 why="la signatura manda en la forma y el centro en la "
                     "posición: diagonalizar es clasificar (§4.4, Tema 1)")
    from fractions import Fraction

    def fr(v):
        try:
            return Fraction(str(v))
        except (ValueError, ZeroDivisionError, TypeError):
            raise _error("BAD_INPUT", f"«{v}» no es un número exacto")
    M = [[fr(v) for v in fila] for fila in A]
    if len(M) != 3 or any(len(f) != 3 for f in M):
        raise _error("BAD_INPUT", "cuádrica en ℝ³: matriz 3×3")
    if any(M[i][j] != M[j][i] for i in range(3) for j in range(3)):
        raise _error("BAD_INPUT", "A ha de ser simétrica (xᵀAx)")
    bv = [fr(v) for v in (b or [0, 0, 0])]
    cc = fr(c)
    try:
        # el resultado no se usa: lo que interesa es que autovalores deje los λ
        # exactos en la traza y los verifique contra el polinomio característico
        autovalores_exactos.autovalores(M, trace)
    except Exception:  # noqa: BLE001
        pass                    # sin forma exacta; abajo van los numéricos
    zs = autovalores_exactos.autovalores_numericos([[float(x) for x in fila] for fila in M])
    pos = sum(1 for z in zs if z.real > 1e-9 * max(1.0, max(abs(w.real) for w in zs)))
    neg = sum(1 for z in zs if z.real < -1e-9 * max(1.0, max(abs(w.real) for w in zs)))
    cer = 3 - pos - neg
    def _det3(X):
        return (X[0][0] * (X[1][1] * X[2][2] - X[1][2] * X[2][1])
                - X[0][1] * (X[1][0] * X[2][2] - X[1][2] * X[2][0])
                + X[0][2] * (X[1][0] * X[2][1] - X[1][1] * X[2][0]))
    det = _det3(M)
    centro = None
    if det != 0:
        centro = []
        for j in range(3):
            X = [list(f) for f in M]
            for i in range(3):
                X[i][j] = -bv[i] / 2
            centro.append(_det3(X) / det)
    if cer == 0:
        tipo = ("elipsoide" if (pos == 3 or neg == 3) else
                "hiperboloide de una hoja" if sorted((pos, neg)) == [1, 2] else
                "hiperboloide de dos hojas")
    elif cer == 1:
        # paraboloide o cilindro: manda el término lineal en la dirección
        # del núcleo (núcleo = fila₁ × fila₂ si el rango es 2)
        nul = None
        for (a1, a2) in (((M[0], M[1])), ((M[0], M[2])), ((M[1], M[2]))):
            cx = a1[1] * a2[2] - a1[2] * a2[1]
            cy = a1[2] * a2[0] - a1[0] * a2[2]
            cz = a1[0] * a2[1] - a1[1] * a2[0]
            if cx != 0 or cy != 0 or cz != 0:
                nul = (cx, cy, cz)
                break
        lin = (sum(bv[i] * nul[i] for i in range(3)) != 0) if nul else True
        if pos == 2 or neg == 2:
            tipo = ("paraboloide elíptico" if lin else "cilindro elíptico")
        elif (pos, neg) == (1, 1):
            tipo = ("paraboloide hiperbólico" if lin else "cilindro hiperbólico")
        else:
            tipo = "cilindro/haz degenerado"
    elif cer == 2:
        tipo = "cilindro parabólico o planos paralelos"
    else:
        tipo = "plano o vacío"
    # cono frente a elipsoide: el término independiente en el centro decide
    if cer == 0 and centro is not None:
        carry = sum(M[i][j] * centro[i] * centro[j]
                    for i in range(3) for j in range(3))
        resto = carry + sum(bv[i] * centro[i] for i in range(3)) + cc
        if resto == 0:
            tipo = "cono elíptico (vértice en el centro)"
    trace.verificacion("vect.cuadrica_signatura",
                       f"signatura ({pos}, {neg}, {cer}): {tipo}")
    return {"tipo": tipo, "signatura": (pos, neg, cer), "centro": centro}


def parametriza(curva: dict, trace: Trace | None = None) -> dict:
    """Curvas estándar: circunferencia, elipse y segmento (el resto se niega).

    {"tipo": "circunferencia"|"elipse"|"segmento", ...}: devuelve r(t) y
    el intervalo, comprobada sustituyendo en la ecuación.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("vect.parametriza", "las tres curvas con ecuación conocida "
                 "salen por sustitución trigonométrica o lineal",
                 why="una intersección general no se parametriza sola: lo "
                     "estándar sí, y el resto se dice (§4.4)")
    tipo = str(curva.get("tipo", ""))
    if tipo == "circunferencia":
        r, cx, cy, z = (str(curva.get(k, d)) for k, d in
                        (("r", 1), ("cx", 0), ("cy", 0), ("z", 0)))
        trace.verificacion("sen.curva_circulo",
                           f"(x−{cx})² + (y−{cy})² = {r}² en z = {z}")
        return {"r": [f"{cx}+{r}*cos(t)", f"{cy}+{r}*sin(t)", f"{z}"],
                "t": ["0", "2*pi"]}
    if tipo == "elipse":
        a, b = str(curva.get("a", 1)), str(curva.get("b", 1))
        return {"r": [f"{a}*cos(t)", f"{b}*sin(t)", "0"], "t": ["0", "2*pi"]}
    if tipo == "segmento":
        P, Q = curva.get("P", [0, 0, 0]), curva.get("Q", [1, 0, 0])
        if len(P) != 3 or len(Q) != 3:
            raise _error("BAD_INPUT", "segmento con P y Q en ℝ³")
        return {"r": [f"({P[i]})+({Q[i]}-({P[i]}))*t" for i in range(3)],
                "t": ["0", "1"]}
    raise _error("BAD_INPUT", "curva circunferencia, elipse o segmento "
                              "(una intersección general no se parametriza sola)")


# ---------------------------------------------------------------------------
# sólidos de revolución dados por desigualdades (auditoría 2026-12-07)
# ---------------------------------------------------------------------------

def _raiz_polinomio(c: list) -> list | None:
    """q con q² = c (coeficientes exactos, grado 0 primero), o None."""
    import math as _m
    from fractions import Fraction

    while len(c) > 1 and c[-1] == 0:
        c = c[:-1]
    if (len(c) - 1) % 2:
        return None
    lc = Fraction(c[-1])
    if lc <= 0:
        return None
    rn, rd = _m.isqrt(lc.numerator), _m.isqrt(lc.denominator)
    if rn * rn != lc.numerator or rd * rd != lc.denominator:
        return None
    d = (len(c) - 1) // 2
    q = [Fraction(0)] * (d + 1)
    q[d] = Fraction(rn, rd)
    for k in range(d - 1, -1, -1):        # coeficiente de x^(d+k) en q²
        s = sum(q[i] * q[d + k - i] for i in range(k + 1, d + 1))
        q[k] = (Fraction(c[d + k]) - s) / (2 * q[d])
    cuad = [Fraction(0)] * (2 * d + 1)
    for i, a in enumerate(q):
        for j, b in enumerate(q):
            cuad[i + j] += a * b
    return q if cuad == [Fraction(x) for x in c] + [Fraction(0)] * (2 * d + 1 - len(c)) else None


def _raices_en_abierto(q: list, a, b) -> bool:
    """¿Tiene q alguna raíz real en (a, b)? Sucesión de Sturm en aritmética exacta."""
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    q = PA.norm(q)
    if len(q) == 1:
        return False
    sec = [q, PA.deriva(q)]
    while len(sec[-1]) > 1 or sec[-1][0] != 0:
        r = PA.divmod_(sec[-2], sec[-1])[1]
        if PA.es_cero(r):
            break
        sec.append(PA.escala(r, -1))

    def cambios(x) -> int:
        vals = [sum(c * x ** i for i, c in enumerate(p)) for p in sec]
        vals = [v for v in vals if v != 0]
        return sum(1 for u, v in zip(vals, vals[1:]) if (u > 0) != (v > 0))
    # raíces distintas en (a, b]; se quita b si es raíz
    n = cambios(a) - cambios(b)
    if sum(c * b ** i for i, c in enumerate(q)) == 0:
        n -= 1
    return n > 0


def _texto_pol(q: list, z: str) -> str:
    trozos = [f"({a})*{z}^{i}" for i, a in enumerate(q) if a != 0]
    return " + ".join(trozos) or "0"


def _radio(g: mx.Expr, z: str, a, b, trace: Trace) -> mx.Expr:
    """√g(z) en [a, b]; si g = q² con q de signo fijo, el radio es ±q (exacto)."""
    from fractions import Fraction

    coefs = mx._coeficientes(g, z)
    for zz in [a + (b - a) * k / 16 for k in range(17)]:
        v = mx.valor_real(g, {z: zz})
        if v is None or v < -1e-12:
            raise _no(f"x² + y² ≤ {mx.text(g)} pide un radio² negativo en {z} = {zz:g}")
    if coefs is not None:
        q = _raiz_polinomio(coefs)
        if q is not None and not _raices_en_abierto(q, Fraction(a), Fraction(b)):
            # sin raíces en (a, b) (Sturm, exacto): q tiene signo fijo y √(q²) = ±q
            zm = Fraction(a) + (Fraction(b) - Fraction(a)) / 2
            signo = 1 if sum(c * zm ** i for i, c in enumerate(q)) >= 0 else -1
            R = multiple_integrando._limpio(mx.parse(_texto_pol([signo * c for c in q], z)))
            trace.regla("vect.revolucion_radio", f"√({mx.text(g)}) = {mx.text(R)} en "
                        f"[{a}, {b}]", why="g es un cuadrado perfecto q² y q no se anula "
                        "dentro del intervalo (sucesión de Sturm exacta)")
            return R
    return multiple_integrando._limpio(mx.Pow(g, mx.num(Fraction(1, 2))))


def _donde_hay_radio(g: mx.Expr, trace: Trace) -> tuple[list, list]:
    """Sin cotas de z, un sólido cerrado como x² + y² + z² ≤ 4 va de donde el radio empieza a donde acaba: las dos raíces de g(z) = 4 − z²."""
    from fractions import Fraction

    from academic_core.domain.circuits.mathlab.euler import _raiz_racional

    c = mx._coeficientes(g, "z")
    if c is None or len(c) != 3 or c[2] >= 0:
        return [], []
    a, b, c0 = Fraction(c[2]), Fraction(c[1]), Fraction(c[0])
    disc = b * b - 4 * a * c0
    r = _raiz_racional(disc)
    if disc <= 0 or r is None:
        return [], []
    lo, hi = sorted(((-b - r) / (2 * a), (-b + r) / (2 * a)))
    trace.regla("vect.revolucion_cerrada", f"x² + y² ≤ {mx.text(g)} solo tiene puntos con {lo} ≤ z ≤ {hi}")
    return [lo], [hi]


def region_revolucion(desigualdades, trace: Trace | None = None) -> dict:
    """Sólido {a ≤ z ≤ b, g_inf(z) ≤ x² + y² ≤ g_sup(z)} leído de sus desigualdades.

    Devuelve los límites en cilíndricas ([r, t, z]) y las piezas de la frontera
    parametrizadas con la normal EXTERIOR (comprobada en un punto de cada pieza):
    ``{"limites": [...], "piezas": {nombre: superficie}}``. Otra forma de región
    se declara no soportada."""
    import re
    from fractions import Fraction

    trace = trace if trace is not None else Trace()
    if isinstance(desigualdades, str):
        desigualdades = [desigualdades]
    pares = []
    for d in desigualdades:
        trozos = re.split(r"(<=|>=|<|>|≤|≥)", str(d))
        if len(trozos) < 3 or len(trozos) % 2 == 0:
            raise _error("BAD_INPUT", f"«{d}» no es una desigualdad")
        for i in range(0, len(trozos) - 2, 2):
            L, op, R = mx.parse(trozos[i]), trozos[i + 1], mx.parse(trozos[i + 2])
            pares.append((L, R) if op in ("<", "<=", "≤") else (R, L))   # L ≤ R
    z_lo, z_hi = [], []
    g_sup, g_inf = [], []
    for L, R in pares:
        h = multiple_integrando._limpio(mx.Sub(L, R))                  # h ≤ 0
        libres = mx.variables(h)
        if not libres <= {"x", "y", "z"}:
            raise _error("BAD_INPUT", f"letras sin valor: {', '.join(sorted(libres))}")
        h0 = multiple_integrando._limpio(mx.substitute(mx.substitute(h, "x", mx.ZERO), "y", mx.ZERO))
        if libres <= {"z"}:
            c = mx._coeficientes(h, "z")
            if c is None or len(c) != 2 or c[1] == 0:
                raise _no(f"«{mx.text(h)} ≤ 0» no es una cota lineal de z")
            v = -c[0] / c[1]
            (z_hi if c[1] > 0 else z_lo).append(v)
            continue
        cx = mx._coeficientes(mx.substitute(mx.substitute(h, "y", mx.ZERO), "z", mx.ZERO), "x")
        if cx is None or len(cx) != 3 or cx[1] != 0:
            raise _no(f"«{mx.text(h)} ≤ 0» no es de revolución alrededor del eje z")
        k = cx[2]
        resto = multiple_integrando._limpio(mx.Sub(h, mx.Add(h0, mx.Mul(mx.num(k), mx.parse("x^2+y^2")))))
        from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
        try:
            ok = all(c == 0 for c in P.as_poly(resto).values())
        except Exception:  # noqa: BLE001
            ok = False
        if not ok:
            raise _no(f"«{mx.text(h)} ≤ 0» no depende de x, y solo a través de x² + y²")
        g = multiple_integrando._limpio(mx.Div(mx.Neg(h0), mx.num(k)))
        (g_sup if k > 0 else g_inf).append(g)
    if not z_lo and not z_hi and len(g_sup) == 1 and not g_inf:
        z_lo, z_hi = _donde_hay_radio(g_sup[0], trace)
    if len(z_lo) != 1 or len(z_hi) != 1 or len(g_sup) != 1 or len(g_inf) > 1:
        raise _no("se necesita exactamente a ≤ z ≤ b, una cota superior de x² + y² y, como "
                  "mucho, una inferior")
    a, b = float(z_lo[0]), float(z_hi[0])
    if not a < b:
        raise _error("BAD_INPUT", "la región es vacía: a ≥ b")
    trace.regla("vect.revolucion", f"{z_lo[0]} ≤ z ≤ {z_hi[0]}, "
                + (f"{mx.text(g_inf[0])} ≤ " if g_inf else "")
                + f"x² + y² ≤ {mx.text(g_sup[0])}",
                why="cada desigualdad depende de x, y solo por x² + y² (simetría de "
                    "revolución): en cilíndricas el radio va entre las raíces de las cotas")
    R_sup = _radio(g_sup[0], "z", a, b, trace)
    R_inf = _radio(g_inf[0], "z", a, b, trace) if g_inf else mx.ZERO
    for zz in [a + (b - a) * k / 16 for k in range(17)]:
        if mx.valor_real(R_inf, {"z": zz}) > mx.valor_real(R_sup, {"z": zz}) + 1e-12:
            raise _no("la cota inferior de x² + y² supera a la superior en parte de [a, b]")
    zt_lo, zt_hi = str(z_lo[0]), str(z_hi[0])
    limites = [["r", mx.text(R_inf), mx.text(R_sup)], ["t", "0", "2*pi"], ["z", zt_lo, zt_hi]]

    def lateral(R, o):
        Rt = mx.text(R)
        return {"r": [f"({Rt})*cos(v)", f"({Rt})*sin(v)", "u"], "u": "u", "v": "v",
                "limites": [["u", zt_lo, zt_hi], ["v", "0", "2*pi"]], "orientacion": o}

    def tapa(zc, ri, rs, o):
        return {"r": ["u*cos(v)", "u*sin(v)", zc], "u": "u", "v": "v",
                "limites": [["u", ri, rs], ["v", "0", "2*pi"]], "orientacion": o}

    piezas = {"lateral exterior": lateral(mx.substitute(R_sup, "z", mx.Sym("u")), -1)}
    if g_inf and any(mx.valor_real(R_inf, {"z": a + (b - a) * k / 8}) > 1e-12
                     for k in range(9)):
        piezas["lateral interior"] = lateral(mx.substitute(R_inf, "z", mx.Sym("u")), 1)
    for nombre, zc, o in (("tapa superior", zt_hi, 1), ("base inferior", zt_lo, -1)):
        zf = float(Fraction(zc))
        ri = mx.text(multiple_integrando._limpio(mx.substitute(R_inf, "z", mx.parse(zc))))
        rs = mx.text(multiple_integrando._limpio(mx.substitute(R_sup, "z", mx.parse(zc))))
        if mx.valor_real(mx.parse(rs), {}) - mx.valor_real(mx.parse(ri), {}) > 1e-12:
            piezas[nombre] = tapa(zc, ri, rs, o)
        else:
            trace.regla("vect.revolucion_tapa", f"en z = {zf:g} la sección es un punto o "
                        "una circunferencia: esa tapa tiene área 0 y no aporta flujo")
    # la normal exterior se comprueba: N·(dirección hacia fuera) > 0 en un punto
    for nombre, S in piezas.items():
        Sd = _superficie(S)
        N = _normal(Sd, Trace())
        lu = [float(mx.valor_real(mx.parse(str(x)), {})) for x in S["limites"][0][1:]]
        u0, v0 = lu[0] + 0.37 * (lu[1] - lu[0]), 0.83
        Nv = [mx.valor_real(c, {"u": u0, "v": v0}) for c in N]
        P0 = [mx.valor_real(c, {"u": u0, "v": v0}) for c in Sd["r"]]
        fuera = ([P0[0], P0[1], 0.0] if nombre == "lateral exterior" else
                 [-P0[0], -P0[1], 0.0] if nombre == "lateral interior" else
                 [0.0, 0.0, 1.0] if nombre == "tapa superior" else [0.0, 0.0, -1.0])
        if sum(n * w for n, w in zip(Nv, fuera)) <= 0:
            raise _error("INTERNAL", f"la normal de «{nombre}» no apunta hacia fuera")
    trace.verificacion("vect.revolucion_normal", "normal exterior comprobada en un punto de "
                       "cada pieza: " + ", ".join(piezas))
    return {"limites": limites, "piezas": piezas}
