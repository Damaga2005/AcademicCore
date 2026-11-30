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


@dataclass(frozen=True)
class SolucionRecurrencia:
    modos: tuple            # ((c, r, k), …): término c·n^k·r^n
    constante: Fraction     # solución particular (segundo miembro constante)
    texto: str
    comprobacion: str

    def valor(self, n: int) -> Fraction:
        return self.constante + sum((c * Fraction(n) ** k * r ** n for c, r, k in self.modos), Fraction(0))


def _raices_racionales(coef: list) -> list:
    """Raíces racionales (con multiplicidad) de Σ coef[i]·r^(N−i) (coeficientes Fraction, descendentes)."""
    from math import gcd
    p = list(coef)
    while p and p[-1] == 0:          # raíz r = 0: no aparece en una recurrencia bien planteada
        p.pop()
    def enteros(q: list) -> list:
        m = 1
        for c in q:
            m = m * c.denominator // gcd(m, c.denominator)
        return [int(c * m) for c in q]

    def divisores(x: int) -> list:
        x = abs(x)
        return [d for d in range(1, x + 1) if x % d == 0] if x else [1]
    raices = []
    while len(p) > 1:
        ent = enteros(p)
        hallada = None
        for pnum in divisores(ent[-1]):
            for q in divisores(ent[0]):
                for sg in (1, -1):
                    r = Fraction(sg * pnum, q)
                    if sum(Fraction(c) * r ** (len(ent) - 1 - i) for i, c in enumerate(ent)) == 0:
                        hallada = r
                        break
                if hallada is not None:
                    break
            if hallada is not None:
                break
        if hallada is None:
            raise EntradaInvalida("la ecuación característica tiene raíces no racionales: fuera de alcance")
        raices.append(hallada)
        nuevo, acc = [], Fraction(0)              # división sintética
        for c in p[:-1]:
            acc = acc * hallada + c
            nuevo.append(acc)
        p = nuevo
    return raices


def recurrencia_cerrada(a: list, segundo_miembro: str, iniciales: dict) -> SolucionRecurrencia:
    """Solución cerrada de Σ_k a_k·y[n−k] = c (c constante) con las condiciones ``iniciales`` = {n: y[n]}.

    ``a`` = [a_0, a_1, …, a_N] (texto o número, racionales). Raíces características racionales (múltiples
    incluidas: n^k·r^n); fuera de eso, ``EntradaInvalida``. Segundo camino: se itera la recurrencia desde las
    condiciones dadas y se compara con la forma cerrada en 30 pasos (exacto)."""
    A = [Fraction(str(x)) for x in a]
    C = Fraction(str(segundo_miembro))
    N = len(A) - 1
    if N < 1 or A[0] == 0 or A[-1] == 0:
        raise EntradaInvalida("a_0 y a_N deben ser no nulos y N ≥ 1")
    if len(iniciales) != N:
        raise EntradaInvalida(f"hacen falta {N} condiciones iniciales")
    suma = sum(A)
    if suma == 0 and C != 0:
        raise EntradaInvalida("r = 1 es raíz característica: la particular constante no vale (fuera de alcance)")
    yp = C / suma if C != 0 else Fraction(0)
    raices = _raices_racionales(A)                         # Σ a_k r^{N−k}: coeficientes en orden descendente
    modos, vistos = [], {}
    for r in raices:
        k = vistos.get(r, 0)
        vistos[r] = k + 1
        modos.append((r, k))
    # sistema lineal exacto para los coeficientes
    ns = sorted(iniciales)
    M = [[Fraction(n) ** k * r ** n for r, k in modos] + [Fraction(str(iniciales[n])) - yp] for n in ns]
    for i in range(N):                                     # Gauss–Jordan con Fraction
        piv = next(j for j in range(i, N) if M[j][i] != 0)
        M[i], M[piv] = M[piv], M[i]
        M[i] = [x / M[i][i] for x in M[i]]
        for j in range(N):
            if j != i and M[j][i] != 0:
                f = M[j][i]
                M[j] = [x - f * y for x, y in zip(M[j], M[i])]
    coefs = [M[i][N] for i in range(N)]
    sol = SolucionRecurrencia(tuple((c, r, k) for c, (r, k) in zip(coefs, modos)), yp, "", "")
    partes = [f"({c})·" + (f"n^{k}·" if k else "") + f"({r})^n" for c, (r, k) in zip(coefs, modos) if c] + [f"{yp}"]
    texto = "y[n] = " + " + ".join(partes)
    # segundo camino: iterar desde las condiciones (ventana de N valores consecutivos)
    ok = all(sol.valor(n) == Fraction(str(iniciales[n])) for n in ns)
    if ok and ns == list(range(ns[0], ns[0] + N)):
        ventana = [Fraction(str(iniciales[n])) for n in ns]
        n = ns[-1]
        for _ in range(30):
            n += 1
            y = (C - sum(A[k] * ventana[-k] for k in range(1, N + 1))) / A[0]
            ok = ok and y == sol.valor(n)
            ventana = ventana[1:] + [y]
    comp = ("la forma cerrada cumple las condiciones y coincide con la recurrencia iterada 30 pasos (exacto)" if ok
            else "DIFIERE de la recurrencia iterada")
    if not ok:
        raise EntradaInvalida(comp)
    return SolucionRecurrencia(sol.modos, yp, texto, comp)


