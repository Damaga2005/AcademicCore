"""CI-AC-31 (excitaciones generales) y CI-AC-35 (Fourier a través de filtros).

Oráculos independientes de ``respuesta_general.py``:

* formas cerradas escritas a mano;
* ``scipy.signal.lsim`` (integración del espacio de estados) y ``scipy.signal.freqs``;
* FFT de ``numpy`` sobre un periodo muestreado para los coeficientes de Fourier;
* propiedades: linealidad, invariancia temporal y causalidad.

El dominio no usa ``float``; estos tests sí, a propósito, para no compartir camino.
"""

from __future__ import annotations

import math
import time
from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits import respuesta_general as R
from academic_core.domain.circuits.circuits.contrato import VERIFICADO, EntradaInvalida, con_precision

W3_EXAMEN = "355305758439217"          # round((2π·3 MHz)²), sintonía del ejercicio F1617-P5

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")
D = Decimal


def _y(res):
    return [float(v) for _, v in res.valor["y"]]


def _x_float(base, t):
    s = 0.0
    for tipo, c, t0, a in base:
        tau = t - float(t0)
        if tau < 0:
            continue
        c = float(c)
        s += c if tipo == "escalon" else c * tau if tipo == "rampa" else c * math.exp(-float(a) * tau)
    return s


# ---------------------------------------------------------------------------
# CI-AC-31
# ---------------------------------------------------------------------------

