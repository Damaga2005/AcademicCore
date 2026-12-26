# SPDX-License-Identifier: MIT
"""Puntos, rectas y planos con nombre, y construcciones una dentro de otra: ``recta(A, proyeccion(C, α))``, ``distancia(s, t)``.

Los objetos van en orden y cada uno puede usar los anteriores: ``["A = (1, 0, 2)", "π = x + y + 2z + 1 = 0", "α = plano_paralelo(A, π)"]``.
"""

from __future__ import annotations

import dataclasses
import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import geometria_analitica as G
from academic_core.domain.circuits.mathlab import rectas_del_espacio as R
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

NOMBRE = r"(?:[A-Z][0-9]?'?|[a-z][0-9]?'?|[α-ωΠ][0-9]?'?)"
_DICHO = {"punto": "un punto", "recta": "una recta", "plano": "un plano"}


def _texto(o: tuple) -> str:
    return G.escrito(o[1]) if o[0] == "punto" else G.parametricas(o[1], o[2]) if o[0] == "recta" else o[1].texto()


def _parte(texto: str) -> list[str]:
    """Los argumentos de una función, sin partir los que llevan paréntesis."""
    out, hondo = [""], 0
    for c in texto:
        hondo += (c == "(") - (c == ")")
        if c == "," and hondo == 0:
            out.append("")
        else:
            out[-1] += c
    return [a.strip() for a in out]


def _recta(p: G.Punto, v: G.Punto) -> tuple:
    if not any(v):
        raise G._mal("dos puntos iguales no dan una recta")
    return "recta", p, G.entera(v)


def _plano(n: G.Punto, p: G.Punto) -> tuple:
    if not any(n):
        raise G._mal("con esos datos no queda fijado un plano: los puntos están en línea")
    return "plano", G.lineal(G.entera(n), -G.escalar(G.entera(n), p))


def _proyeccion(p: G.Punto, o: tuple) -> G.Punto:
    if o[0] == "plano":
        k = o[1].en(p) / G.escalar(o[1].n, o[1].n)
        return tuple(x - k * c for x, c in zip(p, o[1].n, strict=True))
    k = G.escalar(G.menos(p, o[1]), o[2]) / G.escalar(o[2], o[2])
    return tuple(a + k * c for a, c in zip(o[1], o[2], strict=True))


def _corte(a: tuple, b: tuple) -> tuple:
    if a[0] == b[0] == "plano":
        return ("recta", *R._dos_planos(a[1], b[1], f"{a[1].texto()}, {b[1].texto()}"))
    if a[0] == "plano":
        a, b = b, a
    if b[0] == "plano":
        baja = G.escalar(b[1].n, a[2])
        if baja == 0:
            raise G._mal("la recta es paralela al plano o está dentro: no hay un solo punto de corte")
        k = -b[1].en(a[1]) / baja
        return "punto", tuple(x + k * c for x, c in zip(a[1], a[2], strict=True))
    n, pq = G.vectorial(a[2], b[2]), G.menos(b[1], a[1])
    if not any(n) or G.escalar(pq, n):
        raise G._mal("las dos rectas no se cortan en un punto")
    k = G.escalar(G.vectorial(pq, b[2]), n) / G.escalar(n, n)
    p = tuple(x + k * c for x, c in zip(a[1], a[2], strict=True))
    if any(G.vectorial(G.menos(p, b[1]), b[2])):
        raise G.discrepa("el punto de corte no está en las dos rectas")
    return "punto", p


