# SPDX-License-Identifier: MIT
"""CI-7 ola 18 (§8.10): medidas reales importadas, desviación y diagnóstico.

Oráculos que no son el código probado: las «medidas» se fabrican con una
perturbación conocida en forma cerrada sobre una respuesta conocida (+8 % de
ganancia, −1/11 de carga de voltímetro, un polo de más en 50 kHz, un offset de
0,1 V, ruido simétrico de media cero) y se comprueba que la regla que salta y
los números que estima son los de la perturbación. La interpolación se
comprueba con rectas (en x y en log x), donde es exacta. Las reglas son
heurísticas declaradas: estas pruebas fijan que **en estos casos** sugieren
lo esperado, no que acierten la causa en general.
"""

from __future__ import annotations

import os
import random
from decimal import Decimal, localcontext
from fractions import Fraction
from types import SimpleNamespace as NS

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpmath
import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.medidas_reales import (
    MedidaReal,
    compara_medidas,
    diagnostico,
    importa_medidas,
    texto_diagnostico,
)

D = Decimal


def _cerca(a, b, rel="1e-25"):
    a, b = Fraction(str(a)), Fraction(str(b))
    return abs(a - b) <= Fraction(rel) * max(abs(b), Fraction(1, 10**30))


# ---------------------------------------------------------------------------
# importar
# ---------------------------------------------------------------------------

def test_csv_con_cabecera_y_unidades():
    m = importa_medidas("f[Hz],H[dB]\n100,-0.5\n1000,-3.01\n10000,-20\n")
    assert (m.x_nombre, m.x_unidad, m.y_nombre, m.y_unidad) == ("f", "Hz", "H", "dB")
    assert m.puntos == ((D(100), D("-0.5")), (D(1000), D("-3.01")), (D(10000), D(-20)))
    assert m.avisos == ()


def test_csv_de_hoja_en_espanol():
    m = importa_medidas("t [s];v [V]\n0,001;1,5\n0,002;−2,25\n1.000,5;3\n")
    assert m.puntos == ((D("0.001"), D("1.5")), (D("0.002"), D("-2.25")),
                        (D("1000.5"), D(3)))
    assert (m.x_unidad, m.y_unidad) == ("s", "V")


def test_comentarios_y_lineas_vacias_y_orden():
    m = importa_medidas("# osciloscopio X, 12/11\n\nt[s],v[V]\n2,1\n# medio\n1,0\n")
    assert m.puntos == ((D(1), D(0)), (D(2), D(1)))
    assert any("ordenadas" in a for a in m.avisos)


def test_el_csv_de_las_graficas_se_lee_por_curva(qtbot):
    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    w = PlotWidget()
    qtbot.addWidget(w)
    w.fijar(Ejes(), (Curva("V(out), medida", ((D(1), D(2)), (D(3), D(4)))),
                     Curva("otra", ((D(1), D(9)),))))
    texto = w.a_csv()
    with pytest.raises(EntradaInvalida, match="elige una"):
        importa_medidas(texto)
    m = importa_medidas(texto, curva="V(out), medida")
    assert m.puntos == ((D(1), D(2)), (D(3), D(4)))
    with pytest.raises(EntradaInvalida, match="ninguna curva"):
        importa_medidas(texto, curva="nada")


@pytest.mark.parametrize("texto, mensaje", [
    ("", "vacío"),
    ("# solo un comentario\n", "no tiene filas"),
    ("f[Hz],H[dB]\n", "ningún punto"),
    ("f[Hz],H[dB],fase\n1,2,3\n", "2 columnas"),
    ("f[Hz],H[dB]\n1,2,3\n", "fila 2"),
    ("f[Hz],H[dB]\n1,abc\n", "no es un número"),
    ("f[Hz],H[dB]\n1,NaN\n", "no finito"),
    ("f[Hz],H[dB]\n1,Infinity\n", "no finito"),
    ("f[Hz],H[dB]\n1,\n", "no es un número"),
    ("f[Hz],H[dB]\n1,2\n1,3\n", "repetida"),
    ("[Hz],H[dB]\n1,2\n", "cabecera"),
])
def test_lo_que_no_se_entiende_se_rehusa(texto, mensaje):
    with pytest.raises(EntradaInvalida, match=mensaje):
        importa_medidas(texto)


