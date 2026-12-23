# SPDX-License-Identifier: MIT
"""Biestables con relojes propios y entradas asíncronas, simulados por eventos (§8.2).

Sirve para lo que el modelo síncrono de ``circuito`` no ve: **contadores asíncronos** (de
rizado), donde el reloj de cada biestable es la salida de otro, y **puesta a cero
asíncrona** (CLR) o a uno (PRE) por una condición sobre los propios bits, con los **estados
transitorios** que eso produce.

Modelo (exacto, tiempos enteros o ``Decimal``):

- Cada biestable tiene tipo (D, T, JK, SR), reloj (``"CLK"`` o el nombre de otro biestable,
  con ``'`` final para su complemento), flanco activo (``asc``/``desc``), pines (expresiones
  sobre los nombres de los biestables; sin entradas externas), ``clr`` y ``pre``
  (expresiones activas a 1, o ``None``), retardo ``tpd`` reloj→Q (con ``tpd_sube``, ese es el
  de Q al pasar a 1 y ``tpd`` el de pasar a 0: t_PLH y t_PHL de las hojas de datos) y ``tpd_clr`` de la
  asíncrona→Q.
- El reloj ``CLK`` es una onda cuadrada que empieza en 0 y sube en ``periodo/2``,
  ``3·periodo/2``, … (así el primer flanco ascendente está en periodo/2).
- En un instante se aplican a la vez todos los cambios programados para él; después se miran
  los flancos que han producido y las asíncronas. Un flanco programa Q⁺ (con los pines
  evaluados **en ese instante**, antes del cambio) para t + tpd. Mientras una asíncrona está
  activa, los flancos de ese biestable se ignoran; al activarse programa Q = 0 (o 1) para
  t + tpd_clr, y desde ahí manda ella: un flanco de antes que quedara pendiente se pierde.
  CLR y PRE activas a la vez: error (``FORBIDDEN_INPUT``).
- Un cambio programado que ya no cambia nada se descarta.

Avisos (no cambian la simulación, que sigue siendo binaria):

- **Muestra sin asentar**: en un flanco de subida de CLK (el instante de muestreo) queda algún
  cambio de biestable pendiente o simultáneo; el código «asentado» de ese flanco es entonces
  un estado intermedio del rizado (``Simulacion.sin_asentar``). Es el límite de frecuencia
  del contador asíncrono: periodo/2 > n·tpd.
- **Pulso demasiado estrecho** (con ``ancho_minimo``): una asíncrona activa menos tiempo que
  ``ancho_minimo`` (el borrado de un contador de módulo N dura lo que tarda en borrar el
  primer bit, ~``tpd_clr``), o un pulso de un biestable usado como reloj de otro más corto
  que ``ancho_minimo``. En el circuito real el resultado de esos pulsos **no está
  garantizado** (puede borrar solo parte de los bits); aquí se aplica como si bastara y se
  marca en ``Simulacion.violaciones``.

Lectura conservadora (con ``ancho_minimo``; tampoco cambia la simulación): como el resultado
de un pulso estrecho no está garantizado, el biestable que lo recibe (en una asíncrona o en
su reloj) pasa a **incierto** desde el final del pulso, y también todo biestable que dependa
de un incierto (por su reloj, sus pines o sus asíncronas), a la vez y para el resto de la
simulación (no se recupera: es una cota, no un modelo del circuito). Con un semiperiodo de
CLK menor que el mínimo, los biestables de CLK son inciertos desde el primer flanco.
``Simulacion.inciertos`` da desde cuándo lo es cada uno y ``asentados_x`` las muestras con
``X`` en los bits inciertos en ese instante. Lo que queda sin ``X`` sí está garantizado
(bajo el modelo); lo que tiene ``X`` puede salir de cualquier manera.

Lectura **enumerada** (:func:`lecturas_posibles`): con el supuesto de que un pulso estrecho
actúa del todo o no actúa, simula todas las combinaciones coherentes y marca ``X`` solo lo
que de verdad cambia entre ellas. Es más ajustada que la conservadora y, bajo ese supuesto,
exacta; sin él (estados intermedios, metaestabilidad), la conservadora sigue siendo la cota.

Lo que **no** modela: setup/hold de los pines respecto al reloj y la metaestabilidad como
fenómeno (tiempo de resolución; se trata aparte con el MTBF de ``metaestabilidad``).
"""

