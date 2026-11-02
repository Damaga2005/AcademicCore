# SPDX-License-Identifier: MIT
"""Los ocho «no verificado» de la matriz en la vista CI-9 (`application.ci9_lab`).

El gate GATE-CIRCUITS-LAB-MATRIZ-NO-VERIFICADOS dejó las calculadoras de
CI-AN-13, CI-RF-16/18/19, CI-PW-16/19/20 y CI-ME-08 solo en el dominio. Aquí
se comprueba lo que añade la capa de aplicación, con oráculos que no pasan
por el dominio:

- el lector de complejos (a+bj y módulo∠grados) frente a `cmath`;
- RF-18/19: K, µ, G_T, G_A, G_P y los círculos recalculados con `cmath`
  desde las fórmulas de libro (Pozar §11/§12), sin `rf.margins`;
- RF-16: veredictos de los canónicos conocidos y un acoplador con
  C, D, I calculadas a mano; la comprobación de «no pasiva» falla cerrada
  cuando solo un menor de orden 2 es negativo;
- PW-20: ISC y VOC por `mpmath.findroot` sobre la ecuación implícita y el
  dimensionado por búsqueda entera exhaustiva;
- ME-08: el puente de 1/4 a 3 hilos con `Fraction`;
- PW-16 y PW-19: valores de la ficha a mano y el pico periódico por
  superposición explícita de 60 000 pulsos en `mpmath`;
- CI-AN-13: la vista devuelve lo mismo que la función del dominio (cableado;
  el oráculo de la fórmula está en `test_circuits_cierre_no_verificados_oraculos.py`).
"""

from __future__ import annotations

import cmath
import math
import os
from decimal import Decimal
from fractions import Fraction

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.application.ci9_lab import CALCULOS, _complejo, calcula  # noqa: E402

NUEVAS = ("gbw_etapa", "multipuerto", "rf_ganancias", "transformador_nucleo", "red_termica",
          "fotovoltaico", "fv_dimensionado", "galgas")


def _defectos(clave: str) -> dict:
    return {k: v for k, _e, v in CALCULOS[clave][2]}


def _filas(vista) -> dict:
    return dict(vista.filas)


def _polar(mod: float, grados: float) -> complex:
    return cmath.rect(mod, math.radians(grados))


# -- inventario y lector de complejos ---------------------------------------

def test_las_ocho_estan_en_la_vista_y_resuelven_con_sus_defectos():
    for clave in NUEVAS:
        assert clave in CALCULOS
        vista = calcula(clave, _defectos(clave))
        assert vista.estado == "SOLVED", (clave, vista.motivo)
        assert vista.ok, (clave, vista.verificacion)


@pytest.mark.parametrize("texto, esperado", [
    ("0.5-0.2j", 0.5 - 0.2j), ("-j", -1j), ("j", 1j), ("+2i", 2j), ("1e-3+2e-3j", 0.001 + 0.002j),
    ("-2.5E-2-1e+1j", -0.025 - 10j), ("3", 3), ("0,5 + 0,25j", 0.5 + 0.25j),
    ("0.72∠-116", _polar(0.72, -116)), ("0.72@90", _polar(0.72, 90)), ("1∠180", -1),
])
def test_lector_de_complejos_frente_a_cmath(texto, esperado):
    z = _complejo(texto, "x")
    assert complex(float(z.re), float(z.im)) == pytest.approx(esperado, abs=1e-15)


def test_angulo_recto_sin_el_resto_de_28_cifras():
    # Con el contexto por defecto, cos(90°) dejaba ~2.6e-28 en la parte real.
    assert abs(_complejo("0.72∠90", "x").re) < Decimal("1e-45")


@pytest.mark.parametrize("texto", ["", "1x", "abc", "1∠", "-1∠30", "inf", "nan+1j"])
def test_lector_de_complejos_rechaza(texto):
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    with pytest.raises(EntradaInvalida):
        _complejo(texto, "x")


# -- CI-RF-18/19 -------------------------------------------------------------

def _rf_libro(s11, s12, s21, s22, gs, gl):
    """Fórmulas de libro en complejo de doble precisión (sin `rf.margins`)."""
    d = s11 * s22 - s12 * s21
    k = (1 - abs(s11) ** 2 - abs(s22) ** 2 + abs(d) ** 2) / (2 * abs(s12 * s21))
    mu = (1 - abs(s11) ** 2) / (abs(s22 - d * s11.conjugate()) + abs(s12 * s21))
    gin = s11 + s12 * s21 * gl / (1 - s22 * gl)
    gout = s22 + s12 * s21 * gs / (1 - s11 * gs)
    gt = (abs(s21) ** 2 * (1 - abs(gs) ** 2) * (1 - abs(gl) ** 2)
          / (abs(1 - gs * gin) ** 2 * abs(1 - s22 * gl) ** 2))
    ga = abs(s21) ** 2 * (1 - abs(gs) ** 2) / (abs(1 - s11 * gs) ** 2 * (1 - abs(gout) ** 2))
    gp = abs(s21) ** 2 * (1 - abs(gl) ** 2) / (abs(1 - s22 * gl) ** 2 * (1 - abs(gin) ** 2))
    cl = (s22 - d * s11.conjugate()).conjugate() / (abs(s22) ** 2 - abs(d) ** 2)
    rl = abs(s12 * s21) / abs(abs(s22) ** 2 - abs(d) ** 2)
    return {"K": k, "mu": mu, "GT": gt, "GA": ga, "GP": gp, "CL": cl, "rL": rl}


