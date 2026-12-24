# SPDX-License-Identifier: MIT
"""MOS de vaciamiento (Vto ≤ 0) y MOS junto a diodos/BJT a tramos (2026-12-08).

Oráculos independientes del Newton del motor:

* fórmulas cerradas a mano (ley cuadrática de nivel 1 y malla con el diodo Vγ);
* diferencial: el OP no lineal con una F (BJT a tramos en activa) frente al MNA exacto de
  CI-1 en el mismo circuito lineal;
* ngspice (``external``, si está instalado): implementación independiente del nivel 1.

Mutaciones que estas pruebas matan: tomar ``|VTO|`` (el vaciamiento pasaría a acumulación:
el MOS quedaría en corte), perder el signo en el PMOS, aceptar un estado con un lazo de
fuentes de tensión, aceptar MOS en la característica afín.
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.mos_componente import componente_mos
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import genera_spice, parse_spice
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.tramos_bjt import (
    ModeloBJTTramos, caracteristica_bjt, intervalos_regiones, solve_piecewise_bjt,
)
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.mna.mosfet import extract_mosfet_params


def red(texto: str):
    c, info = parse_spice("* prueba\n" + texto)
    assert not info.ignoradas, info.ignoradas
    # los D y Q a tramos van sin .model a propósito; un M sin parámetros sería un error
    assert not any(a.startswith("M") and "sin parámetros del motor" in a for a in info.avisos), info.avisos
    return c


def d(ref, vg="0.7"):
    return ModeloDiodo(ref, kind="VGAMMA", vgamma=F(vg))


FUENTE_NMOS = ("V1 vdd 0 5\nR1 vdd d 1k\nM1 d 0 0 0 MD W=1u L=1u\n"
               ".model MD NMOS (LEVEL=1 KP=100u VTO=-1)\n")
FUENTE_PMOS = ("V1 vss 0 -5\nR1 d vss 1k\nM1 d 0 0 0 MD W=1u L=1u\n"
               ".model MD PMOS (LEVEL=1 KP=100u VTO=1)\n")


# --------------------------------------------------------------- importación -------- #
@pytest.mark.parametrize("modelo, vto", [("NMOS (LEVEL=1 KP=1m VTO=-1)", "-1"),
                                         ("PMOS (LEVEL=1 KP=1m VTO=1)", "-1"),
                                         ("PMOS (LEVEL=1 KP=1m VTO=-1)", "1"),
                                         ("NMOS (LEVEL=1 KP=1m VTO=1)", "1")])
def test_umbral_normalizado_a_la_polaridad(modelo, vto):
    c = red(f"V1 d 0 1\nM1 d d 0 0 MX\n.model MX {modelo}\n")
    m = next(x for x in c.components if x.ref == "M1")
    assert m.parameters["Vto"].to_base() == Decimal(vto)
    assert extract_mosfet_params(m).Vto == Decimal(vto)


def test_exportar_spice_conserva_el_signo():
    for texto in (FUENTE_NMOS, FUENTE_PMOS):
        c = red(texto)
        vuelta = parse_spice(genera_spice(c))[0]
        a = next(x for x in c.components if x.type == "M").parameters["Vto"].to_base()
        b = next(x for x in vuelta.components if x.type == "M").parameters["Vto"].to_base()
        assert a == b == Decimal(-1)


def test_ekv_admite_vaciamiento():
    from academic_core.domain.circuits.units import Quantity, Unit, parse_unit
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.math import make_context
    from academic_core.domain.circuits.mna.mosfet import mos_operating_point
    m = Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"}, parameters={
        "polarity": "NMOS", "Model": "EKV",
        "Kp": Quantity(Decimal("1e-4"), Unit("A/V2", "A", "", (-2, -4, 6, 3, 0, 0, 0), Decimal(1))),
        "Vto": Quantity(Decimal(-1), parse_unit("V")),
        "N": Quantity(Decimal("1.3"), Unit("1", "1", "", (0,) * 7, Decimal(1))),
        "Ut": Quantity(Decimal("0.025"), parse_unit("V"))})
    # Hasta el 2026-12-24 se rechazaba. Un umbral corrido y una puerta corrida lo mismo son el mismo transistor,
    # y en inversión fuerte sale la ley cuadrática Kp/(2N)·(VGS − Vto)².
    p, ctx = extract_mosfet_params(m), make_context(50)
    cero, d = Decimal(0), Decimal(3)
    aqui = mos_operating_point(d, cero, cero, cero, p, ctx)
    corrido = mos_operating_point(d, Decimal(2), cero, cero, replace(p, Vto=Decimal(1)), ctx)
    assert float(aqui[1]) == pytest.approx(1e-4 / (2 * 1.3), rel=1e-6)
    assert aqui[1] == corrido[1] and aqui[2:5] == corrido[2:5]
    m.parameters["Kp"] = Quantity(Decimal(0), m.parameters["Kp"].unit)
    with pytest.raises(InvalidCircuitError, match="EKV"):
        extract_mosfet_params(m)


def test_componente_mos_vaciamiento():
    # antes un NMOS con vt negativo se convertía en silencio en uno de acumulación
    with pytest.raises(EntradaInvalida, match="vaciamiento"):
        componente_mos("M1", "d", "g", "0", vt="-3 V", kp="1e-4 A/V^2")
    m = componente_mos("M1", "d", "g", "0", vt="-3 V", kp="1e-4 A/V^2", vaciamiento=True)
    assert m.parameters["Vto"].to_base() == Decimal(-3)
    p = componente_mos("M2", "d", "g", "0", polaridad="PMOS", vt="-1 V", kp="1e-4 A/V^2")
    assert p.parameters["Vto"].to_base() == Decimal(1)   # PMOS de acumulación: como antes


# ------------------------------------------------------- fórmulas cerradas -------- #
def test_fuente_de_corriente_nmos_vaciamiento():
    # VGS = 0 > Vto = −1: saturación con I_D = Kp/2·Vto² = 50 µA; V_D = 5 − 1k·50µ = 4.95 V
    s = solve_piecewise_bjt(red(FUENTE_NMOS), {})
    assert s.mos["M1"]["region"] == "saturation"
    assert abs(s.v("d") - F("4.95")) < F(1, 10**9)
    # tol. 1e-9 (antes 1e-24): el sustrato por defecto (IS=1e-14, fiel a ngspice
    # desde 2026-12-15) desplaza la corriente analitica ~1e-12 A
    assert abs(s.corriente("M1") - F(5, 10**5)) < F(1, 10**9)


def test_fuente_de_corriente_pmos_vaciamiento():
    s = solve_piecewise_bjt(red(FUENTE_PMOS), {})
    assert s.mos["M1"]["region"] == "saturation"
    assert abs(s.v("d") - F("-4.95")) < F(1, 10**9)


def test_mos_con_diodo_en_serie_contra_la_cuadratica():
    # I = (5 − 0.7 − v)/10k = Kp(4v − v²/2), Kp = 1 mA/V² → 5v² − 41v + 4.3 = 0
    c = red("V1 vdd 0 5\nV2 g 0 5\nR1 vdd a 10k\nD1 a d DG\nM1 d g 0 0 MN W=1u L=1u\n"
            ".model MN NMOS (LEVEL=1 KP=1m VTO=1)\n")
    s = solve_piecewise_bjt(c, {"D1": d("D1")})
    with localcontext() as ctx:                     # local: no tocar el contexto de otros tests
        ctx.prec = 50
        v = (Decimal(41) - Decimal(1595).sqrt()) / 10
    assert s.estados == {"D1": "ON"} and s.mos["M1"]["region"] == "triode"
    assert abs(s.v("d") - F(v)) < F(1, 10**9)
    assert abs(s.corriente("D1") - (F("4.3") - F(v)) / 10000) < F(1, 10**9)


def test_diodo_apagado_con_mos():
    c = red("V1 vdd 0 0.5\nV2 g 0 5\nR1 vdd a 10k\nD1 a d DG\nM1 d g 0 0 MN W=1u L=1u\n"
            ".model MN NMOS (LEVEL=1 KP=1m VTO=1)\n")
    s = solve_piecewise_bjt(c, {"D1": d("D1")})
    assert s.estados == {"D1": "OFF"}
    assert abs(s.v("a") - F("0.5")) < F(1, 10**9) and abs(s.v("d")) < F(1, 10**9)


def test_lazo_de_fuentes_se_refuta():
    # dos diodos en paralelo con Vγ distintos: ambos ON es una KVL contradictoria
    c = red("V1 vdd 0 5\nR1 vdd a 1k\nD1 a b DG\nD2 a b DG\nM1 b b 0 0 MN W=1u L=1u\n"
            ".model MN NMOS (LEVEL=1 KP=1m VTO=1)\n")
    s = solve_piecewise_bjt(c, {"D1": d("D1", "0.7"), "D2": d("D2", "0.9")})
    assert s.estados == {"D1": "ON", "D2": "OFF"}
    assert any("lazo de fuentes" in m for e, m in s.refutados if e == {"D1": "ON", "D2": "ON"})
    # con los dos OFF, b cuelga de un MOS en diodo en corte: cualquier V(b) entre 0 y Vt da
    # corriente de canal nula; sin embargo el sustrato por defecto (IS=1e-14, fiel a
    # ngspice desde 2026-12-15) le da camino y el estado se resuelve (sin_resolver vacio)
    assert [e for e, _m in s.sin_resolver] == []


# ------------------------------------------- diferencial: F en el OP no lineal -------- #
def test_bjt_activa_con_mos_coincide_con_el_mna_exacto():
    # el MOS en corte no aporta corriente: el circuito con y sin él es el mismo lineal
    base = ("V1 vcc 0 10\nV2 a 0 2\nR1 a b 100k\nR2 vcc c 1k\nQ1 c b 0 QP\n")
    con_mos = base + "M1 c 0 0 0 MN W=1u L=1u\n.model MN NMOS (LEVEL=1 KP=1m VTO=1)\n"
    q = {"Q1": ModeloBJTTramos("Q1", beta=100)}
    nl = solve_piecewise_bjt(red(con_mos), q)
    ex = solve_piecewise_bjt(red(base), q)
    assert nl.no_lineal and not ex.no_lineal
    assert nl.estados == ex.estados == {"Q1": "ACTIVA"}
    for nodo in ("b", "c"):
        assert abs(nl.v(nodo) - ex.v(nodo)) < F(1, 10**9)
    assert abs(nl.bjt["Q1"].ic - ex.bjt["Q1"].ic) < F(1, 10**24)


def test_op_no_lineal_verifica_la_f():
    c = red("V1 vdd 0 5\nR1 vdd d 10k\nM1 d g 0 0 MN W=1u L=1u\nV2 g 0 2\nR3 g2 g 1k\n"
            "V3 g2 0 3\nF1 vdd x V3 3\nR2 x 0 1k\n.model MN NMOS (LEVEL=1 KP=100u VTO=-1)\n")
    r = corre(c, Analisis("OP"))
    assert r.medidas["kcl_max"] < Decimal("1e-18") and abs(r.medidas["balance"]) < Decimal("1e-18")
    # la parte lineal de la F, frente al MNA exacto de CI-1 (sin el MOS)
    lineal = resolver_dc(red("V1 vdd 0 5\nV2 g 0 2\nR3 g2 g 1k\nV3 g2 0 3\nF1 vdd x V3 3\nR2 x 0 1k\n"))
    assert abs(F(dict(r.puntos)["x"]) - F(lineal.solucion.tensiones["x"])) < F(1, 10**30)


# ----------------------------------------------------------------- rechazos -------- #
def test_caracteristica_rechaza_mos():
    c = red("V1 vdd 0 5\nV2 g 0 5\nR1 vdd a 10k\nD1 a d DG\nM1 d g 0 0 MN W=1u L=1u\n"
            ".model MN NMOS (LEVEL=1 KP=1m VTO=1)\n")
    with pytest.raises(EntradaInvalida, match="afín"):
        caracteristica_bjt(c, {"D1": d("D1")}, "V2", "d", 0, 5)


# 2026-12-09: MOS que se pueden apartar (sus D/S/B solo tocan masa, nodos fijados por una
# fuente ideal a masa o nodos propios; su puerta no lleva corriente en DC)
RTL = "V1 vdd 0 5\nV2 vi 0 0\nR1 vi b 10k\nQ1 c b 0 QM\nR2 vdd c 1k\n"
CMOS = (".model MN NMOS (LEVEL=1 KP=50u VTO=1.5)\n"
        ".model MP PMOS (LEVEL=1 KP=50u VTO=-1.5)\n")


def _q():
    return {"Q1": ModeloBJTTramos("Q1", beta=50)}


def test_mos_apartables_misma_caracteristica_que_sin_ellos():
    sin = caracteristica_bjt(red(RTL), _q(), "V2", "c", 0, 5)
    # dos inversores CMOS en cascada colgando de c: la puerta del segundo va a un nodo propio
    con = caracteristica_bjt(red(RTL + "M1 o c 0 0 MN\nM2 o c vdd vdd MP\n"
                                 "M3 o2 o 0 0 MN\nM4 o2 o vdd vdd MP\n" + CMOS),
                             _q(), "V2", "c", 0, 5)
    assert con.tramos == sin.tramos and con.rupturas == sin.rupturas
    assert con.mos_apartados == ("M1", "M2", "M3", "M4") and sin.mos_apartados == ()
    assert len(con.contraste_mos) == len(con.tramos)
    # aquí el OP no lineal resuelve los tres puntos medios: los tres coinciden
    assert [c[2] for c in con.contraste_mos] == ["coincide"] * 3
    assert sin.contraste_mos == () and sin.sin_contrastar_mos == ()


def test_mos_no_apartables_se_rechazan():
    base = RTL + "M1 o c 0 0 MN\nM2 o c vdd vdd MP\n"
    # la salida es un nodo propio de los MOS
    with pytest.raises(EntradaInvalida, match="salida o es un nodo de los MOS"):
        caracteristica_bjt(red(base + CMOS), _q(), "V2", "o", 0, 5)
    # una R de carga en la salida del CMOS: sus D tocan un nodo que no es suyo
    with pytest.raises(EntradaInvalida, match="R3 en o"):
        caracteristica_bjt(red(base + "R3 o 0 10k\n" + CMOS), _q(), "V2", "c", 0, 5)
    # el drenador en el colector (nodo no fijado por una fuente): cambia el circuito
    with pytest.raises(EntradaInvalida, match="no se pueden apartar"):
        caracteristica_bjt(red(RTL + "M1 c vi 0 0 MN\n" + CMOS), _q(), "V2", "c", 0, 5)


# 2026-12-09: intervalos de la entrada con unas regiones (muestreo y bisección)
def test_intervalos_regiones_nmos_con_carga_formula_cerrada():
    # a mano: I_D = (KP/2)(Vi − 1)² y vo = 5 − RD·I_D; satura mientras vo ≥ Vi − 1, o sea
    # 0.5·u² + u − 5 ≤ 0 con u = Vi − 1 → Vi ≤ 1 + (−1 + √11) = √11; corte para Vi < 1
    c = red("V1 vdd 0 5\nV2 vi 0 0\nR1 vdd vo 10k\nM1 vo vi 0 0 MN\n"
            ".model MN NMOS (LEVEL=1 KP=100u VTO=1)\n")
    r = intervalos_regiones(c, {}, "V2", 0, 5, {"M1": "saturation"})
    (a, b), = r.intervalos
    assert abs(a - 1) <= r.tolerancia and abs(float(b) - 11 ** 0.5) <= 1e-9
    (cz, cs), = r.corchetes
    assert cz[0] <= 1 <= cz[1] and cs[0] <= 11 ** 0.5 <= cs[1]
    assert r.fronteras_anchas == ()
    t = intervalos_regiones(c, {}, "V2", 0, 5, {"M1": "triode"})
    (a, b), = t.intervalos
    assert abs(float(a) - 11 ** 0.5) <= 1e-9 and b == 5 and t.corchetes[0][1] == (5, 5)
    # en los puntos interiores, las regiones pedidas
    lo, hi = r.soluciones_interiores()[0]
    assert lo.mos["M1"]["region"] == hi.mos["M1"]["region"] == "saturation"


def test_intervalos_regiones_frente_a_caracteristica_exacta():
    # diferencial: con un BJT, la característica exacta da las rupturas; la bisección debe
    # encerrarlas en su corchete
    c = red("V1 vi 0 0\nV2 cc 0 5\nR1 vi b 10k\nR2 cc c 1k\nQ1 c b 0 QP\n")
    m = {"Q1": ModeloBJTTramos("Q1", beta=50)}
    car = caracteristica_bjt(c, m, "V1", "c", 0, 5)
    (ea, eb), = car.intervalos_con("Q1", "ACTIVA")
    r = intervalos_regiones(c, m, "V1", 0, 5, {"Q1": "ACTIVA"}, muestras=50)
    (ci, cs), = r.corchetes
    assert ci[0] <= ea <= ci[1] and cs[0] <= eb <= cs[1]
    assert ci[1] - ci[0] <= r.tolerancia and cs[1] - cs[0] <= r.tolerancia
    # pedido que nunca se cumple: ningún intervalo
    assert intervalos_regiones(c, m, "V1", 0, 0.5, {"Q1": "SATURACION"}, muestras=5).intervalos == ()


def test_intervalos_regiones_rechazos():
    c = red("V1 vdd 0 5\nV2 vi 0 0\nR1 vdd vo 10k\nM1 vo vi 0 0 MN\n"
            ".model MN NMOS (LEVEL=1 KP=100u VTO=1)\n")
    for args, kw in (((5, 0, {"M1": "saturation"}), {}), ((0, 5, {}), {}),
                     ((0, 5, {"M1": "activa"}), {}), ((0, 5, {"R1": "ON"}), {}),
                     ((0, 5, {"M1": "triode"}), {"muestras": 1}),
                     ((0, 5, {"M1": "triode"}), {"tolerancia": 0})):
        with pytest.raises(EntradaInvalida):
            intervalos_regiones(c, {}, "V2", *args, **kw)
    with pytest.raises(EntradaInvalida):
        intervalos_regiones(c, {}, "V9", 0, 5, {"M1": "triode"})


def test_mos_sin_parametros_se_rechaza():
    c, _ = parse_spice("* t\nV1 vdd 0 5\nR1 vdd d 1k\nM1 d d 0 0 MZ\n")
    with pytest.raises(EntradaInvalida, match="nivel 1"):
        solve_piecewise_bjt(c, {})


def test_sin_nada_no_lineal_se_rechaza():
    with pytest.raises(EntradaInvalida):
        solve_piecewise_bjt(red("V1 a 0 1\nR1 a 0 1k\n"), {})


# ------------------------------------------------------------ oráculo ngspice -------- #
ngspice = pytest.mark.skipif(shutil.which("ngspice_con") is None and shutil.which("ngspice") is None, reason="ngspice no está instalado")


def _ngspice_op(netlist: str, nodo: str) -> float:
    texto = ("* oraculo\n" + netlist + ".op\n.control\nrun\nprint v(" + nodo + ")\n.endc\n.end\n")
    _exe_ng = shutil.which("ngspice_con") or shutil.which("ngspice") or "ngspice"
    r = subprocess.run([_exe_ng, "-b"], input=texto, capture_output=True, text=True, timeout=60)
    linea = next(x for x in r.stdout.splitlines() if x.strip().startswith(f"v({nodo})"))
    return float(linea.split("=")[1])


@pytest.mark.external
@ngspice
@pytest.mark.parametrize("netlist, nodo", [
    (FUENTE_NMOS, "d"), (FUENTE_PMOS, "d"),
    # carga de vaciamiento con la puerta en la fuente (UMA-02, PHI > 0 porque ngspice lo exige)
    ("V1 vdd 0 5\nV2 vi 0 5\nM1 vo vi 0 0 MB W=100u L=100u\nM2 vdd vo vo vo MT W=100u L=100u\n"
     ".model MB NMOS (LEVEL=1 KP=9u VTO=1)\n.model MT NMOS (LEVEL=1 KP=12u VTO=-3)\n", "vo"),
    ("V1 vdd 0 5\nV2 vi 0 3\nM1 vo vi 0 0 MB W=100u L=100u\nM2 vdd vo vo vo MT W=100u L=100u\n"
     ".model MB NMOS (LEVEL=1 KP=10u VTO=1.5)\n.model MT NMOS (LEVEL=1 KP=20u VTO=-1.05)\n", "vo"),
])
def test_ngspice_independiente(netlist, nodo):
    s = solve_piecewise_bjt(red(netlist), {})
    assert abs(float(s.v(nodo)) - _ngspice_op(netlist, nodo)) < 1e-5