from __future__ import annotations

import heapq
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.digital.boolean.expr import BoolExpr, evaluate, variables
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.mensajes import campo, con_detalle, detalle, registrar
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq import biestables as B
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

#: textos de los circuitos secuenciales asíncronos (DL-13 corte 20)
TEXTOS = {
    "asin.e.exacto": "{que} tiene que ser exacto (entero, Decimal o texto), no {x}",
    "asin.e.no_numero": "{que} «{x}» no es un número",
    "asin.e.no_negativo": "{que} tiene que ser finito y ≥ 0",
    "asin.e.expr": "{que}: {msg}",
    "asin.que.tpd": "tpd de {n}",
    "asin.que.tpd_clr": "tpd_clr de {n}",
    "asin.que.clr": "CLR de {n}",
    "asin.que.pre": "PRE de {n}",
    "asin.que.periodo": "periodo",
    "asin.que.ancho": "ancho mínimo",
    "asin.e.flanco": "flanco «{f}»: asc o desc",
    "asin.e.pines": "{n} ({tipo}) necesita exactamente los pines {lista}",
    "asin.e.inicial": "valor inicial de {n}: 0 o 1",
    "asin.e.n_biestables": "entre 1 y {n} biestables",
    "asin.e.nombres": "nombres de biestables repetidos o «CLK»",
    "asin.e.reloj": "reloj de {n}: «CLK» o un biestable (con ' para negarlo)",
    "asin.e.raros": "{n}.{que} usa nombres que no son biestables",
    "asin.e.periodo": "periodo > 0 y entre 0 y 4096 pulsos",
    "asin.e.ancho": "ancho mínimo > 0",
    "asin.e.clr_pre": "CLR y PRE de {n} activas a la vez en t = {t}",
    "asin.v.asincrona": "{a} de {n} activa solo {d} (desde t = {t}; mínimo {tw})",
    "asin.e.eventos": "más de {n} eventos (¿oscila?)",
    "asin.v.pulso": "pulso de {n} de {d} (desde t = {t}) usado como reloj; mínimo {tw}",
    "asin.e.sr": "{n} (SR) con S = R = 1 en t = {t}",
    "asin.causa.flanco": "flanco de {r}",
    "asin.v.semiperiodo": "semiperiodo de CLK {m} menor que el ancho mínimo {tw}",
    "asin.e.todo_estrecho": "con el semiperiodo de CLK menor que el ancho mínimo todos los "
                            "flancos de CLK son estrechos: usa la lectura conservadora",
    "asin.e.caminos": "más de {n} simulaciones: demasiados pulsos estrechos",
    "asin.e.bits": "entre 1 y {n} bits",
    "asin.e.sentido": "sentido: asc o desc",
    "asin.e.modulo": "módulo entre 2 y {n}, solo contando hacia arriba",
}
registrar(TEXTOS)

MAX_BIESTABLES = 12
MAX_EVENTOS = 200_000


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_ASYNC_SEQ: {msg}"), msg)


def _prohibido(msg) -> DomainError:
    return con_detalle(DomainError(f"FORBIDDEN_INPUT: {msg}", code="AC-DOM-001"), msg)


def _t(x, que: str) -> Decimal:
    if isinstance(x, bool) or not isinstance(x, (int, str, Decimal)):
        raise _bad(_m("asin.e.exacto", que=que, x=_campo(x, repr)))
    try:
        d = Decimal(str(x).strip())
    except ArithmeticError:
        raise _bad(_m("asin.e.no_numero", que=que, x=_campo(x))) from None
    if not d.is_finite() or d < 0:
        raise _bad(_m("asin.e.no_negativo", que=que))
    return d


