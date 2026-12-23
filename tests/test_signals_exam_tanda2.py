# SPDX-License-Identifier: MIT
"""Validacion regla 11 - Segunda tanda de examenes/controles UPC Senyals i Sistemes.

Fuentes (PDFs aportados por el usuario, \"segunda tanda\" por fechas):
2on control 23-05-2018, 2on control 29-05-2019, Control 2 22-12-2020 (parametrizado
por Eid), 2on control grup 40 25-05-2021, Segon control 21-12-2021,
Examen Parcial 20-12-2021, 2on control G10 23-05-2023, Examen Parcial 20-12-2022,
Examen Parcial 20-12-2023, Segon Parcial 18-12-2024, Segon Parcial 23-12-2025.

Regla: el test transcribe enunciado + respuesta oficial; resuelve el motor.
Catalogo trazable: docs/labs/SIGNALS_EXAMENES_TANDA2.md.
"""

import math

import pytest
from academic_core.domain.signals.periodicity import fundamental_period_samples
from academic_core.domain.signals.matched import correlate_via_dft_flip, echo_from_autocorrelation, periodic_autocorrelation
from academic_core.domain.signals.sampling import periodic_sampler_design
from academic_core.domain.signals.sampling import frequency_code_capacity
from academic_core.domain.signals.fdm_dft_reading import FdmBranch, solve_fdm_branch_gains
from academic_core.domain.signals.symbolic_systems import (
    tdm_timing,
)
from academic_core.domain.signals.symbolic_piecewise import (
    PiecewiseSignal,
)
import sympy as sp

from academic_core.domain.signals.symbolic_core import equivalent
from academic_core.domain.signals.symbolic_sequences import (
    estimate_rect_channel,
    pulse_length_for_energy,
)

from academic_core.application.signals_service import SignalsService as Svc
from academic_core.domain.signals.library import Tone, sample_tones
from academic_core.domain.signals.lti import EchoFIR, ReverberatorIIR
from academic_core.domain.signals.matched import (
    delay_estimation_plan,
    auto_correlation,
    cross_correlation,
)
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.domain.signals.periodicity import time_unit_from_fundamental
from academic_core.domain.signals.spectral_read import (
    rect_window_length_from_line,
    solve_inverse_spectrum,
    window_duration_s,
)
from academic_core.domain.signals.spectrum import compute_spectrum
from academic_core.domain.signals.transfer_function import (
    FourierSeriesAnalyzer,
    TransferFunctionZ,
)
from academic_core.domain.signals.windows import WindowKind


def _sig(values, origin=0.0, step=1.0, kind=SignalKind.DIGITAL):
    return Signal(kind=kind, axis=Axis(origin, step, len(values)), values=tuple(values))


def _coeffs(T0, fn, K):
    rep = FourierSeriesAnalyzer(T0).analyze_function(fn, max_harmonic_K=K)
    return dict(rep.c_k)


def _at(sig, x):
    vals = [float(v) for v in sig.values]
    lags = [sig.axis.origin + i * sig.axis.step for i in range(len(vals))]
    i = min(range(len(lags)), key=lambda j: abs(lags[j] - x))
    return vals[i]


# --------------------------------------------------------------- 2018-05-23

def test_es63_control_2018_tdm_coeficientes_n2_n3():
    """2on control 23-05-2018 Ej1e: puerta TDM de periodo Tm=N*D (D=1):
    ak=(1/N)sinc(k/N). Oficial: N=2: a0=0.5, a1/a0=0.6366;
    N=3: a0=1/3=0.33, a1/a0=0.8270 (recuperacion mas exigente con N=3).
    """
    for N, ratio_exp in ((2.0, 0.6366), (3.0, 0.8270)):
        rep = FourierSeriesAnalyzer(N).analyze_function(lambda t: 1.0 if 0.0 <= t < 1.0 else 0.0, max_harmonic_K=1)
        assert dict(rep.c_k)[0] == pytest.approx(1.0 / N, abs=6e-3)
        assert rep.relative_magnitude(1, 0) == pytest.approx(ratio_exp, abs=6e-3)


def test_es64_control_2018_sinusoide_enventanada_dft():
    """2on control 23-05-2018 Ej2c/d: x[n]=3cos(2pi*0.2n) (fx=2kHz, fs=10kHz),
    ventana causal L=10. Oficial: |XL(F)| maximo L*A/2=15 en F=0.2 (y simetrico),
    cero en F=0.1,0.3,0.4,0.5; DFT N=L=10: X[k]=15 en k=2 y k=8, 0 en el resto.
    """
    vals = tuple(3.0 * math.cos(2.0 * math.pi * 0.2 * n) for n in range(10))
    sp = compute_spectrum(_sig(vals), N=10)
    assert sp.magnitudes[2] == pytest.approx(15.0, abs=1e-9)
    assert sp.magnitudes[8] == pytest.approx(15.0, abs=1e-9)
    for k in (0, 1, 3, 4, 5, 6, 7, 9):
        assert sp.magnitudes[k] == pytest.approx(0.0, abs=1e-9)


# --------------------------------------------------------------- 2019-05-29