#: nombre → (lo que se le puede dar, lo que hace)
_HACE = {
    "recta": ((("punto", "punto"),), lambda p, q: _recta(p[1], G.menos(q[1], p[1]))),
    "recta_paralela": ((("punto", "recta"),), lambda p, r: _recta(p[1], r[2])),
    "recta_perpendicular": ((("punto", "plano"),), lambda p, e: _recta(p[1], e[1].n)),
    "plano_paralelo": ((("punto", "plano"),), lambda p, e: _plano(e[1].n, p[1])),
    "plano_perpendicular": ((("punto", "recta"),), lambda p, r: _plano(r[2], p[1])),
    "plano": ((("punto", "punto", "punto"), ("recta", "punto")), lambda a, b, c=None: _plano(G.vectorial(G.menos(b[1], a[1]), G.menos(c[1], a[1])) if c else G.vectorial(a[2], G.menos(b[1], a[1])), a[1])),
    "proyeccion": ((("punto", "recta"), ("punto", "plano")), lambda p, o: ("punto", _proyeccion(p[1], o))),
    "simetrico": ((("punto", "punto"), ("punto", "recta"), ("punto", "plano")), lambda p, o: ("punto", tuple(2 * m - x for x, m in zip(p[1], o[1] if o[0] == "punto" else _proyeccion(p[1], o), strict=True)))),
    "medio": ((("punto", "punto"),), lambda p, q: ("punto", tuple((a + b) / 2 for a, b in zip(p[1], q[1], strict=True)))),
    "corte": ((("recta", "recta"), ("recta", "plano"), ("plano", "recta"), ("plano", "plano")), _corte),
}
#: cómo se cuenta cada construcción: el texto y por qué sale así
_CUENTA = {
    "recta": ("La recta por {0} y {1}", "su dirección es el vector que une los dos puntos"),
    "recta_paralela": ("La recta paralela a {1} por {0}", "las paralelas tienen la misma dirección"),
    "recta_perpendicular": ("La recta perpendicular a {1} por {0}", "su dirección es el vector normal del plano"),
    "plano_paralelo": ("El plano paralelo a {1} por {0}", "los planos paralelos tienen el mismo vector normal"),
    "plano_perpendicular": ("El plano perpendicular a {1} por {0}", "su vector normal es la dirección de la recta"),
    "plano": ("El plano que contiene a {0} y {1}", "su vector normal es el producto vectorial de dos direcciones suyas"),
    "proyeccion": ("La proyección de {0} sobre {1}: el punto más cercano", "se llega en perpendicular"),
    "simetrico": ("El simétrico de {0} respecto de {1}", "se sigue la misma distancia al otro lado"),
    "medio": ("El punto medio de {0} y {1}", "es la media de las coordenadas"),
    "corte": ("El corte de {0} y {1}", "cumple las dos ecuaciones a la vez"),
}


def _en(p: G.Punto, o: tuple) -> bool:
    return p == o[1] if o[0] == "punto" else not any(G.vectorial(G.menos(p, o[1]), o[2])) if o[0] == "recta" else o[1].en(p) == 0


def _derecho(v: G.Punto, o: tuple) -> bool:
    """Si v es perpendicular a la recta o al plano."""
    return G.escalar(v, o[2]) == 0 if o[0] == "recta" else not any(G.vectorial(v, o[1].n))


def _cumple(que: str, partes: list[tuple], o: tuple) -> bool:
    """Lo construido, puesto en las condiciones que lo definen."""
    p, *resto = partes
    if que in ("recta", "plano"):
        dentro = [q for parte in partes for q in ([parte[1]] if parte[0] == "punto" else [parte[1], tuple(a + b for a, b in zip(parte[1], parte[2], strict=True))])]
        return all(_en(q, o) for q in dentro)
    if que in ("recta_paralela", "recta_perpendicular"):
        otro = resto[0][2] if que == "recta_paralela" else resto[0][1].n
        return _en(p[1], o) and not any(G.vectorial(o[2], otro))
    if que in ("plano_paralelo", "plano_perpendicular"):
        otro = resto[0][1].n if que == "plano_paralelo" else resto[0][2]
        return _en(p[1], o) and not any(G.vectorial(o[1].n, otro))
    if que == "proyeccion":
        return _en(o[1], resto[0]) and _derecho(G.menos(p[1], o[1]), resto[0])
    if que == "simetrico":
        medio = tuple((a + b) / 2 for a, b in zip(p[1], o[1], strict=True))
        return _en(medio, resto[0]) and (resto[0][0] == "punto" or _derecho(G.menos(p[1], o[1]), resto[0]))
    if que == "medio":
        return G.menos(o[1], p[1]) == G.menos(resto[0][1], o[1])
    if o[0] == "recta":                                     # corte de dos planos: dos puntos de la recta, en los dos
        return all(_en(q, plano) for q in (o[1], tuple(a + b for a, b in zip(o[1], o[2], strict=True))) for plano in partes)
    return all(_en(o[1], parte) for parte in partes)


def _dicho(t: str, objetos: dict[str, tuple]) -> str:
    """Cómo se nombra una pieza en los pasos: por su letra, o diciendo qué es."""
    m = re.fullmatch(r"([a-z_]+)\((.*)\)", t)
    if not m or m[1] not in _CUENTA:
        return t
    frase = _CUENTA[m[1]][0].format(*[_dicho(a, objetos) for a in _parte(m[2])]).split(":")[0]
    return frase[0].lower() + frase[1:]


_MIDE = ("distancia", "angulo", "posicion", "area", "volumen")


