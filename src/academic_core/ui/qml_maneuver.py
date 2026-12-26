# SPDX-License-Identifier: MIT
"""UI-13 «Maniobras y lanzamiento»: Hohmann, cambio de plano y ecuación del cohete."""

from __future__ import annotations

import math
from decimal import Decimal

from academic_core.domain.circuits.orbital import constants as C
from academic_core.domain.circuits.orbital import maneuvers as M
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital import problems as P
from academic_core.domain.circuits.orbital import rocket as R

from .plot import Curva, Ejes, Marcador
from .qml_orbit import _d, _read, fmt
from .qml_screen import ScreenBridge

EXAMPLES = {
    "LEO → GEO": {"h1": "250", "h2": "35786", "di": "0"},
    "Desde Kourou (5,2°)": {"h1": "250", "h2": "35786", "di": "5.2"},
    "Desde Cabo Cañaveral (28,5°)": {"h1": "250", "h2": "35786", "di": "28.5"},
    "ISS → 500 km": {"h1": "420", "h2": "500", "di": "0"},
}


def solve(form: dict) -> dict:
    mu, radius, km = C.EARTH_MU_M3_S2, C.EARTH_RADIUS_M, Decimal(1000)
    h1, h2 = _read(form, "h1", "Altitud inicial"), _read(form, "h2", "Altitud final")
    di = _read(form, "di", "Cambio de plano") if str(form.get("di", "")).strip() else Decimal(0)
    if h1 <= 0 or h2 <= 0 or h1 == h2:
        raise ValueError("Las dos altitudes deben ser positivas y distintas")
    kw = {"mu": f"{mu} m^3/s^2", "body_radius": f"{radius} m",
          "altitude_1": f"{h1} km", "altitude_2": f"{h2} km"}
    h = P.hohmann_alrededor(**kw)
    dv1, dv2, total = h.dv1_m_s, h.dv2_m_s, h.dv_total_m_s
    if di:
        planed = P.hohmann_con_cambio_de_plano(inclination_1=f"{di} deg", inclination_2="0 deg", **kw)
        dv1, dv2, total = planed.dv1_m_s, planed.dv2_m_s, planed.dv_total_m_s
    cards = [
        {"label": "Δv₁", "value": fmt(dv1, 1), "unit": "m/s", "note": "primer impulso"},
        {"label": "Δv₂", "value": fmt(dv2, 1), "unit": "m/s",
         "note": f"circularizar y girar {fmt(di, 2)}°" if di else "circularizar"},
        {"label": "Δv total", "value": fmt(total, 1), "unit": "m/s", "note": ""},
        {"label": "Duración", "value": fmt(h.transfer_time_s / 3600), "unit": "h",
         "note": "media elipse de transferencia"},
    ]
    steps = [
        {"title": "Órbitas circulares",
         "text": f"v₁ = √(μ/r₁) = {fmt(h.v_circ_1_km_s, 4)} km/s · v₂ = √(μ/r₂) = {fmt(h.v_circ_2_km_s, 4)} km/s"},
        {"title": "Elipse de transferencia",
         "text": f"at = (r₁ + r₂)/2 = {fmt(h.a_km, 1)} km · v en r₁ = {fmt(h.v_transfer_1_km_s, 4)} km/s "
                 f"· v en r₂ = {fmt(h.v_transfer_2_km_s, 4)} km/s (vis-viva)"},
        {"title": "Impulsos",
         "text": f"Δv₁ = {fmt(dv1, 1)} m/s · Δv₂ = {fmt(dv2, 1)} m/s"
                 + (" (cambio de plano combinado en el segundo)" if di else "")},
        {"title": "Tiempo", "text": f"t = π·√(at³/μ) = {fmt(h.transfer_time_s, 0)} s"},
    ]
    rows = []
    if str(form.get("isp", "")).strip():
        isp, m0 = _read(form, "isp", "Impulso específico"), _read(form, "m0", "Masa inicial")
        c = isp * R.G0_STANDARD
        burn = R.propellant_from_initial_mass(m0, c, total)
        mp = burn.propellant_mass_kg
        rows.append(["Propulsante para ese Δv",
                     f"{fmt(mp, 1)} kg ({fmt(burn.propellant_fraction * 100, 1)} % de m₀)"])
        if str(form.get("mf", "")).strip():
            own = R.tsiolkovsky(m0, _read(form, "mf", "Masa final"), c)
            rows.append(["Δv con esa masa final", f"{fmt(own.delta_v_m_s, 1)} m/s"])

    bi = None
    if str(form.get("rb", "")).strip():
        rb = radius + _read(form, "rb", "Apogeo intermedio") * km
        if rb <= max(h.r1_m, h.r2_m):
            raise ValueError("El apogeo intermedio debe estar por encima de las dos órbitas")
        bi = P.transferencia_bieliptica(rb=f"{rb} m", **kw)
        dv2, bi_total = bi.dv2_m_s, bi.dv_total_m_s
        if di:  # el giro va entero en rb, donde la velocidad es menor, unido al segundo impulso
            turn = M.combined_burn(bi.v1_rb, bi.v2_rb, Decimal(repr(math.radians(float(di)))))
            dv2, bi_total = turn.dv_m_s, bi.dv1_m_s + turn.dv_m_s + bi.dv3_m_s
        saving = total - bi_total
        rows += [["Bielíptica: Δv₁ · Δv₂ · Δv₃",
                  f"{fmt(bi.dv1_m_s, 1)} · {fmt(dv2, 1)} · {fmt(bi.dv3_m_s, 1)} m/s"],
                 ["Bielíptica: Δv total" + (f" (giro de {fmt(di, 2)}° en el apogeo intermedio)" if di else ""),
                  f"{fmt(bi_total, 1)} m/s ("
                  + (f"ahorra {fmt(saving, 1)}" if saving > 0 else f"gasta {fmt(-saving, 1)} más")
                  + " que Hohmann)"],
                 ["Bielíptica: duración", f"{fmt(bi.transfer_time_s / 3600, 2)} h"]]
    r1, r2 = float(h.r1_m) / 1000, float(h.r2_m) / 1000
    ring = lambda r: tuple((_d(r * math.cos(k / 20)), _d(r * math.sin(k / 20))) for k in range(127))  # noqa: E731
    a = (h.r1_m + h.r2_m) / 2
    e = abs(h.r2_m - h.r1_m) / (h.r2_m + h.r1_m)
    start = 0 if h2 > h1 else 180  # al bajar se sale por el apogeo

    def arc(a, e, start):
        points = []
        for k in range(start, start + 181, 3):
            nu = Decimal(repr(math.radians(k)))
            r = float(OS.state_at_true_anomaly(a, e, nu, mu).r_m) / 1000
            points.append((_d(r * math.cos(float(nu))), _d(r * math.sin(float(nu)))))
        return tuple(points)

    half = arc(a, e, start)
    extra_arcs = ()
    if bi is not None:
        ecc = lambda other: (bi.rb_m - other) / (bi.rb_m + other)  # noqa: E731
        extra_arcs = (Curva("bielíptica", arc(bi.a1_m, ecc(bi.r1_m), 0) + arc(bi.a2_m, ecc(bi.r2_m), 180),
                            estilo="punteada"),)
    figure = (Ejes(), (Curva("Tierra", ring(float(radius) / 1000)), Curva("órbita inicial", ring(r1)),
                       Curva("órbita final", ring(r2)),
                       Curva("transferencia", half, estilo="discontinua"), *extra_arcs),
              (), (Marcador(*half[0], "Δv₁"), Marcador(*half[-1], "Δv₂")))
    return {"cards": cards, "steps": steps, "rows": rows, "figure": figure}


class ManeuverBridge(ScreenBridge):
    examples_by_name = EXAMPLES
    solver = staticmethod(solve)
