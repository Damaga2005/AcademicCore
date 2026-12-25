# SPDX-License-Identifier: MIT
"""«El plano que contiene a r y es paralelo a s», «la recta que pasa por P y corta perpendicularmente a r»: construir con condiciones.

Un plano sale de un punto y de su vector normal: o lo dan (perpendicular a una recta, paralelo a otro plano) o es el producto vectorial de
dos direcciones que tiene que llevar dentro. Una recta sale de un punto y de su dirección, igual pero al revés. Al final se mira cada
condición sobre lo que ha salido.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import geometria_analitica as G
from academic_core.domain.circuits.mathlab import rectas_del_espacio as R
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

def _objeto(texto: object):
    """("recta", punto, dirección) o ("plano", ecuación)."""
    if isinstance(texto, (list, tuple)):
        return "vector", G.punto(texto, "el vector")
    try:
        return ("recta", *R.lee(str(texto)))
    except (AcademicCoreError, ValueError, IndexError):
        return "plano", G.ecuacion(str(texto), 3)


def _corto(v: G.Punto) -> G.Punto:
    """La misma dirección con enteros pequeños y el primero positivo."""
    u = G.entera(v)
    return tuple(-c for c in u) if next((c for c in u if c), 1) < 0 else u


def _paralelos(u: G.Punto, v: G.Punto) -> bool:
    return not any(G.vectorial(u, v))


def _normal(dentro: list[tuple[G.Punto, str]], trace: Trace, que: str) -> G.Punto | None:
    """Un vector perpendicular a todas esas direcciones, si queda fijado; None si faltan."""
    for i, (u, a) in enumerate(dentro):
        for v, b in dentro[i + 1:]:
            if not _paralelos(u, v):
                n = _corto(G.vectorial(u, v))
                trace.regla("construye.vectorial", f"{G.escrito(u)} × {G.escrito(v)} → {G.escrito(n)}", why=f"{que} es perpendicular a las dos: {a} y {b}")
                return n
    return None


def plano(puntos: list[G.Punto], contiene: list, perpendicular: list, paralelo: list, trace: Trace) -> dict[str, str]:
    trace.metodo("construye.plano", "Un plano se escribe con un punto y un vector perpendicular", why="los coeficientes de x, y, z son ese vector")
    puntos = list(puntos)
    dentro: list[tuple[G.Punto, str]] = []
    normales: list[tuple[G.Punto, str]] = []
    rectas = []
    for t in contiene:
        o = _objeto(t)
        if o[0] != "recta":
            raise G._mal(f"«{t}» no es una recta que un plano pueda contener")
        rectas.append(o)
        puntos.append(o[1])
        dentro.append((o[2], "la dirección de la recta que contiene"))
    for t in perpendicular:
        o = _objeto(t)
        if o[0] == "plano":
            dentro.append((o[1].n, "la normal del plano al que es perpendicular"))
        else:
            normales.append((o[-1], "la dirección de la recta a la que es perpendicular"))
    for t in paralelo:
        o = _objeto(t)
        if o[0] == "plano":
            normales.append((o[1].n, "la normal del plano paralelo"))
        else:
            dentro.append((o[-1], "la dirección de la recta a la que es paralelo"))
    if not puntos:
        raise G._mal("falta un punto por el que pase el plano")
    p = puntos[0]
    dentro += [(G.menos(q, p), "el vector que une dos puntos suyos") for q in puntos[1:] if q != p]
    if normales:
        n, por = normales[0]
        n = _corto(n)
        trace.regla("construye.normal", f"Vector normal: {G.escrito(n)}", why=por)
    else:
        n = _normal(dentro, trace, "la normal del plano")
        if n is None:
            raise G._mal("con esos datos hay infinitos planos: falta alguna condición")
    e = G.lineal(n, -G.escalar(n, p))
    trace.regla("construye.punto", f"Pasa por {G.escrito(p)}: {e.texto()}")
    falla = next((f"no pasa por {G.escrito(q)}" for q in puntos if e.en(q)), "") or next((f"no puede llevar dentro {G.escrito(u)}, {por}" for u, por in dentro if G.escalar(u, n)), "") or next((f"no puede ser perpendicular a {G.escrito(m)}, {por}" for m, por in normales if not _paralelos(m, n)), "")
    if falla:
        return {"Ningún plano cumple todo": f"el que saldría, {e.texto()}, {falla}"}
    trace.verificacion("construye.comprobado", "cada punto cumple la ecuación, y la normal es perpendicular a todas las direcciones que lleva dentro")
    return {"Plano": e.texto(), "Vector normal": G.escrito(e.n)}


def recta(puntos: list[G.Punto], perpendicular: list, paralelo: list, corta: list, contenida: list, trace: Trace) -> dict[str, str]:
    trace.metodo("construye.recta", "Una recta se escribe con un punto y su dirección", why="desde el punto se avanza en esa dirección tanto como se quiera")
    fuera: list[tuple[G.Punto, str]] = []                        # direcciones a las que tiene que ser perpendicular
    fijas: list[tuple[G.Punto, str]] = []
    if not puntos:
        raise G._mal("falta un punto por el que pase la recta")
    p = puntos[0]
    for t in perpendicular:
        o = _objeto(t)
        (fijas if o[0] == "plano" else fuera).append((o[1].n if o[0] == "plano" else o[-1], "la normal del plano al que es perpendicular" if o[0] == "plano" else "la dirección de la recta a la que es perpendicular"))
    for t in [*paralelo, *contenida]:
        o = _objeto(t)
        (fuera if o[0] == "plano" else fijas).append((o[1].n if o[0] == "plano" else o[-1], "la normal del plano al que es paralela" if o[0] == "plano" else "la dirección de la recta paralela"))
    planos = []
    for t in contenida:
        o = _objeto(t)
        if o[0] != "plano":
            raise G._mal(f"«{t}» no es un plano")
        planos.append(o[1])
    cortes = []
    for t in corta:                                              # corta a la recta en perpendicular: va hasta la proyección del punto
        o = _objeto(t)
        if o[0] != "recta":
            raise G._mal(f"«{t}» no es una recta")
        _n, a, v = o
        k = G.escalar(G.menos(p, a), v) / G.escalar(v, v)
        pie = tuple(x + k * c for x, c in zip(a, v, strict=True))
        trace.regla("construye.pie", f"El punto de la recta más cercano a {G.escrito(p)} es {G.escrito(pie)}", why="el vector que los une tiene que ser perpendicular a la recta")
        cortes.append((pie, a, v))
        if pie == p:
            raise G._mal("el punto está en la recta: por él pasan infinitas perpendiculares")
        fijas.append((G.menos(pie, p), "el vector que va del punto a su proyección"))
    fijas += [(G.menos(q, p), "el vector que une los puntos") for q in puntos[1:] if q != p]
    if fijas:
        u, por = fijas[0]
        trace.regla("construye.direccion", f"Dirección: {G.escrito(_corto(u))}", why=por)
    else:
        u = _normal(fuera, trace, "la dirección de la recta")
        if u is None:
            raise G._mal("con esos datos hay infinitas rectas: falta alguna condición")
    u = _corto(u)
    falla = next((f"no puede ser perpendicular a {G.escrito(v)}, {por}" for v, por in fuera if G.escalar(u, v)), "") or next((f"no lleva la dirección {G.escrito(v)}, {por}" for v, por in fijas if not _paralelos(u, v)), "") or next(("el punto no está en el plano que la contiene" for e in planos if e.en(p)), "")
    if falla:
        return {"Ninguna recta cumple todo": f"con la dirección {G.escrito(u)}, {falla}"}
    trace.verificacion("construye.comprobado", "la dirección se ha mirado con cada condición")
    out = {"Paramétricas": G.parametricas(p, u), "Vector director": G.escrito(u)}
    if c := G.continua(p, u):
        out["Continua"] = c
    if cortes:
        out["Corte"] = G.escrito(cortes[0][0])
    return out


def construye(e: dict, trace: Trace) -> dict[str, str]:
    """``{"que": "plano", "pasa": [[1, 2, 3]], "contiene": [...], "perpendicular": [...], "paralelo": [...]}``."""
    def lista(clave: str) -> list:
        v = e.get(clave) or []
        return list(v) if isinstance(v, (list, tuple)) else [q.strip() for q in re.split(r"\s*;;\s*", str(v)) if q.strip()]

    puntos = [G.punto(p, "un punto") for p in lista("pasa")]
    if any(len(p) != 3 for p in puntos):
        raise G._mal("los puntos tienen que llevar tres coordenadas")
    if str(e.get("que")) == "plano":
        if e.get("corta"):
            raise G._mal("«corta perpendicularmente» es para rectas")
        return plano(puntos, lista("contiene"), lista("perpendicular"), lista("paralelo"), trace)
    if str(e.get("que")) == "recta":
        return recta(puntos, lista("perpendicular"), lista("paralelo"), lista("corta"), lista("contenida"), trace)
    raise G._mal("se construye una «recta» o un «plano»")


__all__ = ["construye", "plano", "recta"]
