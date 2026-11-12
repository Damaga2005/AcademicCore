# SPDX-License-Identifier: MIT
"""CI-6 §8.13: el corpus de convertidores conmutados y líneas que faltaba, y el
interruptor controlado por tiempo que lo hace posible (`sim_transitorio`).

Referencias, todas fuera del motor:

* **buck síncrono** (dos interruptores complementarios con el mismo Ron/Roff):
  el nudo de conmutación es, en Thévenin, una fuente que salta entre dos
  valores tras una resistencia **constante** Ron‖Roff, así que el circuito es
  lineal e invariante con una entrada pulsada y la **media** de la salida en
  régimen periódico es exactamente ⟨Vth⟩·R/(R + Ron‖Roff) (ganancia en
  continua del filtro). El rizado de iL, contra (Vin − Vo)·D·T/L (fórmula de
  libro, aproximada: tolerancia 3 %);
* **boost síncrono**: el modelo promediado con pérdidas,
  Vo = Vin·(1 − D)·R/((1 − D)²·R + Ron) — aproximado (desprecia el efecto del
  rizado): tolerancia 1 %;
* **línea** de transmisión **en elementos concentrados** (escalera LC de N
  celdas, Z0 = √(L/C)): |H(jω)| contra la cascada de matrices ABCD en
  `mpmath` (otro cálculo del mismo circuito) y, por debajo de la frecuencia de
  corte, contra la línea ideal adaptada (|H| = 1/2); en el tiempo, el
  escalón llega con el retardo N·√(LC) y sin reflexión (adaptada);
* el motor exacto y el rápido dan lo mismo con interruptores (10⁻⁸ V).

Lo que **no** está: la línea **distribuida** ideal (elemento T de SPICE) y el
convertidor con diodo de libre circulación en régimen permanente (el motor
rápido rehúsa diodos y el exacto tarda minutos en asentar cientos de
periodos; se prueba un arranque corto con diodo contra el mismo circuito con
el diodo cambiado por su modelo encendido, no contra una fórmula).
"""

from __future__ import annotations

from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_transitorio as ST
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

T = D("1e-5")          # 100 kHz
RON, ROFF = D("0.05"), D("1e6")

@pytest.fixture(autouse=True)
def _precision_mpmath():
    """Precisión de los oráculos sin tocar la global de mpmath para otras pruebas."""
    previa = mp.mp.dps
    mp.mp.dps = 40
    yield
    mp.mp.dps = previa



def sw(ref, a, b, ciclo, retardo=D(0)):
    return Component(ref, "R", q("1 ohm"), {"1": a, "2": b},
                     {"interruptor": {"ron": str(RON), "roff": str(ROFF), "periodo": str(T),
                                      "ciclo": str(ciclo), "retardo": str(retardo)}})


def buck(dc: D, vin="12 V", carga="5 ohm") -> Circuit:
    c = Circuit("buck")
    c.add(Component("V1", "V", q(vin), {"+": "in", "-": "0"}))
    c.add(sw("R1", "in", "sw", dc))
    c.add(sw("R2", "sw", "0", 1 - dc, dc * T))
    c.add(Component("L1", "L", q("10 uH"), {"1": "sw", "2": "out"}))
    c.add(Component("C1", "C", q("10 uF"), {"1": "out", "2": "0"}))
    c.add(Component("R3", "R", q(carga), {"1": "out", "2": "0"}))
    return c


def boost(dc: D, vin="5 V", carga="10 ohm") -> Circuit:
    c = Circuit("boost")
    c.add(Component("V1", "V", q(vin), {"+": "in", "-": "0"}))
    c.add(Component("L1", "L", q("47 uH"), {"1": "in", "2": "sw"}))
    c.add(sw("R1", "sw", "0", dc))
    c.add(sw("R2", "sw", "out", 1 - dc, dc * T))
    c.add(Component("C1", "C", q("47 uF"), {"1": "out", "2": "0"}))
    c.add(Component("R3", "R", q(carga), {"1": "out", "2": "0"}))
    return c


def _media_ultimo_periodo(puntos, tstop):
    ult = [(t, v) for t, v in puntos if t >= tstop - T]
    return sum((b[0] - a[0]) * (a[1] + b[1]) / 2 for a, b in zip(ult, ult[1:])) / T


@pytest.mark.parametrize("dc", [D("0.25"), D("0.4"), D("0.75")])
def test_buck_sincrono_media_exacta_en_regimen(dc):
    periodos = 120                               # ≥ 12 τ del filtro (τ = 2RC = 100 µs)
    tstop = T * periodos
    r = corre(buck(dc), Analisis("TRAN", {"mira": "out", "tstop": str(tstop), "h": str(T / 50),
                                         "motor": "rapido"}))
    rth = RON * ROFF / (RON + ROFF)
    vth = 12 * (dc * ROFF + (1 - dc) * RON) / (RON + ROFF)
    esperado = vth * 5 / (5 + rth)
    media = _media_ultimo_periodo(r.puntos, tstop)
    assert abs(media - esperado) < D("2e-4") * esperado, (media, esperado)
    assert r.medidas["quiebros"]                 # los flancos son quiebros de la traza
    assert r.segundo == "TR contra TR/2"


