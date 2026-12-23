"""Persistencia y mascaras del diagrama de ojo."""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.gaussian_q import q_func
from academic_core.domain.signals.errors import require_finite
from .errors import fail_closed

# ---------------------------------------------------------------------------
# 4. Diagrama de Ojo con Persistencia Térmica tipo DSO (Phosphor / Inferno)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EyeMaskRegion:
    """Máscara poligonal de violación del diagrama de ojo (ITU-T G.957 / IEEE 802.3)."""
    name: str
    inner_polygon_normalized: List[Tuple[float, float]]  # Puntos (t / T, v / V_peak)
    upper_limit_v: float
    lower_limit_v: float


def get_standard_eye_mask(mask_name: str = "ITU-T STM-1 / OC-3") -> EyeMaskRegion:
    """Máscara normalizada estándar para pruebas de conformidad de transceptores."""
    # Polígono central hexagonal / diamante típico centrado en t=0, v=0
    # x en [-0.25, 0.25], y en [-0.35, 0.35]
    inner = [
        (-0.25, 0.0),
        (-0.15, 0.30),
        (0.15, 0.30),
        (0.25, 0.0),
        (0.15, -0.30),
        (-0.15, -0.30),
    ]
    return EyeMaskRegion(
        name=mask_name,
        inner_polygon_normalized=inner,
        upper_limit_v=1.85,
        lower_limit_v=-1.85,
    )


@dataclass(frozen=True)
class EyePersistenceData:
    """Matriz 2D de persistencia y métricas avanzadas de jitter y factor Q."""
    grid_width: int
    grid_height: int
    density_matrix: List[List[float]]  # Matriz normalizada [0.0, 1.0]
    time_axis: List[float]
    voltage_axis: List[float]
    eye_height: float
    eye_width: float
    jitter_rms_sec: float
    jitter_pp_sec: float
    q_factor: float
    equivalent_ber: float
    mask_violations_count: int
    mask_pass: bool
    #: symbol period in the units of ``t_trace`` (jitter and eye width are in those units)
    t_sym: float = 1.0

    # Derived quantities the eye tab used to compute (2026-12-19, SIG-GAP-03).
    @property
    def eye_width_fraction(self) -> float:
        """Horizontal opening as a fraction of the symbol period."""
        return self.eye_width / self.t_sym

    @property
    def eye_height_fraction_of_polar_ideal(self) -> float:
        """Vertical opening relative to the ideal opening 2 of polar levels ±1."""
        return self.eye_height / 2.0

    @property
    def jitter_rms_ui(self) -> float:
        """RMS jitter in unit intervals (symbol periods)."""
        return self.jitter_rms_sec / self.t_sym

    @property
    def jitter_pp_ui(self) -> float:
        """Peak-to-peak jitter in unit intervals."""
        return self.jitter_pp_sec / self.t_sym

    def jitter_rms_seconds(self, symbol_period_s: float) -> float:
        """RMS jitter in seconds for a physical symbol period."""
        require_finite("jitter_rms_seconds", locals())
        return self.jitter_rms_ui * float(symbol_period_s)

    def jitter_pp_seconds(self, symbol_period_s: float) -> float:
        """Peak-to-peak jitter in seconds for a physical symbol period."""
        require_finite("jitter_pp_seconds", locals())
        return self.jitter_pp_ui * float(symbol_period_s)


