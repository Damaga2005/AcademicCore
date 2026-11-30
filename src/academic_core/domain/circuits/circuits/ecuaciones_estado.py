# SPDX-License-Identifier: MIT
"""2026-11-29: las **ecuaciones de estado** de un circuito lineal, ``ẋ = A·x + B·u``,
``y = C·x + D·u``, sacadas por el motor (lo que un examen pide escribir a mano).

Estado: la tensión de cada condensador (pin 1 − pin 2) y la corriente de cada bobina (del pin 1 al
2), en el orden de ``estados`` (por defecto, el de los componentes). Entradas: las fuentes
independientes que se nombren (todas deben estarlo: una fuente fija daría un término afín).

Camino 1: cada condensador se cambia por una fuente de tensión ``x_C`` y cada bobina por una de
corriente ``x_L``, ambas simbólicas, y las entradas por ``u_*``; el MNA simbólico
(:func:`mna_simbolico.solucion_mna`) resuelve el circuito resistivo que queda y da ``i_C`` y
``v_L`` como combinaciones lineales: ``dv_C/dt = i_C/C`` y ``di_L/dt = v_L/L``. Camino 2: para
cada entrada y cada salida de tensión, ``C(sI − A)⁻¹B + D`` debe coincidir **exactamente** con la
transformada de Laplace del circuito original (``laplace_circuito.tension_en_s``, otro motor) en
tres valores reales de ``s``; si no, ``EntradaInvalida`` (no se devuelven matrices sin comprobar).

Fuera: valores simbólicos de R, L, C (las matrices son numéricas exactas), lazos de condensadores
o cortes de bobinas (estado no mínimo: el MNA sale singular y se declara).
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity


@dataclass(frozen=True)
class EcuacionesEstado:
    estados: tuple          # (ref, "v" | "i")
    entradas: tuple         # refs
    salidas: tuple          # ("V", nodo) | ("I", ref)
    A: tuple
    B: tuple
    C: tuple
    D: tuple
    comprobacion: str


def _lineal(r, variables) -> list:
    """Coeficientes de ``r`` (Razon) en ``variables``; ``ValueError`` si no es lineal sin término libre."""
    from academic_core.domain.circuits.circuits import mna_simbolico as M
    num, den = M._normaliza(r.num, r.den)
    if not den or any(m for m in den):
        raise ValueError("no lineal (denominador con símbolos)")
    d = den[()]
    coef = {v: Fraction(0) for v in variables}
    for m, a in num.items():
        if not m:
            if a != 0:
                raise ValueError("término libre: falta declarar alguna fuente como entrada")
            continue
        if len(m) != 1 or m[0][1] != 1 or m[0][0] not in coef:
            raise ValueError(f"término no lineal o símbolo ajeno: {m}")
        coef[m[0][0]] = a / d
    return [coef[v] for v in variables]


def _libre(usados: set, letra: str) -> str:
    n = 800
    while f"{letra}{n}".upper() in usados:
        n += 1
    usados.add(f"{letra}{n}".upper())
    return f"{letra}{n}"


def _resuelve(M: list, b: list) -> list:
    n = len(M)
    a = [fila[:] + [b[i]] for i, fila in enumerate(M)]
    for c in range(n):
        p = next((r for r in range(c, n) if a[r][c] != 0), None)
        if p is None:
            raise ZeroDivisionError("sI − A singular")
        a[c], a[p] = a[p], a[c]
        for r in range(n):
            if r != c and a[r][c] != 0:
                f = a[r][c] / a[c][c]
                a[r] = [x - f * y for x, y in zip(a[r], a[c])]
    return [a[i][n] / a[i][i] for i in range(n)]


def ecuaciones_de_estado(circuito: Circuit, entradas, salidas=(), estados=None) -> EcuacionesEstado:
    from academic_core.domain.circuits.circuits import mna_simbolico as MS
    entradas = tuple(entradas)
    salidas = tuple(salidas)
    por_ref = {c.ref: c for c in circuito.components}
    for e in entradas:
        if e not in por_ref or por_ref[e].type.upper() not in ("V", "I"):
            raise EntradaInvalida(f"{e} no es una fuente independiente del circuito")
    for c in circuito.components:
        if c.type.upper() in ("V", "I") and c.ref not in entradas:
            raise EntradaInvalida(f"{c.ref} es una fuente independiente: declárala como entrada")
    alm = [c for c in circuito.components if c.type.upper() in ("C", "L")]
    if estados is not None:
        orden = {r: i for i, r in enumerate(estados)}
        if set(orden) != {c.ref for c in alm}:
            raise EntradaInvalida("estados: nombra cada C y L una vez")
        alm.sort(key=lambda c: orden[c.ref])
    if not alm:
        raise EntradaInvalida("el circuito no tiene condensadores ni bobinas")
    usados = {c.ref.upper() for c in circuito.components}
    res = Circuit(f"{circuito.name}·estado")
    simb, xs, sustituta = {}, [], {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "C":
            ref = _libre(usados, "V")
            res.add(Component(ref, "V", parse_quantity("1 V"), {"+": c.pins["1"], "-": c.pins["2"]}))
            simb[ref] = f"x_{c.ref}"
            sustituta[c.ref] = ref
        elif t == "L":
            ref = _libre(usados, "I")
            res.add(Component(ref, "I", parse_quantity("1 A"), {"+": c.pins["2"], "-": c.pins["1"]}))
            simb[ref] = f"x_{c.ref}"
            sustituta[c.ref] = ref
        else:
            res.add(c)
            if c.ref in entradas:
                simb[c.ref] = f"u_{c.ref}"
    xs = [f"x_{c.ref}" for c in alm]
    us = [f"u_{e}" for e in entradas]
    variables = xs + us
    sol = MS.solucion_mna(res, simb)
    if sol is None or sol.estado != "SOLVED":
        raise EntradaInvalida("el circuito resistivo con los almacenadores como fuentes no se resuelve "
                              "(¿lazo de condensadores o corte de bobinas?): "
                              + (sol.comprobacion if sol else "fuera del MNA simbólico"))
    filas = []
    for c in alm:
        val = Fraction(c.value.to_base())
        if c.type.upper() == "C":
            fila = _lineal(sol.corrientes[sustituta[c.ref]], variables)
        else:
            v1, v2 = sol.tensiones[c.pins["1"]], sol.tensiones[c.pins["2"]]
            fila = [a - b for a, b in zip(_lineal(v1, variables), _lineal(v2, variables))]
        filas.append([x / val for x in fila])
    n = len(xs)
    A = tuple(tuple(f[:n]) for f in filas)
    B = tuple(tuple(f[n:]) for f in filas)
    Cm, Dm = [], []
    for tipo, cual in salidas:
        if tipo == "I" and cual in sustituta and por_ref[cual].type.upper() == "L":
            Cm.append(tuple(Fraction(1 if x == f"x_{cual}" else 0) for x in xs))   # la corriente de L es su estado
            Dm.append(tuple(Fraction(0) for _ in us))
            continue
        if tipo == "V":
            r = sol.tensiones.get(cual)
        elif tipo == "I":
            r = sol.corrientes.get(sustituta.get(cual, cual))
        else:
            raise EntradaInvalida(f"salida {tipo!r}: «V» (nodo) o «I» (elemento)")
        if r is None:
            raise EntradaInvalida(f"salida {(tipo, cual)} no está en el circuito")
        f = _lineal(r, variables)
        Cm.append(tuple(f[:n]))
        Dm.append(tuple(f[n:]))
    comp = _comprueba(circuito, entradas, salidas, A, B, Cm, Dm)
    return EcuacionesEstado(tuple((c.ref, "v" if c.type.upper() == "C" else "i") for c in alm), entradas,
                            salidas, A, B, tuple(Cm), tuple(Dm), comp)


def transferencia(e: EcuacionesEstado, entrada: int, salida: int) -> tuple:
    """``(num, den)`` de ``Y_salida/U_entrada = C(sI − A)⁻¹B + D``, coeficientes de mayor a menor
    grado, ``den`` mónico (polinomio característico), por Faddeev–LeVerrier exacto."""
    A = [list(f) for f in e.A]
    n = len(A)
    ident = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    M = [r[:] for r in ident]
    coef = [Fraction(1)]
    adj = []                                  # M_k: adj(sI − A) = Σ M_k s^(n−1−k)
    for k in range(1, n + 1):
        adj.append([r[:] for r in M])
        AM = [[sum(A[i][t] * M[t][j] for t in range(n)) for j in range(n)] for i in range(n)]
        c = -sum(AM[i][i] for i in range(n)) / k
        coef.append(c)
        M = [[AM[i][j] + c * ident[i][j] for j in range(n)] for i in range(n)]
    b = [e.B[i][entrada] for i in range(n)]
    cfila = e.C[salida]
    num = [sum(cfila[i] * sum(Mk[i][j] * b[j] for j in range(n)) for i in range(n)) for Mk in adj]
    num = [Fraction(0)] + num                 # grado n − 1 → alineado con den (grado n)
    d = e.D[salida][entrada]
    num = [x + d * c for x, c in zip(num, coef)]
    while len(num) > 1 and num[0] == 0:
        num = num[1:]
    return tuple(num), tuple(coef)


def _comprueba(circuito, entradas, salidas, A, B, Cm, Dm) -> str:
    from academic_core.domain.circuits.circuits.laplace_circuito import tension_en_s
    n = len(A)
    vistos = 0
    for j, e in enumerate(entradas):
        exc = Circuit(f"{circuito.name}·u{j}")
        for c in circuito.components:
            if c.type.upper() in ("V", "I"):
                unidad = "V" if c.type.upper() == "V" else "A"
                exc.add(Component(c.ref, c.type, parse_quantity(f"{1 if c.ref == e else 0} {unidad}"),
                                  dict(c.pins), dict(c.parameters)))
            else:
                exc.add(c)
        for k, (tipo, nodo) in enumerate(salidas):
            if tipo != "V":
                continue
            ref_s = tension_en_s(exc, nodo, None, escalon=False)
            for s in (Fraction(1, 3), Fraction(2), Fraction(17, 5)):
                M = [[(s if i == jj else 0) - A[i][jj] for jj in range(n)] for i in range(n)]
                x = _resuelve(M, [B[i][j] for i in range(n)])
                y = sum(Cm[k][i] * x[i] for i in range(n)) + Dm[k][j]
                ev = lambda p: sum(Fraction(cf) * s ** (len(p) - 1 - i) for i, cf in enumerate(p))
                if y != ev(ref_s.num) / ev(ref_s.den):
                    raise EntradaInvalida(f"comprobación: C(sI−A)⁻¹B + D ≠ V_{nodo}(s) de Laplace en s = {s}")
                vistos += 1
    return (f"coincide con la transformada de Laplace del circuito en {vistos} punto(s)" if vistos
            else "sin salidas de tensión: no contrastado con Laplace")


__all__ = ["EcuacionesEstado", "ecuaciones_de_estado", "transferencia"]
