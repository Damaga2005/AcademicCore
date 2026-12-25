# SPDX-License-Identifier: MIT
"""Calculadora ``programacion_lineal``: región, vértices y máximo y mínimo de una función con dos incógnitas.

``{"objetivo": "3*x+2*y", "restricciones": "x+y<=4; x>=0; y>=0", "pide": "maximo", "enteros": false}``; sin objetivo, solo la región. ``nombres`` dice qué es cada letra.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import programacion_lineal as PL
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import _finalizar
from academic_core.domain.circuits.mathlab.trace import Trace

_PIDE = {"maximo": True, "máximo": True, "minimo": False, "mínimo": False}


def _punto(p: PL.Punto) -> str:
    return f"({p[0]}, {p[1]})"


def _letra(i: int) -> str:
    return "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[i % 26] + ("′" * (i // 26))


def _donde(r: PL.Region, o: PL.Optimo) -> str:
    x, y = r.nombres
    if o.rayo:
        return f"en toda la semirrecta que sale de {_punto(o.donde[0])} con dirección {_punto(o.rayo)}"
    if len(o.donde) == 1:
        return f"en {x} = {o.donde[0][0]}, {y} = {o.donde[0][1]}"
    return f"en todo el segmento de {_punto(o.donde[0])} a {_punto(o.donde[-1])}"


def _grafica(r: PL.Region) -> C.Graph:
    contorno = PL.dibujo(r)
    xs, ys = tuple(p[0] for p in contorno), tuple(p[1] for p in contorno)
    puntos = tuple((float(p[0]), float(p[1])) for p in r.vertices)
    return C.Graph((C.Serie("Región" if not r.rayos else "Región (sigue)", xs, ys),
                    C.Serie("Vértices", tuple(p[0] for p in puntos), tuple(p[1] for p in puntos), tuple(range(1, len(puntos))))), *r.nombres,
                   "la región que cumple todas las restricciones, con sus vértices" + (" (sigue más allá del dibujo)" if r.rayos else ""),
                   zonas=(C.Serie("Región", xs, ys),) if len(set(contorno)) > 2 else ())


def _programacion(peticion: C.Peticion) -> C.Resultado:
    e = peticion.entrada
    if not isinstance(e, dict) or not str(e.get("restricciones") or "").strip():
        raise C.error("BAD_INPUT", "se esperan las restricciones, separadas por «;», y la función objetivo")
    objetivo = str(e.get("objetivo") or "").strip()
    pide = str(e.get("pide") or "").strip().lower()
    if pide and pide not in _PIDE:
        raise C.error("BAD_INPUT", "lo que se pide es «maximo» o «minimo»")
    nombres, planos = PL.leer(str(e["restricciones"]), objetivo)
    r = PL.region(nombres, planos)
    x, y = nombres
    trace = Trace()
    trace.metodo("pl.vertices", "Cada restricción deja medio plano; los vértices son los cortes de dos bordes que cumplen todas las demás",
                 why="una función de primer grado no puede tener un máximo ni un mínimo dentro de la región sin tenerlo también en un vértice")
    if r.vacia:
        trace.regla("pl.vacia", "Ningún corte de dos bordes cumple todas las restricciones" if not r.vertices else "Solo quedarían puntos del borde, y el borde no entra")
        return _finalizar(peticion, trace, {"Región": "vacía: ningún punto cumple todas las restricciones"}, sello=V.Seal(V.VERIFIED, "cortes de todos los pares de bordes, con fracciones exactas", ""))
    for i, p in enumerate(r.vertices):
        pasan = list(dict.fromkeys(s.texto for s in r.planos if (s.a or s.b) and s.holgura(p) == 0))
        trace.regla("pl.vertice", f"{_letra(i)}{_punto(p)}: se cortan los bordes de {' y '.join(pasan)}")
    filas: dict[str, str] = {}
    letras = ", ".join(f"{_letra(i)}{_punto(p)}" for i, p in enumerate(r.vertices))
    region = {"Vértices": letras, "Región": "acotada" if not r.rayos else "no acotada: se extiende sin fin"}
    avisos: list[str] = []
    sello = V.Seal(V.VERIFIED, "cortes de todos los pares de bordes, con fracciones exactas", "")
    if objetivo:
        f = PL.lineal(mx.parse(objetivo), nombres, "la función objetivo")
        if not (f[0] or f[1]):
            raise C.error("BAD_INPUT", "la función objetivo vale siempre lo mismo")
        valores = ", ".join(f"f({_letra(i)}) = {f[0] * p[0] + f[1] * p[1] + f[2]}" for i, p in enumerate(r.vertices))
        trace.regla("pl.valores", f"Se evalúa f({x}, {y}) = {mx.pretty(mx.parse(objetivo))} en cada vértice: {valores}")
        probado = True
        for mayor in sorted({True, False}, key=lambda m: m is not _PIDE.get(pide, True)):
            nombre = "Máximo" if mayor else "Mínimo"
            o = PL.optimo(r, f, mayor)
            if o.valor is None:
                filas[nombre] = "no hay: la función " + ("crece" if mayor else "decrece") + " sin límite"
                trace.regla("pl.sin_limite", f"{nombre}: la región sigue sin fin por una dirección en la que la función {'crece' if mayor else 'decrece'}")
                continue
            filas[nombre] = f"{o.valor}, {_donde(r, o)}"
            if not o.alcanzado:
                filas[nombre] = f"no se alcanza: la función se acerca a {o.valor} tanto como se quiera, pero ese borde no entra"
            if not PL.prueba(r, f, o, mayor):
                probado = False
                continue
            suma = " + ".join((f"({s.texto})" if k == 1 else f"{k}·({s.texto})") for k, s in o.pesos if k) or "0"
            trace.verificacion("pl.certificado", f"{nombre}: sumando {suma} sale {'f ≤' if mayor else 'f ≥'} {o.valor} en toda la región")
        if e.get("enteros"):
            _con_enteros(r, f, pide, filas, trace)
        if isinstance(e.get("nombres"), dict) and pide:
            filas = _con_nombres(e["nombres"], r, f, _PIDE[pide], bool(e.get("enteros"))) | filas
        filas["Valores"] = valores
        sello = (V.Seal(V.VERIFIED, "la función se escribe como suma de los bordes del vértice, y eso la acota en toda la región", "")
                 if probado else V.Seal(V.NUMERIC_ONLY, "comparación de los vértices", "falta la cota que lo demuestra"))
    elif e.get("enteros"):
        avisos.append("lo de los números enteros solo cambia el máximo y el mínimo, y falta la función")
    if any(s.estricta for s in r.planos):
        avisos.append("alguna restricción no incluye su borde: los vértices que estén en él no son de la región")
    return _finalizar(peticion, trace, filas | region, sello=sello, grafica=_grafica(r), avisos=tuple(avisos))


def _con_nombres(nombres: dict, r: PL.Region, f: tuple[Fraction, Fraction, Fraction], mayor: bool, enteros: bool) -> dict[str, str]:
    """Cuánto de cada cosa, con su nombre; si con enteros hay varias formas de llegar, todas (hasta ocho)."""
    o = (PL.enteros if enteros else PL.optimo)(r, f, mayor)
    if enteros and o.valor is not None and 1 < len(o.donde) <= 8:
        x, y = (str(nombres.get(v) or v) for v in r.nombres)
        return {"Hay varias formas": "; ".join(f"{x} {a} y {y} {b}" for a, b in o.donde)}
    if o.valor is None or len(o.donde) != 1 or o.rayo or not o.alcanzado:
        return {}
    return {str(nombres.get(v) or v): str(n) for v, n in zip(r.nombres, o.donde[0], strict=True)}


def _con_enteros(r: PL.Region, f: tuple[Fraction, Fraction, Fraction], pide: str, filas: dict[str, str], trace: Trace) -> None:
    """Cambia cada extremo por el que se alcanza con números enteros."""
    for mayor in (True, False):
        nombre = "Máximo" if mayor else "Mínimo"
        if pide and _PIDE[pide] is not mayor:
            filas.pop(nombre, None)
            continue
        if r.rayos and PL.optimo(r, f, mayor).valor is None:       # crece sin límite: con enteros también
            continue
        n = PL.enteros(r, f, mayor)
        if n.valor is None:
            filas[nombre] = "no hay: ningún punto con números enteros cumple todas las restricciones"
            continue
        x, y = r.nombres
        filas[nombre] = f"{n.valor}, " + (f"en {x} = {n.donde[0][0]}, {y} = {n.donde[0][1]}" if len(n.donde) == 1 else "en " + ", ".join(_punto(p) for p in n.donde[:8]) + ("…" if len(n.donde) > 8 else ""))
        trace.regla("pl.enteros", f"{nombre} con números enteros: se recorren todos los valores enteros de {x}, y en cada uno los extremos de {y}")


C.registrar("programacion_lineal", _programacion)