def test_es65_control_2019_lectura_kg_frecuencias_amplitudes():
    """2on control 29-05-2019 Ej1d-f (solo se conserva la solucion; datos de la
    figura DFT con N=1000: picos k=200 |X|=100 y k=240 |X|=50; fm=500 Hz).
    Oficial: f1=100 Hz, f2=120 Hz; L=50 mostres, T1=(L-1)Tm~0.1 s; A1=4, A2=2.

    Regla 11 (2026-12-19): sin ``L_hint``. La solucion oficial cita de la figura
    la anchura del lobulo principal hasta el primer nulo, 20 muestras DFT
    (``L = 1000/20``): se transcribe como el nulo leido en k=220. L, T1 y las
    amplitudes las calcula el motor a partir de esa lectura.
    """
    inv = solve_inverse_spectrum(
        N=1000, peaks=[(200, 100.0), (240, 50.0)], nulls=[220], fm=500.0
    )
    assert inv.tones[0].f_hz == pytest.approx(100.0)
    assert inv.tones[1].f_hz == pytest.approx(120.0)
    assert inv.L == 50
    assert window_duration_s(inv.L, 500.0) == pytest.approx(0.1, abs=5e-3)
    assert inv.tones[0].amplitude == pytest.approx(4.0)
    assert inv.tones[1].amplitude == pytest.approx(2.0)
    # Coherencia de la lectura de figura (evidencia, no prueba de la lectura):
    # con la respuesta oficial el modelo directo del motor reproduce los picos
    # citados y el nulo en k=220.
    directo = compute_spectrum(sample_tones([Tone(4.0, 100.0), Tone(2.0, 120.0)], 500.0, 50), N=1000)
    assert directo.magnitudes[200] == pytest.approx(100.0)
    assert directo.magnitudes[240] == pytest.approx(50.0)
    assert directo.magnitudes[220] == pytest.approx(0.0, abs=1e-9)


def test_es66_control_2019_radar_n_minimo_y_muestreo():
    """2on control 29-05-2019 Ej2b/c/e/f: x(t) de 1 s y espectro hasta 1 kHz;
    retardo maximo 1 s. Oficial: fm>=2000 (se toma 2000); x: 2000 mostres,
    y: 4000 mostres; Nmin=5999.

    Regla 11 (2026-12-19): fm, longitudes y Nmin los da el motor desde los datos
    del enunciado (``delay_estimation_plan``); la prueba ya no deduce 2000/4000.
    """
    plan = delay_estimation_plan(transmitted_duration_s=1.0, max_delay_s=1.0, bandwidth_hz=1000.0)
    assert plan.fm_hz == pytest.approx(2000.0)
    assert (plan.transmitted_samples, plan.received_samples) == (2000, 4000)
    assert plan.min_dft_N == 5999


# --------------------------------------------------------------- 2020-12-22

def test_es67_control_2020_12_retardo_instancia_parametrica():
    """Control 2 22-12-2020 Q1-Q5 (parametrizado por Eid del alumno):
    xa[n]=(1/2)pLx[n] con Exa=Eid -> Lx=4*Eid; x[n]=3pLx[n]: rxmax=rx[0]=Ex=9Lx;
    canal con salida pLx[n-Lx]: ryx maximo en n=Lx con valor 3Lx; de ahi n0=Lx
    y b=ryx[Lx]/rx[0]=1/3; con fm=1000 Hz, t0=Lx/1000.

    Regla 11 (2026-12-19, motor simbolico): Eid y Lx quedan simbolicos (antes la
    prueba elegia Lx=7 y sintetizaba la recibida). El motor da Lx desde la
    energia (``pulse_length_for_energy``) y n0, b, t0 y los maximos de las
    correlaciones (``estimate_rect_channel``).
    """
    Eid = sp.Symbol("E_id", positive=True)
    Lx = sp.Symbol("L_x", positive=True, integer=True)
    assert equivalent(pulse_length_for_energy(sp.Rational(1, 2), Eid, Lx), 4 * Eid)
    est = estimate_rect_channel(x_amp=3, x_start=0, y_amp=1, y_start=Lx, length=Lx, fm=1000)
    assert equivalent(est.rx_peak, 9 * Lx)
    assert equivalent(est.ryx_peak, 3 * Lx)
    assert equivalent(est.delay_samples, Lx)
    assert equivalent(est.attenuation, sp.Rational(1, 3))
    assert equivalent(est.delay_seconds, Lx / 1000)


def test_es68_control_2020_12_periodicidad_ventana_triangular():
    """Control 2 22-12-2020 Q6-Q10 y su gemelo con fm fija 500 Hz
    (2on control 25-05-2021 Ej1): ventana triangular wL, DFT N=2000 con
    |X[400]|=125, |X[600]|=75 y primer cero en k=680.
    Oficial: Fp=1/10 (componentes en 2Fp y 3Fp, a1=0); L1=50 -> L=99;
    a2=5, a3=3; Px=17. Con fm=500 Hz: f0=50 Hz, T0=20 ms (2021).

    La figura es la de ES-03 (mismo ejercicio; PDF oficial): k=680 es el
    2.o cero (``null_order=2``) y L = 2 L1 - 1. Hasta el 2026-12-23 esta
    prueba lo transcribia como primer cero y no comprobaba las amplitudes.
    """
    inv = solve_inverse_spectrum(
        N=2000, peaks=[(400, 125.0), (600, 75.0)], nulls=[680], null_order=2,
        fm=500.0, window_hint=WindowKind.TRIANGULAR, triangular_length_offset=-1,
    )
    assert inv.tones[0].f_hz == pytest.approx(100.0)
    assert inv.tones[1].f_hz == pytest.approx(150.0)
    assert inv.L == 99
    assert inv.tones[0].amplitude == pytest.approx(5.0)
    assert inv.tones[1].amplitude == pytest.approx(3.0)
    assert inv.average_power == pytest.approx(17.0)


# --------------------------------------------------------------- 2021-05-25

