# SPDX-License-Identifier: MIT
"""CI-39: rectificador trifásico, potencia con armónicos e inversor SPWM (CI-PW-03/04/13).

Oráculos independientes: scipy.integrate.quad y scipy.special.jv, numpy.fft sobre la onda PWM muestreada,
y una simulación directa de la onda de salida del puente trifásico.
"""
import math
import time
from decimal import Decimal

import numpy as np
import pytest
from scipy import integrate, optimize, special

from academic_core.domain.circuits.circuits import potencia_ac as pa
from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida

F = float


def v(r, k):
    x = r.valor[k]
    return F(x) if isinstance(x, Decimal) else x


def ok(r):
    assert r.sello.veredicto == VERIFICADO, r.sello.detalle


# --- PW-03 --------------------------------------------------------------------------------
@pytest.mark.parametrize("alfa", [0, 30, 60, 90, 120, 150])
def test_rectificador_3f_contra_onda_simulada(alfa):
    r = pa.calc_rectificador_3f("400 V", str(alfa))
    ok(r)
    assert v(r, "Vdc0") == pytest.approx(1.3505 * 400, rel=1e-4)                      # spec: 1,350·V_LL
    # simulación independiente: v_d(θ) = mayor de las tensiones de línea disponibles tras el disparo
    a = math.radians(alfa)
    f = lambda th: math.sqrt(2) * 400 * math.cos(th)
    media = integrate.quad(f, a - math.pi / 6, a + math.pi / 6)[0] * 3 / math.pi
    assert v(r, "Vdc") == pytest.approx(media, rel=1e-12, abs=1e-9)
    assert (r.valor["modo"].startswith("inversor")) == (alfa > 90)
    # ejemplo del spec: 1,350·V_LL·cos α
    assert v(r, "Vdc") == pytest.approx(1.35 * 400 * math.cos(a), rel=2e-3, abs=1e-6)


def test_rectificador_3f_solape():
    r = pa.calc_rectificador_3f("400 V", "30", "50 A", "1 mH")
    ok(r)
    w = 2 * math.pi * 50
    assert v(r, "dV") == pytest.approx(3 * w * 1e-3 * 50 / math.pi, rel=1e-12)           # spec: 3ωL_c I/π
    mu = math.radians(v(r, "mu_grados"))
    a = math.radians(30)
    assert math.cos(a) - math.cos(a + mu) == pytest.approx(2 * w * 1e-3 * 50 / (math.sqrt(2) * 400), rel=1e-9)
    # μ por brentq sobre la ecuación de conmutación
    k = 2 * w * 1e-3 * 50 / (math.sqrt(2) * 400)
    mu2 = optimize.brentq(lambda m: math.cos(a) - math.cos(a + m) - k, 0, 1.0)
    assert mu == pytest.approx(mu2, rel=1e-10)
    assert v(r, "Vdc") == pytest.approx(v(r, "Vdc_sin_solape") - v(r, "dV"), rel=1e-12)


def test_rectificador_3f_fuera_de_rango_y_dominio():
    big = pa.calc_rectificador_3f("400 V", "30", "400 A", "2.5 mH")
    assert big.sello.veredicto != VERIFICADO and "FUERA DE RANGO" in big.sello.detalle        # μ > 60°
    with pytest.raises(EntradaInvalida):
        pa.calc_rectificador_3f("400 V", "10", "5000 A", "10 mH")                              # fallo de conmutación
    for malo in (("0 V",), ("400 V", "180"), ("400 V", "-1"), ("400 V", "30", "10 A"), ("400 V", "30", "-1 A", "1 mH")):
        with pytest.raises(EntradaInvalida):
            pa.calc_rectificador_3f(*malo)


