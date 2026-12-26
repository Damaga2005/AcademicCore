# SPDX-License-Identifier: MIT
"""Parks-McClellan (Remez exchange) FIR design.

Optimal minimax linear-phase FIR design by the Remez exchange algorithm:
the weighted error equioscillates at ``K + 1`` extremal frequencies for a
length-``L`` symmetric filter (``K`` cosine coefficients). Supports
Type I (odd length) and Type II (even length) symmetric filters over
arbitrary desired-response bands with per-band weights.

Public entry points: ``design_fir_parks_mcclellan_bands`` (general bands)
and ``design_fir_parks_mcclellan`` (from a ``FilterTemplate``).
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import List, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.fir_design import estimate_firpm_order
from academic_core.domain.signals.parameter_estimation import solve_linear_system as _solve_linear
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry

Band = Tuple[float, float, float, float]  # (F_lo, F_hi, desired, weight)


@dataclass(frozen=True)
class BandErrorReport:
    """Errores medidos de una banda tras el diseno."""

    band_index: int
    desired: float
    max_abs_error: float
    max_weighted_error: float


@dataclass(frozen=True)
class ParksMcClellanResult:
    """Resultado del diseno Parks-McClellan (intercambio de Remez)."""

    b_coefficients: List[float]
    order_M: int
    length_L: int
    delta: float
    weighted_error_max: float
    extremal_freqs_norm: List[float]
    iterations: int
    converged: bool
    band_errors: List[BandErrorReport]

    @property
    def h(self) -> List[float]:
        return self.b_coefficients


def _basis(K: int, type_ii: bool, omega: float) -> List[float]:
    if type_ii:
        return [math.cos((k + 0.5) * omega) for k in range(K)]
    return [math.cos(k * omega) for k in range(K)]


def _validate_bands(bands: Sequence[Band]) -> List[Band]:
    if not bands:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos una banda")
    checked: List[Band] = []
    prev_hi = -1.0
    for (lo, hi, desired, weight) in bands:
        if not (0.0 <= lo < hi <= 0.5):
            raise SignalsError(SignalsStatus.INVALID, f"Banda invalida ({lo}, {hi}): debe cumplir 0 <= F_lo < F_hi <= 0.5")
        if weight <= 0:
            raise SignalsError(SignalsStatus.INVALID, "El peso de cada banda debe ser > 0")
        if lo < prev_hi:
            raise SignalsError(SignalsStatus.INVALID, "Las bandas no pueden solaparse ni estar desordenadas")
        prev_hi = hi
        checked.append((float(lo), float(hi), float(desired), float(weight)))
    return checked


def _desired_weight_at(bands: Sequence[Band], F: float) -> Tuple[float, float, int]:
    for idx, (lo, hi, desired, weight) in enumerate(bands):
        if lo - 1e-12 <= F <= hi + 1e-12:
            return desired, weight, idx
    raise SignalsError(SignalsStatus.INVALID, f"F={F} fuera de las bandas de diseno")


def _at_least_some(bands: Sequence[Band], R: int, type_ii: bool) -> List[float]:
    """R puntos: dos por banda (uno si no llega) y el resto segun lo ancha que es cada una."""
    width = sum(hi - lo for lo, hi, _, _ in bands)
    least = 2 if R >= 2 * len(bands) else 1
    spare = max(0, R - least * len(bands))
    wanted = [spare * (hi - lo) / width for lo, hi, _, _ in bands]
    counts = [least + int(w) for w in wanted]
    for k in sorted(range(len(bands)), key=lambda k: int(wanted[k]) - wanted[k])[: max(0, R - sum(counts))]:
        counts[k] += 1
    points: List[float] = []
    for (lo, hi, _, _), n in zip(bands, counts):
        top = hi - (hi - lo) * 0.25 / n if type_ii and hi >= 0.5 - 1e-12 else hi       # con L par, en F = 0.5 el error es cero
        points += [lo + (top - lo) * i / (n - 1) for i in range(n)] if n > 1 else [(lo + top) / 2.0]
    return points[:R]


@engine_entry
def design_fir_parks_mcclellan_bands(
    bands: Sequence[Band],
    num_taps: int,
    max_iterations: int = 100,
    grid_density: int = 32,
) -> ParksMcClellanResult:
    """Diseno minimax por intercambio de Remez sobre bandas arbitrarias.

    ``bands``: tuplas (F_lo, F_hi, deseada, peso) con F en [0, 0.5],
    ordenadas y sin solapes. ``num_taps``: longitud L (impar -> Tipo I,
    par -> Tipo II). Si no converge en ``max_iterations`` devuelve la
    mejor solucion encontrada con ``converged=False`` (nunca presenta un
    no-convergido como optimo).
    """
    bands = _validate_bands(bands)
    if num_taps < 3:
        raise SignalsError(SignalsStatus.INVALID, "num_taps debe ser >= 3")
    if max_iterations < 1:
        raise SignalsError(SignalsStatus.INVALID, "max_iterations debe ser >= 1")
    type_ii = (num_taps % 2 == 0)
    K = num_taps // 2 if type_ii else (num_taps + 1) // 2
    R = K + 1
    if type_ii and any(hi >= 0.5 - 1e-12 and desired != 0.0 for (_, hi, desired, _) in bands):
        raise SignalsError(
            SignalsStatus.INVALID,
            "Filtro Tipo II (L par) tiene cero forzado en F=0.5: no puede tener deseada != 0 en esa banda",
        )

    total_grid = min(16384, max(1024, grid_density * num_taps))
    total_width = sum(hi - lo for (lo, hi, _, _) in bands)
    grid_F: List[float] = []
    grid_band: List[int] = []
    for idx, (lo, hi, _, _) in enumerate(bands):
        n_pts = max(8, int(round(total_grid * (hi - lo) / total_width)))
        for i in range(n_pts):
            grid_F.append(lo + (hi - lo) * i / (n_pts - 1) if n_pts > 1 else lo)
            grid_band.append(idx)
    grid_w = [2.0 * math.pi * f for f in grid_F]
    grid_desired = [bands[b][2] for b in grid_band]
    grid_weight = [bands[b][3] for b in grid_band]

    from academic_core.domain.signals.backend import backend

    use_np = backend.has_numpy
    if use_np:
        import numpy as np  # type: ignore

        k_vec = np.arange(K, dtype=float) + (0.5 if type_ii else 0.0)
        grid_basis_np = np.cos(np.outer(np.asarray(grid_w, dtype=float), k_vec))
        grid_des_np = np.asarray(grid_desired, dtype=float)
        grid_wgt_np = np.asarray(grid_weight, dtype=float)
        jumps = np.diff(np.asarray(grid_band)) != 0
        edges_np = np.concatenate([[True], jumps]) | np.concatenate([jumps, [True]])      # primer y ultimo punto de cada banda
        grid_basis = None
    else:
        grid_basis = [_basis(K, type_ii, w) for w in grid_w]

    best = None
    converged = False
    delta = 0.0
    coeffs: List[float] = [0.0] * K
    iterations = 0
    # Con los puntos de partida repartidos por igual, una banda simetrica (o F = 0.5
    # con L par, donde todo vale cero) puede dar delta = 0 y no hay de donde tirar:
    # entonces se empieza otra vez con otro reparto.
    span = total_width * (1.0 - 0.25 / R) if type_ii else total_width

    def spread(warp: float) -> List[float]:
        points: List[float] = []
        for r in range(R):
            u = span * (r / (R - 1)) ** warp if R > 1 else total_width / 2.0
            acc = 0.0
            for (lo, hi, _, _) in bands:
                if u <= acc + (hi - lo):
                    points.append(lo + (u - acc))
                    break
                acc += hi - lo
            else:
                points.append(bands[-1][1])
        return points

    starts = [spread(warp) for warp in (1.0, 1.08, 0.92, 1.2, 0.8)]
    # Una banda muy estrecha (quitar 50 Hz) puede quedarse sin ningun punto: todos piden
    # lo mismo, delta = 0, y el intercambio no arranca. Entonces manda el reparto que le
    # da los suyos a cada banda; si no, es el ultimo recurso.
    empty = any(not any(lo <= F <= hi for F in starts[0]) for lo, hi, _, _ in bands)
    starts.insert(0 if empty else len(starts), _at_least_some(bands, R, type_ii))
    for extremal_F in starts:
        for iterations in range(1, max_iterations + 1):
            if use_np:
                mat_np = np.empty((R, R), dtype=float)
                rhs_np = np.empty(R, dtype=float)
                wgt_np = np.empty(R, dtype=float)
                for i, F in enumerate(extremal_F):
                    des, wgt, _ = _desired_weight_at(bands, F)
                    mat_np[i, :K] = np.cos((2.0 * math.pi * F) * k_vec)
                    mat_np[i, K] = (-1.0 if (i & 1) else 1.0) / wgt
                    rhs_np[i] = des
                    wgt_np[i] = wgt
                try:
                    sol_np = np.linalg.solve(mat_np, rhs_np)
                    coeffs = sol_np[:K].tolist()
                    delta = float(sol_np[K])
                except np.linalg.LinAlgError:
                    sol = _solve_linear(mat_np.tolist(), rhs_np.tolist())
                    coeffs = sol[:K]
                    delta = sol[K]
                    sol_np = np.asarray(sol, dtype=float)
                errors_np = grid_wgt_np * (grid_des_np - grid_basis_np @ sol_np[:K])
                errors = errors_np.tolist()
                wmax = float(np.max(np.abs(errors_np)))
            else:
                matrix: List[List[float]] = []
                rhs: List[float] = []
                for i, F in enumerate(extremal_F):
                    des, wgt, _ = _desired_weight_at(bands, F)
                    row = _basis(K, type_ii, 2.0 * math.pi * F) + [(-1.0) ** i / wgt]
                    matrix.append(row)
                    rhs.append(des)
                sol = _solve_linear(matrix, rhs)
                coeffs = sol[:K]
                delta = sol[K]

                errors = [
                    grid_weight[gi] * (grid_desired[gi] - sum(c * b for c, b in zip(coeffs, grid_basis[gi])))
                    for gi in range(len(grid_F))
                ]
                wmax = max(abs(e) for e in errors)
            if best is None or wmax < best[0]:
                best = (wmax, coeffs[:], abs(delta), extremal_F[:], iterations)

            candidates: List[Tuple[int, float]] = []
            if use_np:
                steps = np.diff(errors_np)
                picked = edges_np.copy()
                picked[1:-1] |= steps[:-1] * steps[1:] < 0.0            # los bordes de banda ya estan dentro
                candidates = [(gi, errors[gi]) for gi in np.flatnonzero(picked).tolist()]
            else:
                for gi in range(len(grid_F)):
                    is_edge = gi == 0 or gi == len(grid_F) - 1 or grid_band[gi] != grid_band[gi - 1] or grid_band[gi] != grid_band[gi + 1]
                    if is_edge or (errors[gi] - errors[gi - 1]) * (errors[gi + 1] - errors[gi]) < 0.0:
                        candidates.append((gi, errors[gi]))
            alt: List[Tuple[int, float]] = []
            for gi, e in candidates:
                # Con L par el error en F = 0.5 es cero salvo redondeo: no es un extremo.
                if abs(e) <= 1e-9 * wmax:
                    continue
                if alt and (alt[-1][1] > 0) == (e > 0):
                    if abs(e) > abs(alt[-1][1]):
                        alt[-1] = (gi, e)
                else:
                    alt.append((gi, e))
            while len(alt) > R + 1:                      # sobran dos: fuera la pareja vecina mas baja, y siguen alternando
                k = min(range(len(alt) - 1), key=lambda i: max(abs(alt[i][1]), abs(alt[i + 1][1])))
                if min(abs(alt[0][1]), abs(alt[-1][1])) <= max(abs(alt[k][1]), abs(alt[k + 1][1])):
                    alt.pop(0 if abs(alt[0][1]) <= abs(alt[-1][1]) else -1)
                else:
                    del alt[k:k + 2]
            while len(alt) > R:
                if abs(alt[0][1]) <= abs(alt[-1][1]):
                    alt.pop(0)
                else:
                    alt.pop()
            guard = 0
            while len(alt) < R and guard < 4 * R:
                guard += 1
                before = alt[:]
                chosen = {gi for gi, _ in alt}
                if use_np:
                    free = np.abs(errors_np)
                    free[list(chosen)] = 0.0
                    cand_gi = int(np.argmax(free))
                else:
                    cand_gi = max(range(len(grid_F)), key=lambda gi: abs(errors[gi]) if gi not in chosen else 0.0)
                alt.append((cand_gi, errors[cand_gi]))
                alt.sort(key=lambda t: t[0])
                alt2: List[Tuple[int, float]] = []
                for gi, e in alt:
                    if alt2 and (alt2[-1][1] > 0) == (e > 0):
                        if abs(e) > abs(alt2[-1][1]):
                            alt2[-1] = (gi, e)
                    else:
                        alt2.append((gi, e))
                if alt2 == before:                       # repetirlo daria lo mismo
                    break
                alt = alt2
            new_extremal_F = [grid_F[gi] for gi, _ in alt]

            if use_np:
                extremal_errs = (np.abs(rhs_np - mat_np[:, :K] @ sol_np[:K]) * wgt_np).tolist()
            else:
                extremal_errs = []
                for F in extremal_F:
                    des, wgt, _ = _desired_weight_at(bands, F)
                    amp = sum(c * b for c, b in zip(coeffs, _basis(K, type_ii, 2.0 * math.pi * F)))
                    extremal_errs.append(abs(wgt * (des - amp)))
            equiosc = (max(extremal_errs) - min(extremal_errs)) <= 1e-3 * max(1.0, abs(delta)) if extremal_errs else False
            if equiosc and wmax <= abs(delta) * 1.001 + 1e-9:
                converged = True
                break
            if new_extremal_F == extremal_F or len(new_extremal_F) != R:
                break
            extremal_F = new_extremal_F
        if converged:
            break

    assert best is not None
    if not converged:
        _, coeffs, delta, extremal_F, iterations = best
    else:
        delta = abs(delta)
    L = num_taps
    M = L - 1
    h = [0.0] * L
    if not type_ii:
        mid = M // 2
        h[mid] = coeffs[0]
        for k in range(1, K):
            h[mid - k] = coeffs[k] / 2.0
            h[mid + k] = coeffs[k] / 2.0
    else:
        for k in range(K):
            h[K - k - 1] += coeffs[k] / 2.0
            h[K + k] += coeffs[k] / 2.0
    band_errors: List[BandErrorReport] = []
    weighted_max = 0.0
    if use_np:
        amps_np = grid_basis_np @ np.asarray(coeffs, dtype=float)
        gb_np = np.asarray(grid_band, dtype=int)
        for idx, (_, _, desired, wgt) in enumerate(bands):
            vals_np = np.abs(desired - amps_np[gb_np == idx])
            mae = float(vals_np.max()) if vals_np.size else 0.0
            weighted_max = max(weighted_max, mae * wgt)
            band_errors.append(BandErrorReport(band_index=idx, desired=desired, max_abs_error=mae, max_weighted_error=mae * wgt))
    else:
        for idx, (_, _, desired, wgt) in enumerate(bands):
            vals = []
            for gi in range(len(grid_F)):
                if grid_band[gi] != idx:
                    continue
                amp = sum(c * b for c, b in zip(coeffs, grid_basis[gi]))
                vals.append(abs(desired - amp))
            mae = max(vals) if vals else 0.0
            weighted_max = max(weighted_max, mae * wgt)
            band_errors.append(BandErrorReport(band_index=idx, desired=desired, max_abs_error=mae, max_weighted_error=mae * wgt))
    return ParksMcClellanResult(
        b_coefficients=h,
        order_M=M,
        length_L=L,
        delta=float(delta),
        weighted_error_max=float(weighted_max),
        extremal_freqs_norm=[float(f) for f in extremal_F],
        iterations=int(iterations),
        converged=bool(converged),
        band_errors=band_errors,
    )


def fir_magnitude_response(b: Sequence[float], freqs_norm: Sequence[float]) -> List[float]:
    """|H(F)| = |sum_n h[n] e^{-j 2 pi F n}| para F en [0, 0.5]."""
    require_finite("fir_magnitude_response", locals())
    out: List[float] = []
    for F in freqs_norm:
        if not (0.0 <= F <= 0.5):
            raise SignalsError(SignalsStatus.INVALID, f"F={F} fuera de [0, 0.5]")
        acc = 0.0j
        for n, hn in enumerate(b):
            acc += hn * cmath.exp(complex(0.0, -2.0 * math.pi * F * n))
        out.append(abs(acc))
    return out


@engine_entry
def design_fir_parks_mcclellan(template: FilterTemplate, num_taps: int | None = None) -> ParksMcClellanResult:
    """Diseno Parks-McClellan desde una plantilla paso bajo/paso alto.

    Paso bajo: Fp < Fa. Paso alto: Fa < Fp (Fp = borde de paso, Fa =
    borde de parada). Pesos para igualar rizados: Wp = 1/delta_p,
    Wa = 1/delta_a. Para paso banda / banda eliminada usar
    ``design_fir_parks_mcclellan_bands``. Si ``num_taps`` es None se usa
    la estimacion de Herrmann (``estimate_firpm_order``).
    """
    if num_taps is None:
        _, num_taps = estimate_firpm_order(template)
    if template.filter_type == FilterType.LOWPASS:
        if not (0.0 <= template.Fp < template.Fa <= 0.5):
            raise SignalsError(SignalsStatus.INVALID, "Paso bajo: se requiere Fp < Fa")
        bands: List[Band] = [
            (0.0, template.Fp, 1.0, 1.0 / template.delta_p),
            (template.Fa, 0.5, 0.0, 1.0 / template.delta_a),
        ]
    elif template.filter_type == FilterType.HIGHPASS:
        if not (0.0 <= template.Fa < template.Fp <= 0.5):
            raise SignalsError(SignalsStatus.INVALID, "Paso alto: se requiere Fa < Fp (Fp = borde de paso, Fa = borde de parada)")
        bands = [
            (0.0, template.Fa, 0.0, 1.0 / template.delta_a),
            (template.Fp, 0.5, 1.0, 1.0 / template.delta_p),
        ]
    else:
        raise SignalsError(
            SignalsStatus.INVALID,
            "FilterTemplate de dos bordes no expresa paso banda/banda eliminada: usa design_fir_parks_mcclellan_bands",
        )
    return design_fir_parks_mcclellan_bands(bands, num_taps)

def find_minimal_parks_mcclellan_length(template: FilterTemplate, max_taps: int = 401) -> ParksMcClellanResult:
    """Menor longitud impar (Tipo I) cuyo diseno cumple la plantilla LP/HP.

    Busca desde una cota baja (estimacion de Herrmann menos un margen)
    aumentando de 2 en 2 hasta que los rizados medidos en las bandas
    cumplen delta_p y delta_a. Falla si no se alcanza con ``max_taps``.
    """
    est_M, est_L = estimate_firpm_order(template)
    L = max(5, est_L - 10)
    if L % 2 == 0:
        L += 1
    while L <= max_taps:
        res = design_fir_parks_mcclellan(template, L)
        errs = {b.desired: b.max_abs_error for b in res.band_errors}
        pass_err = errs.get(1.0, float('inf'))
        stop_err = errs.get(0.0, float('inf'))
        if pass_err <= template.delta_p and stop_err <= template.delta_a:
            return res
        L += 2
    raise SignalsError(SignalsStatus.INVALID, f"Ninguna longitud <= {max_taps} cumple la plantilla")
