# SPDX-License-Identifier: MIT
"""CI-13 (cierre): herramientas restringidas, bloqueo de «resolver», cronómetro y destacado
de nodo al abrir un ejercicio en el laboratorio (§15.5).

Es **datos y reglas**, no interfaz: el ejercicio B.2 puede traer ``restricciones`` y la sesión
dice qué acciones del laboratorio están bloqueadas, cuánto tiempo queda y qué nodo se destaca.
La interfaz (``ui/circuits.py``) aplica el resultado; no decide nada.

``restricciones`` (todas opcionales)::

    {"bloquear": ["resolver", "analizar", ...],   # acciones de ACCIONES
     "cronometro_s": 3600,                        # 1..86400
     "destacar": "OUT"}                           # un nodo del esquema adjunto

- **Modo examen** bloquea siempre ``resolver``, ``analizar``, ``calculadoras``, ``simular`` y
  ``pasos`` (todo lo que daría la solución), lo declare el ejercicio o no; el modo estudio solo
  bloquea lo que el ejercicio declara. **No** se puede desbloquear en examen.
- El cronómetro **no impide** entregar tras el límite: la entrega se marca ``fuera_de_tiempo``
  y quien llama decide qué hacer con ella (no se inventa una política de nota).
- El reloj se inyecta (``reloj``): las pruebas no esperan; por defecto, ``time.monotonic``.
- Lo que **no** garantiza: que un alumno no use otro programa; esto restringe el laboratorio.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

ACCIONES = ("resolver", "analizar", "calculadoras", "simular", "pasos", "editar")
BLOQUEO_EXAMEN = ("resolver", "analizar", "calculadoras", "simular", "pasos")
MAX_CRONOMETRO_S = 86400
_CAMPOS = {"bloquear", "cronometro_s", "destacar"}


class RestriccionInvalida(ValueError):
    pass


def valida(crudo, nets=None) -> dict:
    """Normaliza ``restricciones`` o lanza ``RestriccionInvalida``. ``nets``: nombres de nodo
    del esquema adjunto (``None`` si no hay esquema: entonces no se puede destacar)."""
    if not isinstance(crudo, dict):
        raise RestriccionInvalida("restricciones debe ser un objeto")
    extra = set(crudo) - _CAMPOS
    if extra:
        raise RestriccionInvalida(f"restricciones: campos desconocidos {sorted(extra)}")
    out: dict = {}
    if "bloquear" in crudo:
        b = crudo["bloquear"]
        if not isinstance(b, list) or not all(isinstance(x, str) for x in b):
            raise RestriccionInvalida("bloquear debe ser una lista de acciones")
        malas = [x for x in b if x not in ACCIONES]
        if malas:
            raise RestriccionInvalida(f"acciones desconocidas {malas} (hay {list(ACCIONES)})")
        if len(set(b)) != len(b):
            raise RestriccionInvalida("bloquear tiene acciones repetidas")
        out["bloquear"] = sorted(b)
    if "cronometro_s" in crudo:
        c = crudo["cronometro_s"]
        if isinstance(c, bool) or not isinstance(c, int) or not 1 <= c <= MAX_CRONOMETRO_S:
            raise RestriccionInvalida(f"cronometro_s debe ser un entero de 1 a {MAX_CRONOMETRO_S}")
        out["cronometro_s"] = c
    if "destacar" in crudo:
        d = crudo["destacar"]
        if not isinstance(d, str) or not d.strip():
            raise RestriccionInvalida("destacar debe ser el nombre de un nodo")
        if nets is None:
            raise RestriccionInvalida("destacar necesita un circuito adjunto (esquema)")
        if d not in nets:
            raise RestriccionInvalida(f"el nodo {d!r} no está en el esquema (hay {sorted(nets)[:8]})")
        out["destacar"] = d
    return out


class Cronometro:
    def __init__(self, limite_s: int, reloj=time.monotonic):
        if isinstance(limite_s, bool) or not isinstance(limite_s, int) or limite_s < 1:
            raise RestriccionInvalida("el límite del cronómetro debe ser un entero positivo")
        self.limite_s = limite_s
        self._reloj = reloj
        self._t0 = None
        self._parado = None

    def inicia(self) -> None:
        if self._t0 is None:
            self._t0 = self._reloj()

    def transcurrido(self) -> float:
        if self._t0 is None:
            return 0.0
        fin = self._parado if self._parado is not None else self._reloj()
        return max(0.0, fin - self._t0)

    def restante(self) -> float:
        return max(0.0, self.limite_s - self.transcurrido())

    @property
    def agotado(self) -> bool:
        return self._t0 is not None and self.transcurrido() >= self.limite_s

    def para(self) -> float:
        if self._t0 is not None and self._parado is None:
            self._parado = self._reloj()
        return self.transcurrido()


@dataclass
class Sesion:
    """Estado de un ejercicio abierto en el laboratorio."""

    restricciones: dict
    modo: str = "estudio"
    reloj: object = time.monotonic

    def __post_init__(self):
        if self.modo not in ("estudio", "examen"):
            raise RestriccionInvalida(f"modo desconocido {self.modo!r}")
        self.entregada = False
        self.cronometro = (Cronometro(self.restricciones["cronometro_s"], self.reloj)
                           if "cronometro_s" in self.restricciones else None)

    @property
    def bloqueadas(self) -> frozenset:
        declaradas = set(self.restricciones.get("bloquear", ()))
        if self.modo == "examen":
            declaradas |= set(BLOQUEO_EXAMEN)
        if self.entregada and self.modo == "estudio":
            declaradas -= {"resolver", "analizar", "calculadoras", "simular", "pasos"}
        return frozenset(declaradas)

    def permite(self, accion: str) -> bool:
        if accion not in ACCIONES:
            raise RestriccionInvalida(f"acción desconocida {accion!r}")
        return accion not in self.bloqueadas

    @property
    def destacar(self):
        return self.restricciones.get("destacar")

    def inicia(self) -> None:
        if self.cronometro is not None:
            self.cronometro.inicia()

    def entrega(self) -> dict:
        """Cierra la sesión: ``fuera_de_tiempo`` si hay cronómetro y se pasó del límite. En modo
        estudio, tras entregar se desbloquean las acciones de solución (para ver y aprender); en
        examen siguen bloqueadas."""
        fuera = bool(self.cronometro and self.cronometro.agotado)
        t = self.cronometro.para() if self.cronometro else None
        self.entregada = True
        return {"fuera_de_tiempo": fuera, "transcurrido_s": t}
