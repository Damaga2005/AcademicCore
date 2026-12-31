# SPDX-License-Identifier: MIT
"""Circuitos CMOS a nivel de conmutador: redes serie-paralelo de NMOS y PMOS, transistores de paso, retardo RC y consumo.

Una red es ``("g", señal)``, ``("s", (redes…))`` en serie o ``("p", (redes…))`` en paralelo. Todo con fracciones exactas.

Modelo de primer orden, el de un curso de sistemas digitales: cada transistor que conduce es una resistencia
``R = R_cuadro·L/W`` y cada nodo tiene la capacidad de las puertas que ataca (``C_ox·W·L`` cada una) más su carga. El retardo de
un nodo es ``R_eq·C`` de la red que conduce **al final**, contado desde que cambia la última de sus entradas. No están las
capacidades de los nodos internos ni las de difusión, ni el factor ln 2, ni la corriente de cortocircuito o de fugas."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from fractions import Fraction
from functools import cached_property

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.red_cmos.t01': 'No hay ningún lazo realimentado en el circuito.',
    'dl.red_cmos.t02': '{p0}: 1 débil (V_DD − V_th) por NMOS de paso',
    'dl.red_cmos.t03': '{p0}: 0 débil (|V_th|) por PMOS de paso',
    'dl.red_cmos.t04': 'Cortocircuito detectado dentro del lazo (conducen NMOS y PMOS simultáneamente).',
    'dl.red_cmos.t05': 'La caída de umbral V_th reduce el margen de ruido y puede causar corriente estática en la etapa siguiente.',
    'dl.red_cmos.t06': 'Un transistor de paso está en corte: el lazo queda abierto y el nodo conserva carga dinámica (flotante).',
    'dl.red_cmos.t07': 'Lazo biestable: mantiene 0 o 1 según el estado previo (comportamiento de cerrojo/latch).',
    'dl.red_cmos.t08': 'El lazo no converge a un estado lógico determinado ni a una oscilación periódica.',
}
registrar(TEXTOS)


Red = tuple
VUELTAS = 60


def dual(r: Red) -> Red:
    """Serie por paralelo y al revés: la otra mitad de una puerta CMOS estática."""
    return r if r[0] == "g" else ("p" if r[0] == "s" else "s", tuple(dual(x) for x in r[1]))


def plana(r: Red) -> Red:
    """Sin series dentro de series ni grupos de uno."""
    if r[0] == "g":
        return r
    dentro: list[Red] = []
    for x in map(plana, r[1]):
        dentro += x[1] if x[0] == r[0] else (x,)
    return dentro[0] if len(dentro) == 1 else (r[0], tuple(dentro))


def hojas(r: Red, camino: tuple[int, ...] = ()) -> Iterator[tuple[tuple[int, ...], str]]:
    """Cada transistor de la red: por dónde se llega a él y la señal de su puerta."""
    if r[0] == "g":
        yield camino, r[1]
    else:
        for i, x in enumerate(r[1]):
            yield from hojas(x, (*camino, i))


@dataclass(frozen=True)
class Etapa:
    """Una puerta: ``nmos`` une la salida con masa y ``pmos``, con la alimentación. Las medidas que faltan son las del circuito."""

    salida: str
    nmos: Red
    pmos: Red
    medidas: tuple[tuple[str, Fraction], ...] = ()          # wn, ln, wp, lp


@dataclass(frozen=True)
class Paso:
    """Un transistor de paso (``n`` o ``p``) o una puerta de transmisión (``t``) que lleva ``entrada`` a ``salida``."""

    salida: str
    entrada: str
    puerta: str
    tipo: str = "n"
    negada: str = ""                                        # en ``t``, la señal del PMOS
    medidas: tuple[tuple[str, Fraction], ...] = ()


@dataclass(frozen=True)
class Datos:
    """Tecnología (SI, con W y L en la misma unidad que el área de ``cox``) y la carga de cada nodo."""

    vdd: Fraction = Fraction(5)
    rsn: Fraction = Fraction(10_000)
    rsp: Fraction = Fraction(20_000)
    cox: Fraction = Fraction(2, 10**15)
    wn: Fraction = Fraction(1)
    ln: Fraction = Fraction(1)
    wp: Fraction = Fraction(1)
    lp: Fraction = Fraction(1)
    cargas: dict[str, Fraction] = field(default_factory=dict)


@dataclass(frozen=True)
class Circuito:
    entradas: tuple[str, ...]
    elementos: tuple[Etapa | Paso, ...]

    @cached_property
    def nodos(self) -> tuple[str, ...]:
        return tuple(e.salida for e in self.elementos)

    @cached_property
    def transistores(self) -> int:
        return sum(sum(1 for _ in hojas(e.nmos)) + sum(1 for _ in hojas(e.pmos)) if isinstance(e, Etapa) else 2 if e.tipo == "t" else 1 for e in self.elementos)

    @cached_property
    def con_memoria(self) -> bool:
        """Algún nodo puede quedarse sin nadie que lo mueva, o hay un lazo: lo que valga depende de antes."""
        return any(not r.estable or "flotante" in r.estados.values() for r in tabla(self))

    def vector(self, m: int) -> dict[str, int]:
        n = len(self.entradas)
        return {x: m >> (n - 1 - i) & 1 for i, x in enumerate(self.entradas)}


@dataclass(frozen=True)
class Estado:
    """``valores``: 0, 1, ``X`` (corto o sin saber) o ``Z`` (nadie lo mueve). ``estados``: ok, corto, flotante, indeterminado, debil1, debil0."""

    valores: dict[str, int | str]
    estados: dict[str, str]
    estable: bool


def conduce(r: Red, v: dict, tipo: str) -> int | str:
    """1, 0 o ``X`` si depende de una puerta que no se sabe."""
    if r[0] == "g":
        x = v.get(r[1], "X")
        return (x if tipo == "n" else 1 - x) if x in (0, 1) else "X"
    c = [conduce(x, v, tipo) for x in r[1]]
    manda, resto = (0, 1) if r[0] == "s" else (1, 0)
    return manda if manda in c else resto if all(x == resto for x in c) else "X"


def cuadros(r: Red, v: dict, tipo: str) -> Fraction | None:
    """La resistencia de la red en transistores iguales; ``None`` si no conduce."""
    if r[0] == "g":
        return Fraction(1) if conduce(r, v, tipo) == 1 else None
    c = [cuadros(x, v, tipo) for x in r[1]]
    if r[0] == "s":
        return None if None in c else sum(c, Fraction(0))
    c = [x for x in c if x is not None]
    return 1 / sum(1 / x for x in c) if c else None


def camino(r: Red, v: dict, tipo: str, aqui: tuple[int, ...] = ()) -> tuple[tuple[tuple[int, ...], str], ...]:
    """Los transistores por los que pasa corriente."""
    if cuadros(r, v, tipo) is None:
        return ()
    if r[0] == "g":
        return ((aqui, r[1]),)
    return tuple(h for i, x in enumerate(r[1]) for h in camino(x, v, tipo, (*aqui, i)))


def evaluar(c: Circuito, entradas: dict[str, int], antes: dict | None = None) -> Estado:
    """El circuito asentado. ``antes`` es lo que valía cada nodo: uno que se queda flotando lo conserva."""
    antes = antes or {}
    v: dict = {**{e.salida: antes.get(e.salida, "Z") for e in c.elementos}, **entradas}
    est: dict[str, str] = {}
    for _ in range(VUELTAS):
        cambia = False
        for e in c.elementos:
            nuevo, est[e.salida] = _etapa(e, v, antes) if isinstance(e, Etapa) else _paso(e, v, antes)
            if v[e.salida] != nuevo:
                v[e.salida], cambia = nuevo, True
        if not cambia:
            return Estado(v, est, True)
    return Estado(v, est, False)


def _etapa(e: Etapa, v: dict, antes: dict) -> tuple[int | str, str]:
    arriba, abajo = conduce(e.pmos, v, "p"), conduce(e.nmos, v, "n")
    if (arriba, abajo) in ((1, 0), (0, 1)):
        return arriba, "ok"
    if (arriba, abajo) == (1, 1):
        return "X", "corto"
    if (arriba, abajo) == (0, 0):
        return antes.get(e.salida, "Z"), "flotante"
    return "X", "indeterminado"


def _paso(e: Paso, v: dict, antes: dict) -> tuple[int | str, str]:
    g, a = v.get(e.puerta, "X"), v.get(e.entrada, "X")
    n = {"n": g, "p": 0, "t": g}[e.tipo]
    p = {"n": 0, "p": 1 - g if g in (0, 1) else "X", "t": 1 - v[e.negada] if e.tipo == "t" and v.get(e.negada) in (0, 1) else "X"}[e.tipo]
    if n == 1 or p == 1:
        debil = (p != 1 and a == 1, n != 1 and a == 0)      # un NMOS solo no llega a V_DD, ni un PMOS a 0
        return a, "debil1" if debil[0] else "debil0" if debil[1] else "ok"
    if (n, p) == (0, 0):
        return antes.get(e.salida, "Z"), "flotante"
    return "X", "indeterminado"


def tabla(c: Circuito) -> tuple[Estado, ...]:
    """Todas las combinaciones de las entradas, cada una sin historia."""
    return tuple(evaluar(c, c.vector(m)) for m in range(1 << len(c.entradas)))


# --------------------------------------------------------------------------- resistencias y capacidades

def medida(e: Etapa | Paso, d: Datos, cual: str) -> Fraction:
    return dict(e.medidas).get(cual, getattr(d, cual))


def resistencia(e: Etapa | Paso, d: Datos, tipo: str) -> Fraction:
    """La de un transistor de esa etapa."""
    return (d.rsn if tipo == "n" else d.rsp) * medida(e, d, "l" + tipo) / medida(e, d, "w" + tipo)


@dataclass(frozen=True)
class Capacidad:
    total: Fraction
    puertas: tuple[tuple[str, str, int, Fraction], ...]     # (etapa a la que entra, n o p, cuántas, lo que suman)
    carga: Fraction


def capacidad(c: Circuito, d: Datos, nodo: str) -> Capacidad:
    puertas = []
    for e in c.elementos:
        if isinstance(e, Etapa):
            cuenta = {t: sum(1 for _c, g in hojas(r) if g == nodo) for t, r in (("n", e.nmos), ("p", e.pmos))}
        else:
            cuenta = {"n": int(e.tipo in "nt" and e.puerta == nodo), "p": int(e.tipo == "p" and e.puerta == nodo or e.tipo == "t" and e.negada == nodo)}
        puertas += [(e.salida, t, k, k * d.cox * medida(e, d, "w" + t) * medida(e, d, "l" + t)) for t, k in cuenta.items() if k]
    carga = d.cargas.get(nodo, Fraction(0))
    return Capacidad(sum((p[3] for p in puertas), carga), tuple(puertas), carga)


def area(c: Circuito, d: Datos) -> Fraction:
    """La suma de W·L de todos los transistores."""
    total = Fraction(0)
    for e in c.elementos:
        for t in "np":
            k = sum(1 for _ in hojas(e.nmos if t == "n" else e.pmos)) if isinstance(e, Etapa) else int(e.tipo in (t, "t"))
            total += k * medida(e, d, "w" + t) * medida(e, d, "l" + t)
    return total


# --------------------------------------------------------------------------- retardo

@dataclass(frozen=True)
class Salto:
    """Un nodo que cambia. Si no se le puede poner retardo, ``por_que`` dice la causa: paso, valor o lazo."""

    nodo: str
    antes: int | str
    ahora: int | str
    por_que: str = ""
    cuadros: Fraction = Fraction(0)
    r: Fraction = Fraction(0)
    c: Fraction = Fraction(0)
    desde: Fraction = Fraction(0)
    hasta: Fraction = Fraction(0)
    causa: str = ""                                         # la última de las entradas de su camino en cambiar
    camino: tuple[tuple[tuple[int, ...], str], ...] = ()


@dataclass(frozen=True)
class Transicion:
    antes: Estado
    ahora: Estado
    saltos: tuple[Salto, ...]

    def salto(self, nodo: str) -> Salto | None:
        return next((s for s in self.saltos if s.nodo == nodo), None)


def retardo(c: Circuito, d: Datos, v1: dict[str, int], v2: dict[str, int], capacidades: dict[str, Fraction] | None = None) -> Transicion:
    """Qué nodos cambian al pasar de ``v1`` a ``v2`` y cuándo acaba cada uno."""
    a = evaluar(c, v1)
    b = evaluar(c, v2, a.valores)
    cs = capacidades or {n: capacidad(c, d, n).total for n in c.nodos}
    t: dict[str, Fraction] = {x: Fraction(0) for x in c.entradas}
    saltos: list[Salto] = []
    faltan = [e for e in c.elementos if a.valores[e.salida] != b.valores[e.salida]]

    def fuera(e, por_que: str) -> None:
        t[e.salida] = Fraction(0)
        saltos.append(Salto(e.salida, a.valores[e.salida], b.valores[e.salida], por_que))

    while faltan:
        quedan = []
        for e in faltan:
            y0, y1 = a.valores[e.salida], b.valores[e.salida]
            if not isinstance(e, Etapa):
                fuera(e, "paso")
                continue
            if y0 not in (0, 1) or y1 not in (0, 1):
                fuera(e, "valor")
                continue
            tipo, red = ("p", e.pmos) if y1 else ("n", e.nmos)
            pasa = camino(red, b.valores, tipo)
            cambian = [g for _k, g in pasa if a.valores[g] != b.valores[g]]
            if any(g not in t for g in cambian):
                quedan.append(e)
                continue
            causa = max(cambian, key=lambda g: t[g], default="")
            desde = t.get(causa, Fraction(0))
            q = cuadros(red, b.valores, tipo)
            r = q * resistencia(e, d, tipo)
            t[e.salida] = desde + r * cs[e.salida]
            saltos.append(Salto(e.salida, y0, y1, "", q, r, cs[e.salida], desde, t[e.salida], causa, pasa))
        if len(quedan) == len(faltan):
            for e in quedan:
                fuera(e, "lazo")
            break
        faltan = quedan
    return Transicion(a, b, tuple(sorted(saltos, key=lambda s: (s.hasta, c.nodos.index(s.nodo)))))


def peor_retardo(c: Circuito, d: Datos, nodo: str) -> dict[int, tuple[Fraction, int, int]]:
    """Por sentido (1 sube, 0 baja), el mayor retardo entre todas las parejas de vectores, y la primera que lo da."""
    cs = {n: capacidad(c, d, n).total for n in c.nodos}
    peor: dict[int, tuple[Fraction, int, int]] = {}
    n = 1 << len(c.entradas)
    for i in range(n):
        for j in range(n):
            s = None if i == j else retardo(c, d, c.vector(i), c.vector(j), cs).salto(nodo)
            if s is not None and not s.por_que and (s.ahora not in peor or s.hasta > peor[s.ahora][0]):
                peor[s.ahora] = (s.hasta, i, j)
    return peor


# --------------------------------------------------------------------------- lazos que oscilan

@dataclass(frozen=True)
class Oscilacion:
    """Una vuelta entera: ``cambios`` son (momento, nodo, valor nuevo, lo que ha tardado) desde 0 y ``valores``, lo que vale cada nodo al empezarla."""

    periodo: Fraction
    valores: dict[str, int]
    cambios: tuple[tuple[Fraction, str, int, Fraction], ...]


def _dentro_de_lazo(c: Circuito) -> list[str]:
    nodos = set(c.nodos)
    lee: dict[str, set[str]] = {}
    for e in c.elementos:
        if isinstance(e, Etapa):
            lee[e.salida] = {g for r in (e.nmos, e.pmos) for _k, g in hojas(r)} & nodos
        else:
            lee[e.salida] = {e.entrada, e.puerta} & nodos

    def llega(desde: str, a: str) -> bool:
        vistos, faltan = set(), [desde]
        while faltan:
            for y in lee.get(faltan.pop(), ()):
                if y == a:
                    return True
                if y not in vistos:
                    vistos.add(y)
                    faltan.append(y)
        return False

    return [n for n in c.nodos if llega(n, n)]


def _resistencia_paso(e: Paso, d: Datos) -> Fraction:
    if e.tipo == "n":
        return resistencia(e, d, "n")
    if e.tipo == "p":
        return resistencia(e, d, "p")
    rn, rp = resistencia(e, d, "n"), resistencia(e, d, "p")
    return rn * rp / (rn + rp)


def oscila(c: Circuito, d: Datos, entradas: dict[str, int]) -> Oscilacion | None:
    """Con las entradas quietas, el circuito cambia solo una y otra vez: su periodo, con los mismos ``R·C`` que ``retardo``.

    Incluye lazos con transistores de paso y puertas de transmisión (DG-10).
    Devuelve ``None`` si se queda quieto, si un paso abre el lazo (flotante) o degrada el nivel,
    si hay un nodo en cortocircuito o sin capacidad, o si no se repite.
    Se arranca con un único cambio dando vueltas, que es el modo que se mantiene en un anillo."""
    lazo = _dentro_de_lazo(c)
    if not lazo:
        return None
    v: dict = {**dict.fromkeys(c.nodos, "X"), **entradas}
    for semilla in lazo:                                    # se fija un nodo y el resto se deduce; si con eso no basta, otro
        if all(v[n] in (0, 1) for n in c.nodos):
            break
        if v[semilla] == "X":
            v[semilla] = 0
        fijos = {n for n in c.nodos if v[n] in (0, 1)}
        for _ in c.nodos:
            for e in c.elementos:
                if e.salida in fijos or v[e.salida] != "X":
                    continue
                y, como = _etapa(e, v, v) if isinstance(e, Etapa) else _paso(e, v, v)
                if como == "ok" and y in (0, 1):
                    v[e.salida] = y
    if any(v[n] not in (0, 1) for n in c.nodos):
        return None
    cs = {n: capacidad(c, d, n).total for n in c.nodos}
    ahora, espera, vistos, hechos = Fraction(0), {}, {}, []
    for _ in range(64 * len(c.nodos)):
        for e in c.elementos:
            x = e.salida
            if isinstance(e, Etapa):
                y, como = _etapa(e, v, v)
                if como not in ("ok", "flotante"):
                    return None
                if y == v[x]:
                    espera.pop(x, None)
                elif x not in espera:
                    r = cuadros(e.pmos if y else e.nmos, v, "p" if y else "n") * resistencia(e, d, "p" if y else "n")
                    if not (r and cs[x]):
                        return None
                    espera[x] = (ahora + r * cs[x], y, r * cs[x])
            else:
                y, como = _paso(e, v, v)
                if como == "flotante":
                    espera.pop(x, None)
                    continue
                if como != "ok" or y not in (0, 1):
                    return None
                if y == v[x]:
                    espera.pop(x, None)
                elif x not in espera:
                    r = _resistencia_paso(e, d)
                    if not (r and cs[x]):
                        return None
                    espera[x] = (ahora + r * cs[x], y, r * cs[x])
        if not espera:
            return None
        clave = (tuple(v[n] for n in c.nodos), tuple(sorted((n, t - ahora, y) for n, (t, y, _r) in espera.items())))
        if clave in vistos:
            desde, k, valores = vistos[clave]
            return Oscilacion(ahora - desde, valores, tuple((t - desde, n, y, r) for t, n, y, r in hechos[k:]))
        vistos[clave] = (ahora, len(hechos), {n: v[n] for n in c.nodos})
        ahora = min(t for t, _y, _r in espera.values())
        for n in [n for n, (t, _y, _r) in espera.items() if t == ahora]:
            _t, v[n], tarda = espera.pop(n)
            hechos.append((ahora, n, v[n], tarda))
    return None


# --------------------------------------------------------------------------- consumo

@dataclass(frozen=True)
class Gasto:
    nodo: str
    subidas: int
    c: Fraction
    potencia: Fraction


def consumo(c: Circuito, d: Datos, secuencia: list[dict[str, int]], f: Fraction, capacidades: dict[str, Fraction] | None = None) -> tuple[Gasto, ...]:
    """Potencia dinámica de cada nodo si la secuencia entera se repite ``f`` veces por segundo: ``C·V_DD²`` por subida."""
    cs = capacidades or {n: capacidad(c, d, n).total for n in c.nodos}
    v = evaluar(c, secuencia[0]).valores
    subidas = dict.fromkeys(c.nodos, 0)
    n = len(secuencia)
    for k in range(2 * n):                                  # la primera vuelta solo la pone en marcha
        w = evaluar(c, secuencia[(k + 1) % n], v).valores
        if k >= n:
            for x in c.nodos:
                subidas[x] += v[x] == 0 and w[x] == 1
        v = w
    return tuple(Gasto(x, k, cs[x], k * cs[x] * d.vdd**2 * f) for x, k in subidas.items() if k)


def peor_consumo(c: Circuito, d: Datos, f: Fraction) -> tuple[Fraction, int, int]:
    """La pareja de vectores que más gasta si las entradas van y vienen entre ellos ``f`` veces por segundo."""
    cs = {n: capacidad(c, d, n).total for n in c.nodos}
    mejor = (Fraction(-1), 0, 0)
    n = 1 << len(c.entradas)
    for i in range(n):
        for j in range(i + 1, n):
            p = sum((g.potencia for g in consumo(c, d, [c.vector(i), c.vector(j)], f, cs)), Fraction(0))
            if p > mejor[0]:
                mejor = (p, i, j)
    return mejor


# --------------------------------------------------------------------------- dimensionar

@dataclass(frozen=True)
class Medidas:
    serie_n: Fraction                                       # la red en su peor caso, en transistores iguales
    serie_p: Fraction
    wp: Fraction                                            # con el W_N que hay, el W_P que iguala la peor subida con la peor bajada
    como_inversor: tuple[Fraction, Fraction]                # W_N y W_P para que resista como un inversor equilibrado de W_N


def dimensionar(c: Circuito, d: Datos, nodo: str) -> Medidas | None:
    """``None`` si el nodo no es una etapa o alguna de sus redes no conduce nunca."""
    e = next((e for e in c.elementos if e.salida == nodo), None)
    if not isinstance(e, Etapa):
        return None
    filas = [r.valores for r in tabla(c)]
    n, p = (max((q for v in filas if (q := cuadros(r, v, t)) is not None), default=None) for t, r in (("n", e.nmos), ("p", e.pmos)))
    if n is None or p is None:
        return None
    wn = medida(e, d, "wn")
    igual = wn * d.rsp * medida(e, d, "lp") / (d.rsn * medida(e, d, "ln"))
    return Medidas(n, p, igual * p / n, (n * wn, p * igual))


def con_medidas(c: Circuito, nodo: str, **nuevas: Fraction) -> Circuito:
    return replace(c, elementos=tuple(replace(e, medidas=tuple({**dict(e.medidas), **nuevas}.items())) if e.salida == nodo else e for e in c.elementos))


# --------------------------------------------------------------------------- de una función a transistores

def factoriza(productos: list[frozenset[str]]) -> Red:
    """Una suma de productos como red (producto en serie, suma en paralelo), sacando factor común para gastar menos."""
    memoria: dict[frozenset, Red] = {}

    def hoja(p: frozenset[str]) -> Red:
        return ("g", next(iter(p))) if len(p) == 1 else ("s", tuple(("g", x) for x in sorted(p)))

    def hazlo(ts: frozenset[frozenset[str]]) -> Red:
        if ts in memoria:
            return memoria[ts]
        cuenta: dict[str, int] = {}
        for p in ts:
            for x in p:
                cuenta[x] = cuenta.get(x, 0) + 1
        opciones = [plana(("p", tuple(hoja(p) for p in sorted(ts, key=sorted))))]
        tope = max(cuenta.values(), default=0)
        for x in sorted(k for k, v in cuenta.items() if v == tope and v > 1)[:4]:
            con = frozenset(p - {x} for p in ts if x in p)
            sin = frozenset(p for p in ts if x not in p)
            trozo = ("g", x) if frozenset() in con else plana(("s", (("g", x), hazlo(con))))
            opciones.append(plana(("p", (trozo, hazlo(sin)))) if sin else trozo)
        memoria[ts] = min(opciones, key=lambda r: sum(1 for _ in hojas(r)))
        return memoria[ts]
    return hazlo(frozenset(productos))


@dataclass(frozen=True)
class AnalisisLazoPaso:
    """Resultado de DG-10: análisis de un lazo CMOS con transistores de paso / puertas de transmisión."""

    nodos_lazo: tuple[str, ...]
    pasos_en_lazo: tuple[str, ...]
    comportamiento: str  # "oscila" | "biestable" | "fijo" | "degradado" | "abierto" | "corto" | "indeterminado"
    periodo: Fraction | None
    estados_estables: tuple[dict[str, int | str], ...]
    caida_umbral: tuple[str, ...]
    avisos: tuple[str, ...]


def analizar_lazo_paso(c: Circuito, d: Datos, entradas: dict[str, int]) -> AnalisisLazoPaso:
    """Analiza un lazo con transistores de paso o puertas de transmisión (DG-10).

    Clasifica con precisión el régimen del lazo:
    - ``oscila``: oscilador en anillo con periodo exacto (``oscila(c, d, entradas)``).
    - ``biestable``: dos estados estables distintos (cerrojo/latch con memoria).
    - ``fijo``: un único punto fijo estable.
    - ``degradado``: nivel débil por caída de umbral (``V_DD - V_th`` en NMOS o ``|V_th|`` en PMOS).
    - ``abierto`` / ``corto`` / ``indeterminado``: fallo cerrado explícito.
    """
    lazo = tuple(_dentro_de_lazo(c))
    pasos_lazo = tuple(e.salida for e in c.elementos if isinstance(e, Paso) and e.salida in lazo)
    if not lazo:
        return AnalisisLazoPaso((), (), "fijo", None, (dict(evaluar(c, entradas).valores),), (), (_m("dl.red_cmos.t01"),))

    osc = oscila(c, d, entradas)
    if osc is not None:
        return AnalisisLazoPaso(lazo, pasos_lazo, "oscila", osc.periodo, (), (), ())

    # Probar semillas 0 y 1 en el primer nodo del lazo para detectar biestabilidad (latch), degradación o bloqueo
    estables: list[dict[str, int | str]] = []
    caidas: list[str] = []
    avisos: list[str] = []
    hay_corto = False
    hay_abierto = False
    for semilla in (0, 1):
        antes = {n: semilla for n in lazo}
        est = evaluar(c, entradas, antes=antes)
        for p in pasos_lazo:
            st = est.estados.get(p, "")
            if st == "debil1":
                msg = _m("dl.red_cmos.t02", p0=str(p))
                if msg not in caidas:
                    caidas.append(msg)
            elif st == "debil0":
                msg = _m("dl.red_cmos.t03", p0=str(p))
                if msg not in caidas:
                    caidas.append(msg)
            elif st == "flotante":
                hay_abierto = True
        if any(est.estados.get(n) == "corto" for n in lazo):
            hay_corto = True
        if est.estable and all(est.valores.get(n) in (0, 1) for n in lazo):
            snap = {n: est.valores[n] for n in c.nodos}
            if snap not in estables:
                estables.append(snap)

    if hay_corto:
        avisos.append(_m("dl.red_cmos.t04"))
        return AnalisisLazoPaso(lazo, pasos_lazo, "corto", None, (), tuple(caidas), tuple(avisos))
    if caidas:
        avisos.append(_m("dl.red_cmos.t05"))
        return AnalisisLazoPaso(lazo, pasos_lazo, "degradado", None, tuple(estables), tuple(caidas), tuple(avisos))
    if hay_abierto:
        avisos.append(_m("dl.red_cmos.t06"))
        return AnalisisLazoPaso(lazo, pasos_lazo, "abierto", None, tuple(estables), (), tuple(avisos))
    if len(estables) >= 2:
        avisos.append(_m("dl.red_cmos.t07"))
        return AnalisisLazoPaso(lazo, pasos_lazo, "biestable", None, tuple(estables), (), tuple(avisos))
    if len(estables) == 1:
        return AnalisisLazoPaso(lazo, pasos_lazo, "fijo", None, tuple(estables), (), ())
    avisos.append(_m("dl.red_cmos.t08"))
    return AnalisisLazoPaso(lazo, pasos_lazo, "indeterminado", None, (), (), tuple(avisos))


__all__ = ["AnalisisLazoPaso", "Capacidad", "Circuito", "Datos", "Estado", "Etapa", "Gasto", "Medidas", "Oscilacion", "Paso", "Salto", "Transicion", "analizar_lazo_paso", "area", "camino", "capacidad", "con_medidas", "conduce", "consumo", "cuadros",
           "dimensionar", "dual", "evaluar", "factoriza", "hojas", "medida", "oscila", "peor_consumo", "peor_retardo", "plana", "resistencia", "retardo", "tabla"]
