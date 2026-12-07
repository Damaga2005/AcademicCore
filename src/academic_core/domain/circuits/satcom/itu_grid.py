"""Rejillas regulares de los mapas digitales de la UIT e interpolación bilineal (``ae-itu-grid/1``).

Dominio puro: recibe el texto de un mapa ya leído (la descarga y la caché están en
``infrastructure.itu_maps``) y la geometría de su rejilla; no abre ficheros ni red.

Interpolación: bilineal en los cuatro nodos que rodean el punto, Rec. ITU-R P.1144 Anexo 1
§1b (la que citan P.837-7, P.1510-1 y P.839-4). Las filas se convierten a ``Decimal`` solo
cuando se usan (un mapa de P.837-7 tiene más de un millón de valores).

Longitud: si el punto cae fuera del rango de la rejilla se desplaza ±360° (el mapa de P.1510
va de −180° a 180°; el de P.839 de 0° a 360°). Latitud fuera del rango de la rejilla → error.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context

ENGINE_VERSION = "ae-itu-grid/1"

_D = Decimal


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


class ItuGrid:
    """Rejilla regular: fila i ↔ latitud lat_first + i·lat_step; columna j ↔ lon_first + j·lon_step.

    ``lat_step`` puede ser negativo (mapas que empiezan en 90° N)."""

    def __init__(self, *, text: str, lat_first: object, lat_step: object, lon_first: object, lon_step: object,
                 rows: int, columns: int, name: str = "mapa") -> None:
        if not isinstance(text, str):
            raise _fail(ControlStatus.INVALID, f"{name}: se espera el texto del mapa")
        self.name = name
        self.lat_first = _dec(lat_first, "latitud inicial")
        self.lat_step = _dec(lat_step, "paso de latitud")
        self.lon_first = _dec(lon_first, "longitud inicial")
        self.lon_step = _dec(lon_step, "paso de longitud")
        if self.lat_step == 0 or self.lon_step <= 0:
            raise _fail(ControlStatus.INVALID, f"{name}: pasos de rejilla no válidos")
        lines = [ln for ln in text.splitlines() if ln.strip()]
        if len(lines) != rows:
            raise _fail(ControlStatus.INCONSISTENT, f"{name}: {len(lines)} filas, se esperaban {rows}")
        self._lines = lines
        self._rows: dict = {}
        self.rows = rows
        self.columns = columns
        ctx = make_context()
        self.lat_last = ctx.add(self.lat_first, ctx.multiply(rows - 1, self.lat_step))
        self.lon_last = ctx.add(self.lon_first, ctx.multiply(columns - 1, self.lon_step))
        # comprobación barata de forma: primera, central y última fila
        for i in {0, rows // 2, rows - 1}:
            self._row(i)

    def _row(self, i: int) -> tuple:
        row = self._rows.get(i)
        if row is None:
            parts = self._lines[i].split()
            if len(parts) != self.columns:
                raise _fail(ControlStatus.INCONSISTENT,
                            f"{self.name}: la fila {i} tiene {len(parts)} valores, se esperaban {self.columns}")
            try:
                row = tuple(_D(x) for x in parts)
            except ArithmeticError:
                raise _fail(ControlStatus.INCONSISTENT, f"{self.name}: valor no numérico en la fila {i}")
            self._rows[i] = row
        return row

    def node(self, i: int, j: int) -> Decimal:
        return self._row(i)[j]

    def interpolate(self, latitude_deg: object, longitude_deg: object) -> Decimal:
        """Valor bilineal en (lat, lon), P.1144 Anexo 1 §1b."""
        lat = _dec(latitude_deg, "latitud")
        lon = _dec(longitude_deg, "longitud")
        ctx = make_context()
        lo_lat, hi_lat = sorted((self.lat_first, self.lat_last))
        if not (lo_lat <= lat <= hi_lat):
            raise _fail(ControlStatus.INVALID, f"{self.name}: latitud fuera de [{lo_lat}, {hi_lat}]")
        if lon > self.lon_last:
            lon = ctx.subtract(lon, 360)
        elif lon < self.lon_first:
            lon = ctx.add(lon, 360)
        if not (self.lon_first <= lon <= self.lon_last):
            raise _fail(ControlStatus.INVALID, f"{self.name}: longitud fuera de [{self.lon_first}, {self.lon_last}]")
        r = ctx.divide(ctx.subtract(lat, self.lat_first), self.lat_step)
        c = ctx.divide(ctx.subtract(lon, self.lon_first), self.lon_step)
        i0 = min(int(r), self.rows - 2)
        j0 = min(int(c), self.columns - 2)
        fr = ctx.subtract(r, i0)
        fc = ctx.subtract(c, j0)
        one_r = ctx.subtract(1, fr)
        one_c = ctx.subtract(1, fc)
        a, b = self._row(i0), self._row(i0 + 1)
        return ctx.add(ctx.add(ctx.multiply(ctx.multiply(one_r, one_c), a[j0]),
                               ctx.multiply(ctx.multiply(one_r, fc), a[j0 + 1])),
                       ctx.add(ctx.multiply(ctx.multiply(fr, one_c), b[j0]),
                               ctx.multiply(ctx.multiply(fr, fc), b[j0 + 1])))
