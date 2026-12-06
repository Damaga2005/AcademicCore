"""CI-DEV-18: recortadores y sujetadores con diodos.

Oráculos independientes de ``recortadores.py``: la función de transferencia escrita a
mano en ``float``, un barrido numérico de la senoide con ``numpy`` y una simulación del
sujetador muestra a muestra. Además fija las **regresiones de dos defectos del motor**
que el recortador destapó:

1. ``metodo_nodal`` fallaba con ``KeyError`` ante una cadena de fuentes de tensión
   (masa → V → nudo → V → nudo) cuando quedaba algún nudo libre.
2. ``tramos.solve_piecewise`` declaraba «ningún estado cuadra» con varios diodos todos
   cortados, porque al mirar uno dejaba los otros diodos en el análisis de Thevenin.
"""

from __future__ import annotations

import math
import time
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import recortadores as R
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, solve_piecewise
from academic_core.domain.circuits.units import parse_quantity as Q

np = pytest.importorskip("numpy")
D = Decimal


def _tf(vin, lp, ln, r, rd):
    k = rd / (r + rd)
    if lp is not None and vin > lp:
        return lp + (vin - lp) * k
    if ln is not None and vin < ln:
        return ln + (vin - ln) * k
    return vin


# ---------------------------------------------------------------------------
# Recortadores
# ---------------------------------------------------------------------------

class TestRecortador:
    def test_positivo_ideal_a_mano(self):
        r = R.calc_recortador("positivo", "2 V", "0.7 V", "1 kohm", "0 ohm",
                              ["-3 V", "0 V", "2.7 V", "5 V"], "5 V")
        assert r.valor["umbral_pos"] == D("2.7") and r.valor["umbral_neg"] is None
        assert [float(v) for _, v in r.valor["valores"]] == [-3.0, 0.0, 2.7, 2.7]
        assert r.sello.ok

    def test_negativo(self):
        r = R.calc_recortador("negativo", "-1 V", "0.7 V", "1 kohm", "0 ohm",
                              ["-5 V", "-1.7 V", "0 V"], "3 V")
        assert r.valor["umbral_neg"] == D("-1.7")
        assert [float(v) for _, v in r.valor["valores"]] == [-1.7, -1.7, 0.0]

    @pytest.mark.parametrize("rd", ["0 ohm", "20 ohm", "100 ohm"])
    def test_doble_contra_funcion_a_mano(self, rd):
        r = R.calc_recortador("doble", "2 V", "0.7 V", "1 kohm", rd,
                              [f"{v} V" for v in (-8, -3, -2.7, -1, 0, 1, 2.7, 3, 8)],
                              "6 V", vref_neg="-2 V")
        rdv = float(D(rd.split()[0]))
        for vin, vo in r.valor["valores"]:
            assert abs(float(vo) - _tf(float(vin), 2.7, -2.7, 1000.0, rdv)) < 1e-12
        assert r.sello.ok

    def test_fraccion_recortada_contra_barrido_numpy(self):
        r = R.calc_recortador("positivo", "2 V", "0.7 V", "1 kohm", "0 ohm", [], "5 V")
        t = np.linspace(0, 2 * np.pi, 400001)
        esperado = np.mean(5 * np.sin(t[:-1]) > 2.7)
        assert abs(float(r.valor["fraccion_recortada"]) - esperado) < 2e-5
        assert abs(float(r.valor["Vo_max"]) - 2.7) < 1e-12
        assert abs(float(r.valor["Vo_min"]) + 5) < 1e-12

    def test_doble_suma_las_dos_fracciones(self):
        r = R.calc_recortador("doble", "2 V", "0.7 V", "1 kohm", "0 ohm", [], "5 V", vref_neg="-2 V")
        t = np.linspace(0, 2 * np.pi, 400001)[:-1]
        esperado = np.mean((5 * np.sin(t) > 2.7) | (5 * np.sin(t) < -2.7))
        assert abs(float(r.valor["fraccion_recortada"]) - esperado) < 2e-5

    def test_si_vp_no_alcanza_el_umbral_no_se_recorta(self):
        r = R.calc_recortador("positivo", "2 V", "0.7 V", "1 kohm", "0 ohm", [], "2 V")
        assert r.valor["fraccion_recortada"] == 0
        assert r.valor["Vo_max"] == 2

    def test_vp_muy_pequeno_con_umbral_negativo_recorta_todo(self):
        # umbral positivo por debajo de −Vp: toda la senoide lo supera
        r = R.calc_recortador("positivo", "-5 V", "0.7 V", "1 kohm", "0 ohm", [], "2 V")
        assert r.valor["fraccion_recortada"] == 1

    def test_diodo_ideal_umbral_igual_a_la_referencia(self):
        r = R.calc_recortador("positivo", "1 V", "0 V", "1 kohm", "0 ohm", ["3 V"], "3 V")
        assert r.valor["umbral_pos"] == 1 and float(r.valor["valores"][0][1]) == 1.0
        assert r.sello.ok

    def test_la_traza_explica_el_umbral(self):
        r = R.calc_recortador("positivo", "2 V", "0.7 V", "1 kohm", "0 ohm", ["5 V"])
        assert "V_γ" in r.traza.texto() and r.traza.explica_el_metodo

    @pytest.mark.parametrize("args,kw", [
        (("redondo",), {}), (("doble",), {}),                                   # tipo / falta vref_neg
        (("positivo", "2 V", "-0.1 V"), {}), (("positivo", "2 V", "0.7 V", "0 ohm"), {}),
        (("positivo", "2 V", "0.7 V", "1 kohm", "-1 ohm"), {}),
        (("positivo", "2 V", "0.7 V", "1 kohm", "0 ohm", [], "0 V"), {}),
        (("doble", "-5 V"), {"vref_neg": "5 V"}),                                # umbrales cruzados
    ])
    def test_invalidas(self, args, kw):
        with pytest.raises(EntradaInvalida):
            R.calc_recortador(*args, **kw)