# ---------------------------------------------------------------------------
# comparar
# ---------------------------------------------------------------------------

def _medida(puntos, yu="V"):
    return MedidaReal("x", "", "y", yu, tuple((D(str(x)), D(str(y))) for x, y in puntos))


def test_interpolacion_lineal_exacta_en_una_recta():
    sim = [(D(x), 2 * D(x) + 1) for x in range(0, 11, 2)]
    xs = [D("0.5"), D("3.3"), D(7), D(10)]
    med = _medida([(x, 2 * x + 1 + D("0.1")) for x in xs])
    comp = compara_medidas(med, sim)
    for fila, x in zip(comp.filas, xs):
        assert fila.simulada == 2 * x + 1
        assert _cerca(fila.absoluta, Fraction(1, 10))
        assert _cerca(fila.relativa, Fraction(1, 10) / (2 * Fraction(str(x)) + 1))


def test_interpolacion_en_log_exacta_en_una_recta_logaritmica():
    with localcontext() as c:
        c.prec = 50
        sim = [(D(10) ** k, 3 * k) for k in range(0, 6)]
        xs = [D(20), D("3162.2776601683793319988935444327185337195551393252")]
        med = _medida([(x, 0) for x in xs], yu="dB")
        comp = compara_medidas(med, sim, en_db=True, escala_log=True)
        for fila, x in zip(comp.filas, xs):
            assert _cerca(fila.simulada, Fraction(str(3 * x.log10())), "1e-30")


def test_en_db_la_relativa_es_el_cociente_de_amplitudes():
    with localcontext() as c:
        c.prec = 50
        delta = 20 * D("1.08").log10()
    sim = [(D(10), D(-1)), (D(100), D(-1))]
    comp = compara_medidas(_medida([(50, D(-1) + delta)], yu="dB"), sim, en_db=True)
    assert _cerca(comp.filas[0].relativa, Fraction(8, 100))


def test_fuera_de_rango_y_simulada_cero():
    sim = [(D(0), D(0)), (D(10), D(10))]
    comp = compara_medidas(_medida([(-1, 5), (0, 1), (5, 6), (11, 0)]), sim)
    assert comp.fuera_de_rango == (D(-1), D(11))
    (cero, cinco) = comp.filas
    assert cero.relativa is None and cero.absoluta == 1        # no se inventa
    assert _cerca(cinco.relativa, Fraction(1, 5))


def test_unidades_distintas_no_se_comparan():
    with pytest.raises(EntradaInvalida, match="unidades distintas"):
        compara_medidas(_medida([(1, 1)], yu="mV"), [(D(0), D(0)), (D(2), D(2))],
                        unidad_simulada="V")


def test_simulacion_invalida():
    with pytest.raises(EntradaInvalida, match="repetida"):
        compara_medidas(_medida([(1, 1)]), [(D(1), D(0)), (D(1), D(2))])
    with pytest.raises(EntradaInvalida, match="x ≤ 0"):
        compara_medidas(_medida([(1, 1)]), [(D(0), D(0)), (D(2), D(2))],
                        escala_log=True)


# ---------------------------------------------------------------------------
# diagnosticar: perturbaciones conocidas
# ---------------------------------------------------------------------------

def _paso_bajo_db(f, fc=D(1000)):
    with localcontext() as c:
        c.prec = 50
        return -10 * (1 + (f / fc) ** 2).log10()


_FRECS = [D(10) ** (D(k) / 5) for k in range(5, 31)]     # 10 Hz … 1 MHz, 5/déc


def _sim_db():
    return [(f, _paso_bajo_db(f)) for f in _FRECS]


def test_concuerda():
    med = _medida([(f, y + D("0.05") * (1 if i % 2 else -1))
                   for i, (f, y) in enumerate(_sim_db())], yu="dB")
    (s,) = diagnostico(compara_medidas(med, _sim_db(), en_db=True, escala_log=True))
    assert s.regla == "concuerda"