class TestExcitacionGeneral:
    def test_escalon_rc_forma_cerrada(self):
        r = R.calc_excitacion_general(("1",), ("1", "1"), [("escalon", "2", "0")],
                                      ["0", "0.5", "1", "3"])
        for (t, y), tf in zip(r.valor["y"], (0, 0.5, 1, 3)):
            assert abs(float(y) - 2 * (1 - math.exp(-tf))) < 1e-12
        assert r.sello.veredicto == VERIFICADO

    def test_pulso_es_la_diferencia_de_dos_escalones_desplazados(self):
        r = R.calc_excitacion_general(("1",), ("1", "1"), [("pulso", "1", "1", "2")],
                                      ["0.5", "1.5", "2", "3"])
        esperado = [0.0, 1 - math.exp(-0.5), 1 - math.exp(-1) , 0.0]
        esperado[2] = 1 - math.exp(-1)
        esperado[3] = (1 - math.exp(-2)) - (1 - math.exp(-1))
        for got, exp in zip(_y(r), esperado):
            assert abs(got - exp) < 1e-12

    def test_rampa_rc(self):
        r = R.calc_excitacion_general(("1",), ("1", "1"), [("rampa", "1", "0")], ["0.5", "2", "4"])
        for (t, y), tf in zip(r.valor["y"], (0.5, 2, 4)):
            assert abs(float(y) - (tf - 1 + math.exp(-tf))) < 1e-12

    def test_exponencial_desplazada(self):
        r = R.calc_excitacion_general(("1",), ("1", "1"), [("exp", "3", "2", "0.5")], ["1", "3"])
        for (t, y), tf in zip(r.valor["y"], (1, 3)):
            tau = tf - 0.5
            assert abs(float(y) - 3 * (math.exp(-tau) - math.exp(-2 * tau))) < 1e-12

    def test_resonancia_exponencial_con_el_polo(self):
        # x = e^{-t} y polo en −1: y = t e^{-t}
        r = R.calc_excitacion_general(("1",), ("1", "1"), [("exp", "1", "1", "0")], ["0.5", "2"])
        for (t, y), tf in zip(r.valor["y"], (0.5, 2)):
            assert abs(float(y) - tf * math.exp(-tf)) < 1e-12
        assert r.sello.veredicto == VERIFICADO

    def test_biproper(self):
        r = R.calc_excitacion_general(("1", "1"), ("1", "2"), [("escalon", "1", "0")], ["0.5", "3"])
        for (t, y), tf in zip(r.valor["y"], (0.5, 3)):
            assert abs(float(y) - (0.5 + 0.5 * math.exp(-2 * tf))) < 1e-12

    def test_subamortiguado_contra_scipy_lsim(self):
        exc = [("escalon", "1", "0"), ("pulso", "2", "1", "2.5"), ("rampa", "0.5", "3"),
               ("exp", "-1", "1", "0.7")]
        ts = ["0.25", "0.9", "1.7", "2.6", "3.5", "5", "8"]
        r = R.calc_excitacion_general(("1",), ("1", "2", "5"), exc, ts)
        base = R._descompone(exc)
        tt = np.linspace(0, 8, 160001)
        u = np.array([_x_float(base, t) for t in tt])
        _, yo, _ = signal.lsim(([1.0], [1.0, 2.0, 5.0]), u, tt)
        for (t, y), tf in zip(r.valor["y"], ts):
            idx = int(round(float(tf) / 8 * 160000))
            assert abs(float(y) - yo[idx]) < 2e-4, (tf, float(y), yo[idx])
        assert r.sello.veredicto == VERIFICADO

    def test_linealidad(self):
        a = [("escalon", "1", "0")]
        b = [("rampa", "2", "1")]
        ts = ["0.5", "2", "4"]
        ra = _y(R.calc_excitacion_general(("1",), ("1", "3", "2"), a, ts))
        rb = _y(R.calc_excitacion_general(("1",), ("1", "3", "2"), b, ts))
        rab = _y(R.calc_excitacion_general(("1",), ("1", "3", "2"), a + b, ts))
        for x, y, z in zip(ra, rb, rab):
            assert abs(x + y - z) < 1e-12

    def test_invariancia_temporal(self):
        a = [("pulso", "1", "0", "1"), ("rampa", "1", "2")]
        b = [("pulso", "1", "3", "4"), ("rampa", "1", "5")]            # retrasada 3 s
        r1 = _y(R.calc_excitacion_general(("1",), ("1", "3", "2"), a, ["1", "2.5", "4"]))
        r2 = _y(R.calc_excitacion_general(("1",), ("1", "3", "2"), b, ["4", "5.5", "7"]))
        for x, y in zip(r1, r2):
            assert abs(x - y) < 1e-12

    def test_causalidad(self):
        r = R.calc_excitacion_general(("1",), ("1", "1"), [("escalon", "1", "2")], ["0", "1", "1.99"])
        assert all(v == 0 for v in _y(r))

    def test_sistema_inestable_se_calcula_y_se_marca(self):
        r = R.calc_excitacion_general(("1",), ("1", "-1"), [("escalon", "1", "0")], ["1", "2"])
        assert r.valor["estable"] is False
        for (t, y), tf in zip(r.valor["y"], (1, 2)):
            assert abs(float(y) - (math.exp(tf) - 1)) < 1e-9
        assert r.sello.veredicto == VERIFICADO

    @pytest.mark.parametrize("args", [
        ((("1", "0", "0")), ("1", "1"), [("escalon", "1", "0")], ["1"]),      # impropia
        (("1",), ("0",), [("escalon", "1", "0")], ["1"]),                       # den nulo
        (("1",), ("1", "1"), [], ["1"]),                                        # sin excitación
        (("1",), ("1", "1"), [("escalon", "1", "0")], []),                      # sin tiempos
        (("1",), ("1", "1"), [("escalon", "1", "0")], ["-1"]),                  # t negativo
        (("1",), ("1", "1"), [("escalon", "1", "-1")], ["1"]),                  # acausal
        (("1",), ("1", "1"), [("pulso", "1", "2", "1")], ["1"]),                # t1 <= t0
        (("1",), ("1", "1"), [("diente", "1", "0")], ["1"]),                    # tipo
        (("1",), ("1", "1"), [("escalon", 1.5, "0")], ["1"]),                   # float
        (("a",), ("1", "1"), [("escalon", "1", "0")], ["1"]),                   # no numérico
    ])
    def test_entradas_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            R.calc_excitacion_general(*args)

    def test_la_traza_nombra_el_teorema_del_desplazamiento(self):
        r = R.calc_excitacion_general(("1",), ("1", "1"), [("pulso", "1", "1", "2")], ["3"])
        assert "desplazamiento" in r.traza.texto().lower() and r.traza.explica_el_metodo


# ---------------------------------------------------------------------------
# CI-AC-35
# ---------------------------------------------------------------------------

def _cuadrada(A, ph):
    return A if ph < 0.5 else -A


def _triangular(A, ph):
    return A * abs(1 - 2 * ph)


