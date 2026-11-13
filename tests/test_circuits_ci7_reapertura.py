# SPDX-License-Identifier: MIT
"""CI-7 (reapertura de 2026-10-31, `GATE-CIRCUITS-LAB-CI7-CIERRE.md` §5).

Los detalles obligatorios de §8.9.1/§8.10 que faltaban, con oráculos que no
son el código probado:

* instrumentos reales (`lab.realismo`): fórmulas cerradas de divisores y del
  error de carga del §8.10 (−R_th/(R_th+R_v));
* marcas del Bode (`circuits.bode_marcas`): raíces de `|T| = 1` y de
  `∠T = −180°` por `mpmath.findroot` sobre la función analítica;
* espectro con ventanas y RBW: ENBW en forma cerrada de cada ventana
  (`(a0² + Σaₖ²/2)/a0²`), ganancia coherente en un tono centrado;
* X-Y: el desfase de dos senoides construidas con un desfase conocido;
* diezmado min-max (`ui.plot.PiramideMinMax`): la envolvente por columna
  contra la fuerza bruta en recorridos aleatorios sembrados;
* zoom/pan del `PlotWidget`: el tramo visible cambia (antes no cambiaba).
"""

from __future__ import annotations

import math
import os
import random
from decimal import Decimal
from fractions import Fraction
from types import SimpleNamespace as NS

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.bode_marcas import (
    marcas_bode,
    texto_marcas,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import (
    espectro_de_onda,
    lissajous,
)
from academic_core.domain.circuits.lab import realismo as rl
from academic_core.domain.circuits.lab.model import (
    AnalysisKind,
    AnalysisSpec,
    CurrentProbe,
    InstrumentKind,
    InstrumentSpec,
    ScopeChannelData,
    ScopeData,
    VoltageProbe,
)
from academic_core.domain.circuits.units import parse_quantity as q


@pytest.fixture(autouse=True)
def _restaura_mpmath():
    # algunas pruebas de aquí cambian mpmath.mp.dps: se deja como estaba
    import mpmath as _mpm
    antes = _mpm.mp.dps
    yield
    _mpm.mp.dps = antes


# ---------------------------------------------------------------------------
# utilidades
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def servicio(tmp_path_factory):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path_factory.mktemp("db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app.simulation


def _divisor(r1="2 Mohm", r2="2 Mohm", v="5 V"):
    c = Circuit("div")
    c.add(Component("V1", "V", q(v), {"+": "n1", "-": "0"}, {}))
    c.add(Component("R1", "R", q(r1), {"1": "n1", "2": "n2"}, {}))
    c.add(Component("R2", "R", q(r2), {"1": "n2", "2": "0"}, {}))
    return c


_SONDAS = (("vout", VoltageProbe("n2", "0")), ("i2", CurrentProbe("R2")))
_VOLT = (("m", InstrumentSpec(InstrumentKind.VOLTMETER.value, probe="vout")),)
_AMP = (("a", InstrumentSpec(InstrumentKind.AMMETER.value, probe="i2")),)
_OP = AnalysisSpec(kind=AnalysisKind.OP.value)


def _lee(servicio, circuito, instrumentos, sondas=_SONDAS):
    r = servicio.run_analysis("t", circuito, _OP, probes=sondas,
                              instruments=instrumentos)
    (lectura,) = r.run.readings
    assert lectura.status == "OK"
    return lectura.data.value


def _cerca(a, b, rel=Fraction(1, 10**30)):
    a, b = Fraction(str(a)), Fraction(b)
    return abs(a - b) <= rel * max(abs(b), Fraction(1, 10**40))


# ---------------------------------------------------------------------------
# instrumentos reales
# ---------------------------------------------------------------------------

def test_el_voltimetro_real_mide_el_ejemplo_del_spec(servicio):
    # §8.10: un punto con R_th = 1 MΩ y 10 MΩ de entrada da −9,09 %
    c = _divisor()
    ideal = _lee(servicio, c, _VOLT)
    cargado, cargas = rl.carga_instrumentos(c, _SONDAS, _VOLT)
    real = _lee(servicio, cargado, _VOLT)
    assert _cerca(ideal, Fraction(5, 2))
    assert _cerca(real, Fraction(5, 2) * Fraction(10, 11))     # Vth·Rv/(Rth+Rv)
    assert _cerca(rl.desviacion(ideal, real), Fraction(-1, 11))
    assert _cerca(rl.error_carga_voltimetro(Decimal(10**6)), Fraction(-1, 11))
    assert len(cargas) == 1 and cargas[0].instrumento == "voltímetro"


def test_el_voltimetro_flotante_va_entre_sus_dos_puntas(servicio):
    # puntas en n1 y n2 (sobre R1): R_th = 1 MΩ también, la lectura baja ×10/11
    sondas = (("vr1", VoltageProbe("n1", "n2")),)
    volt = (("m", InstrumentSpec(InstrumentKind.VOLTMETER.value, probe="vr1")),)
    c = _divisor()
    cargado, (carga,) = rl.carga_instrumentos(c, sondas, volt)
    assert carga.entre == ("n1", "n2")
    assert _cerca(_lee(servicio, cargado, volt, sondas), Fraction(5, 2) * Fraction(10, 11))


def test_el_amperimetro_real_anade_su_shunt(servicio):
    c = _divisor()
    cargado, (carga,) = rl.carga_instrumentos(c, _SONDAS, _AMP)
    real = _lee(servicio, cargado, _AMP)
    assert _cerca(real, Fraction(5) / (Fraction(4 * 10**6) + Fraction(1, 10)))
    assert carga.ohmios == Decimal("0.1")


def test_el_generador_real_tiene_50_ohmios(servicio):
    # con una carga de 50 Ω la tensión en bornes es la mitad
    c = Circuit("g")
    c.add(Component("V1", "V", q("5 V"), {"+": "n2", "-": "0"}, {}))
    c.add(Component("R1", "R", q("50 ohm"), {"1": "n2", "2": "0"}, {}))
    real, carga = rl.con_rout(c, "V1")
    solo_v = _SONDAS[:1]
    assert _cerca(_lee(servicio, c, _VOLT, solo_v), 5)
    assert _cerca(_lee(servicio, real, _VOLT, solo_v), Fraction(5, 2))
    assert carga.entre[1] == "n2"            # el borne conserva su red
    # con 1 kΩ: 5·1000/1050
    c2 = _divisor("1 kohm", "1 kohm")
    assert _cerca(_lee(servicio, rl.con_rout(c2, "V1")[0], _VOLT),
                  Fraction(5) * 1000 / 2050)


def test_el_circuito_original_no_se_toca():
    c = _divisor()
    antes = c.to_storage()
    rl.con_rout(c, "V1")
    rl.carga_instrumentos(c, _SONDAS, _VOLT + _AMP)
    assert c.to_storage() == antes


def test_las_piezas_y_redes_nuevas_no_chocan():
    c = _divisor()
    c.add(Component("R9", "R", q("1 kohm"), {"1": "v1_gen", "2": "0"}, {}))
    real, carga = rl.con_rout(c, "V1")
    assert carga.ref == "R10"
    assert carga.entre[0] not in c.nets
    assert len({p.ref for p in real.components}) == len(real.components)


@pytest.mark.parametrize("llamada", [
    lambda c: rl.con_rout(c, "R1"),
    lambda c: rl.con_rout(c, "V7"),
    lambda c: rl.con_rout(c, "V1", Decimal(-50)),
    lambda c: rl.con_rout(c, "V1", 50.0),
    lambda c: rl.con_voltimetro(c, "n2", "n2"),
    lambda c: rl.con_voltimetro(c, "nx", "0"),
    lambda c: rl.con_voltimetro(c, "n2", "0", Decimal(0)),
    lambda c: rl.carga_instrumentos(c, (("vout", CurrentProbe("R2")),), _VOLT),
    lambda c: rl.carga_instrumentos(c, (("i2", VoltageProbe("n2")),), _AMP),
])
def test_lo_que_no_se_modela_se_rehusa(llamada):
    with pytest.raises(rl.RealismoError):
        llamada(_divisor())


def test_el_amperimetro_no_se_pone_en_un_transistor():
    c = _divisor()
    c.add(Component("Q1", "Q", None, {"C": "n1", "B": "n2", "E": "0"}, {}))
    with pytest.raises(rl.RealismoError):
        rl.con_amperimetro(c, "Q1")


def test_precision_desviacion_y_comparacion():
    assert rl.precision(Decimal("2.5"), Decimal("0.5"), 2, Decimal("0.001")) == Decimal("0.0145")
    assert rl.desviacion(0, 1) is None
    lect = lambda k, v, e="OK": NS(key=k, status=e, data=NS(value=v))  # noqa: E731
    carga = rl.Carga("R3", "voltímetro", Decimal(10**7), ("n2", "0"), "10 MΩ")
    filas = rl.compara_lecturas([lect("m", Decimal(2)), lect("z", Decimal(0))],
                                [lect("m", Decimal(1)), lect("z", Decimal(0), "UNAVAILABLE")],
                                (carga,))
    assert filas[0] == ("m", Decimal(2), Decimal(1), Decimal("-0.5"), "10 MΩ")
    assert filas[1][3] is None and "no OK" in filas[1][4]


# ---------------------------------------------------------------------------
# marcas del Bode
# ---------------------------------------------------------------------------

def _bode(h, decadas=(0, 7), por_decada=200):
    puntos, previa = [], None
    lo, hi = decadas
    for k in range((hi - lo) * por_decada + 1):
        f = 10 ** (lo + k / por_decada)
        z = h(f)
        fase = math.atan2(z.imag, z.real)
        if previa is not None:
            while fase - previa > math.pi:
                fase -= 2 * math.pi
            while fase - previa < -math.pi:
                fase += 2 * math.pi
        previa = fase
        puntos.append(NS(frequency_hz=Decimal(repr(f)),
                         db=Decimal(repr(20 * math.log10(abs(z)))),
                         unwrapped_rad=Decimal(repr(fase))))
    return NS(points=tuple(puntos))


K, F1, F2, F3 = 1000, 10.0, 1e4, 1e5


def _lazo(f):
    return K / ((1 + 1j * f / F1) * (1 + 1j * f / F2) * (1 + 1j * f / F3))


def _oraculo_lazo():
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 30
    t = lambda f: K / ((1 + 1j * f / F1) * (1 + 1j * f / F2) * (1 + 1j * f / F3))  # noqa: E731
    fu = mp.findroot(lambda f: abs(t(f)) - 1, 3e3)
    mf = 180 + mp.degrees(mp.arg(t(fu)))
    f180 = mp.findroot(lambda f: mp.atan(f / F1) + mp.atan(f / F2) + mp.atan(f / F3) - mp.pi, 3e4)
    mg = -20 * mp.log10(abs(t(f180)))
    return float(fu), float(mf), float(f180), float(mg)


def test_mf_y_mg_contra_las_raices_exactas():
    fu, mf, f180, mg = _oraculo_lazo()
    m = marcas_bode(_bode(_lazo), es_lazo=True)
    assert float(m.f_unidad) == pytest.approx(fu, rel=1e-5)
    assert float(m.margen_fase) == pytest.approx(mf, abs=1e-4)
    assert float(m.f_180) == pytest.approx(f180, rel=1e-5)
    assert float(m.margen_ganancia_db) == pytest.approx(mg, abs=1e-4)


def test_la_rejilla_densa_acerca_las_marcas():
    fu, mf, _f180, mg = _oraculo_lazo()
    gruesa = marcas_bode(_bode(_lazo, por_decada=10), es_lazo=True)
    fina = marcas_bode(_bode(_lazo, por_decada=200), es_lazo=True)
    assert abs(float(fina.margen_fase) - mf) < abs(float(gruesa.margen_fase) - mf)
    assert abs(float(fina.margen_ganancia_db) - mg) < abs(float(gruesa.margen_ganancia_db) - mg)
    assert abs(float(gruesa.margen_fase) - mf) < 0.5      # aún útil


def test_gbw_y_referencia_de_un_polo():
    k, fc = 100.0, 1e3
    m = marcas_bode(_bode(lambda f: k / (1 + 1j * f / fc)), n_referencia=64)
    f3 = fc * math.sqrt(10 ** 0.3 - 1)          # |H|² = K²·10^(−0,3)
    assert float(m.f_3db) == pytest.approx(f3, rel=1e-5)
    assert float(m.gbw) == pytest.approx(k * f3, rel=5e-5)
    # interpolación entre muestras a 200/déc: ~1e-5 relativo
    assert float(m.f_unidad) == pytest.approx(fc * math.sqrt(k * k - 1), rel=5e-5)
    # la referencia es 20·log10(K·f3/f); con f3 a −3 dB (no −3,01) queda
    # 20·log10(f3/fc) ≈ −0,021 dB por debajo de la asíntota del polo
    f, db = min(m.referencia, key=lambda p: abs(float(p[0]) - 100 * fc))
    assert float(db) == pytest.approx(20 * math.log10(k * f3 / float(f)), abs=1e-3)
    real = 20 * math.log10(abs(k / (1 + 1j * float(f) / fc)))
    assert abs(float(db) - real) < 0.03
    # y su pendiente es −20 dB/déc exactos
    (fa, da), (fb, db_) = m.referencia[0], m.referencia[-1]
    pendiente = (db_ - da) / (fb.log10() - fa.log10())
    assert abs(pendiente + 20) < Decimal("1e-20")


def test_sin_lazo_no_hay_mf_ni_mg_y_se_dice():
    m = marcas_bode(_bode(_lazo))
    assert m.margen_fase is None and m.margen_ganancia_db is None
    assert any("ganancia de lazo" in a for a in m.avisos)
    assert "MF" not in texto_marcas(m).split("\n")[0]


@pytest.mark.parametrize("bode, aviso", [
    (NS(points=()), "menos de dos"),
    (NS(points=(NS(frequency_hz=Decimal(10), db=Decimal(0), unwrapped_rad=Decimal(0)),
                NS(frequency_hz=Decimal(5), db=Decimal(-1), unwrapped_rad=Decimal(0)))),
     "crecientes"),
])
def test_trazas_malas_fallan_cerradas(bode, aviso):
    m = marcas_bode(bode, es_lazo=True)
    assert m.f_3db is None and m.margen_fase is None
    assert any(aviso in a for a in m.avisos)


def test_sin_cruces_no_se_inventan_marcas():
    m = marcas_bode(_bode(lambda f: 0.5 + 0j, decadas=(0, 2)), es_lazo=True)
    assert m.f_3db is None and m.gbw is None and m.f_unidad is None
    assert m.margen_fase is None and m.margen_ganancia_db is None
    assert len(m.avisos) >= 3


def test_sin_fase_no_hay_margenes():
    b = _bode(_lazo, decadas=(0, 6), por_decada=20)
    pts = tuple(NS(frequency_hz=p.frequency_hz, db=p.db, unwrapped_rad=None)
                for p in b.points)
    m = marcas_bode(NS(points=pts), es_lazo=True)
    assert m.margen_fase is None and any("fase" in a for a in m.avisos)
    assert m.f_unidad is not None


# ---------------------------------------------------------------------------
# espectro: ventanas y RBW
# ---------------------------------------------------------------------------

def _onda(f, fs, n, a=1.0):
    ts = [Decimal(k) / Decimal(fs) for k in range(n)]
    return ts, [Decimal(repr(a * math.sin(2 * math.pi * f * k / fs))) for k in range(n)]


def _enbw_cerrada(coefs):
    a0 = coefs[0]
    return (a0 * a0 + sum(a * a for a in coefs[1:]) / 2) / (a0 * a0)


@pytest.mark.parametrize("ventana, enbw", [
    ("rectangular", 1.0),
    ("hann", _enbw_cerrada((0.5, 0.5))),
    ("blackman-harris", _enbw_cerrada((0.35875, 0.48829, 0.14128, 0.01168))),
])
def test_rbw_es_enbw_por_delta_f(ventana, enbw):
    ts, vs = _onda(1000, 16000, 128)
    e = espectro_de_onda(ts, vs, ventana=ventana)
    assert e.delta_f == Decimal(16000) / 128
    assert float(e.enbw_bins) == pytest.approx(enbw, abs=1e-9)
    assert float(e.rbw) == pytest.approx(enbw * 125, abs=1e-6)
    assert e.ventana == ventana


@pytest.mark.parametrize("ventana", ["rectangular", "hann", "blackman-harris"])
def test_un_tono_centrado_sale_con_su_amplitud(ventana):
    # 1 kHz cae en el bin 8 con fs = 16 kHz y N = 128: la ganancia coherente
    # corregida deja la amplitud de pico (2 → +6,02 dB)
    ts, vs = _onda(1000, 16000, 128, a=2.0)
    e = espectro_de_onda(ts, vs, ventana=ventana)
    f, db = max(e.puntos, key=lambda p: p[1])
    assert f == Decimal(1000)
    assert float(db) == pytest.approx(20 * math.log10(2), abs=1e-9)


def test_la_ventana_baja_la_fuga_lejana():
    # tono a medio bin: lejos del pico la rectangular fuga mucho más
    ts, vs = _onda(1062.5, 16000, 128)
    lejos = lambda e: max(float(db) for f, db in e.puntos if f >= 4000)  # noqa: E731
    rect = espectro_de_onda(ts, vs, ventana="rectangular")
    bh = espectro_de_onda(ts, vs, ventana="blackman-harris")
    assert lejos(bh) < lejos(rect) - 40


def test_la_rectangular_no_cambia_lo_de_antes():
    ts, vs = _onda(1000, 16000, 128)
    assert espectro_de_onda(ts, vs).puntos == espectro_de_onda(ts, vs, ventana="rectangular").puntos


def test_ventana_desconocida_se_rehusa():
    ts, vs = _onda(1000, 16000, 64)
    with pytest.raises(EntradaInvalida):
        espectro_de_onda(ts, vs, ventana="kaiser")


def test_al_diezmar_rbw_usa_la_fs_efectiva():
    ts, vs = _onda(100, 16000, 1024)
    e = espectro_de_onda(ts, vs, ventana="hann")
    assert e.n_usadas < 1024
    assert e.delta_f == e.fs / e.n_usadas


# ---------------------------------------------------------------------------
# modo X-Y
# ---------------------------------------------------------------------------

def _scope(fase_grados, n=2001, ciclos=5, tiempos_b=None):
    ts = tuple(Decimal(k) / Decimal(n - 1) for k in range(n))
    w = 2 * math.pi * ciclos
    x = tuple(Decimal(repr(math.sin(w * float(t)))) for t in ts)
    y = tuple(Decimal(repr(2 * math.sin(w * float(t) + math.radians(fase_grados))))
              for t in ts)
    canal = lambda k, t, v: ScopeChannelData(k, t, v, v, v, (False,) * len(v), "V")  # noqa: E731
    return ScopeData((canal("vin", ts, x), canal("vout", tiempos_b or ts, y)),
                     (ts[0], ts[-1]))


@pytest.mark.parametrize("fase", [0, 30, 45, 60, 90, -60, 120])
def test_el_desfase_de_la_elipse(fase):
    # se compara el seno: asin está mal condicionado cerca de 90° (un error
    # de 5e-4 en el cociente son ~2° allí); el límite se declara en el gate
    xy = lissajous(_scope(fase))
    leido = math.sin(math.radians(float(xy.desfase_grados)))
    assert leido == pytest.approx(abs(math.sin(math.radians(fase))), abs=1e-3)


def test_el_desfase_no_depende_de_la_continua():
    s = _scope(60)
    mas = lambda v: tuple(x + Decimal(3) for x in v)  # noqa: E731
    a, b = s.channels
    b3 = ScopeChannelData(b.probe_key, b.times, mas(b.raw), mas(b.coupled), b.y_div, b.clipped, "V")
    a3 = ScopeChannelData(a.probe_key, a.times, mas(a.raw), mas(a.coupled), a.y_div, a.clipped, "V")
    leido = lissajous(ScopeData((a3, b3), s.window)).desfase_grados
    assert float(leido) == pytest.approx(float(lissajous(s).desfase_grados), abs=1e-6)


def test_los_pares_son_del_mismo_instante():
    s = _scope(30)
    xy = lissajous(s)
    assert xy.puntos == tuple(zip(s.channels[0].coupled, s.channels[1].coupled))
    assert (xy.canal_x, xy.canal_y) == ("vin", "vout")


def test_x_y_mal_formado_se_rehusa():
    s = _scope(30)
    with pytest.raises(EntradaInvalida):
        lissajous(ScopeData(s.channels[:1], s.window))
    with pytest.raises(EntradaInvalida):
        lissajous(s, 0, 0)
    with pytest.raises(EntradaInvalida):
        lissajous(s, 0, 5)
    otro = tuple(t * 2 for t in s.channels[0].times)
    with pytest.raises(EntradaInvalida):
        lissajous(_scope(30, tiempos_b=otro))


# ---------------------------------------------------------------------------
# diezmado min-max y zoom/pan
# ---------------------------------------------------------------------------

from academic_core.ui.plot import (  # noqa: E402
    UMBRAL_DIEZMADO,
    Curva,
    Ejes,
    PiramideMinMax,
    PlotWidget,
    layout_plot,
    rango_visible,
)


def _paseo(n, semilla):
    rnd = random.Random(semilla)
    xs, ys, y = [], [], 0.0
    x = 0.0
    for _ in range(n):
        x += rnd.choice((0.0, 0.5, 1.0, 1.0, 3.0))   # con abscisas repetidas
        y += rnd.gauss(0, 1)
        if rnd.random() < 0.001:
            y += rnd.choice((-50, 50))               # picos aislados
        xs.append(x)
        ys.append(y)
    return xs, ys


@pytest.mark.parametrize("semilla", range(6))
def test_la_envolvente_por_columna_contra_fuerza_bruta(semilla):
    xs, ys = _paseo(20000, semilla)
    p = PiramideMinMax(xs, ys)
    rnd = random.Random(100 + semilla)
    for _ in range(8):
        a, b = sorted(rnd.uniform(xs[0], xs[-1]) for _ in range(2))
        cols = rnd.choice((50, 300, 731))
        idx = p.consulta(a, b, cols)
        assert idx == sorted(set(idx)) and all(0 <= i < len(xs) for i in idx)
        visibles = [i for i in range(len(xs)) if a <= xs[i] <= b]
        if not visibles:
            continue
        col = lambda i: int((xs[i] - a) / (b - a) * cols) if b > a else 0  # noqa: E731
        elegidos = set(idx)
        # los extremos globales del tramo visible se conservan exactos
        assert min(ys[i] for i in visibles) == min(ys[i] for i in elegidos if a <= xs[i] <= b)
        assert max(ys[i] for i in visibles) == max(ys[i] for i in elegidos if a <= xs[i] <= b)
        # cada muestra queda acotada por elegidos de su columna o contiguas
        por_col: dict = {}
        for i in elegidos:
            if a <= xs[i] <= b:
                por_col.setdefault(col(i), []).append(ys[i])
        for i in visibles:
            c = col(i)
            cerca = [y for k in (c - 1, c, c + 1) for y in por_col.get(k, ())]
            assert min(cerca) <= ys[i] <= max(cerca)
        # la línea entra y sale del área: una vecina a cada lado
        assert idx[0] == max(0, visibles[0] - 1)
        assert idx[-1] == min(len(xs) - 1, visibles[-1] + 1)


def test_pocas_muestras_visibles_van_enteras():
    xs = [float(i) for i in range(10000)]
    p = PiramideMinMax(xs, xs)
    assert p.consulta(100.0, 200.0, 500) == list(range(99, 202))


def test_las_consultas_no_dependen_de_las_muestras():
    xs = [float(i) for i in range(200000)]
    p = PiramideMinMax(xs, [math.sin(x / 50) for x in xs])
    assert len(p.consulta(xs[0], xs[-1], 700)) <= 4 * 700 + 8


def test_abscisas_decrecientes_no_se_diezman():
    with pytest.raises(ValueError):
        PiramideMinMax([0.0, 2.0, 1.0], [0.0, 1.0, 2.0])


def test_rango_visible_lineal_y_log():
    assert rango_visible(0, 10, 2, 0) == (2.5, 7.5)
    assert rango_visible(0, 10, 1, 0.1) == (1.0, 11.0)
    lo, hi = rango_visible(1, 1e4, 2, 0, log=True)
    assert lo == pytest.approx(10 ** 1) and hi == pytest.approx(10 ** 3)


@pytest.fixture()
def grafica(qtbot):
    w = PlotWidget()
    qtbot.addWidget(w)
    w.resize(800, 400)
    return w


def test_una_curva_pequena_se_pinta_como_antes(grafica):
    curva = Curva("c", tuple((Decimal(i), Decimal(i * i)) for i in range(50)))
    grafica.fijar(Ejes(), (curva,))
    assert grafica.trazo() == layout_plot(Ejes(), (curva,), (), (), 800, 400)


def test_el_zoom_y_el_arrastre_cambian_lo_que_se_ve(grafica, qtbot):
    from PySide6.QtCore import Qt
    curva = Curva("c", tuple((Decimal(i), Decimal(i % 7)) for i in range(101)))
    grafica.fijar(Ejes(), (curva,))
    base = grafica.trazo().eje_x
    assert (base[0], base[1]) == (0, 100)
    qtbot.keyClick(grafica, Qt.Key.Key_Plus)
    lo, hi = grafica.trazo().eje_x
    assert float(hi - lo) == pytest.approx(100 / 1.2)
    assert float(lo + hi) / 2 == pytest.approx(50)
    grafica.desplazar(-100)                      # arrastrar a la izquierda
    lo2, hi2 = grafica.trazo().eje_x
    assert float(lo2) > float(lo) and float(hi2 - lo2) == pytest.approx(float(hi - lo))
    qtbot.keyClick(grafica, Qt.Key.Key_0)
    assert grafica.trazo().eje_x == base


def test_la_rueda_hace_zoom(grafica):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    grafica.fijar(Ejes(), (Curva("c", ((Decimal(0), Decimal(0)), (Decimal(10), Decimal(1)))),))
    evento = QWheelEvent(QPointF(10, 10), QPointF(10, 10), QPoint(0, 0), QPoint(0, 120),
                         Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                         Qt.ScrollPhase.NoScrollPhase, False)
    grafica.wheelEvent(evento)
    assert grafica.zoom == pytest.approx(1.2)


def test_una_curva_grande_se_diezma_y_conserva_el_pico(grafica):
    n = UMBRAL_DIEZMADO * 8
    pts = tuple((Decimal(i), Decimal(1000) if i == 12345 else Decimal(i % 3))
                for i in range(n))
    grafica.fijar(Ejes(), (Curva("c", pts),))
    visibles = grafica.curvas_visibles(728)[0].puntos
    assert len(visibles) < n / 4
    assert max(y for _x, y in visibles) == 1000
    t = grafica.trazo()
    assert t.eje_izq[1] == 1000 and len(t.trazos[0]) == len(visibles)


def test_una_curva_no_monotona_no_se_diezma(grafica):
    n = UMBRAL_DIEZMADO + 10
    pts = tuple((Decimal(repr(math.cos(i / 100))), Decimal(repr(math.sin(i / 100))))
                for i in range(n))
    grafica.fijar(Ejes(), (Curva("nyquist", pts),))
    assert grafica.curvas_visibles(728)[0].puntos == pts


@pytest.mark.perf
def test_un_millon_de_puntos_a_60_fps_en_la_mediana(grafica):
    import time
    from PySide6.QtGui import QImage
    n = 10 ** 6
    pts = tuple((Decimal(i) / Decimal(n), Decimal(repr(math.sin(i * 0.001))))
                for i in range(n))
    grafica.fijar(Ejes(), (Curva("s", pts),))
    imagen = QImage(800, 400, QImage.Format.Format_ARGB32)
    tiempos = []
    for k in range(40):
        grafica.rueda(1 if k < 20 else -1)
        t0 = time.perf_counter()
        grafica.render(imagen)
        tiempos.append(time.perf_counter() - t0)
    tiempos.sort()
    assert tiempos[len(tiempos) // 2] < 1 / 60


# ---------------------------------------------------------------------------
# la UI
# ---------------------------------------------------------------------------

def test_el_bode_enseña_mf_mg_gbw_y_la_referencia(qtbot):
    from academic_core.ui.bode import BodePlot
    w = BodePlot()
    qtbot.addWidget(w)
    w.fijar(_bode(_lazo, decadas=(0, 6), por_decada=40))
    assert "MF/MG solo valen" in w.etiqueta_marcas.text()
    assert any(c.nombre.startswith("−20 dB/déc") for c in w.grafica.curvas)
    w.es_lazo.setChecked(True)                     # repinta solo
    assert w.marcas.margen_fase is not None
    assert "MF =" in w.etiqueta_marcas.text() and "MG =" in w.etiqueta_marcas.text()
    etiquetas = {c.etiqueta for c in w.grafica.cursores}
    assert {"0 dB", "−180°", "−3 dB"} <= etiquetas


def test_el_osciloscopio_pasa_a_x_y(qtbot):
    from academic_core.ui.scope import ScopePlot
    w = ScopePlot()
    qtbot.addWidget(w)
    s = _scope(60, n=401)
    w.fijar(s)
    assert w.modo_xy.isEnabled()
    w.modo_xy.setChecked(True)
    assert w.lissajous is not None
    assert w.grafica.curvas[0].nombre == "vout contra vin"
    assert "|φ|" in w.etiqueta_xy.text()
    w.fijar(ScopeData(s.channels[:1], s.window))
    assert not w.modo_xy.isEnabled() and not w.modo_xy.isChecked()


def test_el_analizador_cambia_de_ventana_y_dice_la_rbw(qtbot):
    from academic_core.ui.spectrum import SpectrumPlot
    w = SpectrumPlot()
    qtbot.addWidget(w)
    w.fijar_onda(*_onda(1000, 16000, 128))
    assert w.espectro.ventana == "rectangular" and "RBW = 125 Hz" in w.etiqueta_rbw.text()
    w.ventana.setCurrentText("hann")
    assert w.espectro.ventana == "hann" and "RBW = 187.5 Hz" in w.etiqueta_rbw.text()


def test_el_generador_y_el_multimetro_reales_en_la_vista(qtbot):
    from academic_core.ui.generador import GeneradorPanel
    from academic_core.ui.meter import MeterPanel
    g = GeneradorPanel()
    qtbot.addWidget(g)
    assert g.rout() is None
    g.real.setChecked(True)
    assert g.rout() == Decimal(50)
    m = MeterPanel()
    qtbot.addWidget(m)
    m.fijar_carga([("vout", Decimal("2.5"), Decimal("2.27"), Decimal("-0.0909"), "10 MΩ")])
    assert "desviación -9.09 %" in m.carga.text()
    m.fijar_carga(())
    assert m.carga.text() == ""


def test_la_pagina_simula_el_multimetro_y_el_generador_reales(tmp_path, qtbot):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    # divisor de demostración 1 kΩ/1 kΩ, 5 V: R_th = 500 Ω
    resultado, comparacion = panel._execute("OP", "", None, (None, True))
    filas = {c[0]: c for c in comparacion}
    # la lectura del multímetro y (ola 17) la medida vdc, con la misma carga
    assert set(filas) == {"meter", "vdc"}
    (clave, ideal, real, desv, _d) = filas["meter"]
    assert _cerca(filas["vdc"][3], Fraction(-500, 500 + 10**7))
    assert _cerca(ideal, Fraction(5, 2))
    assert _cerca(desv, Fraction(-500, 500 + 10**7))
    assert _cerca(real, Fraction(5, 2) * Fraction(10**7, 500 + 10**7))
    resultado, comparacion = panel._execute("OP", "", None, (Decimal(50), False))
    assert comparacion == ()
    (lectura,) = resultado.run.readings
    assert _cerca(lectura.data.value, Fraction(5) * 1000 / 2050)
    panel._on_result(panel._execute("OP", "", None, (None, True)))
    assert "desviación" in panel.multimetro.carga.text()


def test_el_transitorio_de_la_pagina_trae_dos_canales_para_x_y(tmp_path, qtbot):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.simulation import SimulationPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    panel = SimulationPanel(app)
    qtbot.addWidget(panel)
    panel._on_result(panel._execute("TRANSIENT", "t_stop=0.005 s", None, (None, False)))
    assert panel.scope.modo_xy.isEnabled()
    panel.scope.modo_xy.setChecked(True)
    assert panel.scope.lissajous is not None