def test_rf_ganancias_frente_a_las_formulas_de_libro():
    c = _defectos("rf_ganancias")
    vista = calcula("rf_ganancias", c)
    f = _filas(vista)
    ref = _rf_libro(_polar(0.72, -116), _polar(0.03, 57), _polar(2.60, 76), _polar(0.73, -54),
                    _polar(0.5, 120), _polar(0.4, 60))
    assert float(f["K de Rollett"]) == pytest.approx(ref["K"], rel=1e-8)
    assert float(f["µ"]) == pytest.approx(ref["mu"], rel=1e-8)
    for clave, fila in (("GT", "G_T"), ("GA", "G_A"), ("GP", "G_P")):
        assert float(f[fila]) == pytest.approx(ref[clave], rel=1e-8), clave
    # Pozar, ejemplo 12.3 (mismo transistor): K = 1,195 y |Δ| = 0,488
    assert float(f["K de Rollett"]) == pytest.approx(1.195, abs=5e-4)
    assert "|·| = 0.48752" in f["Δ"]
    # centro y radio del círculo de carga, y el lado estable: µ > 1 ⇒ el origen es estable
    texto = f["Círculo de estabilidad de carga"]
    assert f"radio {ref['rL']:.6f}"[:12] in texto and "estable fuera" in texto
    assert f"{ref['CL'].real:.9f}"[:10] in texto


def test_rf_ganancias_inestable_y_terminacion_activa():
    # potencialmente inestable: K < 1, el círculo de carga corta el disco
    vista = calcula("rf_ganancias", {"s11": "0.9∠-60", "s12": "0.1∠30", "s21": "5∠90",
                                     "s22": "0.9∠-40", "gs": "0", "gl": "0"})
    f = _filas(vista)
    assert vista.estado == "SOLVED" and vista.ok
    assert float(f["K de Rollett"]) < 1 and f["Incondicionalmente estable (µ > 1)"] == "no"
    # |Γs| = 1 no es una terminación pasiva
    assert calcula("rf_ganancias", {**_defectos("rf_ganancias"), "gs": "1"}).estado == "INVALID_INPUT"
    # unilateral: los círculos no existen y el dominio lo dice
    v = calcula("rf_ganancias", {"s11": "0.5", "s12": "0", "s21": "2", "s22": "0.3",
                                 "gs": "0", "gl": "0"})
    assert v.estado == "INVALID_INPUT" and "S12" in v.motivo


# -- CI-RF-16 ---------------------------------------------------------------

@pytest.mark.parametrize("canonico, reciproca, sin_perdidas, adaptada", [
    ("branch_line", "sí", "sí", "sí"), ("rat_race", "sí", "sí", "sí"),
    ("wilkinson", "sí", "no", "sí"), ("circulador", "no", "sí", "sí"),
])
def test_multipuerto_canonicos(canonico, reciproca, sin_perdidas, adaptada):
    vista = calcula("multipuerto", {"canonico": canonico})
    f = _filas(vista)
    assert vista.ok, vista.verificacion
    assert f["Recíproca"].startswith(reciproca)
    assert f["Sin pérdidas"].startswith(sin_perdidas)
    assert f["Adaptada"].startswith(adaptada)
    assert f["Pasiva"].startswith("sí")
    if canonico == "wilkinson":  # el teorema del 3 puertos sale como comprobación y aviso
        assert any("3 puertos" in t for t, _ok, _d in vista.verificacion)
        assert vista.avisos and "cannot be lossless" in vista.avisos[0]


def test_multipuerto_acoplador_con_c_d_i_a_mano():
    m = ("0, 0.5∠-90, 0.5∠0, 0.1; 0.5∠-90, 0, 0.1, 0.5∠0; "
         "0.5∠0, 0.1, 0, 0.5∠-90; 0.1, 0.5∠0, 0.5∠-90, 0")
    vista = calcula("multipuerto", {"canonico": "", "matriz": m})
    f = _filas(vista)
    assert vista.ok
    assert float(f["Acoplamiento C (dB)"]) == pytest.approx(-20 * math.log10(0.5), abs=1e-4)
    assert float(f["Aislamiento I (dB)"]) == pytest.approx(20.0, abs=1e-9)
    assert float(f["Directividad D (dB, signo de Pozar)"]) == pytest.approx(
        20 * math.log10(0.5 / 0.1), abs=1e-4)
    assert f["Pasiva"].startswith("sí") and f["Sin pérdidas"].startswith("no")


