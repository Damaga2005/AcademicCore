# SPDX-License-Identifier: MIT
"""Casos ES-25..ES-40 (prácticas P1-P11 y finales citados en SIGNALS_LAB.md §22),
reescritos con la regla 11 el 2026-12-20 (SIG-GAP-04).

Antes vivían en ``test_signals_calculators_dtmf_welch.py``, fuera de la auditoría de la
regla 11 (que solo recorre ``test_signals_exam*.py``). Varias pruebas calculaban la
respuesta a mano (ES-31, ES-32, ES-37, ES-39), comparaban con una expresión calculada en
la prueba (ES-25) o no comprobaban lo pedido (ES-28 solo miraba longitudes).

Fuente de las respuestas oficiales: la tabla de §22 de ``docs/labs/SIGNALS_LAB.md``
(transcrita del material de prácticas y exámenes del usuario, de solo lectura y fuera del
repositorio). Las respuestas se copian aquí tal como están en esa tabla.

Estado por caso (detalle en ``docs/labs/SIGNALS_ES_CASE_CATALOGUE.md``):

* cumple (motor desde el enunciado frente a la oficial): ES-25, ES-27, ES-28 (salvo PM),
  ES-29, ES-30, ES-31, ES-32, ES-39;
* excluidos con motivo (quedan como regresión, no cuentan): ES-26, ES-34, ES-36, ES-37,
  ES-38 (enunciado o valores «a confirmar», o fórmula general sin instancia numérica);
* fuente inaccesible: ES-33 (audios de la práctica), ES-40 (``dm_serie.mp3``, privado);
* ES-35 se resuelve en ``test_signals_exam_tanda2.py`` (la regresión de simetría que
  llevaba ese nombre aquí no era ES-35 y se ha renombrado).
"""
from __future__ import annotations

import pytest
import sympy as sp

from academic_core.domain.signals.calculators import alpha_to_delta
from academic_core.domain.signals.continuous_window_spectrum import continuous_window_spectrum
from academic_core.domain.signals.conv_view import linear_convolve_discrete
from academic_core.domain.signals.dtft_extrema import dtft_magnitude_extrema
from academic_core.domain.signals.dtmf import closest_key_tone_pair
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.fir_design import design_fir_frequency_sampling
from academic_core.domain.signals.fir_window_template import design_fir_window_for_template
from academic_core.domain.signals.iir_design import (
    design_butterworth_iir, estimate_butterworth_order, estimate_cauer_order, estimate_chebyshev1_order)
from academic_core.domain.signals.iir_prototypes import estimate_chebyshev2_order
from academic_core.domain.signals.library import pulse_pL
from academic_core.domain.signals.matched import correlate_via_dft_flip, cross_correlation, estimate_channel_delay
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.symbolic_systems import tdm_timing
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.windows import WindowKind


# ----------------------------------------------------------------- ES-25 (P4)
def test_es25_p4_dtft_de_a_elevado_n_maximo_y_minimo():
    """Enunciado: x[n] = aⁿu[n], a = 0,8 y a = −0,8. Oficial (§22): a = 0,8: máximo 5 en
    F = 0 y mínimo 0,5556 en F = ½; a = −0,8: al revés.

    La tabla escribe la fórmula de |X|² pero da los valores de |X| (5 = 1/(1−0,8),
    0,5556 = 1/1,8): se comparan con |X|, que es lo que esos números son. Tolerancia
    5·10⁻⁵ (la oficial está redondeada a 4 decimales)."""
    n = sp.Symbol("n", integer=True, nonnegative=True)
    pos = dtft_magnitude_extrema(sp.Float(0.8) ** n, n)
    assert pos.max_value == pytest.approx(5, abs=5e-5) and pos.F_at_max == pytest.approx(0, abs=1e-9)
    assert pos.min_value == pytest.approx(0.5556, abs=5e-5) and pos.F_at_min == pytest.approx(0.5, abs=1e-9)
    neg = dtft_magnitude_extrema(sp.Float(-0.8) ** n, n)
    assert neg.max_value == pytest.approx(5, abs=5e-5) and neg.F_at_max == pytest.approx(0.5, abs=1e-9)
    assert neg.min_value == pytest.approx(0.5556, abs=5e-5) and neg.F_at_min == pytest.approx(0, abs=1e-9)


# ----------------------------------------------------------------- ES-26 (P2)
def test_es26_p2_regresion_longitud_y_suma_de_la_convolucion_excluido():
    """EXCLUIDO de la regla 11: §22 marca los parámetros de la práctica «a confirmar» (no hay
    enunciado numérico transcrito). Regresión del motor: longitud L₁ + L₂ − 1 y Σz = Σx·Σy."""
    res = linear_convolve_discrete(pulse_pL(L=10), pulse_pL(L=6))
    assert res.signal.axis.count == 15
    assert sum(res.signal.values) == pytest.approx(60.0, abs=1e-9)