def test_ganancia_mas_ocho_por_ciento_el_ejemplo_del_spec():
    with localcontext() as c:
        c.prec = 50
        delta = 20 * D("1.08").log10()
    med = _medida([(f, y + delta) for f, y in _sim_db()[::3]], yu="dB")
    comp = compara_medidas(med, _sim_db(), en_db=True, escala_log=True)
    (s,) = diagnostico(comp)
    assert s.regla == "ganancia"
    assert _cerca(s.datos["media"], Fraction(8, 100))
    assert "+8 %" in s.texto and "tolerancia" in s.texto
    assert "r_th_equivalente" not in s.datos                   # +8 % no es carga


def test_ganancia_de_carga_da_la_r_th_del_spec():
    # el voltímetro de 10 MΩ sobre R_th = 1 MΩ: ×10/11 en todo el barrido
    sim = [(D(x), D(5)) for x in range(1, 6)]
    med = _medida([(x, D(5) * 10 / 11) for x in range(1, 6)])
    (s,) = diagnostico(compara_medidas(med, sim))
    assert s.regla == "ganancia"
    assert _cerca(s.datos["media"], Fraction(-1, 11))
    assert _cerca(s.datos["r_th_equivalente"], 10**6)


def test_polo_de_mas_estima_su_frecuencia():
    fp = D(50000)
    with localcontext() as c:
        c.prec = 50
        med = _medida([(f, y - 10 * (1 + (f / fp) ** 2).log10())
                       for f, y in _sim_db()], yu="dB")
    comp = compara_medidas(med, _sim_db(), en_db=True, escala_log=True)
    (s,) = diagnostico(comp, r_th=D(1000000))
    assert s.regla == "polo"
    assert _cerca(s.datos["f_p"], fp, "1e-20")
    with mpmath.workdps(40):
        c_esperada = 1 / (2 * mpmath.pi * 50000 * 10**6)
        assert abs(mpmath.mpf(str(s.datos["c"])) - c_esperada) < mpmath.mpf("1e-30")
    assert "sonda" in s.texto


def test_sin_escala_log_no_hay_regla_del_polo():
    fp = D(50000)
    with localcontext() as c:
        c.prec = 50
        med = _medida([(f, y - 10 * (1 + (f / fp) ** 2).log10())
                       for f, y in _sim_db()], yu="dB")
    (s,) = diagnostico(compara_medidas(med, _sim_db(), en_db=True))
    assert s.regla != "polo"


def _seno(n=40):
    with mpmath.workdps(30):
        return [(D(i), D(str(mpmath.sin(mpmath.mpf(i) / 3)))) for i in range(n)]


def test_offset():
    sim = _seno()
    med = _medida([(x, y + D("0.1")) for x, y in sim])
    (s,) = diagnostico(compara_medidas(med, sim, unidad_simulada="V"))
    assert s.regla == "offset"
    assert _cerca(s.datos["media"], Fraction(1, 10))
    assert "+0.1 V" in s.texto


@pytest.mark.parametrize("semilla", range(5))
def test_ruido_simetrico(semilla):
    azar = random.Random(semilla)
    sim = _seno(40)
    ruido = [D(azar.randint(1, 100)) / 1000 for _ in range(20)]
    ruido = ruido + [-r for r in ruido]                      # media cero exacta
    azar.shuffle(ruido)
    med = _medida([(x, y + r) for (x, y), r in zip(sim, ruido)])
    (s,) = diagnostico(compara_medidas(med, sim))
    assert s.regla == "ruido"


def test_sin_patron():
    sim = [(D(x), D(1)) for x in range(1, 11)]
    med = _medida([(x, 1 + D("0.2") * x * x) for x in range(1, 11)])
    (s,) = diagnostico(compara_medidas(med, sim))
    assert s.regla == "sin_patron"


def test_sin_puntos_comparables():
    comp = compara_medidas(_medida([(100, 1)]), [(D(0), D(0)), (D(1), D(1))])
    (s,) = diagnostico(comp)
    assert s.regla == "sin_patron" and "fuera" in s.texto
    assert "1 fuera del rango" in texto_diagnostico(comp, (s,))


