# SPDX-License-Identifier: MIT
"""Cancelación y progreso de los cálculos largos del laboratorio digital (DL-13, §16.3).

La UI ejecuta el cálculo en un hilo dentro de :func:`bajo_control`; los bucles largos
del dominio (Quine-McCluskey, la reducción algebraica) llaman a :func:`comprobar`, que
lanza :class:`Cancelado` si se pidió cancelar y avisa del avance. Fuera de
``bajo_control`` no hace nada. El control va en una ``ContextVar``: cada hilo tiene el
suyo y un cálculo no ve el de otro.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.errors import AcademicCoreError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.control.calculo_cancelado": "cálculo cancelado",
}
registrar(TEXTOS)


class Cancelado(AcademicCoreError):
    """El usuario canceló el cálculo."""

    code = "AC-DL-013"
    category = "digital"


@dataclass(frozen=True)
class Control:
    #: se consulta a menudo; si devuelve verdadero, el cálculo se detiene
    cancelar: Callable[[], bool] | None = None
    #: ``(etapa, cuenta)``: «qm» con los nodos explorados, «álgebra» con los pasos dados
    progreso: Callable[[str, int], None] | None = None


_ACTUAL: ContextVar[Control | None] = ContextVar("control_digital", default=None)


@contextmanager
def bajo_control(control: Control) -> Iterator[Control]:
    token = _ACTUAL.set(control)
    try:
        yield control
    finally:
        _ACTUAL.reset(token)


def comprobar(etapa: str = "", cuenta: int | None = None) -> None:
    """Punto de cancelación; con ``cuenta`` también informa del progreso."""
    c = _ACTUAL.get()
    if c is None:
        return
    if c.cancelar is not None and c.cancelar():
        raise Cancelado(_m("dd.control.calculo_cancelado"))
    if cuenta is not None and c.progreso is not None:
        c.progreso(etapa, cuenta)


__all__ = ["Cancelado", "Control", "bajo_control", "comprobar"]
