# SPDX-License-Identifier: MIT
"""Tests de cierre de huecos SS-2..SS-7 y SS-14 (PENDIENTES_MOTOR_REDISENO_UI).

Oraculos: valores analiticos conocidos escritos en el test (suma
geometricas, extremos de |H| conocidos, ecuaciones del enunciado).
"""

import math

import pytest

from academic_core.application.signals_service import SignalsService
from academic_core.domain.circuits.signals.lti import (
    ReverberatorIIR,
    analyze_system_properties_from_tf,
)
from academic_core.domain.circuits.signals.spectral_read import solve_inverse_spectrum
from academic_core.domain.circuits.signals.transfer_function import TransferFunctionZ
from academic_core.domain.circuits.signals.windows import WindowKind


def test_ss2_difference_equation_parser():
    # Caso SS-3 del documento: y[n] = x[n] + 0.8*y[n-50]
    tf = TransferFunctionZ.from_difference_equation("y[n] = x[n] + 0.8*y[n-50]")
    assert tf.b == (complex(1.0, 0.0),)
    assert tf.order_N == 50
    assert tf.a[50].real == pytest.approx(-0.8)
    # Otra forma con varios terminos y signos.
    tf2 = TransferFunctionZ.from_difference_equation("y[n] = 2*x[n] - 0.5*x[n-1] + 0.25*y[n-1]")
    assert [c.real for c in tf2.b] == pytest.approx([2.0, -0.5])
    assert tf2.a[1].real == pytest.approx(-0.25)
    # La salida filtrando coincide con la ecuacion escrita.
    x = [1.0, 2.0, 3.0, 4.0]
    y = tf2.filter(x)
    # y0=2*1=2; y1=2*2-0.5*1+0.25*2=4.0
    assert y[0] == pytest.approx(2.0)
    assert y[1] == pytest.approx(4.0)
    with pytest.raises(Exception):
        TransferFunctionZ.from_difference_equation("y[n] = x[n] + 0.5*z[n-1]")
    with pytest.raises(Exception):
        TransferFunctionZ.from_difference_equation("x[n] = y[n]")
    with pytest.raises(Exception):
        TransferFunctionZ.from_difference_equation("y[n] = x[n+1]")


def test_ss3_reasoned_properties_for_long_delay_feedback():
    # El verificador por muestreo con test_len=40 no ejercita el retardo 50;
    # el analisis razonado desde la TF si concluye correctamente.
    tf = TransferFunctionZ.from_difference_equation("y[n] = x[n] + 0.8*y[n-50]")
    rep = analyze_system_properties_from_tf(tf)
    assert rep.is_linear and rep.is_time_invariant
    assert rep.is_causal and rep.is_stable
    # Inestable si un polo sale del circulo unidad.
    bad = TransferFunctionZ(b=[1.0], a=[1.0, -1.5])
    rep_bad = analyze_system_properties_from_tf(bad)
    assert not rep_bad.is_stable
    # No propio (adelanto): b mas largo que a.
    adv = TransferFunctionZ(b=[1.0, 0.0, 1.0], a=[1.0])
    assert not analyze_system_properties_from_tf(adv).is_causal


def test_ss4_pole_zero_multiplicity_and_reverberator_zeros():
    # (1 - 0.5 z^-1)^3 en el denominador: polo triple en 0.5.
    tf = TransferFunctionZ(b=[1.0], a=[1.0, -1.5, 0.75, -0.125])
    rep = tf.pole_zero_multiplicity()
    assert len(rep.poles) == 1
    assert rep.poles[0].multiplicity == 3
    assert rep.poles[0].value.real == pytest.approx(0.5, abs=1e-6)
    assert rep.poles[0].magnitude == pytest.approx(0.5, abs=1e-6)
    # Reverberador: L ceros en el origen con multiplicidad L.
    rev = ReverberatorIIR(a=0.8, L=50)
    zs = rev.zeros()
    assert len(zs) == 50 and all(z == 0 for z in zs)
    rep2 = TransferFunctionZ(b=[1.0], a=[1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -0.8]).pole_zero_multiplicity()
    zero_entries = [e for e in rep2.zeros if e.value == 0]
    assert zero_entries and zero_entries[0].multiplicity == 10


