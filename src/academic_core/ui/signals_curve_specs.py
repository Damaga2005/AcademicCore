"""Engine results -> :class:`CurvePlotSpec` for the §19 curve plots (SIG-GAP-01).

Each adapter only *reshapes* an engine result into series with axis labels
and units; no signal processing happens here (the numbers plotted are the
engine's). Units follow the engine's own fields.
"""
from __future__ import annotations

import math
from typing import Dict, Optional, Sequence, Tuple

from academic_core.ui.xy_curve_plots import CurvePlotSpec, RefLine, curve_series


def roc_curve_spec(points, title: str = "Curva ROC del detector óptimo", status: str = "") -> CurvePlotSpec:
    """``points``: engine ``RocPoint`` list (``signal_detection.roc_binary``)."""
    pts = sorted(points, key=lambda r: r.pfa)
    return CurvePlotSpec(
        title=title, x_label="P_FA (probabilidad de falsa alarma)", y_label="P_D (probabilidad de detección)",
        series=(curve_series("ROC (teórica)", [r.pfa for r in pts], [r.pd for r in pts], markers=True, fill=True),
                curve_series("Azar (P_D = P_FA)", [0.0, 1.0], [0.0, 1.0])),
        x_range=(0.0, 1.0), y_range=(0.0, 1.0), status=status)


def welch_psd_spec(res, title: str = "PSD estimada (Welch)") -> CurvePlotSpec:
    """``res``: engine ``WelchPSDResult``; dB/Hz against Hz."""
    fs = getattr(res, "fm_hz", None)
    status = (f"{res.num_segments} seg. × {res.segment_length}"
              + (f" · fs={fs:.4g} Hz" if fs else "")
              + f" · P_PSD={res.integrated_power:.4g} vs P_t={res.time_domain_power:.4g}")
    return CurvePlotSpec(
        title=title, x_label="f [Hz]", y_label="PSD [dB/Hz]",
        series=(curve_series("PSD Welch", res.freqs_hz, res.psd_db_per_hz),), status=status)


def learning_curve_spec(curves: Dict[str, Sequence[float]], reference: Optional[Tuple[float, str]] = None,
                        title: str = "Curvas de aprendizaje (MSE)", status: str = "") -> CurvePlotSpec:
    """``curves``: name -> MSE per iteration (``adaptive_filtering.learning_curve_mse``)."""
    series = tuple(curve_series(name, range(len(mse)), mse) for name, mse in curves.items())
    refs = (RefLine("y", reference[0], reference[1]),) if reference else ()
    return CurvePlotSpec(title=title, x_label="iteración n [muestras]", y_label="MSE (escala log)",
                         series=series, y_log=True, ref_lines=refs, status=status)


def group_delay_spec(curves: Dict[str, Tuple[Sequence[float], Sequence[float]]],
                     title: str = "Retardo de grupo τ_g(F)", status: str = "") -> CurvePlotSpec:
    """``curves``: name -> (F normalised [ciclos/muestra], τ_g [muestras]) from ``biquad_sos``."""
    series = tuple(curve_series(name, f, g) for name, (f, g) in curves.items())
    return CurvePlotSpec(title=title, x_label="F [ciclos/muestra]", y_label="τ_g [muestras]",
                         series=series, x_range=(0.0, 0.5), status=status)


def estimator_error_spec(snr_db: Sequence[float], mc_variance: Sequence[float], crb: Sequence[float],
                         title: str = "Varianza del estimador frente a la CRB", status: str = "") -> CurvePlotSpec:
    return CurvePlotSpec(
        title=title, x_label="SNR [dB]", y_label="varianza (escala log)",
        series=(curve_series("Monte Carlo (ML)", snr_db, mc_variance, markers=True),
                curve_series("CRB", snr_db, crb)), y_log=True, status=status)


def ber_vs_snr_spec(snr_db: Sequence[float], ber: Sequence[float], name: str,
                    title: str = "BER frente a SNR", status: str = "") -> CurvePlotSpec:
    return CurvePlotSpec(title=title, x_label="SNR [dB]", y_label="BER (escala log)",
                         series=(curve_series(name, snr_db, ber, markers=True),), y_log=True, status=status)


