# SPDX-License-Identifier: MIT
"""CI-6 §8.13 (2026-12-02): la línea de transmisión `Z` fuera del motor rápido.

Antes la línea solo la simulaba el motor rápido, en TRAN (sin pérdidas) y AC.
Ahora:

- **CA exacta** (`ac.problem`): sello nativo de su ABCD a ω (sin y con
  pérdidas), también en θ = kπ, donde el equivalente en π degeneraba;
- **continua** (OP, DC, SENS, WORST, MC, PARAM): su equivalente exacto en ω = 0
  (`circuits.lineas.en_continua`: transformador 1:1 o π de resistencias);
- **transitorio exacto** (`sim_transitorio._Branin`): Branin con fuentes PWL de
  la historia, con cualquier método y con cargas **no lineales**;
- **TF** (ganancia, Rin, Rout exactas en continua; H(s) trascendente) y
  **ruido** (la línea con pérdidas, por Twiss);
- **longitud eléctrica** NL a la frecuencia F (TD = NL/F, como SPICE).

Oráculos (otros caminos que el código probado):

- el **diagrama de rebotes** en forma cerrada (terminaciones resistivas);
- la **W de Lambert** (mpmath, 40 cifras) para una carga de diodo: con la fuente
  adaptada, la carga ve 2·V_inc detrás de Z0 y la onda reflejada vuelve entera;
- la **ABCD en forma cerrada** en coma flotante (cmath), en alterna y continua;
- el **teorema de Nyquist**: el ruido de toda la red pasiva a temperatura T
  vista desde un nodo es 4kT·Re(Z) (para el ruido de la línea con pérdidas);
- el **motor rápido** (otro código, coma flotante) donde los dos valen.
"""

from __future__ import annotations

import cmath
import math
import sys
from decimal import Decimal as D
from pathlib import Path

import mpmath as mp
import pytest

from academic_core.domain.circuits.ac.response import (
    Endpoint, ResponseDefinition, frequency_response,
)
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_transitorio as ST
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.filtros_mna_s import MnaS
from academic_core.domain.circuits.circuits.ruido_circuito import BOLTZMANN, analiza_ruido
from academic_core.domain.circuits.circuits.sim_control import Control, SimulacionCancelada
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.mna.linea import parametros
from academic_core.domain.circuits.units import parse_quantity as q

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_ci6_linea_ideal import linea, rebotes  # noqa: E402

Z0, TD = 50.0, 5e-9


def _z(ref="Z1", a="a", ra="0", b="b", rb="0", **extra):
    p = {"Z0": q("50 ohm"), "TD": q("5 ns")}
    p.update({k: q(v) for k, v in extra.items()})
    if "NL" in extra or "F" in extra:
        p.pop("TD")
    return Component(ref, "Z", None, {"1": a, "2": ra, "3": b, "4": rb}, p)


def red(rg="25 ohm", rl="100 ohm", retorno="0", fuente="10 V", **perdidas) -> Circuit:
    c = Circuit("red")
    c.add(Component("V1", "V", q(fuente), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q(rg), {"1": "s", "2": "a"}))
    c.add(_z(rb=retorno, **perdidas))
    c.add(Component("R2", "R", q(rl), {"1": "b", "2": retorno}))
    if retorno != "0":
        c.add(Component("R3", "R", q("1 kohm"), {"1": retorno, "2": "0"}))
    return c


def abcd(w, r=0.0, g=0.0):
    zs, yp = complex(r, w * Z0 * TD), complex(g, w * TD / Z0)
    if yp == 0:
        return 1.0, complex(r), 0j
    gl, zc = cmath.sqrt(zs * yp), cmath.sqrt(zs / yp)
    return cmath.cosh(gl), zc * cmath.sinh(gl), cmath.sinh(gl) / zc


# ------------------------------------------------------------- transitorio ----

@pytest.mark.parametrize("metodo", ["TR", "BE", "BDF2"])
@pytest.mark.parametrize("rg,rl", [(25, 100), (50, 50), (10, 1000)])
def test_transitorio_exacto_contra_rebotes(rg, rl, metodo):
    r = ST.integra(linea(rg, rl), tstop=D("6e-8"), h=D("1e-10"), metodo=metodo,
                   motor="exacto")
    peor = max(abs(float(y) - rebotes(float(t), rg, rl))
               for t, y in zip(r["tiempos"], r["nudos"]["b"]))
    assert peor < 1e-12, peor
    # los nodos internos de Branin no salen en el resultado
    assert not any("branin" in n for n in r["nudos"])