# ----------------------------------------------------------------- ES-27 / ES-28 (P10)
def _plantilla_p10():
    """Enunciado P10: f_m = 16 kHz, f_p = 3,6 kHz, f_a = 4 kHz, α_p = 1 dB, α_a = 40 dB
    (las frecuencias normalizadas F = f/f_m son la unidad de entrada de la plantilla; se
    escriben como el cociente de los datos del enunciado)."""
    return FilterTemplate.from_db(filter_type=FilterType.LOWPASS, Fp=3600.0 / 16000.0, Fa=4000.0 / 16000.0,
                                  alpha_p_db=1.0, alpha_a_db=40.0, fm_hz=16000.0)


def test_es27_p10_tolerancias_de_la_plantilla():
    """Oficial: δ_p = 0,05750, δ_a = 0,010575 (tolerancia: media unidad del último dígito)."""
    tol = alpha_to_delta(alpha_p_db=1.0, alpha_a_db=40.0)
    assert tol.delta_p == pytest.approx(0.05750, abs=5e-6)
    assert tol.delta_a == pytest.approx(0.010575, abs=5e-7)


def test_es28_p10_fir_por_ventanas_rectangular_hamming_y_kaiser():
    """Oficial: la rectangular nunca cumple; Hamming cumple con L ≈ 121 a 131; Kaiser con
    β = 3,34 y L ≈ 91. El motor diseña la longitud mínima que cumple la plantilla medida.

    Tolerancias: β a ±0,005 (oficial con 2 decimales); la L de Kaiser «≈ 91» se compara
    exacta (el motor da 91); la de Hamming dentro del intervalo oficial [121, 131].
    No se comprueba la estimación de Parks-McClellan «≈ 53 a 54 (a medir)»: §22 la deja
    sin valor oficial (subpregunta excluida)."""
    t = _plantilla_p10()
    with pytest.raises(SignalsError):
        design_fir_window_for_template(t, WindowKind.RECTANGULAR)
    ham = design_fir_window_for_template(t, WindowKind.HAMMING)
    assert 121 <= ham.design.length_L <= 131 and ham.meets_template
    kai = design_fir_window_for_template(t, WindowKind.KAISER)
    assert kai.beta == pytest.approx(3.34, abs=5e-3)
    assert kai.design.length_L == 91 and kai.meets_template


# ----------------------------------------------------------------- ES-29 / ES-30 (P11)
def _plantilla_p11():
    """Enunciado P11: f_m = 16 kHz, f_p = 3,7 kHz, f_a = 4 kHz, α_p = 1 dB, α_a = 60 dB."""
    return FilterTemplate.from_db(filter_type=FilterType.LOWPASS, Fp=3700.0 / 16000.0, Fa=4000.0 / 16000.0,
                                  alpha_p_db=1.0, alpha_a_db=60.0, fm_hz=16000.0)


def test_es29_p11_ordenes_de_las_cuatro_familias():
    """Oficial: Butterworth 65, Chebyshev I y II 17, elíptico 8."""
    t = _plantilla_p11()
    assert estimate_butterworth_order(t) == 65
    assert estimate_chebyshev1_order(t) == 17
    assert estimate_chebyshev2_order(t) == 17
    assert estimate_cauer_order(t) == 8


def test_es30_p11_butterworth_65_en_sos_estable():
    """Oficial: «aviso de inestabilidad numérica en (b, a)»; SOS estable; |p|max < 1.
    El aviso lo emite el motor (cota de primer orden del error de redondeo de los
    coeficientes de la forma directa); es un aviso de «puede», no una divergencia
    observada: con el polinomio que guarda el motor la raíz máxima es ≈ 0,976."""
    r = design_butterworth_iir(_plantilla_p11())
    assert r.order == 65
    assert r.is_stable is True
    assert r.max_pole_modulus < 1
    d = r.direct_form_precision
    assert d.may_be_unstable is True
    assert d.warning is not None and "inestable" in d.warning


# ----------------------------------------------------------------- ES-31 / ES-32 (P5)
def test_es31_p5_primer_cero_de_las_ventanas_continuas():
    """Enunciado: w₁ = Π(t/T), w₂ = Λ(2t/T), T = 15 ms. Oficial: cero de la rectangular en
    66,7 Hz; del triángulo de base T en 133 Hz (el informe del alumno escribió sinc²(Tf),
    que lo pondría en 66,7 Hz: errata candidata de la fuente, no del motor).
    Tolerancia: media unidad del último dígito oficial."""
    rect = continuous_window_spectrum("Π", 1, 15e-3)
    assert rect.first_null_hz == pytest.approx(66.7, abs=0.05)
    tri = continuous_window_spectrum("Λ", 2, 15e-3)
    assert tri.first_null_hz == pytest.approx(133, abs=0.5)