def test_es69_control_2021_05_reverberacion_sala():
    """2on control grup 40 25-05-2021 Ej2: x(t)=xo(t)+a*xo(t-tr),
    xo(t)=Pi((t-T/2)/T), T=10 ms. La autocorrelacion presenta maximo
    1.25T en 0 y secundarios en +-40 ms. Oficial: tr=40 ms, |a|=1/2;
    con fm=500 Hz: x[n]=p6[n]+(1/2)p6[n-20]; hr[n]=delta[n]+(1/2)delta[n-20];
    cancelador H(z)=1/(1+(1/2)z^-20) (h[n]=suma (-1/2)^m delta[n-20m]);
    Nmin=51; rx[n]: maximo 7.5 en n=0, secundarios 3 en n=+-20.
    """
    # Figura de la autocorrelacion: maximo 1.25 T en 0 y secundarios en +-40 ms;
    # s(t) = Pi((t-T/2)/T) con T = 10 ms, de energia T.
    T = 0.010
    lectura = echo_from_autocorrelation(1.25 * T, T, 0.040)
    assert (lectura.delay_s, lectura.a_abs) == pytest.approx((0.040, 0.5))
    eco = EchoFIR.from_delay(lectura.a_abs, delay_s=lectura.delay_s, fm_hz=500.0)
    assert eco.freq_response(0.0) == pytest.approx(1.5)
    xo = [1.0] * 6 + [0.0] * 40
    x = eco.process(xo)
    assert x[0:6] == pytest.approx([1.0] * 6)
    assert x[20:26] == pytest.approx([0.5] * 6)
    xsig = _sig(x)
    rx = auto_correlation(xsig)
    assert _at(rx, 0.0) == pytest.approx(7.5, abs=1e-9)
    assert _at(rx, 20.0) == pytest.approx(3.0, abs=1e-9)
    assert _at(rx, -20.0) == pytest.approx(3.0, abs=1e-9)
    comp = ReverberatorIIR(a=-0.5, L=20)  # 1/(1+(1/2)z^-20)
    z = comp.process(x)
    assert max(abs(z[i] - xo[i]) for i in range(30, 46)) < 1e-4
    # Nmin = 51 para la autocorrelacion por DFT de las 26 muestras no nulas
    assert correlate_via_dft_flip(x[:26], x[:26], 51).circular_equals_linear is True
    assert correlate_via_dft_flip(x[:26], x[:26], 50).circular_equals_linear is False


# --------------------------------------------------------------- 2021-12-21

def test_es70_control_2021_12_edificio_identificacion():
    """Segon control 21-12-2021 Ej1.5/1.6: fm=1 MHz, figura DFT N=2000 con picos
    k=397 |X|=150.267 y k=627 |X|=60.2532 (L=20). Oficial: fa=198.5 kHz,
    Aa=15.03; fb=313.5 kHz, Ab=6.03. Ej1.6: pico unico k=1000 -> 500 kHz.
    Amplitud oficial Ac=20 (en el bin de Nyquist |X|=A*L). Hasta el 2026-12-23
    el motor daba 40: defecto corregido en ``solve_inverse_spectrum``.

    Regla 11 (2026-12-19): se quitaron las f_max de prueba (500/600 kHz) que
    elegia la prueba. Ej1.1 (antes subpregunta no soportada; enunciado en el PDF
    oficial aportado por el usuario): f_i = i*0.1 MHz, i = 0..P, 2 habitatges por
    piso, fm = 1 MHz. Oficial: fxmax <= fm/2 = 500 kHz -> P = 5 -> 12 habitatges.
    El motor: ``frequency_code_capacity`` (convenio fm >= 2f del motor).
    """
    cap = frequency_code_capacity(fm_hz=1e6, step_hz=0.1e6, codes_per_index=2, first_index=0)
    assert cap.max_index == 5 and cap.codes == 12
    inv = solve_inverse_spectrum(
        N=2000, peaks=[(397, 150.267), (627, 60.2532)], fm=1000000.0, L_hint=20
    )
    t1, t2 = inv.tones[0], inv.tones[1]
    assert t1.f_hz == pytest.approx(198500.0)
    assert t1.amplitude == pytest.approx(15.03, abs=5e-3)
    assert t2.f_hz == pytest.approx(313500.0)
    assert t2.amplitude == pytest.approx(6.03, abs=5e-3)
    inv6 = solve_inverse_spectrum(N=2000, peaks=[(1000, 400.0)], fm=1000000.0, L_hint=20)
    assert inv6.tones[0].f_hz == pytest.approx(500000.0)
    assert inv6.tones[0].amplitude == pytest.approx(20.0)


# --------------------------------------------------------------- 2021-12-20

def test_es71_parcial_2021_12_usuarios_sincronizados_y_desincronizados():
    """Examen Parcial 20-12-2021 Ej1: A=1, f1=0.1 MHz, f2=0.3 MHz, N=20,
    fm=1 MHz. Oficial: picos DFT en k=2,6,14,18 con |X|=AN/2=10 (umbral
    adecuado gamma=AN/4=5); N>10 para distinguirlos. Apartado 7 (desincrono:
    el usuario 2 solo esta la segunda mitad): su pico baja a 5 en k=6,14
    mientras el usuario 1 mantiene 10 en k=2,18.
    """
    sync = sample_tones([Tone(1.0, 0.1e6), Tone(1.0, 0.3e6)], fm_hz=1e6, count=20)
    sp = compute_spectrum(sync, N=20)
    for k in (2, 6, 14, 18):
        assert sp.magnitudes[k] == pytest.approx(10.0, abs=1e-9)
    desync = sample_tones([Tone(1.0, 0.1e6), Tone(1.0, 0.3e6, n_start=10)], fm_hz=1e6, count=20)
    spd = compute_spectrum(desync, N=20)
    assert spd.magnitudes[2] == pytest.approx(10.0, abs=1e-9)
    assert spd.magnitudes[6] == pytest.approx(5.0, abs=1e-9)
    assert spd.magnitudes[14] == pytest.approx(5.0, abs=1e-9)
    assert spd.magnitudes[18] == pytest.approx(10.0, abs=1e-9)