def despeja_bloque(h: MS.Razon, incognita: str, fijos: dict, dato: MS.Razon) -> MS.Razon:
    """El bloque ``incognita`` que hace que H, con los símbolos ``fijos`` = {símbolo: valor}, valga ``dato``.

    H es lineal-fraccional en el bloque (H = (a + b·F)/(c + d·F), como sale de un grafo con F en una rama):
    F = (dato·c − a)/(b − dato·d), exacto. Si F aparece con grado > 1, ``EntradaInvalida``. Segundo camino: con el
    F hallado, H vuelve a dar ``dato`` en 3 puntos racionales del retardo."""
    from academic_core.domain.circuits.circuits.magnetico_literal import sustituye
    hf = h
    for k, v in fijos.items():
        hf = sustituye(hf, k, MS.Razon(MS._const(Fraction(str(v))), MS._UNO))
    pn, pd = _coef_en(hf.num, incognita), _coef_en(hf.den, incognita)
    if max(pn, default=0) > 1 or max(pd, default=0) > 1:
        raise EntradaInvalida(f"{incognita} aparece con grado > 1: no es lineal-fraccional")
    a, b = pn.get(0, {}), pn.get(1, {})
    c, d = pd.get(0, {}), pd.get(1, {})
    # F = (dato·c − a)/(b − dato·d) con dato = p/q ⇒ F = (p·c − q·a)/(q·b − p·d)
    p_, q_ = dato.num, dato.den
    num = MS._suma(MS._prod(p_, c), MS._neg(MS._prod(q_, a)))
    den = MS._suma(MS._prod(q_, b), MS._neg(MS._prod(p_, d)))
    if not den:
        raise EntradaInvalida(f"ningún {incognita} da ese valor (la H no depende de él)")
    F = MS.Razon(num, den)
    comprobado = sustituye(hf, incognita, F)
    libres = sorted({v for pol in (comprobado.num, comprobado.den, dato.num, dato.den) for m in pol for v, _e in m})
    for semilla in (2, 5, 9):
        vals = {v: Fraction(semilla + i, 7 + i) for i, v in enumerate(libres)}
        if comprobado.evalua(vals) != dato.evalua(vals):
            raise EntradaInvalida(f"el {incognita} despejado no reproduce el dato")
    return F


__all__ = ["RangoEstabilidad", "SolucionRecurrencia", "despeja_bloque", "rango_estabilidad_dt", "recurrencia_cerrada", "transferencia_sfg"]