def test_exacto_igual_que_el_rapido():
    a = ST.integra(linea(25, 100), tstop=D("6e-8"), h=D("1e-10"), motor="exacto")
    b = ST.integra(linea(25, 100), tstop=D("6e-8"), h=D("1e-10"), motor="rapido")
    assert a["tiempos"] == b["tiempos"]
    assert max(abs(float(x) - float(y)) for x, y in zip(a["nudos"]["b"], b["nudos"]["b"])) \
        < 1e-12


def diodo_linea() -> Circuit:
    c = Circuit("ld")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "pwl", "points": [(D(0), q("0 V")),
                                                         (D("1e-9"), q("2 V"))]}}, {}))
    c.add(Component("R1", "R", q("50 ohm"), {"1": "s", "2": "a"}))
    c.add(_z(a="a", b="b"))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    return c


def _lambert_vd():
    mp.mp.dps = 40
    z0, is_, vt, v = mp.mpf(50), mp.mpf("1e-14"), mp.mpf("0.02585"), mp.mpf(2)
    i = vt / z0 * mp.lambertw(is_ * z0 / vt * mp.exp((v + is_ * z0) / vt)).real - is_
    return v - i * z0


def test_carga_de_diodo_contra_lambert():
    r = corre(diodo_linea(), Analisis("TRAN", {"mira": "b", "tstop": "1.4e-8", "h": "1e-10",
                                               "motor": "exacto"}))
    assert r.medidas["motor"] == "exacto" and r.segundo == "TR contra TR/2"
    vd = _lambert_vd()
    tramo = [y for t, y in r.puntos if D("6.5e-9") < t < D("1.4e-8")]
    assert tramo and max(abs(mp.mpf(str(y)) - vd) for y in tramo) < mp.mpf("1e-30")
    # la reflejada (vd − 1 V) vuelve a la fuente adaptada a los 2·TD: v(a) = vd
    s = ST.integra(diodo_linea(), tstop=D("1.4e-8"), h=D("1e-10"), motor="exacto")
    va = [y for t, y in zip(s["tiempos"], s["nudos"]["a"]) if D("11.5e-9") < t]
    assert max(abs(mp.mpf(str(y)) - vd) for y in va) < mp.mpf("1e-25")


def test_con_el_motor_rapido_la_carga_de_diodo_funciona():
    # el motor rapido soporta linea + diodo desde cf664254 (Branin con
    # dispositivos): antes se rehusaba; ahora coincide con el exacto
    rap = corre(diodo_linea(), Analisis("TRAN", {"mira": "b", "tstop": "1e-8",
                                                 "h": "1e-10", "motor": "rapido"}))
    ex = corre(diodo_linea(), Analisis("TRAN", {"mira": "b", "tstop": "1e-8",
                                                "h": "1e-10", "motor": "exacto"}))
    assert rap.medidas["motor"] == "rapido" and ex.medidas["motor"] == "exacto"
    assert abs(float(rap.puntos[-1][1]) - float(ex.puntos[-1][1])) < 1e-9


def test_arranque_en_el_punto_de_trabajo():
    c = red()
    r = ST.integra(c, tstop=D("3e-8"), h=D("1e-10"), inicio="op", motor="exacto")
    # con fuentes constantes y la historia del OP no hay transitorio: V(b) = 8 V siempre
    assert max(abs(y - 8) for y in r["nudos"]["b"]) < D("1e-30")


@pytest.mark.parametrize("corte", [2, 5])
def test_cortado_y_reanudado_igual_que_entero(corte):
    a = Analisis("TRAN", {"mira": "b", "tstop": "4e-8", "h": "1e-10", "motor": "exacto"})
    entero = corre(linea(25, 100), a)
    vistos, ctl = [], Control()

    def progreso(e, h, n):
        if e.startswith("TRAN: trozo"):
            vistos.append(h)
            if len(vistos) == corte:
                ctl.cancelar.set()
    ctl.progreso = progreso
    with pytest.raises(SimulacionCancelada):
        corre(linea(25, 100), a, control=ctl)
    otra = corre(linea(25, 100), a, control=Control(reanudacion=dict(ctl.reanudacion)))
    assert otra.puntos == entero.puntos and otra.digest == entero.digest


def test_paso_mayor_que_td_se_rehusa():
    with pytest.raises(EntradaInvalida, match="paso"):
        ST.integra(linea(25, 100), tstop=D("4e-8"), h=D("6e-9"), motor="exacto")


