# SPDX-License-Identifier: MIT
"""CI-6 §8.1/§8.2: cola de simulaciones en un hilo aparte (capa de aplicación).

`ColaSimulacion` corre los `corre(circuito, analisis)` encolados **de uno en
uno, en orden**, en un hilo propio, cada uno con su `sim_control.Control`:

* `encola(...) -> id`; `estado(id)` da una copia del `Trabajo` (pendiente,
  corriendo, hecho, cancelado o fallido) con el último progreso
  `(etiqueta, hecho, total)`;
* `cancela(id)`: si está pendiente no llega a correr; si está corriendo se
  pide cancelar y se detiene en el siguiente punto de control (`AC-SIM-004`);
* `plazo_s` por trabajo (`AC-SIM-003`); un fallo guarda **código estable y
  mensaje** (nunca la traza de pila) y los `arreglos` que propone el error
  (§8.14, `sim_control.arreglos`): aplicarlos y volver a encolar es cosa de
  quien llama;
* `cierra()` cancela lo pendiente y lo que corre y espera al hilo (no quedan
  hilos colgados).

* `parcial(id)`: el resultado a medias de un trabajo que corre o que se
  cortó (los trozos del transitorio y las muestras de Monte Carlo que ya
  hay; ver `sim_control.guarda`); `None` si su análisis no guarda estado;
* `reanuda(id) -> id nuevo`: vuelve a encolar un trabajo cancelado o con el
  plazo agotado, con el estado que dejó, y sigue por donde iba (el mismo
  circuito y análisis; el resultado es el de una corrida entera, ver la
  prueba); los análisis que no guardan estado se repiten enteros;
* `arregla(id, k) -> id nuevo`: aplica el arreglo `k` de un trabajo fallido
  (`sim_arreglos.aplica`; el usuario lo ha elegido) y encola el resultado.

Lo usa el panel de simulación (`ui/simulacion_cola.py`).
"""

from __future__ import annotations

import itertools
import threading
from collections import deque
from dataclasses import dataclass, field, replace

ESTADOS = ("pendiente", "corriendo", "hecho", "cancelado", "fallido")


@dataclass
class Trabajo:
    id: str
    analisis: object
    circuito: object = field(repr=False, default=None)
    plazo_s: float | None = None
    estado: str = "pendiente"
    resultado: object = None
    codigo: str | None = None
    mensaje: str = ""
    arreglos: list = field(default_factory=list)
    progreso: tuple | None = None
    control: object = field(repr=False, default=None)


