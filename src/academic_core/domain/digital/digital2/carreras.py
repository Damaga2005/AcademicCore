# SPDX-License-Identifier: MIT
"""DL-5: riesgos de una transición de entradas por análisis lógico, sin elegir retardos.

Una transición cambia a la vez (en cualquier orden) un conjunto de entradas desde un estado
estable. Se responde, para cada red, cuántas veces **puede** cambiar y en qué valores puede
acabar, para **cualquier** retardo de las puertas. Tres análisis, cada uno con su alcance:

- **Carreras binarias** (``carreras``): exploración de todos los estados alcanzables en el
  modelo binario de retardos inerciales arbitrarios con varios ganadores (GMW): en cada paso
  cambia cualquier subconjunto no vacío de los elementos excitados (una puerta está excitada
  si su función no coincide con su salida; una entrada que cambia, hasta que llega a su valor
  final). Con ``modelo="puertas"`` solo las puertas retrasan (los cables son ideales: todas
  las ramas de una red ven lo mismo, como en los cronogramas de los ejercicios); con
  ``"puertas_y_cables"`` cada pin de entrada de cada puerta lleva además su propio retardo.
  El máximo de cambios es exacto **respecto a ese modelo** (búsqueda exhaustiva del grafo de
  estados, con tope ``MAX_ESTADOS``; si se supera, ``DomainError`` en vez de una respuesta
  parcial).
- **Simulación ternaria** (``ternario``, Eichelberger): A lleva a ``X`` las entradas que
  cambian y propaga hasta el punto fijo; B pone los valores finales. Es rápida y
  conservadora. Su relación con las carreras con cables (A = ``X`` exactamente en las redes
  que pueden moverse; B = el valor final cuando es único) es un resultado conocido de la
  literatura que aquí **no** se demuestra: las pruebas lo contrastan en circuitos generados.
- **Riesgo de función** (``cambios_de_funcion``): el máximo de cambios de la función lógica
  de una salida a lo largo de los órdenes en que pueden llegar las entradas (sin puertas con
  retardo). Si la salida tiene un riesgo y la función también, el riesgo es **de función**
  (ninguna realización lo evita); si no, es **lógico** (lo introduce la realización).

Clasificación de una red (``Veredicto.tipo``): ``ninguno``; ``estático`` (acaba como empezó
y puede cambiar); ``dinámico`` (acaba distinto y puede cambiar 3 o más veces); ``carrera``
(puede acabar en valores distintos); ``oscilación`` (hay ciclos en el grafo de estados que la
cambian: número de cambios no acotado).

Alcance: puertas de ``valores.PUERTAS`` con valores 0/1 (el MUX2 es una puerta atómica sin
riesgos internos); un solo conductor por red; nada de tres estados.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations

from academic_core.domain.digital.digital2 import valores as V
from academic_core.domain.digital.digital2.motor import Circuito
from academic_core.domain.digital.mensajes import con_detalle as _con_detalle
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import palabra as _palabra
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.d2.carreras.w.plural": "s",
    "dd.d2.carreras.analisis_transiciones_no_admite": "{id}: el análisis de transiciones no admite {tipo} (tres "
                                                      "estados)",
    "dd.d2.carreras.red_tiene_varios_conductores": "la red {salida} tiene varios conductores",
    "dd.d2.carreras.no_entrada_circuito": "{que}: «{k}» no es una entrada del circuito ({v})",
    "dd.d2.carreras.tiene_valer_0_1": "{que}: {k} tiene que valer 0 o 1",
    "dd.d2.carreras.falta_valor": "{que}: falta el valor de {v}",
    "dd.d2.carreras.realimentacion_hace_falta_estado": "con realimentación hace falta un estado inicial 0/1 de {salida}",
    "dd.d2.carreras.estado_inicial_no_estable": "el estado inicial no es estable: {id} está excitada",
    "dd.d2.carreras.circuito_no_tiene_puertas": "el circuito no tiene puertas",
    "dd.d2.carreras.transicion_no_cambia_ninguna": "la transición no cambia ninguna entrada",
    "dd.d2.carreras.como_mucho_entradas_cambiando": "como mucho {max_cambian} entradas cambiando a la vez",
    "dd.d2.carreras.simulacion_ternaria_no_converge": "la simulación ternaria A no converge",
    "dd.d2.carreras.simulacion_ternaria_b_no": "la simulación ternaria B no converge",
    "dd.d2.carreras.riesgo_funcion_solo_calcula": "el riesgo de función solo se calcula sin realimentación",
    "dd.d2.carreras.red_no_existe": "la red {red_salida} no existe",
    "dd.d2.carreras.sin_riesgo_cambio_como": "{red}: sin riesgo ({inicial} → {fin}, {max_cambios} cambio{v} como mucho)",
    "dd.d2.carreras.puede_oscilar_cambios_no": "{red}: puede oscilar (cambios no acotados), finales posibles {v}",
    "dd.d2.carreras.carrera_critica_puede_acabar": "{red}: carrera crítica, puede acabar en {fin}",
    "dd.d2.carreras.riesgo_hasta_cambios_ejemplo": "{red}: riesgo {tipo} ({origen}) {inicial} → {fin}, hasta "
                                                   "{max_cambios} cambios; por ejemplo, si cambian en este orden: "
                                                   "{pasos}",
    "dd.d2.carreras.transicion_modelo_estados_explorados": "Transición {v} — modelo «{modelo}», {estados} estados "
                                                           "explorados",
    "dd.d2.carreras.modelo": "modelo «{modelo}» ({v})",
    "dd.d2.carreras.red_no_existe_2": "la red {r} no existe",
    "dd.d2.carreras.elementos_excitados_vez_tope": "{n} elementos excitados a la vez (tope {max_excitados})",
    "dd.d2.carreras.mas_estados": "más de {max_estados} estados",
    "dd.d2.carreras.modelo_2": "modelo «{modelo}» ({v})",
    "dd.d2.carreras.cota_transporte_solo_calcula": "la cota de transporte solo se calcula sin realimentación",
    "dd.d2.carreras.mas_estados_cota_transporte": "más de {max_estados} estados en la cota de transporte",
    "dd.d2.carreras.w.estatico": "estático",
    "dd.d2.carreras.w.dinamico": "dinámico",
    "dd.d2.carreras.w.funcion": "función",
    "dd.d2.carreras.w.logico": "lógico",
}
registrar(TEXTOS)

MODELOS_CARRERA = ("puertas", "puertas_y_cables")
MAX_ESTADOS = 200_000
MAX_EXCITADOS = 12          # 2^12 subconjuntos de ganadores por estado como mucho
MAX_CAMBIAN = 16


def _bad(msg: str) -> ValidationError:
    return _con_detalle(ValidationError(msg), msg)


@dataclass(frozen=True)
class _Elem:
    nombre: str
    clase: str                  # "entrada", "puerta", "cable"
    fuentes: tuple[int, ...]
    tipo: str | None = None     # tipo de puerta


@dataclass(frozen=True)
class _Red:
    entradas: tuple[str, ...]
    puertas: tuple                         # Puerta en orden topológico (o de id si hay ciclos)
    aciclico: bool


def _red(c: Circuito) -> _Red:
    por_salida: dict[str, object] = {}
    for p in c.puertas.values():
        if p.tipo not in V.PUERTAS:
            raise _bad(_m("dd.d2.carreras.analisis_transiciones_no_admite", id=_v(p.id), tipo=_v(p.tipo)))
        if p.salida in por_salida:
            raise _bad(_m("dd.d2.carreras.red_tiene_varios_conductores", salida=_v(p.salida)))
        por_salida[p.salida] = p
    entradas = tuple(sorted(r for r in c.redes if r not in por_salida))
    # Orden topológico (Kahn); si quedan puertas, hay realimentación.
    pend = {s: {e for e in p.entradas if e in por_salida} for s, p in por_salida.items()}
    orden, listos = [], sorted(s for s, d in pend.items() if not d)
    while listos:
        s = listos.pop(0)
        orden.append(por_salida[s])
        for t, d in pend.items():
            if s in d:
                d.discard(s)
                if not d and t not in {x.salida for x in orden} and t not in listos:
                    listos.append(t)
        listos.sort()
    aciclico = len(orden) == len(por_salida)
    if not aciclico:
        orden = sorted(por_salida.values(), key=lambda p: p.id)
    return _Red(entradas, tuple(orden), aciclico)


def _binario(m: Mapping[str, str], entradas: Sequence[str], que: str) -> dict[str, str]:
    m = {k: V.valor(v) for k, v in dict(m).items()}
    for k, v in m.items():
        if k not in entradas:
            raise _bad(_m("dd.d2.carreras.no_entrada_circuito", que=_palabra(que), k=_v(k), v=_v(', '.join(entradas))))
        if v not in "01":
            raise _bad(_m("dd.d2.carreras.tiene_valer_0_1", que=_palabra(que), k=_v(k)))
    falta = [e for e in entradas if e not in m]
    if falta:
        raise _bad(_m("dd.d2.carreras.falta_valor", que=_palabra(que), v=_v(', '.join(falta))))
    return m


def _evaluar(red: _Red, ins: Mapping[str, str]) -> dict[str, str]:
    v = dict(ins)
    for p in red.puertas:
        v[p.salida] = V.puerta(p.tipo, [v[e] for e in p.entradas])
    return v


def _estado_inicial(c: Circuito, red: _Red, desde: Mapping[str, str]) -> dict[str, str]:
    if red.aciclico:
        return _evaluar(red, desde)
    v = dict(desde)
    for p in red.puertas:
        x = c.redes[p.salida]
        if x not in "01":
            raise _bad(_m("dd.d2.carreras.realimentacion_hace_falta_estado", salida=_v(p.salida)))
        v[p.salida] = x
    for p in red.puertas:
        if V.puerta(p.tipo, [v[e] for e in p.entradas]) != v[p.salida]:
            raise _bad(_m("dd.d2.carreras.estado_inicial_no_estable", id=_v(p.id)))
    return v


def _preparar(c: Circuito, desde, hasta):
    red = _red(c)
    if not red.puertas:
        raise _bad(_m("dd.d2.carreras.circuito_no_tiene_puertas"))
    a = _binario(desde, red.entradas, "desde")
    b = _binario(hasta, red.entradas, "hasta")
    cambian = tuple(e for e in red.entradas if a[e] != b[e])
    if not cambian:
        raise _bad(_m("dd.d2.carreras.transicion_no_cambia_ninguna"))
    if len(cambian) > MAX_CAMBIAN:
        raise _bad(_m("dd.d2.carreras.como_mucho_entradas_cambiando", max_cambian=_v(MAX_CAMBIAN)))
    return red, a, b, cambian


# ------------------------------------------------------------------- simulación ternaria

def _lub(x: str, y: str) -> str:
    return x if x == y else "X"


def ternario(c: Circuito, desde, hasta) -> tuple[dict[str, str], dict[str, str]]:
    """Resultados de los algoritmos A y B de Eichelberger (red → ``0``/``1``/``X``)."""
    red, a, b, cambian = _preparar(c, desde, hasta)
    s = _estado_inicial(c, red, a)
    for e in cambian:
        s[e] = "X"
    tope = 4 * len(s) + 8
    for _ in range(tope):                         # A: solo se sube hacia X
        cambio = False
        for p in red.puertas:
            n = _lub(s[p.salida], V.puerta(p.tipo, [s[e] for e in p.entradas]))
            if n != s[p.salida]:
                s[p.salida], cambio = n, True
        if not cambio:
            break
    else:
        raise _err(DomainError, "NO_CONVERGE", _m("dd.d2.carreras.simulacion_ternaria_no_converge"), code='AC-DOM-001')
    ra = dict(s)
    for e in cambian:
        s[e] = b[e]
    for _ in range(tope):                         # B: Jacobi desde el resultado de A
        n = {p.salida: V.puerta(p.tipo, [s[e] for e in p.entradas]) for p in red.puertas}
        if all(n[k] == s[k] for k in n):
            break
        s.update(n)
    else:
        raise _err(DomainError, "NO_CONVERGE", _m("dd.d2.carreras.simulacion_ternaria_b_no"), code='AC-DOM-001')
    return ra, dict(s)


# ----------------------------------------------------------------------- riesgo de función

def cambios_de_funcion(c: Circuito, red_salida: str, desde, hasta) -> int:
    """Máximo de cambios de la función de ``red_salida`` cuando las entradas que cambian lo
    hacen de una en una, en cualquier orden (solo circuitos sin realimentación)."""
    red, a, b, cambian = _preparar(c, desde, hasta)
    if not red.aciclico:
        raise _bad(_m("dd.d2.carreras.riesgo_funcion_solo_calcula"))
    if red_salida not in c.redes:
        raise _bad(_m("dd.d2.carreras.red_no_existe", red_salida=_v(red_salida)))
    k = len(cambian)

    def f(mask: int) -> str:
        ins = dict(a)
        for i, e in enumerate(cambian):
            if mask >> i & 1:
                ins[e] = b[e]
        return _evaluar(red, ins)[red_salida]

    val = [f(m) for m in range(1 << k)]
    mejor = [0] * (1 << k)
    for m in range(1, 1 << k):
        mejor[m] = max(mejor[m ^ (1 << i)] + (val[m] != val[m ^ (1 << i)])
                       for i in range(k) if m >> i & 1)
    return mejor[-1]


# ------------------------------------------------------------------------- carreras (GMW)

_NOMBRES = {"estático": "dd.d2.carreras.w.estatico", "dinámico": "dd.d2.carreras.w.dinamico",
            "función": "dd.d2.carreras.w.funcion", "lógico": "dd.d2.carreras.w.logico"}


def nombre(clase: str | None):
    """Una clase de riesgo («estático», «dinámico») o su origen («función», «lógico») para
    mostrarla: con plantilla, para que se traduzca (el dato sigue siendo la palabra)."""
    return _m(_NOMBRES[clase]) if clase in _NOMBRES else _v(clase)


@dataclass(frozen=True)
class Veredicto:
    red: str
    inicial: str
    finales: tuple[str, ...]
    max_cambios: int | None              # None: no acotado (oscilación)
    tipo: str                            # ninguno, estático, dinámico, carrera, oscilación
    origen: str | None                   # "función" o "lógico" (solo estático/dinámico)
    testigo: tuple[tuple[str, ...], ...]  # pasos (elementos que cambian) que lo producen

    def texto(self) -> str:
        fin = "/".join(self.finales)
        if self.tipo == "ninguno":
            return (_m("dd.d2.carreras.sin_riesgo_cambio_como", red=_v(self.red), inicial=_v(self.inicial), fin=_v(fin),
                       max_cambios=_v(self.max_cambios),
                       v=_m("dd.d2.carreras.w.plural") if self.max_cambios != 1 else ""))
        if self.tipo == "oscilación":
            return _m("dd.d2.carreras.puede_oscilar_cambios_no", red=_v(self.red), v=_v(fin or '—'))
        if self.tipo == "carrera":
            return _m("dd.d2.carreras.carrera_critica_puede_acabar", red=_v(self.red), fin=_v(fin))
        pasos = " → ".join("{" + ", ".join(s) + "}" for s in self.testigo)
        return (_m("dd.d2.carreras.riesgo_hasta_cambios_ejemplo", red=_v(self.red), tipo=nombre(self.tipo),
                   origen=nombre(self.origen), inicial=_v(self.inicial), fin=_v(fin), max_cambios=_v(self.max_cambios),
                   pasos=_v(pasos)))


@dataclass(frozen=True)
class InformeTransicion:
    modelo: str
    desde: dict
    hasta: dict
    cambian: tuple[str, ...]
    estados: int
    veredictos: dict[str, Veredicto]

    def texto(self) -> str:
        cab = (_m("dd.d2.carreras.transicion_modelo_estados_explorados",
                  v=_v(', '.join(f'{e}: {self.desde[e]}→{self.hasta[e]}' for e in self.cambian)),
                  modelo=_palabra(self.modelo), estados=_v(self.estados)))
        return _lineas([cab, *(v.texto() for v in self.veredictos.values())])


def _elementos(red: _Red, modelo: str):
    elems: list[_Elem] = []
    idx: dict[str, int] = {}
    for e in red.entradas:
        idx[e] = len(elems)
        elems.append(_Elem(e, "entrada", ()))
    for p in red.puertas:
        idx[p.salida] = len(elems)
        elems.append(_Elem(p.id, "puerta", (), p.tipo))
    final = list(elems)
    for p in red.puertas:
        if modelo == "puertas":
            fs = tuple(idx[e] for e in p.entradas)
        else:
            fs = []
            for k, e in enumerate(p.entradas):
                fs.append(len(final))
                final.append(_Elem(f"{p.id}.{k}", "cable", (idx[e],)))
            fs = tuple(fs)
        final[idx[p.salida]] = _Elem(p.id, "puerta", fs, p.tipo)
    return final, idx


def _sccs(n: int, succ: list[list[int]]) -> list[int]:
    """Componente fuertemente conexa de cada nodo (Tarjan iterativo)."""
    index, low, comp = [-1] * n, [0] * n, [-1] * n
    pila, en_pila, k, ncomp = [], [False] * n, 0, 0
    for raiz in range(n):
        if index[raiz] != -1:
            continue
        trabajo = [(raiz, 0)]
        while trabajo:
            v, i = trabajo.pop()
            if i == 0:
                index[v] = low[v] = k
                k += 1
                pila.append(v)
                en_pila[v] = True
            if i < len(succ[v]):
                trabajo.append((v, i + 1))
                w = succ[v][i]
                if index[w] == -1:
                    trabajo.append((w, 0))
                elif en_pila[w]:
                    low[v] = min(low[v], index[w])
                continue
            if low[v] == index[v]:
                while True:
                    w = pila.pop()
                    en_pila[w] = False
                    comp[w] = ncomp
                    if w == v:
                        break
                ncomp += 1
            if trabajo:
                u = trabajo[-1][0]
                low[u] = min(low[u], low[v])
    return comp


def carreras(c: Circuito, desde, hasta, modelo: str = "puertas",
             redes: Sequence[str] | None = None) -> InformeTransicion:
    if modelo not in MODELOS_CARRERA:
        raise _bad(_m("dd.d2.carreras.modelo", modelo=_v(modelo), v=_v(', '.join(MODELOS_CARRERA))))
    red, a, b, cambian = _preparar(c, desde, hasta)
    redes = tuple(redes) if redes is not None else tuple(p.salida for p in red.puertas)
    for r in redes:
        if r not in c.redes:
            raise _bad(_m("dd.d2.carreras.red_no_existe_2", r=_v(r)))
    elems, idx = _elementos(red, modelo)
    v0 = _estado_inicial(c, red, a)
    inicial = [v0[e.nombre] if e.clase == "entrada" else None for e in elems]
    for i, e in enumerate(elems):
        if e.clase == "puerta":
            inicial[i] = v0[red.puertas[i - len(red.entradas)].salida]
    for i, e in enumerate(elems):
        if e.clase == "cable":
            inicial[i] = inicial[e.fuentes[0]]
    meta = [b[e.nombre] if e.clase == "entrada" else None for e in elems]

    def objetivo(s, i):
        e = elems[i]
        if e.clase == "entrada":
            return meta[i]
        if e.clase == "cable":
            return s[e.fuentes[0]]
        return V.puerta(e.tipo, [s[j] for j in e.fuentes])

    s0 = tuple(inicial)
    ids = {s0: 0}
    estados = [s0]
    succ: list[list[int]] = []
    pasos: list[list[tuple[int, ...]]] = []
    k = 0
    while k < len(estados):
        s = estados[k]
        exc = [i for i in range(len(elems)) if objetivo(s, i) != s[i]]
        if len(exc) > MAX_EXCITADOS:
            raise _err(DomainError, "STATE_LIMIT",
                       _m("dd.d2.carreras.elementos_excitados_vez_tope", n=_v(len(exc)),
                          max_excitados=_v(MAX_EXCITADOS)),
                       code='AC-DOM-001')
        out, ps = [], []
        for r in range(1, len(exc) + 1):
            for gan in combinations(exc, r):
                t = list(s)
                for i in gan:
                    t[i] = "1" if s[i] == "0" else "0"
                t = tuple(t)
                if t not in ids:
                    if len(estados) >= MAX_ESTADOS:
                        raise _err(DomainError, "STATE_LIMIT",
                                   _m("dd.d2.carreras.mas_estados", max_estados=_v(MAX_ESTADOS)), code='AC-DOM-001')
                    ids[t] = len(estados)
                    estados.append(t)
                out.append(ids[t])
                ps.append(gan)
        succ.append(out)
        pasos.append(ps)
        k += 1
    n = len(estados)
    comp = _sccs(n, succ)
    sumideros = [i for i in range(n) if not succ[i]]
    funcion_ok = red.aciclico

    veredictos = {}
    for r in redes:
        j = idx[r]
        ini = s0[j]
        finales = tuple(sorted({estados[i][j] for i in sumideros}))
        # ¿Cambia la red dentro de alguna componente con ciclo?
        oscila = any(comp[u] == comp[w] and estados[u][j] != estados[w][j]
                     for u in range(n) for w in succ[u])
        testigo: tuple = ()
        if oscila:
            maxc, tipo = None, "oscilación"
        else:
            # Camino más largo en la condensación (orden topológico inverso por Tarjan:
            # las componentes se numeran en orden de cierre, sumideros primero).
            mejor = [0] * n
            sig = [-1] * n
            orden = sorted(range(n), key=lambda x: comp[x])
            for u in orden:
                for pos, w in enumerate(succ[u]):
                    if comp[w] == comp[u]:
                        continue
                    cand = mejor[w] + (estados[u][j] != estados[w][j])
                    if cand > mejor[u]:
                        mejor[u], sig[u] = cand, pos
            maxc = mejor[0]
            u, tr = 0, []
            while sig[u] != -1 and mejor[u] > 0:
                tr.append(tuple(elems[i].nombre for i in pasos[u][sig[u]]))
                u = succ[u][sig[u]]
            testigo = tuple(tr)
            if len(finales) > 1:
                tipo = "carrera"
            elif finales and finales[0] == ini:
                tipo = "estático" if maxc >= 2 else "ninguno"
            else:
                tipo = "dinámico" if maxc >= 3 else "ninguno"
        origen = None
        if tipo in ("estático", "dinámico") and funcion_ok:
            fc = cambios_de_funcion(c, r, a, b)
            origen = "función" if fc >= (2 if tipo == "estático" else 3) else "lógico"
        veredictos[r] = Veredicto(r, ini, finales, maxc, tipo, origen, testigo)
    return InformeTransicion(modelo, a, b, cambian, n, veredictos)


# ------------------------------------------------------- cota con retardos de transporte

def cambios_transporte(c: Circuito, desde, hasta, modelo: str = "puertas") -> dict[str, int]:
    """Cota superior del número de cambios de cada red con retardos de **transporte**
    (cada puerta, y con ``"puertas_y_cables"`` cada pin, retrasa su onda entera sin filtrar
    impulsos), para cualquier valor de los retardos. Solo sin realimentación.

    Por red se guarda el número máximo de cambios; como la onda de una red alterna entre 0
    y 1 desde su valor inicial, ese número la describe. La salida de una puerta es su función
    sobre una intercalación de los cambios de sus entradas; la cota es el máximo de cambios de
    la función sobre **todas** las intercalaciones (programación dinámica sobre las posiciones
    alcanzadas en cada entrada). Con cables ideales, dos pines de la misma red ven la misma
    onda y avanzan juntos. Es una cota (ninguna simulación de transporte la supera, contrastado
    en las pruebas); que se alcance no está garantizado, porque los retardos de una red fijan
    la separación de sus cambios para todas las puertas que la leen."""
    if modelo not in MODELOS_CARRERA:
        raise _bad(_m("dd.d2.carreras.modelo_2", modelo=_v(modelo), v=_v(', '.join(MODELOS_CARRERA))))
    red, a, b, _cambian = _preparar(c, desde, hasta)
    if not red.aciclico:
        raise _bad(_m("dd.d2.carreras.cota_transporte_solo_calcula"))
    v0 = _evaluar(red, a)
    n = {e: int(a[e] != b[e]) for e in red.entradas}
    estados = 0
    for p in red.puertas:
        fuentes = list(dict.fromkeys(p.entradas)) if modelo == "puertas" else list(p.entradas)
        lim = [n[f] for f in fuentes]
        ini = [v0[f] for f in fuentes]

        def valor(pos, fuentes=fuentes, ini=ini, p=p):
            vals = {}
            for f, k, i0 in zip(fuentes, pos, ini):
                vals[f] = i0 if k % 2 == 0 else ("1" if i0 == "0" else "0")
            if modelo == "puertas":
                return V.puerta(p.tipo, [vals[e] for e in p.entradas])
            return V.puerta(p.tipo, [i0 if k % 2 == 0 else ("1" if i0 == "0" else "0")
                                     for k, i0 in zip(pos, ini)])

        total = 1
        for x in lim:
            total *= x + 1
        estados += total
        if estados > MAX_ESTADOS:
            raise _err(DomainError, "STATE_LIMIT",
                       _m("dd.d2.carreras.mas_estados_cota_transporte", max_estados=_v(MAX_ESTADOS)), code='AC-DOM-001')
        mejor: dict[tuple, int] = {}
        orden = sorted(_productos(lim), key=sum)
        for pos in orden:
            if not any(pos):
                mejor[pos] = 0
                continue
            v = valor(pos)
            m = 0
            for i, k in enumerate(pos):          # el último cambio fue en la entrada i
                if k:
                    prev = pos[:i] + (k - 1,) + pos[i + 1:]
                    m = max(m, mejor[prev] + (valor(prev) != v))
            mejor[pos] = m
        n[p.salida] = mejor[tuple(lim)]
    return n


def _productos(lim):
    if not lim:
        yield ()
        return
    for resto in _productos(lim[1:]):
        for k in range(lim[0] + 1):
            yield (k, *resto)