# ---------------------------------------------------------------------------
# Sujetadores
# ---------------------------------------------------------------------------

def _simula(tipo, vp, vg, vref, periodos=4, n=2000):
    carga, nivel = 0.0, (vref - vg if tipo == "negativo" else vref + vg)
    salidas = []
    for k in range(periodos * n):
        x = vp * math.sin(2 * math.pi * k / n)
        y = x + carga
        if tipo == "negativo" and y < nivel:
            carga += nivel - y
            y = nivel
        elif tipo == "positivo" and y > nivel:
            carga -= y - nivel
            y = nivel
        if k >= (periodos - 1) * n:
            salidas.append(y)
    return carga, min(salidas), max(salidas)


class TestSujetador:
    def test_negativo_a_mano(self):
        r = R.calc_sujetador("negativo", "5 V")
        assert (r.valor["Vc"], r.valor["Vo_min"], r.valor["Vo_max"]) == (D("4.3"), D("-0.7"), D("9.3"))
        assert r.sello.ok

    def test_positivo_con_referencia(self):
        r = R.calc_sujetador("positivo", "5 V", "0.7 V", "1 V")
        assert (r.valor["Vc"], r.valor["Vo_max"], r.valor["Vo_min"]) == (D("-3.3"), D("1.7"), D("-8.3"))

    @pytest.mark.parametrize("tipo", ["negativo", "positivo"])
    @pytest.mark.parametrize("vp,vg,vref", [(5, 0.7, 0), (2, 0.0, 0), (10, 0.7, 3), (3, 0.3, -2)])
    def test_contra_simulacion_independiente(self, tipo, vp, vg, vref):
        r = R.calc_sujetador(tipo, f"{vp} V", f"{vg} V", f"{vref} V")
        carga, vmin, vmax = _simula(tipo, vp, vg, vref)
        assert abs(float(r.valor["Vc"]) - carga) < 1e-2          # el muestreo discreto no toca el pico
        assert abs(float(r.valor["Vo_min"]) - vmin) < 1e-2
        assert abs(float(r.valor["Vo_max"]) - vmax) < 1e-2

    def test_la_excursion_pico_a_pico_se_conserva(self):
        for tipo in ("negativo", "positivo"):
            r = R.calc_sujetador(tipo, "4 V", "0.7 V", "1 V")
            assert r.valor["Vo_max"] - r.valor["Vo_min"] == 8

    @pytest.mark.parametrize("args", [("raro", "5 V"), ("negativo", "0 V"), ("negativo", "5 V", "-1 V")])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            R.calc_sujetador(*args)


# ---------------------------------------------------------------------------
# Regresiones de los dos defectos del motor
# ---------------------------------------------------------------------------

