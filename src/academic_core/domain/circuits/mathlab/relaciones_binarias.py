# SPDX-License-Identifier: MIT
"""Una relación dada por sus parejas: si es reflexiva, simétrica, antisimétrica y transitiva, y si es de equivalencia (con sus clases) o de orden."""

from __future__ import annotations

from academic_core.domain.circuits.mathlab.discreta_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


def _pareja(a, b) -> str:
    return f"({a}, {b})"


def estudia(parejas: list, conjunto: list | None, trace: Trace) -> dict[str, str]:
    R = {tuple(str(x) for x in p) for p in parejas}
    if not parejas or any(len(p) != 2 for p in R):
        raise _error("BAD_INPUT", "una relación es una lista de parejas")
    A = list(dict.fromkeys(str(x) for x in conjunto)) if conjunto else sorted({x for p in R for x in p}, key=lambda x: (not x.lstrip("-").isdigit(), int(x) if x.lstrip("-").isdigit() else 0, x))
    sobran = sorted({x for p in R for x in p} - set(A))
    if sobran:
        raise _error("BAD_INPUT", f"«{sobran[0]}» sale en una pareja y no está en el conjunto")
    if len(A) > 60:
        raise _error("EXPRESSION_LIMIT", "más de 60 elementos")
    trace.metodo("relacion.propiedades", "Se mira cada propiedad pareja a pareja", why="basta un caso que falle para que no se cumpla")
    if not conjunto:
        trace.convencion("relacion.conjunto", "Como no se da el conjunto, se toma el de los elementos que salen en las parejas: {" + ", ".join(A) + "}")
    ordenadas = sorted(R, key=lambda p: (A.index(p[0]), A.index(p[1])))
    reflexiva = next((f"falta {_pareja(a, a)}" for a in A if (a, a) not in R), "")
    simetrica = next((f"está {_pareja(a, b)} y falta {_pareja(b, a)}" for a, b in ordenadas if (b, a) not in R), "")
    antisimetrica = next((f"están {_pareja(a, b)} y {_pareja(b, a)}" for a, b in ordenadas if a != b and (b, a) in R), "")
    transitiva = next((f"están {_pareja(a, b)} y {_pareja(b, c)} y falta {_pareja(a, c)}" for a, b in ordenadas for b2, c in ordenadas if b2 == b and (a, c) not in R), "")
    # por otro camino: con la tabla de ceros y unos M. Reflexiva, unos en la diagonal; simétrica, M = Mᵗ; transitiva, M² no pone unos nuevos
    n = len(A)
    M = [[int((a, b) in R) for b in A] for a in A]
    otra = (all(M[i][i] for i in range(n)), all(M[i][j] == M[j][i] for i in range(n) for j in range(n)),
            all(not (M[i][j] and M[j][i]) for i in range(n) for j in range(i)), all(M[i][j] or not sum(M[i][k] * M[k][j] for k in range(n)) for i in range(n) for j in range(n)))
    if otra != tuple(not x for x in (reflexiva, simetrica, antisimetrica, transitiva)):
        raise _error("DISCREPANT", "pareja a pareja y con la tabla no sale lo mismo")
    trace.verificacion("relacion.tabla", "con la tabla de ceros y unos salen las mismas propiedades")
    out: dict[str, str] = {}
    if not (reflexiva or simetrica or transitiva):
        clases: list[list[str]] = []
        for a in A:
            suya = next((c for c in clases if (c[0], a) in R), None)
            clases.append([a]) if suya is None else suya.append(a)
        out = {"Es": "una relación de equivalencia" + (" y también de orden (cada elemento solo se relaciona consigo mismo)" if not antisimetrica else ""),
               "Clases": ", ".join("{" + ", ".join(c) + "}" for c in clases)}
    elif not (reflexiva or antisimetrica or transitiva):
        total = all((a, b) in R or (b, a) in R for a in A for b in A)
        out = {"Es": f"una relación de orden {'total' if total else 'parcial'}"}
    else:
        out = {"Es": "ni de equivalencia ni de orden"}
    for nombre, falla in (("Reflexiva", reflexiva), ("Simétrica", simetrica), ("Antisimétrica", antisimetrica), ("Transitiva", transitiva)):
        out[nombre] = f"no: {falla}" if falla else "sí"
        trace.regla("relacion." + nombre.lower(), f"{nombre}: {out[nombre]}")
    return out


__all__ = ["estudia"]