def test_multipuerto_no_pasiva_falla_cerrada_sin_segundo_camino():
    # columna con Σ|S|² = 4 > 1: la no pasividad se confirma por un menor de orden 1
    v = calcula("multipuerto", {"canonico": "", "matriz": "0, 2; 2, 0"})
    assert _filas(v)["Pasiva"].startswith("no") and v.ok
    # columnas de 0,65 pero det(I − SᴴS) < 0: solo un menor de orden 2 lo ve
    v = calcula("multipuerto", {"canonico": "", "matriz": "0.8, 0.8; 0.1, 0.1"})
    s = [[0.8, 0.8], [0.1, 0.1]]
    h = [[(1 if i == j else 0) - sum(s[k][i] * s[k][j] for k in range(2)) for j in range(2)]
         for i in range(2)]
    assert h[0][0] > 0 and h[1][1] > 0 and h[0][0] * h[1][1] - h[0][1] * h[1][0] < 0
    assert _filas(v)["Pasiva"].startswith("no")
    assert not v.ok and "sin segundo camino" in v.verificacion[0][2]


@pytest.mark.parametrize("campos", [
    {"canonico": "foo"}, {"canonico": "", "matriz": ""}, {"canonico": "", "matriz": "0, 1; 1"},
    {"canonico": "", "matriz": "0, 1x; 1, 0"}, {"canonico": "branch_line", "tolerancia": "-1"},
    {"canonico": "", "matriz": ";".join([",".join(["0"] * 9)] * 9)},  # N = 9 > MAX_PORTS
])
def test_multipuerto_entradas_malas(campos):
    v = calcula("multipuerto", campos)
    assert v.estado == "INVALID_INPUT" and v.motivo


# -- CI-PW-20 ---------------------------------------------------------------

def test_fotovoltaico_isc_voc_frente_a_findroot():
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 40
    vista = calcula("fotovoltaico", _defectos("fotovoltaico"))
    f = _filas(vista)
    k, q = mp.mpf("1.380649e-23"), mp.mpf("1.602176634e-19")
    a = 60 * mp.mpf("1.2") * k * 300 / q
    iph, i0, rs, rsh = mp.mpf("8.5"), mp.mpf("5e-9"), mp.mpf("0.3"), mp.mpf(300)

    def g(v, i):
        x = v + i * rs
        return iph - i0 * (mp.e ** (x / a) - 1) - x / rsh - i

    isc = mp.findroot(lambda i: g(0, i), iph)
    voc = mp.findroot(lambda v: g(v, 0), a * mp.log(iph / i0))
    assert float(f["ISC"].split()[0]) == pytest.approx(float(isc), rel=1e-11)
    assert float(f["VOC"].split()[0]) == pytest.approx(float(voc), rel=1e-11)
    # MPP: P(V) por findroot de I en cada V, máximo por búsqueda dorada
    p = lambda v: v * mp.findroot(lambda i: g(v, i), iph)  # noqa: E731
    lo, hi = mp.mpf(25), mp.mpf(36)
    r = (mp.sqrt(5) - 1) / 2
    for _ in range(120):
        m1, m2 = hi - r * (hi - lo), lo + r * (hi - lo)
        lo, hi = (lo, m2) if p(m1) > p(m2) else (m1, hi)
    assert float(f["V_mpp"].split()[0]) == pytest.approx(float((lo + hi) / 2), rel=1e-9)
    # la vista enseña 12 cifras significativas
    assert float(f["P_mpp"].split()[0]) == pytest.approx(float(p((lo + hi) / 2)), rel=5e-12)


def test_fv_dimensionado_frente_a_busqueda_entera():
    c = _defectos("fv_dimensionado")
    f = _filas(calcula("fv_dimensionado", c))
    e, pm, hsp, eta = (Fraction(c[k]) for k in ("energia", "p_modulo", "hsp", "rendimiento"))
    aut, dod, vb, cb = (Fraction(c[k]) for k in ("autonomia", "dod", "v_bateria", "c_bateria"))
    modulos = next(n for n in range(1, 1000) if n * pm * hsp * eta >= e)
    baterias = next(n for n in range(1, 1000) if n * cb >= e * aut / (vb * dod))
    assert int(f["Módulos"]) == modulos and int(f["Baterías en paralelo"]) == baterias
    assert calcula("fv_dimensionado", {**c, "rendimiento": "1.2"}).estado == "INVALID_INPUT"


# -- CI-ME-08, CI-PW-16, CI-PW-19, CI-AN-13 ---------------------------------

