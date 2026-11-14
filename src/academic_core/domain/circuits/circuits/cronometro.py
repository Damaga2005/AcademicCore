# SPDX-License-Identifier: MIT
"""Ola 45 (§17.7, «el modo examen tiene cronómetro opcional y ampliable»).

Un cronómetro de cuenta atrás **sin Qt** y con el reloj **inyectado** (por
defecto ``time.monotonic``), para probarlo sin esperar.

* **Opcional**: quien lo usa decide si lo enciende; apagado no existe.
* **Ampliable**: :meth:`Cronometro.amplia` suma tiempo, en segundos o en un
  porcentaje del límite **inicial** (la adaptación habitual, p. ej. +25 %), las
  veces que haga falta, también después de agotarse.
* **Nunca bloquea**: al agotarse, :attr:`agotado` pasa a ``True`` y el tiempo
  pasado se sigue contando (``exceso``); lo que haga la interfaz con eso es
  avisar, no cerrar nada. Así ninguna operación depende del tiempo de reacción
  (§17.7).
* Se puede **pausar**: el tiempo en pausa no cuenta.

El tiempo se cuenta en segundos ``Decimal`` a partir del reloj, sin redondear.
"""

from __future__ import annotations

import time
from decimal import Decimal

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def _seg(valor, que: str) -> Decimal:
    if isinstance(valor, float):
        valor = repr(valor)
    try:
        d = Decimal(str(valor))
    except Exception as exc:  # noqa: BLE001 - texto no numérico
        raise EntradaInvalida(f"{que}: «{valor}» no es un número") from exc
    if not d.is_finite():
        raise EntradaInvalida(f"{que} tiene que ser finito")
    return d


class Cronometro:
    def __init__(self, limite_s, reloj=time.monotonic):
        limite = _seg(limite_s, "límite")
        if limite <= 0:
            raise EntradaInvalida("el límite tiene que ser mayor que cero")
        self.limite_inicial = limite
        self.limite = limite
        self._reloj = reloj
        self._acumulado = Decimal(0)      # tiempo contado antes de la última reanudación
        self._desde = None                # instante de la última reanudación (None: parado)
        self.ampliaciones: list = []      # segundos añadidos, en orden

    def _ahora(self) -> Decimal:
        return _seg(self._reloj(), "reloj")

    @property
    def en_marcha(self) -> bool:
        return self._desde is not None

    def arranca(self) -> None:
        if self._desde is None:
            self._desde = self._ahora()

    def pausa(self) -> None:
        if self._desde is not None:
            self._acumulado += self._ahora() - self._desde
            self._desde = None

    def transcurrido(self) -> Decimal:
        extra = (self._ahora() - self._desde) if self._desde is not None else Decimal(0)
        return self._acumulado + extra

    def restante(self) -> Decimal:
        """Segundos que quedan (0 si se agotó)."""
        return max(Decimal(0), self.limite - self.transcurrido())

    def exceso(self) -> Decimal:
        """Segundos pasados del límite (0 si no se agotó)."""
        return max(Decimal(0), self.transcurrido() - self.limite)

    @property
    def agotado(self) -> bool:
        return self.transcurrido() >= self.limite

    def amplia(self, segundos=None, porcentaje=None) -> Decimal:
        """Suma ``segundos`` o ``porcentaje`` % del límite inicial. Devuelve lo sumado."""
        if (segundos is None) == (porcentaje is None):
            raise EntradaInvalida("amplía en segundos o en porcentaje (uno de los dos)")
        extra = (_seg(segundos, "ampliación") if segundos is not None
                 else self.limite_inicial * _seg(porcentaje, "porcentaje") / 100)
        if extra <= 0:
            raise EntradaInvalida("la ampliación tiene que ser mayor que cero")
        self.limite += extra
        self.ampliaciones.append(extra)
        return extra


def formatea(segundos) -> str:
    """``h:mm:ss`` o ``m:ss`` de los segundos **enteros por arriba** (lo que queda
    se redondea hacia arriba: 0,2 s es «0:01», no «0:00» antes de agotarse)."""
    s = _seg(segundos, "segundos")
    if s < 0:
        raise EntradaInvalida("no hay tiempo negativo")
    from decimal import ROUND_CEILING
    total = int(s.to_integral_value(rounding=ROUND_CEILING))   # «//» de Decimal trunca hacia 0
    h, resto = divmod(total, 3600)
    m, seg = divmod(resto, 60)
    return f"{h}:{m:02d}:{seg:02d}" if h else f"{m}:{seg:02d}"


__all__ = ["Cronometro", "formatea"]
