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
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

MODELOS_CARRERA = ("puertas", "puertas_y_cables")
MAX_ESTADOS = 200_000
MAX_EXCITADOS = 12          # 2^12 subconjuntos de ganadores por estado como mucho
MAX_CAMBIAN = 16


def _bad(msg: str) -> ValidationError:
    return ValidationError(msg)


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
            raise _bad(f"{p.id}: el análisis de transiciones no admite {p.tipo} (tres estados)")
        if p.salida in por_salida:
            raise _bad(f"la red {p.salida} tiene varios conductores")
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
            raise _bad(f"{que}: «{k}» no es una entrada del circuito ({', '.join(entradas)})")
        if v not in "01":
            raise _bad(f"{que}: {k} tiene que valer 0 o 1")
    falta = [e for e in entradas if e not in m]
    if falta:
        raise _bad(f"{que}: falta el valor de {', '.join(falta)}")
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
            raise _bad(f"con realimentación hace falta un estado inicial 0/1 de {p.salida}")
        v[p.salida] = x
    for p in red.puertas:
        if V.puerta(p.tipo, [v[e] for e in p.entradas]) != v[p.salida]:
            raise _bad(f"el estado inicial no es estable: {p.id} está excitada")
    return v


def _preparar(c: Circuito, desde, hasta):
    red = _red(c)
    if not red.puertas:
        raise _bad("el circuito no tiene puertas")
    a = _binario(desde, red.entradas, "desde")
    b = _binario(hasta, red.entradas, "hasta")
    cambian = tuple(e for e in red.entradas if a[e] != b[e])
    if not cambian:
        raise _bad("la transición no cambia ninguna entrada")
    if len(cambian) > MAX_CAMBIAN:
        raise _bad(f"como mucho {MAX_CAMBIAN} entradas cambiando a la vez")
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
        raise DomainError("NO_CONVERGE: la simulación ternaria A no converge", code="AC-DOM-001")
    ra = dict(s)
    for e in cambian:
        s[e] = b[e]
    for _ in range(tope):                         # B: Jacobi desde el resultado de A
        n = {p.salida: V.puerta(p.tipo, [s[e] for e in p.entradas]) for p in red.puertas}
        if all(n[k] == s[k] for k in n):
            break
        s.update(n)
    else:
        raise DomainError("NO_CONVERGE: la simulación ternaria B no converge", code="AC-DOM-001")
    return ra, dict(s)


# ----------------------------------------------------------------------- riesgo de función

def cambios_de_funcion(c: Circuito, red_salida: str, desde, hasta) -> int:
    """Máximo de cambios de la función de ``red_salida`` cuando las entradas que cambian lo
    hacen de una en una, en cualquier orden (solo circuitos sin realimentación)."""
    red, a, b, cambian = _preparar(c, desde, hasta)
    if not red.aciclico:
        raise _bad("el riesgo de función solo se calcula sin realimentación")
    if red_salida not in c.redes:
        raise _bad(f"la red {red_salida} no existe")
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
            return (f"{self.red}: sin riesgo ({self.inicial} → {fin}, "
                    f"{self.max_cambios} cambio{'s' if self.max_cambios != 1 else ''} como mucho)")
        if self.tipo == "oscilación":
            return f"{self.red}: puede oscilar (cambios no acotados), finales posibles {fin or '—'}"
        if self.tipo == "carrera":
            return f"{self.red}: carrera crítica, puede acabar en {fin}"
        pasos = " → ".join("{" + ", ".join(s) + "}" for s in self.testigo)
        return (f"{self.red}: riesgo {self.tipo} ({self.origen}) {self.inicial} → {fin}, hasta "
                f"{self.max_cambios} cambios; por ejemplo, si cambian en este orden: {pasos}")


@dataclass(frozen=True)
class InformeTransicion:
    modelo: str
    desde: dict
    hasta: dict
    cambian: tuple[str, ...]
    estados: int
    veredictos: dict[str, Veredicto]

    def texto(self) -> str:
        cab = (f"Transición {', '.join(f'{e}: {self.desde[e]}→{self.hasta[e]}' for e in self.cambian)}"
               f" — modelo «{self.modelo}», {self.estados} estados explorados")
        return "\n".join([cab, *(v.texto() for v in self.veredictos.values())])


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
        raise _bad(f"modelo «{modelo}» ({', '.join(MODELOS_CARRERA)})")
    red, a, b, cambian = _preparar(c, desde, hasta)
    redes = tuple(redes) if redes is not None else tuple(p.salida for p in red.puertas)
    for r in redes:
        if r not in c.redes:
            raise _bad(f"la red {r} no existe")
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
            raise DomainError(f"STATE_LIMIT: {len(exc)} elementos excitados a la vez (tope "
                              f"{MAX_EXCITADOS})", code="AC-DOM-001")
        out, ps = [], []
        for r in range(1, len(exc) + 1):
            for gan in combinations(exc, r):
                t = list(s)
                for i in gan:
                    t[i] = "1" if s[i] == "0" else "0"
                t = tuple(t)
                if t not in ids:
                    if len(estados) >= MAX_ESTADOS:
                        raise DomainError(f"STATE_LIMIT: más de {MAX_ESTADOS} estados",
                                          code="AC-DOM-001")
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
        raise _bad(f"modelo «{modelo}» ({', '.join(MODELOS_CARRERA)})")
    red, a, b, _cambian = _preparar(c, desde, hasta)
    if not red.aciclico:
        raise _bad("la cota de transporte solo se calcula sin realimentación")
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
            raise DomainError(f"STATE_LIMIT: más de {MAX_ESTADOS} estados en la cota de "
                              "transporte", code="AC-DOM-001")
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