def _expr(x, que: str) -> BoolExpr | None:
    if x is None or isinstance(x, BoolExpr):
        return x
    try:
        return parse_expr(str(x))
    except ValidationError as exc:
        raise _bad(_m("asin.e.expr", que=que, msg=detalle(exc))) from None


@dataclass(frozen=True)
class BiestableA:
    nombre: str
    tipo: str
    reloj: str
    flanco: str
    pines: dict = field(hash=False)
    clr: BoolExpr | None = None
    pre: BoolExpr | None = None
    tpd: Decimal = Decimal(1)
    tpd_clr: Decimal = Decimal(1)
    inicial: int = 0
    tpd_sube: Decimal | None = None


def biestable(nombre: str, tipo: str, reloj: str, pines: Mapping[str, object] | None = None,
              flanco: str = "desc", clr=None, pre=None, tpd=1, tpd_clr=None, inicial: int = 0,
              tpd_sube=None) -> BiestableA:
    t = B.tipo_valido(tipo)
    if flanco not in B.FLANCOS:
        raise _bad(_m("asin.e.flanco", f=_campo(flanco)))
    pines = dict(pines or ({"T": "1"} if t == "T" else {}))
    if set(pines) != set(B.PINES[t]):
        raise _bad(_m("asin.e.pines", n=_campo(nombre), tipo=t, lista=", ".join(B.PINES[t])))
    if inicial not in (0, 1) or isinstance(inicial, bool):
        raise _bad(_m("asin.e.inicial", n=_campo(nombre)))
    tpd = _t(tpd, _m("asin.que.tpd", n=_campo(nombre)))
    return BiestableA(str(nombre), t, str(reloj), flanco,
                      {p: _expr(v, f"{nombre}.{p}") for p, v in pines.items()},
                      _expr(clr, _m("asin.que.clr", n=_campo(nombre))),
                      _expr(pre, _m("asin.que.pre", n=_campo(nombre))), tpd,
                      tpd if tpd_clr is None else _t(tpd_clr, _m("asin.que.tpd_clr", n=_campo(nombre))),
                      inicial, None if tpd_sube is None else _t(tpd_sube, _m("asin.que.tpd", n=_campo(nombre))))


@dataclass(frozen=True)
class Evento:
    t: Decimal
    nombre: str
    valor: int
    causa: str          # "flanco de CLK", "flanco de Q0'", "CLR", "PRE", "reloj"
    estado: str         # bits de los biestables tras aplicar todos los cambios del instante


@dataclass
class Simulacion:
    nombres: tuple
    eventos: list           # Evento, en orden de tiempo (incluye los del reloj)
    estados: list           # (t, código) tras cada instante con cambios en los biestables
    asentados: list         # código justo antes de cada flanco ascendente de CLK (y al final)
    transitorios: list      # (t, código, duración) de los estados que duran menos que periodo/2
    sin_asentar: list = field(default_factory=list)   # (t, código) muestras en mitad del rizado
    violaciones: list = field(default_factory=list)   # textos: pulsos más estrechos que el mínimo
    t_asentados: list = field(default_factory=list)   # instante de cada muestra de ``asentados``
    inciertos: dict = field(default_factory=dict)     # biestable → desde cuándo es incierto
    asentados_x: list = field(default_factory=list)   # ``asentados`` con X en los inciertos
    estrechos: list = field(default_factory=list)     # (t, clave) de cada pulso estrecho
    coherente: bool = True      # False si un pulso suprimido no resultó estrecho (ver abajo)