def test_ss5_sum_abs_impulse_certified_exact_cases():
    # Polo simple 0.5: suma = 1/(1-0.5) = 2.
    tf = TransferFunctionZ(b=[1.0], a=[1.0, -0.5])
    rep = tf.sum_abs_impulse_response_certified(tol=1e-10)
    assert rep.is_stable
    assert rep.sum_value == pytest.approx(2.0, abs=1e-8)
    assert rep.lower_bound <= 2.0 <= rep.upper_bound
    # Reverberador del examen (a=0.8, L=50): suma = 1/(1-0.8) = 5.
    tf2 = TransferFunctionZ.from_difference_equation("y[n] = x[n] + 0.8*y[n-50]")
    rep2 = tf2.sum_abs_impulse_response_certified(tol=1e-10)
    assert rep2.sum_value == pytest.approx(5.0, abs=1e-8)
    # Inestable: suma divergente declarada.
    bad = TransferFunctionZ(b=[1.0], a=[1.0, -1.2]).sum_abs_impulse_response_certified()
    assert not bad.is_stable and bad.sum_value == float("inf")


def test_ss6_inverse_system_causal_stability():
    # Fase minima: cero en 0.5, polo en 0.3 -> inverso causal estable.
    tf_min = TransferFunctionZ(b=[1.0, -0.5], a=[1.0, -0.3])
    inv = tf_min.inverse_system_report()
    assert inv.is_proper_causal and inv.is_causal_stable
    assert inv.zeros_inside == 1 and inv.zeros_outside == 0
    # Fase maxima: cero en 2.0 -> inverso causal inestable.
    tf_max = TransferFunctionZ(b=[1.0, -2.0], a=[1.0, -0.3])
    inv2 = tf_max.inverse_system_report()
    assert inv2.is_proper_causal and not inv2.is_causal_stable
    assert inv2.zeros_outside == 1
    # Cero en el circulo unidad: inverso marginal.
    tf_unit = TransferFunctionZ(b=[1.0, -1.0], a=[1.0, -0.3])
    inv3 = tf_unit.inverse_system_report()
    assert inv3.zeros_on_unit_circle == 1 and not inv3.is_causal_stable
    # El inverso intercambia b y a.
    assert inv.inverse_b[1].real == pytest.approx(-0.3)
    assert inv.inverse_a[1].real == pytest.approx(-0.5)


def test_ss7_frequency_response_extrema_exact():
    # H(z) = 1/(1 - 0.5 z^-1): max en F=0 (2), min en F=0.5 (2/3).
    tf = TransferFunctionZ(b=[1.0], a=[1.0, -0.5])
    ext = tf.frequency_response_extrema()
    assert ext.max_magnitude == pytest.approx(2.0, abs=1e-6)
    assert ext.max_F == pytest.approx(0.0, abs=1e-9)
    assert ext.min_magnitude == pytest.approx(2.0 / 3.0, abs=1e-6)
    assert ext.min_F == pytest.approx(0.5, abs=1e-9)
    # Con ceros: H = (1 + z^-1)/(1 - 0.5 z^-1): |H| en F=0.5 es 0 (cero en -1).
    tf2 = TransferFunctionZ(b=[1.0, 1.0], a=[1.0, -0.5])
    ext2 = tf2.frequency_response_extrema()
    assert ext2.min_magnitude == pytest.approx(0.0, abs=1e-9)
    assert ext2.min_F == pytest.approx(0.5, abs=1e-9)
    assert ext2.max_magnitude == pytest.approx(4.0, abs=1e-6)
    # Extremos exactos <= barrido denso independiente en el test.
    dense = [abs(tf2.evaluate_z(complex(math.cos(2 * math.pi * F), math.sin(2 * math.pi * F)))) for F in [i / 2000 for i in range(1001)]]
    assert ext2.max_magnitude >= max(dense) - 1e-9
    assert ext2.min_magnitude <= min(dense) + 1e-9
    # Coeficientes complejos: fuera del alcance exacto declarado.
    tfc = TransferFunctionZ(b=[1.0 + 0.5j], a=[1.0, -0.5])
    with pytest.raises(Exception):
        tfc.frequency_response_extrema()


def test_ss14_inverse_spectrum_L_interval_contains_official_value():
    # N=560, dk=10 (rectangular): L estimado 56; el intervalo por
    # cuantizacion del bin contiene el 55 de la solucion oficial.
    r = solve_inverse_spectrum(N=560, peaks=[(10, 100.0)], nulls=[20], window_hint=WindowKind.RECTANGULAR)
    assert r.L == 56
    assert r.delta_k == 10
    assert r.L_interval[0] <= 55 <= r.L_interval[1]
    assert r.L_interval == (54, 58)


def test_ss_service_methods_roundtrip():
    tf = SignalsService.transfer_function_from_equation("y[n] = x[n] - 0.5*y[n-1]")
    assert SignalsService.system_properties_from_tf(tf).is_stable
    # Polo en -0.5 (a1=+0.5): el maximo de |H| esta en F=0.5.
    assert SignalsService.tf_frequency_extrema(tf).max_F == pytest.approx(0.5, abs=1e-9)
    assert SignalsService.tf_inverse_system(tf).is_causal_stable