# SPDX-License-Identifier: MIT
"""CI-6 §8.5: el transitorio de `corre("TRAN")` (`sim_transitorio`).

Regresión: una rampa PWL desde 0 V fallaba cerrado («TR contra TR/2
difieren (0.00155)») por un criterio puramente relativo en el primer paso.

Oráculos independientes del integrador: soluciones cerradas del RC (escalón,
rampa, descarga) y, para EXP/SFFM/AM, la EDO `τ·v' = vs(t) − v` integrada por
`mpmath.odefun` (Taylor de alto orden) con la fuente **escrita a mano**, no
con `_wave_value`.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_transitorio as ST
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

TAU = 1e-3   # 1 kΩ · 1 µF

@pytest.fixture(autouse=True)
def _restaura_precision_mpmath():
    """Una prueba baja la precisión global de mpmath: se restaura al acabar
    (si no, los oráculos de otros ficheros que corren después pierden cifras)."""
    previa = mp.mp.dps
    yield
    mp.mp.dps = previa



def rc(fuente_valor="0 V", onda=None, r="1 kohm", c="1 uF", ic=None):
    k = Circuit("rc")
    k.add(Component("V1", "V", q(fuente_valor), {"+": "in", "-": "0"},
                    {"wave": onda} if onda else {}, {}))
    k.add(Component("R1", "R", q(r), {"1": "in", "2": "out"}, {}, {}))
    k.add(Component("C1", "C", q(c), {"1": "out", "2": "0"},
                    {"ic": q(ic)} if ic else {}, {}))
    return k


def peor_rel(puntos, exacto, pico):
    return max(abs(float(y) - exacto(float(t))) for t, y in puntos) / pico


# ------------------------------------------------------------ regresión ----

RAMPA = {"type": "pwl", "points": ((D(0), q("0 V")), (D("0.001"), q("5 V")),
                                   (D("0.01"), q("5 V")))}


def rampa_exacta(t):
    a = 5000.0
    if t <= 1e-3:
        return a * (t - TAU * (1 - math.exp(-t / TAU)))
    v1 = a * (1e-3 - TAU * (1 - math.exp(-1)))
    return 5 + (v1 - 5) * math.exp(-(t - 1e-3) / TAU)


def test_rampa_pwl_desde_cero_ya_no_falla_cerrado():
    r = corre(rc(onda=RAMPA), Analisis("TRAN", {"mira": "out", "tstop": "0.005",
                                                "h": "0.000005"}))
    assert r.segundo == "TR contra TR/2"
    assert peor_rel(r.puntos, rampa_exacta, 5) < 1e-3      # T8-4: < 0,1 % con h = τ/200
    assert r.medidas["quiebros"] == [D("0.001")]
    assert D("0.001") in [t for t, _ in r.puntos]            # el quiebro es un instante


def test_rampa_pwl_con_el_paso_por_defecto_el_caso_original():
    # el caso que fallaba: h = tstop/400 = 12,5 µs; primer paso 0,39 mV contra 0,39 mV
    r = corre(rc(onda=RAMPA), Analisis("TRAN", {"mira": "out", "tstop": "0.005"}))
    assert peor_rel(r.puntos, rampa_exacta, 5) < 1e-5     # medido: 4,8·10⁻⁶


# ------------------------------------------- eventos: quiebros pisados ----

def test_flanco_del_pulso_en_un_instante_que_no_es_multiplo_de_h():
    td = D("0.0003333")
    onda = {"type": "pulse", "v1": q("0 V"), "v2": q("5 V"), "td": td, "tr": D(0),
            "width": D("0.004"), "tf": D(0), "period": D(0)}
    r = corre(rc(onda=onda), Analisis("TRAN", {"mira": "out", "tstop": "0.003",
                                               "h": "0.000005"}))
    ts = [t for t, _ in r.puntos]
    assert td in ts                                           # instante exacto del evento
    exacto = (lambda t: 0.0 if t <= float(td)
              else 5 * (1 - math.exp(-(t - float(td)) / TAU)))
    assert peor_rel(r.puntos, exacto, 5) < 1e-3
    # antes del flanco la salida es exactamente 0 (no se «adelanta» el escalón)
    assert all(y == 0 for t, y in r.puntos if t <= td)


def test_quiebros_de_las_fuentes():
    onda = {"type": "pulse", "v1": q("0 V"), "v2": q("1 V"), "td": D("0.001"),
            "tr": D("0.0001"), "width": D("0.001"), "tf": D("0.0002"), "period": D(0)}
    assert ST.quiebros(rc(onda=onda), D("0.01")) == [
        D("0.001"), D("0.0011"), D("0.0021"), D("0.0023")]
    assert ST.quiebros(rc(), D("0.01")) == []


# ------------------------------------------ ondas EXP/SFFM/AM por corre ----

def ode(vs, tstop, codos=()):
    """EDO del RC por `mpmath.odefun`, reiniciada en cada codo de la fuente
    (Taylor no cruza un punto en que la fuente no es analítica)."""
    mp.mp.dps = 20
    cortes = [0.0] + sorted(codos) + [float(tstop) * 1.01]
    trozos, v0 = [], mp.mpf(0)
    for a, b in zip(cortes, cortes[1:]):
        f = mp.odefun(lambda t, v: (vs(t) - v) / mp.mpf(TAU), mp.mpf(a), v0)
        trozos.append((a, b, f))
        v0 = f(mp.mpf(b))

    def sol(t):
        for a, b, f in trozos:
            if a <= t <= b:
                return float(f(mp.mpf(t)))
        raise ValueError(t)
    return sol


def test_exponencial_contra_la_edo():
    onda = {"type": "exp", "v1": q("0 V"), "v2": q("4 V"), "td1": D("0.0002"),
            "tau1": D("0.0005"), "td2": D("0.002"), "tau2": D("0.0003")}

    def vs(t):
        out = 0 if t < 0.0002 else 4 * (1 - mp.exp(-(t - mp.mpf("0.0002")) / mp.mpf("0.0005")))
        if t >= 0.002:
            out += -4 * (1 - mp.exp(-(t - mp.mpf("0.002")) / mp.mpf("0.0003")))
        return out
    r = corre(rc(onda=onda), Analisis("TRAN", {"mira": "out", "tstop": "0.003",
                                               "h": "0.000005"}))
    assert r.medidas["quiebros"] == [D("0.0002"), D("0.002")]
    sol = ode(vs, 0.003, codos=(0.0002, 0.002))
    muestra = r.puntos[::20]
    assert max(abs(float(y) - sol(float(t))) for t, y in muestra) / 4 < 1e-3


def test_sffm_contra_la_edo():
    onda = {"type": "sffm", "vo": q("1 V"), "va": q("2 V"), "fc": D(500),
            "mdi": D("1.5"), "fs": D(100)}

    def vs(t):
        return 1 + 2 * mp.sin(2 * mp.pi * 500 * t + mp.mpf("1.5") * mp.sin(2 * mp.pi * 100 * t))
    r = corre(rc(onda=onda), Analisis("TRAN", {"mira": "out", "tstop": "0.004",
                                               "h": "0.000005"}))
    sol = ode(vs, 0.004)
    muestra = r.puntos[::25]
    assert max(abs(float(y) - sol(float(t))) for t, y in muestra) / 3 < 1e-3


def test_am_contra_la_edo():
    onda = {"type": "am", "va": q("1 V"), "oc": D("0.5"), "fm": D(100), "fc": D(1000),
            "td": D(0)}

    def vs(t):
        return (mp.mpf("0.5") + mp.sin(2 * mp.pi * 100 * t)) * mp.sin(2 * mp.pi * 1000 * t)
    r = corre(rc(onda=onda), Analisis("TRAN", {"mira": "out", "tstop": "0.004",
                                               "h": "0.000002"}))
    sol = ode(vs, 0.004)
    muestra = r.puntos[::25]
    assert max(abs(float(y) - sol(float(t))) for t, y in muestra) / 1.5 < 1e-3


# ------------------------------------------- métodos, paso y arranque ----

ESCALON = {"type": "step", "v1": q("0 V"), "v2": q("5 V"), "t0": D(0)}


def carga(t):
    return 5 * (1 - math.exp(-t / TAU))


@pytest.mark.parametrize("metodo,h,tol", [("BE", "0.000001", 1e-3),
                                          ("BDF2", "0.000002", 1e-3),
                                          ("TR", "0.000005", 1e-4)])
def test_los_tres_metodos_contra_la_carga_exacta(metodo, h, tol):
    r = corre(rc(onda=ESCALON), Analisis("TRAN", {"mira": "out", "tstop": "0.002",
                                                  "metodo": metodo, "h": h}))
    assert peor_rel(r.puntos, carga, 5) < tol
    assert metodo in r.segundo


def test_paso_adaptativo():
    r = corre(rc(onda=ESCALON), Analisis("TRAN", {"mira": "out", "tstop": "0.003",
                                                  "paso": "adaptativo",
                                                  "reltol": "1e-5", "h": "0.0001"}))
    assert "adaptativo" in r.segundo
    assert peor_rel(r.puntos, carga, 5) < 1e-3


def test_inicio_en_el_punto_de_trabajo_previo():
    # fuente continua de 5 V: con OP previo el C ya está a 5 V y no se mueve
    r = corre(rc("5 V"), Analisis("TRAN", {"mira": "out", "tstop": "0.002",
                                           "inicio": "op"}))
    assert all(abs(y - 5) < D("1e-9") for _t, y in r.puntos)
    # desde reposo, la misma fuente carga el C desde 0
    r0 = corre(rc("5 V"), Analisis("TRAN", {"mira": "out", "tstop": "0.002"}))
    assert r0.puntos[0][1] == 0 and peor_rel(r0.puntos, carga, 5) < 1e-3


def test_ic_explicita_uic():
    r = corre(rc("0 V"), Analisis("TRAN", {"mira": "out", "tstop": "0.003",
                                           "h": "0.000005", "ic": {"C1": "2"}}))
    assert peor_rel(r.puntos, lambda t: 2 * math.exp(-t / TAU), 2) < 1e-3


def test_entradas_invalidas():
    with pytest.raises(EntradaInvalida, match="no son C, L ni líneas"):
        corre(rc(), Analisis("TRAN", {"mira": "out", "ic": {"R1": "1"}}))
    with pytest.raises(EntradaInvalida, match="método"):
        corre(rc(), Analisis("TRAN", {"mira": "out", "metodo": "RK4"}))
    with pytest.raises(EntradaInvalida, match="inicio"):
        corre(rc(), Analisis("TRAN", {"mira": "out", "inicio": "magia"}))
    with pytest.raises(EntradaInvalida, match="paso"):
        corre(rc(), Analisis("TRAN", {"mira": "out", "paso": "raro"}))


def test_paso_demasiado_grueso_falla_cerrado():
    # h = τ: TR da un factor 1/3 por paso frente a e^-1 = 0,368; TR/2 ya no coincide
    with pytest.raises(InvarianteRota, match="TR contra TR/2"):
        corre(rc(onda=ESCALON), Analisis("TRAN", {"mira": "out", "tstop": "0.01",
                                                  "h": "0.001", "checkpoints": 1}))


# ---------------------------------------------- cruces por bisección ----

def test_cruce_del_50_por_ciento_en_tau_ln2():
    r = corre(rc(onda=ESCALON), Analisis("TRAN", {
        "mira": "out", "tstop": "0.002", "h": "0.000005",
        "cruces": [{"nivel": "2.5", "sentido": "sube"}, {"nivel": "2.5", "sentido": "baja"}]}))
    (t50,) = r.medidas["cruce_0"]
    assert abs(float(t50) - TAU * math.log(2)) < 1e-5 * TAU
    assert r.medidas["cruce_1"] == []


def test_cruce_bisecado_es_el_del_integrador():
    # el instante bisecado deja la tensión del paso de longitud τ en el nivel
    circ = rc(onda=ESCALON)
    r = ST.integra(circ, tstop=D("0.002"), h=D("0.00005"))
    (t,) = ST.localiza_cruce(circ, r, "out", D("2.5"))
    lineal_err = abs(float(t) - TAU * math.log(2))
    assert lineal_err < 1e-3 * TAU
