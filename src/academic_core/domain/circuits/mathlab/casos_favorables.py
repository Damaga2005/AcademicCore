# SPDX-License-Identifier: MIT
"""Urnas, dados y cartas: casos favorables entre casos posibles, contados de dos maneras.

Una urna se reduce a cuántas bolas salen de cada color. La primera cuenta usa números combinatorios (sin devolver) o la multinomial
(devolviendo); la segunda va sacando las bolas de una en una y multiplica las probabilidades de cada rama. Si no coinciden, no se
contesta. En los dados y en una sola carta se cuentan los casos uno a uno.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable
from fractions import Fraction
from math import comb, factorial

from academic_core.domain.circuits.mathlab.contrato import error
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

#: sobre las cuentas de cada color
SUCESOS = ("mismo", "distinto", "todas", "ninguna", "exactas", "al_menos", "como_mucho", "reparto", "orden")


def _suceso(s: dict, colores: list[str], n: int) -> tuple[Callable[[dict[str, int]], bool], str]:
    tipo, c, k = str(s.get("tipo")), s.get("color"), s.get("k")
    if tipo in ("todas", "ninguna", "exactas", "al_menos", "como_mucho") and c not in colores:
        raise error("BAD_INPUT", f"no hay bolas «{c}»: hay {', '.join(colores)}")
    if tipo in ("exactas", "al_menos", "como_mucho") and not (isinstance(k, int) and 0 <= k <= n):
        raise error("BAD_INPUT", f"hace falta cuántas, entre 0 y {n}")
    if tipo == "mismo":
        return (lambda q: max(q.values()) == n), "todas del mismo color"
    if tipo == "distinto":
        return (lambda q: max(q.values()) <= 1), "todas de distinto color"
    if tipo == "todas":
        return (lambda q: q[c] == n), f"todas {c}"
    if tipo == "ninguna":
        return (lambda q: q[c] == 0), f"ninguna de color {c}" if not c.endswith("s") else f"ninguna de las {c}"
    if tipo == "exactas":
        return (lambda q: q[c] == k), f"{k} {c}"
    if tipo == "al_menos":
        return (lambda q: q[c] >= k), f"al menos {k} {c}"
    if tipo == "como_mucho":
        return (lambda q: q[c] <= k), f"como mucho {k} {c}"
    if tipo == "reparto":
        quiere = {str(a): int(b) for a, b in dict(s.get("cuantas") or {}).items()}
        if set(quiere) - set(colores) or sum(quiere.values()) != n:
            raise error("BAD_INPUT", f"el reparto tiene que sumar {n} bolas de los colores que hay")
        return (lambda q: all(q[a] == quiere.get(a, 0) for a in colores)), " y ".join(f"{b} {a}" for a, b in quiere.items())
    raise error("BAD_INPUT", f"suceso no reconocido: vale {', '.join(SUCESOS)}")


def _repartos(topes: list[int], n: int):
    if len(topes) == 1:
        if n <= topes[0]:
            yield (n,)
        return
    for k in range(min(topes[0], n) + 1):
        yield from ((k, *r) for r in _repartos(topes[1:], n - k))


def urna(bolas: dict, n: int, reemplazo: bool, suceso: dict, trace: Trace, sabiendo: list | None = None) -> dict[str, str | Fraction]:
    """La probabilidad de un suceso al sacar ``n`` bolas. ``sabiendo``: los colores ya conocidos de cada sacada, para la condicionada."""
    try:
        hay = {str(c): int(q) for c, q in bolas.items()}
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "las bolas de cada color son números enteros") from None
    if not hay or min(hay.values()) < 0 or sum(hay.values()) < 1:
        raise error("BAD_INPUT", "faltan las bolas de cada color")
    total, colores = sum(hay.values()), list(hay)
    if not 1 <= n <= (60 if reemplazo else total):
        raise error("BAD_INPUT", f"de una urna con {total} bolas no se pueden sacar {n}" if not reemplazo and n > total else "entre 1 y 60 bolas")
    como = "devolviéndola cada vez" if reemplazo else "sin devolverlas"
    trace.metodo("urna.cuenta", f"{total} bolas ({', '.join(f'{q} {c}' for c, q in hay.items())}); se sacan {n} {como}" if n > 1 else f"{total} bolas y se saca una", why="todas las bolas tienen la misma probabilidad de salir")
    if suceso.get("tipo") == "orden":
        quiere = list(suceso.get("colores") or [])
        if not sabiendo:
            return _en_orden(hay, total, n, reemplazo, quiere, trace)
        if len(sabiendo) != n or len(quiere) != n or any(a is not None and b is not None for a, b in zip(quiere, sabiendo, strict=True)):
            raise error("BAD_INPUT", "lo que se sabe y lo que se pide tienen que ser de bolas distintas")
        ambas = next(iter(_en_orden(hay, total, n, reemplazo, [a or b for a, b in zip(quiere, sabiendo, strict=True)], trace).items()))
        sola = next(iter(_en_orden(hay, total, n, reemplazo, list(sabiendo), trace).items()))
        if sola[1] == 0:
            raise error("BAD_INPUT", "lo que se da por sabido no puede pasar")
        texto = [", ".join(f"{i + 1}ª {c}" for i, c in enumerate(v) if c is not None) for v in (quiere, sabiendo)]
        trace.regla("urna.condicionada", f"P({texto[0]} | {texto[1]}) = ({ambas[1]})/({sola[1]}) = {ambas[1] / sola[1]}", why="probabilidad condicionada: la de las dos cosas entre la de la que ya se sabe")
        return {f"P({texto[0]} | {texto[1]})": ambas[1] / sola[1]}
    if sabiendo:
        raise UnsupportedError("con algo ya sabido solo se calcula el color de una sacada concreta")
    vale, dicho = _suceso(suceso, colores, n)
    topes = [n if reemplazo else hay[c] for c in colores]
    filas = []
    for i, r in enumerate(_repartos(topes, n)):
        if i > 20000:
            raise UnsupportedError("demasiados colores y bolas para contarlos todos")
        q = dict(zip(colores, r, strict=True))
        if vale(q):
            filas.append(r)
    p = Fraction(0)
    for r in filas:
        if reemplazo:
            veces = factorial(n)
            u = Fraction(1)
            for c, k in zip(colores, r, strict=True):
                veces //= factorial(k)
                u *= Fraction(hay[c], total) ** k
            p += veces * u
        else:
            casos = 1
            for c, k in zip(colores, r, strict=True):
                casos *= comb(hay[c], k)
            p += Fraction(casos, comb(total, n))
    if len(filas) <= 6:
        for r in filas:
            q = ", ".join(f"{k} {c}" for c, k in zip(colores, r, strict=True) if k)
            if reemplazo:
                veces = factorial(n)
                for k in r:
                    veces //= factorial(k)
                cuenta = (f"{veces}·" if veces > 1 else "") + "·".join(f"({hay[c]}/{total})" + (f"^{k}" if k > 1 else "") for c, k in zip(colores, r, strict=True) if k)
            else:
                cuenta = "·".join(f"C({hay[c]}, {k})" for c, k in zip(colores, r, strict=True) if k) + f"/C({total}, {n})"
            trace.regla("urna.reparto", f"{q}: {cuenta}")
    otra = _por_ramas(hay, n, reemplazo, vale)
    if otra != p:
        raise error("DISCREPANT", f"contando salen {p} y por ramas {otra}")
    trace.regla("urna.suma", f"P({dicho}) = {p}", why="los repartos que valen no pueden pasar a la vez: se suman")
    return {f"P({dicho})": p}


def _por_ramas(hay: dict[str, int], n: int, reemplazo: bool, vale: Callable[[dict[str, int]], bool]) -> Fraction:
    """Bola a bola, como en un diagrama de árbol (juntando las ramas con las mismas cuentas)."""
    colores, total = list(hay), sum(hay.values())
    ahora = {(0,) * len(colores): Fraction(1)}
    for sacadas in range(n):
        luego: dict[tuple[int, ...], Fraction] = {}
        for r, p in ahora.items():
            for i, c in enumerate(colores):
                quedan, de = (hay[c], total) if reemplazo else (hay[c] - r[i], total - sacadas)
                if quedan > 0:
                    s = (*r[:i], r[i] + 1, *r[i + 1:])
                    luego[s] = luego.get(s, Fraction(0)) + p * Fraction(quedan, de)
        ahora = luego
    return sum((p for r, p in ahora.items() if vale(dict(zip(colores, r, strict=True)))), Fraction(0))


def _en_orden(hay: dict[str, int], total: int, n: int, reemplazo: bool, colores: list, trace: Trace) -> dict[str, str | Fraction]:
    """«La primera roja y la segunda negra»; None en una posición es que da igual."""
    if len(colores) != n or any(c is not None and c not in hay for c in colores):
        raise error("BAD_INPUT", f"hace falta el color de cada una de las {n} bolas")

    def rama(i: int, quedan: dict[str, int]) -> Fraction:
        if i == n:
            return Fraction(1)
        de = sum(quedan.values())
        return sum((Fraction(q, de) * rama(i + 1, quedan if reemplazo else {**quedan, c: q - 1}) for c, q in quedan.items() if q and colores[i] in (None, c)), Fraction(0))

    p = rama(0, hay)
    fijas = [c for c in colores if c is not None]                # el orden no importa: da lo mismo que fijarlas al principio
    otra, usadas = Fraction(1), dict.fromkeys(hay, 0)
    for i, c in enumerate(fijas):
        otra *= Fraction(hay[c], total) if reemplazo else Fraction(max(hay[c] - usadas[c], 0), total - i)
        usadas[c] += 1
    if otra != p:
        raise error("DISCREPANT", f"por ramas salen {p} y con las fijas delante {otra}")
    nombres = ("1ª", "2ª", "3ª", "4ª", "5ª", "6ª", "7ª", "8ª", "9ª", "10ª")
    dicho = ", ".join(f"{nombres[i] if i < 10 else i + 1} {c}" for i, c in enumerate(colores) if c is not None)
    trace.regla("urna.ramas", f"P({dicho}) = {p}", why="en cada rama del árbol se multiplican las probabilidades, y las ramas que valen se suman")
    return {f"P({dicho})": p}


# -- dados
_COMPARA = {"=": lambda a, b: a == b, "<": lambda a, b: a < b, ">": lambda a, b: a > b, "<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b}


def dados(cuantos: int, que: str, signo: str, valor: object, trace: Trace, caras: int = 6) -> dict[str, str | Fraction]:
    """Lo que pasa con la suma, el producto, el mayor, el menor o la diferencia de unos dados; «iguales», «distintos», «par», «impar», «primo»."""
    if not 1 <= cuantos <= 6 or not 2 <= caras <= 20 or caras**cuantos > 200000:
        raise error("BAD_INPUT", "de 1 a 6 dados (hasta 200 000 casos)")
    reduce = {"suma": sum, "mayor": max, "menor": min, "diferencia": lambda t: max(t) - min(t), "producto": lambda t: _producto(t)}
    nombre = {"suma": "la suma", "mayor": "el mayor", "menor": "el menor", "diferencia": "la diferencia", "producto": "el producto"}
    if que in ("iguales", "distintos"):
        vale = (lambda t: len(set(t)) == 1) if que == "iguales" else (lambda t: len(set(t)) == cuantos)
        dicho = f"todos {que}"
    elif que in reduce and signo in ("par", "impar", "primo", "multiplo"):
        m = int(valor) if signo == "multiplo" else 0
        prueba = {"par": lambda v: v % 2 == 0, "impar": lambda v: v % 2 == 1, "primo": lambda v: v > 1 and all(v % d for d in range(2, int(v**0.5) + 1)), "multiplo": lambda v: m > 0 and v % m == 0}[signo]
        vale, dicho = (lambda t: prueba(reduce[que](t))), f"{nombre[que]} {'es múltiplo de ' + str(m) if signo == 'multiplo' else 'es ' + signo}"
    elif que in reduce and signo == "uno_de" and isinstance(valor, (list, tuple)) and valor:
        vs = sorted({int(str(v)) for v in valor})
        vale, dicho = (lambda t: reduce[que](t) in vs), f"{nombre[que]} = {' o '.join(map(str, vs))}"
    elif que in reduce and signo in _COMPARA:
        v = int(str(valor))
        vale, dicho = (lambda t: _COMPARA[signo](reduce[que](t), v)), f"{nombre[que]} {signo.replace('<=', '≤').replace('>=', '≥')} {v}"
    else:
        raise error("BAD_INPUT", "no se entiende qué se pide de los dados")
    if cuantos == 1:
        dicho = re.sub(r"^(la suma|el mayor|el menor|el producto)", "sale", dicho).replace("sale es ", "sale ").replace("sale = ", "sale ")
    posibles = caras**cuantos
    casos = [t for t in itertools.product(range(1, caras + 1), repeat=cuantos) if vale(t)]
    trace.metodo("dados.casos", f"Hay {caras}{'^' + str(cuantos) if cuantos > 1 else ''} = {posibles} resultados, todos igual de probables" if cuantos > 1 else f"Hay {posibles} resultados, todos igual de probables", why="con los dados distinguidos: (1, 2) y (2, 1) son dos resultados")
    if casos and len(casos) <= 12:
        trace.regla("dados.favorables", "Valen " + ", ".join("(" + ", ".join(map(str, t)) + ")" if cuantos > 1 else str(t[0]) for t in casos))
    p = Fraction(len(casos), posibles)
    trace.regla("dados.laplace", f"P({dicho}) = {len(casos)}/{posibles} = {p}" if str(p) != f"{len(casos)}/{posibles}" else f"P({dicho}) = {p}", why="casos favorables entre casos posibles")
    return {f"P({dicho})": p, "Casos favorables": f"{len(casos)} de {posibles}"}


def mas_probable(cuantos: int, que: str, valores: list, trace: Trace, caras: int = 6) -> dict[str, str]:
    """¿Qué sale más, un 9 o un 10? Se cuentan los casos de cada uno."""
    vs = list(dict.fromkeys(int(str(v)) for v in valores))
    if not 2 <= len(vs) <= 6:
        raise error("BAD_INPUT", "hacen falta entre dos y seis valores que comparar")
    filas = {v: dados(cuantos, que, "=", v, trace, caras) for v in vs}
    p = {v: next(iter(f.values())) for v, f in filas.items()}
    mejor = [v for v in vs if p[v] == max(p.values())]
    trace.regla("dados.compara", " ; ".join(f"{v}: {filas[v]['Casos favorables']}" for v in vs), why="todos los resultados son igual de probables: gana el que tiene más casos")
    return {"Más probable": "los dos igual" if len(mejor) == 2 == len(vs) else "todos igual" if len(mejor) == len(vs) else " y ".join(map(str, mejor)), **{f"P({v})": f"{p[v]} ({filas[v]['Casos favorables']})" for v in vs}}


def espacio_muestral(cosa: str, cuantos: int, trace: Trace) -> dict[str, str]:
    """Todos los resultados de lanzar unas monedas o unos dados, escritos."""
    lados = {"monedas": ("C", "X"), "dados": tuple("123456")}.get(cosa)
    if lados is None or not 1 <= cuantos <= 6 or len(lados) ** cuantos > 216:
        raise error("BAD_INPUT", "de 1 a 6 monedas, o de 1 a 3 dados")
    todos = ["".join(t) if cosa == "monedas" else t[0] if cuantos == 1 else "(" + ", ".join(t) + ")" for t in itertools.product(lados, repeat=cuantos)]
    if len(set(todos)) != len(lados) ** cuantos:
        raise error("DISCREPANT", "no salen todos los resultados")
    como = f"Cada {'moneda' if cosa == 'monedas' else 'dado'} tiene {len(lados)} resultados" + (" (C, cara; X, cruz)" if cosa == "monedas" else "")
    trace.metodo("espacio.muestral", como, why="se escriben en orden, cambiando primero lo último, para no dejarse ninguno")
    trace.regla("espacio.cuantos", f"{len(lados)}^{cuantos} = {len(todos)}" if cuantos > 1 else str(len(todos)), why="cada lanzamiento multiplica los casos")
    return {"E": "{" + ", ".join(todos) + "}", "Cuántos resultados": str(len(todos)), "Probabilidad de cada uno": f"1/{len(todos)}"}


def _producto(t: tuple[int, ...]) -> int:
    out = 1
    for v in t:
        out *= v
    return out


# -- una carta
_PALOS = {40: ("oros", "copas", "espadas", "bastos"), 52: ("corazones", "diamantes", "picas", "tréboles")}
_NUMEROS = {40: ("as", "2", "3", "4", "5", "6", "7", "sota", "caballo", "rey"), 52: ("as", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")}
_GRUPOS = {"figura": {40: ("sota", "caballo", "rey"), 52: ("J", "Q", "K")}, "roja": {52: ("corazones", "diamantes")}, "negra": {52: ("picas", "tréboles")}}


def carta(baraja: int, rasgos: list[str], junta: str, trace: Trace, sabiendo: list[str] | None = None) -> dict[str, str | Fraction]:
    """Una sola carta: «as», «oros», «figura», «as» o «oros», «rey» y «copas». ``sabiendo``: lo que ya se sabe de ella."""
    if baraja not in (40, 52):
        raise error("BAD_INPUT", "barajas de 40 o de 52 cartas")
    mazo = [(n, p) for p in _PALOS[baraja] for n in _NUMEROS[baraja]]

    def tiene(rasgo: str) -> Callable[[tuple[str, str]], bool]:
        no = rasgo.startswith("no ")
        r = rasgo.removeprefix("no ")
        r = {"rey": "K", "reina": "Q", "jota": "J"}.get(r, r) if baraja == 52 else r
        nombres = _GRUPOS[r].get(baraja, ()) if r in _GRUPOS else (r,)
        if not set(nombres) & {*_PALOS[baraja], *_NUMEROS[baraja]}:
            raise error("BAD_INPUT", f"en una baraja de {baraja} no hay «{r}»")
        return (lambda c: not (c[0] in nombres or c[1] in nombres)) if no else (lambda c: c[0] in nombres or c[1] in nombres)

    if sabiendo:
        ya = [tiene(r) for r in sabiendo]
        todas, sabido = len(mazo), " y ".join(sabiendo)
        mazo = [c for c in mazo if all(f(c) for f in ya)]
        if not mazo:
            raise error("BAD_INPUT", f"no hay ninguna carta que sea {sabido}")
    pruebas = [tiene(r) for r in rasgos]
    if not pruebas or len(pruebas) > 4:
        raise error("BAD_INPUT", "hace falta decir qué carta")
    une = any if junta == "o" else all
    k = sum(une(f(c) for f in pruebas) for c in mazo)
    dicho = f" {'o' if junta == 'o' else 'y'} ".join(rasgos)
    if sabiendo:
        de = len(mazo)
        trace.metodo("carta.casos", f"Ya se sabe que es {sabido}: quedan {de} cartas posibles de las {todas}", why="lo que se sabe descarta las demás, y las que quedan siguen siendo igual de probables")
        p = Fraction(k, de)
        if Fraction(k, todas) / Fraction(de, todas) != p:
            raise error("DISCREPANT", "las cuentas de las cartas no coinciden")
        trace.regla("carta.condicionada", f"P({dicho} | {sabido}) = {k}/{de}" + (f" = {p}" if str(p) != f"{k}/{de}" else ""), why=f"es lo mismo que ({k}/{todas}) : ({de}/{todas})")
        return {f"P({dicho} | {sabido})": p, "Casos favorables": f"{k} de {de}"}
    trace.metodo("carta.casos", f"Hay {baraja} cartas, todas con la misma probabilidad", why="casos favorables entre casos posibles")
    p = Fraction(k, baraja)
    if len(rasgos) == 2:
        solas = [sum(f(c) for c in mazo) for f in pruebas]
        ambas = sum(all(f(c) for f in pruebas) for c in mazo)
        if junta == "o":
            if solas[0] + solas[1] - ambas != k:
                raise error("DISCREPANT", "las cuentas de las cartas no coinciden")
            trace.regla("carta.union", f"{solas[0]} + {solas[1]} − {ambas} = {k} cartas", why="las que son las dos cosas a la vez se habrían contado dos veces")
    trace.regla("carta.laplace", f"P({dicho}) = {k}/{baraja}" + (f" = {p}" if str(p) != f"{k}/{baraja}" else ""))
    return {f"P({dicho})": p, "Casos favorables": f"{k} de {baraja}"}


__all__ = ["SUCESOS", "carta", "dados", "espacio_muestral", "mas_probable", "urna"]