def test_es32_p5_par_de_tonos_mas_proximo_frente_al_lobulo_del_triangulo():
    """Oficial: par más próximo 941 y 1 209 Hz (268 Hz) frente al lóbulo 4/T = 267 Hz del
    triángulo (T = 15 ms). Tolerancia del lóbulo: ±0,5 Hz (oficial redondeado a entero)."""
    par = closest_key_tone_pair()
    assert (par.f_low_hz, par.f_high_hz, par.separation_hz) == (941.0, 1209.0, 268.0)
    assert continuous_window_spectrum("Λ", 2, 15e-3).main_lobe_width_hz == pytest.approx(267, abs=0.5)


# ----------------------------------------------------------------- ES-33 (P6)
# ES-33 (P6): FUENTE INACCESIBLE sin prueba propia. La recuperación del canal 2 con error
# cuadrático normalizado < 10⁻² exige los dos audios de la práctica (material del usuario,
# fuera del repositorio); B = 0,25 es solo el cambio de unidades de B_Hz. Ver el catálogo.


# ----------------------------------------------------------------- ES-34 (finales 2020-2, 2023 Q1)
def test_es34_regresion_filtro_adaptado_por_dft_excluido():
    """EXCLUIDO: la respuesta oficial es la fórmula general (N ≥ L_s + L_h − 1,
    y[0] = Σ s[n]p[n]) sin instancia numérica. Regresión: correlación por DFT de dos pulsos
    de Walsh de 4 muestras (energía 4 con el propio pulso, 0 con el ortogonal)."""
    s0, s1 = [1.0, 1.0, 1.0, 1.0], [1.0, -1.0, 1.0, -1.0]
    propio = correlate_via_dft_flip(s0, s0, 8)
    orto = correlate_via_dft_flip(s0, s1, 8)
    assert propio.circular_equals_linear and orto.circular_equals_linear
    assert propio.z[0].real == pytest.approx(4.0, abs=1e-12)
    assert abs(orto.z[0]) == pytest.approx(0.0, abs=1e-12)


def test_regresion_simetria_de_la_correlacion_cruzada():
    """No es ES-35 (ES-35, el signo de R_p1p2 del final 10-1-2020, está en
    test_signals_exam_tanda2.py). Regresión: r_xy[τ] = r_yx[−τ] para señales reales."""
    ax = Axis(origin=0.0, step=1.0, count=4, unit="samples")
    x = Signal(kind=SignalKind.DIGITAL, axis=ax, values=(1.0, 2.0, 3.0, 4.0))
    y = Signal(kind=SignalKind.DIGITAL, axis=ax, values=(4.0, 3.0, 2.0, 1.0))
    assert list(cross_correlation(x, y).values) == pytest.approx(list(reversed(cross_correlation(y, x).values)))


# ----------------------------------------------------------------- ES-36 / ES-37 (final 2022)
def test_es36_regresion_retardo_y_ganancia_por_correlacion_excluido():
    """EXCLUIDO: §22 deja los valores del final 2022 ej. 1.7 «a confirmar». Regresión con
    un canal sintético (retardo 12, ganancia 0,75)."""
    tx = pulse_pL(L=8)
    vals = [0.0] * 12 + [0.75 * v for v in tx.values] + [0.0] * 10
    rx = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0, count=len(vals), unit="samples"),
                values=tuple(vals), fm=1000.0)
    res = estimate_channel_delay(tx, rx)
    assert res.delay_samples == 12
    assert res.attenuation_factor == pytest.approx(0.75, abs=1e-3)


# ES-37 (final 2022 ej. 3): EXCLUIDO sin prueba propia. §22 deja las frecuencias de los
# usuarios «a confirmar»; el «tercer usuario a ≥ 0,8 MHz» se calculaba a mano en la prueba
# antigua (2·f_m/L), lo que la regla 11 no admite. Ver el catálogo por caso.


# ----------------------------------------------------------------- ES-38 (P9-30)
def test_es38_regresion_muestreo_en_frecuencia_excluido():
    """EXCLUIDO: el enunciado (N = 128) no da la frecuencia de corte y la respuesta oficial es
    cualitativa (h simétrica, rizado entre muestras). Regresión: h[n] simétrica con N = 128."""
    r = design_fir_frequency_sampling(cutoff_F=0.25, N=128)
    h = list(r.b_coefficients)
    assert r.length_L == 128 and r.is_linear_phase
    assert h == pytest.approx(list(reversed(h)), abs=1e-12)


# ----------------------------------------------------------------- ES-39 (final 2023 Q1)
def test_es39_tdm_de_n_canales_cotas_simbolicas():
    """Enunciado: TDM de N canales de ancho de banda B. Oficial: T ≤ 1/(2B), D ≤ T/N."""
    B, N = sp.symbols("B N", positive=True)
    tm = tdm_timing(B, N)
    T_oficial = 1 / (2 * B)
    assert sp.simplify(tm.max_sampling_period - T_oficial) == 0
    assert sp.simplify(tm.max_slot - T_oficial / N) == 0


# ES-40 (P1, dm_serie.mp3): FUENTE INACCESIBLE sin prueba propia. El audio es privado y
# opcional (§22); una senoide sintética no es el enunciado. Ver el catálogo por caso.
