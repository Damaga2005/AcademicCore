# SPDX-License-Identifier: MIT
"""Diagramas de bloques en tiempo discreto y rango de estabilidad en un parámetro (2026-11-30).

* :func:`transferencia_sfg`: H = Y/X de un grafo de flujo de señal general (ramas origen → destino con
  ganancias polinómicas en símbolos; ``R`` es el retardo z⁻¹). Cada nodo vale la suma de lo que le llega:
  x_n = Σ g_{m→n}·x_m (+ X en la entrada); se resuelve por Cramer exacto sobre polinomios
  (`mna_simbolico`), equivalente a la regla de Mason.
* :func:`rango_estabilidad_dt`: los valores de un parámetro (p. ej. K) para los que todos los polos de
  H(z) quedan dentro del círculo unidad.

Alcance declarado del rango: denominador de **orden ≤ 2 en z** con coeficientes polinómicos en el parámetro
(un solo parámetro libre). Las fronteras candidatas son los valores del parámetro en los que un polo pasa por
z = 1, por z = −1, o un par complejo por |z| = 1 (producto de polos = 1), y en los que cae el orden. Entre
candidatas consecutivas la estabilidad no cambia; cada intervalo se clasifica por los módulos de los polos en
un punto interior, y el resultado se contrasta con el test de Jury del motor de control (otro código) en esos
mismos puntos. Fuera de alcance (orden > 2, varios parámetros): ``EntradaInvalida``.
No se cancelan factores comunes de numerador y denominador: un polo cancelado cuenta (estabilidad interna).
Un valor del parámetro que anula el coeficiente principal de D(z) deja H(z) impropia (no causal): no se admite.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits import mna_simbolico as MS
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def _poli(texto: str) -> dict:
    """«10*R», «-1», «K», «1+R» → polinomio de `mna_simbolico` (sin divisiones)."""
    def conv(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return MS._const(Fraction(str(n.value)))
        if isinstance(n, ast.Name):
            return {MS._mono([(n.id, 1)]): Fraction(1)}
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return MS._neg(conv(n.operand))
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult)):
            a, b = conv(n.left), conv(n.right)
            if isinstance(n.op, ast.Add):
                return MS._suma(a, b)
            if isinstance(n.op, ast.Sub):
                return MS._suma(a, MS._neg(b))
            return MS._prod(a, b)
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Pow) and isinstance(n.right, ast.Constant) \
                and isinstance(n.right.value, int) and n.right.value >= 0:
            r = MS._UNO
            for _ in range(n.right.value):
                r = MS._prod(r, conv(n.left))
            return r
        raise EntradaInvalida(f"ganancia no polinómica: {texto!r} (usa +, −, · y potencias enteras)")
    return conv(ast.parse(str(texto), mode="eval").body)


def transferencia_sfg(ramas: list, entrada: str, salida: str) -> MS.Razon:
    """H = salida/entrada del grafo ``ramas`` = [(origen, destino, ganancia), …] (ganancias como texto)."""
    nodos = []
    for o, d, _g in ramas:
        for n in (o, d):
            if n not in nodos:
                nodos.append(n)
    if entrada not in nodos or salida not in nodos:
        raise EntradaInvalida("la entrada y la salida deben aparecer en las ramas")
    if any(d == entrada for _o, d, _g in ramas):
        raise EntradaInvalida("a la entrada no puede llegar ninguna rama (es la fuente)")
    internos = [n for n in nodos if n != entrada]
    idx = {n: i for i, n in enumerate(internos)}
    m = len(internos)
    A = [[(MS._UNO if i == j else {}) for j in range(m)] for i in range(m)]
    z = [{} for _ in range(m)]
    for o, d, g in ramas:
        gp = _poli(g)
        if o == entrada:
            z[idx[d]] = MS._suma(z[idx[d]], gp)
        else:
            A[idx[d]][idx[o]] = MS._suma(A[idx[d]][idx[o]], MS._neg(gp))
    nums, den = MS._cramer(A, z, solo=idx[salida])
    if not den:
        raise EntradaInvalida("el sistema del grafo es singular (lazo con ganancia 1 sin salida)")
    return MS.Razon(nums[idx[salida]], den)


@dataclass(frozen=True)
class RangoEstabilidad:
    intervalos: tuple          # ((desde, hasta, incluye_desde, incluye_hasta), …); None = ±∞
    fronteras: tuple           # valores candidatos del parámetro (Fraction o Decimal)
    denominador_z: tuple       # coeficientes de D(z) en potencias descendentes, como Razon en el parámetro
    texto: str
    comprobacion: str


def _coef_en(p: dict, var: str) -> dict:
    """{potencia de var: polinomio sin var}."""
    out: dict = {}
    for mono, c in p.items():
        e = dict(mono).get(var, 0)
        resto = MS._mono([(v, k) for v, k in mono if v != var])
        out.setdefault(e, {})
        out[e][resto] = out[e].get(resto, Fraction(0)) + c
    return {e: {mm: c for mm, c in q.items() if c} for e, q in out.items()}


def _raices_reales(p: dict, par: str) -> list:
    """Raíces reales de un polinomio de grado ≤ 2 en ``par`` (exactas si son racionales)."""
    c = {e: q.get((), Fraction(0)) for e, q in _coef_en(p, par).items()}
    grado = max((e for e, v in c.items() if v), default=0)
    if grado == 0:
        return []
    if grado == 1:
        return [-c.get(0, Fraction(0)) / c[1]]
    if grado == 2:
        a, b, cc = c[2], c.get(1, Fraction(0)), c.get(0, Fraction(0))
        d = b * b - 4 * a * cc
        if d < 0:
            return []
        rd = Decimal(d.numerator) / Decimal(d.denominator)
        r = rd.sqrt()
        if r * r == rd:
            rf = Fraction(r)
            return [(-b + rf) / (2 * a), (-b - rf) / (2 * a)]
        bd, ad = Decimal(b.numerator) / Decimal(b.denominator), Decimal(a.numerator) / Decimal(a.denominator)
        return [(-bd + r) / (2 * ad), (-bd - r) / (2 * ad)]
    raise EntradaInvalida(f"las fronteras dependen de {par} con grado {grado} > 2: fuera de alcance")


def rango_estabilidad_dt(h: MS.Razon, parametro: str = "K", retardo: str = "R") -> RangoEstabilidad:
    """Rango del ``parametro`` con todos los polos de H(z) en |z| < 1 (H dada en el retardo R = z⁻¹)."""
    import cmath

    from academic_core.domain.circuits.control.poly import Polynomial
    from academic_core.domain.circuits.control.stability import jury_of_poly
    libres = {v for mono in h.den for v, _e in mono} - {retardo}
    if libres - {parametro}:
        raise EntradaInvalida(f"el denominador tiene más símbolos que {parametro}: {sorted(libres - {parametro})}")
    porR = _coef_en(h.den, retardo)            # D(R) = Σ q_j R^j
    n = max(porR)
    if n > 2:
        raise EntradaInvalida(f"orden {n} en z: el rango se calcula hasta orden 2")
    if n == 0:
        raise EntradaInvalida("H no tiene polos en z (sin retardos en el denominador)")
    # D(z) = z^n·D(1/z) = Σ q_j z^{n−j}: coeficiente de z^k es q_{n−k}
    coef = [porR.get(n - k, {}) for k in range(n, -1, -1)]          # descendente: z^n … z^0
    d1 = {}
    dm1 = {}
    for k, q in zip(range(n, -1, -1), coef):
        d1 = MS._suma(d1, q)
        dm1 = MS._suma(dm1, q if k % 2 == 0 else MS._neg(q))
    cand = set(_raices_reales(d1, parametro)) | set(_raices_reales(dm1, parametro))
    cand |= set(_raices_reales(coef[0], parametro))                 # cae el orden
    if n == 2:
        cand |= set(_raices_reales(MS._suma(coef[0], MS._neg(coef[-1])), parametro))   # |z₁z₂| = 1
    front = sorted(cand, key=lambda x: float(x))

    def coefs_en(k_val) -> list:
        return [Fraction(MS.Razon(q, MS._UNO).evalua({parametro: k_val})) if q else Fraction(0) for q in coef]

    def estable(k_val) -> bool:
        a = coefs_en(k_val)
        if a[0] == 0:
            return False          # cae el orden de D(z): H(z) impropia, no causal (y el enunciado pide causal)
        if len(a) == 2:
            return abs(-a[1] / a[0]) < 1
        A, B, C = (complex(float(x)) for x in a)
        r = cmath.sqrt(B * B - 4 * A * C)
        return all(abs(z) < 1 - 1e-12 for z in ((-B + r) / (2 * A), (-B - r) / (2 * A)))

    def jury(k_val) -> bool:
        a = coefs_en(k_val)
        if a[0] == 0:
            return False
        res = jury_of_poly(Polynomial(tuple(Decimal(x.numerator) / Decimal(x.denominator) for x in a)))
        return res.stable

    fr = [Fraction(x) if isinstance(x, Fraction) else Fraction(str(x)) for x in front]
    margen = max([abs(x) for x in fr] + [Fraction(1)]) * 10 + 10
    pruebas = ([fr[0] - margen] if fr else [Fraction(0)]) + \
              [(a + b) / 2 for a, b in zip(fr, fr[1:])] + ([fr[-1] + margen] if fr else [])
    bordes = [None] + front + [None] if fr else [None, None]
    intervalos = []
    ok = True
    for i, k_val in enumerate(pruebas):
        e, j = estable(k_val), jury(k_val)
        ok = ok and e == j
        if e:
            intervalos.append((bordes[i], bordes[i + 1], False, False))
    # en una frontera el polo está sobre el círculo (marginal) o cae el orden: se mira aparte
    for x, xf in zip(front, fr):
        if estable(xf):
            ok = ok and jury(xf)
            intervalos.append((x, x, True, True))
    intervalos.sort(key=lambda t: float("-inf") if t[0] is None else float(t[0]))
    # fundir intervalos contiguos (a, x) + [x, x] + (x, b)
    fundidos = []
    for t in intervalos:
        if fundidos and fundidos[-1][1] is not None and t[0] is not None and fundidos[-1][1] == t[0]:
            a0, _b0, ia, _ib = fundidos[-1]
            fundidos[-1] = (a0, t[1], ia, t[3])
        else:
            fundidos.append(t)

    def fmt(t) -> str:
        a, b, ia, ib = t
        if a is None and b is None:
            return f"todo {parametro}"
        if a is None:
            return f"{parametro} {'≤' if ib else '<'} {float(b):g}"
        if b is None:
            return f"{parametro} {'≥' if ia else '>'} {float(a):g}"
        return f"{float(a):g} {'≤' if ia else '<'} {parametro} {'≤' if ib else '<'} {float(b):g}"

    texto = "; ".join(fmt(t) for t in fundidos) or "ningún valor"
    comp = ("la clasificación por módulos de los polos coincide con el test de Jury del motor de control en "
            f"{len(pruebas) + len(front)} puntos" if ok else "DIFIERE del test de Jury")
    if not ok:
        raise EntradaInvalida(comp)
    return RangoEstabilidad(tuple(fundidos), tuple(front), tuple(MS.Razon(q or {}, MS._UNO) for q in coef),
                            texto, comp)


__all__ = ["RangoEstabilidad", "rango_estabilidad_dt", "transferencia_sfg"]