def test_es72_parcial_2021_12_tren_triangular_dsf_potencia():
    """Examen Parcial 20-12-2021 Ej2: p(t)=suma Lambda((t-4nT)/T) (periodo 4T).
    Oficial: Ck=(1/4)sinc^2(k/4) (C0=1/4, C1=0.2026, C2=0.1013);
    Pp=1/6; Sp(f)=suma (1/16)sinc^4(k/4) delta(f-k/(4T))
    (C0^2=1/16, C1^2=0.0411, C2^2=0.0103); Bx=10 kHz -> T<=1/(8Bx)=12.5 us.
    """
    def pfun(t):
        t = t % 4.0
        d = min(t, 4.0 - t)
        return max(0.0, 1.0 - d)

    c = _coeffs(4.0, pfun, 2)
    assert c[0] == pytest.approx(0.25, abs=6e-3)
    assert abs(c[1]) == pytest.approx(0.2026, abs=6e-3)
    assert abs(c[2]) == pytest.approx(0.1013, abs=6e-3)
    dt = 0.002
    xs = _sig([pfun(i * dt) for i in range(2000)], step=dt, kind=SignalKind.ANALOG_MODEL)
    assert xs.average_power == pytest.approx(1.0 / 6.0, abs=2e-3)
    # Condicion oficial con el motor de muestreo: fo=1/(4T)>=2Bx en T=12.5us
    assert Svc.check_sampling(f_max=10000.0, fm=20000.0).has_aliasing is False
    assert periodic_sampler_design(10000.0, 4).max_unit_time_s == pytest.approx(12.5e-6)  # T <= 1/(8 Bx)


def test_es73_control_2021_12_muestreo_triangular_pulsos():
    """Segon control 21-12-2021 Ej2: p(t)=suma 4Lambda((t-m*4T)/T) (periodo 4T).
    Oficial: ck=sinc^2(k/4) (tabla: 1, 0.8106, 0.4053, 0.0901, 0, 0.0324,
    0.0450, 0.0165, 0); Pp=8/3; |ak|^2=sinc^4(k/4) (1, 0.657, 0.1643, 0.0081,
    0, 0.0011, 0.0020, 0.0003, 0); B=4 kHz -> T<=31.25 us; con T=25 us:
    fo=10 kHz, fp=4 kHz, fa=6 kHz.
    """
    def pfun(t):
        t = t % 4.0
        d = min(t, 4.0 - t)
        return 4.0 * max(0.0, 1.0 - d)

    c = _coeffs(4.0, pfun, 8)
    tabla = {0: 1.0, 1: 0.8106, 2: 0.4053, 3: 0.0901, 4: 0.0,
             5: 0.0324, 6: 0.0450, 7: 0.0165, 8: 0.0}
    for k, exp in tabla.items():
        assert abs(c[k]) == pytest.approx(exp, abs=6e-3)
    hp = dict(FourierSeriesAnalyzer(4.0).analyze_function(pfun, max_harmonic_K=8).harmonic_powers)
    assert hp[1] == pytest.approx(0.657, abs=6e-3)  # |a_1|^2 oficial
    assert hp[2] == pytest.approx(0.1643, abs=6e-3)
    dt = 0.002
    xs = _sig([pfun(i * dt) for i in range(2000)], step=dt, kind=SignalKind.ANALOG_MODEL)
    assert xs.average_power == pytest.approx(8.0 / 3.0, abs=2e-3)
    diseno = periodic_sampler_design(4000.0, 4, unit_time_s=25e-6)
    assert diseno.max_unit_time_s == pytest.approx(31.25e-6)
    assert (diseno.f_o_hz, diseno.passband_edge_hz, diseno.stopband_edge_hz) == pytest.approx((10000.0, 4000.0, 6000.0))


# --------------------------------------------------------------- 2023-05-23