def simular(biestables: Iterable[BiestableA], periodo, pulsos: int, ancho_minimo=None,
            *, _suprimir: frozenset = frozenset()) -> Simulacion:
    """``_suprimir`` (lo usa :func:`lecturas_posibles`): claves de pulsos estrechos que en
    esta simulación **no actúan**. Clave ``("A", biestable, k)``: la k-ésima activación de
    una asíncrona del biestable; ``("C", biestable, k)``: su k-ésimo flanco activo de un
    reloj interno. Si un pulso suprimido no resulta estrecho, ``coherente`` es False."""
    bs = list(biestables)
    if not 1 <= len(bs) <= MAX_BIESTABLES:
        raise _bad(_m("asin.e.n_biestables", n=MAX_BIESTABLES))
    nombres = tuple(b.nombre for b in bs)
    if len(set(nombres)) != len(nombres) or "CLK" in nombres:
        raise _bad(_m("asin.e.nombres"))
    conocidos = set(nombres)
    for b in bs:
        if b.reloj.rstrip("'") not in conocidos | {"CLK"} or b.reloj.count("'") > 1:
            raise _bad(_m("asin.e.reloj", n=b.nombre))
        for que, e in list(b.pines.items()) + [("CLR", b.clr), ("PRE", b.pre)]:
            if e is not None and set(variables(e)) - conocidos:
                raise _bad(_m("asin.e.raros", n=b.nombre, que=que))
    periodo = _t(periodo, _m("asin.que.periodo"))
    if periodo <= 0 or isinstance(pulsos, bool) or not isinstance(pulsos, int) or not 0 <= pulsos <= 4096:
        raise _bad(_m("asin.e.periodo"))
    medio = periodo / 2
    tw = None if ancho_minimo is None else _t(ancho_minimo, _m("asin.que.ancho"))
    if tw is not None and tw <= 0:
        raise _bad(_m("asin.e.ancho"))
    relojes_internos = {b.reloj.rstrip("'") for b in bs} - {"CLK"}
    ultimo_cambio = {b.nombre: None for b in bs}
    desde_asinc: dict = {}
    tpd_asinc = {b.nombre: b.tpd_clr for b in bs}
    sin_asentar, violaciones = [], []
    golpes: list = []           # (t, biestable) que recibe un pulso estrecho
    estrechos: list = []        # (t, clave) de los pulsos estrechos (para la lectura enumerada)
    n_activacion = {b.nombre: 0 for b in bs}
    n_flanco = {b.nombre: 0 for b in bs}
    suprimida: dict = {b.nombre: None for b in bs}     # clave de la asíncrona suprimida activa
    flancos_internos: list = []                         # (t, clave, señal) flancos de relojes internos
    cambios_senal: dict = {}                            # señal interna → instantes de cambio
    val = {b.nombre: b.inicial for b in bs}
    val["CLK"] = 0
    fin = periodo * pulsos + medio
    cola: list = []
    seq = 0

    def programar(t, nombre, v, causa):
        nonlocal seq
        heapq.heappush(cola, (t, seq, nombre, v, causa))
        seq += 1

    for k in range(2 * pulsos):
        programar(medio + medio * k, "CLK", 1 - (k % 2), "reloj")

    def senal(nombre: str) -> int:
        return 1 - val[nombre[:-1]] if nombre.endswith("'") else val[nombre]

    def codigo() -> str:
        return "".join(str(val[n]) for n in nombres)

    eventos, estados, asentados, t_asentados = [], [(Decimal(0), codigo())], [], []
    activa = {b.nombre: None for b in bs}

    def mirar_asincronas(t):
        for b in bs:
            c = evaluate(b.clr, val) if b.clr is not None else 0
            p = evaluate(b.pre, val) if b.pre is not None else 0
            if c and p:
                raise _prohibido(_m("asin.e.clr_pre", n=b.nombre, t=campo(t)))
            nueva = "CLR" if c else "PRE" if p else None
            if nueva != activa[b.nombre]:
                vieja = activa[b.nombre]
                estrecho = bool(vieja and tw is not None and t - desde_asinc[b.nombre] < tw)
                if estrecho:
                    golpes.append((t, b.nombre))
                    violaciones.append(_m("asin.v.asincrona", a=vieja, n=b.nombre,
                                          d=campo(t - desde_asinc[b.nombre]),
                                          t=campo(desde_asinc[b.nombre]), tw=campo(tw)))
                    estrechos.append((desde_asinc[b.nombre],
                                      ("A", b.nombre, n_activacion[b.nombre])))
                suprimida[b.nombre] = None
                desde_asinc[b.nombre] = t
                activa[b.nombre] = nueva
                if nueva:
                    n_activacion[b.nombre] += 1
                    clave = ("A", b.nombre, n_activacion[b.nombre])
                    if clave in _suprimir:
                        suprimida[b.nombre] = clave     # el pulso no actúa (si es estrecho)
                    else:
                        programar(t + b.tpd_clr, b.nombre, 0 if nueva == "CLR" else 1, nueva)

    mirar_asincronas(Decimal(0))
    n = 0
    while cola:
        t = cola[0][0]
        if t > fin:
            break
        lote = []
        while cola and cola[0][0] == t:
            lote.append(heapq.heappop(cola))
        n += len(lote)
        if n > MAX_EVENTOS:
            raise _bad(_m("asin.e.eventos", n=MAX_EVENTOS))
        if any(x[2] == "CLK" and x[3] == 1 for x in lote):
            asentados.append(codigo())
            t_asentados.append(t)
            if any(x[2] != "CLK" for x in lote) or any(x[2] != "CLK" for x in cola):
                sin_asentar.append((t, codigo()))
        antes = {s: senal(s) for s in [b.reloj for b in bs]}
        entradas = {b.nombre: {p: evaluate(e, val) for p, e in b.pines.items()} for b in bs}
        cambios = []
        for _, _, nombre, v, causa in lote:
            if nombre != "CLK" and causa in ("CLR", "PRE") and activa[nombre] != causa:
                continue    # la asíncrona se soltó antes de actuar
            if nombre != "CLK" and causa not in ("CLR", "PRE") and activa[nombre] and suprimida[nombre] is None \
                    and t >= desde_asinc[nombre] + tpd_asinc[nombre]:
                continue    # un flanco de antes no puede con la asíncrona que ya manda
            if val[nombre] != v:
                if nombre in relojes_internos and tw is not None:
                    u = ultimo_cambio[nombre]
                    if u is not None and t - u < tw:
                        golpes += [(t, b.nombre) for b in bs if b.reloj.rstrip("'") == nombre]
                        violaciones.append(_m("asin.v.pulso", n=nombre, d=campo(t - u), t=campo(u),
                                              tw=campo(tw)))
                if nombre != "CLK":
                    ultimo_cambio[nombre] = t
                    cambios_senal.setdefault(nombre, []).append(t)
                val[nombre] = v
                cambios.append((nombre, v, causa))
        if not cambios:
            continue
        est = codigo()
        for nombre, v, causa in cambios:
            eventos.append(Evento(t, nombre, v, causa, est))
        if any(nm != "CLK" for nm, _, _ in cambios):
            estados.append((t, est))
        for b in bs:
            a, d = antes[b.reloj], senal(b.reloj)
            if (a, d) != ((0, 1) if b.flanco == "asc" else (1, 0)):
                continue
            if b.reloj != "CLK":
                n_flanco[b.nombre] += 1
                clave = ("C", b.nombre, n_flanco[b.nombre])
                if not (activa[b.nombre] and suprimida[b.nombre] is None):
                    flancos_internos.append((t, clave, b.reloj.rstrip("'")))
                if clave in _suprimir:
                    continue
            if activa[b.nombre] and suprimida[b.nombre] is None:
                continue
            qn = B.caracteristica(b.tipo, val[b.nombre] if b.nombre not in
                                  {c[0] for c in cambios} else _previo(b.nombre, cambios, val),
                                  entradas[b.nombre])
            if qn is None:
                raise _prohibido(_m("asin.e.sr", n=b.nombre, t=campo(t)))
            cuando = t + (b.tpd_sube if qn and b.tpd_sube is not None else b.tpd)
            if b.tpd_sube is not None:
                # un flanco posterior manda aunque su cambio llegue antes que uno pendiente
                cola[:] = [x for x in cola if x[2] != b.nombre or x[0] < cuando or x[4] in ("CLR", "PRE")]
                heapq.heapify(cola)
            programar(cuando, b.nombre, qn, _m("asin.causa.flanco", r=b.reloj))
        mirar_asincronas(t)
    asentados.append(codigo())
    t_asentados.append(fin)
    trans = []
    for (t0, c0), (t1, _) in zip(estados, estados[1:]):
        if t1 - t0 < medio:
            trans.append((t0, c0, t1 - t0))
    if tw is not None and medio < tw:
        violaciones.insert(0, _m("asin.v.semiperiodo", m=campo(medio), tw=campo(tw)))
        golpes += [(medio, b.nombre) for b in bs if b.reloj == "CLK" and pulsos]
    if tw is not None:
        for t, clave, sen in flancos_internos:
            if any(c != t and abs(c - t) < tw for c in cambios_senal.get(sen, ())):
                estrechos.append((t, clave))
    # coherente: todo pulso suprimido ha resultado estrecho en esta simulación (si no llegó a
    # ocurrir, o fue ancho, no está entre los estrechos)
    coherente = set(_suprimir) <= {c for _, c in estrechos}
    inciertos = _inciertos(bs, golpes)
    con_x = []
    for ts, c in zip(t_asentados, asentados, strict=True):
        con_x.append("".join("X" if nm in inciertos and inciertos[nm] < ts else ch
                             for nm, ch in zip(nombres, c, strict=True)))
    return Simulacion(nombres, eventos, estados, asentados, trans, sin_asentar, violaciones,
                      t_asentados, inciertos, con_x, sorted(estrechos), coherente)