def test_buck_rizado_de_corriente_contra_el_libro():
    from academic_core.domain.circuits.circuits.sim_transitorio import integra
    dc = D("0.4")
    tstop = T * 120
    r = integra(buck(dc), tstop=tstop, h=T / 100, motor="rapido")
    il = [(t, i) for t, i in zip(r["tiempos"], r["corrientes"]["L1"]) if t >= tstop - T]
    rizado = max(i for _t, i in il) - min(i for _t, i in il)
    vo = 12 * dc * 5 / (5 + RON)
    libro = (12 - vo) * dc * T / D("10e-6")
    assert abs(rizado - libro) < D("0.03") * libro, (rizado, libro)


@pytest.mark.parametrize("dc", [D("0.3"), D("0.5")])
def test_boost_sincrono_contra_el_modelo_promediado(dc):
    periodos = 400
    tstop = T * periodos
    r = corre(boost(dc), Analisis("TRAN", {"mira": "out", "tstop": str(tstop), "h": str(T / 40),
                                          "motor": "rapido"}))
    media = _media_ultimo_periodo(r.puntos, tstop)
    promediado = 5 * (1 - dc) * 10 / ((1 - dc) ** 2 * 10 + RON)
    assert abs(media - promediado) < D("0.01") * promediado, (media, promediado)


def test_exacto_y_rapido_iguales_con_interruptores():
    tstop = T * 6
    a = Analisis("TRAN", {"mira": "out", "tstop": str(tstop), "h": str(T / 50), "motor": "exacto"})
    b = Analisis("TRAN", {"mira": "out", "tstop": str(tstop), "h": str(T / 50), "motor": "rapido"})
    for c in (buck(D("0.4")), boost(D("0.5"))):
        ra, rb = corre(c, a), corre(c, b)
        assert [t for t, _ in ra.puntos] == [t for t, _ in rb.puntos]
        assert max(abs(x - y) for (_t, x), (_u, y) in zip(ra.puntos, rb.puntos)) < D("1e-8")


def test_el_interruptor_cambia_en_sus_flancos():
    s = ST.interruptor(sw("R1", "a", "b", D("0.3"), D("2e-6")))
    flancos = ST._flancos(s, T * 2)
    assert flancos == [D("2e-6"), D("5e-6"), D("1.2e-5"), D("1.5e-5")]
    assert not ST._cerrado(s, D("1e-6"))
    assert ST._cerrado(s, D("2e-6")) and ST._cerrado(s, D("4.99e-6"))
    assert not ST._cerrado(s, D("5e-6"))
    c = Circuit("x")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(sw("R1", "a", "b", D("0.3"), D("2e-6")))
    c.add(Component("R2", "R", q("1 ohm"), {"1": "b", "2": "0"}))
    tr = ST._fuentes_del_trozo(c, D("2e-6"), D("5e-6"))
    r1 = next(x for x in tr.components if x.ref == "R1")
    assert r1.value.to_base() == RON and "interruptor" not in r1.parameters
    tr = ST._fuentes_del_trozo(c, D("5e-6"), D("1.2e-5"))
    assert next(x for x in tr.components if x.ref == "R1").value.to_base() == ROFF


def test_interruptor_fuera_de_tran_y_mal_dado_se_rehusa():
    with pytest.raises(EntradaInvalida, match="solo se simulan en TRAN"):
        corre(buck(D("0.4")), Analisis("OP"))
    for malo in ({"ron": 1, "roff": 1, "periodo": 1}, {"ron": 0, "roff": 1, "periodo": 1, "ciclo": 0},
                 {"ron": 1, "roff": 1, "periodo": 1, "ciclo": 2},
                 {"ron": 1, "roff": 1, "periodo": 1, "ciclo": 0, "x": 1}):
        with pytest.raises(EntradaInvalida):
            ST.interruptor(Component("R1", "R", q("1 ohm"), {"1": "a", "2": "b"},
                                     {"interruptor": malo}))
    with pytest.raises(EntradaInvalida, match="flancos"):
        ST._flancos(ST.interruptor(sw("R1", "a", "b", D("0.5"))), T * 10 ** 6)


