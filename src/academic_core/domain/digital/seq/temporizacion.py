# SPDX-License-Identifier: MIT
"""Temporización de circuitos síncronos de un solo reloj (§8.4, disciplina dinámica de 6.004).

Red: entradas, salidas, componentes y conexiones origen → destino. Un componente es un
**registro** (tcd, tpd, ts, th; ``reloj`` = desfase de su flanco respecto al nominal, en
las mismas unidades) o un bloque **combinacional** (tcd, tpd). Tiempos exactos (``Decimal``).
La parte combinacional tiene que ser acíclica (todo bucle pasa por un registro).

Para cada par fuente → destino (fuente = entrada o salida Q de un registro; destino =
entrada D de un registro o salida) se calculan el camino combinacional **más largo** (suma
de tpd) y el **más corto** (suma de tcd) por programación dinámica en orden topológico.

- **Setup** (registro → registro): T ≥ reloj_o + tpd_o + L + ts_d − reloj_d.
- **Hold** (registro → registro): reloj_o + tcd_o + S ≥ th_d + reloj_d.
- **Periodo mínimo** = el mayor de los setup; si algún hold falla **no hay periodo** que
  valga (``None`` con el motivo), porque el hold no depende del periodo.
- **Entradas** (requisito sobre quien las genera, respecto al flanco nominal):
  setup = máx(L + ts_d − reloj_d), hold = máx(th_d + reloj_d − S); el máximo de todas
  (``setup_entrada``, ``hold_entrada``) y el de **cada entrada** (``setup_por_entrada``,
  ``hold_por_entrada``): la entrada tiene que estar estable desde ``setup`` antes del flanco
  hasta ``hold`` después de él.
- **Salidas**: tpd = máx(reloj_o + tpd_o + L), tcd = mín(reloj_o + tcd_o + S) desde
  registros; los caminos entrada → salida se dan aparte (combinacionales).
- :func:`tcd_minimo`: el menor tcd de un componente con el que se cumplen todos los hold.
- :func:`desfase_tolerable`: el desfase de reloj de peor caso que admiten el setup (con un
  periodo dado) y el hold.
- :func:`con_desfase`: el problema inverso, con el desfase como dato: periodo mínimo por el
  setup y comprobación del hold, con t_skew en cada camino entre registros **distintos** (un
  registro que se realimenta recibe su propio flanco: ahí no hay desfase).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.errors import ValidationError

_INF = Decimal("Infinity")


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_TIMING: {msg}")


def _t(x, que: str, negativo: bool = False) -> Decimal:
    if isinstance(x, bool) or not isinstance(x, (int, str, Decimal)):
        raise _bad(f"{que} tiene que ser exacto (entero, Decimal o texto), no {x!r}")
    try:
        d = Decimal(str(x).strip())
    except ArithmeticError:
        raise _bad(f"{que} «{x}» no es un número") from None
    if not d.is_finite() or (d < 0 and not negativo):
        raise _bad(f"{que} tiene que ser finito" + ("" if negativo else " y ≥ 0"))
    return d


@dataclass(frozen=True)
class Componente:
    nombre: str
    tipo: str            # "reg" o "comb"
    tcd: Decimal
    tpd: Decimal
    ts: Decimal | None = None
    th: Decimal | None = None
    reloj: Decimal = Decimal(0)


def registro(nombre, tcd, tpd, ts, th, reloj=0) -> Componente:
    c = Componente(str(nombre), "reg", _t(tcd, f"tcd de {nombre}"), _t(tpd, f"tpd de {nombre}"),
                   _t(ts, f"ts de {nombre}"), _t(th, f"th de {nombre}", True),
                   _t(reloj, f"desfase de {nombre}", True))
    if c.tcd > c.tpd:
        raise _bad(f"{nombre}: tcd > tpd")
    return c


def combinacional(nombre, tcd, tpd) -> Componente:
    c = Componente(str(nombre), "comb", _t(tcd, f"tcd de {nombre}"), _t(tpd, f"tpd de {nombre}"))
    if c.tcd > c.tpd:
        raise _bad(f"{nombre}: tcd > tpd")
    return c


@dataclass
class Red:
    componentes: dict
    entradas: tuple
    salidas: tuple
    preds: dict          # nodo → tupla de orígenes
    orden: tuple         # combinacionales en orden topológico


def crear_red(componentes: Iterable[Componente], entradas: Iterable[str], salidas: Iterable[str],
              conexiones: Iterable[tuple[str, str]]) -> Red:
    comps = {}
    for c in componentes:
        if c.nombre in comps:
            raise _bad(f"componente repetido «{c.nombre}»")
        comps[c.nombre] = c
    ent, sal = tuple(map(str, entradas)), tuple(map(str, salidas))
    todos = list(comps) + list(ent) + list(sal)
    if len(set(todos)) != len(todos):
        raise _bad("nombres repetidos entre componentes, entradas y salidas")
    preds: dict = {n: [] for n in list(comps) + list(sal)}
    for o, d in conexiones:
        if o not in comps and o not in ent:
            raise _bad(f"origen desconocido «{o}» (tiene que ser una entrada o un componente)")
        if d not in comps and d not in sal:
            raise _bad(f"destino desconocido «{d}» (tiene que ser un componente o una salida)")
        preds[d].append(o)
    for n, ps in preds.items():
        if not ps and (n in sal or comps[n].tipo == "reg" or comps[n].tipo == "comb"):
            raise _bad(f"«{n}» no tiene ninguna entrada conectada")
    # orden topológico de los combinacionales (Kahn); un bucle combinacional es un error
    combs = [n for n, c in comps.items() if c.tipo == "comb"]
    grado = {n: sum(1 for p in preds[n] if p in comps and comps[p].tipo == "comb") for n in combs}
    sucs: dict = {n: [] for n in combs}
    for n in combs:
        for p in preds[n]:
            if p in comps and comps[p].tipo == "comb":
                sucs[p].append(n)
    listos = [n for n in combs if grado[n] == 0]
    orden = []
    while listos:
        n = listos.pop(0)
        orden.append(n)
        for s in sucs[n]:
            grado[s] -= 1
            if grado[s] == 0:
                listos.append(s)
    if len(orden) != len(combs):
        resto = sorted(set(combs) - set(orden))
        raise _bad(f"bucle combinacional (sin registro) entre: {', '.join(resto)}")
    return Red(comps, ent, sal, {k: tuple(v) for k, v in preds.items()}, tuple(orden))


def _llegadas(red: Red, tcd: dict | None = None) -> dict:
    """destino → {fuente: (S, L)} con S/L el camino combinacional más corto/largo."""
    tcd = tcd or {}
    comps = red.componentes
    memo: dict = {}

    def de_origen(o):
        if o in red.entradas or comps[o].tipo == "reg":
            return {o: (Decimal(0), Decimal(0))}
        return memo[o]

    def juntar(ps, extra_s, extra_l):
        acc: dict = {}
        for p in ps:
            for f, (s, l) in de_origen(p).items():
                s2, l2 = s + extra_s, l + extra_l
                if f in acc:
                    acc[f] = (min(acc[f][0], s2), max(acc[f][1], l2))
                else:
                    acc[f] = (s2, l2)
        return acc

    for n in red.orden:
        c = comps[n]
        memo[n] = juntar(red.preds[n], tcd.get(n, c.tcd), c.tpd)
    out = {}
    for n, c in comps.items():
        if c.tipo == "reg":
            out[n] = juntar(red.preds[n], Decimal(0), Decimal(0))
    for n in red.salidas:
        out[n] = juntar(red.preds[n], Decimal(0), Decimal(0))
    return out


@dataclass
class Restriccion:
    origen: str
    destino: str
    valor: Decimal
    detalle: str


@dataclass
class Informe:
    periodo_minimo: Decimal | None
    motivo: str
    setup: list = field(default_factory=list)       # Restriccion (T ≥ valor)
    hold: list = field(default_factory=list)        # Restriccion (holgura, ≥ 0 si se cumple)
    hold_ok: bool = True
    setup_entrada: Decimal | None = None
    hold_entrada: Decimal | None = None
    tpd_salida: dict = field(default_factory=dict)
    tcd_salida: dict = field(default_factory=dict)
    combinacional: dict = field(default_factory=dict)   # (entrada, salida) → (tcd, tpd)
    critico: Restriccion | None = None
    setup_por_entrada: dict = field(default_factory=dict)   # entrada → estable antes del flanco
    hold_por_entrada: dict = field(default_factory=dict)    # entrada → estable tras el flanco


def analizar(red: Red, tcd: dict | None = None) -> Informe:
    tcd = dict(tcd or {})
    comps = red.componentes
    lleg = _llegadas(red, tcd)

    def tcd_de(c):
        return tcd.get(c.nombre, c.tcd)

    setup, hold = [], []
    for d, fuentes in lleg.items():
        if d not in comps:
            continue
        cd = comps[d]
        for f, (s, l) in fuentes.items():
            if f in red.entradas:
                continue
            co = comps[f]
            v = co.reloj + co.tpd + l + cd.ts - cd.reloj
            setup.append(Restriccion(f, d, v, f"{co.reloj} + {co.tpd} + {l} + {cd.ts} − {cd.reloj}"))
            hg = co.reloj + tcd_de(co) + s - cd.th - cd.reloj
            hold.append(Restriccion(f, d, hg, f"{co.reloj} + {tcd_de(co)} + {s} − {cd.th} − {cd.reloj}"))
    inf = Informe(None, "", setup, hold)
    inf.hold_ok = all(h.valor >= 0 for h in hold)
    malos = [h for h in hold if h.valor < 0]
    if malos:
        inf.motivo = ("ningún periodo vale: falla el hold en "
                      + ", ".join(f"{h.origen}→{h.destino} (holgura {h.valor})" for h in malos))
    elif not setup:
        inf.motivo = "no hay caminos entre registros"
    else:
        inf.critico = max(setup, key=lambda r: r.valor)
        inf.periodo_minimo = inf.critico.valor
        inf.motivo = f"camino crítico {inf.critico.origen}→{inf.critico.destino}"
    su, ho = [], []
    for d, fuentes in lleg.items():
        for f, (s, l) in fuentes.items():
            if f not in red.entradas:
                continue
            if d in comps:
                cd = comps[d]
                su.append(l + cd.ts - cd.reloj)
                ho.append(cd.th + cd.reloj - s)
                ps, ph = inf.setup_por_entrada, inf.hold_por_entrada
                ps[f] = max(ps.get(f, -_INF), su[-1])
                ph[f] = max(ph.get(f, -_INF), ho[-1])
            else:
                inf.combinacional[(f, d)] = (s, l)
    inf.setup_entrada = max(su) if su else None
    inf.hold_entrada = max(ho) if ho else None
    for o in red.salidas:
        tp, tc = [], []
        for f, (s, l) in lleg[o].items():
            if f in red.entradas:
                continue
            co = comps[f]
            tp.append(co.reloj + co.tpd + l)
            tc.append(co.reloj + tcd_de(co) + s)
        if tp:
            inf.tpd_salida[o] = max(tp)
            inf.tcd_salida[o] = min(tc)
    return inf


def tcd_minimo(red: Red, nombre: str) -> Decimal | None:
    """Menor tcd de ``nombre`` con el que se cumplen todos los hold registro → registro
    (el resto de tiempos como están). ``None`` si ningún valor basta (falla un hold que no
    pasa por el componente)."""
    if nombre not in red.componentes:
        raise _bad(f"componente desconocido «{nombre}»")
    total = sum((x.tpd + (x.th or 0) + abs(x.reloj) for x in red.componentes.values()), Decimal(0))
    M = total * 4 + 1
    h0 = analizar(red, {nombre: Decimal(0)}).hold
    hM = analizar(red, {nombre: M}).hold
    necesario = Decimal(0)
    for a, b in zip(h0, hM, strict=True):
        # holgura(x) = mín(sin_c, con_c + x) (lineal a trozos, no decreciente)
        if b.valor >= M - total * 2:          # todos los caminos pasan por el componente
            sin_c, con_c = _INF, b.valor - M
        else:
            sin_c = b.valor
            con_c = a.valor if a.valor < sin_c else _INF
        if sin_c < 0:
            return None
        if con_c < 0:
            necesario = max(necesario, -con_c)
    return necesario


@dataclass(frozen=True)
class Desfase:
    """Desfase de reloj (*skew*) tolerable en el peor caso, con el convenio de los libros
    (p. ej. Harris & Harris): el flanco de cualquier registro puede llegar hasta ``t_skew``
    antes o después que el de cualquier otro.

    - ``setup``: Tc − máx(tpcq + tpd + ts) (``None`` si no se da periodo o no hay caminos
      registro → registro); negativo si ni sin desfase se llega.
    - ``hold``: mín(tccq + tcd − th); negativo si ni sin desfase se cumple.
    - ``tolerable``: el menor de los dos (el que manda).
    """
    setup: Decimal | None
    hold: Decimal | None
    tolerable: Decimal | None


def desfase_tolerable(red: Red, periodo=None) -> Desfase:
    """Desfase de reloj máximo que admite la red (todos los registros con ``reloj`` = 0:
    aquí el desfase es la incógnita, no un dato). Con ``periodo``, también el límite de
    setup; sin él, solo el de hold."""
    if any(c.tipo == "reg" and c.reloj != 0 for c in red.componentes.values()):
        raise _bad("para calcular el desfase tolerable los registros tienen que tener reloj 0")
    inf = analizar(red)
    hold = min((h.valor for h in inf.hold), default=None)
    setup = None
    if periodo is not None and inf.setup:
        setup = _t(periodo, "periodo") - max(s.valor for s in inf.setup)
    vals = [v for v in (setup, hold) if v is not None]
    return Desfase(setup, hold, min(vals) if vals else None)


@dataclass(frozen=True)
class ConDesfase:
    """Análisis con un desfase de reloj dado (convenio de los libros: el flanco de cualquier
    registro puede llegar hasta ``desfase`` antes o después que el de cualquier otro).

    - ``periodo_minimo``: máx(tpd_o + L + ts_d + t_skew) sobre los caminos registro →
      registro, **solo por el setup** (``None`` si no hay caminos); el hold va aparte.
    - ``hold``: holguras tcd_o + S − th_d − t_skew (``Restriccion``); ``hold_ok`` si todas
      son ≥ 0.
    - En un camino de un registro a sí mismo no se suma t_skew (es el mismo flanco).
    """
    desfase: Decimal
    periodo_minimo: Decimal | None
    critico: Restriccion | None
    hold: tuple
    hold_ok: bool


def con_desfase(red: Red, desfase) -> ConDesfase:
    """Periodo mínimo (setup) y hold con un desfase de reloj ``desfase`` ≥ 0 entre registros
    distintos. Exige todos los registros con ``reloj`` = 0 (el desfase es el dato)."""
    if any(c.tipo == "reg" and c.reloj != 0 for c in red.componentes.values()):
        raise _bad("con desfase de reloj los registros tienen que tener reloj 0")
    sk = _t(desfase, "desfase")
    inf = analizar(red)

    def mas(r: Restriccion, signo: int) -> Restriccion:
        if r.origen == r.destino:
            return Restriccion(r.origen, r.destino, r.valor, r.detalle + " (mismo registro)")
        return Restriccion(r.origen, r.destino, r.valor + signo * sk,
                           f"{r.detalle} {'+' if signo > 0 else '−'} {sk}")

    setup = [mas(r, 1) for r in inf.setup]
    hold = tuple(mas(r, -1) for r in inf.hold)
    critico = max(setup, key=lambda r: r.valor) if setup else None
    return ConDesfase(sk, critico.valor if critico else None, critico, hold,
                      all(h.valor >= 0 for h in hold))
