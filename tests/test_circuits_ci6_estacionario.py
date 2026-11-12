# SPDX-License-Identifier: MIT
"""CI-6 §8.13: régimen permanente periódico por disparo (`sim_transitorio.
estacionario` y `corre("TRAN", {"estacionario": T})`), con el convertidor
con diodo de libre circulación como caso que faltaba.

Oráculos (otro camino que el disparo):

- **fuerza bruta**: el mismo circuito integrado cientos de periodos desde
  reposo (sin Newton ni jacobiano) llega al mismo estado al final de un
  periodo; la diferencia que queda es la del transitorio que aún no se ha
  extinguido (se elige el número de periodos para que sea < 10⁻⁶);
- **fasores**: un RC con fuente senoidal tiene régimen permanente cerrado
  ``v_C(t) = V0 + A·|H|·sen(ωt + ∠H)``, ``H = 1/(1 + jωRC)`` (error del
  trapecio O(h²));
- la **media exacta** del buck síncrono (la referencia de
  `test_circuits_ci6_corpus_conmutados.py`), ahora en un solo periodo;
- propiedad: con un circuito lineal Φ es afín y, con el motor exacto,
  Newton acaba en **una** iteración (el jacobiano por diferencias es exacto
  salvo redondeo de 50 cifras; con el rápido, hasta dos).

Límites: un buck con diodo en conducción **continua**; en conducción
discontinua el Newton del transitorio exacto diverge al cortarse el diodo y
el análisis falla cerrado (se prueba). Las excitaciones tienen que ser
periódicas con ese periodo (continua, pulse, sine sin retardo,
interruptores); las demás se rehúsan.
"""

from __future__ import annotations

import math
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_transitorio as ST
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.sim_control import Control, SimulacionCancelada
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_ci6_corpus_conmutados import RON, ROFF, T, boost, buck, sw  # noqa: E402

DIODO = {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}


def buck_diodo(L="100 uH") -> Circuit:
    c = Circuit("buckd")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}))
    c.add(sw("R1", "in", "sw", D("0.5")))
    c.add(Component("D1", "D", None, {"A": "0", "K": "sw"}, dict(DIODO)))
    c.add(Component("L1", "L", q(L), {"1": "sw", "2": "out"}))
    c.add(Component("C1", "C", q("10 uF"), {"1": "out", "2": "0"}))
    c.add(Component("R3", "R", q("5 ohm"), {"1": "out", "2": "0"}))
    return c


def _bruta(c, periodos, h, motor="exacto"):
    r = ST.integra(c, tstop=T * periodos, h=h, motor=motor)
    refs = sorted(x.ref.upper() for x in c.components if x.type.upper() in ("C", "L"))
    return dict(zip(refs, ST._estado_de(c, r, refs)))


def _cerca(a: dict, b: dict, rel):
    return all(abs(a[k] - b[k]) <= rel * max(1, abs(b[k])) for k in a)


def test_buck_sincrono_una_iteracion_y_fuerza_bruta():
    c = buck(D("0.4"))
    p = ST.estacionario(c, T, h=T / 40)
    assert p["iteraciones"] == 1 and p["residuo"] <= ST.TOL_PERIODICO   # lineal: afín
    # 150 periodos desde reposo: e^(−150/10) ≈ 3·10⁻⁷ del transitorio (τ = 2RC = 10 T)
    assert _cerca(p["estado"], _bruta(c, 150, T / 40), D("1e-6"))


def test_buck_sincrono_media_exacta_en_un_periodo():
    dc = D("0.4")
    r = corre(buck(dc), Analisis("TRAN", {"mira": "out", "estacionario": str(T),
                                         "h": str(T / 50), "motor": "rapido"}))
    pts = r.puntos
    media = sum((b[0] - a[0]) * (a[1] + b[1]) / 2 for a, b in zip(pts, pts[1:])) / T
    rth = RON * ROFF / (RON + ROFF)
    vth = 12 * (dc * ROFF + (1 - dc) * RON) / (RON + ROFF)
    esperado = vth * 5 / (5 + rth)
    assert abs(media - esperado) < D("2e-4") * esperado, (media, esperado)
    assert r.medidas["estacionario"]["cierre"] <= ST.TOL_PERIODICO * 10
    assert r.segundo == "TR contra TR/2"
    assert pts[-1][0] == T