def _haz(texto: str, objetos: dict[str, tuple], trace: Trace) -> tuple:
    t = texto.strip()
    if t in objetos:
        return objetos[t]
    if m := re.fullmatch(r"([a-z_]+)\((.*)\)", t):
        if m[1] not in _HACE:
            raise G._mal(f"no sé construir «{m[1]}»: valen " + ", ".join(_HACE))
        partes = [_haz(a, objetos, trace) for a in _parte(m[2])]
        formas, hace = _HACE[m[1]]
        tipos = tuple(p[0] for p in partes)
        if tipos not in formas:
            raise G._mal(f"«{m[1]}» necesita " + " o ".join(" y ".join(_DICHO[x] for x in f) for f in formas) + ", y se le da " + " y ".join(_DICHO[x] for x in tipos))
        o = hace(*partes)
        if not _cumple(m[1], partes, o):
            raise G.discrepa("lo construido no cumple lo que se pedía")
        frase, porque = _CUENTA[m[1]]
        piezas = [_dicho(a, objetos) for a in _parte(m[2])]
        texto = f"El plano que pasa por {', '.join(piezas[:2])} y {piezas[2]}" if len(piezas) == 3 else frase.format(*piezas)
        trace.regla("cadena.paso", texto.replace(" de el ", " del ").replace(" a el ", " al "), after=_texto(o), why=porque)
        return o
    if re.fullmatch(R._TERNA, t) and not re.search(r"[a-zλμ]", t):
        return "punto", G.punto(list(re.fullmatch(R._TERNA, t).groups()), "el punto")
    try:
        return ("recta", *R.lee(t))
    except (AcademicCoreError, ValueError, IndexError):
        return "plano", G.ecuacion(t, 3)


def _mide(que: str, os: list[tuple], trace: Trace) -> dict[str, str]:
    tipos = [o[0] for o in os]
    if que in ("area", "volumen"):
        if tipos != ["punto"] * (3 if que == "area" else 4):
            raise G._mal("el área pide tres puntos y el volumen, cuatro")
        a, *otros = (o[1] for o in os)
        vs = [G.menos(q, a) for q in otros]
        w = G.vectorial(vs[0], vs[1])
        if que == "area":
            return {"Área": G.con_decimal(G.raiz(G.escalar(w, w) / 4))}
        return {"Volumen": str(abs(G.escalar(vs[2], w)) / 6)}
    if len(os) != 2:
        raise G._mal(f"«{que}» pide dos objetos")
    a, b = sorted(os, key=lambda o: ("punto", "recta", "plano").index(o[0]))
    if a[0] == b[0] == "punto":
        out = {"Distancia": G.con_decimal(G.raiz(G.escalar(*(G.menos(a[1], b[1]),) * 2)))}
    elif a[0] == "punto":
        out = R.punto_y_recta(a[1], b[1], b[2], trace) if b[0] == "recta" else G.punto_y_objeto(a[1], b[1], trace)
    elif a[0] == "recta":
        out = G.dos_rectas(a[1], a[2], b[1], b[2], trace) if b[0] == "recta" else G.recta_y_plano(a[1], a[2], b[1], trace)
    else:
        out = G.dos_objetos(a[1], b[1], trace)
    clave = {"distancia": "Distancia", "angulo": "Ángulo", "posicion": "Posición"}[que]
    pedido = {k: v for k, v in out.items() if k == clave or que == "angulo" and "ngulo" in k}
    if not pedido and que == "distancia" and a[0] != "punto":
        return {"Distancia": "0", "Posición": out.get("Posición", "se cortan")}
    if not pedido:
        raise G._mal(f"entre {_DICHO[a[0]]} y {_DICHO[b[0]]} no sale {que}: {out.get('Posición', '')}")
    return pedido | {k: v for k, v in out.items() if k == "Posición"}


