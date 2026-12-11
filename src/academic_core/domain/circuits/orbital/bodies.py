# SPDX-License-Identifier: MIT
"""F16 central bodies (NEW): structured, validated, traceable.

A body is ``name + mass + radius + mu + provenance``. ``mu`` defaults to
the derived ``G*M`` (single formula in ``constants``); the Earth preset
pins the conventional mu. No silent defaults for user bodies.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import constants as C


def _positive_decimal(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise ControlError(ControlStatus.INVALID, label + " must be Decimal")
    if not value.is_finite() or value <= 0:
        raise ControlError(ControlStatus.INVALID, label + " must be finite and > 0")
    return value


@dataclass(frozen=True)
class CentralBody:
    name: str
    mass_kg: Decimal
    radius_m: Decimal
    mu_m3_s2: Decimal
    provenance: str

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ControlError(ControlStatus.INVALID, "body name must be non-empty")
        _positive_decimal(self.mass_kg, "mass")
        _positive_decimal(self.radius_m, "radius")
        _positive_decimal(self.mu_m3_s2, "mu")
        if not isinstance(self.provenance, str) or not self.provenance.strip():
            raise ControlError(ControlStatus.INVALID, "provenance must be non-empty")


def make_body(name: str, mass_kg: Decimal, radius_m: Decimal,
              provenance: str, mu_m3_s2: Decimal | None = None) -> CentralBody:
    """User body: mu defaults to derived G*M (documented, not silent)."""
    mass = _positive_decimal(mass_kg, "mass")
    radius = _positive_decimal(radius_m, "radius")
    mu = C.gravitational_parameter(mass) if mu_m3_s2 is None else _positive_decimal(mu_m3_s2, "mu")
    return CentralBody(str(name), mass, radius, mu, str(provenance))


EARTH = CentralBody(
    name="Earth",
    mass_kg=C.EARTH_MASS_KG,
    radius_m=C.EARTH_RADIUS_M,
    mu_m3_s2=C.EARTH_MU_M3_S2,
    provenance=C.EARTH_PROVENANCE,
)


# --- Registro de constantes planetarias (valores nominales de referencia) -----------------------
# μ y radios nominales redondeados de las fichas planetarias NASA/JPL y valores
# nominales IAU (radio solar). La Tierra reutiliza las constantes pinneadas del
# repo (constants.py) para no divergir; su radio ecuatorial es el definitorio
# WGS84. Son valores de referencia para diseño/educación, no efemérides.

@dataclass(frozen=True)
class PlanetConstants:
    name: str
    mass_kg: Decimal
    mean_radius_m: Decimal
    equatorial_radius_m: Decimal
    mu_m3_s2: Decimal
    provenance: str

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ControlError(ControlStatus.INVALID, "body name must be non-empty")
        _positive_decimal(self.mass_kg, "mass")
        _positive_decimal(self.mean_radius_m, "mean radius")
        _positive_decimal(self.equatorial_radius_m, "equatorial radius")
        _positive_decimal(self.mu_m3_s2, "mu")
        if not isinstance(self.provenance, str) or not self.provenance.strip():
            raise ControlError(ControlStatus.INVALID, "provenance must be non-empty")


def _planet(name, mass, mean_r, eq_r, mu_km3_s2, provenance):
    return PlanetConstants(
        name=name, mass_kg=Decimal(mass), mean_radius_m=Decimal(mean_r),
        equatorial_radius_m=Decimal(eq_r),
        mu_m3_s2=Decimal(mu_km3_s2) * Decimal(1000000000), provenance=provenance)


_PLANET_PROVENANCE = "NASA/JPL planetary fact-sheet nominal values (rounded as stored); mu pinned conventional"

SUN = _planet("Sun", "1.9885E30", "695700000", "695700000", "132712440018",
              "IAU nominal solar radius 6.957e8 m; GM 1.32712440018e11 km^3/s^2")
MOON = _planet("Moon", "7.3477E22", "1737400", "1737400", "4902.8", _PLANET_PROVENANCE)
MERCURY = _planet("Mercury", "3.3011E23", "2439700", "2439700", "22032", _PLANET_PROVENANCE)
VENUS = _planet("Venus", "4.8675E24", "6051800", "6051800", "324858.59", _PLANET_PROVENANCE)
MARS = _planet("Mars", "6.4171E23", "3389500", "3396200", "42828.4", _PLANET_PROVENANCE)
JUPITER = _planet("Jupiter", "1.8982E27", "69911000", "71492000", "126686534", _PLANET_PROVENANCE)
SATURN = _planet("Saturn", "5.6834E26", "58232000", "60268000", "37931187", _PLANET_PROVENANCE)
URANUS = _planet("Uranus", "8.6810E25", "25362000", "25559000", "5793939", _PLANET_PROVENANCE)
NEPTUNE = _planet("Neptune", "1.02413E26", "24622000", "24764000", "6836529", _PLANET_PROVENANCE)

EARTH_PLANET = PlanetConstants(
    name="Earth", mass_kg=C.EARTH_MASS_KG, mean_radius_m=C.EARTH_RADIUS_M,
    equatorial_radius_m=Decimal("6378137"), mu_m3_s2=C.EARTH_MU_M3_S2,
    provenance=C.EARTH_PROVENANCE + "; equatorial radius WGS84 6378.137 km")

PLANET_ORDER = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
PLANETS = {p.name: p for p in (MERCURY, VENUS, EARTH_PLANET, MARS, JUPITER, SATURN, URANUS, NEPTUNE)}
ALL_BODIES = {"Sun": SUN, "Moon": MOON, **PLANETS}

_ALIASES = {"sol": "Sun", "luna": "Moon", "tierra": "Earth"}
_BY_CASEFOLD = {name.casefold(): body for name, body in ALL_BODIES.items()}
_BY_CASEFOLD.update({alias: ALL_BODIES[canon] for alias, canon in _ALIASES.items()})


def planet_constants(name: str) -> PlanetConstants:
    """Constantes de un cuerpo por nombre (insensible a mayúsculas; sol/luna/tierra valen)."""
    if not isinstance(name, str):
        raise ControlError(ControlStatus.INVALID, "body name must be str")
    found = _BY_CASEFOLD.get(name.strip().casefold())
    if found is None:
        available = ", ".join((*PLANET_ORDER, "Moon", "Sun"))
        raise ControlError(ControlStatus.INVALID,
                           f"unknown body: {name!r} (available: {available})")
    return found