class TestFourierFiltro:
    @pytest.mark.parametrize("forma,gen", [("cuadrada", _cuadrada), ("triangular", _triangular)])
    def test_coeficientes_contra_fft(self, forma, gen):
        r = R.calc_fourier_filtro(forma, "2", "0.002", ("1",), ("0.0005", "1"))
        n = 2 ** 14
        x = np.array([gen(2.0, (k + 0.5) / n) for k in range(n)])
        X = np.fft.rfft(x) / n
        for a in r.valor["armonicos"][:6]:
            k = a["n"]
            amp = 2 * abs(X[k])
            assert abs(float(a["c_in"]) - amp) < 1e-4, (forma, k)

    def test_h_contra_scipy_freqs(self):
        r = R.calc_fourier_filtro("cuadrada", "1", "0.002", ("1", "0"), ("1", "3000", "5000000"))
        w0 = float(r.valor["w0"])
        for a in r.valor["armonicos"][:5]:
            w = a["n"] * w0
            _, h = signal.freqs([1.0, 0.0], [1.0, 3000.0, 5e6], worN=[w])
            assert abs(float(a["H_mod"]) - abs(h[0])) < 1e-9
            assert abs(float(a["H_fase"]) - float(np.angle(h[0]))) < 1e-9

    def test_salida_contra_lsim(self):
        # RC pasa bajo, τ = 0,5 ms, T = 2 ms; régimen permanente simulado con scipy
        r = R.calc_fourier_filtro("cuadrada", "1", "0.002", ("1",), ("0.0005", "1"))
        T = 0.002
        tt = np.linspace(0, 40 * T, 40 * 4000 + 1)
        u = np.where((tt % T) < T / 2, 1.0, -1.0)
        _, yo, _ = signal.lsim(([1.0], [0.0005, 1.0]), u, tt)
        for t, y in r.valor["salida"]:
            idx = int(round((39 * T + float(t)) / (40 * T) * (len(tt) - 1)))
            assert abs(float(y) - yo[idx]) < 5e-3, (float(t), float(y), yo[idx])
        assert r.sello.veredicto == VERIFICADO

    def test_triangular_con_continua_contra_lsim(self):
        r = R.calc_fourier_filtro("triangular", "2", "0.002", ("1",), ("0.0005", "1"))
        T = 0.002
        tt = np.linspace(0, 40 * T, 40 * 4000 + 1)
        u = np.array([_triangular(2.0, (t % T) / T) for t in tt])
        _, yo, _ = signal.lsim(([1.0], [0.0005, 1.0]), u, tt)
        for t, y in r.valor["salida"]:
            idx = int(round((39 * T + float(t)) / (40 * T) * (len(tt) - 1)))
            assert abs(float(y) - yo[idx]) < 5e-3
        assert abs(float(r.valor["dc_out"]) - 1.0) < 1e-12              # H(0) = 1, DC = A/2

    def test_pasa_alto_elimina_la_continua(self):
        r = R.calc_fourier_filtro("triangular", "2", "0.002", ("0.0005", "0"), ("0.0005", "1"))
        assert r.valor["dc_out"] == 0

    def test_potencia_acumulada_y_k(self):
        r = R.calc_fourier_filtro("cuadrada", "1", "0.002", ("1",), ("0.0005", "1"),
                                  potencia_min="0.99")
        K = r.valor["K"]
        por_n = {a["n"]: float(a["potencia_acumulada"]) for a in r.valor["armonicos"]}
        assert por_n[K] >= 0.99
        previos = [v for n, v in por_n.items() if n < K]
        assert previos and max(previos) < 0.99
        # 8/π²·Σ_{n impar ≤ K} 1/n² es la fracción de potencia de la cuadrada
        suma = sum(1 / n ** 2 for n in range(1, K + 1, 2))
        assert abs(por_n[K] - 8 / math.pi ** 2 * suma) < 1e-9

    def test_k_crece_con_la_exigencia(self):
        k90 = R.calc_fourier_filtro("cuadrada", "1", "0.002", ("1",), ("0.0005", "1"),
                                    potencia_min="0.9").valor["K"]
        k99 = R.calc_fourier_filtro("cuadrada", "1", "0.002", ("1",), ("0.0005", "1"),
                                    potencia_min="0.99").valor["K"]
        assert k90 < k99

    def test_parseval(self):
        r = R.calc_fourier_filtro("triangular", "3", "0.001", ("1",), ("0.0001", "1"))
        assert r.valor["parseval_ok"] and abs(float(r.valor["potencia_total"]) - 3.0) < 1e-12

    def test_la_entrada_reconstruida_coincide_con_la_forma(self):
        r = R.calc_fourier_filtro("cuadrada", "1", "0.002", ("1",), ("0.0005", "1"))
        for t, x in r.valor["entrada"]:
            esperado = _cuadrada(1.0, (float(t) / 0.002) % 1)
            assert abs(float(x) - esperado) < 5e-3

    @pytest.mark.parametrize("args", [
        ("diente", "1", "0.002", ("1",), ("1", "1")),
        ("cuadrada", "0", "0.002", ("1",), ("1", "1")),
        ("cuadrada", "1", "0", ("1",), ("1", "1")),
        ("cuadrada", "1", "0.002", ("1", "0", "0"), ("1", "1")),           # impropia
        ("cuadrada", "1", "0.002", ("1",), ("1", "-1")),                    # inestable
        ("cuadrada", "1", "0.002", ("1",), ("1", "0")),                     # polo en el origen
        ("cuadrada", 1.0, "0.002", ("1",), ("1", "1")),                     # float
    ])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            R.calc_fourier_filtro(*args)

    def test_potencia_min_fuera_de_rango(self):
        for p in ("0", "1", "1.5", "-0.1"):
            with pytest.raises(EntradaInvalida):
                R.calc_fourier_filtro("cuadrada", "1", "0.002", ("1",), ("1", "1"),
                                      potencia_min=p)

    def test_no_alcanza_la_potencia_con_pocos_armonicos(self):
        with pytest.raises(EntradaInvalida, match="no se alcanza"):
            R.calc_fourier_filtro("cuadrada", "1", "0.002", ("1",), ("0.0005", "1"),
                                  potencia_min="0.999", max_armonicos=9)

    @pytest.mark.parametrize("args", [
        ("cuadrada", "2", "0.002", ("1",), ("0.0005", "1")),
        ("triangular", "2", "0.002", ("1",), ("0.0005", "1")),
        ("cuadrada", "1", "0.002", ("1", "0"), ("1", "3000", "5000000")),
        ("triangular", "1", "1e-6", ("100000", "0"), ("1", "100000", "355305758439217")),
    ])
    def test_muestras_contra_la_suma_directa(self, args):
        # Oráculo independiente del agrupamiento por n mod 16: la serie se vuelve a sumar
        # término a término con `decimal_sin`/`decimal_cos`, que es el camino anterior.
        from academic_core.domain.circuits.math.trig import decimal_cos, decimal_sin

        r = R.calc_fourier_filtro(*args)
        with con_precision():
            w0 = r.valor["w0"]
            for campo, cual in (("entrada", "in"), ("salida", "out")):
                dc = r.valor["dc_in"] if cual == "in" else r.valor["dc_out"]
                for t, y in r.valor[campo]:
                    s = dc
                    for a in r.valor["armonicos"]:
                        c = a["c_in"] if cual == "in" else a["c_out"]
                        ph = D(0) if cual == "in" else a["H_fase"]
                        arg = a["n"] * w0 * t + ph
                        s += c * (decimal_sin(arg) if a["tipo"] == "sin" else decimal_cos(arg))
                    assert abs(s - y) <= D("1e-40") * max(D(1), abs(s)), (campo, t)