def test_buck_con_diodo_arranque_corre_y_se_sella():
    # sin referencia cerrada: el transitorio exacto con diodo e interruptor
    # corre, se sella (TR contra TR/2) y la salida sube en los primeros
    # periodos. Al abrir el interruptor la corriente de L se fuerza por el
    # diodo y la solución de t = 0 del trozo necesita pnjlim (ver abajo)
    c = Circuit("buckd")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}))
    c.add(sw("R1", "in", "sw", D("0.5")))
    c.add(Component("D1", "D", None, {"A": "0", "K": "sw"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    c.add(Component("L1", "L", q("10 uH"), {"1": "sw", "2": "out"}))
    c.add(Component("C1", "C", q("10 uF"), {"1": "out", "2": "0"}))
    c.add(Component("R3", "R", q("5 ohm"), {"1": "out", "2": "0"}))
    r = corre(c, Analisis("TRAN", {"mira": "out", "tstop": str(T * 3), "h": str(T / 40)}))
    assert r.medidas["motor"] == "exacto" and r.segundo == "TR contra TR/2"
    fin_de_periodo = [v for t, v in r.puntos if t in (T, 2 * T, 3 * T)]
    assert len(fin_de_periodo) == 3 and fin_de_periodo == sorted(fin_de_periodo)


def test_t0_con_corriente_de_l_forzada_por_un_diodo_usa_pnjlim():
    from academic_core.domain.circuits.mna.transient import (
        TransientConfig, TransientStatus, solve_transient,
    )
    c = Circuit("t0")
    c.add(Component("R1", "R", q("1 Mohm"), {"1": "sw", "2": "in"}))
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}))
    c.add(Component("D1", "D", None, {"A": "0", "K": "sw"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    c.add(Component("L1", "L", q("10 uH"), {"1": "sw", "2": "out"}, {"ic": q("2 A")}))
    c.add(Component("C1", "C", q("10 uF"), {"1": "out", "2": "0"}, {"ic": q("5 V")}))
    c.add(Component("R3", "R", q("5 ohm"), {"1": "out", "2": "0"}))
    h = D("1e-7")
    r = solve_transient(c, TransientConfig("TR", h * 10, h, h, h, D("1e-6"), D("1e-12"), False))
    assert r.status == TransientStatus.COMPLETED, r.diagnostics
    assert any("pnjlim" in d for d in r.diagnostics)
    vd = -r.node_trajectory("sw")[0]                 # el diodo conduce los 2 A
    assert abs(float(vd) - float(mp.mpf("0.02585") * mp.log(2 / mp.mpf("1e-14") + 1))) < 1e-4


# ------------------------------------------------------------------- línea ----

N, LC_L, LC_C = 20, "250 nH", "100 pF"          # Z0 = 50 Ω, 5 ns por celda


def linea(carga="50 ohm") -> Circuit:
    c = Circuit("linea")
    c.add(Component("V1", "V", q("1 V"), {"+": "g", "-": "0"},
                    {"wave": {"type": "step", "v1": q("0 V"), "v2": q("1 V"), "t0": D(0)}}, {}))
    c.add(Component("R1", "R", q("50 ohm"), {"1": "g", "2": "n0"}))
    for k in range(N):
        c.add(Component(f"L{k + 1}", "L", q(LC_L), {"1": f"n{k}", "2": f"n{k + 1}"}))
        c.add(Component(f"C{k + 1}", "C", q(LC_C), {"1": f"n{k + 1}", "2": "0"}))
    c.add(Component("R2", "R", q(carga), {"1": f"n{N}", "2": "0"}))
    return c


def _h_abcd(f, rl=50):
    w = 2 * mp.pi * f
    zl, yc = 1j * w * mp.mpf("250e-9"), 1j * w * mp.mpf("100e-12")
    m = mp.matrix([[1, 50], [0, 1]])
    for _ in range(N):
        m = m * mp.matrix([[1, zl], [0, 1]]) * mp.matrix([[1, 0], [yc, 1]])
    return 1 / (m[0, 0] + m[0, 1] / rl)                 # V(carga)/V(fuente)


@pytest.mark.parametrize("rl", [50, 200])
def test_linea_lc_en_alterna_contra_abcd(rl):
    r = corre(linea(f"{rl} ohm"), Analisis("AC", {"f1": 1e5, "f2": 3e7, "n": 7, "fuente": "V1",
                                                 "entrada": "g", "salida": f"n{N}"}))
    for f, db in r.puntos:
        ref = 20 * mp.log10(abs(_h_abcd(mp.mpf(str(f)), rl)))
        assert abs(float(db) - float(ref)) < 1e-6, f
    if rl == 50:                                        # adaptada: 1/2 bajo el corte
        assert all(abs(float(db) - 20 * float(mp.log10(0.5))) < 0.05
                   for f, db in r.puntos if f < 1e7)


def test_linea_lc_retardo_y_sin_reflexion():
    tstop = D("4e-7")
    r = corre(linea(), Analisis("TRAN", {"mira": f"n{N}", "tstop": str(tstop), "h": "1e-10",
                                         "motor": "rapido"}))
    v = dict(r.puntos)
    retardo = N * D("5e-9")                             # N·√(LC) = 100 ns
    assert all(abs(x) < D("0.02") for t, x in v.items() if t < retardo * D("0.6"))
    llegada = min(t for t, x in v.items() if x >= D("0.25"))
    assert abs(llegada - retardo) < D("0.15") * retardo, llegada
    finales = [x for t, x in v.items() if t >= 3 * retardo]
    assert all(abs(x - D("0.5")) < D("0.03") for x in finales)   # adaptada: sin reflexión