def test_regimen_permanente_exacto_con_carga_no_lineal():
    c = Circuit("pss")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "sine", "vo": q("0 V"), "va": q("2 V"),
                              "freq": D(25_000_000), "td": D(0)}}, {}))
    c.add(Component("R1", "R", q("50 ohm"), {"1": "s", "2": "a"}))
    c.add(_z(a="a", b="b"))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "b", "2": "0"}))
    T = D("4e-8")
    p = ST.estacionario(c, T, h=D("2e-10"), motor="exacto")
    assert p["residuo"] <= ST.TOL_PERIODICO and set(p["lineas"]) == {"Z1"}
    # fuerza bruta: con la fuente adaptada los rebotes mueren en un viaje
    bruta = ST.integra(c, tstop=T * 6, h=D("2e-10"), motor="exacto")
    plant = ST._plantillas_lineas(c, D("2e-10"))
    xb = ST._vector(bruta["estado_final"], [], plant, T * 6)
    xp = ST._vector(p["lineas"], [], plant, D(0))
    assert max(abs(a - b) for a, b in zip(xp, xb)) < D("1e-9")


# ------------------------------------------------------------------ alterna ----

@pytest.mark.parametrize("perdidas", [{}, {"R": "10 ohm", "G": "1 mS"}, {"R": "5 ohm"}])
def test_ca_exacta_contra_abcd(perdidas):
    c = red(fuente="1 V", **perdidas)
    c.add(Component("C1", "C", q("10 pF"), {"1": "b", "2": "0"}))
    d = ResponseDefinition("transfer", (Endpoint("voltage", "s", "0"),
                                        Endpoint("voltage", "b", "0"), "V1"))
    r = float(q(perdidas["R"]).to_base()) if "R" in perdidas else 0.0
    g = float(q(perdidas["G"]).to_base()) if "G" in perdidas else 0.0
    # 100 MHz y 200 MHz: θ = π y 2π, donde el π-equivalente degenera
    fs = [q(f"{x} Hz") for x in (10 ** 6, 25 * 10 ** 6, 10 ** 8, 2 * 10 ** 8)]
    for f, p in zip(fs, frequency_response(c, d, fs).points):
        w = 2 * math.pi * float(f.to_base())
        a, b, cc = abcd(w, r, g)
        zl = 1 / (1 / 100 + 1j * w * 10e-12)
        h = 1 / ((a + b / zl) + 25 * (cc + a / zl))
        v = p.value.value
        assert abs(complex(float(v.re), float(v.im)) - h) < 1e-12 * max(1, abs(h))


def test_ca_por_corre_con_motor_exacto_y_segundo_camino():
    r = corre(red(fuente="1 V", R="10 ohm"), Analisis("AC", {
        "f1": 1e6, "f2": 1e8, "n": 9, "fuente": "V1", "entrada": "s", "salida": "b",
        "motor": "exacto", "zin": True, "zout": True}))
    assert r.segundo == "ABCD del motor rápido en f media"
    assert len(r.medidas["zin"]) == 9


# ----------------------------------------------------------------- continua ----

def _v2_continua(r=0.0, g=0.0):
    if r > 0 and g > 0:
        x, zc = math.sqrt(r * g), math.sqrt(r / g)
        a, b, cc = math.cosh(x), zc * math.sinh(x), math.sinh(x) / zc
    else:
        a, b, cc = 1.0, r, g
    return 10 / ((a + b / 100) + 25 * (cc + a / 100))


@pytest.mark.parametrize("retorno", ["0", "x"])
@pytest.mark.parametrize("perdidas", [{}, {"R": "10 ohm"}, {"G": "1 mS"},
                                      {"R": "10 ohm", "G": "1 mS"}])
def test_op_contra_abcd_en_continua(perdidas, retorno):
    r = corre(red(retorno=retorno, **perdidas), Analisis("OP"))
    v = dict(r.puntos)
    rr = float(q(perdidas["R"]).to_base()) if "R" in perdidas else 0.0
    gg = float(q(perdidas["G"]).to_base()) if "G" in perdidas else 0.0
    assert abs(float(v["b"] - v.get(retorno, 0)) - _v2_continua(rr, gg)) < 1e-12
    assert any("en continua" in p.regla for p in r.traza.pasos)