def test_boost_sincrono_rapido_contra_fuerza_bruta():
    c = boost(D("0.5"))
    p = ST.estacionario(c, T, h=T / 40, motor="rapido")
    # en coma flotante el jacobiano por diferencias no es exacto: hasta 2
    assert p["iteraciones"] <= 2
    # LC de 47 µH/47 µF con 10 Ω tarda cientos de periodos; 1500 en el rápido
    assert _cerca(p["estado"], _bruta(c, 1500, T / 40, "rapido"), D("1e-6"))


def test_buck_con_diodo_en_continua_por_corre_y_fuerza_bruta():
    c = buck_diodo()
    r = corre(c, Analisis("TRAN", {"mira": "out", "estacionario": str(T), "h": str(T / 40)}))
    e = r.medidas["estacionario"]
    assert e["iteraciones"] >= 1 and e["residuo"] <= ST.TOL_PERIODICO
    assert r.segundo == "TR contra TR/2" and r.medidas["motor"] == "exacto"
    pasos = [p.regla for p in r.traza.pasos]
    assert any("por disparo" in x for x in pasos)
    assert any("vuelve a su estado inicial" in x for x in pasos)
    # conducción continua: la corriente de L no llega a cero en el periodo
    assert e["estado"]["L1"] > D("0.5")
    # media de la salida: entre D·Vin − (1−D)·0,9 V y D·Vin − (1−D)·0,5 V
    pts = r.puntos
    media = sum((b[0] - a[0]) * (a[1] + b[1]) / 2 for a, b in zip(pts, pts[1:])) / T
    assert 6 - D("0.45") < media < 6 - D("0.25"), media
    # fuerza bruta: τ = 2L/R... el par LC (5 kHz, ζ ≈ 0,32) se apaga con τ = 10 T
    assert _cerca(e["estado"], _bruta(c, 150, T / 40), D("1e-6"))


def test_rc_senoidal_contra_fasores():
    f, r_, c_ = D(1000), D(1000), D("1e-7")
    c = Circuit("rc")
    c.add(Component("V1", "V", q("0 V"), {"+": "i", "-": "0"},
                    {"wave": {"type": "sine", "vo": q("2 V"), "va": q("1 V"), "freq": f,
                              "td": D(0)}}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "out"}))
    c.add(Component("C1", "C", q("100 nF"), {"1": "out", "2": "0"}))
    periodo = 1 / f
    # vo = 2 V: la salida no pasa por cero (TR contra TR/2 mide en relativo)
    r = corre(c, Analisis("TRAN", {"mira": "out", "estacionario": str(periodo),
                                   "h": str(periodo / 400)}))
    w = 2 * math.pi * float(f)
    h = 1 / (1 + 1j * w * float(r_ * c_))
    for t, v in r.puntos:
        ex = 2 + abs(h) * math.sin(w * float(t) + math.atan2(h.imag, h.real))
        assert abs(float(v) - ex) < 2e-5, (t, v, ex)


# ----------------------------------------------------------- rehúsos ----

def test_buck_con_diodo_en_discontinua_falla_cerrado():
    with pytest.raises(InvarianteRota):
        corre(buck_diodo("10 uH"), Analisis("TRAN", {"mira": "out", "estacionario": str(T),
                                                     "h": str(T / 40)}))


def test_sin_converger_falla_cerrado():
    with pytest.raises(InvarianteRota, match="sin converger"):
        ST.estacionario(buck_diodo(), T, h=T / 40, max_iter=1)


