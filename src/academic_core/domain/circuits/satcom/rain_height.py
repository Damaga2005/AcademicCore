"""Altura de lluvia, Rec. ITU-R P.839-4 (``ae-rain-height/1``).

h0: altura media anual de la isoterma de 0 °C sobre el nivel del mar, por interpolación
bilineal en los cuatro nodos más próximos del mapa digital de la Recomendación (rejilla de
1,5°, ``p839_h0``); h_R = h0 + 0,36 km (recomienda 2).

Coordenadas: latitud en [−90°, 90°]; longitud en [−180°, 360°], y las negativas se llevan a
[0°, 360°) sumando 360° (el mapa va de 0° a 360°). La interpolación usa la fórmula bilineal
estándar con los pesos de la celda; P.839-4 no detalla más (la de P.1144 es la misma para una
rejilla regular).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.satcom.p839_h0 import H0_LINES

ENGINE_VERSION = "ae-rain-height/1"

_D = Decimal
_STEP = _D("1.5")
_RAIN_OFFSET_KM = _D("0.36")
_GRID: tuple | None = None


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def _grid() -> tuple:
    global _GRID
    if _GRID is None:
        rows = tuple(tuple(_D(x) for x in line.split()) for line in H0_LINES)
        if len(rows) != 121 or any(len(r) != 241 for r in rows):
            raise _fail(ControlStatus.INCONSISTENT, "mapa h0 con forma inesperada")
        _GRID = rows
    return _GRID


@dataclass(frozen=True)
class RainHeight:
    zero_isotherm_km: Decimal
    rain_height_km: Decimal


def rain_height(*, latitude_deg: object, longitude_deg: object) -> RainHeight:
    """P.839-4: h0 (bilineal en el mapa) y h_R = h0 + 0,36 km."""
    lat = _dec(latitude_deg, "latitud")
    lon = _dec(longitude_deg, "longitud")
    if not (-90 <= lat <= 90):
        raise _fail(ControlStatus.INVALID, "−90° ≤ latitud ≤ 90°")
    if not (-180 <= lon <= 360):
        raise _fail(ControlStatus.INVALID, "−180° ≤ longitud ≤ 360°")
    ctx = make_context()
    if lon < 0:
        lon = ctx.add(lon, 360)
    g = _grid()
    r = ctx.divide(ctx.subtract(90, lat), _STEP)        # fila fraccionaria (0 = 90° N)
    c = ctx.divide(lon, _STEP)                          # columna fraccionaria (0 = 0° E)
    i0 = min(int(r), 119)
    j0 = min(int(c), 239)
    fr = ctx.subtract(r, i0)
    fc = ctx.subtract(c, j0)
    one_r = ctx.subtract(1, fr)
    one_c = ctx.subtract(1, fc)
    h0 = ctx.add(ctx.add(ctx.multiply(ctx.multiply(one_r, one_c), g[i0][j0]),
                         ctx.multiply(ctx.multiply(one_r, fc), g[i0][j0 + 1])),
                 ctx.add(ctx.multiply(ctx.multiply(fr, one_c), g[i0 + 1][j0]),
                         ctx.multiply(ctx.multiply(fr, fc), g[i0 + 1][j0 + 1])))
    return RainHeight(h0, ctx.add(h0, _RAIN_OFFSET_KM))