def _cadena_de_fuentes():
    """masa –V3(−2 V)– n –V4(0,7 V)– m –R– out –R– masa, y V1 sobre otro nudo libre."""
    c = Circuit("cadena")
    c.add(Component("V3", "V", Q("-2 V"), {"+": "n", "-": "0"}))
    c.add(Component("V4", "V", Q("0.7 V"), {"+": "n", "-": "m"}))
    c.add(Component("R1", "R", Q("1 kohm"), {"1": "m", "2": "out"}))
    c.add(Component("R2", "R", Q("1 kohm"), {"1": "out", "2": "0"}))
    return c


class TestRegresionesDelMotor:
    def test_nodal_con_cadena_de_fuentes_de_tension(self):
        # V(n) = −2; V(m) = V(n) − 0,7 = −2,7; divisor 1k/1k hacia masa: V(out) = −1,35
        inf = resolver_dc(_cadena_de_fuentes())
        t = inf.solucion.tensiones
        assert t["n"] == Fraction(-2) and t["m"] == Fraction(-27, 10) and t["out"] == Fraction(-135, 100)
        assert inf.sello.ok

    def test_nodal_explicitamente_con_la_cadena(self):
        from academic_core.domain.circuits.circuits import metodo_nodal
        from academic_core.domain.circuits.circuits.pasos import Traza
        from academic_core.domain.circuits.circuits.perfil import clasifica
        c = _cadena_de_fuentes()
        sol = metodo_nodal.ejecuta(c, clasifica(c), Traza(), metodo="NODAL")
        assert sol.tensiones["out"] == Fraction(-135, 100)

    def test_dos_diodos_cortados_a_la_vez(self):
        c = R._circuito("doble", D(0), D(2), D(-2), D(1000))
        modelos = {"D1": ModeloDiodo("D1", "VGAMMA", Fraction(7, 10), Fraction(0)),
                   "D2": ModeloDiodo("D2", "VGAMMA", Fraction(7, 10), Fraction(0))}
        sol = solve_piecewise(c, modelos)
        assert sol.estados == {"D1": "OFF", "D2": "OFF"}
        assert sol.solucion.tension("out") == 0

    def test_dos_diodos_cortados_con_resistencia_serie(self):
        c = R._circuito("doble", D(1), D(2), D(-2), D(1000))
        modelos = {r: ModeloDiodo(r, "VGAMMA_RS", Fraction(7, 10), Fraction(50)) for r in ("D1", "D2")}
        sol = solve_piecewise(c, modelos)
        assert sol.estados == {"D1": "OFF", "D2": "OFF"} and sol.solucion.tension("out") == 1

    def test_negativo_conduciendo_con_resistencia_serie(self):
        # antes: ningún estado cuadraba. V_o = −2,7 + (−6 + 2,7)·50/1050
        c = R._circuito("negativo", D(-6), D(2), D(-2), D(1000))
        sol = solve_piecewise(c, {"D2": ModeloDiodo("D2", "VGAMMA_RS", Fraction(7, 10), Fraction(50))})
        assert sol.estados == {"D2": "ON"}
        assert float(sol.solucion.tension("out")) == pytest.approx(-2.7 + (-6 + 2.7) * 50 / 1050)

    def test_un_diodo_encendido_y_otro_cortado_sigue_funcionando(self):
        c = R._circuito("doble", D(6), D(2), D(-2), D(1000))
        modelos = {"D1": ModeloDiodo("D1", "VGAMMA", Fraction(7, 10), Fraction(0)),
                   "D2": ModeloDiodo("D2", "VGAMMA", Fraction(7, 10), Fraction(0))}
        sol = solve_piecewise(c, modelos)
        assert sol.estados == {"D1": "ON", "D2": "OFF"} and sol.solucion.tension("out") == Fraction(27, 10)


@pytest.mark.perf
def test_el_sujetador_baja_de_50_ms():
    """F13 (§19.3): la simulación tabula 400 senos en vez de repetir 1200 a 50 cifras.

    El 2026-12-02, con el seno recalculado en cada una de las 1200 muestras, la peor
    entrada de las pruebas tardaba 55 ms en el equipo de referencia; ahora 23,6 ms.
    Se toma el mejor de 3.
    """
    mejor = float("inf")
    for _ in range(3):
        t0 = time.perf_counter()
        R.calc_sujetador("negativo", "4 V", "0.7 V", "1 V")
        mejor = min(mejor, time.perf_counter() - t0)
    assert mejor < 0.050, mejor