@pytest.mark.parametrize("analisis", [
    Analisis("DC", {"barre": "V1", "desde": 0, "hasta": 10, "paso": 5, "mira": ["b"]}),
    Analisis("SENS", {"vars": ["R2"], "mira": ["b"]}),
    Analisis("WORST", {"vars": {"R2": [90, 110]}, "mira": ["b"]}),
    Analisis("MC", {"vars": {"R2": {"media": 100, "dev": 1, "min": 97, "max": 103}},
                    "n": 10, "mira": ["b"]}),
    Analisis("PARAM", {"barre": "R2", "desde": 50, "hasta": 150, "paso": 50, "mira": ["b"]}),
], ids=["DC", "SENS", "WORST", "MC", "PARAM"])
def test_analisis_de_continua_con_linea(analisis):
    r = corre(red(R="10 ohm"), analisis)
    assert r.segundo


def test_dc_extremo_contra_abcd():
    r = corre(red(R="10 ohm"), Analisis("DC", {"barre": "V1", "desde": 0, "hasta": 10,
                                               "paso": 5, "mira": ["b"]}))
    assert abs(float(r.puntos[-1][1]) - _v2_continua(10.0)) < 1e-12


def test_tf_con_linea_exacta_y_h_trascendente():
    r = corre(red(R="10 ohm"), Analisis("TF", {"fuente": "V1", "entrada": "s",
                                               "salida": "b"}))
    from fractions import Fraction as F
    assert r.medidas["ganancia_dc"] == F(20, 27)          # 100/(25 + 10 + 100)
    assert r.medidas["rin_dc"] == 135                      # 25 + 10 + 100
    assert r.medidas["rout_dc"] == F(700, 27)              # 100 ∥ 35
    assert r.medidas["h_s"] is None and "e^(−s·TD)" in r.medidas["aviso"]


# -------------------------------------------------------------------- ruido ----

@pytest.mark.parametrize("perdidas", [{}, {"R": "10 ohm", "G": "1 mS"}, {"R": "10 ohm"}])
def test_ruido_contra_nyquist(perdidas):
    c = Circuit("n")
    c.add(Component("R1", "R", q("25 ohm"), {"1": "a", "2": "0"}))
    c.add(_z(**perdidas))
    c.add(Component("R2", "R", q("100 ohm"), {"1": "b", "2": "0"}))
    r = analiza_ruido(c, "a", 1e6, 1e9)
    rr = float(q(perdidas["R"]).to_base()) if "R" in perdidas else 0.0
    gg = float(q(perdidas["G"]).to_base()) if "G" in perdidas else 0.0
    for f, v in r.densidad:
        a, b, cc = abcd(2 * math.pi * float(f), rr, gg)
        zin = (a * 100 + b) / (cc * 100 + a)
        za = 1 / (1 / 25 + 1 / zin)
        ref = math.sqrt(4 * float(BOLTZMANN) * 300 * za.real)
        assert abs(float(v) - ref) < 1e-12 * ref
    nombres = [n for n, _v, _p in r.contribuciones]
    assert ("Z1 (térmico de la línea)" in nombres) == bool(perdidas)


def test_polos_con_lineas_se_rehusan():
    with pytest.raises(EntradaInvalida, match="infinitas frecuencias naturales"):
        MnaS(red()).polos(D(1))


# ------------------------------------------------------- longitud eléctrica ----

def test_nl_a_f_es_td():
    p = parametros(_z(NL="0.5", F="100 MHz"))
    assert p.td == D("5e-9")
    assert parametros(_z(F="50 MHz")).td == D("0.25") / D(50_000_000)   # NL por defecto


def test_td_y_nl_a_la_vez_se_rehusan():
    c = _z()
    c.parameters["NL"] = q("0.5")
    with pytest.raises(InvalidCircuitError, match="TD or NL/F"):
        parametros(c)


def test_linea_con_nl_simula_como_con_td():
    a = red(fuente="1 V")
    b = Circuit("nl")
    for comp in a.components:
        b.add(comp if comp.type != "Z" else _z(NL="0.5", F="100 MHz"))
    an = Analisis("AC", {"f1": 1e6, "f2": 1e8, "n": 5, "fuente": "V1", "entrada": "s",
                         "salida": "b", "motor": "exacto"})
    assert corre(a, an).puntos == corre(b, an).puntos


# ------------------------------------------------- pérdidas en transitorio ----

def rebotes_atenuados(t, rg, rl, k, td=TD, v=1.0):
    """Rebotes con la onda atenuada k en cada viaje (línea sin distorsión)."""
    gl, gg = (rl - Z0) / (rl + Z0), (rg - Z0) / (rg + Z0)
    def vs(x):
        return 0.0 if x <= 0 else (v * x / 1e-9 if x < 1e-9 else v)
    return (1 + gl) * Z0 / (Z0 + rg) * sum(k * (gl * gg * k * k) ** n * vs(t - (2 * n + 1) * td)
                                           for n in range(60))