MAX_CAMINOS = 512


@dataclass(frozen=True)
class Lecturas:
    """Resultado de :func:`lecturas_posibles`.

    - ``caminos``: secuencias de muestras («asentados») distintas que pueden salir.
    - ``asentados_x``: por muestra, el bit si vale lo mismo en todos los caminos y ``X`` si no.
    - ``simulaciones``: cuántas simulaciones hicieron falta.
    """
    nombres: tuple
    t_asentados: tuple
    caminos: tuple
    asentados_x: tuple
    simulaciones: int


def lecturas_posibles(biestables: Iterable[BiestableA], periodo, pulsos: int, ancho_minimo,
                      max_caminos: int = MAX_CAMINOS) -> Lecturas:
    """Lectura **enumerada** de los pulsos estrechos: más ajustada que la conservadora.

    Supuesto (declarado): un pulso más estrecho que ``ancho_minimo`` **actúa del todo o no
    actúa** (la asíncrona borra o pone ese biestable, o no; el flanco estrecho de un reloj
    interno lo hace cambiar, o no), sin quedar en un estado intermedio duradero; la
    metaestabilidad se trata aparte (MTBF). Se simulan todas las combinaciones coherentes
    (un pulso suprimido tiene que seguir siendo estrecho en esa simulación), ramificando en
    orden de tiempo; los caminos se juntan por sus muestras.

    No admite un semiperiodo de CLK menor que ``ancho_minimo`` (cada flanco sería estrecho).
    Con más de ``max_caminos`` simulaciones se rinde (``INVALID_ASYNC``).
    """
    bs = list(biestables)
    tw = _t(ancho_minimo, _m("asin.que.ancho"))
    if tw <= 0:
        raise _bad(_m("asin.e.ancho"))
    if _t(periodo, _m("asin.que.periodo")) / 2 < tw:
        raise _bad(_m("asin.e.todo_estrecho"))
    hojas: dict = {}
    n_sim = 0
    base = None

    def explorar(sup: frozenset, decididos: frozenset) -> None:
        nonlocal n_sim, base
        n_sim += 1
        if n_sim > max_caminos:
            raise _bad(_m("asin.e.caminos", n=max_caminos))
        sim = simular(bs, periodo, pulsos, tw, _suprimir=sup)
        if base is None:
            base = sim
        if not sim.coherente:
            return
        pendientes = [c for _, c in sim.estrechos if c not in decididos]
        if not pendientes:
            hojas.setdefault(tuple(sim.asentados), sup)
            return
        c = pendientes[0]
        explorar(sup, decididos | {c})
        explorar(sup | {c}, decididos | {c})

    explorar(frozenset(), frozenset())
    caminos = tuple(sorted(hojas))
    con_x = tuple("".join(col[0] if len(set(col)) == 1 else "X" for col in zip(*muestras, strict=True))
                  for muestras in zip(*caminos, strict=True))
    return Lecturas(base.nombres, tuple(base.t_asentados), caminos, con_x, n_sim)


