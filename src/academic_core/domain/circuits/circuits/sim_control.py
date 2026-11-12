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
"""

from __future__ import annotations

import hashlib
import threading
import time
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


_CONTROL: ContextVar = ContextVar("ci6_control", default=None)


def activa(control: Control | None):
    if control is not None:
        control.inicio = time.monotonic()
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
    if c.plazo_s is not None and time.monotonic() - c.inicio > c.plazo_s:
        raise SimulacionTiempoAgotado(
            f"plazo de {c.plazo_s} s agotado en «{etiqueta}». Qué hacer: reducir N de "
            "Monte Carlo o los puntos del barrido, acortar el transitorio, o usar ngspice "
            "para circuitos grandes (§8.14)")
    if c.progreso is not None:
        c.progreso(etiqueta, hecho, total)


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
        puntos_de_control=control.puntos if control is not None else 0)


__all__ = ["Control", "SimulacionCancelada", "SimulacionTiempoAgotado", "SimulationReport",
           "punto", "activa", "desactiva", "informe"]