def test_el_texto_dice_que_son_sugerencias():
    sim = [(D(x), D(5)) for x in range(1, 6)]
    comp = compara_medidas(_medida([(x, D(5) * 10 / 11) for x in range(1, 6)]), sim)
    texto = texto_diagnostico(comp, diagnostico(comp))
    assert "5 medidas comparadas" in texto
    assert "no causas probadas" in texto


# ---------------------------------------------------------------------------
# la vista del Bode
# ---------------------------------------------------------------------------

def _bode():
    pts = tuple(NS(frequency_hz=f, db=y, wrapped_rad=None, unwrapped_rad=None)
                for f, y in _sim_db())
    return NS(points=pts, bandwidth_lo_hz=None, bandwidth_hi_hz=None,
              bandwidth_threshold_db=None)


@pytest.fixture
def bode(qtbot):
    from academic_core.ui.bode import BodePlot
    b = BodePlot()
    qtbot.addWidget(b)
    return b


def _csv(puntos, cab="f[Hz],H[dB]"):
    return cab + "\n" + "\n".join(f"{x},{y}" for x, y in puntos) + "\n"


def test_el_bode_importa_compara_y_diagnostica(bode):
    bode.fijar(_bode())
    with localcontext() as c:
        c.prec = 50
        delta = 20 * D("1.08").log10()
    assert bode.importar_texto(_csv([(f, y + delta) for f, y in _sim_db()[::4]]))
    nombres = [c.nombre for c in bode.grafica.curvas]
    assert "medida" in nombres
    medida = next(c for c in bode.grafica.curvas if c.nombre == "medida")
    assert medida.estilo == "puntos"
    assert bode.diagnostico[0].regla == "ganancia"
    assert "+8 %" in bode.etiqueta_medidas.text()
    assert "no causas probadas" in bode.etiqueta_medidas.text()


def test_el_bode_convierte_khz(bode):
    bode.fijar(_bode())
    puntos = [(f / 1000, y) for f, y in _sim_db()[::5]]
    assert bode.importar_texto(_csv(puntos, "f[kHz],H[dB]"))
    assert bode.medida.puntos[0][0] == _sim_db()[0][0]
    assert bode.diagnostico[0].regla == "concuerda"


@pytest.mark.parametrize("texto, mensaje", [
    ("t[s],v[V]\n1,2\n", "en dB"),
    ("f[rad/s],H[dB]\n1,2\n", "Hz, kHz o MHz"),
    ("f[Hz],H[dB]\n1,NaN\n", "no finito"),
])
def test_el_bode_rehusa_y_lo_dice(bode, texto, mensaje):
    bode.fijar(_bode())
    assert not bode.importar_texto(texto)
    assert bode.medida is None
    assert "medidas no importadas" in bode.etiqueta_medidas.text()
    assert mensaje in bode.etiqueta_medidas.text()
    assert "medida" not in [c.nombre for c in bode.grafica.curvas]


def test_medidas_antes_de_simular(bode):
    assert bode.importar_texto(_csv([(100, -1), (1000, -3)]))
    assert "medida" in [c.nombre for c in bode.grafica.curvas]
    assert "no hay simulación" in bode.etiqueta_medidas.text()
    bode.fijar(_bode())                              # llega la simulación
    assert "medidas comparadas" in bode.etiqueta_medidas.text()


def test_una_muesca_a_media_banda_no_es_un_polo():
    # caída no monótona (−6 dB en medio, −1 dB al final): la regla del polo
    # exige que la caída crezca con f; aquí no debe saltar
    sim = _sim_db()
    n = len(sim)
    med = _medida([(f, y - (6 if i == n // 2 else (1 if i == n - 1 else 0)))
                   for i, (f, y) in enumerate(sim)], yu="dB")
    (s,) = diagnostico(compara_medidas(med, sim, en_db=True, escala_log=True))
    assert s.regla != "polo"


def test_unidades_iguales_si_se_comparan():
    comp = compara_medidas(_medida([(1, 1)], yu="V"), [(D(0), D(0)), (D(2), D(2))],
                           unidad_simulada="V")
    assert len(comp.filas) == 1 and comp.unidad == "V"
