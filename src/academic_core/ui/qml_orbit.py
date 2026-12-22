# SPDX-License-Identifier: MIT
"""UI-13, subpantalla «Órbitas»: puente entre ``qml/AeroOrbit.qml`` y el motor orbital.

Todo resultado sale del motor (``domain/circuits/orbital``). Aquí solo se leen los
campos, se cambia de unidad y se escribe el texto.
"""

from __future__ import annotations

import math
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot

from academic_core.domain.circuits.orbital import constants as C
from academic_core.domain.circuits.orbital import orbit_design as OD
from academic_core.domain.circuits.orbital import orbit_state as OS
from academic_core.domain.circuits.orbital import orbits as O
from academic_core.domain.circuits.orbital import state_vector as SV
from academic_core.domain.circuits.orbital.bodies import MARS, MOON

from .plot import Cursor, Curva, Ejes, Marcador
from .qml_bridge import Bridge
from .regional import entrada, numero

#: (nombre, μ, radio medio, radio ecuatorial) en SI. J2 es un dato, solo para la Tierra.
BODIES = (("Tierra", C.EARTH_MU_M3_S2, C.EARTH_RADIUS_M, Decimal("6378137")),  # WGS84
          ("Luna", MOON.mu_m3_s2, MOON.mean_radius_m, MOON.equatorial_radius_m),
          ("Marte", MARS.mu_m3_s2, MARS.mean_radius_m, MARS.equatorial_radius_m))
J2_EARTH = Decimal("1.08263E-3")
YEAR_S = Decimal("365.2422") * 86400
MODES = ("altitudes", "ae", "periodo")

#: datos de entrada de cada ejemplo, como se escribirían en los campos
EXAMPLES = {
    "ISS": {"mode": 0, "perigee": "420", "apogee": "420", "inclination": "51.6"},
    "GPS": {"mode": 0, "perigee": "20200", "apogee": "20200", "inclination": "55"},
    "GEO (día sidéreo)": {"mode": 2, "period": "1436.0682", "e": "0", "inclination": "0"},
    "GTO": {"mode": 0, "perigee": "250", "apogee": "35786", "inclination": "28.5"},
    "Molniya": {"mode": 1, "a": "26600", "e": "0.74", "inclination": "63.4"},
    "Sol-síncrona 800": {"mode": 0, "perigee": "800", "apogee": "800", "inclination": "98.6"},
}


def _read(form: dict, key: str, label: str) -> Decimal:
    text = str(form.get(key, "")).strip()
    try:
        value = Decimal(entrada(text))
    except ArithmeticError:
        raise ValueError(f"{label}: «{text}» no es un número") from None
    if not value.is_finite():
        raise ValueError(f"{label}: «{text}» no es un número")
    return value


