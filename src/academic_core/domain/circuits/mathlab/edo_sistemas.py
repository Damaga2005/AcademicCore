# SPDX-License-Identifier: MIT
"""Sistemas y retrato de fases, en el bloque escindido de ``edo.py``.

Spec: MATH_LAB ML-8, §4.5 ecuaciones diferenciales ordinarias (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``edo.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: SistemaEDO, clasifica_fases, sistema.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import laplace_base
from academic_core.domain.circuits.mathlab import laplace_directa
from academic_core.domain.circuits.mathlab import laplace_inversa_parcial
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.edo_base import (
    _error,
    _no,
    _texto_poli,
    limpio,
)
from academic_core.domain.circuits.mathlab.edo_pvi_laplace import inversa_fracciones
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass
class SistemaEDO:
    n: int
    exponencial: list            # Φ(t) = e^{At}: matriz de cuasipolinomios
    solucion: list | None        # x(t) por componentes (texto) si hay condiciones
    autovalores: str
    fases: str                   # clasificación (2×2)
    t: str = "t"

    def texto(self) -> str:
        filas = "; ".join(", ".join(mvexpr_presentacion.text(Q.a_expr(c, self.t)) for c in fila)
                          for fila in self.exponencial)
        t = f"e^(At) = [{filas}]"
        if self.solucion is not None:
            t += "; x(t) = (" + ", ".join(self.solucion) + ")"
        t += f"; {self.autovalores}"
        if self.fases:
            t += f"; {self.fases}"
        return t


def _leverrier(A: list[list[Fraction]]):
    """p(s) = det(sI − A) y B₀…B_{n−1} con (sI − A)⁻¹ = Σ Bₖ s^{n−1−k}/p(s)."""
    n = len(A)
    I = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
    B = [I]
    c = [Fraction(1)]
    M = I
    for k in range(1, n + 1):
        AM = [[sum(A[i][r] * M[r][j] for r in range(n)) for j in range(n)] for i in range(n)]
        ck = -sum(AM[i][i] for i in range(n)) / k
        c.append(ck)
        M = [[AM[i][j] + (ck if i == j else 0) for j in range(n)] for i in range(n)]
        if k < n:
            B.append(M)
    # p(s) = s^n + c₁s^{n−1} + … + cₙ  (coeficientes de grado bajo a alto)
    p = list(reversed(c))
    return p, B


def clasifica_fases(A: list[list[Fraction]]) -> str:
    """Plano de fases de x′ = A·x (2×2) por traza y determinante."""
    (a, b), (c, d) = A
    tr, det = a + d, a * d - b * c
    disc = tr * tr - 4 * det
    if det < 0:
        return "punto de silla (inestable): autovalores reales de signos opuestos"
    if det == 0:
        return ("todos los puntos son de equilibrio (A = 0)" if a == b == c == d == 0 else
                "recta de puntos de equilibrio (det A = 0): degenerado")
    estab = "estable" if tr < 0 else "inestable" if tr > 0 else ""
    if disc > 0:
        return f"nodo {estab} (autovalores reales distintos del mismo signo)"
    if disc == 0:
        if b == 0 and c == 0:
            return f"nodo estrella {estab} (A = λI: todas las direcciones son propias)"
        return f"nodo impropio (degenerado) {estab}: autovalor doble con un solo autovector"
    giro = "antihorario" if c > 0 else "horario"
    if tr == 0:
        return f"centro (estable, no asintóticamente): órbitas cerradas, giro {giro}"
    return f"foco (espiral) {estab}, giro {giro}"


def sistema(A, x0=None, f=None, t: str = "t", trace: Trace | None = None) -> SistemaEDO:
    """x′ = A·x + f(t) con A racional n×n; x0 (opcional) = x(0); f = lista de textos."""
    from academic_core.domain.circuits.mathlab import factores_bloques

    trace = trace if trace is not None else Trace()
    A = [[Fraction(mvexpr_valor_exacto.exact_value(mvexpr_parser.parse(str(v))) if isinstance(v, str) else v)
          for v in fila] for fila in A]
    n = len(A)
    if n < 1 or any(len(fila) != n for fila in A) or n > 5:
        raise _error("BAD_INPUT", "A tiene que ser cuadrada (hasta 5×5)")
    p, B = _leverrier(A)
    trace.regla("sistema.caracteristico", f"det(sI − A) = {_texto_poli(p, 's')}",
                why="Faddeev-LeVerrier: (sI − A)⁻¹ = Σ Bₖ·s^(n−1−k)/det(sI − A), exacto")
    try:
        desc = factores_bloques.descomponer(A, Trace())
        auto = desc.texto()
    except Exception as exc:  # noqa: BLE001
        auto = f"autovalores: {exc}"
    Phi = []
    for i in range(n):
        fila = []
        for j in range(n):
            num = [Fraction(0)] * n
            for k in range(n):
                num[n - 1 - k] = B[k][i][j]
            _, simples = laplace_inversa_parcial.simples([Q.num(c) for c in num], p)
            g: Q.Cuasi = []
            for s_ in simples:
                g = Q.suma(g, laplace_inversa_parcial.inversa_simple(s_))
            fila.append(g)
        Phi.append(fila)
    # comprobación exacta: Φ′ = A·Φ y Φ(0) = I
    for i in range(n):
        for j in range(n):
            lado = Q.deriva(Phi[i][j])
            otro: Q.Cuasi = []
            for r in range(n):
                if A[i][r]:
                    otro = Q.suma(otro, Q.escala(Phi[r][j], Q.num(A[i][r])))
            if Q.normaliza(Q.suma(lado, Q.escala(otro, expresiones_ast.Num(-1)))):
                raise _error("DISCREPANT", "Φ′ ≠ A·Φ")
            v0 = limpio(mvexpr_walk.substitute(Q.a_expr(Phi[i][j], t), t, expresiones_ast.Num(Fraction(0))))
            if not Q.es_cero(limpio(expresiones_ast.Sub(v0, expresiones_ast.Num(Fraction(int(i == j)))))):
                raise _error("DISCREPANT", "Φ(0) ≠ I")
    trace.verificacion("sistema.exponencial", "Φ′ = A·Φ y Φ(0) = I comprobados exactamente",
                       why="e^(At) es la única matriz fundamental con Φ(0) = I")
    trace.regla("sistema.eAt", "e^(At) = L⁻¹{(sI − A)⁻¹} por fracciones simples de cada entrada",
                why="L{e^(At)} = (sI − A)⁻¹")
    solucion = None
    if x0 is not None or f is not None:
        x0v = [mvexpr_parser.parse(str(v)) for v in (x0 or ["0"] * n)]
        fracs_por_comp = [[] for _ in range(n)]
        for i in range(n):
            for j in range(n):
                num = [Fraction(0)] * n
                for k in range(n):
                    num[n - 1 - k] = B[k][i][j]
                if not Q.es_cero(x0v[j]):
                    fracs_por_comp[i].append(laplace_base.Fraccion(
                        expresiones_ast.Num(Fraction(0)), [limpio(expresiones_ast.Mul(Q.num(c), x0v[j])) for c in num], p))
                if f is not None and str(f[j]).strip() not in ("0", ""):
                    Fj = laplace_directa.transformada(str(f[j]), t, Trace())
                    for fr in Fj.fracciones:
                        if not isinstance(fr.den[0], Fraction):
                            raise _no("término forzante con exponentes no racionales")
                        fracs_por_comp[i].append(laplace_base.Fraccion(
                            fr.retardo, laplace_base._p_mul(fr.num, [Q.num(c) for c in num]),
                            factores_bloques._p_mul(list(fr.den), p)))
        solucion = []
        for i in range(n):
            if not fracs_por_comp[i]:
                solucion.append("0")
                continue
            inv = inversa_fracciones(fracs_por_comp[i], t, Trace())
            solucion.append(inv.texto().replace("f(t) = ", "").replace(" (t ≥ 0)", ""))
        trace.regla("sistema.solucion", "x(t) = L⁻¹{(sI − A)⁻¹·(x(0) + F(s))} = (" +
                    ", ".join(solucion) + ")", why="transformando x′ = Ax + f")
    fases = clasifica_fases(A) if n == 2 else ""
    if fases:
        trace.regla("sistema.fases", fases,
                    why="traza, determinante y discriminante de A clasifican el origen")
    return SistemaEDO(n, Phi, solucion, auto, fases, t)