class ColaSimulacion:
    def __init__(self) -> None:
        self._trabajos: dict[str, Trabajo] = {}
        self._pendientes: deque = deque()
        self._cond = threading.Condition()
        self._cerrada = False
        self._ids = itertools.count(1)
        self._hilo = threading.Thread(target=self._bucle, name="cola-simulacion",
                                      daemon=True)
        self._hilo.start()

    # ------------------------------------------------------------ API ----
    def encola(self, circuito, analisis, plazo_s: float | None = None,
               al_progreso=None, _reanudacion: dict | None = None) -> str:
        from academic_core.domain.circuits.circuits.sim_control import Control
        with self._cond:
            if self._cerrada:
                raise RuntimeError("la cola está cerrada")
            tid = f"sim-{next(self._ids)}"
            t = Trabajo(tid, analisis, circuito, plazo_s)

            def progreso(etiqueta, hecho, total, _t=t):
                _t.progreso = (etiqueta, hecho, total)
                if al_progreso is not None:
                    al_progreso(_t.id, etiqueta, hecho, total)
            t.control = Control(plazo_s=plazo_s, progreso=progreso,
                                reanudacion=dict(_reanudacion or {}))
            self._trabajos[tid] = t
            self._pendientes.append(tid)
            self._cond.notify_all()
            return tid

    def parcial(self, tid: str, nudo: str | None = None) -> dict | None:
        """Lo último que dejó el bucle del trabajo (ver `sim_control.guarda`)."""
        with self._cond:
            t = self._trabajos[tid]
            estados = list(t.control.reanudacion.values()) if t.control is not None else []
        if not estados:
            return None
        # el primero es el de la corrida principal (en TRAN el segundo es el
        # refinamiento h/2 del segundo camino, que empieza de cero)
        return estados[0].parcial(nudo if nudo is not None else _mira(t.analisis))

    def reanuda(self, tid: str, plazo_s: float | None = None, al_progreso=None) -> str:
        """Encola otra vez un trabajo cortado, con el estado que dejó."""
        with self._cond:
            t = self._trabajos[tid]
            if t.estado not in ("cancelado", "fallido") or \
                    (t.estado == "fallido" and t.codigo != "AC-SIM-003"):
                raise ValueError(f"{tid} no se cortó (estado {t.estado}, {t.codigo}): "
                                 "no hay nada que reanudar")
            estado = dict(t.control.reanudacion) if t.control is not None else {}
        return self.encola(t.circuito, t.analisis, plazo_s if plazo_s is not None else t.plazo_s,
                           al_progreso, _reanudacion=estado)

    def arregla(self, tid: str, k: int, plazo_s: float | None = None, al_progreso=None) -> str:
        """Aplica el arreglo `k` de un trabajo fallido y encola el resultado."""
        from academic_core.domain.circuits.circuits.sim_arreglos import aplica
        with self._cond:
            t = self._trabajos[tid]
            if t.estado != "fallido" or not 0 <= k < len(t.arreglos):
                raise ValueError(f"{tid}: no hay arreglo {k} (estado {t.estado})")
            arreglo = t.arreglos[k]
        circuito, analisis = aplica(t.circuito, t.analisis, arreglo)
        return self.encola(circuito, analisis,
                           plazo_s if plazo_s is not None else t.plazo_s, al_progreso)

    def estado(self, tid: str) -> Trabajo:
        with self._cond:
            return replace(self._trabajos[tid])

    def cancela(self, tid: str) -> bool:
        """True si se canceló o se pidió cancelar; False si ya había acabado."""
        with self._cond:
            t = self._trabajos[tid]
            if t.estado == "pendiente":
                self._pendientes.remove(tid)
                t.estado, t.codigo, t.mensaje = "cancelado", "AC-SIM-004", "cancelado antes de correr"
                self._cond.notify_all()
                return True
            if t.estado == "corriendo":
                t.control.cancelar.set()
                return True
            return False

    def espera(self, tid: str, timeout: float | None = None) -> Trabajo:
        with self._cond:
            self._cond.wait_for(lambda: self._trabajos[tid].estado
                                not in ("pendiente", "corriendo"), timeout)
            return replace(self._trabajos[tid])

    def cierra(self, timeout: float | None = 30.0) -> bool:
        """Cancela todo y espera al hilo; True si el hilo terminó."""
        with self._cond:
            self._cerrada = True
            for tid in list(self._pendientes):
                t = self._trabajos[tid]
                t.estado, t.codigo, t.mensaje = "cancelado", "AC-SIM-004", "cola cerrada"
            self._pendientes.clear()
            for t in self._trabajos.values():
                if t.estado == "corriendo":
                    t.control.cancelar.set()
            self._cond.notify_all()
        self._hilo.join(timeout)
        return not self._hilo.is_alive()

    @property
    def viva(self) -> bool:
        return self._hilo.is_alive()

    # ---------------------------------------------------------- el hilo ----
    def _bucle(self) -> None:
        from academic_core.domain.circuits.circuits.sim_arreglos import aplicables
        from academic_core.domain.circuits.circuits.sim_control import arreglos
        from academic_core.domain.circuits.circuits.simulacion import corre
        while True:
            with self._cond:
                self._cond.wait_for(lambda: self._pendientes or self._cerrada)
                if not self._pendientes:
                    return                      # cerrada y sin nada que correr
                t = self._trabajos[self._pendientes.popleft()]
                t.estado = "corriendo"
                self._cond.notify_all()
            try:
                r = corre(t.circuito, t.analisis, control=t.control)
                fin = {"estado": "hecho", "resultado": r}
            except Exception as exc:            # frontera: código y mensaje, sin traza
                codigo = getattr(exc, "code", None)
                if getattr(exc, "mensaje_limite", None):
                    from academic_core.errors import LIMITE_SUPERADO
                    codigo = LIMITE_SUPERADO        # CI-16 E11: un límite, dicho como límite
                fin = {"estado": "cancelado" if codigo == "AC-SIM-004" else "fallido",
                       "codigo": codigo or type(exc).__name__,
                       "mensaje": str(exc), "arreglos": []}
                try:
                    fin["arreglos"] = aplicables(t.circuito, t.analisis, arreglos(exc))
                except Exception:               # noqa: BLE001 — el hilo no puede morir
                    pass                        # sin arreglos: el fallo se da igual

            with self._cond:
                for k, v in fin.items():
                    setattr(t, k, v)
                self._cond.notify_all()


def _mira(analisis):
    m = analisis.params.get("mira", "out" if analisis.tipo == "TRAN" else None)
    if isinstance(m, (list, tuple)):
        return m[0] if m else None
    return m


__all__ = ["ColaSimulacion", "Trabajo", "ESTADOS"]
