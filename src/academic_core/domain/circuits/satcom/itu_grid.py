"""Rejillas regulares de los mapas digitales de la UIT; interpolación bilineal y bicúbica (``ae-itu-grid/2``).

Dominio puro: recibe el texto de un mapa ya leído (la descarga y la caché están en
``infrastructure.itu_maps``) y la geometría de su rejilla; no abre ficheros ni red.

Interpolación: bilineal en los cuatro nodos que rodean el punto, Rec. ITU-R P.1144-13 Anexo
§1b (la que citan P.837-7, P.1510-1 y P.839-4). Las filas se convierten a ``Decimal`` solo
cuando se usan (un mapa de P.837-7 tiene más de un millón de valores).

Bicúbica (``interpolate_bicubic``, la que piden P.1511-3 y otras con 16 nodos): Rec. ITU-R
P.1144-13 (11/2025) Anexo §2: interpolación por filas con el núcleo
K(δ) = (a+2)|δ|³ − (a+3)|δ|² + 1 (|δ| ≤ 1), a|δ|³ − 5a|δ|² + 8a|δ| − 4a (1 ≤ |δ| ≤ 2), 0 (|δ| ≥ 2),
a = −0,5, y luego por columnas sobre los cuatro valores de fila. Contrastado con ese texto y con
los 30 valores oficiales de la hoja «P.1511 TOPO».

Longitud: si el punto cae fuera del rango útil de la rejilla se desplaza ±360° (el mapa de
P.1510 va de −180° a 180°; el de P.839 de 0° a 360°). Latitud fuera del rango → error.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context

ENGINE_VERSION = "ae-itu-grid/2"

_D = Decimal


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


_KEYS_A = _D("-0.5")


def _keys(x: Decimal, ctx) -> Decimal:
    """Núcleo cúbico de Keys (a = −0,5) en |x| < 2; 0 fuera."""
    x = abs(x)
    a = _KEYS_A
    x2 = ctx.multiply(x, x)
    x3 = ctx.multiply(x2, x)
    if x <= 1:   # (a+2)|x|³ − (a+3)|x|² + 1
        return ctx.add(ctx.subtract(ctx.multiply(ctx.add(a, 2), x3), ctx.multiply(ctx.add(a, 3), x2)), 1)
    if x < 2:    # a|x|³ − 5a|x|² + 8a|x| − 4a
        return ctx.subtract(ctx.add(ctx.subtract(ctx.multiply(a, x3), ctx.multiply(ctx.multiply(5, a), x2)),
                                    ctx.multiply(ctx.multiply(8, a), x)), ctx.multiply(4, a))
    return _D(0)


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

    def keep_near(self, latitude_deg: object, rows: int = 6) -> ItuGrid:
        """Suelta el texto de las filas lejos de esa latitud (un mapa ocupa varios MB). Pedir después una de ellas falla."""
        at = int((_dec(latitude_deg, "latitud") - self.lat_first) / self.lat_step)
        keep = range(at - rows, at + rows + 1)
        self._lines = [line if i in keep else "" for i, line in enumerate(self._lines)]
        self._rows = {i: row for i, row in self._rows.items() if i in keep}
        return self

    def node(self, i: int, j: int) -> Decimal:
        return self._row(i)[j]

    def bilinear_nodes(self, latitude_deg: object, longitude_deg: object) -> tuple:
        """Los cuatro nodos que rodean (lat, lon) y sus pesos bilineales, P.1144 Anexo §1b:
        ((i, j, peso), …) en el orden (R, C), (R, C+1), (R+1, C), (R+1, C+1)."""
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
        return ((i0, j0, ctx.multiply(one_r, one_c)), (i0, j0 + 1, ctx.multiply(one_r, fc)),
                (i0 + 1, j0, ctx.multiply(fr, one_c)), (i0 + 1, j0 + 1, ctx.multiply(fr, fc)))

    def node_coordinates(self, i: int, j: int) -> tuple:
        """(lat, lon) del nodo (i, j)."""
        ctx = make_context()
        return (ctx.add(self.lat_first, ctx.multiply(i, self.lat_step)),
                ctx.add(self.lon_first, ctx.multiply(j, self.lon_step)))

    def interpolate(self, latitude_deg: object, longitude_deg: object) -> Decimal:
        """Valor bilineal en (lat, lon), P.1144 Anexo §1b."""
        ctx = make_context()
        (a, b, c, d) = self.bilinear_nodes(latitude_deg, longitude_deg)
        return ctx.add(ctx.add(ctx.multiply(a[2], self.node(a[0], a[1])), ctx.multiply(b[2], self.node(b[0], b[1]))),
                       ctx.add(ctx.multiply(c[2], self.node(c[0], c[1])), ctx.multiply(d[2], self.node(d[0], d[1]))))

    def interpolate_bicubic(self, latitude_deg: object, longitude_deg: object) -> Decimal:
        """Valor bicúbico (Keys, a = −0,5) en (lat, lon) con los 16 nodos vecinos.

        Rango útil: fila y columna fraccionarias en [1, n − 2]; los 16 nodos i0−1…i0+2 deben
        existir (en r = n − 2 exacto se toma i0 = n − 3 con fracción 1). Los mapas de P.1511 traen
        filas y columnas de envoltura para ello."""
        lat = _dec(latitude_deg, "latitud")
        lon = _dec(longitude_deg, "longitud")
        ctx = make_context()
        r = ctx.divide(ctx.subtract(lat, self.lat_first), self.lat_step)
        if not (1 <= r <= self.rows - 2):
            raise _fail(ControlStatus.INVALID, f"{self.name}: latitud fuera del rango útil de la rejilla")
        lon_lo = ctx.add(self.lon_first, self.lon_step)
        lon_hi = ctx.add(self.lon_first, ctx.multiply(self.columns - 2, self.lon_step))
        if lon > lon_hi:
            lon = ctx.subtract(lon, 360)
        elif lon < lon_lo:
            lon = ctx.add(lon, 360)
        if not (lon_lo <= lon <= lon_hi):
            raise _fail(ControlStatus.INVALID, f"{self.name}: longitud fuera de [{lon_lo}, {lon_hi}]")
        c = ctx.divide(ctx.subtract(lon, self.lon_first), self.lon_step)
        i0 = min(int(r), self.rows - 3)
        j0 = min(int(c), self.columns - 3)
        fr = ctx.subtract(r, i0)
        fc = ctx.subtract(c, j0)
        wr = [_keys(ctx.subtract(d, fr), ctx) for d in (-1, 0, 1, 2)]
        wc = [_keys(ctx.subtract(d, fc), ctx) for d in (-1, 0, 1, 2)]
        total = _D(0)
        for di, w_r in zip((-1, 0, 1, 2), wr):
            row = self._row(i0 + di)
            acc = _D(0)
            for dj, w_c in zip((-1, 0, 1, 2), wc):
                acc = ctx.add(acc, ctx.multiply(w_c, row[j0 + dj]))
            total = ctx.add(total, ctx.multiply(w_r, acc))
        return total


def interpolate_exceedance(probability_grids: dict, probability_percent: object, latitude_deg: object,
                           longitude_deg: object, *, label: str = "mapa") -> Decimal:
    """Valor excedido el p %: bilineal en los dos mapas de probabilidad que rodean p y lineal en
    el valor frente a log10 p (procedimiento común de P.840-9 §4.2.1, P.453-14 §2.2 y P.836-6
    pasos a, c, g sin el escalado en altura). ``probability_grids`` = {p (Decimal, %) → ItuGrid}.
    p fuera del rango de los mapas → UNSUPPORTED."""
    if not isinstance(probability_grids, Mapping) or len(probability_grids) < 2 \
            or not all(isinstance(k, Decimal) for k in probability_grids):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera {{p (Decimal) → ItuGrid}} con al menos dos mapas")
    p = _dec(probability_percent, "probabilidad")
    ps = sorted(probability_grids)
    if not (ps[0] <= p <= ps[-1]):
        raise _fail(ControlStatus.UNSUPPORTED, f"{label}: p fuera del rango de los mapas [{ps[0]}, {ps[-1]}] %")

    def grid(k: Decimal) -> ItuGrid:   # el mapa se pide solo si se usa (pueden cargarse bajo demanda)
        g = probability_grids[k]
        if not isinstance(g, ItuGrid):
            raise _fail(ControlStatus.INVALID, f"{label}: el mapa de p = {k} % no es un ItuGrid")
        return g

    if p in probability_grids:
        return grid(p).interpolate(latitude_deg, longitude_deg)
    below = max(k for k in ps if k < p)
    above = min(k for k in ps if k > p)
    return log_probability_interpolation(p, below, above, grid(below).interpolate(latitude_deg, longitude_deg),
                                         grid(above).interpolate(latitude_deg, longitude_deg))


def log_probability_interpolation(p: Decimal, p_below: Decimal, p_above: Decimal, v_below: Decimal,
                                  v_above: Decimal) -> Decimal:
    """Interpolación lineal de v frente a log10 p entre (p_below, v_below) y (p_above, v_above)."""
    ctx = make_context()
    w = ctx.divide(ctx.subtract(ctx.log10(p), ctx.log10(p_below)),
                   ctx.subtract(ctx.log10(p_above), ctx.log10(p_below)))
    return ctx.add(v_below, ctx.multiply(w, ctx.subtract(v_above, v_below)))
