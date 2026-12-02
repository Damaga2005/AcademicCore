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

Conducción **discontinua** (2026-12-02): el disparo converge, pero el
trapecio (TR) oscila cuando el diodo se corta y su Newton diverge con pasos
finos; con TR el análisis da **AC-SIM-006** con arreglos (se prueba que el
primero, Gear con paso 4 veces menor, funciona), y con BDF2 el régimen
permanente se contrasta con la fuerza bruta, con el balance de carga del
condensador (media de i_L = media de v_out / R en un periodo, una identidad
física que el disparo no usa) y con la firma de la discontinua (i_L ≈ 0 en
parte del periodo).

Límites: un buck con diodo en continua y otro en discontinua. Las excitaciones tienen que ser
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

def test_discontinua_con_trapecio_da_ac_sim_006_y_el_arreglo_funciona():
    a = Analisis("TRAN", {"mira": "out", "estacionario": str(T), "h": str(T / 40)})
    with pytest.raises(ST.SimulacionOscilacion) as exc:
        corre(buck_diodo("10 uH"), a)
    assert exc.value.code == "AC-SIM-006" and "discontinua" in str(exc.value)
    assert exc.value.arreglos[0]["metodo"] == "BDF2"
    from academic_core.domain.circuits.circuits.sim_arreglos import aplica, aplicables
    assert aplicables(buck_diodo("10 uH"), a, exc.value.arreglos) == list(exc.value.arreglos)
    c, a2 = aplica(buck_diodo("10 uH"), a, exc.value.arreglos[0])
    r = corre(c, a2)
    assert r.segundo == "BDF2 contra BDF2/2"
    assert r.medidas["estacionario"]["residuo"] <= ST.TOL_PERIODICO


def test_diagnostico_no_culpa_al_trapecio_si_be_tampoco_converge(monkeypatch):
    """Si el mismo trozo con BE tampoco converge, sigue el error genérico."""
    from academic_core.domain.circuits.mna import transient as MT
    real = MT.solve_transient

    def falla_be(circ, cfg, *a, **k):
        res = real(circ, cfg, *a, **k)
        if cfg.method == "BE":
            import dataclasses
            return dataclasses.replace(res, status=MT.TransientStatus.DIVERGED)
        return res
    monkeypatch.setattr(MT, "solve_transient", falla_be)
    with pytest.raises(InvarianteRota, match="diverged"):
        corre(buck_diodo("10 uH"), Analisis("TRAN", {"mira": "out", "estacionario": str(T),
                                                     "h": str(T / 40)}))


def test_discontinua_con_gear_fuerza_bruta_balance_y_firma():
    c = buck_diodo("10 uH")
    h = T / 100
    r = corre(c, Analisis("TRAN", {"mira": "out", "estacionario": str(T), "h": str(h),
                                   "metodo": "BDF2"}))
    e = r.medidas["estacionario"]
    assert e["residuo"] <= ST.TOL_PERIODICO and e["cierre"] <= ST.TOL_PERIODICO * 10
    # fuerza bruta: 60 periodos desde reposo con el mismo método y paso (a los 50
    # el estado ya no se mueve en la 10.ª cifra; medido el 2026-12-02)
    bruta = ST.integra(c, tstop=T * 60, h=h, metodo="BDF2")
    assert _cerca(e["estado"], dict(zip(["C1", "L1"], ST._estado_de(c, bruta, ["C1", "L1"]))),
                  D("1e-6"))
    # un periodo desde el estado periódico: trayectorias de v_out e i_L
    per = ST.integra(c, tstop=T, h=h, metodo="BDF2",
                     ic={k: str(v) for k, v in e["estado"].items()})
    ts, vo, il = per["tiempos"], per["nudos"]["out"], per["corrientes"]["L1"]

    def media(ys):
        return sum((b - a) * (x + y) / 2 for a, b, x, y in zip(ts, ts[1:], ys, ys[1:])) / T
    # balance de carga del condensador en régimen permanente: ∫ i_C = 0
    assert abs(media(il) - media(vo) / 5) <= D("2e-3") * media(il), (media(il), media(vo) / 5)
    # firma de la discontinua: i_L casi nula durante más del 10 % del periodo
    pico = max(il)
    nulos = sum(1 for x in il if abs(x) < pico * D("1e-3"))
    assert pico > 1 and nulos > len(il) // 10, (pico, nulos, len(il))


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


def test_lineas_con_paso_mayor_que_td_se_rehusan_con_arreglo():
    """Desde el 2026-12-02 el régimen permanente admite líneas
    (`test_circuits_ci6_estacionario_lineas.py`); lo que se rehúsa es un paso
    mayor que TD (la historia de Branin no llegaría a tiempo), con el arreglo."""
    c = buck(D("0.4"))
    c.add(Component("Z1", "Z", None, {"1": "out", "2": "0", "3": "o2", "4": "0"},
                    {"Z0": q("50 ohm"), "TD": q("1 ns")}))
    c.add(Component("R9", "R", q("50 ohm"), {"1": "o2", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="paso") as exc:
        ST.estacionario(c, T)
    assert {"h": "1E-9"} in exc.value.arreglos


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
