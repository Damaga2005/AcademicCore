# SPDX-License-Identifier: MIT
"""F8-P1 lead/lag compensators (CI-CT-08, section 13.3.7).

Exact ``Decimal`` design of the two classical first-order compensators:

* lead ``(1 + s T) / (1 + s alpha T)`` with ``alpha = (1 - sin phi_m) / (1 + sin phi_m)``;
* lag ``(1 + s T) / (1 + s beta T)`` with ``beta > 1`` (unity DC gain, ``1/beta`` HF attenuation).

Spec erratum (section 13.3.7): the written lag ``(1 + s beta T)/(1 + s T)`` with
``beta > 1`` has a zero closer to the origin than its pole, so it advances phase
and raises the high-frequency gain (it is the lead form). The reciprocal is the
true "retardo" that lowers the crossover gain and is used here.

The phase-maximum frequency and the gain there are the documented
identities ``omega_m = 1 / (T sqrt(alpha))`` and ``|C(j omega_m)| = 1 / sqrt(alpha)``.
No ``float`` is used; the trigonometric value comes from the shared
high-precision ``Decimal`` math layer.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.tf import TransferFunctionTF, make_tf
from academic_core.domain.engineering.math import (
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
    make_context,
)


def _req_decimal(value: object, label: str) -> Decimal:
    if isinstance(value, bool):
        raise ControlError(ControlStatus.INVALID, label + " rejects bool")
    if isinstance(value, Decimal):
        out = value
    elif isinstance(value, int):
        out = Decimal(value)
    elif isinstance(value, str):
        try:
            out = Decimal(value.strip())
        except Exception as exc:
            raise ControlError(ControlStatus.INVALID, label + " bad string") from exc
    else:
        raise ControlError(ControlStatus.INVALID, label + " must be Decimal/int/str")
    if not out.is_finite():
        raise ControlError(ControlStatus.INVALID, label + " must be finite")
    return out


def _deg_to_rad(deg: Decimal, ctx) -> Decimal:
    return ctx.divide(ctx.multiply(deg, decimal_pi(ctx)), Decimal(180))


@dataclass(frozen=True)
class CompensatorDesign:
    """A designed first-order compensator, with its poles/zeros recorded.

    ``tf`` is the proper exact rational ``TransferFunctionTF``; ``alpha``
    is set for a lead and ``beta`` for a lag. ``omega_m``/``gain_at_m``
    are the phase-maximum point and its magnitude (lead only).
    """

    kind: str
    tf: TransferFunctionTF
    zero: Decimal
    pole: Decimal
    T: Decimal
    alpha: Decimal | None = None
    beta: Decimal | None = None
    phi_m_deg: Decimal | None = None
    omega_m: Decimal | None = None
    gain_at_m: Decimal | None = None
    status: ControlStatus = ControlStatus.COMPLETED
    detail: str = ""
    pasos: tuple = ()

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "T": str(self.T),
            "zero": str(self.zero),
            "pole": str(self.pole),
            "alpha": "" if self.alpha is None else str(self.alpha),
            "beta": "" if self.beta is None else str(self.beta),
            "phi_m_deg": "" if self.phi_m_deg is None else str(self.phi_m_deg),
            "omega_m": "" if self.omega_m is None else str(self.omega_m),
            "gain_at_m": "" if self.gain_at_m is None else str(self.gain_at_m),
            "status": self.status.value,
            "detail": self.detail,
            "pasos": list(self.pasos),
        }


def lead_compensator(phi_m_deg: object, omega_m: object | None = None,
                     T: object | None = None) -> CompensatorDesign:
    """Design a lead compensator that peaks ``phi_m_deg`` at ``omega_m``.

    Exactly one of ``omega_m`` and ``T`` must be given; the other is
    derived from the phase-maximum identity.
    """
    phi = _req_decimal(phi_m_deg, "phi_m_deg")
    if phi <= 0 or phi >= 90:
        raise ControlError(ControlStatus.INVALID, "0 < phi_m_deg < 90 required")
    if (omega_m is None) == (T is None):
        raise ControlError(
            ControlStatus.INVALID, "exactly one of omega_m and T is required")

    ctx = make_context()
    sin_phi = decimal_sin(_deg_to_rad(phi, ctx), ctx)
    if sin_phi >= 1:
        raise ControlError(ControlStatus.INVALID, "sin(phi_m_deg) must be < 1")
    alpha = ctx.divide(ctx.subtract(Decimal(1), sin_phi),
                       ctx.add(Decimal(1), sin_phi))
    if alpha <= 0:
        raise ControlError(ControlStatus.INVALID, "alpha must be > 0")
    raiz = decimal_sqrt(alpha, ctx)

    if omega_m is not None:
        wm = _req_decimal(omega_m, "omega_m")
        if wm <= 0:
            raise ControlError(ControlStatus.INVALID, "omega_m > 0 required")
        T_d = ctx.divide(Decimal(1), ctx.multiply(wm, raiz))
    else:
        T_d = _req_decimal(T, "T")
        if T_d <= 0:
            raise ControlError(ControlStatus.INVALID, "T > 0 required")
        wm = ctx.divide(Decimal(1), ctx.multiply(T_d, raiz))

    zero = ctx.divide(Decimal(-1), T_d)
    pole = ctx.divide(Decimal(-1), ctx.multiply(alpha, T_d))
    gain_at_m = ctx.divide(Decimal(1), raiz)
    tf = make_tf((T_d, Decimal(1)), (ctx.multiply(alpha, T_d), Decimal(1)))
    pasos = (
        "phi_m: " + str(phi) + " deg",
        "alpha = (1 - sin phi_m)/(1 + sin phi_m) = " + str(alpha),
        "sqrt(alpha) = " + str(raiz),
        "omega_m = 1/(T*sqrt(alpha)) = " + str(wm),
        "zero = -1/T = " + str(zero),
        "pole = -1/(alpha*T) = " + str(pole),
        "|C(j omega_m)| = 1/sqrt(alpha) = " + str(gain_at_m),
    )
    return CompensatorDesign(kind="lead", tf=tf, zero=zero, pole=pole, T=T_d,
                             alpha=alpha, phi_m_deg=phi, omega_m=wm,
                             gain_at_m=gain_at_m, pasos=pasos)


def lag_compensator(beta: object, T: object) -> CompensatorDesign:
    """Design a lag compensator ``(1 + s T)/(1 + s beta T)`` with ``beta > 1``.

    Unity DC gain and high-frequency attenuation ``1/beta``; its zero is
    farther from the origin than its pole, so it adds phase lag. A lead and
    a lag compose with ``tf.series(lead.tf, lag.tf)``.
    """
    b = _req_decimal(beta, "beta")
    t = _req_decimal(T, "T")
    if b <= 1:
        raise ControlError(ControlStatus.INVALID, "beta > 1 required")
    if t <= 0:
        raise ControlError(ControlStatus.INVALID, "T > 0 required")
    ctx = make_context()
    zero = ctx.divide(Decimal(-1), t)
    pole = ctx.divide(Decimal(-1), ctx.multiply(b, t))
    tf = make_tf((t, Decimal(1)), (ctx.multiply(b, t), Decimal(1)))
    pasos = (
        "beta = " + str(b),
        "zero = -1/T = " + str(zero),
        "pole = -1/(beta*T) = " + str(pole),
        "ganancia en continua = 1",
        "atenuacion en alta frecuencia = 1/beta = "
        + str(ctx.divide(Decimal(1), b)),
    )
    return CompensatorDesign(kind="lag", tf=tf, zero=zero, pole=pole, T=t,
                             beta=b, pasos=pasos)
