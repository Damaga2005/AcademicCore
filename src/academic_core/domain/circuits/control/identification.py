# SPDX-License-Identifier: MIT
"""F8-P1 step-response identification (CI-CT-14, spec 13.3.9).

Fit first- and second-order models to a sampled step response, all in exact
arithmetic (``Fraction``/``Decimal``):

* :func:`first_order_fit` -- least squares on the log-linearised model
  ``ln((T_f - T_i)/(T_f - T_k)) = (t_k - t_s - L)/tau``. The slope gives ``tau``
  and the intercept the transport delay ``L``; the gain is ``(T_f - T_i)/A``.
  (This is the spec's ``ln((T_f - T)/(T_f - T_i))`` relation, written with the
  sign that keeps ``tau > 0``.)
* :func:`second_order_fit` -- ``K`` from the final value, ``zeta`` from the
  first-peak overshoot and ``omega_n`` from the peak time.

No ``float`` anywhere; unsupported shapes (no overshoot, too few samples,
non-increasing times) are declared instead of guessed.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Sequence

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.control.response import (
    decimal_ln,
    zeta_from_overshoot,
)
from academic_core.domain.circuits.math import decimal_pi, decimal_sqrt, make_context

if TYPE_CHECKING:  # pragma: no cover — solo para las anotaciones
    # La anotacion de `discrete_tf` nombra esta clase; sin este import el
    # nombre no lo ve el modulo y `get_type_hints` falla con un NameError
    # (la puerta de esa clase de fallo: `test_architecture` ✓). El import va
    # bajo TYPE_CHECKING para que en ejecucion no haya ciclo ✓.
    from academic_core.domain.circuits.control.tf import TransferFunctionTF

#: How many tail samples average into the final value.
TAIL_MIN = 3
#: Samples at or below this fraction of the rise are treated as "still at T_i".
RISE_MARGIN = Decimal("1e-12")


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


def _prepare(times: Sequence[object], values: Sequence[object]) -> tuple:
    if not isinstance(times, (tuple, list)) or not isinstance(values, (tuple, list)):
        raise ControlError(ControlStatus.INVALID, "times and values must be sequences")
    if len(times) != len(values):
        raise ControlError(ControlStatus.INVALID, "times and values must have equal length")
    if len(times) < 3:
        raise ControlError(ControlStatus.INVALID, "need at least 3 samples")
    t = tuple(_req_decimal(x, "times") for x in times)
    v = tuple(_req_decimal(x, "values") for x in values)
    for i in range(1, len(t)):
        if t[i] <= t[i - 1]:
            raise ControlError(ControlStatus.INVALID, "times must be strictly increasing")
    return t, v


def _final_value_por_modelo(v: tuple) -> Decimal:
    """El valor final estimado por regresión lineal sobre toda la curva.

    El modelo de primer orden cumple ``y_{k+1} = T_f(1 - r) + r·y_k`` con
    ``r = e^{-Δt/τ}``, que es **lineal** en ``(T_f, r)``: la recta
    ``y_{k+1} = a + b·y_k`` da ``b = r`` y ``T_f = a/(1 - b)``.  Regresando
    sobre todos los pares consecutivos, el estimador usa toda la curva (la
    media de la cola solo usa los últimos puntos y queda sesgada por el hueco
    que aún no ha convergido).

    Devuelve ``None`` si la regresión no es utilizable.
    """
    if len(v) < 3:
        return None
    xs = [Fraction(item) for item in v[:-1]]
    ys = [Fraction(item) for item in v[1:]]
    n = len(xs)
    sum_x = sum(xs, Fraction(0))
    sum_y = sum(ys, Fraction(0))
    sum_xx = sum((x * x for x in xs), Fraction(0))
    sum_xy = sum((x * y for x, y in zip(xs, ys)), Fraction(0))
    denom = Fraction(n) * sum_xx - sum_x * sum_x
    if denom == 0:
        return None
    b = (Fraction(n) * sum_xy - sum_x * sum_y) / denom
    a = (sum_y - b * sum_x) / Fraction(n)
    if b >= 1 or b < 0:
        return None                      # r fuera de (0, 1): no es un 1.er orden
    t_f = a / (1 - b)
    return _decimal_of(t_f)


def _final_value(v: tuple) -> Decimal:
    """El valor final estimado por la media de la cola.

    **Sesgo conocido**: la media de la cola queda por debajo del valor final
    real en la cantidad que falta por converger (≈ 15 % del span con 20
    muestras de un 1.er orden con r = 0,9).  Ese sesgo se amplifica en el
    ajuste log-lineal, así que :func:`first_order_fit` usa el estimador
    lineal de :func:`_final_value_por_modelo` y deja esta media solo como
    repliegue.
    """
    ctx = make_context()
    count = max(TAIL_MIN, len(v) // 10)
    tail = v[-count:]
    total = Decimal(0)
    for item in tail:
        total = ctx.add(total, item)
    return ctx.divide(total, Decimal(len(tail)))


def _initial_value(t: tuple, v: tuple, step_time: Decimal) -> Decimal:
    choice = v[0]
    for ti, vi in zip(t, v):
        if ti <= step_time:
            choice = vi
        else:
            break
    return choice


def _arranque(t: tuple, v: tuple, step: Decimal, t_i: Decimal) -> int:
    """Índice de la primera muestra que ya sube de verdad.

    Antes del retardo la salida sigue en ``T_i``: esas muestras no cumplen
    ``y_{k+1} = a + b·y_k`` ni la recta del logaritmo. Meterlas en el ajuste
    daba, con datos exactos de ``τ = 3`` y ``L = 1``, ``τ = 4,86`` y
    ``L = 0,03``. Se empieza tras la última que no llega al 10 % de la subida
    vista en la cola; en un primer orden, empezar más tarde no sesga nada.
    """
    rise = _final_value(v) - t_i
    first = next((k for k, x in enumerate(t) if x > step), len(t))
    quiet = [k for k in range(first, len(v)) if abs(v[k] - t_i) * 10 < abs(rise)]
    return max([first, *(k + 1 for k in quiet)])


def _uniforme(t: tuple) -> bool:
    """¿Van las muestras al mismo paso (al 1 %)? La recta ``y_{k+1}(y_k)`` lo exige."""
    gaps = [b - a for a, b in zip(t, t[1:])]
    return bool(gaps) and (max(gaps) - min(gaps)) * 100 <= max(gaps)


def _frac_of(value: Decimal) -> Fraction:
    return Fraction(value)


def _decimal_of(value: Fraction) -> Decimal:
    ctx = make_context()
    return ctx.divide(Decimal(value.numerator), Decimal(value.denominator))


@dataclass(frozen=True)
class FirstOrderFit:
    """First-order-plus-dead-time fit of a sampled step response."""

    gain: Decimal
    tau: Decimal
    delay: Decimal
    initial_value: Decimal
    final_value: Decimal
    samples_used: int
    residual_rms: Decimal
    status: ControlStatus = ControlStatus.COMPLETED
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "gain": str(self.gain),
            "tau": str(self.tau),
            "delay": str(self.delay),
            "initial_value": str(self.initial_value),
            "final_value": str(self.final_value),
            "samples_used": self.samples_used,
            "residual_rms": str(self.residual_rms),
            "status": self.status.value,
            "detail": self.detail,
        }


def _ajuste_log(t: tuple, v: tuple, step: Decimal, t_i: Decimal,
                t_f: Decimal):
    """Ajuste log-lineal ponderado con un ``T_f`` dado.

    Devuelve ``(tau, delay, muestras, rms)`` o ``None`` si no hay puntos
    utilizables.  Los pesos son ``(T_f - T_k)^2``: el error de
    ``z = -ln((T_f - T_i)/(T_f - T_k))`` es el de ``v_k`` dividido por
    ``T_f - T_k``, así que su varianza es proporcional a ``1/(T_f - T_k)^2``.
    """
    span = t_f - t_i
    if span == 0:
        return None                      # respuesta plana: no hay subida que ajustar
    xs: list = []
    zs: list = []
    ws: list = []
    for ti, vi in zip(t, v):
        if ti <= step:
            continue
        r = (t_f - vi) / span              # in (0, 1) strictly between T_i and T_f
        if r <= RISE_MARGIN or r >= (1 - RISE_MARGIN):
            continue
        x = _frac_of(ti - step)
        z = _frac_of(decimal_ln(r).copy_negate())
        w = _frac_of(t_f - vi) ** 2
        xs.append(x)
        zs.append(z)
        ws.append(w)
    n = len(xs)
    if n < 2:
        return None

    sum_w = sum(ws, Fraction(0))
    sum_x = sum((w * x for w, x in zip(ws, xs)), Fraction(0))
    sum_z = sum((w * z for w, z in zip(ws, zs)), Fraction(0))
    sum_xx = sum((w * x * x for w, x in zip(ws, xs)), Fraction(0))
    sum_xz = sum((w * x * z for w, x, z in zip(ws, xs, zs)), Fraction(0))
    denom = sum_w * sum_xx - sum_x * sum_x
    if denom == 0:
        return None
    slope = (sum_w * sum_xz - sum_x * sum_z) / denom
    intercept = (sum_z - slope * sum_x) / sum_w
    if slope == 0:
        return None
    tau = Fraction(1) / slope
    delay = -intercept / slope

    residual_sq = sum((w * ((z - (slope * x + intercept)) ** 2)
                       for w, x, z in zip(ws, xs, zs)), Fraction(0))
    rms = decimal_sqrt(_decimal_of(residual_sq / sum_w))
    return tau, delay, n, rms


def first_order_fit(times: Sequence[object], values: Sequence[object],
                    input_amplitude: object = 1,
                    step_time: object = 0,
                    final_value: object | None = None) -> FirstOrderFit:
    """Least-squares first-order (``K``, ``tau``) + delay ``L`` from a step.

    When ``final_value`` is not given it is estimated from the tail and then
    **refined with the fitted model** (the tail average is biased low by the
    gap that is still to converge, and that bias is amplified by the
    log-linear transform).  The refinement is skipped when ``final_value`` is
    declared.
    """
    t, v = _prepare(times, values)
    amp = _req_decimal(input_amplitude, "input_amplitude")
    if amp == 0:
        raise ControlError(ControlStatus.INVALID, "input_amplitude must be non-zero")
    step = _req_decimal(step_time, "step_time")
    if step < t[0] or step > t[-1]:
        raise ControlError(ControlStatus.INVALID, "step_time must lie inside the samples")
    t_i = _initial_value(t, v, step)
    declarado = final_value is not None
    arranque = _arranque(t, v, step, t_i)
    if len(t) - arranque < 3:
        arranque = next((k for k, x in enumerate(t) if x > step), 0)
    if declarado:
        t_f = _req_decimal(final_value, "final_value")
    else:
        # Estimador lineal sobre toda la curva; la media de la cola es el
        # repliegue (está sesgada por el hueco que falta por converger).
        estimado = _final_value_por_modelo(v[arranque:]) if _uniforme(t[arranque:]) else None
        t_f = estimado if estimado is not None else _final_value(v)

    ajuste = _ajuste_log(t[arranque:], v[arranque:], step, t_i, t_f)
    if ajuste is None:
        if t_f == t_i:
            raise ControlError(ControlStatus.UNSUPPORTED, "response has no rise")
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "not enough samples strictly between T_i and T_f")
    tau, delay, n, rms = ajuste
    gain = _decimal_of(_frac_of(t_f - t_i) / _frac_of(amp))
    detalle = ("weighted least squares (weights = (T_f - T_k)^2) on "
               "ln((T_f - T_i)/(T_f - T_k)) = (t - t_s - L)/tau")
    if not declarado:
        detalle += "; T_f estimated by linear regression on the whole curve"
    return FirstOrderFit(
        gain=gain, tau=_decimal_of(tau), delay=_decimal_of(delay),
        initial_value=t_i, final_value=t_f, samples_used=n, residual_rms=rms,
        detail=detalle,
    )


@dataclass(frozen=True)
class SecondOrderFit:
    """Second-order fit (``K``, ``zeta``, ``omega_n``) of a step response."""

    gain: Decimal
    zeta: Decimal
    omega_n: Decimal
    overshoot: Decimal
    peak_time: Decimal
    initial_value: Decimal
    final_value: Decimal
    status: ControlStatus = ControlStatus.COMPLETED
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "gain": str(self.gain),
            "zeta": str(self.zeta),
            "omega_n": str(self.omega_n),
            "overshoot": str(self.overshoot),
            "peak_time": str(self.peak_time),
            "initial_value": str(self.initial_value),
            "final_value": str(self.final_value),
            "status": self.status.value,
            "detail": self.detail,
        }


def second_order_fit(times: Sequence[object], values: Sequence[object],
                     input_amplitude: object = 1,
                     step_time: object = 0,
                     final_value: object | None = None) -> SecondOrderFit:
    """``K``, ``zeta``, ``omega_n`` from the first-peak overshoot and peak time."""
    t, v = _prepare(times, values)
    amp = _req_decimal(input_amplitude, "input_amplitude")
    if amp == 0:
        raise ControlError(ControlStatus.INVALID, "input_amplitude must be non-zero")
    step = _req_decimal(step_time, "step_time")
    if step < t[0] or step > t[-1]:
        raise ControlError(ControlStatus.INVALID, "step_time must lie inside the samples")
    t_i = _initial_value(t, v, step)
    t_f = _final_value(v) if final_value is None else _req_decimal(final_value, "final_value")
    if t_f == t_i:
        raise ControlError(ControlStatus.UNSUPPORTED, "response has no rise")
    gain = _decimal_of(_frac_of(t_f - t_i) / _frac_of(amp))

    rising = t_f > t_i
    peak_index = None
    for index, (ti, vi) in enumerate(zip(t, v)):
        if ti <= step:
            continue
        if peak_index is None:
            peak_index = index
            continue
        better = vi > v[peak_index] if rising else vi < v[peak_index]
        if better:
            peak_index = index
    if peak_index is None:
        raise ControlError(ControlStatus.UNSUPPORTED, "no samples after the step")

    peak_value = v[peak_index]
    peak_time = t[peak_index] - step
    overshoot = _decimal_of(
        abs(_frac_of(peak_value - t_f)) / abs(_frac_of(t_f - t_i)))
    if overshoot == 0:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "no overshoot: not an underdamped second order")
    zeta = zeta_from_overshoot(overshoot)
    if zeta <= 0 or zeta >= 1:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "overshoot gives zeta outside (0, 1)")
    root = decimal_sqrt(Decimal(1) - zeta * zeta)
    if root == 0 or peak_time == 0:
        raise ControlError(ControlStatus.UNSUPPORTED, "degenerate peak time")
    ctx = make_context()
    omega_n = ctx.divide(decimal_pi(ctx), ctx.multiply(root, peak_time))
    return SecondOrderFit(
        gain=gain, zeta=zeta, omega_n=omega_n, overshoot=overshoot,
        peak_time=peak_time, initial_value=t_i, final_value=t_f,
        detail="zeta from the first-peak overshoot, omega_n = pi/(t_p sqrt(1 - zeta^2))",
    )


# --------------------------------------------------------------------------
# ARX regression (exact least squares on the difference equation)
# --------------------------------------------------------------------------

def _solve_exact(matrix: list, rhs: list) -> list:
    """Exact Gauss-Jordan solve of ``matrix x = rhs`` over ``Fraction``."""
    n = len(matrix)
    aug = [list(matrix[i]) + [rhs[i]] for i in range(n)]
    for col in range(n):
        pivot = None
        for row in range(col, n):
            if aug[row][col] != 0:
                pivot = row
                break
        if pivot is None:
            raise ControlError(ControlStatus.UNSUPPORTED,
                               "singular normal equations: not identifiable")
        aug[col], aug[pivot] = aug[pivot], aug[col]
        inv = Fraction(1) / aug[col][col]
        aug[col] = [value * inv for value in aug[col]]
        for row in range(n):
            if row != col and aug[row][col] != 0:
                factor = aug[row][col]
                aug[row] = [aug[row][c] - factor * aug[col][c] for c in range(n + 1)]
    return [aug[i][n] for i in range(n)]


@dataclass(frozen=True)
class ArxFit:
    """Exact ARX model ``y[k] = sum a_i y[k-i] + sum b_j u[k-j]``."""

    a: tuple
    b: tuple
    na: int
    nb: int
    rows: int
    residual_rms: Decimal
    status: ControlStatus = ControlStatus.COMPLETED
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "a": [str(v) for v in self.a],
            "b": [str(v) for v in self.b],
            "na": self.na,
            "nb": self.nb,
            "rows": self.rows,
            "residual_rms": str(self.residual_rms),
            "status": self.status.value,
            "detail": self.detail,
        }

    def discrete_tf(self) -> "TransferFunctionTF":
        """Discrete TF ``G(z) = B(z)/A(z)`` implied by the fitted coefficients.

        From ``y[k] = sum a_i y[k-i] + sum b_j u[k-j]`` and ``n = max(na, nb)``,
        ``A(z) = z^n - a_1 z^{n-1} - ... - a_na z^{n-na}`` and
        ``B(z) = b_1 z^{n-1} + ... + b_nb z^{n-nb}`` (leading zeros dropped).
        """
        from academic_core.domain.circuits.control.tf import make_tf

        n = max(self.na, self.nb)
        den = [Decimal(1)] + [Decimal(0)] * n
        for i, ai in enumerate(self.a):
            den[1 + i] = -ai
        num = [Decimal(0)] * n
        for j, bj in enumerate(self.b):
            num[j] = bj
        while len(num) > 1 and num[0] == 0:
            num.pop(0)
        if all(value == 0 for value in num):
            raise ControlError(ControlStatus.UNSUPPORTED, "ARX numerator is zero")
        return make_tf(tuple(num), tuple(den))

    def first_order_gain_tau(self, dt: object) -> tuple:
        """``(gain, tau)`` of the continuous first-order equivalent (``na = nb = 1``)."""
        if self.na != 1 or self.nb != 1:
            raise ControlError(ControlStatus.UNSUPPORTED,
                               "first_order_gain_tau needs na = nb = 1")
        step = _req_decimal(dt, "dt")
        a1 = self.a[0]
        b1 = self.b[0]
        if a1 == 1:
            raise ControlError(ControlStatus.UNSUPPORTED, "pole at z = 1: not first order")
        ctx = make_context()
        gain = ctx.divide(b1, ctx.subtract(Decimal(1), a1))
        if a1 <= 0:
            raise ControlError(ControlStatus.UNSUPPORTED, "pole at z <= 0: no real tau")
        tau = ctx.divide(ctx.minus(step), decimal_ln(a1))
        return gain, tau


def arx_fit(inputs: Sequence[object], outputs: Sequence[object],
            na: int = 1, nb: int = 1) -> ArxFit:
    """Exact ARX least squares: ``y[k] = Σ a_i y[k−i] + Σ b_j u[k−j]``.

    Regressors are the ``na`` past outputs and ``nb`` past inputs; the normal
    equations are solved exactly over ``Fraction`` (Gauss-Jordan). A singular
    normal matrix (not identifiable from the data) is declared ``UNSUPPORTED``.
    """
    if not isinstance(inputs, (tuple, list)) or not isinstance(outputs, (tuple, list)):
        raise ControlError(ControlStatus.INVALID, "inputs and outputs must be sequences")
    if len(inputs) != len(outputs):
        raise ControlError(ControlStatus.INVALID, "inputs and outputs must have equal length")
    if isinstance(na, bool) or isinstance(nb, bool) or not isinstance(na, int) \
            or not isinstance(nb, int):
        raise ControlError(ControlStatus.INVALID, "na and nb must be ints")
    if na < 1 or nb < 1:
        raise ControlError(ControlStatus.INVALID, "na >= 1 and nb >= 1 required")
    u = tuple(_req_decimal(x, "inputs") for x in inputs)
    y = tuple(_req_decimal(x, "outputs") for x in outputs)
    params = na + nb
    start = max(na, nb)
    rows = len(y) - start
    if rows < params:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "not enough rows for " + str(params) + " parameters")

    regressors: list = []
    targets: list = []
    for k in range(start, len(y)):
        phi = [_frac_of(y[k - i]) for i in range(1, na + 1)]
        phi += [_frac_of(u[k - j]) for j in range(1, nb + 1)]
        regressors.append(phi)
        targets.append(_frac_of(y[k]))

    normal = [[Fraction(0)] * params for _ in range(params)]
    rhs = [Fraction(0)] * params
    for phi, target in zip(regressors, targets):
        for i in range(params):
            for j in range(params):
                normal[i][j] += phi[i] * phi[j]
            rhs[i] += phi[i] * target

    theta = _solve_exact(normal, rhs)
    residual_sq = Fraction(0)
    for phi, target in zip(regressors, targets):
        predicted = sum((phi[i] * theta[i] for i in range(params)), Fraction(0))
        residual_sq += (target - predicted) ** 2
    rms = decimal_sqrt(_decimal_of(residual_sq / Fraction(rows)))
    return ArxFit(
        a=tuple(_decimal_of(v) for v in theta[:na]),
        b=tuple(_decimal_of(v) for v in theta[na:]),
        na=na, nb=nb, rows=rows, residual_rms=rms,
        detail="exact ARX least squares (normal equations over Fraction)",
    )