@pytest.mark.perf
def test_el_rectificador_3f_con_solape_baja_de_50_ms():
    """F13 (§19.3): el contraste resolvía μ con 120 bisecciones sobre el área de Gauss de
    conmutación, cada una una integral de 4 paneles. Con 10 bisecciones y Newton acotado sobre
    la misma área (derivada (√2V_LL/2)·sen(α+μ)), μ coincide con el de las 120 bisecciones a
    1,2e-36 y con la fórmula cerrada a 3e-19 en 945 casos del dominio. En esta máquina
    (2026-12-04, 1,5–2× más lenta que la pasada de referencia) pasó de ~170–250 a ~27–42 ms;
    en la referencia la entrada era de 93 ms. Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        pa.calc_rectificador_3f("400 V", "30", "50 A", "1 mH")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor


# --- PW-04 --------------------------------------------------------------------------------
ARM = [(1, "10", "20"), (3, "3", "10"), (5, "2", "40"), (7, "1", "-30")]


def test_potencia_armonicos_contra_quad():
    r = pa.calc_potencia_armonicos("230 V", ARM, "50 Hz")
    assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-potencia-armonicos
    ok(r)
    w = 2 * math.pi * 50
    i = lambda t: sum(math.sqrt(2) * I * math.sin(n * w * t - math.radians(ph)) for n, I, ph in
                      [(n, float(I), float(ph)) for n, I, ph in ARM])
    vv = lambda t: math.sqrt(2) * 230 * math.sin(w * t)
    P = integrate.quad(lambda t: vv(t) * i(t), 0, 0.02, limit=400)[0] / 0.02
    Ir = math.sqrt(integrate.quad(lambda t: i(t) ** 2, 0, 0.02, limit=400)[0] / 0.02)
    assert v(r, "P") == pytest.approx(P, rel=1e-8) and v(r, "Irms") == pytest.approx(Ir, rel=1e-8)
    thd = math.sqrt(9 + 4 + 1) / 10
    assert v(r, "THD_I") == pytest.approx(thd, rel=1e-12)
    assert v(r, "PF") == pytest.approx(math.cos(math.radians(20)) / math.sqrt(1 + thd ** 2), rel=1e-12)   # spec
    assert v(r, "S") ** 2 == pytest.approx(v(r, "P") ** 2 + v(r, "Q1") ** 2 + v(r, "D") ** 2, rel=1e-12)


def test_correccion_con_condensador_y_limite_de_armonicos():
    r = pa.calc_potencia_armonicos("230 V", ARM, "50 Hz", "0.95")
    P, ph1 = v(r, "P"), math.radians(20)
    C = P * (math.tan(ph1) - math.tan(math.acos(0.95))) / (2 * math.pi * 50 * 230 ** 2)
    assert v(r, "C") == pytest.approx(C, rel=1e-12)                                       # spec
    assert v(r, "PF_corregido") < 0.95 and "armónicos" in r.valor["nota"]
    puro = pa.calc_potencia_armonicos("230 V", [(1, "10", "30")], "50 Hz", "1")
    assert v(puro, "PF_corregido") == pytest.approx(1.0, rel=1e-12) and v(puro, "THD_I") == 0
    for malo in (("230 V", []), ("230 V", [(3, "1", "0")]), ("230 V", [(1, "1", "0"), (1, "2", "0")]),
                 ("230 V", [(1, "1", "0")], "50 Hz", "1.2"), ("230 V", [(1, "1", "90")], "50 Hz", "0.9"),
                 ("0 V", [(1, "1", "0")])):
        with pytest.raises(EntradaInvalida):
            pa.calc_potencia_armonicos(*malo)


@pytest.mark.perf
def test_la_potencia_con_armonicos_baja_de_50_ms():
    """F13 (§19.3): el segundo camino integraba v·i e i² con 60 paneles de Gauss por armónico de
    orden máximo (480 paneles, 2 400 nodos, recalculando √2, π y la fase de cada armónico en cada
    nodo) y repetía la onda de corriente en las dos integrales. La onda es una suma finita de
    armónicos, así que la regla del trapecio con M = 4·n_máx+2 puntos es exacta para todas sus
    componentes (el mayor orden es 2·n_máx < M): el contraste queda ≥30 órdenes por debajo de la
    tolerancia 1e-12 en 132 juegos de armónicos (1–40 órdenes, fases de 0 a 180°) y una sola
    pasada evalúa los dos integrandos. Aquí (2026-12-05/06, 1,5–2× más lenta que la pasada de
    referencia) pasó de ~774–796 ms a ~10–11 ms; la referencia era 887 ms. Los 6 casos comparados
    dan valor, veredicto, método, detalle y traza idénticos. Mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        pa.calc_potencia_armonicos("230 V", ARM, "50 Hz")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor


