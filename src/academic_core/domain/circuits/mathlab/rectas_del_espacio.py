# SPDX-License-Identifier: MIT
"""Las rectas del espacio como se escriben en clase, y un punto con una de ellas.

Se leen «(x, y, z) = (1 + t, 1, 0)», «x = 1 + t, y = 1, z = 0», «(1, 0, 0) + t(0, 1, 0)», «(x − 1)/2 = y/3 = (z + 1)/(−1)»,
«x − 2y + 3z = 3, x − y = 0» (corte de dos planos) y «A(1, 2, −5), B(2, 4, −11)».
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import geometria_analitica as G
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

_TERNA = r"\(([^(),]*(?:\([^()]*\)[^(),]*)*),([^(),]*(?:\([^()]*\)[^(),]*)*),([^(),]*(?:\([^()]*\)[^(),]*)*)\)"


def _mal(texto: str):
    return G._mal(f"no se entiende la recta «{texto}»: vale (1 + t, 2, 3t), dos planos o dos puntos")


def _coordenadas(partes: list[str], texto: str) -> tuple[G.Punto, G.Punto]:
    """Cada coordenada, a + b·t, con la misma letra en las tres."""
    p, v, letras = [], [], set()
    for parte in partes:
        try:
            q = P.as_poly(mvexpr_parser.parse(parte.strip().replace("−", "-")))
        except (AcademicCoreError, ValueError, RecursionError):
            raise _mal(texto) from None
        if any(len(m) > 1 or m and m[0][1] != 1 for m in q):
            raise _mal(texto)
        letras |= {m[0][0] for m in q if m}
        p.append(Fraction(q.get((), 0)))
        v.append(sum((Fraction(k) for m, k in q.items() if m), Fraction(0)))
    if len(letras) != 1 or letras & set(G.XYZ):
        raise _mal(texto)
    return tuple(p), tuple(v)


def _dos_planos(a: G.Lineal, b: G.Lineal, texto: str) -> tuple[G.Punto, G.Punto]:
    v = G.vectorial(a.n, b.n)
    if not any(v):
        raise G._mal(f"los dos planos de «{texto}» son paralelos: no se cortan en una recta")
    k = next(i for i in range(3) if v[i])                    # con esa coordenada a 0, un sistema 2×2 por Cramer
    i, j = (k + 1) % 3, (k + 2) % 3
    d = a.n[i] * b.n[j] - a.n[j] * b.n[i]
    p = [Fraction(0)] * 3
    p[i], p[j] = (-a.c * b.n[j] + b.c * a.n[j]) / d, (-b.c * a.n[i] + a.c * b.n[i]) / d
    if a.en(tuple(p)) or b.en(tuple(p)):
        raise G.discrepa("el punto de la recta no está en los dos planos")
    return tuple(p), G.entera(v)


def lee(texto: str) -> tuple[G.Punto, G.Punto]:
    """(un punto, el vector director)."""
    t = re.sub(r"^\s*(?:[rst]\d?\s*(?:≡|:))\s*", "", str(texto).replace("−", "-").replace("·", "*")).strip()
    if m := re.fullmatch(rf"(?:\(\s*x\s*,\s*y\s*,\s*z\s*\)\s*=\s*)?{_TERNA}\s*([-+])\s*([a-zλμ])\s*\*?\s*{_TERNA}", t):
        p, v = G.punto([m[1], m[2], m[3]], "la recta"), G.punto([m[6], m[7], m[8]], "la recta")
        v = v if m[4] == "+" else tuple(-c for c in v)
    elif m := re.fullmatch(rf"(?:\(\s*x\s*,\s*y\s*,\s*z\s*\)\s*=\s*)?{_TERNA}", t):
        p, v = _coordenadas([m[1], m[2], m[3]], t)
    elif m := re.fullmatch(r"x\s*=([^=xyz]+?)[,;]?\s*(?:y\s+)?y\s*=([^=xyz]+?)[,;]?\s*(?:y\s+|e\s+)?z\s*=([^=xyz]+)", t):
        p, v = _coordenadas([m[1], m[2], m[3]], t)
    elif m := re.fullmatch(rf"[A-Z]?\s*{_TERNA}\s*(?:,|;|y|e|a)?\s*[A-Z]?\s*{_TERNA}", t):
        p, q = G.punto([m[1], m[2], m[3]], "la recta"), G.punto([m[4], m[5], m[6]], "la recta")
        v = G.menos(q, p)
    else:
        if t.count("=") == 2 and not re.search(r"[,;]|\sy\s", t):            # continua: dos igualdades seguidas
            a, b, c = t.split("=")
            planos = [f"{a} = {b}", f"{b} = {c}"]
        else:
            planos = [q for q in re.split(r"[,;]" if re.search(r"[,;]", t) else r"(?<=[\dz])\s+(?:y|e)\s+(?=[^=]*=)", t) if q.strip()]
        if len(planos) != 2 or any(q.count("=") != 1 for q in planos):
            raise _mal(t)
        p, v = _dos_planos(*(G.ecuacion(q, 3) for q in planos), t)
    if len(p) != 3 or not any(v):
        raise _mal(t)
    return p, v


def punto_y_recta(p: G.Punto, a: G.Punto, v: G.Punto, trace: Trace) -> dict[str, str]:
    """Distancia, proyección, simétrico y los dos planos que piden los ejercicios."""
    if len(p) != 3:
        raise G._mal("el punto necesita tres coordenadas")
    ap = G.menos(p, a)
    t = G.escalar(ap, v) / G.escalar(v, v)
    pie = tuple(x + t * k for x, k in zip(a, v, strict=True))
    trace.regla("geometria.perpendicular", f"El vector del punto a la recta tiene que ser perpendicular a {G.escrito(v)}: t = {t}", why="la distancia más corta va en perpendicular")
    hueco, w = G.menos(p, pie), G.vectorial(ap, v)
    d2 = G.escalar(hueco, hueco)
    if G.escalar(hueco, v) or d2 != G.escalar(w, w) / G.escalar(v, v):
        raise G.discrepa("la proyección no está a esa distancia")
    trace.verificacion("geometria.dos_caminos", "la distancia hasta la proyección es la misma que |AP×v|/|v|")
    out = {"Distancia": G.con_decimal(G.raiz(d2)), "Proyección": G.escrito(pie)}
    if d2:
        n = G.entera(w)
        out |= {"Simétrico": G.escrito(tuple(2 * q - x for q, x in zip(pie, p, strict=True))), "Plano que contiene al punto y a la recta": G.lineal(n, -G.escalar(n, p)).texto()}
    else:
        out["Posición"] = "el punto está en la recta"
    u = G.entera(v)
    return out | {"Plano perpendicular a la recta por el punto": G.lineal(u, -G.escalar(u, p)).texto(), "Recta paralela por el punto": G.parametricas(p, u)}


__all__ = ["lee", "punto_y_recta"]