def fmt(value, places: int = 3) -> str:
    """Redondeado a `places` decimales, sin ceros de cola, con la coma de la región."""
    q = Decimal(value).quantize(Decimal(1).scaleb(-places))
    text = format(q, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return numero(Decimal("0" if text == "-0" else text))


def _d(value: float) -> Decimal:
    return Decimal(repr(round(value, 4)))  # datos de dibujo y de la lectura del cursor


def elements(form: dict):
    """Formulario de órbita → (cuerpo, μ, radio, radio ecuatorial, elipse, i°, Ω°, ω°)."""
    name, mu, mean_r, eq_r = BODIES[int(form.get("body", 0))]
    radius = eq_r if int(form.get("radius", 0)) else mean_r
    mode = MODES[int(form.get("mode", 0))]
    km = Decimal(1000)
    if mode == "altitudes":
        rp = radius + _read(form, "perigee", "Altitud del perigeo") * km
        ra = radius + _read(form, "apogee", "Altitud del apogeo") * km
        el = OS.ellipse_from_apsides(rp, ra, mu, radius)
    else:
        e = _read(form, "e", "Excentricidad")
        a = (_read(form, "a", "Semieje") * km if mode == "ae" else
             O.radius_from_period_m(_read(form, "period", "Periodo") * 60, mu))
        el = OS.ellipse_from_elements(a, e, mu, radius)
    if el.rp_m <= radius:
        raise ValueError("El perigeo queda bajo la superficie: la órbita choca")
    inclination = _read(form, "inclination", "Inclinación")
    raan, argp = (_read(form, key, label) if str(form.get(key, "")).strip() else Decimal(0)
                  for key, label in (("raan", "Nodo Ω"), ("argp", "Argumento del perigeo ω")))
    return name, mu, radius, eq_r, el, inclination, raan, argp


def state_vector(mu, el, inclination, raan, argp, nu=Decimal(0)):
    """Vector de estado ECI en la anomalía `nu` (rad); las órbitas degeneradas van por sus casos."""
    i, o, w = (Decimal(repr(math.radians(float(x)))) for x in (inclination, raan, argp))
    circular, equatorial = el.e < Decimal("1e-12"), inclination in (0, 180)
    if circular and equatorial:
        args, kw = (None, None, None), {"true_longitude_rad": o + w + nu}
    elif circular:
        args, kw = (o, None, None), {"arg_latitude_rad": w + nu}
    elif equatorial:
        args, kw = (None, None, nu), {"true_longitude_of_perigee_rad": o + w}
    else:
        args, kw = (o, w, nu), {}
    return SV.state_from_elements(mu, el.e, i, *args, a_m=el.a_m, **kw)


def solve(form: dict) -> dict:
    """Los datos del formulario → resultados del motor, ya escritos, y figuras."""
    name, mu, radius, eq_r, el, inclination, raan, argp = elements(form)
    km = Decimal(1000)
    escape = O.escape_velocity_m_s(el.rp_m, mu)
    energy = O.specific_energy_j_kg(el.vp_m_s, el.rp_m, mu)
    out = {
        "elements": (el.a_m, el.e, mu, radius, el.period_s),
        "orientation": (el, inclination, raan, argp),
        "cards": [
            {"label": "Periodo", "value": fmt(el.period_s / 60, 2), "unit": "min",
             "note": f"{fmt(Decimal(86400) / el.period_s, 2)} vueltas/día"},
            {"label": "Semieje a", "value": fmt(el.a_m / km, 0), "unit": "km", "note": f"e = {fmt(el.e, 4)}"},
            {"label": "v en perigeo", "value": fmt(el.vp_m_s / km), "unit": "km/s",
             "note": f"v en apogeo {fmt(el.va_m_s / km)} km/s"},
            {"label": "Escape en perigeo", "value": fmt(escape / km), "unit": "km/s",
             "note": f"faltan {fmt((escape - el.vp_m_s) / km)} km/s"},
            {"label": "Energía específica", "value": fmt(energy / 1_000_000), "unit": "MJ/kg",
             "note": "ε = −μ/2a"},
        ],
        "steps": [
            {"title": "Radios de perigeo y apogeo",
             "text": f"rp = {fmt(el.rp_m / km, 1)} km · ra = {fmt(el.ra_m / km, 1)} km "
                     f"(R = {fmt(radius / km)} km)"},
            {"title": "Semieje y excentricidad",
             "text": f"a = (rp + ra)/2 = {fmt(el.a_m / km, 1)} km · "
                     f"e = (ra − rp)/(ra + rp) = {fmt(el.e, 5)}"},
            {"title": "Periodo (3.ª ley de Kepler)",
             "text": f"T = 2π·√(a³/μ) = {fmt(el.period_s, 1)} s = {fmt(el.period_s / 60, 2)} min "
                     f"(μ = {fmt(mu / 1_000_000_000, 4)} km³/s²)"},
            {"title": "Velocidades (vis-viva)",
             "text": f"v = √(μ·(2/r − 1/a)) → perigeo {fmt(el.vp_m_s / km)} km/s, "
                     f"apogeo {fmt(el.va_m_s / km)} km/s"},
        ],
        "j2": [], "j2_note": "J2 solo está como dato para la Tierra.",
    }
    if name == "Tierra":
        inc = Decimal(math.radians(float(inclination)).__repr__())
        rates = OS.j2_rates(el.a_m, el.e, inc, mu, eq_r, J2_EARTH)
        out["j2"] = [["Regresión del nodo dΩ/dt", f"{fmt(rates.raan_rate_deg_day, 4)} °/día"],
                     ["Giro del perigeo dω/dt", f"{fmt(rates.perigee_rate_deg_day, 4)} °/día"]]
        out["j2_note"] = "Modelo secular de primer orden en J2 = 1,08263·10⁻³."
        try:
            sso = OD.sun_synchronous_inclination(el.a_m, el.e, mu, eq_r, J2_EARTH, YEAR_S)
            out["j2_note"] = (f"Para ser sol-síncrona haría falta i ≈ "
                              f"{fmt(Decimal(repr(math.degrees(float(sso.inclination_rad)))), 2)}°. "
                              + out["j2_note"])
        except Exception:  # fuera del alcance de J2: no hay inclinación sol-síncrona
            out["j2_note"] = "A esta altura no hay órbita sol-síncrona. " + out["j2_note"]
    # la elipse (foco en el origen) y altitud y velocidad a lo largo de un periodo
    ellipse, altitude, speed = [], [], []
    for k in range(121):
        nu = Decimal(repr(2 * math.pi * k / 120))
        r = float(OS.state_at_true_anomaly(el.a_m, el.e, nu, mu).r_m) / 1000
        ellipse.append((_d(r * math.cos(float(nu))), _d(r * math.sin(float(nu)))))
        t = el.period_s * k / 120
        state = _state(el.a_m, el.e, mu, t)[1]
        altitude.append((_d(float(t) / 60), _d(float(state.r_m - radius) / 1000)))
        speed.append((_d(float(t) / 60), _d(float(state.v_m_s) / 1000)))
    body_r = float(radius) / 1000
    out["ellipse"] = tuple(ellipse)
    out["body"] = tuple((_d(body_r * math.cos(k / 20)), _d(body_r * math.sin(k / 20))) for k in range(127))
    out["body_name"] = name
    out["series"] = (tuple(altitude), tuple(speed))
    return out


def _state(a, e, mu, t):
    anomaly = OS.propagate_true_anomaly(a, e, Decimal(0), t, mu)
    return anomaly, OS.state_at_true_anomaly(a, e, anomaly.true_rad, mu)


class OrbitBridge(Bridge):
    changed = Signal()
    timeChanged = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._result: dict = {}
        self._fraction = 0.15
        self._now: dict = {}

    @Property("QVariantList", constant=True)
    def examples(self) -> list:
        return list(EXAMPLES)

    @Slot(str, result="QVariant")
    def example(self, name: str) -> dict:
        return dict(EXAMPLES[name])

    @Slot("QVariant", result=bool)
    def compute(self, form) -> bool:
        if hasattr(form, "toVariant"):
            form = form.toVariant()
        return self.run(self._store, solve, dict(form))

    def _store(self, result: dict) -> None:
        self._result = result
        self._update_now()
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def cards(self) -> list:
        return self._result.get("cards", [])

    @Property("QVariantList", notify=changed)
    def steps(self) -> list:
        return self._result.get("steps", [])

    @Property("QVariantList", notify=changed)
    def j2(self) -> list:
        return self._result.get("j2", [])

    @Property(str, notify=changed)
    def j2Note(self) -> str:  # noqa: N802 — nombre visto desde QML
        return self._result.get("j2_note", "")

    @Slot(float)
    def setTime(self, fraction: float) -> None:  # noqa: N802
        """Mueve el satélite a esa fracción del periodo."""
        self._fraction = min(1.0, max(0.0, fraction))
        if self._result:
            self._update_now()

    def _update_now(self) -> None:
        a, e, mu, radius, period = self._result["elements"]
        t = period * Decimal(repr(round(self._fraction, 4)))
        anomaly, state = _state(a, e, mu, t)
        nu = float(anomaly.true_rad)
        r_km = float(state.r_m) / 1000

        def degrees(rad) -> str:
            return f"{fmt(Decimal(repr(math.degrees(float(rad)) % 360)), 1)}°"

        self._now = {
            "minutes": float(t) / 60,
            "point": (_d(r_km * math.cos(nu)), _d(r_km * math.sin(nu))),
            "values": [
                ["t", f"{fmt(t / 60, 1)} min"],
                ["M (anomalía media)", degrees(anomaly.mean_rad)],
                ["E (Kepler)", degrees(anomaly.eccentric_rad)],
                ["ν (anomalía verdadera)", degrees(anomaly.true_rad)],
                ["r", f"{fmt(state.r_m / 1000, 0)} km"],
                ["altitud", f"{fmt((state.r_m - radius) / 1000, 0)} km"],
                ["v", f"{fmt(state.v_m_s / 1000)} km/s"],
                ["ángulo de trayectoria γ", f"{fmt(state.flight_path_angle_deg, 1)}°"],
                ["r ECI (km)", " · ".join(fmt(x / 1000, 0) for x in state_vector(
                    mu, *self._result["orientation"], nu=anomaly.true_rad).r_vec)],
            ],
        }
        self.timeChanged.emit()

    @Property("QVariantList", notify=timeChanged)
    def now(self) -> list:
        return self._now.get("values", [])

    @Property("QVariant", notify=timeChanged)
    def orbitFigure(self):  # noqa: N802
        if not self._result:
            return None
        r = self._result
        return (Ejes(), (Curva(r["body_name"], r["body"]), Curva("órbita", r["ellipse"])), (),
                (Marcador(*self._now["point"], ""),))

    @Property("QVariant", notify=timeChanged)
    def seriesFigure(self):  # noqa: N802
        if not self._result:
            return None
        altitude, speed = self._result["series"]
        return (Ejes(etiqueta_x="t (min)", etiqueta_izq="altitud (km)", etiqueta_der="v (km/s)"),
                (Curva("altitud", altitude), Curva("velocidad", speed, eje="der", estilo="discontinua")),
                (Cursor(_d(round(self._now["minutes"], 1)), ""),))
