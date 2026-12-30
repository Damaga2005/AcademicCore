# SPDX-License-Identifier: MIT
"""CI-6 §8.1/§8.2/§8.11/§8.14: control de una simulación (cancelación,
plazo, progreso) y el `SimulationReport`.

* `Control(cancelar=threading.Event(), plazo_s=…, progreso=fn)` se pasa a
  `corre(…, control=…)`; queda en una `ContextVar` durante la corrida y los
  bucles de CI-6 llaman a `punto(etiqueta, hecho, total)`: si se pidió
  cancelar, `SimulacionCancelada` (**AC-SIM-004**); si se pasó el plazo,
  `SimulacionTiempoAgotado` (**AC-SIM-003**, con qué hacer). La corrida no
  deja estado global modificado (la `ContextVar` se restaura en `finally`).
  Granularidad: los puntos de control están **entre** pasos de CI-6 (trozo
  del transitorio, muestra de MC, combinación del paramétrico, evaluación de
  la búsqueda u optimización, esquina, semilla del OP); dentro de una sola
  llamada al motor (un barrido DC o AC del motor, un trozo de transitorio)
  no se interrumpe.
* `SimulationReport` (§8.11): huella del circuito, versión de los motores,
  backend, ajustes, semilla, instantes y duración, avisos, hipótesis,
  medidas y tamaño de las trazas; su `digest` excluye los tiempos (lo
  reproducible).
* **Resultados parciales y reanudación** (§8.1/§8.2): los bucles que
  admiten reanudar (los trozos de `sim_transitorio.integra` y las muestras
  de `sim_mc.monte_carlo` con una medida de `clave` estable) dejan en
  `Control.reanudacion[clave]` su estado tras cada punto (`guarda`) y avisan
  a `Control.al_parcial`. Si la corrida se corta (cancelación o plazo), otra
  corrida del **mismo** circuito y análisis con un `Control` que lleve ese
  diccionario (`recupera`) sigue desde el último punto guardado. La clave es
  una huella del circuito (`circuit_digest`) y de todos los argumentos del
  bucle: con otro circuito u otros ajustes no casa y se empieza de cero
  (fallo cerrado).
* **Memoria de evaluaciones** (2026-12-02, `memoria` y `memo`): los bucles
  **secuenciales** (Newton y rescates del OP no lineal, la búsqueda de objetivo,
  el optimizador, los puntos del barrido DC y del paramétrico de rejilla con
  arranque en caliente, las muestras del Monte Carlo nativo, los refinados de las
  métricas del Bode) no se pueden saltar como los independientes, porque cada
  paso depende del anterior. Pero son **deterministas**: la reanudación vuelve a
  ejecutar el algoritmo desde el principio y cada evaluación ya hecha (una
  llamada al motor con las mismas entradas, identificada por una clave de sus
  entradas) se devuelve de la memoria en vez de recalcularse. El resultado es el
  de la corrida entera porque las entradas de cada paso son las mismas; lo que
  no se repite es el coste del motor. Una evaluación que se cortó a medias no
  está en la memoria y se rehace.
"""

from __future__ import annotations

import hashlib
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

from academic_core.errors import AcademicCoreError


class SimulacionCancelada(AcademicCoreError):
    """§8.2: el usuario canceló la simulación. Código `AC-SIM-004`."""

    code = "AC-SIM-004"
    category = "simulation"


class SimulacionTiempoAgotado(AcademicCoreError):
    """§8.14: se agotó el plazo. Código `AC-SIM-003`.

    `arreglos`: cambios de parámetros que lo remedian (para un botón
    «arreglar»): el motor rápido (§8.15) y menos muestras/puntos."""

    code = "AC-SIM-003"
    category = "simulation"
    arreglos = ({"motor": "rapido"}, {"reducir": "n"})


def arreglos(exc) -> list:
    """§8.14 «arreglar»: los cambios de parámetros que propone un error de la
    simulación (lista vacía si no propone ninguno). Cada uno es un dict de
    parámetros de `Analisis` (p. ej. `{"metodo": "BE"}`) o una acción con
    nombre (`{"reducir": "n"}`). Aplicarlos es cosa de quien llama (la UI);
    el dominio no corre otra vez por su cuenta."""
    return [dict(a) for a in getattr(exc, "arreglos", ())]


@dataclass
class Control:
    cancelar: threading.Event = field(default_factory=threading.Event)
    plazo_s: float | None = None
    progreso: object = None           # fn(etiqueta, hecho, total) o None
    inicio: float = 0.0
    puntos: int = 0
    al_parcial: object = None         # fn(clave, estado) o None
    reanudacion: dict = field(default_factory=dict)   # clave -> estado (ver `guarda`)
    reanudados: list = field(default_factory=list)    # claves recuperadas en esta corrida


_CONTROL: ContextVar = ContextVar("ci6_control", default=None)


def activa(control: Control | None):
    if control is not None:
        control.inicio = time.perf_counter()
    return _CONTROL.set(control)


def desactiva(token) -> None:
    _CONTROL.reset(token)


