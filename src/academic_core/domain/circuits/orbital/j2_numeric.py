"""Propagación numérica con el campo J2 completo (Cowell, Runge-Kutta 4 de paso fijo).

Aceleración (marco inercial con z en el eje del cuerpo):

    a = −μ r/r³ − (3/2)·J2·μ·R²/r⁵ · [x(1 − 5z²/r²), y(1 − 5z²/r²), z(3 − 5z²/r²)]

Verificación (falla cerrado si no se cumple):

* estimación de error de Richardson: la misma integración con paso h y h/2; para RK4
  el error de la solución fina es ≈ |r_h/2 − r_h|/15, y debe quedar bajo ``tol_m``;
* integrales del campo J2 (conservativo y axisimétrico), independientes del integrador:
  energía E = v²/2 − μ/r + μ·J2·R²/(2r³)·(3z²/r² − 1) y momento angular h_z.

No incluye otros armónicos, arrastre ni terceros cuerpos.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.orbital.transfers import compare, compare_abs

J2_NUMERIC_VERSION = "ae-j2-numeric/1"


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal) or not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser un Decimal finito")
    return value


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser > 0")
    return v


def _vec(v: object, label: str) -> tuple:
    if not isinstance(v, (tuple, list)) or len(v) != 3:
        raise ControlError(ControlStatus.INVALID, f"{label}: vector de 3 componentes")
    return tuple(_dec(x, f"{label}[{k}]") for k, x in enumerate(v))


def _field(mu: Decimal, rb: Decimal, j2: Decimal):
    ctx = make_context()
    k = ctx.multiply(Decimal("1.5"), ctx.multiply(j2, ctx.multiply(mu, ctx.multiply(rb, rb))))

    def deriv(s):
        x, y, z = s[0], s[1], s[2]
        r2 = ctx.add(ctx.add(ctx.multiply(x, x), ctx.multiply(y, y)), ctx.multiply(z, z))
        r = ctx.sqrt(r2)
        r3 = ctx.multiply(r2, r)
        r5 = ctx.multiply(r3, r2)
        c = ctx.divide(ctx.multiply(Decimal(5), ctx.multiply(z, z)), r2)
        kj = ctx.divide(k, r5)
        g = ctx.divide(mu, r3)
        fxy = ctx.add(g, ctx.multiply(kj, ctx.subtract(Decimal(1), c)))
        fz = ctx.add(g, ctx.multiply(kj, ctx.subtract(Decimal(3), c)))
        return (s[3], s[4], s[5], ctx.minus(ctx.multiply(fxy, x)), ctx.minus(ctx.multiply(fxy, y)),
                ctx.minus(ctx.multiply(fz, z)))

    return deriv


def _rk4(deriv, s: tuple, h: Decimal) -> tuple:
    ctx = make_context()
    half = ctx.divide(h, Decimal(2))
    k1 = deriv(s)
    k2 = deriv(tuple(ctx.add(s[i], ctx.multiply(half, k1[i])) for i in range(6)))
    k3 = deriv(tuple(ctx.add(s[i], ctx.multiply(half, k2[i])) for i in range(6)))
    k4 = deriv(tuple(ctx.add(s[i], ctx.multiply(h, k3[i])) for i in range(6)))
    sixth = ctx.divide(h, Decimal(6))
    return tuple(ctx.add(s[i], ctx.multiply(sixth, ctx.add(ctx.add(k1[i], ctx.multiply(Decimal(2), k2[i])),
                                                         ctx.add(ctx.multiply(Decimal(2), k3[i]), k4[i]))))
                 for i in range(6))


def _energy(s: tuple, mu: Decimal, rb: Decimal, j2: Decimal) -> Decimal:
    ctx = make_context()
    r2 = ctx.add(ctx.add(ctx.multiply(s[0], s[0]), ctx.multiply(s[1], s[1])), ctx.multiply(s[2], s[2]))
    r = ctx.sqrt(r2)
    v2 = ctx.add(ctx.add(ctx.multiply(s[3], s[3]), ctx.multiply(s[4], s[4])), ctx.multiply(s[5], s[5]))
    pert = ctx.multiply(ctx.divide(ctx.multiply(mu, ctx.multiply(j2, ctx.multiply(rb, rb))),
                                   ctx.multiply(Decimal(2), ctx.multiply(r2, r))),
                        ctx.subtract(ctx.divide(ctx.multiply(Decimal(3), ctx.multiply(s[2], s[2])), r2), Decimal(1)))
    return ctx.add(ctx.subtract(ctx.divide(v2, Decimal(2)), ctx.divide(mu, r)), pert)


def _hz(s: tuple) -> Decimal:
    ctx = make_context()
    return ctx.subtract(ctx.multiply(s[0], s[4]), ctx.multiply(s[1], s[3]))


@dataclass(frozen=True)
class J2NumericEphemeris:
    """Nodos (t, estado) con paso ``step_s``; ``state(t)`` integra desde el nodo anterior."""
    times: tuple
    states: tuple
    step_s: Decimal
    error_estimate_m: Decimal
    checks: tuple
    mu: Decimal
    body_radius_m: Decimal
    j2: Decimal
    hypotheses: tuple = ("campo J2 completo sobre dos cuerpos (Cowell); sin otros armónicos, arrastre "
                         "ni terceros cuerpos",
                         "RK4 de paso fijo; error estimado por Richardson (pasos h y h/2)",
                         "marco inercial con z en el eje del cuerpo (sin precesión del eje)")

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)

    def state(self, t_s: Decimal) -> tuple:
        ctx = make_context()
        t = _dec(t_s, "t")
        if t < 0 or t > self.times[-1]:
            raise ControlError(ControlStatus.INVALID, "t fuera del intervalo de la efeméride")
        k = int(ctx.divide(t, self.step_s).to_integral_value(rounding="ROUND_FLOOR"))
        k = min(k, len(self.times) - 1)
        rest = ctx.subtract(t, self.times[k])
        s = self.states[k]
        if rest == 0:
            return s
        deriv = _field(self.mu, self.body_radius_m, self.j2)
        # el resto es < paso: dos medios pasos RK4 (del orden del paso fino de la efeméride)
        half = ctx.divide(rest, Decimal(2))
        return _rk4(deriv, _rk4(deriv, s, half), half)

    def position(self, t_s: Decimal) -> tuple:
        return self.state(t_s)[:3]


def j2_numeric_ephemeris(r0_eci: tuple, v0_eci: tuple, duration_s: Decimal, mu_m3_s2: Decimal,
                         body_radius_m: Decimal, j2: Decimal, *, step_s: Decimal = Decimal(20),
                         tol_m: Decimal = Decimal(1)) -> J2NumericEphemeris:
    ctx = make_context()
    r0, v0 = _vec(r0_eci, "r0"), _vec(v0_eci, "v0")
    dur, h = _pos(duration_s, "duración"), _pos(step_s, "paso")
    mu, rb, j = _pos(mu_m3_s2, "mu"), _pos(body_radius_m, "radio del cuerpo"), _dec(j2, "J2")
    tol = _pos(tol_m, "tolerancia")
    if j < 0:
        raise ControlError(ControlStatus.INVALID, "J2 debe ser ≥ 0")
    if ctx.divide(dur, h) > 50000:
        raise ControlError(ControlStatus.INVALID, "demasiados pasos (duración/paso > 50 000)")
    s0 = r0 + v0
    rn = ctx.sqrt(sum((ctx.multiply(x, x) for x in r0), Decimal(0)))
    if rn <= rb:
        raise ControlError(ControlStatus.INVALID, "el estado inicial está dentro del cuerpo")
    n = int(ctx.divide(dur, h).to_integral_value(rounding="ROUND_CEILING"))
    times = [min(ctx.multiply(h, Decimal(i)), dur) for i in range(n + 1)]
    deriv = _field(mu, rb, j)
    coarse, fine = [s0], [s0]
    sc, sf = s0, s0
    for i in range(1, n + 1):
        dt = ctx.subtract(times[i], times[i - 1])
        sc = _rk4(deriv, sc, dt)
        half = ctx.divide(dt, Decimal(2))
        sf = _rk4(deriv, _rk4(deriv, sf, half), half)
        for x in sc[:3] + sf[:3]:
            if not x.is_finite():
                raise ControlError(ControlStatus.NUMERIC_ERROR, "propagación J2 numérica no finita")
        if ctx.sqrt(ctx.add(ctx.add(ctx.multiply(sf[0], sf[0]), ctx.multiply(sf[1], sf[1])),
                            ctx.multiply(sf[2], sf[2]))) <= rb:
            raise ControlError(ControlStatus.UNSUPPORTED, "la trayectoria entra en el cuerpo")
        coarse.append(sc)
        fine.append(sf)
    err = Decimal(0)
    for a, b in zip(coarse, fine):
        d = ctx.sqrt(sum((ctx.multiply(ctx.subtract(a[k], b[k]), ctx.subtract(a[k], b[k])) for k in range(3)),
                         Decimal(0)))
        err = max(err, ctx.divide(d, Decimal(15)))
    e0, e1 = _energy(s0, mu, rb, j), _energy(fine[-1], mu, rb, j)
    hz0, hz1 = _hz(s0), _hz(fine[-1])
    checks = (
        compare_abs("error de Richardson ≤ tolerancia", err, Decimal(0), tol),
        compare("energía del campo J2 conservada", e1, e0, Decimal("1E-9")),
        compare("h_z conservado (campo axisimétrico)", hz1, hz0, Decimal("1E-9")),
    )
    return J2NumericEphemeris(tuple(times), tuple(fine), h, err, checks, mu, rb, j)


@dataclass(frozen=True)
class J2NumericState:
    r_vec: tuple
    v_vec: tuple
    error_estimate_m: Decimal
    checks: tuple

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)


def propagate_j2_numeric(r0_eci: tuple, v0_eci: tuple, dt_s: Decimal, mu_m3_s2: Decimal,
                         body_radius_m: Decimal, j2: Decimal, *, step_s: Decimal = Decimal(20),
                         tol_m: Decimal = Decimal(1)) -> J2NumericState:
    eph = j2_numeric_ephemeris(r0_eci, v0_eci, dt_s, mu_m3_s2, body_radius_m, j2, step_s=step_s, tol_m=tol_m)
    s = eph.states[-1]
    return J2NumericState(s[:3], s[3:], eph.error_estimate_m, eph.checks)