def _escalon_con_perdidas(**perdidas):
    c = Circuit("esc")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "pwl", "points": [(D(0), q("0 V")),
                                                         (D("1e-9"), q("1 V"))]}}, {}))
    c.add(Component("R1", "R", q("25 ohm"), {"1": "s", "2": "a"}))
    c.add(_z(**perdidas))
    c.add(Component("R2", "R", q("100 ohm"), {"1": "b", "2": "0"}))
    return c


@pytest.mark.parametrize("motor", ["exacto", "rapido"])
def test_sin_distorsion_es_branin_atenuado_exacto(motor):
    # R = G·Z0²: 10 Ω y 4 mS; e^(−αℓ) = e^(−√(R·G)) = e^(−0,2)
    c = _escalon_con_perdidas(R="10 ohm", G="4 mS")
    assert parametros(c.components[2]).sin_distorsion
    r = ST.integra(c, tstop=D("6e-8"), h=D("1e-10"), motor=motor)
    k = math.exp(-0.2)
    peor = max(abs(float(y) - rebotes_atenuados(float(t), 25, 100, k))
               for t, y in zip(r["tiempos"], r["nudos"]["b"]))
    assert peor < 1e-12, peor
    assert r["celdas"] is None


F_SENO = D(25_000_000)


def _seno_con_perdidas(**perdidas):
    c = Circuit("seno")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "sine", "vo": q("2 V"), "va": q("1 V"), "freq": F_SENO,
                              "td": D(0)}}, {}))
    c.add(Component("R1", "R", q("25 ohm"), {"1": "s", "2": "a"}))
    c.add(_z(**perdidas))
    c.add(Component("R2", "R", q("100 ohm"), {"1": "b", "2": "0"}))
    return c


def _fasor(t, r=0.0, g=0.0):
    w = 2 * math.pi * float(F_SENO)
    a, b, cc = abcd(w, r, g)
    h = 1 / ((a + b / 100) + 25 * (cc + a / 100))
    a0, b0, c0 = (1.0, r, g) if not (r > 0 and g > 0) else (
        math.cosh(math.sqrt(r * g)), math.sqrt(r / g) * math.sinh(math.sqrt(r * g)),
        math.sinh(math.sqrt(r * g)) / math.sqrt(r / g))
    dc = 2 / ((a0 + b0 / 100) + 25 * (c0 + a0 / 100))
    return dc + abs(h) * math.sin(w * t + cmath.phase(h))


def test_sin_distorsion_regimen_senoidal_contra_la_linea_distribuida():
    r = corre(_seno_con_perdidas(R="10 ohm", G="4 mS"), Analisis("TRAN", {
        "mira": "b", "estacionario": str(1 / F_SENO), "h": "1e-10"}))
    peor = max(abs(float(v) - _fasor(float(t), 10.0, 4e-3)) for t, v in r.puntos)
    assert peor < 1e-12, peor


def test_con_distorsion_tramos_contra_la_linea_distribuida():
    """R sin G: R/L ≠ G/C. Tramos sin pérdidas con las pérdidas concentradas
    (h = 0,25 ns, TD = 20 h: 5 tramos de 4 h, y 10 de 2 h para comprobar, sin
    interpolar la historia) y contra la ABCD exacta de la línea distribuida
    (régimen senoidal)."""
    r = corre(_seno_con_perdidas(R="10 ohm"), Analisis("TRAN", {
        "mira": "b", "estacionario": str(1 / F_SENO), "h": "2.5e-10", "motor": "rapido"}))
    assert r.medidas["celdas_lineas"] == 5
    assert any("5 tramos contra 10" in p.regla for p in r.traza.pasos)
    peor = max(abs(float(v) - _fasor(float(t), 10.0)) for t, v in r.puntos)
    assert peor < 2e-4, peor                       # error de concentrar pérdidas y del TR
    assert not any("celda" in n for n in r.medidas.get("nudos", {}))


def test_celdas_no_salen_en_el_resultado():
    c = _escalon_con_perdidas(R="10 ohm")
    r = ST.integra(c, tstop=D("2e-8"), h=D("2.5e-10"), motor="rapido")
    assert r["celdas"] == 5                     # TD = 20 h: 5 tramos de 4 h (y 10 de 2 h)
    assert set(r["nudos"]) == {"0", "s", "a", "b"}
    assert r["corrientes"] == {}
    assert sum(1 for k in r["estado_final"] if k.startswith("Z")) == 5   # su estado sí