@fail_closed
def generate_eye_persistence(
    traces: Sequence[Sequence[float]],
    t_trace: Sequence[float],
    t_sym: float = 1.0,
    mask: Optional[EyeMaskRegion] = None,
    grid_w: int = 120,
    grid_h: int = 90,
) -> EyePersistenceData:
    """Acumula las trazas temporales en un histograma 2D de persistencia y calcula métricas DSO."""
    require_finite("generate_eye_persistence", locals(), positive=("grid_h", "grid_w", "t_sym"))
    if not traces or not t_trace:
        return EyePersistenceData(
            grid_width=grid_w,
            grid_height=grid_h,
            density_matrix=[[0.0] * grid_w for _ in range(grid_h)],
            time_axis=[],
            voltage_axis=[],
            eye_height=0.0,
            eye_width=0.0,
            jitter_rms_sec=0.0,
            jitter_pp_sec=0.0,
            q_factor=0.0,
            equivalent_ber=0.5,
            mask_violations_count=0,
            mask_pass=False,
            t_sym=t_sym,
        )

    min_t, max_t = min(t_trace), max(t_trace)
    all_vals = [v for tr in traces for v in tr]
    max_abs_v = max(1.2, max(abs(v) for v in all_vals) * 1.15) if all_vals else 1.5
    min_v, max_v = -max_abs_v, max_abs_v

    # Crear acumulador 2D
    counts = [[0 for _ in range(grid_w)] for _ in range(grid_h)]
    span_t = max(1e-9, max_t - min_t)
    span_v = max(1e-9, max_v - min_v)

    # 1. Rasterizar segmentos lineales de cada traza en el acumulador
    for tr in traces:
        for idx in range(len(t_trace) - 1):
            t1, t2 = t_trace[idx], t_trace[idx + 1]
            v1, v2 = tr[idx], tr[idx + 1]

            # Sub-muestreo interpolado
            sub_steps = 4
            for s in range(sub_steps):
                frac = float(s) / sub_steps
                t_sub = t1 + frac * (t2 - t1)
                v_sub = v1 + frac * (v2 - v1)

                col = int((t_sub - min_t) / span_t * (grid_w - 1))
                row = int((max_v - v_sub) / span_v * (grid_h - 1))
                col = max(0, min(grid_w - 1, col))
                row = max(0, min(grid_h - 1, row))
                counts[row][col] += 1

    # Normalizar densidad no linealmente (logarítmica / raíz para brillo realista)
    max_c = max(max(r) for r in counts) if counts else 1
    density = [[0.0] * grid_w for _ in range(grid_h)]
    if max_c > 0:
        for r in range(grid_h):
            for c in range(grid_w):
                # Escalado perceptual sqrt
                density[r][c] = math.sqrt(float(counts[r][c]) / float(max_c))

    time_axis = [min_t + c * span_t / float(grid_w - 1) for c in range(grid_w)]
    voltage_axis = [max_v - r * span_v / float(grid_h - 1) for r in range(grid_h)]

    # 2. Medición estadística del Factor Q en t = 0
    mid_idx = len(t_trace) // 2
    samples_at_zero = [tr[mid_idx] for tr in traces]
    upper_samples = [s for s in samples_at_zero if s > 0]
    lower_samples = [s for s in samples_at_zero if s <= 0]

    mu1 = sum(upper_samples) / max(1, len(upper_samples)) if upper_samples else 1.0
    mu0 = sum(lower_samples) / max(1, len(lower_samples)) if lower_samples else -1.0

    std1 = math.sqrt(sum((s - mu1) ** 2 for s in upper_samples) / max(1, len(upper_samples))) if len(upper_samples) > 1 else 0.05
    std0 = math.sqrt(sum((s - mu0) ** 2 for s in lower_samples) / max(1, len(lower_samples))) if len(lower_samples) > 1 else 0.05

    std1 = max(1e-4, std1)
    std0 = max(1e-4, std0)

    q_factor = max(0.0, (mu1 - mu0) / (std1 + std0))
    # BER equivalente = Q(factor Q), con la Q del motor canónico comms
    # (vía el adaptador trs_digital.q_func; SIG-GAP-07: antes erfc propia)
    eq_ber = q_func(q_factor)

    # Apertura vertical (Eye Height) = (mu1 - 3*sigma1) - (mu0 + 3*sigma0)
    eye_h = max(0.0, (mu1 - 2.5 * std1) - (mu0 + 2.5 * std0))

    # 3. Medición de Jitter en cruces por cero (Zero-Crossings) alrededor de t = -T/2 o +T/2
    zero_crossings_t: List[float] = []
    for tr in traces:
        for idx in range(len(t_trace) - 1):
            v1, v2 = tr[idx], tr[idx + 1]
            if (v1 <= 0.0 <= v2) or (v2 <= 0.0 <= v1):
                t1, t2 = t_trace[idx], t_trace[idx + 1]
                dv = v2 - v1
                if abs(dv) > 1e-9:
                    t_cross = t1 - v1 * (t2 - t1) / dv
                    # Nos centramos en los flancos cercanos a +- t_sym / 2
                    if abs(abs(t_cross) - 0.5 * t_sym) < 0.25 * t_sym:
                        zero_crossings_t.append(t_cross)

    # Medir jitter en torno al flanco izquierdo o derecho de forma separada
    left_cross = [t for t in zero_crossings_t if t < 0.0]
    right_cross = [t for t in zero_crossings_t if t > 0.0]

    edge = left_cross if len(left_cross) >= 4 else (right_cross if len(right_cross) >= 4 else [])
    if len(edge) >= 4:
        mean_cross = sum(edge) / len(edge)
        jitter_rms = math.sqrt(sum((t - mean_cross) ** 2 for t in edge) / len(edge))
        jitter_pp = max(edge) - min(edge)
    else:
        jitter_rms = 0.02 * t_sym
        jitter_pp = 0.06 * t_sym

    eye_w = max(0.1, t_sym - jitter_pp)

    # 4. Test de violación de máscara
    violations = 0
    if mask is not None:
        poly = mask.inner_polygon_normalized
        # Comprobar si algún punto de las trazas penetra el hexágono interior
        for tr in traces:
            for t_val, v_val in zip(t_trace, tr):
                # Normalizar a t / t_sym y v / max(mu1, 1.0)
                t_norm = t_val / t_sym
                v_norm = v_val / max(1e-6, mu1)

                # Point-in-polygon test (ray casting algorithm)
                inside = False
                n_pts = len(poly)
                j = n_pts - 1
                for i in range(n_pts):
                    xi, yi = poly[i]
                    xj, yj = poly[j]
                    if ((yi > v_norm) != (yj > v_norm)):
                        x_int = (xj - xi) * (v_norm - yi) / (yj - yi) + xi
                        if t_norm < x_int:
                            inside = not inside
                    j = i

                if inside:
                    violations += 1
                elif v_norm > mask.upper_limit_v or v_norm < mask.lower_limit_v:
                    violations += 1

    mask_pass = (violations == 0)

    return EyePersistenceData(
        grid_width=grid_w,
        grid_height=grid_h,
        density_matrix=density,
        time_axis=time_axis,
        voltage_axis=voltage_axis,
        eye_height=eye_h,
        eye_width=eye_w,
        jitter_rms_sec=jitter_rms,
        jitter_pp_sec=jitter_pp,
        q_factor=q_factor,
        equivalent_ber=eq_ber,
        mask_violations_count=violations,
        mask_pass=mask_pass,
        t_sym=t_sym,
    )