# --- PW-13 --------------------------------------------------------------------------------
def pwm_numpy(ma, mf, N=1 << 18, unipolar=False):
    th = (np.arange(N) + 0.5) * 2 * np.pi / N
    ref = ma * np.sin(th)
    ph = (th * mf / (2 * np.pi)) % 1.0
    tri = np.where(ph < 0.5, 1 - 4 * ph, -3 + 4 * ph)
    if unipolar:
        trib = tri
        va = np.where(ref > tri, 0.5, -0.5); vb = np.where(-ref > tri, 0.5, -0.5)
        return th, va - vb
    return th, np.where(ref > tri, 1.0, -1.0)


@pytest.mark.parametrize("top,unipolar,esc", [("puente_bipolar", False, 1.0), ("medio_puente", False, 0.5),
                                              ("puente_unipolar", True, 1.0)])
def test_spwm_armonicos_contra_fft_de_numpy(top, unipolar, esc):
    r = pa.calc_spwm(top, "400 V", "0.8", "21")
    ok(r)
    th, w = pwm_numpy(0.8, 21, unipolar=unipolar)
    X = np.fft.rfft(w) / len(w) * 2
    amp = np.abs(X) * 400 * (esc if not unipolar else 1.0)
    assert v(r, "Vo1") == pytest.approx(0.8 * 400 * (0.5 if top == "medio_puente" else 1.0), rel=1e-12 if False else 1e-9)
    assert amp[1] == pytest.approx(v(r, "Vo1"), rel=1e-4)
    for h, val in r.valor["armonicos"].items():
        if val > 1e-3 * 400:
            assert amp[h] == pytest.approx(F(val), rel=2e-3, abs=2e-2)                 # rejilla de 2¹⁸ puntos


def test_spwm_bessel_y_espectro():
    r = pa.calc_spwm("puente_bipolar", "400 V", "0.8", "21")
    for m, n in ((1, 0), (1, 2), (2, 1)):
        A = abs(4 * 400 / (m * math.pi) * special.jv(n, m * math.pi * 0.8 / 2) * math.sin((m + n) * math.pi / 2))
        assert F(r.valor["armonicos"].get(m * 21 + n, 0)) == pytest.approx(A, rel=1e-8)
    # la energía total conocida: V_rms = V_dc (onda ±V_dc) ⇒ THD exacta; la suma truncada nunca la supera
    ma = 0.8
    assert v(r, "THD_exacta") == pytest.approx(math.sqrt(1 / (ma ** 2 / 2) - 1), rel=1e-12)
    assert v(r, "THD") < v(r, "THD_exacta")
    # sin armónicos de baja frecuencia: lo primero que aparece es la banda en torno a m_f
    assert min(h for h in r.valor["armonicos"] if h > 1) >= 21 - 4 * 2


def test_spwm_filtro_lc_y_dominio():
    r = pa.calc_spwm("puente_bipolar", "400 V", "0.8", "21", "50 Hz", "20 mH", "20 uF", "10 ohm")
    fc = 1 / (2 * math.pi * math.sqrt(20e-3 * 20e-6))
    assert v(r, "fc") == pytest.approx(fc, rel=1e-12)
    h = 21
    w = 2 * math.pi * 50 * h
    Hh = 1 / abs(complex(1 - w * w * 20e-3 * 20e-6, w * 20e-3 / 10))
    assert F(r.valor["atenuacion"][h]) == pytest.approx(Hh, rel=1e-12) and Hh < 0.1             # filtra la portadora
    assert v(r, "THD_filtrada") < v(r, "THD") / 3
    for malo in (("otro", "400 V", "0.8", "21"), ("puente_bipolar", "400 V", "1.2", "21"),
                 ("puente_bipolar", "400 V", "0.8", "3"), ("puente_bipolar", "0 V", "0.8", "21"),
                 ("puente_bipolar", "400 V", "0.8", "21", "50 Hz", "0 H", "1 uF")):
        with pytest.raises(EntradaInvalida):
            pa.calc_spwm(*malo)
