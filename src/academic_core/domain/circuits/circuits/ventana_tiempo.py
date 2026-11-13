# SPDX-License-Identifier: MIT
"""CI-7 ola 38 (§8.9.3): zoom sincronizado v(t) + espectro.

El §8.9.3 pide zooms **sincronizados** entre gráficas relacionadas. Para
v(t) y su espectro el vínculo no es «el mismo eje» (uno es tiempo, el otro
frecuencia) sino «el espectro es el del tramo de tiempo que se ve»: al hacer
zoom en v(t), el espectro se recalcula sobre ese tramo (como la FFT de un
osciloscopio, que analiza la pantalla).

:func:`recorta` devuelve las muestras ``(t, v)`` con ``lo ≤ t ≤ hi``. Es un
recorte **sin interpolar**: las muestras son las de la traza, no se inventan
extremos. Si quedan menos de ``minimo`` muestras (por defecto 8) no hay
espectro con sentido y se devuelve ``None`` con el motivo.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cursores import _dec

MINIMO_POR_DEFECTO = 8


def recorta(tiempos, valores, lo, hi, minimo: int = MINIMO_POR_DEFECTO):
    """``(tiempos, valores, motivo)`` de las muestras en ``[lo, hi]``.

    ``lo``/``hi`` ``None`` dejan abierto ese lado. Con menos de ``minimo``
    muestras: ``(None, None, motivo)``.
    """
    tiempos, valores = tuple(tiempos), tuple(valores)
    if len(tiempos) != len(valores):
        raise EntradaInvalida("tiempos y valores tienen que tener la misma longitud")
    if minimo < 2:
        raise EntradaInvalida("el mínimo de muestras no puede ser menor que 2")
    a = None if lo is None else _dec(lo, "inicio")
    b = None if hi is None else _dec(hi, "fin")
    if a is not None and b is not None and a > b:
        a, b = b, a
    ts, vs = [], []
    for t, v in zip(tiempos, valores):
        t = _dec(t, "t")
        if (a is None or t >= a) and (b is None or t <= b):
            ts.append(t)
            vs.append(v)
    if len(ts) < minimo:
        return None, None, (f"el tramo visible solo tiene {len(ts)} muestra(s); "
                            f"hacen falta al menos {minimo}")
    return tuple(ts), tuple(vs), ""