def _con_onda(onda):
    c = Circuit("x")
    c.add(Component("V1", "V", q("0 V"), {"+": "i", "-": "0"}, {"wave": onda}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "out"}))
    c.add(Component("C1", "C", q("100 nF"), {"1": "out", "2": "0"}))
    return c


@pytest.mark.parametrize("onda", [
    {"type": "pwl", "points": [(D(0), q("0 V")), (D("1e-4"), q("1 V"))]},
    {"type": "sine", "vo": q("0 V"), "va": q("1 V"), "freq": D(1000), "td": D("1e-4")},
    {"type": "sine", "vo": q("0 V"), "va": q("1 V"), "freq": D(1500), "td": D(0)},
    {"type": "pulse", "v1": q("0 V"), "v2": q("1 V"), "td": D(0), "tr": D("1e-6"),
     "tf": D("1e-6"), "width": D("3e-4"), "period": D("7e-4")},
], ids=["pwl", "sine-retardo", "sine-otra-f", "pulse-otro-periodo"])
def test_ondas_no_periodicas_se_rehusan(onda):
    with pytest.raises(EntradaInvalida, match="no periódica"):
        ST.estacionario(_con_onda(onda), D("1e-3"))


def test_pulse_con_periodo_divisor_se_acepta():
    onda = {"type": "pulse", "v1": q("0 V"), "v2": q("1 V"), "td": D(0), "tr": D("1e-6"),
            "tf": D("1e-6"), "width": D("2e-4"), "period": D("5e-4")}
    p = ST.estacionario(_con_onda(onda), D("1e-3"), h=D("5e-6"))
    assert p["residuo"] <= ST.TOL_PERIODICO


def test_otros_rehusos():
    with pytest.raises(EntradaInvalida, match="no divide"):
        ST.estacionario(buck(D("0.4")), T * D("1.5"))
    c = Circuit("r")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="sin C ni L"):
        ST.estacionario(c, T)
    for extra in ({"paso": "adaptativo", "metodo": "BDF2"}, {"ic": {"C1": 1}},
                  {"inicio": "op"}):
        with pytest.raises(EntradaInvalida, match="régimen permanente"):
            corre(buck(D("0.4")), Analisis("TRAN", {"mira": "out", "estacionario": str(T),
                                                   **extra}))
    with pytest.raises(EntradaInvalida, match="periodo > 0"):
        ST.estacionario(buck(D("0.4")), D(0))


def test_lineas_ideales_se_rehusan():
    c = buck(D("0.4"))
    c.add(Component("Z1", "Z", None, {"1": "out", "2": "0", "3": "o2", "4": "0"},
                    {"Z0": q("50 ohm"), "TD": q("1 ns")}))
    c.add(Component("R9", "R", q("50 ohm"), {"1": "o2", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="líneas ideales"):
        ST.estacionario(c, T)


def test_se_puede_cancelar():
    ctl = Control()

    def progreso(e, h, n):
        if e.startswith("TRAN: disparo") and h == 2:
            ctl.cancelar.set()
    ctl.progreso = progreso
    with pytest.raises(SimulacionCancelada):
        corre(buck_diodo(), Analisis("TRAN", {"mira": "out", "estacionario": str(T),
                                              "h": str(T / 40)}), control=ctl)


def test_un_estado_que_no_es_periodico_no_se_entrega(monkeypatch):
    # si el disparo devolviera un estado falso, el periodo sellado no cierra
    real = ST.estacionario

    def falso(*a, **k):
        p = real(*a, **k)
        return {**p, "estado": {r: v * D("1.01") for r, v in p["estado"].items()}}
    monkeypatch.setattr(ST, "estacionario", falso)
    with pytest.raises(InvarianteRota, match="no cierra"):
        corre(buck(D("0.4")), Analisis("TRAN", {"mira": "out", "estacionario": str(T),
                                               "h": str(T / 40), "motor": "rapido"}))
