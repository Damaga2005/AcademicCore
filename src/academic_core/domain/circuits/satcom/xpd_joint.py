"""Estadística conjunta de XPD y atenuación, Rec. ITU-R P.618-14 §4.2 (``ae-xpd-joint/1``).

La relación de tensiones contrapolar/copolar r = 10^(−XPD/20), condicionada a una atenuación Ap,
se modela como normal:
- media r_m = 10^(−XPDrain/20), con XPDrain de la ec. (76) (``propagation.rain_xpd``, §4.1);
- desviación típica σ_r = 0,038, «casi constante» para 3 dB ≤ Ap ≤ 8 dB.

Fuera de ese intervalo el texto no da σ_r: UNSUPPORTED.

Probabilidad condicionada: P(XPD ≤ x | Ap) = P(r ≥ 10^(−x/20)) = Q((10^(−x/20) − r_m)/σ_r). Como dice el
texto, la normal no se trunca en r < 0; esa masa es despreciable (r_m/σ_r > 2 para XPDrain < 22 dB).

Segundo camino: los cuantiles invertidos. x_q = −20·log10(r_m + σ_r·z) debe devolver P = q.
No hay caso oficial numérico: estado ORACULO.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.comms.metrics import q_function
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.orbital.transfers import Check, compare, require_verified
from academic_core.domain.circuits.satcom.propagation import RainXpd, rain_xpd

ENGINE_VERSION = "ae-xpd-joint/1"
SIGMA_R = Decimal("0.038")


@dataclass(frozen=True)
class XpdConditional:
    rain: RainXpd
    r_mean: Decimal
    sigma_r: Decimal
    xpd_db: Decimal
    probability_not_exceeded: Decimal     # P(XPD ≤ x | Ap)
    checks: tuple[Check, ...]


def xpd_conditional_probability(*, percentage: object, frequency_ghz: object, elevation_deg: object,
                                tilt_deg: object, rain_attenuation_db: object, xpd_db: object) -> XpdConditional:
    """P(XPD ≤ x | Ap) por §4.2 (r normal con r_m de la ec. 76 y σ_r = 0,038)."""
    def dec(v, label):
        try:
            d = v if isinstance(v, Decimal) else Decimal(str(v))
        except Exception as exc:  # noqa: BLE001
            raise ControlError(ControlStatus.INVALID, f"{label}: no es un número") from exc
        if not d.is_finite():
            raise ControlError(ControlStatus.INVALID, f"{label}: debe ser finito")
        return d

    ap = dec(rain_attenuation_db, "Ap")
    rx = rain_xpd(percentage=dec(percentage, "p"), frequency_ghz=dec(frequency_ghz, "f"),
                  elevation_deg=dec(elevation_deg, "θ"), tilt_deg=dec(tilt_deg, "τ"), rain_attenuation_db=ap)
    if ap < 3 or ap > 8:
        raise ControlError(ControlStatus.UNSUPPORTED, "§4.2: σ_r = 0,038 solo para 3 dB ≤ Ap ≤ 8 dB")
    x = dec(xpd_db, "XPD")
    c = make_context()
    rm = c.power(10, c.divide(c.minus(rx.xpd_rain_db), 20))
    r_x = c.power(10, c.divide(c.minus(x), 20))
    z = c.divide(c.subtract(r_x, rm), SIGMA_R)
    prob = q_function(z)
    # segundo camino: cuantil invertido con el mismo z; −20·log10 devuelve x
    back = c.minus(c.multiply(20, c.log10(c.add(rm, c.multiply(SIGMA_R, z)))))
    checks = (compare("cuantil invertido devuelve x", back, x) if x != 0 else
              Check("cuantil invertido", back.copy_abs() < Decimal("1E-40"), back.copy_abs(), Decimal("1E-40")),)
    require_verified(checks, "XPD condicionada §4.2")
    return XpdConditional(rx, rm, SIGMA_R, x, prob, checks)