def _cerca(obtenido: Fraction, esperado: Fraction, rel: Fraction) -> bool:
    """|a - b| <= rel * |b| en aritmética exacta.

    Sustituye a ``pytest.approx(..., rel=Fraction(...))``, que ``pytest`` 9.2.0 rechaza
    (``rel`` debe ser ``float``/``int``); la tolerancia es la misma, sin pasar por ``float``.
    """
    return abs(obtenido - esperado) <= rel * abs(esperado)


def test_galgas_tres_hilos_con_fraction():
    c = _defectos("galgas")
    f = _filas(calcula("galgas", c))
    vs, r, gf, eps, rh = Fraction(10), Fraction(350), Fraction("2.1"), Fraction("1e-3"), Fraction("0.5")
    galga = r * (1 + gf * eps) + rh      # brazo de la galga con su hilo
    vecino = r + rh                       # el otro hilo, en el brazo adyacente
    vo = vs * galga / (vecino + galga) - vs / 2
    assert _cerca(Fraction(f["Vo"]), vo, Fraction(1, 10 ** 25))
    assert Fraction(f["Vo_sin_deformacion"]) == 0     # a 3 hilos se compensa
    dos = _filas(calcula("galgas", {**c, "hilos": "2"}))
    # la vista pasa el Fraction a Decimal de 28 cifras
    assert _cerca(Fraction(dos["Vo_sin_deformacion"]),
                  vs * (r + 2 * rh) / (2 * r + 2 * rh) - vs / 2, Fraction(1, 10 ** 25))
    assert calcula("galgas", {**c, "configuracion": "1/2"}).estado == "INVALID_INPUT"
    assert calcula("galgas", {**c, "hilos": "4"}).estado == "INVALID_INPUT"


def test_transformador_valores_de_la_ficha():
    f = _filas(calcula("transformador_nucleo", _defectos("transformador_nucleo")))
    assert Decimal(f["Vrms"]) == 4 * Decimal(50_000) * 18 * Decimal("1.25e-4") * Decimal("0.2")
    assert int(f["N_min"]) == math.ceil(48 / (4 * 50_000 * 1.25e-4 * 0.2))
    assert Decimal(f["Lm_nucleo"]) == Decimal("2.5e-6") * 18 * 18
    assert float(f["k_acoplo"]) == pytest.approx(math.sqrt(1 - 16 / 810), rel=1e-14)
    seno = _filas(calcula("transformador_nucleo", {**_defectos("transformador_nucleo"), "forma": "seno"}))
    assert float(seno["k_forma"]) == pytest.approx(math.pi * math.sqrt(2), rel=1e-15)


def test_red_termica_pico_por_superposicion_de_pulsos():
    mp = pytest.importorskip("mpmath")
    mp.mp.dps = 40
    f = _filas(calcula("red_termica", _defectos("red_termica")))
    assert Decimal(f["Tj"]) == 40 + 20 * Decimal(3)
    assert _cerca(Fraction(f["Pmax"]), Fraction(110, 3), Fraction(1, 10 ** 40))
    # el pico al final del pulso m = 0 es la suma de las respuestas de todos los
    # pulsos anteriores (sin la fórmula geométrica cerrada)
    tp, periodo, p = mp.mpf("0.01"), mp.mpf("0.05"), 20
    pico = mp.mpf(0)
    for ri, tau in ((mp.mpf("0.3"), mp.mpf("0.001")), (mp.mpf("0.5"), mp.mpf("0.02")), (mp.mpf("2.2"), 30)):
        uno = 1 - mp.e ** (-tp / tau)
        pico += ri * uno * mp.fsum(mp.e ** (-m * periodo / tau) for m in range(60_000))
    assert float(f["Tj_pico"]) == pytest.approx(float(40 + p * pico), rel=1e-15)


def test_gbw_vista_igual_al_dominio():
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_gbw_etapa
    c = _defectos("gbw_etapa")
    vista = calcula("gbw_etapa", c)
    r = calc_gbw_etapa(c["gm"], c["rpi"], c["cpi"], c["cmu"], c["rs"], c["rl"])
    assert Decimal(_filas(vista)["GBW"]) == r.valor["GBW"]
    assert calcula("gbw_etapa", {**c, "rs": "0"}).estado == "INVALID_INPUT"


def test_el_panel_ensena_una_vista_nueva(qtbot):
    from academic_core.ui.ci9_lab import CalculoPanel
    panel = CalculoPanel()
    qtbot.addWidget(panel)
    vista = calcula("rf_ganancias", _defectos("rf_ganancias"))
    panel.fijar(vista)
    assert panel.tabla.rowCount() == len(vista.filas)
    assert all(panel.chequeos.item(i, 1).text() == "sí" for i in range(panel.chequeos.rowCount()))
