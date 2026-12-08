"""Término húmedo de la refractividad desde t y H, Rec. ITU-R P.453-14 §1 (``ae-refractivity/1``).

- Ec. (9): es = EF · a · exp[(b − t/d)·t/(t + c)], con los coeficientes para agua
  (−40 a +50 °C) o hielo (−80 a 0 °C), y EF_agua / EF_hielo dependientes de P.
- Ec. (8): e = H·es/100.
- Ec. (4): Nwet = 72·e/T + 3,75·10⁵·e/T², con T = t + 273,15 K.

Segundo camino: Nwet = N(P, e, T) − Ndry, donde N es el índice de la ec. (2) de
``gas_layers.refractive_index`` (validado con la hoja oficial A_Gas_A1) y Ndry = 77,6·Pd/T (ec. 3).

No hay caso oficial numérico para las ecs. (8)-(9): estado ORACULO.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.orbital.transfers import Check, compare
from academic_core.domain.circuits.satcom.gas_layers import refractive_index

ENGINE_VERSION = "ae-refractivity/1"

_COEF = {
    "water": (Decimal("6.1121"), Decimal("18.678"), Decimal("257.14"), Decimal("234.5"), Decimal(-40), Decimal(50)),
    "ice": (Decimal("6.1115"), Decimal("23.036"), Decimal("279.82"), Decimal("333.7"), Decimal(-80), Decimal(0)),
}


def _dec(v: object, label: str) -> Decimal:
    try:
        d = v if isinstance(v, Decimal) else Decimal(str(v))
    except Exception as exc:  # noqa: BLE001
        raise ControlError(ControlStatus.INVALID, f"{label}: no es un número") from exc
    if not d.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label}: debe ser finito")
    return d


def enhancement_factor(pressure_hpa: Decimal, t_c: Decimal, phase: str) -> Decimal:
    c = make_context()
    if phase == "water":
        k = Decimal("7.2") + pressure_hpa * (Decimal("0.0320") + Decimal("5.9E-6") * t_c * t_c)
    else:
        k = Decimal("2.2") + pressure_hpa * (Decimal("0.0383") + Decimal("6.4E-6") * t_c * t_c)
    return c.add(1, c.multiply(Decimal("1E-4"), k))


def saturation_vapour_pressure_hpa(*, temperature_c: object, pressure_hpa: object, phase: str = "water") -> Decimal:
    """es, ec. (9). Fuera del intervalo de validez de la fase: UNSUPPORTED."""
    if phase not in _COEF:
        raise ControlError(ControlStatus.INVALID, "fase: 'water' o 'ice'")
    t, p = _dec(temperature_c, "t"), _dec(pressure_hpa, "P")
    a, b, cc, d, lo, hi = _COEF[phase]
    if p <= 0:
        raise ControlError(ControlStatus.INVALID, "P debe ser > 0")
    if t < lo or t > hi:
        raise ControlError(ControlStatus.UNSUPPORTED, f"P.453 ec. (9), {phase}: válida de {lo} a {hi} °C")
    c = make_context()
    return c.multiply(c.multiply(enhancement_factor(p, t, phase), a),
                      c.exp(c.divide(c.multiply(b - t / d, t), t + cc)))


@dataclass(frozen=True)
class WetRefractivity:
    temperature_k: Decimal
    saturation_hpa: Decimal
    vapour_pressure_hpa: Decimal
    n_wet: Decimal
    checks: tuple[Check, ...]

    @property
    def verified(self) -> bool:
        return all(ch.passed for ch in self.checks)


def wet_refractivity_from_humidity(*, temperature_c: object, relative_humidity_percent: object,
                                   pressure_hpa: object, phase: str = "water") -> WetRefractivity:
    """Nwet desde t (°C), H (%) y P (hPa): ecs. (9), (8) y (4)."""
    h = _dec(relative_humidity_percent, "H")
    if h < 0 or h > 100:
        raise ControlError(ControlStatus.INVALID, "H debe estar en [0, 100] %")
    p = _dec(pressure_hpa, "P")
    es = saturation_vapour_pressure_hpa(temperature_c=temperature_c, pressure_hpa=p, phase=phase)
    c = make_context()
    t_k = c.add(_dec(temperature_c, "t"), Decimal("273.15"))
    e = c.divide(c.multiply(h, es), 100)
    if e >= p:
        raise ControlError(ControlStatus.INVALID, "e ≥ P: datos incoherentes")
    nwet = c.add(c.divide(c.multiply(72, e), t_k), c.divide(c.multiply(Decimal("3.75E5"), e), c.multiply(t_k, t_k)))
    pd = c.subtract(p, e)
    n_total = c.multiply(c.subtract(refractive_index(pd, e, t_k), 1), Decimal("1E6"))
    other = c.subtract(n_total, c.divide(c.multiply(Decimal("77.6"), pd), t_k))
    checks = (compare("Nwet = N(ec. 2) − Ndry(ec. 3)", nwet, other) if nwet != 0
              else Check("Nwet = N − Ndry", other.copy_abs() < Decimal("1E-40"), other.copy_abs(), Decimal("1E-40")),)
    return WetRefractivity(t_k, es, e, nwet, checks)