def punto(etiqueta: str, hecho: int | None = None, total: int | None = None) -> None:
    c = _CONTROL.get()
    if c is None:
        return
    c.puntos += 1
    if c.cancelar.is_set():
        raise SimulacionCancelada(f"simulación cancelada en «{etiqueta}» "
                                  f"({hecho}/{total})" if hecho is not None
                                  else f"simulación cancelada en «{etiqueta}»")
    if c.plazo_s is not None and time.perf_counter() - c.inicio >= c.plazo_s:
        raise SimulacionTiempoAgotado(
            f"plazo de {c.plazo_s} s agotado en «{etiqueta}». Qué hacer: reducir N de "
            "Monte Carlo o los puntos del barrido, acortar el transitorio, o usar ngspice "
            "para circuitos grandes (§8.14)")
    if c.progreso is not None:
        c.progreso(etiqueta, hecho, total)


def huella(*partes) -> str:
    """Clave de reanudación: sha256 del `repr` de las partes (deterministas)."""
    return hashlib.sha256(repr(partes).encode()).hexdigest()


def hay_control() -> bool:
    return _CONTROL.get() is not None


def guarda(clave: str, estado) -> None:
    """Guarda el estado de un bucle tras un punto y avisa del parcial. El
    estado debe poder reanudarse tal cual (lo construye quien lo usa)."""
    c = _CONTROL.get()
    if c is None:
        return
    c.reanudacion[clave] = estado
    if c.al_parcial is not None:
        c.al_parcial(clave, estado)


def recupera(clave: str):
    """El estado guardado con esa clave por una corrida anterior, o None."""
    c = _CONTROL.get()
    if c is None:
        return None
    estado = c.reanudacion.get(clave)
    if estado is not None:
        c.reanudados.append(clave)
    return estado


@dataclass(frozen=True)
class EstadoTran:
    """Estado de `integra` tras el trozo `k` (de `total`). Las listas son las
    de la corrida, que solo crecen: `n` dice cuántas muestras valen."""

    k: int
    total: int
    n: int
    ics: dict
    tiempos: list
    nudos: dict
    corrientes: dict
    continuacion: object = None    # historia del integrador al final del trozo k

    def parcial(self, nudo: str | None = None) -> dict:
        ts = list(self.tiempos[:self.n])
        out = {"tipo": "TRAN", "hecho": self.k + 1, "total": self.total, "tiempos": ts}
        if nudo is not None and nudo in self.nudos:
            out["valores"] = list(self.nudos[nudo][:self.n])
        return out


@dataclass(frozen=True)
class EstadoMC:
    """Estado de `monte_carlo` tras `n` muestras de `total`."""

    n: int
    total: int
    salidas: list

    def parcial(self, nudo: str | None = None) -> dict:
        ys = list(self.salidas[:self.n])
        out = {"tipo": "MC", "hecho": self.n, "total": self.total, "salidas": ys}
        if ys:
            from decimal import Decimal
            m = sum(ys, Decimal(0)) / len(ys)
            out["media"] = m
            if len(ys) >= 2:
                out["sigma"] = (sum((y - m) ** 2 for y in ys) / (len(ys) - 1)).sqrt()
        return out


@dataclass(frozen=True)
class EstadoLista:
    """Estado de un bucle de elementos independientes (`recorre`): los `n`
    primeros de `items` ya están calculados, de `total`."""

    tipo: str
    n: int
    total: int
    items: list

    def parcial(self, nudo: str | None = None) -> dict:
        out = {"tipo": self.tipo, "hecho": self.n, "total": self.total}
        hechos = list(self.items[:self.n])
        if self.tipo == "WORST":
            out["valores"] = hechos
        elif self.tipo == "AC":
            out["frecuencias"] = [p.frequency for bloque in hechos for p in bloque]
        elif self.tipo == "PARAM":
            out["leyendas"] = [ley for ley, _a, _r in hechos]
        return out


def recorre(tipo: str, partes: tuple, total: int, calcula, etiqueta: str) -> list:
    """`[calcula(i) for i in range(total)]` con un punto de control antes de
    cada `i` y, si hay control, reanudable: tras cada elemento se guarda el
    estado con la clave `huella(tipo, *partes)` y una corrida con ese estado
    salta los ya hechos. Solo vale si los elementos son **independientes**
    (`calcula(i)` no depende de los anteriores): así lo reanudado es igual a lo
    entero. El estado se registra al empezar (vacío), para que sea el
    principal de la corrida aunque dentro se guarden otros."""
    items: list = []
    clave = None
    if hay_control():
        clave = huella(tipo, *partes)
        previo = recupera(clave)
        if previo is not None and previo.total == total and previo.tipo == tipo:
            items = list(previo.items[:previo.n])
        else:
            guarda(clave, EstadoLista(tipo, 0, total, items))
    for i in range(len(items), total):
        punto(etiqueta, i, total)
        items.append(calcula(i))
        if clave is not None:
            guarda(clave, EstadoLista(tipo, len(items), total, items))
    return items