@pytest.mark.perf
def test_el_filtro_por_fourier_baja_de_50_ms():
    """F13 (§19.3): la serie truncada de la salida se muestreaba término a término (8 muestras ×
    2 sumas × ~200 armónicos = 3 200 `decimal_sin`/`decimal_cos` por llamada, cada uno con
    reducción de ángulo y serie de Taylor), y la comprobación ZOH gastaba hasta 400 periodos de
    400 pasos esperando el régimen permanente (un transitorio con τ = 20·T no llega a 1e-12 en
    400 periodos: el ejercicio de 1 MHz se quedaba en «no llegó a régimen»).

    Ahora los ocho muestreos son t_j = (2j+1)T/16, así que n·ω₀·t_j = n(2j+1)π/8 y seno y coseno
    solo dependen de n(2j+1) módulo 16: sumando por n mod 16 quedan 16 términos por muestra con una
    tabla de 16 senos y cosenos, y `(Re H, Im H)` sale gratis de `_h_jw`. El régimen permanente se
    resuelve como el punto fijo del mapa de un periodo, (I − A_p)x = b_p, en vez de iterarlo.

    Aquí (2026-12-06, 1,5–2× más lenta que la pasada de referencia) la peor llamada pasa de
    ~1 544 ms (ejercicio de 1 MHz) y ~797 ms (R18-P3) a ~17–25 ms en caliente; la referencia era
    752 ms. Las 8 muestras de entrada y salida difieren de las anteriores en ≤ 2,8e-48 relativo
    (el oráculo `test_muestras_contra_la_suma_directa` las comprueba contra la suma término a
    término a 1e-40). Mejor de 3.
    """
    for args in (("triangular", "1", "1e-6", ("100000", "0"), ("1", "100000", W3_EXAMEN)),
                 ("cuadrada", "1/2", "1/500", ("1112", "0"), ("1", "113", "39478418")),
                 ("cuadrada", "1", "0.002", ("1",), ("0.0005", "1"))):
        mejor = float("inf")
        for _ in range(3):
            t0 = time.perf_counter()
            R.calc_fourier_filtro(*args)
            mejor = min(mejor, time.perf_counter() - t0)
        assert mejor < 0.050, (args, mejor)
