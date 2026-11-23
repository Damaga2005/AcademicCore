# SPDX-License-Identifier: MIT
"""CI-16 E10 (CIRCUITS_LAB.md §19.2): plazo de 60 s y cancelación de **cualquier** operación.

`sim_control.punto` (CI-6) es cooperativo: corta **entre** pasos de la cola de simulación, pero no
dentro de una llamada al motor (un OP de muchos nudos, un barrido o un transitorio de `mna`). Aquí
se corta desde fuera: un temporizador o el botón «Cancelar» inyectan `_Detener` en el hilo del
cálculo (`PyThreadState_SetAsyncExc`), que llega en la siguiente instrucción de bytecode. Es el
mecanismo que ya usa MathLab (`mathlab.contract.Cancelador`), escrito aparte para no depender de
lo privado de otro laboratorio.

* `_Detener` hereda de `BaseException`: los `except Exception` de respaldo de los motores (un punto
  de barrido fallido se anota y se sigue) no se la tragan.
* En la frontera se convierte en los errores de siempre: `SimulacionTiempoAgotado` (**AC-SIM-003**)
  o `SimulacionCancelada` (**AC-SIM-004**). Fallo cerrado: si la interrupción llega justo cuando la
  operación acababa, se informa de la detención y el resultado no se entrega.
* Límites: una sola operación de C larga (p. ej. una potencia `Decimal` enorme) no se interrumpe
  hasta que vuelve. Un `finally` del motor sí se ejecuta. Solo vale para el hilo que llama.
"""

from __future__ import annotations

import ctypes
import threading

#: §19.2 «Tiempo máximo de una operación: 60 s (cancelable)»
MAX_OPERACION_S = 60.0


class _Detener(BaseException):
    """Se inyecta en el hilo del cálculo. No es `Exception`: ver el docstring del módulo."""


class Detenedor:
    """Detiene desde otro hilo la operación que corre `ejecuta_con_plazo` con él."""

    def __init__(self) -> None:
        self._cerrojo = threading.Lock()
        self._hilo: int | None = None
        self.motivo: str | None = None          # None, "plazo" o "usuario"

    @property
    def detenido(self) -> bool:
        return self.motivo is not None

    def cancelar(self, motivo: str = "usuario") -> None:
        with self._cerrojo:
            if self.motivo is None:
                self.motivo = motivo
            if self._hilo is not None:
                ctypes.pythonapi.PyThreadState_SetAsyncExc(
                    ctypes.c_ulong(self._hilo), ctypes.py_object(_Detener))

    def _entrar(self) -> None:
        with self._cerrojo:
            self._hilo = threading.get_ident()
            if self.motivo is not None:
                raise _Detener()

    def _salir(self) -> None:
        with self._cerrojo:
            hilo, self._hilo = self._hilo, None
        if hilo is not None:          # una inyección que llegó tarde no debe saltar fuera
            ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(hilo), None)


def error_de_detencion(motivo: str | None, plazo_s: float | None):
    from academic_core.domain.circuits.circuits.sim_control import (
        SimulacionCancelada,
        SimulacionTiempoAgotado,
    )
    if motivo == "plazo":
        return SimulacionTiempoAgotado(
            f"la operación superó el tiempo máximo de {plazo_s:g} s y se detuvo. Qué hacer: "
            "reducir el número de puntos, de pasos o de muestras, o el tamaño del circuito")
    return SimulacionCancelada("operación cancelada por el usuario")


def ejecuta_con_plazo(fn, *args, plazo_s: float | None = MAX_OPERACION_S,
                      detenedor: Detenedor | None = None, **kwargs):
    """`fn(*args, **kwargs)` en este hilo, detenida a los `plazo_s` o al cancelar `detenedor`."""
    if plazo_s is not None and not plazo_s > 0:
        raise ValueError(f"plazo_s debe ser > 0 o None, no {plazo_s!r}")
    detenedor = detenedor or Detenedor()
    temporizador = None
    if plazo_s is not None:
        temporizador = threading.Timer(plazo_s, detenedor.cancelar, ("plazo",))
        temporizador.daemon = True
    try:
        try:
            detenedor._entrar()
            if temporizador is not None:
                temporizador.start()
            resultado = fn(*args, **kwargs)
        finally:
            if temporizador is not None:
                temporizador.cancel()
            detenedor._salir()
    except _Detener:
        raise error_de_detencion(detenedor.motivo, plazo_s) from None
    if detenedor.detenido:            # llegó al acabar: fallo cerrado, no se entrega
        raise error_de_detencion(detenedor.motivo, plazo_s)
    return resultado
