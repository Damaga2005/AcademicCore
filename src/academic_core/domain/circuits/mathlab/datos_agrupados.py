# SPDX-License-Identifier: MIT
"""Datos agrupados en intervalos, y qué les pasa a la media y a la desviación al cambiar de escala o al tipificar.

En una tabla con intervalos no se saben los datos, solo cuántos hay en cada uno. Todo lo que se saca es aproximado: la
media y la varianza, poniendo cada dato en el centro de su intervalo (la marca de clase); la mediana y los percentiles,
repartiendo por igual los datos dentro del intervalo; la moda, con la fórmula de las diferencias a los intervalos vecinos.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab.dos_variables import _es, _igual, _n, _raiz, _suelto
from academic_core.domain.circuits.mathlab.probabilidad_base import _error, fraccion
from academic_core.domain.circuits.mathlab.trace import Trace

CERO = Fraction(0)


def _clases(e: dict) -> tuple[list[tuple[Fraction, Fraction]], list[Fraction]]:
    clases = [(fraccion(a, "un extremo"), fraccion(b, "un extremo")) for a, b in e["clases"]]
    f = [fraccion(v, "una frecuencia") for v in e["frecuencias"]]
    if len(clases) != len(f):
        raise _error("BAD_INPUT", f"hay {len(clases)} intervalos y {len(f)} frecuencias: hace falta una por intervalo")
    if any(v < 0 for v in f) or not sum(f):
        raise _error("BAD_INPUT", "las frecuencias no pueden ser negativas ni todas 0")
    if any(a >= b for a, b in clases) or any(u[1] > v[0] for u, v in zip(clases, clases[1:], strict=False)):
        raise _error("BAD_INPUT", "los intervalos tienen que ir de menor a mayor y sin pisarse")
    return clases, f


def _percentil(clases, f, p: Fraction) -> tuple[Fraction, str]:
    """El valor que deja debajo la parte ``p`` de los datos, y la cuenta."""
    N = sum(f)
    busca, antes = p * N, CERO
    for (a, b), v in zip(clases, f, strict=True):
        if v and antes + v >= busca:
            valor = a + (busca - antes) / v * (b - a)
            return valor, f"en [{_suelto(a)}, {_suelto(b)}): {_suelto(a)} + ({_suelto(busca)} − {_suelto(antes)})/{_suelto(v)}·{_suelto(b - a)}"
        antes += v
    raise _error("DISCREPANT", "las frecuencias no llegan al total")


def agrupados(e: dict, trace: Trace) -> dict:
    """``{"clases": [[0, 10], …], "frecuencias": […]}``, con ``pide`` para lo que va delante."""
    clases, f = _clases(e)
    N = sum(f)
    marcas = [(a + b) / 2 for a, b in clases]
    trace.convencion("agrupados.aproximado", "con intervalos no se conocen los datos uno a uno: todo lo que sale es aproximado")
    trace.regla("agrupados.marcas", "marcas de clase (el centro de cada intervalo): " + ", ".join(_suelto(x) for x in marcas))
    s1 = sum((v * x for v, x in zip(f, marcas, strict=True)), CERO)
    s2 = sum((v * x * x for v, x in zip(f, marcas, strict=True)), CERO)
    media = s1 / N
    trace.regla("agrupados.media", f"media = Σf·x/n = {_igual(f'{_suelto(s1)}/{_suelto(N)}', media)}")
    var = s2 / N - media * media
    trace.regla("agrupados.varianza", f"varianza = Σf·x²/n − media² = {_igual(f'{_suelto(s2)}/{_suelto(N)} − {_suelto(media)}²', var)}; desviación típica = √({_suelto(var)}) = {_suelto(_raiz(var))}")
    if sum((v * (x - media) ** 2 for v, x in zip(f, marcas, strict=True)), CERO) != N * var:
        raise _error("DISCREPANT", "las dos fórmulas de la varianza no coinciden")
    trace.verificacion("agrupados.varianza_directa", "sumando los cuadrados de las distancias a la media sale lo mismo")
    # la moda está en el intervalo con más datos por unidad de anchura
    alto = [v / (b - a) for v, (a, b) in zip(f, clases, strict=True)]
    iguales = len({b - a for a, b in clases}) == 1
    if not iguales:
        trace.regla("agrupados.alturas", "los intervalos no son igual de anchos: se comparan frecuencia/anchura = " + ", ".join(_suelto(h) for h in alto))
    modas = [i for i, h in enumerate(alto) if h == max(alto)]
    dichas = []
    for i in modas:
        a, b = clases[i]
        pegado = [i > 0 and clases[i - 1][1] == a, i + 1 < len(clases) and clases[i + 1][0] == b]
        d1, d2 = alto[i] - (alto[i - 1] if pegado[0] else 0), alto[i] - (alto[i + 1] if pegado[1] else 0)
        if not d1 + d2:                                      # dos vecinos igual de altos: no hay pico que afinar
            dichas.append(f"intervalo [{_suelto(a)}, {_suelto(b)})")
            continue
        moda = a + d1 / (d1 + d2) * (b - a)
        k = (b - a) if iguales else 1                        # con anchuras iguales se escriben las frecuencias, no las alturas
        trace.regla("agrupados.moda", f"moda en [{_suelto(a)}, {_suelto(b)}): {_suelto(a)} + {_suelto(d1 * k)}/({_suelto(d1 * k)} + {_suelto(d2 * k)})·{_suelto(b - a)} {_es(moda)}",
                    why="el intervalo más alto; dentro de él, más cerca del vecino con más datos")
        dichas.append(f"{_n(moda)}, en [{_suelto(a)}, {_suelto(b)})")
    out = {"Media": _n(media), "Mediana": "", "Moda": "; ".join(dichas), "Desviación típica": _n(_raiz(var)), "Varianza": _n(var), "Q1": "", "Q3": ""}
    for nombre, p in (("Mediana", Fraction(1, 2)), ("Q1", Fraction(1, 4)), ("Q3", Fraction(3, 4))):
        v, cuenta = _percentil(clases, f, p)
        out[nombre] = _n(v)
        trace.regla("agrupados.percentil", f"{nombre}: {_igual(cuenta, v)}", why="se cuentan los datos hasta llegar a la mitad, y dentro del intervalo se reparten por igual" if nombre == "Mediana" else "")
    for pide in e.get("pide") or []:
        if pide.startswith("percentil "):
            p = fraccion(pide.split()[1], "el percentil")
            if not 0 < p < 100:
                raise _error("BAD_INPUT", "el percentil va de 0 a 100, sin llegar a ninguno de los dos")
            v, cuenta = _percentil(clases, f, p / 100)
            trace.regla("agrupados.percentil", f"percentil {_suelto(p)}: {_igual(cuenta, v)}")
            out[f"Percentil {_suelto(p)}"] = _n(v)
        elif pide == "coeficiente" and media:
            out["Coeficiente de variación"] = f"{math.sqrt(var) / abs(float(media)):.6g}"
    delante = {"media": "Media", "mediana": "Mediana", "moda": "Moda", "desviación típica": "Desviación típica", "varianza": "Varianza", "coeficiente": "Coeficiente de variación"}
    orden = [delante.get(p, p[0].upper() + p[1:].replace(".", ",")) for p in e.get("pide") or []]
    out["n"] = _n(N)
    return dict(sorted(out.items(), key=lambda kv: orden.index(kv[0]) if kv[0] in orden else next((i for i, o in enumerate(orden) if o.replace(",", ".") == kv[0].replace(",", ".")), len(orden))))


def cambio_de_escala(e: dict, trace: Trace) -> dict:
    """``{"cambio": {"media": 5, "desviacion": 2, "por": 3, "mas": 1}}``: cada dato x pasa a ser por·x + mas."""
    c = e["cambio"]
    por, mas = fraccion(c.get("por", 1), "el número por el que se multiplica"), fraccion(c.get("mas", 0), "lo que se suma")
    out = {}
    cambio = f"y = {_suelto(por) + '·' if por != 1 else ''}x" + (f" {'−' if mas < 0 else '+'} {_suelto(abs(mas))}" if mas else "")
    trace.regla("escala.cambio", f"cada dato x pasa a ser {cambio}")
    if c.get("media") is not None:
        m = fraccion(c["media"], "la media")
        out["Media nueva"] = _n(por * m + mas)
        trace.regla("escala.media", f"media nueva = {_suelto(por)}·{_suelto(m)} + {_suelto(mas)} {_es(por * m + mas)}", why="a la media le pasa lo mismo que a los datos")
    if c.get("desviacion") is not None or c.get("varianza") is not None:
        var = fraccion(c["varianza"], "la varianza") if c.get("varianza") is not None else fraccion(c["desviacion"], "la desviación") ** 2
        if var < 0 or c.get("desviacion") is not None and fraccion(c["desviacion"]) < 0:
            raise _error("BAD_INPUT", "ni la desviación típica ni la varianza pueden ser negativas")
        d = _raiz(var)
        nueva = abs(por) * d if isinstance(d, Fraction) else abs(float(por)) * d
        out["Desviación típica nueva"], out["Varianza nueva"] = _n(nueva), _n(por * por * var)
        trace.regla("escala.desviacion", f"desviación nueva = |{_suelto(por)}|·{_suelto(d)} = {_suelto(nueva)}; varianza nueva = {_suelto(por)}²·{_suelto(var)} {_es(por * por * var)}",
                    why="sumar lo mismo a todos los datos no los separa ni los junta: solo cuenta el número que multiplica")
    if not out:
        raise _error("BAD_INPUT", "hace falta la media o la desviación de antes")
    return out | {"Cambio": cambio}


def tipificar(e: dict, trace: Trace) -> dict:
    """``{"tipificar": [[7, 6, 2], [6, 5, "0.5"]]}``: cada valor con su media y su desviación, y cuál destaca más."""
    filas = [[fraccion(v, "un dato") for v in fila] for fila in e["tipificar"]]
    if any(len(fila) != 3 or fila[2] <= 0 for fila in filas) or not filas:
        raise _error("BAD_INPUT", "de cada valor hacen falta su media y su desviación típica, mayor que 0")
    z = [(x - m) / s for x, m, s in filas]
    for (x, m, s), v in zip(filas, z, strict=True):
        trace.regla("escala.tipificar", f"z = (x − media)/desviación = ({_suelto(x)} − {_suelto(m)})/{_suelto(s)} {_es(v)}", why="cuántas desviaciones típicas se aparta de la media de su grupo")
    if len(z) == 1:
        return {"z": _n(z[0]), "Qué dice": f"está {_suelto(abs(z[0]))} desviaciones típicas por {'encima' if z[0] > 0 else 'debajo'} de la media" if z[0] else "está justo en la media"}
    mejor = [i for i, v in enumerate(z) if v == max(z)]
    dicho = "empatan: están igual de lejos de su media" if len(mejor) == len(z) else " y ".join(f"{_suelto(filas[i][0])} (media {_suelto(filas[i][1])}, desviación {_suelto(filas[i][2])})" for i in mejor)
    return {"Mejor dentro de su grupo": dicho} | {f"z de {_suelto(x)} (media {_suelto(m)})": _n(v) for (x, m, _s), v in zip(filas, z, strict=True)}


__all__ = ["agrupados", "cambio_de_escala", "tipificar"]