def iq_time_spec(samples: Sequence[complex], title: str = "Forma de onda compleja I/Q", status: str = "") -> CurvePlotSpec:
    n = list(range(len(samples)))
    return CurvePlotSpec(
        title=title, x_label="n [muestras]", y_label="amplitud",
        series=(curve_series("I = Re{x[n]}", n, [complex(v).real for v in samples]),
                curve_series("Q = Im{x[n]}", n, [complex(v).imag for v in samples])), status=status)


def snr_grid(lo: float, hi: float, step: float):
    k = int(math.floor((hi - lo) / step + 1e-9))
    return [lo + i * step for i in range(k + 1)]


def roc_operating_point(spec: CurvePlotSpec, pfa: float, pd: float) -> CurvePlotSpec:
    """ROC with the detector's current operating point (§19.2 «punto de operación»)."""
    from dataclasses import replace

    pt = curve_series(f"Punto de operación (P_FA={pfa:.3g}, P_D={pd:.3g})", [pfa], [pd], markers=True, line=False)
    return replace(spec, series=spec.series + (pt,))


def error_surface_spec(surface, trajectory: Sequence[Sequence[float]] = (),
                       title: str = "Superficie de error J(w) y trayectoria LMS", status: str = "") -> CurvePlotSpec:
    """``surface``: engine ``ErrorSurface`` (closed-form contours); ``trajectory``:
    LMS coefficient snapshots [(w0, w1), ...] from the engine. Equal axes."""
    series = [curve_series(f"J = {c.level:.3g}", [p[0] for p in c.points], [p[1] for p in c.points])
              for c in surface.contours]
    if trajectory:
        series.append(curve_series("Trayectoria LMS", [w[0] for w in trajectory], [w[1] for w in trajectory]))
    series.append(curve_series(f"w_o (J_min = {surface.j_min:.3g})", [surface.w_opt[0]], [surface.w_opt[1]],
                               markers=True, line=False))
    return CurvePlotSpec(title=title, x_label="w₀", y_label="w₁", series=tuple(series),
                         equal_aspect=True, status=status)


def histogram_spec(hist, theory: Optional[Tuple[Sequence[float], Sequence[float], str]] = None,
                   title: str = "Histograma (densidad)", x_label: str = "x", status: str = "") -> CurvePlotSpec:
    """``hist``: engine ``DensityHistogram`` drawn as its exact staircase
    (bin edges, density); optional theoretical pdf (x, f(x), name)."""
    xs: list = []
    ys: list = []
    for k, dval in enumerate(hist.density):
        xs += [hist.edges[k], hist.edges[k + 1]]
        ys += [dval, dval]
    series = [curve_series(f"Histograma (n={hist.n_in})", [hist.edges[0]] + xs + [hist.edges[-1]], [0.0] + ys + [0.0], fill=True)]
    if theory:
        series.append(curve_series(theory[2], theory[0], theory[1]))
    extra = []
    if hist.n_out_of_range:
        extra.append(f"{hist.n_out_of_range} fuera de rango")
    if hist.n_nonfinite:
        extra.append(f"{hist.n_nonfinite} no finitas")
    st = " · ".join([status] + extra) if extra else status
    return CurvePlotSpec(title=title, x_label=x_label, y_label="densidad de probabilidad", series=tuple(series),
                         status=st)


def convolution_animation_specs(frames, index: int) -> Tuple[CurvePlotSpec, CurvePlotSpec]:
    """Two panels of the animated convolution at frame ``index``
    (§19.2 "Convolución animada"; frames from ``conv_view.convolution_frames``).

    Top (axis k): x[k], h[n−k] and their product. Bottom (axis n): y[m] for
    m ≤ n, the current n and the breakpoints of the overlap. Axis ranges are
    fixed over all frames so the picture does not jump while animating.
    Pure reshaping of the engine frames (no arithmetic on them).
    """
    if not frames:
        raise ValueError("sin fotogramas")
    f = frames[max(0, min(index, len(frames) - 1))]
    k_lo = min(fr.k[0] for fr in frames)
    k_hi = max(fr.k[-1] for fr in frames)
    top_vals = [v for fr in frames for v in fr.x_k + fr.h_flip + fr.product]
    y_all = frames[-1].y_partial
    n_lo, n_hi = frames[0].n, frames[-1].n

    def rng(vals):
        lo, hi = min(min(vals), 0.0), max(max(vals), 0.0)
        pad = 0.08 * ((hi - lo) or 1.0)
        return (lo - pad, hi + pad)

    status = f"n = {f.n} · y[{f.n}] = Σ_k x[k]·h[{f.n}−k] = {f.y_n:.6g} · fotograma {frames.index(f) + 1}/{len(frames)}"
    top = CurvePlotSpec(
        title="x[k], h[n−k] y producto", x_label="k [muestras]", y_label="amplitud",
        series=(curve_series("x[k]", f.k, f.x_k, markers=True, line=False),
                curve_series(f"h[{f.n}−k]", f.k, f.h_flip, markers=True, line=False),
                curve_series("x[k]·h[n−k]", f.k, f.product, markers=True)),
        x_range=(k_lo - 0.5, k_hi + 0.5), y_range=rng(top_vals), status=status)
    refs = (RefLine("x", float(f.n), f"n = {f.n}"),) + tuple(
        RefLine("x", float(b), "ruptura") for b in f.breakpoints if b != f.n)
    bottom = CurvePlotSpec(
        title="Salida y[n] acumulada", x_label="n [muestras]", y_label="y[n]",
        series=(curve_series("y[m], m ≤ n", f.n_out, f.y_partial, markers=True),),
        x_range=(n_lo - 0.5, n_hi + 0.5), y_range=rng(list(y_all)), ref_lines=refs, status=status)
    return top, bottom