def _inciertos(bs: list, golpes: list) -> dict:
    """Desde cuándo es incierto cada biestable: el primer pulso estrecho que recibe, o el
    momento en que lo es algo de lo que depende (reloj, pines, asíncronas). Punto fijo."""
    dep = {b.nombre: {b.reloj.rstrip("'")} - {"CLK"} for b in bs}
    for b in bs:
        for e in list(b.pines.values()) + [b.clr, b.pre]:
            if e is not None:
                dep[b.nombre] |= set(variables(e))
        dep[b.nombre].discard(b.nombre)
    desde: dict = {}
    for t, nm in golpes:
        if nm not in desde or t < desde[nm]:
            desde[nm] = t
    cambiado = True
    while cambiado:
        cambiado = False
        for b in bs:
            ts = [desde[d] for d in dep[b.nombre] if d in desde]
            if ts and (b.nombre not in desde or min(ts) < desde[b.nombre]):
                desde[b.nombre] = min(ts)
                cambiado = True
    return desde


def _previo(nombre, cambios, val) -> int:
    for nm, v, _ in cambios:
        if nm == nombre:
            return 1 - v
    return val[nombre]


def contador(n: int, sentido: str = "asc", modulo: int | None = None, tpd=1, tpd_clr=None
             ) -> list[BiestableA]:
    """Contador asíncrono de n biestables T (T = 1) por **flanco descendente**: Q0 lo mueve
    CLK; Qk lo mueve Q(k−1) si cuenta hacia arriba y Q(k−1)' si cuenta hacia abajo.

    Con ``modulo`` N (2 ≤ N < 2^n, solo hacia arriba) se añade la puesta a cero asíncrona
    al llegar a N: CLR = producto de los bits a 1 de N. El estado N aparece durante
    ``tpd_clr`` (el transitorio de los libros). Nombres ``Q{n-1} … Q0``.

    Los estados «asentados» de :func:`simular` se toman justo antes de cada flanco de
    subida de CLK, medio periodo después del de bajada: solo son la cuenta si el rizado
    (n·tpd) termina antes, es decir, periodo/2 > n·tpd. Si no, se muestra lo que hay en ese
    instante (un estado intermedio) y se anota en ``Simulacion.sin_asentar``.
    """
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_BIESTABLES:
        raise _bad(_m("asin.e.bits", n=MAX_BIESTABLES))
    if sentido not in ("asc", "desc"):
        raise _bad(_m("asin.e.sentido"))
    clr = None
    if modulo is not None:
        if sentido != "asc" or isinstance(modulo, bool) or not isinstance(modulo, int) \
                or not 2 <= modulo < (1 << n):
            raise _bad(_m("asin.e.modulo", n=(1 << n) - 1))
        unos = [f"Q{k}" for k in range(n) if modulo >> k & 1]
        clr = parse_expr(" ".join(unos)) if len(unos) > 1 else parse_expr(unos[0])
    out = []
    for k in range(n - 1, -1, -1):
        reloj = "CLK" if k == 0 else f"Q{k - 1}" + ("" if sentido == "asc" else "'")
        out.append(biestable(f"Q{k}", "T", reloj, {"T": "1"}, "desc", clr=clr, tpd=tpd,
                             tpd_clr=tpd_clr))
    return out
