"""Widget del globo ortográfico del Workbench Aeroespacial.

Capa 224: módulo extraído de aero_advanced.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

from academic_core.ui import theme
import math
from decimal import Decimal
from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget
from .aero_orbit_geometry import _central_angle_deg, _true_anomaly_from_eccentric_deg, _true_anomaly_from_mean_deg, _mean_anomaly_from_eccentric_deg, _eccentric_anomaly_from_mean_deg, _altitude_extremes, _angular_cos, _angular_momentum_vector_km2s, _argument_of_latitude, _argument_of_latitude_rate_deg_s, _ascending_node_unit, _beta_angle_deg, _circular_speed_km_s, _eccentric_anomaly_deg, _eccentric_anomaly_rate_deg_s, _eccentric_anomaly_rate_deg_s_kepler, _equator_crossing_unit, _escape_speed_km_s, _flight_path_angle_deg, _focus_offset_km, _head_altitude_speed, _head_angular_momentum_km2s, _head_radial_transverse_km_s, _head_tangent, _inclination_deg, _kepler_period_s, _kepler_to_sample_period_ratio, _mean_anomaly_deg, _mean_anomaly_rate_deg_s, _mean_motion_rad_s_kepler, _mean_motion_deg_s_kepler, _mean_motion_rad_s_sample, _mean_motion_deg_s_sample, _next_pass_line, _orbit_fraction_completed, _orbit_normal_ra_dec_deg, _orbit_normal_sun_angle_deg, _orbit_period_s, _orbit_plane_points, _perigee_angles_deg, _radial_velocity_km_s_kepler, _flight_path_angle_deg_kepler, _altitude_from_eccentric_km, _angular_momentum_kepler_km2s, _radius_from_eccentric_km, _argument_of_latitude_rate_deg_s_kepler, _mean_anomaly_rate_deg_s_kepler, _altitude_from_mean_km, _flight_path_angle_from_mean_deg, _flight_path_angle_from_true_deg, _radial_velocity_from_mean_km_s, _radial_velocity_from_true_km_s, _radius_from_mean_km, _speed_from_mean_km_s, _time_between_true_anomalies_s, _transverse_velocity_from_mean_km_s, _speed_from_true_km_s, _transverse_velocity_from_true_km_s, _altitude_from_true_km, _radius_from_true_km, _speed_km_s_kepler, _transverse_velocity_km_s_kepler, _raan_deg, _revolutions_per_day, _semilatus_rectum_km, _semimajor_axis_km, _semiminor_axis_km, _solar_declination_deg, _specific_kinetic_energy_km2s2, _specific_orbital_energy_km2s2, _specific_potential_energy_km2s2, _subpoint_angular_speed_deg_s, _subpoint_arc_length_km, _subpoint_ground_speed_km_s, _subpoint_label, _subpoint_rates_deg_s, _subpoint_total_angle_deg, _subpoint_total_arc_km, _sun_to_orbit_plane_angle_deg, _time_since_apogee_s, _time_since_perigee_s, _time_between_mean_anomalies_s, _time_to_apogee_s, _time_to_ascending_node_s, _time_to_descending_node_s, _time_to_perigee_s, _total_specific_energy_km2s2, _track_arc_length_km, _track_time_span_s, _true_anomaly_rate_deg_s, _true_anomaly_rate_deg_s_kepler, _velocity_vector_km_s, _vertex_latitude, _vis_viva_speed_km_s
from .aero_station_geometry import _central_angle_rate_deg_s, _elevation_deg, _head_station_sun_angle_deg, _horizon_margin_deg, _horizon_margin_rate_deg_s, _latlon_to_unit, _position_vector_km, _range_vector_km, _range_vector_rate_km_s, _satellite_sun_elevation_deg, _solar_zenith_angle_deg, _station_azimuth_deg, _station_azimuth_rate_deg_s, _station_direction_from_head, _station_direction_from_head_azimuth_deg, _station_direction_from_head_azimuth_rate_deg_s, _station_direction_from_head_elevation_deg, _station_direction_from_head_elevation_rate_deg_s, _station_direction_rate, _station_east_range_km, _station_east_rate_km_s, _station_elevation_rate_deg_s, _station_horizontal_distance_km, _station_north_range_km, _station_north_rate_km_s, _station_range_km, _station_range_rate_km_s, _station_sun_angle_deg, _station_vertical_range_km, _station_vertical_rate_km_s, _station_zenith_angle_deg, _subsolar_label
from .aero_visibility_geometry import _cap_boundary, _earth_angular_radius_deg, _eclipse_flags, _eclipse_duration_s, _eclipse_max_duration_s, _eclipse_intervals, _eclipse_margin_deg, _eclipse_margin_rate_deg_s, _horizon_cos_psi, _pass_eclipse_summary, _sun_elevation_circle, _time_to_eclipse_entry_s, _time_to_eclipse_exit_s, _visibility_total_duration_s, _visibility_windows


class _GlobeWidget(QWidget):
    """Globo mínimo del workbench: esfera wireframe con retícula lat/lon y la
    trayectoria SGP4 de ejemplo (TLE ISS de los presets), en proyección
    ortográfica con rotación lenta. Tierra esférica, sin rotación terrestre
    ni texturas: es un instrumento de orientación, no un efemérides."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(360, 360)
        self.setAccessibleName("Globo 3D mínimo (wireframe ortográfico)")
        self._view = 0.0
        self._tilt = 0.41
        self._last_pos = None
        self._track_radii = []
        self._station_latlon = (40.4168, -3.7038)  # Madrid (preset declarado)
        self._track_step_s = 300.0
        self._station_unit = _latlon_to_unit(*self._station_latlon)
        try:
            from academic_core.domain.circuits.orbital.ground import sun_position
            sun = sun_position(Decimal("2460300.5"))
            self._sun_dir = tuple(float(v) for v in sun.unit_eci)
        except Exception:
            self._sun_dir = (1.0, 0.0, 0.0)
        self.track_points = []
        try:
            from academic_core.domain.circuits.orbital.advanced_orbit import (
                sgp4_propagate_tle_lines,
            )
            line1 = "1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9000"
            line2 = "2 25544  51.6416 247.4627 0006703  69.9862  25.2906 15.49560530"
            for k in range(19):
                res = sgp4_propagate_tle_lines(
                    line1=line1, line2=line2, dt_s=Decimal(300 * k),
                    whichconst="wgs72")
                pos = tuple(float(v) for v in res.position_m)
                norm = math.sqrt(sum(v * v for v in pos))
                self._track_radii.append(norm)
                self.track_points.append(tuple(v / norm for v in pos))
        except Exception:
            self.track_points = []
        self._refresh_visibility(sample_step_s=300.0)
        self._refresh_eclipse()
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._advance)
        self._timer.start()

    def _apply_drag(self, dx, dy):
        self._view += dx * 0.01
        self._tilt = max(-1.2, min(1.2, self._tilt + dy * 0.01))
        self.update()

    def mousePressEvent(self, event):  # noqa: N802 (qt)
        self._last_pos = event.pos()

    def mouseMoveEvent(self, event):  # noqa: N802 (qt)
        if self._last_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            pos = event.pos()
            self._apply_drag(pos.x() - self._last_pos.x(), pos.y() - self._last_pos.y())
            self._last_pos = pos

    def set_track_from_result(self, result):
        try:
            positions = [tuple(float(v) for v in p) for p in result.position_m]
        except Exception:
            return
        pts = []
        radii = []
        for pos in positions:
            norm = math.sqrt(sum(v * v for v in pos))
            if norm > 0:
                pts.append(tuple(v / norm for v in pos))
                radii.append(norm)
        if pts:
            self.track_points = pts
            self._track_radii = radii
            self._track_step_s = None
            self._refresh_visibility()
            self._refresh_eclipse()
            self.update()

    def _footprint_points(self, index=0):
        if not self.track_points:
            return []
        u = self.track_points[index]
        r_head = self._track_radii[index] if self._track_radii else 7000000.0
        return _cap_boundary(u, _horizon_cos_psi(r_head))

    def set_station(self, lat_deg, lon_deg):
        self._station_latlon = (float(lat_deg), float(lon_deg))
        self._station_unit = _latlon_to_unit(lat_deg, lon_deg)
        self._refresh_visibility(sample_step_s=300.0)
        self.update()

    def _refresh_eclipse(self):
        if not self.track_points:
            self._eclipse_flags = ()
            return
        radii = self._track_radii or [7000000.0] * len(self.track_points)
        self._eclipse_flags = _eclipse_flags(
            self.track_points, radii, self._sun_dir)

    def _draw_shadow_runs(self, painter, cx, cy, radius):
        from academic_core.ui.theme import current_tokens

        painter.setPen(QPen(QColor(current_tokens().secondary), 3))
        run = []
        flags = getattr(self, "_eclipse_flags", ())
        for idx, u in enumerate(self.track_points):
            r = self._rotate(u)
            shaded = idx < len(flags) and flags[idx] and r[2] > 0
            if shaded:
                run.append((cx + radius * r[0], cy - radius * r[1]))
            else:
                if len(run) >= 2:
                    self._stroke(painter, run, cx, cy, radius)
                run = []
        if len(run) >= 2:
            self._stroke(painter, run, cx, cy, radius)

    def _refresh_visibility(self, sample_step_s=None):
        if not self.track_points:
            self._visible_flags = []
            self._visibility_windows = ()
            return
        radii = self._track_radii or [7000000.0] * len(self.track_points)
        self._visible_flags = [
            _angular_cos(self._station_unit, u) >= _horizon_cos_psi(r)
            for u, r in zip(self.track_points, radii)]
        self._visibility_windows = (
            _visibility_windows(self.track_points, radii,
                                self._station_unit, sample_step_s)
            if sample_step_s else ())

    def _draw_visible_runs(self, painter, cx, cy, radius, color):
        pen = QPen(QColor(color), 2)
        painter.setPen(pen)
        run = []
        flags = getattr(self, "_visible_flags", [])
        for idx, u in enumerate(self.track_points):
            r = self._rotate(u)
            visible = idx < len(flags) and flags[idx] and r[2] > 0
            if visible:
                run.append((cx + radius * r[0], cy - radius * r[1]))
            else:
                if len(run) >= 2:
                    self._stroke(painter, run, cx, cy, radius)
                run = []
        if len(run) >= 2:
            self._stroke(painter, run, cx, cy, radius)

    def _station_cap_points(self):
        if not self.track_points:
            return []
        r_head = self._track_radii[0] if self._track_radii else 7000000.0
        return _cap_boundary(self._station_unit,
                             _horizon_cos_psi(r_head))

    def _station_visible(self):
        if not self.track_points:
            return False
        r_head = self._track_radii[0] if self._track_radii else 7000000.0
        return _angular_cos(self._station_unit, self.track_points[0]) \
            >= _horizon_cos_psi(r_head)

    def _station_segment(self, cx, cy, radius):
        if not self.track_points or not self._station_visible():
            return None
        s = self._rotate(self._station_unit)
        h = self._rotate(self.track_points[0])
        if s[2] <= 0 or h[2] <= 0:
            return None
        return ((cx + radius * s[0], cy - radius * s[1]),
                (cx + radius * h[0], cy - radius * h[1]))

    def _terminator_points(self):
        return _sun_elevation_circle(self._sun_dir, 0.0)

    def _night_sample_points(self, cx, cy, radius):
        pts = []
        for lat_deg in range(-87, 88, 6):
            lat = math.radians(lat_deg)
            for lon_deg in range(0, 360, 8):
                lon = math.radians(lon_deg)
                direction = (math.cos(lat) * math.cos(lon),
                             math.cos(lat) * math.sin(lon), math.sin(lat))
                if sum(direction[i] * self._sun_dir[i] for i in range(3)) >= -0.02:
                    continue
                r = self._rotate(direction)
                if r[2] > 0:
                    pts.append((cx + radius * r[0], cy - radius * r[1]))
        return pts

    def _draw_night_shading(self, painter, cx, cy, radius):
        from academic_core.ui.theme import current_tokens

        shade = QColor(current_tokens().ink)
        shade.setAlpha(120)
        painter.setPen(QPen(shade))
        painter.setBrush(shade)
        dot = max(1.6, radius * 0.052)
        for x, y in self._night_sample_points(cx, cy, radius):
            painter.drawEllipse(QPointF(x, y), dot, dot)
        painter.setBrush(Qt.BrushStyle.NoBrush)

    def _draw_sun_arrow(self, painter, cx, cy, radius, tokens):
        s = self._rotate(self._sun_dir)
        if s[2] <= 0:
            return
        from academic_core.ui.theme import current_tokens  # noqa: F401 (tokens llega por parámetro)
        color = tokens.accent
        painter.setPen(QPen(QColor(color), 2))
        ex, ey = cx + 0.82 * radius * s[0], cy - 0.82 * radius * s[1]
        painter.drawLine(QPointF(cx, cy), QPointF(ex, ey))
        painter.drawText(int(ex) + 4, int(ey), "Sol")
    def _advance(self):
        self._view += 0.01
        self.update()

    def _rotate(self, v):
        cv, sv = math.cos(self._view), math.sin(self._view)
        x = cv * v[0] - sv * v[1]
        y = sv * v[0] + cv * v[1]
        tilt = self._tilt
        ct, st = math.cos(tilt), math.sin(tilt)
        return (x, ct * y - st * v[2], st * y + ct * v[2])

    def _draw_front(self, painter, pts3d, cx, cy, radius):
        run = []
        for v in pts3d:
            r = self._rotate(v)
            if r[2] <= 0:
                if len(run) >= 2:
                    self._stroke(painter, run, cx, cy, radius)
                run = []
                continue
            run.append((cx + radius * r[0], cy - radius * r[1]))
        if len(run) >= 2:
            self._stroke(painter, run, cx, cy, radius)

    @staticmethod
    def _stroke(painter, pts, _cx, _cy, _radius):
        path = QPainterPath()
        path.moveTo(QPointF(*pts[0]))
        for pt in pts[1:]:
            path.lineTo(QPointF(*pt))
        painter.drawPath(path)

    def paintEvent(self, event):  # noqa: N802 (qt)
        from academic_core.ui.theme import current_tokens

        p = QPainter(self)
        tokens = current_tokens()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        radius = min(self.width(), self.height()) / 2.0 - 14
        if radius <= 10:
            p.end()
            return
        p.setPen(QColor(tokens.secondary))
        p.drawEllipse(QPointF(cx, cy), radius, radius)
        p.setPen(QPen(QColor(tokens.secondary), 1))
        for lat_deg in (-60, -30, 0, 30, 60):
            lat = math.radians(lat_deg)
            circle = [(math.cos(lat) * math.cos(math.radians(lon)),
                       math.cos(lat) * math.sin(math.radians(lon)),
                       math.sin(lat)) for lon in range(0, 361, 10)]
            self._draw_front(p, circle, cx, cy, radius)
        for lon_deg in range(0, 180, 30):
            lon = math.radians(lon_deg)
            meridian = [(math.cos(math.radians(lat)) * math.cos(lon),
                         math.cos(math.radians(lat)) * math.sin(lon),
                         math.sin(math.radians(lat))) for lat in range(-90, 91, 10)]
            self._draw_front(p, meridian, cx, cy, radius)
        color = tokens.accent
        p.setPen(QPen(QColor(color), 2))
        p.setPen(QPen(QColor(tokens.secondary), 1))
        if self.track_points:
            _n = len(self.track_points)
            for _idx in sorted({0, _n // 4, _n // 2, (3 * _n) // 4, _n - 1}):
                self._draw_front(p, self._footprint_points(_idx), cx, cy, radius)
        for _node_u, _mk in ((_ascending_node_unit(self.track_points), "x"),
                             (_equator_crossing_unit(self.track_points, False), "o")):
            if _node_u is not None:
                _nr2 = self._rotate(_node_u)
                if _nr2[2] > 0:
                    _nx2, _ny2 = cx + radius * _nr2[0], cy - radius * _nr2[1]
                    p.setPen(QPen(QColor(color), 2))
                    if _mk == "x":
                        p.drawLine(QPointF(_nx2 - 5, _ny2 - 5), QPointF(_nx2 + 5, _ny2 + 5))
                        p.drawLine(QPointF(_nx2 - 5, _ny2 + 5), QPointF(_nx2 + 5, _ny2 - 5))
                    else:
                        p.drawEllipse(QPointF(_nx2, _ny2), 4, 4)
        _cap_pen = QPen(QColor(tokens.secondary), 1)
        _cap_pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(_cap_pen)
        self._draw_front(p, self._station_cap_points(), cx, cy, radius)
        _seg = self._station_segment(cx, cy, radius)
        if _seg is not None:
            p.setPen(QPen(QColor(color), 2))
            p.drawLine(QPointF(*_seg[0]), QPointF(*_seg[1]))
            p.setPen(QPen(QColor(tokens.secondary), 1))
        _st = self._rotate(self._station_unit)
        if _st[2] > 0:
            _sx, _sy = cx + radius * _st[0], cy - radius * _st[1]
            p.drawEllipse(QPointF(_sx, _sy), 3, 3)
            p.drawText(int(_sx) + 5, int(_sy), "GS")
        _plane_pen = QPen(QColor(tokens.secondary), 1)
        _plane_pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(_plane_pen)
        self._draw_front(p, _orbit_plane_points(self.track_points), cx, cy, radius)
        _term_pen = QPen(QColor(tokens.secondary), 1)
        _term_pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(_term_pen)
        self._draw_front(p, self._terminator_points(), cx, cy, radius)
        _tw_pen = QPen(QColor(tokens.secondary), 1)
        _tw_pen.setStyle(Qt.PenStyle.DotLine)
        p.setPen(_tw_pen)
        self._draw_front(p, _sun_elevation_circle(self._sun_dir, -6.0), cx, cy, radius)
        self._draw_night_shading(p, cx, cy, radius)
        self._draw_sun_arrow(p, cx, cy, radius, tokens)
        _sub = self._rotate(self._sun_dir)
        if _sub[2] > 0:
            p.setPen(QPen(QColor(color), 2))
            p.drawEllipse(QPointF(cx + radius * _sub[0], cy - radius * _sub[1]), 3, 3)
        if self.track_points:
            self._draw_front(p, self.track_points, cx, cy, radius)
            self._draw_visible_runs(p, cx, cy, radius, color)
            self._draw_shadow_runs(p, cx, cy, radius)
            _node_unit = _ascending_node_unit(self.track_points)
            if _node_unit is not None:
                _nr = self._rotate(_node_unit)
                if _nr[2] > 0:
                    _nx, _ny = cx + radius * _nr[0], cy - radius * _nr[1]
                    p.setPen(QPen(QColor(color), 2))
                    p.drawLine(QPointF(_nx - 5, _ny - 5), QPointF(_nx + 5, _ny + 5))
                    p.drawLine(QPointF(_nx - 5, _ny + 5), QPointF(_nx + 5, _ny - 5))
            p.setPen(QPen(QColor(color), 2))
            for _a, _b in _eclipse_intervals(getattr(self, "_eclipse_flags", ())):
                for _mi in (_a, _b - 1):
                    _mr = self._rotate(self.track_points[_mi])
                    if _mr[2] > 0:
                        _mx, _my = cx + radius * _mr[0], cy - radius * _mr[1]
                        p.drawLine(QPointF(_mx - 4, _my), QPointF(_mx + 4, _my))
                        p.drawLine(QPointF(_mx, _my - 4), QPointF(_mx, _my + 4))
            p.setPen(QPen(QColor(tokens.secondary), 1))
            _summary = _pass_eclipse_summary(
                getattr(self, "_visibility_windows", ()),
                getattr(self, "_eclipse_flags", ()))
            _intervals = _eclipse_intervals(getattr(self, "_eclipse_flags", ()))
            _step_txt = f" ({_intervals[0][0] * self._track_step_s:.0f} s)" if _intervals and getattr(self, "_track_step_s", None) else ""
            _summary = _summary + (
                f"Decl. solar: {_solar_declination_deg(self._sun_dir):.1f}°",
                f"Eclipse: {len(_intervals)} intervalo(s){_step_txt}",
                _next_pass_line(getattr(self, "_visibility_windows", ())),
                f"Subpunto: {_subpoint_label(self.track_points[0])}" if self.track_points else "Subpunto: —")
            _node_unit = _ascending_node_unit(self.track_points)
            _summary = _summary + (
                f"Nodo asc.: {_subpoint_label(_node_unit)}" if _node_unit is not None else "Nodo asc.: —",)
            _dnode = _equator_crossing_unit(self.track_points, False)
            _summary = _summary + (
                f"Nodo desc.: {_subpoint_label(_dnode)}" if _dnode is not None else "Nodo desc.: —",)
            _vert = _vertex_latitude(self.track_points)
            if _vert is not None:
                _summary = _summary + (f"Lat. máx: {_vert[1]:.1f}°",)
            _period = _orbit_period_s(self.track_points,
                                      getattr(self, "_track_step_s", None))
            if _period is not None:
                _summary = _summary + (f"Periodo ≈ {_period / 60.0:.0f} min",)
            _shadow_dur = _eclipse_duration_s(getattr(self, "_eclipse_flags", ()), getattr(self, "_track_step_s", None))
            if _shadow_dur is not None:
                _summary = _summary + (f"Sombra total \u2248 {_shadow_dur:.0f} s",)
            _shadow_max = _eclipse_max_duration_s(getattr(self, "_eclipse_flags", ()), getattr(self, "_track_step_s", None))
            if _shadow_max is not None:
                _summary = _summary + (f"Sombra m\u00e1x. \u2248 {_shadow_max:.0f} s",)
            _vis_dur = _visibility_total_duration_s(getattr(self, "_visibility_windows", ()))
            if getattr(self, "_visibility_windows", ()):
                _summary = _summary + (f"Pases GS total \u2248 {_vis_dur:.0f} s",)
            _arg_lat = _argument_of_latitude(self.track_points)
            if _arg_lat is not None:
                _summary = _summary + (f"Arg. lat.: {_arg_lat:.0f}°",)
            _inc_deg = _inclination_deg(self.track_points)
            if _inc_deg is not None:
                _summary = _summary + (f"Inclinación: {_inc_deg:.1f}°",)
            _ext = _altitude_extremes(self._track_radii)
            if _ext is not None:
                _summary = _summary + (
                    f"Perigeo/Apogeo: {_ext[0]:.0f}/{_ext[1]:.0f} km (e={_ext[2]:.3f})",)
            _beta = _beta_angle_deg(self._sun_dir, self.track_points)
            if _beta is not None:
                _summary = _summary + (f"Beta: {_beta:.1f}°",)
            _raan = _raan_deg(self.track_points)
            if _raan is not None:
                _summary = _summary + (f"AR nodo: {_raan:.1f}°",)
            if self.track_points and self._track_radii:
                _summary = _summary + (f"Alcance GS: {_station_range_km(self._station_unit, self.track_points[0], self._track_radii[0]):.0f} km",)
            _pa = _perigee_angles_deg(self.track_points, self._track_radii)
            if _pa is not None and _ext is not None and _ext[2] >= 0.01:
                _summary = _summary + (f"ω/ν perigeo: {_pa[0]:.0f}°/{_pa[1]:.0f}° (e≥0,01)",)
            if self.track_points and self._track_radii:
                _az = _station_azimuth_deg(self._station_unit,
                                             self.track_points[0],
                                             self._track_radii[0])
                if _az is not None:
                    _summary = _summary + (f"Acimut GS: {_az:.0f}°",)
                _marg = _eclipse_margin_deg(self.track_points[0],
                                            self._track_radii[0],
                                            self._sun_dir)
                if _marg is not None:
                    _summary = _summary + (f"Margen sombra: {_marg:+.1f}°",)
            _arc = _track_arc_length_km(self.track_points, self._track_radii)
            if _arc is not None:
                _summary = _summary + (f"Trayectoria: {_arc:.0f} km",)
            _sma = _semimajor_axis_km(self._track_radii)
            if _sma is not None:
                _summary = _summary + (f"Semieje ≈ {_sma:.0f} km",)
            _tnode = _time_to_ascending_node_s(self.track_points, getattr(self, "_track_step_s", None))
            if _tnode is not None:
                _summary = _summary + (f"Nodo asc. en: {_tnode:.0f} s",)
            _hmom = _head_angular_momentum_km2s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _hmom is not None:
                _summary = _summary + (f"h cabeza: {_hmom:.0f} km²/s",)
            if _ext is not None and _ext[2] >= 0.01:
                _ma = _mean_anomaly_deg(self.track_points,
                                        self._track_radii)
                if _ma is not None:
                    _summary = _summary + (f"Anomalía media: {_ma:.0f}°",)
            _rev = _revolutions_per_day(self.track_points, getattr(self, "_track_step_s", None))
            if _rev is not None:
                _summary = _summary + (f"Rev/día: {_rev:.1f}",)
            if _ext is not None and _ext[2] >= 0.01:
                _tper = _time_since_perigee_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _tper is not None:
                    _summary = _summary + (f"Desde perigeo: {_tper:.0f} s",)
            _tdesc = _time_to_descending_node_s(self.track_points, getattr(self, "_track_step_s", None))
            if _tdesc is not None:
                _summary = _summary + (f"Nodo desc. en: {_tdesc:.0f} s",)
            if _ext is not None and _ext[2] >= 0.01:
                _tper2 = _time_to_perigee_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _tper2 is not None:
                    _summary = _summary + (f"Perigeo en: {_tper2:.0f} s",)
            if _ext is not None and _ext[2] >= 0.01:
                _tap = _time_to_apogee_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _tap is not None:
                    _summary = _summary + (f"Apogeo en: {_tap:.0f} s",)
                _tsap = _time_since_apogee_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _tsap is not None:
                    _summary = _summary + (f"Desde apogeo: {_tsap:.0f} s",)
            _fpa = _flight_path_angle_deg(self.track_points, self._track_radii)
            if _fpa is not None:
                _summary = _summary + (f"Ángulo vuelo: {_fpa:+.1f}°",)
            _subsol = _subsolar_label(self._sun_dir)
            if _subsol is not None:
                _summary = _summary + (f"Subsolar: {_subsol}",)
            _rvt = _head_radial_transverse_km_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _rvt is not None:
                _summary = _summary + (f"Vr/Vt cuerda: {_rvt[0]:+.2f}/{_rvt[1]:.2f} km/s",)
            _e_radial = _eccentric_anomaly_deg(self.track_points, self._track_radii)
            _ext_rad = _altitude_extremes(self._track_radii)
            if _e_radial is not None and _ext_rad is not None and _ext_rad[2] >= 0.01:
                _vr_k = _radial_velocity_km_s_kepler(_e_radial, _ext_rad[2], self._track_radii)
                if _vr_k is not None:
                    _summary = _summary + (f"Vr Kepler: {_vr_k:+.2f} km/s",)
                _vt_k = _transverse_velocity_km_s_kepler(_e_radial, _ext_rad[2], self._track_radii)
                if _vt_k is not None:
                    _summary = _summary + (f"Vt Kepler: {_vt_k:.2f} km/s",)
                _v_k = _speed_km_s_kepler(_e_radial, _ext_rad[2], self._track_radii)
                if _v_k is not None:
                    _summary = _summary + (f"Velocidad Kepler: {_v_k:.2f} km/s",)
                _gam_k = _flight_path_angle_deg_kepler(_e_radial, _ext_rad[2], self._track_radii)
                if _gam_k is not None:
                    _summary = _summary + (f"Ángulo de vuelo Kepler: {_gam_k:+.2f}°",)
                _r_k = _radius_from_eccentric_km(_e_radial, _ext_rad[2], self._track_radii)
                if _r_k is not None:
                    _summary = _summary + (f"Radio Kepler: {_r_k:.0f} km",)
                _alt_k = _altitude_from_eccentric_km(_e_radial, _ext_rad[2], self._track_radii)
                if _alt_k is not None:
                    _summary = _summary + (f"Alt. Kepler: {_alt_k:.0f} km",)
                _h_k = _angular_momentum_kepler_km2s(_ext_rad[2], self._track_radii)
                if _h_k is not None:
                    _summary = _summary + (f"h Kepler: {_h_k:.0f} km²/s",)
                _pa_r = _perigee_angles_deg(self.track_points, self._track_radii)
                if _pa_r is not None:
                    _r_nu = _radius_from_true_km(_pa_r[1], _ext_rad[2], self._track_radii)
                    if _r_nu is not None:
                        _summary = _summary + (f"Radio Kepler \u03bd: {_r_nu:.0f} km",)
                if _pa_r is not None:
                    _alt_nu = _altitude_from_true_km(_pa_r[1], _ext_rad[2], self._track_radii)
                    if _alt_nu is not None:
                        _summary = _summary + (f"Alt. Kepler \u03bd: {_alt_nu:.0f} km",)
                if _pa_r is not None:
                    _vr_nu = _radial_velocity_from_true_km_s(_pa_r[1], _ext_rad[2], self._track_radii)
                    if _vr_nu is not None:
                        _summary = _summary + (f"Vr Kepler \u03bd: {_vr_nu:+.2f} km/s",)
                    _vt_nu = _transverse_velocity_from_true_km_s(_pa_r[1], _ext_rad[2], self._track_radii)
                    if _vt_nu is not None:
                        _summary = _summary + (f"Vt Kepler \u03bd: {_vt_nu:.2f} km/s",)
                    _v_nu = _speed_from_true_km_s(_pa_r[1], _ext_rad[2], self._track_radii)
                    if _v_nu is not None:
                        _summary = _summary + (f"Velocidad Kepler \u03bd: {_v_nu:.2f} km/s",)
                    _gam_nu = _flight_path_angle_from_true_deg(_pa_r[1], _ext_rad[2], self._track_radii)
                    if _gam_nu is not None:
                        _summary = _summary + (f"Ángulo de vuelo Kepler \u03bd: {_gam_nu:+.2f}°",)
                _m_h2 = _mean_anomaly_deg(self.track_points, self._track_radii)
                if _m_h2 is not None:
                    _r_m = _radius_from_mean_km(_m_h2, _ext_rad[2], self._track_radii)
                    if _r_m is not None:
                        _summary = _summary + (f"Radio Kepler M: {_r_m:.0f} km",)
                    _alt_m = _altitude_from_mean_km(_m_h2, _ext_rad[2], self._track_radii)
                    if _alt_m is not None:
                        _summary = _summary + (f"Alt. Kepler M: {_alt_m:.0f} km",)
                    _vr_m = _radial_velocity_from_mean_km_s(_m_h2, _ext_rad[2], self._track_radii)
                    if _vr_m is not None:
                        _summary = _summary + (f"Vr Kepler M: {_vr_m:+.2f} km/s",)
                    _vt_m = _transverse_velocity_from_mean_km_s(_m_h2, _ext_rad[2], self._track_radii)
                    if _vt_m is not None:
                        _summary = _summary + (f"Vt Kepler M: {_vt_m:.2f} km/s",)
                    _v_m = _speed_from_mean_km_s(_m_h2, _ext_rad[2], self._track_radii)
                    if _v_m is not None:
                        _summary = _summary + (f"Velocidad Kepler M: {_v_m:.2f} km/s",)
                    _gam_m = _flight_path_angle_from_mean_deg(_m_h2, _ext_rad[2], self._track_radii)
                    if _gam_m is not None:
                        _summary = _summary + (f"Ángulo de vuelo Kepler M: {_gam_m:+.2f}°",)
            if self.track_points and self._track_radii:
                _el_head = _elevation_deg(self._station_unit, self.track_points[0], self._track_radii[0])
                _summary = _summary + (f"Elev. GS: {_el_head:+.1f}°",)
            _rr = _station_range_rate_km_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _rr is not None:
                _summary = _summary + (f"Vel. radial GS: {_rr:+.2f} km/s",)
            if self.track_points and self._track_radii:
                _ear = _earth_angular_radius_deg(self._track_radii[0])
                if _ear is not None:
                    _summary = _summary + (f"Radio ang. Tierra: {_ear:.1f}°",)
                _selev = _satellite_sun_elevation_deg(self.track_points[0], self._sun_dir)
                if _selev is not None:
                    _summary = _summary + (f"Elev. solar sat.: {_selev:+.1f}°",)
            _rates = _subpoint_rates_deg_s(self.track_points, getattr(self, "_track_step_s", None))
            if _rates is not None:
                _summary = _summary + (f"Tasa lat/lon: {_rates[0] * 60:+.2f}/{_rates[1] * 60:+.2f} °/min",)
            _kep = _kepler_period_s(self._track_radii)
            if _kep is not None:
                _summary = _summary + (f"Periodo Kepler: {_kep / 60.0:.1f} min",)
            if self.track_points and self._track_radii:
                _vv = _vis_viva_speed_km_s(self._track_radii[0], self._track_radii)
                if _vv is not None:
                    _summary = _summary + (f"v vis-viva: {_vv:.2f} km/s",)
                _eps = _specific_orbital_energy_km2s2(self._track_radii)
                if _eps is not None:
                    _summary = _summary + (f"Energía espec.: {_eps:.1f} km²/s²",)
            _paxis = _semilatus_rectum_km(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _paxis is not None:
                _summary = _summary + (f"Semilato recto: {_paxis:.0f} km",)
            if self.track_points and self._track_radii:
                _vcirc = _circular_speed_km_s(self._track_radii[0])
                _vesc = _escape_speed_km_s(self._track_radii[0])
                if _vcirc is not None and _vesc is not None:
                    _summary = _summary + (f"v circ/esc: {_vcirc:.2f}/{_vesc:.2f} km/s",)
            _baxis = _semiminor_axis_km(self._track_radii)
            _coff = _focus_offset_km(self._track_radii)
            if _baxis is not None and _coff is not None:
                _summary = _summary + (f"Semieje menor/foco: {_baxis:.0f}/{_coff:.0f} km",)
            if _ext is not None and _ext[2] >= 0.01:
                _nur = _true_anomaly_rate_deg_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                _pa_nu = _perigee_angles_deg(self.track_points, self._track_radii)
                if _pa_nu is not None:
                    _nur_k = _true_anomaly_rate_deg_s_kepler(_pa_nu[1], _ext[2], self._track_radii)
                    if _nur_k is not None:
                        _summary = _summary + (f"Tasa \u03bd Kepler: {_nur_k:.4f} \u00b0/s",)
                    _urat_k = _argument_of_latitude_rate_deg_s_kepler(_pa_nu[1], _ext[2], self._track_radii)
                    if _urat_k is not None:
                        _summary = _summary + (f"Tasa u Kepler: {_urat_k:.4f} \u00b0/s",)
                if _nur is not None:
                    _summary = _summary + (f"Tasa ν: {_nur:.4f} °/s",)
            if _ext is not None and _ext[2] >= 0.01:
                _mr = _mean_anomaly_rate_deg_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                if _mr is not None:
                    _summary = _summary + (f"Tasa M: {_mr:.4f} °/s",)
            if _ext is not None and _ext[2] >= 0.01:
                _eanom = _eccentric_anomaly_deg(self.track_points, self._track_radii)
                if _eanom is not None:
                    _summary = _summary + (f"Anomalía excéntrica: {_eanom:.0f}°",)
            if _ext is not None and _ext[2] >= 0.01:
                _er = _eccentric_anomaly_rate_deg_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
                _e_k = _eccentric_anomaly_deg(self.track_points, self._track_radii)
                if _e_k is not None:
                    _er_k = _eccentric_anomaly_rate_deg_s_kepler(_e_k, _ext[2], self._track_radii)
                    if _er_k is not None:
                        _summary = _summary + (f"Tasa E Kepler: {_er_k:.4f} \u00b0/s",)
                if _er is not None:
                    _summary = _summary + (f"Tasa E: {_er:.4f} °/s",)
            _urat = _argument_of_latitude_rate_deg_s(self.track_points, getattr(self, "_track_step_s", None))
            if _urat is not None:
                _summary = _summary + (f"Tasa u: {_urat:.4f} °/s",)
            _azr = _station_azimuth_rate_deg_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _azr is not None:
                _summary = _summary + (f"Tasa acimut GS: {_azr:+.4f} °/s",)
            _elr = _station_elevation_rate_deg_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _elr is not None:
                _summary = _summary + (f"Tasa elev. GS: {_elr:+.4f} °/s",)
            if self.track_points and self._track_radii:
                _psi = _central_angle_deg(self._station_unit, self.track_points[0])
                _hmarg = _horizon_margin_deg(self._station_unit, self.track_points[0], self._track_radii[0])
                _summary = _summary + (f"Ángulo central GS: {_psi:.1f}°", f"Margen horizonte: {_hmarg:+.1f}°")
            _psir = _central_angle_rate_deg_s(self._station_unit, self.track_points, getattr(self, "_track_step_s", None))
            if _psir is not None:
                _summary = _summary + (f"Tasa ψ GS: {_psir:+.4f} °/s",)
            _hmr = _horizon_margin_rate_deg_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _hmr is not None:
                _summary = _summary + (f"Tasa margen hor.: {_hmr:+.4f} °/s",)
            if self.track_points and self._track_radii:
                _hdist = _station_horizontal_distance_km(self._station_unit, self.track_points[0], self._track_radii[0])
                if _hdist is not None:
                    _summary = _summary + (f"Dist. horiz. GS: {_hdist:.0f} km",)
                _zang = _station_zenith_angle_deg(self._station_unit, self.track_points[0], self._track_radii[0])
                _summary = _summary + (f"Áng. cenital GS: {_zang:.1f}°",)
            if self.track_points and self._track_radii:
                _vrange = _station_vertical_range_km(self._station_unit, self.track_points[0], self._track_radii[0])
                _summary = _summary + (f"Altura vert. GS: {_vrange:+.0f} km",)
            if self.track_points and self._track_radii:
                _nrange = _station_north_range_km(self._station_unit, self.track_points[0], self._track_radii[0])
                _erange = _station_east_range_km(self._station_unit, self.track_points[0], self._track_radii[0])
                if _nrange is not None and _erange is not None:
                    _summary = _summary + (f"Alcance N/E: {_nrange:+.0f}/{_erange:+.0f} km",)
            _nr = _station_north_rate_km_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            _er = _station_east_rate_km_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _nr is not None and _er is not None:
                _summary = _summary + (f"Tasa N/E GS: {_nr:+.2f}/{_er:+.2f} km/s",)
            _vr = _station_vertical_rate_km_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _vr is not None:
                _summary = _summary + (f"Tasa vert. GS: {_vr:+.2f} km/s",)
            _gspeed = _subpoint_ground_speed_km_s(self.track_points, getattr(self, "_track_step_s", None))
            if _gspeed is not None:
                _summary = _summary + (f"Vel. superficie: {_gspeed:.2f} km/s",)
            _angsp = _subpoint_angular_speed_deg_s(self.track_points, getattr(self, "_track_step_s", None))
            if _angsp is not None:
                _summary = _summary + (f"Vel. angular subp.: {_angsp:.4f} °/s",)
            _arc1 = _subpoint_arc_length_km(self.track_points)
            if _arc1 is not None:
                _summary = _summary + (f"Arco 1er intervalo: {_arc1:.0f} km",)
            _totang = _subpoint_total_angle_deg(self.track_points)
            _totarc = _subpoint_total_arc_km(self.track_points)
            if _totang is not None and _totarc is not None:
                _summary = _summary + (f"Recorrido subp.: {_totang:.1f}°", f"Arco total subp.: {_totarc:.0f} km")
            _radec = _orbit_normal_ra_dec_deg(self.track_points)
            if _radec is not None:
                _ra_txt = f"{_radec[0]:.0f}° " if _radec[0] is not None else ""
                _summary = _summary + (f"Momento ang.: {_ra_txt}Dec {_radec[1]:+.1f}°",)
            _ofrac = _orbit_fraction_completed(self.track_points)
            _span = _track_time_span_s(self.track_points, getattr(self, "_track_step_s", None))
            if _ofrac is not None and _span is not None:
                _summary = _summary + (f"Fracción orbital: {_ofrac:.3f}", f"Span muestras: {_span:.0f} s")
            _hvec = _angular_momentum_vector_km2s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _hvec is not None:
                _summary = _summary + (f"h vec.: {_hvec[0]:.0f}/{_hvec[1]:.0f}/{_hvec[2]:.0f} km²/s",)
            _vvec = _velocity_vector_km_s(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _vvec is not None:
                _summary = _summary + (f"v vec.: {_vvec[0]:+.2f}/{_vvec[1]:+.2f}/{_vvec[2]:+.2f} km/s",)
            _ke = _specific_kinetic_energy_km2s2(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _ke is not None and self._track_radii:
                _pe = _specific_potential_energy_km2s2(self._track_radii[0])
                if _pe is not None:
                    _summary = _summary + (f"Energías eC/eP: {_ke:.1f}/{_pe:.1f} km²/s²",)
            _etot = _total_specific_energy_km2s2(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _etot is not None:
                _summary = _summary + (f"Energía total: {_etot:.1f} km²/s²",)
            _emr = _eclipse_margin_rate_deg_s(self.track_points, self._track_radii, self._sun_dir, getattr(self, "_track_step_s", None))
            if _emr is not None:
                _summary = _summary + (f"Tasa margen eclipse: {_emr:+.4f} °/s",)
            _tentry = _time_to_eclipse_entry_s(self.track_points, self._track_radii, self._sun_dir, getattr(self, "_track_step_s", None))
            if _tentry is not None and _tentry > 0:
                _summary = _summary + (f"Sombra en: {_tentry:.0f} s",)
            _texit = _time_to_eclipse_exit_s(self.track_points, self._track_radii, self._sun_dir, getattr(self, "_track_step_s", None))
            if _texit is not None and _texit > 0:
                _summary = _summary + (f"Sombra sale en: {_texit:.0f} s",)
            _nmean = _mean_motion_deg_s_kepler(self._track_radii)
            if _nmean is not None:
                _summary = _summary + (f"Mov. medio Kepler: {_nmean:.4f} °/s",)
            _nrad = _mean_motion_rad_s_kepler(self._track_radii)
            if _nrad is not None:
                _summary = _summary + (f"Mov. medio rad/s: {_nrad:.6e} rad/s",)
            _mdot_k = _mean_anomaly_rate_deg_s_kepler(self._track_radii)
            if _mdot_k is not None:
                _summary = _summary + (f"Tasa M Kepler: {_mdot_k:.4f} \u00b0/s",)
            _pratio = _kepler_to_sample_period_ratio(self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _pratio is not None:
                _summary = _summary + (f"T. Kepler/muestras: {_pratio:.3f}",)
            _nsamp = _mean_motion_deg_s_sample(self.track_points, getattr(self, "_track_step_s", None))
            if _nsamp is not None:
                _summary = _summary + (f"Mov. medio muestras: {_nsamp:.4f} °/s",)
            _nsrad = _mean_motion_rad_s_sample(self.track_points, getattr(self, "_track_step_s", None))
            if _nsrad is not None:
                _summary = _summary + (f"Mov. medio muestras rad/s: {_nsrad:.6e} rad/s",)
            if self.track_points:
                _szen = _solar_zenith_angle_deg(self.track_points[0], self._sun_dir)
                if _szen is not None:
                    _summary = _summary + (f"Cenit solar: {_szen:.1f}°",)
            if self.track_points and self._track_radii:
                _posv = _position_vector_km(self.track_points[0], self._track_radii[0])
                _rngv = _range_vector_km(self._station_unit, self.track_points[0], self._track_radii[0])
                _summary = _summary + (f"Posición cabeza: {_posv[0]:.0f}/{_posv[1]:.0f}/{_posv[2]:.0f} km", f"Alcance vec.: {_rngv[0]:+.0f}/{_rngv[1]:+.0f}/{_rngv[2]:+.0f} km")
            if self.track_points and self._track_radii:
                _sdir = _station_direction_from_head(self._station_unit, self.track_points[0], self._track_radii[0])
                if _sdir is not None:
                    _summary = _summary + (f"Dir. a estación: {_sdir[0]:+.2f}/{_sdir[1]:+.2f}/{_sdir[2]:+.2f}",)
            _sdr = _station_direction_rate(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _sdr is not None:
                _summary = _summary + (f"Tasa dir. estación: {_sdr[0]:+.4f}/{_sdr[1]:+.4f}/{_sdr[2]:+.4f} /s",)
            _rvr = _range_vector_rate_km_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _rvr is not None:
                _summary = _summary + (f"Tasa alcance vec.: {_rvr[0]:+.2f}/{_rvr[1]:+.2f}/{_rvr[2]:+.2f} km/s",)
            _ssang = _station_sun_angle_deg(self._station_unit, self._sun_dir)
            if _ssang is not None:
                _summary = _summary + (f"Ángulo est.-Sol: {_ssang:.1f}°",)
            if self.track_points and self._track_radii:
                _hsang = _head_station_sun_angle_deg(self._station_unit, self.track_points[0], self._track_radii[0], self._sun_dir)
                if _hsang is not None:
                    _summary = _summary + (f"Ángulo cab.-Sol: {_hsang:.1f}°",)
            if self.track_points and self._track_radii:
                _saz = _station_direction_from_head_azimuth_deg(self._station_unit, self.track_points[0], self._track_radii[0])
                if _saz is not None:
                    _summary = _summary + (f"Az. estación (cabeza): {_saz:.0f}°",)
                _sel = _station_direction_from_head_elevation_deg(self._station_unit, self.track_points[0], self._track_radii[0])
                if _sel is not None:
                    _summary = _summary + (f"Elev. estación (cabeza): {_sel:+.1f}°",)
            _nsang = _orbit_normal_sun_angle_deg(self.track_points, self._sun_dir)
            _psang = _sun_to_orbit_plane_angle_deg(self.track_points, self._sun_dir)
            if _nsang is not None and _psang is not None:
                _summary = _summary + (f"Áng. normal/plano-Sol: {_nsang:.1f}/{_psang:.1f}°",)
            _azr2 = _station_direction_from_head_azimuth_rate_deg_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _azr2 is not None:
                _summary = _summary + (f"Tasa az. estación (cabeza): {_azr2:+.4f} °/s",)
            _elr2 = _station_direction_from_head_elevation_rate_deg_s(self._station_unit, self.track_points, self._track_radii, getattr(self, "_track_step_s", None))
            if _elr2 is not None:
                _summary = _summary + (f"Tasa elev. estación (cabeza): {_elr2:+.4f} °/s",)
            if _ext is not None and _ext[2] >= 0.01:
                _eanom_h = _eccentric_anomaly_deg(self.track_points, self._track_radii)
                if _eanom_h is not None:
                    _nu_from_e = _true_anomaly_from_eccentric_deg(_eanom_h, _ext[2])
                    _m_from_e = _mean_anomaly_from_eccentric_deg(_eanom_h, _ext[2])
                    _summary = _summary + (f"M desde E: {_m_from_e:.0f}\u00b0",)
                    _summary = _summary + (f"ν desde E: {_nu_from_e:.0f}°",)
            if _ext is not None and _ext[2] >= 0.01:
                _m_h = _mean_anomaly_deg(self.track_points, self._track_radii)
                if _m_h is not None:
                    _nu_from_m = _true_anomaly_from_mean_deg(_m_h, _ext[2])
                    _e_from_m = _eccentric_anomaly_from_mean_deg(_m_h, _ext[2])
                    if _e_from_m is not None:
                        _summary = _summary + (f"E desde M: {_e_from_m:.0f}\u00b0",)
                    _summary = _summary + (f"ν desde M: {_nu_from_m:.0f}°",)
            _m_now = _mean_anomaly_deg(self.track_points, self._track_radii)
            if _m_now is not None:
                _t_per_kep = _time_between_mean_anomalies_s(_m_now, 0.0, self._track_radii)
                if _t_per_kep is not None:
                    _summary = _summary + (f"T. a perigeo Kepler: {_t_per_kep:.0f} s",)
            _hv = _head_altitude_speed(self.track_points, self._track_radii,
                                       getattr(self, "_track_step_s", None))
            if _hv is not None:
                _alt_txt = f"Alt.: {_hv[0]:.0f} km"
                if _hv[1] is not None:
                    _alt_txt += f" · {_hv[1]:.2f} km/s"
                _summary = _summary + (_alt_txt,)
            for _si, _line in enumerate(_summary):
                p.drawText(8, int(self.height()) - 8 - (len(_summary) - 1 - _si) * 14, _line)
            head = self._rotate(self.track_points[0])
            if head[2] > 0:
                p.drawEllipse(QPointF(cx + radius * head[0], cy - radius * head[1]), 3, 3)
            if self._track_radii:
                for _ext_i, _ext_c in ((min(range(len(self._track_radii)), key=lambda k: self._track_radii[k]), tokens.secondary),
                                     (max(range(len(self._track_radii)), key=lambda k: self._track_radii[k]), color)):
                    _er = self._rotate(self.track_points[_ext_i])
                    if _er[2] > 0:
                        p.setPen(QPen(QColor(_ext_c), 2))
                        p.drawEllipse(QPointF(cx + radius * _er[0], cy - radius * _er[1]), 5, 5)
            _tang = _head_tangent(self.track_points)
            _head_r = self._rotate(self.track_points[0])
            if _tang is not None and _head_r[2] > 0:
                _tip_src = tuple(self.track_points[0][i] + 0.15 * _tang[i]
                                 for i in range(3))
                _tip = self._rotate(_tip_src)
                p.setPen(QPen(QColor(color), 2))
                p.drawLine(QPointF(cx + radius * _head_r[0],
                                   cy - radius * _head_r[1]),
                           QPointF(cx + radius * _tip[0],
                                   cy - radius * _tip[1]))
        p.end()