def detection_densities_spec(dens, pdf, n: int = 241,
                             title: str = "Densidades condicionadas del estadístico",
                             status: str = "") -> CurvePlotSpec:
    """§19.2: p(z|H0), p(z|H1) with the threshold; the area of each law above
    the threshold is shaded (P_FA under H0, P_D under H1).

    ``dens``: engine ``BinaryStatisticDensities``; ``pdf(x, mean, var)``: the
    engine Gaussian density. Grid: both means ± 4 σ, ``n`` points, plus the
    threshold itself so each shaded tail starts exactly at it.
    """
    lo = min(dens.mean_h0, dens.mean_h1) - 4.0 * dens.std
    hi = max(dens.mean_h0, dens.mean_h1) + 4.0 * dens.std
    var = dens.std ** 2
    xs = [lo + (hi - lo) * k / (n - 1) for k in range(n)]
    thr = dens.threshold_z
    tail = [thr] + [x for x in xs if x > thr]
    return CurvePlotSpec(
        title=title, x_label="z (estadístico suficiente)", y_label="densidad p(z)",
        series=(curve_series("p(z|H0)", xs, [pdf(x, dens.mean_h0, var) for x in xs]),
                curve_series("p(z|H1)", xs, [pdf(x, dens.mean_h1, var) for x in xs]),
                curve_series(f"P_FA = {dens.pfa:.4g} (área bajo H0)", tail,
                             [pdf(x, dens.mean_h0, var) for x in tail], fill=True),
                curve_series(f"P_D = {dens.pd:.4g} (área bajo H1)", tail,
                             [pdf(x, dens.mean_h1, var) for x in tail], fill=True)),
        ref_lines=(RefLine("x", thr, "umbral"),),
        x_range=(lo, hi), status=status)


def unit_circle_sweep_spec(sweep, index: int, floor_db: float = 80.0) -> CurvePlotSpec:
    """§19.3: |H(e^(j2πF))| in dB traced up to frame ``index`` (F on the
    unit circle), fixed axes so the trace grows in place. Values below
    max − ``floor_db`` dB (or −∞ at a zero on the circle) are clipped and
    announced by the renderer."""
    frames = sweep.frames
    index = max(0, min(index, len(frames) - 1))
    finite = [f.mag_db for f in frames if math.isfinite(f.mag_db)]
    top = max(finite) if finite else 0.0
    lo = max(min(finite), top - floor_db) if finite else -floor_db
    pad = max(1.0, 0.06 * (top - lo))
    f = frames[index]
    done = frames[: index + 1]
    return CurvePlotSpec(
        title="|H(e^(j2πF))| al recorrer el círculo unidad",
        x_label="F (frecuencia normalizada)", y_label="|H| (dB)",
        series=(curve_series("|H| recorrido", [g.F for g in done], [g.mag_db for g in done]),),
        ref_lines=(RefLine("x", f.F, f"F = {f.F:.3f}"),),
        x_range=(0.0, frames[-1].F), y_range=(lo - pad, top + pad),
        status=f"F = {f.F:.3f}: |H| = {f.mag_db:.4g} dB, fase = {math.degrees(f.phase_rad):.4g}° · {len(frames)} fotogramas")