def test_es74_control_2023g10_pulsos_correlacion_continua():
    """2on control G10 23-05-2023 Ej1: p1(t)=+1 en [-1.5,-0.5] y [0.5,1.5];
    p2(t)=-1 en [-1.5,-0.5], +1 en [0.5,1.5] (A1=A2=1).
    Oficial: r_{p1p2}(t)=-Lambda(t-2)+Lambda(t+2) (ortogonales: r(0)=0);
    r_{p2}(t)=2Lambda(t)-Lambda(t+2)-Lambda(t-2) (r(0)=E=2).
    Esto resuelve el parcial dejado abierto en la primera tanda (ES-35):
    con los pulsos de la figura, la correlacion numerica del motor coincide
    con la opcion 1 de la solucion de enero.
    """
    dt = 0.01
    ts = [-2.0 + i * dt for i in range(401)]

    def p1v(t):
        return 1.0 if (-1.5 <= t < -0.5 or 0.5 <= t < 1.5) else 0.0

    def p2v(t):
        if -1.5 <= t < -0.5:
            return -1.0
        if 0.5 <= t < 1.5:
            return 1.0
        return 0.0

    P1 = _sig([p1v(t) for t in ts], origin=-2.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    P2 = _sig([p2v(t) for t in ts], origin=-2.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    r12 = cross_correlation(P1, P2)
    for tau, exp in ((-2.0, 1.0), (-1.0, 0.0), (0.0, 0.0), (1.0, 0.0), (2.0, -1.0)):
        assert _at(r12, tau) == pytest.approx(exp, abs=0.02)
    r22 = auto_correlation(P2)
    assert _at(r22, 0.0) == pytest.approx(2.0, abs=0.02)
    assert _at(r22, 2.0) == pytest.approx(-1.0, abs=0.02)
    assert _at(r22, -2.0) == pytest.approx(-1.0, abs=0.02)


def test_es75_control_2023g10_tren_triangular_y_lectura():
    """2on control G10 23-05-2023 Ej2: x(t)=suma 2Lambda((t-3kT)/(2T)), Tx=3T.
    Oficial: ak=(4/3)sinc^2(2k/3) (a0=4/3); a2=0.0570. Ej2.6 (figura DFT,
    N=1500, fm=1200 Hz, pico k=76 |X|=49.6316): fx=60.8 Hz.
    T = 1 s como unidad de tiempo (los ak no dependen de T).

    Regla 11 (2026-12-19): la formula oficial de ak se evalua en k=1 como
    transcripcion de la respuesta. Ej2.6b/c (PDF oficial, 2026-12-19): la
    solucion cita la lectura de la figura en DC, |X[0]| = 268.65 (= Lx a0);
    oficial Lx = 201, Tw = (Lx-1)/fm = 166.7 ms y T = Tx/3 = 1/(3 fx) = 5.5 ms.
    El motor da Lx (``rect_window_length_from_line`` con a0 de su serie), Tw
    (``window_duration_s``) y T (``time_unit_from_fundamental``, periodo 3T del
    enunciado). El pico de k=76 no sirve para Lx: la ventana no abarca un numero
    entero de periodos y esa raya recoge fugas (daria 218). Tolerancia de T:
    0.05 ms (la oficial redondea 5.48 a 5.5 ms).
    """
    def xfun(t):
        t = t % 3.0
        def lam(u):
            return max(0.0, 1.0 - abs(u))
        return 2.0 * (lam(t / 2.0) + lam((t - 3.0) / 2.0) + lam((t + 3.0) / 2.0))
    c = _coeffs(3.0, xfun, 2)
    assert c[0] == pytest.approx(4.0 / 3.0, abs=6e-3)
    oficial_a1 = (4.0 / 3.0) * (math.sin(2.0 * math.pi / 3.0) / (2.0 * math.pi / 3.0)) ** 2
    assert abs(c[1]) == pytest.approx(oficial_a1, abs=6e-3)
    assert abs(c[2]) == pytest.approx(0.0570, abs=6e-3)
    inv = solve_inverse_spectrum(N=1500, peaks=[(76, 49.6316)], fm=1200.0)
    assert inv.tones[0].f_hz == pytest.approx(60.8, abs=0.05)
    Lx = rect_window_length_from_line(peak_magnitude=268.65, line_coefficient=c[0])
    assert Lx == 201
    assert window_duration_s(Lx, 1200.0) == pytest.approx(0.1667, abs=5e-5)
    assert time_unit_from_fundamental(inv.tones[0].f_hz, period_in_units=3.0) == pytest.approx(5.5e-3, abs=5e-5)


# --------------------------------------------------------------- 2022-12-20

def test_es76_parcial_2022_senoidal_dft_100_y_10():
    """Examen Parcial 20-12-2022 Ej1: x(t)=4sen(2pi*2kHz t), fm=10 kHz, L=20.
    Oficial: Fx=0.2, Nx=5; DFT N=100 (N>L): picos en k=20,80 con |X|=40 y
    X_100[k]=X(k/100); DFT N=10 (N<L): picos en k=2,8 con |X|=20 y
    X_10[k]!=X(k/10). Apartados 6-8 (fm=1 kHz, cos): Fx=2 -> x1[n]=4const,
    salida D/A y(t)=4 (aliasing por debajo de Nyquist).
    """
    x = sample_tones([Tone(4.0, 2000.0, waveform="sin")], fm_hz=10000.0, count=20)
    vals = x.values
    sp100 = compute_spectrum(x, N=100)
    assert sp100.magnitudes[20] == pytest.approx(40.0, abs=1e-9)
    assert sp100.magnitudes[80] == pytest.approx(40.0, abs=1e-9)
    # DFT_10 del enunciado: suma sobre n=0..9 (el motor exige la secuencia de
    # entrada de la DFT, sin truncar en silencio: se pasa x[0..9])
    sp10 = compute_spectrum(_sig(vals[:10]), N=10)
    assert sp10.magnitudes[2] == pytest.approx(20.0, abs=1e-9)
    assert sp10.magnitudes[8] == pytest.approx(20.0, abs=1e-9)
    alias = sample_tones([Tone(4.0, 2000.0)], fm_hz=1000.0, count=8)
    assert list(alias.values) == pytest.approx([4.0] * 8)
    assert fundamental_period_samples(vals, max_period=10) == 5  # Nx = 5


def test_es77_parcial_2022_pulso_periodico_autocorrelacion():
    """Examen Parcial 20-12-2022 Ej2: p(t)=Pi(t-0.5) (rectangulo [0,1]),
    x(t)=suma p(t-2n) de periodo 2. Oficial: Ep=1, Pp=0, Px=1/2, Ex=inf;
    Rp(t)=Lambda(t); filtro adaptado v(t)=alpha*Lambda(t-td-1) (td y alpha
    del canal, simbolicos: no se asertan); z(t) tren de triangulos con
    Ck=(alpha/2)sinc^2(k/2)e^{-j*pi*(td+1)*k} (parcial, alpha/td simbolicos).
    """
    dt = 0.01
    ts = [-1.0 + i * dt for i in range(301)]
    pv = tuple(1.0 if 0.0 <= t < 1.0 else 0.0 for t in ts)
    P = _sig(pv, origin=-1.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert P.energy() == pytest.approx(1.0, abs=1e-9)
    rp = auto_correlation(P)
    assert _at(rp, 0.0) == pytest.approx(1.0, abs=0.02)
    assert _at(rp, 0.5) == pytest.approx(0.5, abs=0.02)
    assert _at(rp, 1.0) == pytest.approx(0.0, abs=0.02)
    ts2 = [i * dt for i in range(401)]  # dos periodos completos [0,4]
    xv = tuple(1.0 if (t % 2.0) < 1.0 else 0.0 for t in ts2)
    X = _sig(xv, origin=0.0, step=dt, kind=SignalKind.ANALOG_MODEL)
    assert X.average_power == pytest.approx(0.5, abs=0.01)


# --------------------------------------------------------------- 2023-12-20

def test_es78_parcial_2023_dft_1000_y_aliasing_8k():
    """Examen Parcial 20-12-2023 Ej1: x(t)=2cos(2pi*2k t)+cos(2pi*6k t).
    Con fm=16 kHz (F1=1/8, F2=3/8), DFT N=1000: picos 1000 en k=125,875 y
    500 en k=375,625 (recuperacion exacta z(t)=x(t), fm>2Bx=12 kHz).
    Con fm=8 kHz (aliasing): x[n]=3cos(2pi n/4) y z(t)=3cos(2pi f1 t)
    con f1=2 kHz (no se recupera x(t)): picos DFT 1500 en k=250,750.
    """
    x = sample_tones([Tone(2.0, 2000.0), Tone(1.0, 6000.0)], fm_hz=16000.0, count=1000)
    sp = compute_spectrum(x, N=1000)
    assert sp.magnitudes[125] == pytest.approx(1000.0, abs=1e-6)
    assert sp.magnitudes[875] == pytest.approx(1000.0, abs=1e-6)
    assert sp.magnitudes[375] == pytest.approx(500.0, abs=1e-6)
    assert sp.magnitudes[625] == pytest.approx(500.0, abs=1e-6)
    x8 = sample_tones([Tone(2.0, 2000.0), Tone(1.0, 6000.0)], fm_hz=8000.0, count=1000)
    sp8 = compute_spectrum(x8, N=1000)
    assert sp8.magnitudes[250] == pytest.approx(1500.0, abs=1e-6)
    assert sp8.magnitudes[750] == pytest.approx(1500.0, abs=1e-6)


def test_es79_parcial_2023_correlaciones_pulsos_rect():
    """Examen Parcial 20-12-2023 Ej3 (PDF oficial e1bb5f42): p(t)=Pi((t-T/4)/(T/2)),
    x1(t)=A p(t)+A p(t-T/2), x2(t)=B p(t)-B p(t-T/2), filtro h(t)=x2(-t).
    Oficial: rp(tau)=(T/2)Lambda(tau/(T/2)); rx1x2(tau)=AB(T/2)[Lambda((tau-T/2)/(T/2))
    -Lambda((tau+T/2)/(T/2))] -> rx1x2(0)=0 (ortogonales); y(t)=rx1x2(t);
    Y(f)=Sx1x2(f)=-jAB(T^2/2)sinc^2(fT/2)sin(pi f T).

    Regla 11 (2026-12-19, motor simbolico): A, B y T simbolicos (antes A=B=1 y
    T=2 elegidos). El motor correla/convoluciona exactamente
    (``PiecewiseSignal``), descompone en triangulos y da Y(f); las
    comparaciones son igualdades exactas.
    """
    t = sp.Symbol("t", real=True)
    f = sp.Symbol("f", real=True)
    T = sp.Symbol("T", positive=True)
    A, B = sp.symbols("A B", real=True)
    p = PiecewiseSignal.rect(1, center=T / 4, width=T / 2, t=t, scale=T)
    x1 = p.scaled(A) + p.delayed(T / 2).scaled(A)
    x2 = p.scaled(B) - p.delayed(T / 2).scaled(B)
    rp = p.correlate(p).as_triangle_sum()
    assert equivalent(rp.step, T / 2) and set(rp.coeffs) == {0}
    assert equivalent(rp.coeffs[0], T / 2)
    rx = x1.correlate(x2)
    tri = rx.as_triangle_sum()
    assert equivalent(tri.step, T / 2) and set(tri.coeffs) == {1, -1}
    assert equivalent(tri.coeffs[1], A * B * T / 2)
    assert equivalent(tri.coeffs[-1], -A * B * T / 2)
    assert rx.value_at(0) == 0
    y = x1.convolve(x2.reflected())  # salida del filtro h(t) = x2(-t)
    assert y.as_triangle_sum() == tri

    def sinc(u):
        return sp.sin(sp.pi * u) / (sp.pi * u)

    assert equivalent(y.fourier_transform(f), -sp.I * A * B * T ** 2 / 2 * sinc(f * T / 2) ** 2 * sp.sin(sp.pi * f * T))


def test_es80_parcial_2023_onda_cuadrada_dk():
    """Examen Parcial 20-12-2023 Ej2 (solucion manuscrita del alumno):
    x(t) cuadrada +-1 de periodo Tx=2T0, xb(t)=Pi(t/T0)-Pi((t-T0)/T0):
    C0=0, C2n=0, Ck=j*sinc(k/2)*sin(pi k/2)*e^{-j pi k/2} (C1=2/pi real);
    sistema y(t)=x(t+T1)-x(t-T1) con T1=T0/4: mismo periodo;
    dk=2j*Ck*sin(pi k/4) (d1=2j*C1*sin(pi/4)=0.9003j).
    (Fuente manuscrita: se aserta el valor que se obtiene de las definiciones
    de la figura, con la colocacion oficial del pulso base.)
    """
    def xfun(t):
        t = t % 2.0
        return 1.0 if (t < 0.5 or t >= 1.5) else -1.0

    c = _coeffs(2.0, xfun, 3)
    assert abs(c[0]) < 6e-3 and abs(c[2]) < 6e-3
    assert c[1] == pytest.approx(complex(2.0 / math.pi, 0.0), abs=6e-3)

    def yfun(t):
        return xfun(t + 0.25) - xfun(t - 0.25)

    d = _coeffs(2.0, yfun, 3)
    assert d[1] == pytest.approx(complex(0.0, 2.0 * (2.0 / math.pi) * math.sin(math.pi / 4.0)), abs=6e-3)


# --------------------------------------------------------------- 2024-12-18

def test_es81_segundo_parcial_2024_fir_eco20():
    """Segon Parcial 18-12-2024 Ej3: H(z)=1-(1/2)z^-20.
    Oficial: 20 polos en 0; 20 ceros |z|=0.9659 en angulos -2pi i/20;
    h[n]=delta[n]-(1/2)delta[n-20]; |H(F)|^2=5/4-cos(2pi*10F) (min 1/4 en
    F=0, max 9/4 en F=0.05); con x[n]=p5[n+2]: y=p5[n+2]-(1/2)p5[n-18];
    ry[n]: maximo 6.25 en 0, minimos -2.5, longitud 49 (N>=49).
    ERRATA oficial: escribe |H(F)|^2=5/4-cos(2pi*10F) (maximo en F=0.05), pero
    para H(z)=1-(1/2)z^-20 es 5/4-cos(2pi*20F), coherente con sus propios
    ceros |z|=0.5^(1/20)=0.9659: maximo 9/4 en F=0.025+l/20, minimo 1/4 en
    F=l/20. Se aserta el valor correcto y la discrepancia con la errata.
    """
    eco = EchoFIR(a=-0.5, L=20)
    zs = eco.zeros()
    assert len(zs) == 20
    assert abs(zs[0]) == pytest.approx(0.9659, abs=1e-4)
    assert eco.mag_squared(0.0) == pytest.approx(0.25)
    assert eco.mag_squared(0.025) == pytest.approx(2.25)  # maximo en F=0.025+l/20
    assert eco.mag_squared(0.05) == pytest.approx(0.25)   # minimo en multiplos de 1/20
    assert abs(eco.mag_squared(0.05) - 2.25) > 1.0  # discrepancia con la errata oficial (9/4 en 0.05)
    polos = TransferFunctionZ(b=[1.0] + [0.0] * 19 + [-0.5], a=[1.0]).poles()
    assert len(polos) == 20 and max(abs(p) for p in polos) == 0.0  # 20 polos en z=0
    x = [1.0 if -2 <= n <= 2 else 0.0 for n in range(-5, 26)]
    y = eco.process(x)
    ys = _sig(y, origin=-5.0)
    assert _at(ys, 0.0) == pytest.approx(1.0)
    assert _at(ys, 20.0) == pytest.approx(-0.5)
    ry = auto_correlation(ys)
    assert _at(ry, 0.0) == pytest.approx(6.25, abs=1e-9)
    assert _at(ry, 20.0) == pytest.approx(-2.5, abs=1e-9)
    assert _at(ry, -20.0) == pytest.approx(-2.5, abs=1e-9)
    nz = sum(1 for v in ry.values if float(v) != 0.0)
    assert nz == 27 and _at(ry, 24.0) == pytest.approx(-0.5) and _at(ry, 25.0) == 0.0  # soporte -24..24 (49 posiciones, con ceros internos)


def test_es82_segundo_parcial_2024_fdm_lectura_figura():
    """Segon Parcial 18-12-2024 (230913) Ej1.5/6: figura DFT N=10000, fm=80 kHz.
    Picos: k=500 |Y|=300; k=2000, 4500 |Y|=100. Oficial: tonos en 4/16/36 kHz;
    L=100; A=6, B=4, C=2.

    Regla 11 (2026-12-19): sin ``L_hint`` (L=100 era la respuesta). El
    enunciado/figura situa el 5.o cero del lobulo de k=500 en k=0: se
    transcribe como ``nulls=[0], null_order=5`` y el motor deduce L.
    B y C (antes subpregunta no soportada): con el PDF oficial aportado por el
    usuario se transcribe el esquema tal como esta dibujado -- rama 1 con
    ganancia A, rama 2 por ``B cos(2 pi n/4)``, rama 3 por ``C (-1)^n``, filtro
    ``H(f)=Pi(f/16000)``, entradas x_i(t)=cos(2pi4000t)+cos(2pi9000t) -- y el
    motor (``solve_fdm_branch_gains``) atribuye cada pico a su rama y da las
    ganancias. Tolerancia 1e-9: las lecturas de la figura son exactas
    (300/100/100) y el motor no redondea.
    """
    inv = solve_inverse_spectrum(
        N=10000, peaks=[(500, 300.0), (2000, 100.0), (4500, 100.0)], fm=80000.0,
        nulls=[0], null_order=5,
    )
    assert inv.L == 100
    assert inv.tones[0].amplitude == pytest.approx(6.0)  # A
    assert inv.tones[0].f_hz == pytest.approx(4000.0)
    assert inv.tones[1].f_hz == pytest.approx(16000.0)
    assert inv.tones[2].f_hz == pytest.approx(36000.0)

    x_in = ((4000.0, 1.0), (9000.0, 1.0))
    reading = solve_fdm_branch_gains(
        N=10000, L=inv.L, fm_hz=80000.0,
        peaks=[(500, 300.0), (2000, 100.0), (4500, 100.0)],
        branches=[
            FdmBranch(x_in),                                          # A x1[n]
            FdmBranch(x_in, lambda n: math.cos(2 * math.pi * n / 4)),  # B cos(2pi n/4) x2[n]
            FdmBranch(x_in, lambda n: (-1) ** n),                      # C (-1)^n x3[n]
        ],
        prefilter_rect_width_hz=16000.0,
    )
    A, B, C = reading.gains
    assert A == pytest.approx(6.0, abs=1e-9)
    assert B == pytest.approx(4.0, abs=1e-9)
    assert C == pytest.approx(2.0, abs=1e-9)
    assert reading.passed_tones_hz == ((4000.0,),) * 3  # oficial: el filtro elimina 9 kHz


def test_es83_segundo_parcial_2024_cuadrada_pm2():
    """Segon Parcial 18-12-2024 Ej2: x(t) cuadrada +-2 de periodo Tp=1 ms
    (base xb(t)=2Pi((t+Tp/4)/(Tp/2))-2Pi((t-Tp/4)/(Tp/2))).
    Oficial: Ck=j*pi*k*sinc^2(k/2) (Ck=0 si k par, C0=0);
    |Ck|^2=pi^2 k^2 sinc^4(k/2); Px=4; rx(t) triangular periodica de
    maximo 4 y minimo -4.
    """
    def xfun(t):
        t = t % 2.0
        return 2.0 if (t < 0.5 or t >= 1.5) else -2.0

    c = _coeffs(2.0, xfun, 3)
    assert abs(c[0]) < 6e-3 and abs(c[2]) < 6e-3
    # C1 oficial (colocacion de la base en +-Tp/4): -j*pi*sinc^2(1/2) en modulo pi*(2/pi)^2=4/pi
    assert abs(c[1]) == pytest.approx(4.0 / math.pi, abs=6e-3)
    dt = 0.002
    xs = _sig([xfun(i * dt) for i in range(1000)], step=dt, kind=SignalKind.ANALOG_MODEL)
    assert xs.average_power == pytest.approx(4.0, abs=2e-3)
    rx = periodic_autocorrelation(xs.values)  # rx triangular, maximo 4 y minimo -4
    assert max(rx) == pytest.approx(4.0, abs=1e-9) and min(rx) == pytest.approx(-4.0, abs=1e-9)
    assert rx[250] == pytest.approx(0.0, abs=1e-9)  # cuarto de periodo: recta entre ambos


# --------------------------------------------------------------- 2025-12-23

def test_es84_segundo_parcial_2025_fir_eco10():
    """Segon Parcial 23-12-2025 Ej3: H(z)=1-(1/2)z^-10.
    Oficial: h[n]=delta[n]-(1/2)delta[n-10]; 10 polos en 0; ceros
    |z|=0.9330 angulos -2pi k/10; |H(F)|^2=5/4-cos(2pi*10F) (min 1/4 en
    F=0,0.1,..; max 9/4 en F=0.05+0.1l); con x[n]=p5[n+2]:
    y=p5[n+2]-(1/2)p5[n-8]; ry de -14 a 14 (29 mostres, N>=29).
    """
    eco = EchoFIR(a=-0.5, L=10)
    zs = eco.zeros()
    assert len(zs) == 10
    assert abs(zs[0]) == pytest.approx(0.9330, abs=1e-4)
    assert eco.mag_squared(0.0) == pytest.approx(0.25)
    assert eco.mag_squared(0.05) == pytest.approx(2.25)
    assert eco.mag_squared(0.1) == pytest.approx(0.25)
    polos = TransferFunctionZ(b=[1.0] + [0.0] * 9 + [-0.5], a=[1.0]).poles()
    assert len(polos) == 10 and max(abs(p) for p in polos) == 0.0  # 10 polos en z=0
    x = [1.0 if -2 <= n <= 2 else 0.0 for n in range(-5, 16)]
    y = eco.process(x)
    ys = _sig(y, origin=-5.0)
    assert _at(ys, 8.0) == pytest.approx(-0.5)  # copia retardada: -1/2 p5[n-8] en n=6..10
    ry = auto_correlation(ys)
    assert _at(ry, 0.0) == pytest.approx(6.25, abs=1e-9)
    nz = sum(1 for v in ry.values if float(v) != 0.0)
    assert nz == 27 and _at(ry, 14.0) == pytest.approx(-0.5) and _at(ry, 15.0) == 0.0  # soporte -14..14 (29 posiciones)


def test_es85_segundo_parcial_2025_fdm_lectura_y_cuadrada4():
    """Segon Parcial 23-12-2025 Ej1.6 y Ej2 (opcional 1):
    Ej1: figura DFT N=2000, fm=50 kHz (B limitada a 5 kHz); entradas
    cos(2pi*3000t)+cos(2pi*6000t) (el filtro elimina 6 kHz). Picos
    k=120 |Y|=254.007, k=620 |Y|=255.024, k=1120 |Y|=379.005.
    Oficial: F1=0.25, L=250, A=2, B=4, C=3. El motor lee 3000 Hz (A~=2.03)
    y 15500 Hz (=f1+3000 con f1=12.5 kHz -> F1=0.25); el tercer pico el motor
    lo pliega a 22000 Hz (imagen de 28000 Hz sobre Nyquist): se registra.
    Ej2: cuadrada de altura 4 y periodo Tp (base 4Pi((t+Tp/4)/(Tp/2))):
    a0=2, ak=2sinc(k/2)j^k (k impar, ak=0 k par !=0), Px=8.
    """
    inv = solve_inverse_spectrum(
        N=2000, peaks=[(120, 254.007), (620, 255.024), (1120, 379.005)],
        fm=50000.0, L_hint=250,
    )
    assert inv.tones[0].f_hz == pytest.approx(3000.0)
    assert inv.tones[1].f_hz == pytest.approx(15500.0)
    assert inv.tones[2].f_hz == pytest.approx(22000.0)  # plegado de 28000 Hz: ver catalogo

    def xfun(t):
        t = t % 2.0
        return 4.0 if t >= 1.0 else 0.0

    c = _coeffs(2.0, xfun, 3)
    assert c[0] == pytest.approx(2.0, abs=6e-3)
    assert abs(c[2]) < 6e-3
    assert c[1] == pytest.approx(complex(0.0, 4.0 / math.pi), abs=6e-3)
    dt = 0.002
    xs = _sig([xfun(i * dt) for i in range(1000)], step=dt, kind=SignalKind.ANALOG_MODEL)
    assert xs.average_power == pytest.approx(8.0, abs=2e-3)


def test_es86_control_2018_tdm_recuperacion_muestreo():
    """2on control 23-05-2018 Ej1c/f: N senales de banda B en TDM.
    Oficial: Tm<=1/(2B), D=Tm/N<=1/(2BN); para almacenar el multiplex,
    fm=N/Tm=N*fm1 (una muestra de cada senal cada Tm).

    Regla 11 (2026-12-19, motor simbolico): B, N y Tm simbolicos (antes B=4 kHz
    y N=4 elegidos). El motor (``tdm_timing``) da las cotas y la tasa.
    """
    B = sp.Symbol("B", positive=True)
    N = sp.Symbol("N", positive=True, integer=True)
    Tm = sp.Symbol("T_m", positive=True)
    lim = tdm_timing(B, N)
    assert equivalent(lim.max_sampling_period, 1 / (2 * B))
    assert equivalent(lim.max_slot, 1 / (2 * B * N))
    gen = tdm_timing(B, N, sampling_period=Tm)
    assert equivalent(gen.slot, Tm / N)
    assert equivalent(gen.multiplex_rate, N / Tm)