def encadena(objetos: list[str], pide: str, trace: Trace) -> dict[str, str]:
    trace.metodo("cadena.pasos", "Se construye cada cosa con las anteriores", why="cada recta es un punto y una dirección, y cada plano, un punto y un vector perpendicular")
    hechos: dict[str, tuple] = {}
    for linea in objetos:
        m = re.fullmatch(rf"\s*({NOMBRE})\s*(?:=|≡|:)\s*(.+?)\s*", str(linea))
        if not m or m[1] in hechos:
            raise G._mal(f"cada objeto se escribe una vez, con su nombre: A = (1, 0, 2); aquí falla «{linea}»")
        hechos[m[1]] = _haz(m[2], hechos, trace)
        if re.fullmatch(r"[a-z_]+\(.*\)", m[2]):            # lo acaba de contar su construcción
            trace.steps[-1] = dataclasses.replace(trace.steps[-1], label=f"{trace.steps[-1].label}. Es {m[1]}")
        else:
            trace.regla("cadena.objeto", f"{m[1]} es {_DICHO[hechos[m[1]][0]]}", after=f"{m[1]}: {_texto(hechos[m[1]])}")
    if m := re.fullmatch(rf"({'|'.join(_MIDE)})\((.*)\)", pide.strip()):
        return _mide(m[1], [_haz(a, hechos, trace) for a in _parte(m[2])], trace)
    o = _haz(pide, hechos, trace)
    if o[0] == "punto":
        return {"Punto": G.escrito(o[1])}
    if o[0] == "recta":
        return {"Paramétricas": G.parametricas(o[1], o[2]), "Vector director": G.escrito(o[2]), "Continua": G.continua(o[1], o[2])}
    return {"Plano": o[1].texto(), "Vector normal": G.escrito(o[1].n)}


def cubo(p: G.Punto, e: G.Lineal, trace: Trace) -> dict[str, str]:
    """El cubo con una cara en el plano y un vértice en un punto de fuera: la arista que baja de P es perpendicular al plano."""
    if len(p) != 3 or not e.en(p):
        raise G._mal("el punto está en el plano: con ese vértice el lado del cubo puede medir lo que se quiera")
    pie = _proyeccion(p, ("plano", e))
    arista = G.menos(p, pie)
    d2 = G.escalar(arista, arista)
    if e.en(pie) or any(G.vectorial(arista, e.n)) or d2 != e.en(p) ** 2 / G.escalar(e.n, e.n):
        raise G.discrepa("la arista no baja en perpendicular hasta el plano")
    trace.regla("cubo.arista", "Como P no está en el plano, es un vértice de la cara de enfrente", after=f"El otro extremo de su arista es la proyección de P: {G.escrito(pie)}", why="esa arista es perpendicular a la cara que está en el plano")
    lado = G.raiz(d2)
    volumen = lado.por(d2)
    trace.regla("cubo.lado", f"El lado es la distancia de P al plano: {lado.texto()}", after=f"Volumen = lado³ = {volumen.texto()}")
    return {"Lado": G.con_decimal(lado), "Volumen": G.con_decimal(volumen), "Otro vértice": G.escrito(pie)}


def triangulo_rectangulo(cateto: tuple[G.Punto, G.Punto], hipotenusa: tuple[G.Punto, G.Punto], largo2: Fraction, trace: Trace) -> dict[str, str]:
    """La tercera recta que cierra un triángulo rectángulo: un cateto en la primera y la hipotenusa, de longitud dada, en la segunda."""
    (p, u), (q, v) = cateto, hipotenusa
    _tipo, corte = _corte(("recta", p, u), ("recta", q, v))
    if G.escalar(u, v) == 0:
        raise G._mal("las dos rectas son perpendiculares: el ángulo recto ya está entre ellas y la hipotenusa no puede ir en una")
    trace.regla("triangulo.corte", "Las dos rectas se cortan en un vértice", after=G.escrito(corte))
    k = G.raiz(largo2 / G.escalar(v, v))
    if k.b or largo2 <= 0:
        raise G._mal("con esa longitud el otro vértice no tiene coordenadas racionales")
    paso = k.a
    salidas = []
    for s in (-1, 1):
        a = tuple(x + s * paso * c for x, c in zip(corte, v, strict=True))
        pie = _proyeccion(a, ("recta", p, u))
        w = G.menos(pie, a)
        if G.escalar(w, u) or not any(w) or G.escalar(G.menos(a, corte), G.menos(a, corte)) != largo2:
            raise G.discrepa("el triángulo no sale rectángulo")
        w = G.entera(w)
        signo = -1 if next(c for c in w if c) < 0 else 1    # (0, 1, 0) y no (0, −1, 0): es la misma recta
        salidas.append((a, tuple(signo * c for c in w)))
    trace.regla("triangulo.extremos", "Sobre la recta de la hipotenusa, los puntos a esa distancia del vértice", after=" y ".join(G.escrito(a) for a, _w in salidas), why="la hipotenusa va del vértice común al otro extremo")
    trace.regla("triangulo.perpendicular", "La recta que falta pasa por uno de ellos y corta en ángulo recto a la del cateto", why="el ángulo recto es el que queda enfrente de la hipotenusa")
    return {f"Solución {i}": G.parametricas(a, w) for i, (a, w) in enumerate(salidas, 1)}


__all__ = ["NOMBRE", "cubo", "encadena", "triangulo_rectangulo"]