@dataclass(frozen=True)
class EstadoMemo:
    """Memoria de evaluaciones de un bucle secuencial (`memoria`): las `n`
    primeras entradas de `valores` (clave de las entradas → resultado), en
    orden de cálculo. El diccionario es el de la corrida, que solo crece."""

    tipo: str
    n: int
    valores: dict

    def parcial(self, nudo: str | None = None) -> dict:
        return {"tipo": self.tipo, "hecho": self.n, "total": None}


_MEMO: ContextVar = ContextVar("ci6_memo", default=None)


@contextmanager
def memoria(tipo: str, *partes):
    """Activa una memoria de evaluaciones con la clave `huella("MEMO", tipo,
    *partes)` mientras dura el bloque (ver el docstring del módulo). Sin
    control no hace nada: `memo` llama siempre a la función. Las memorias se
    anidan (una evaluación que corre otro análisis usa la suya propia)."""
    if not hay_control():
        token = _MEMO.set(None)
        try:
            yield
        finally:
            _MEMO.reset(token)
        return
    clave = huella("MEMO", tipo, *partes)
    previo = recupera(clave)
    if isinstance(previo, EstadoMemo) and previo.tipo == tipo:
        valores = dict(list(previo.valores.items())[:previo.n])
    else:
        valores = {}
        guarda(clave, EstadoMemo(tipo, 0, valores))
    token = _MEMO.set((clave, tipo, valores))
    try:
        yield
    finally:
        _MEMO.reset(token)


def memo(clave_de, calcula):
    """`calcula()` o, si la memoria activa ya tiene esa evaluación, su
    resultado. `clave_de` es una función sin argumentos que da las entradas
    de la evaluación (solo se llama si hay memoria: no cuesta sin control).
    Un fallo (también cancelar o el plazo) no se guarda."""
    m = _MEMO.get()
    if m is None:
        return calcula()
    clave, tipo, valores = m
    k = huella(clave_de())
    if k in valores:
        return valores[k]
    v = calcula()
    valores[k] = v
    guarda(clave, EstadoMemo(tipo, len(valores), valores))
    return v


# --------------------------------------------------------- SimulationReport ----

def _versiones() -> dict:
    out = {}
    try:
        from academic_core.domain.circuits.mna.nonlinear import ENGINE_VERSION as nl
        out["mna_no_lineal"] = nl
    except ImportError:
        pass
    try:
        from academic_core.domain.circuits.mna.transient import ENGINE_VERSION as tr
        out["mna_transitorio"] = tr
    except ImportError:
        pass
    try:
        from academic_core.domain.circuits.mna.sensitivity import ENGINE_VERSION as se
        out["mna_sensibilidad"] = se
    except ImportError:
        pass
    return out


@dataclass(frozen=True)
class SimulationReport:
    circuit_hash: str
    versiones: dict
    backend: str
    analisis: str
    ajustes: dict
    semilla: object
    iniciado: str
    duracion_s: float
    avisos: tuple
    hipotesis: tuple
    medidas: tuple          # nombres de las medidas
    trazas: int             # número de puntos de la traza
    segundo_camino: str
    puntos_de_control: int
    reanudado: tuple = ()   # claves de bucles que siguieron de una corrida cortada

    @property
    def digest(self) -> str:
        partes = (self.circuit_hash, sorted(self.versiones.items()), self.backend,
                  self.analisis, sorted((str(k), str(v)) for k, v in self.ajustes.items()),
                  self.semilla, self.avisos, self.hipotesis, self.medidas, self.trazas,
                  self.segundo_camino)
        return hashlib.sha256(repr(partes).encode()).hexdigest()[:16]


def informe(circuito, analisis, resultado, iniciado: str, duracion: float,
            control: Control | None) -> SimulationReport:
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    avisos = []
    hip = []
    for p in resultado.traza.pasos:
        if p.fase == "BACKTRACK":
            avisos.append(f"{p.metodo}: {p.regla}")
        if p.fase == "ASSUME":
            hip.append(f"{p.metodo}: {p.regla}")
        for h in p.hipotesis:
            hip.append(h.linea())
    med = resultado.medidas if isinstance(resultado.medidas, dict) else {}
    for clave in ("aviso", "avisos"):
        v = med.get(clave) or (med.get("metricas", {}) or {}).get(clave)
        if v:
            avisos.extend(v if isinstance(v, (list, tuple)) else [v])
    return SimulationReport(
        circuit_hash=circuit_digest(circuito), versiones=_versiones(), backend="nativo",
        analisis=analisis.tipo, ajustes=dict(analisis.params),
        semilla=analisis.params.get("semilla"), iniciado=iniciado, duracion_s=duracion,
        avisos=tuple(avisos), hipotesis=tuple(hip), medidas=tuple(sorted(map(str, med))),
        trazas=len(resultado.puntos), segundo_camino=resultado.segundo,
        puntos_de_control=control.puntos if control is not None else 0,
        reanudado=tuple(control.reanudados) if control is not None else ())


__all__ = ["EstadoMemo", "memoria", "memo", "EstadoLista", "EstadoMC", "EstadoTran", "recorre", "guarda", "huella", "recupera", "hay_control",
           "Control", "SimulacionCancelada", "SimulacionTiempoAgotado", "SimulationReport",
           "punto", "activa", "desactiva", "informe"]
