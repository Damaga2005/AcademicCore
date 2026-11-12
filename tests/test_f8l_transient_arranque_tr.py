# SPDX-License-Identifier: MIT
"""F8-L: convergencia de Newton por paso y arranque de la regla trapezoidal.

Dos defectos del motor transitorio (`mna.transient`), con su regresión:

1. Newton aceptaba el predictor sin iterar cuando el residuo KCL (amperios)
   quedaba por debajo de ``ATOL + RTOL·max|x|`` (cota escalada en voltios).
   En un nodo con conductancia de compañía grande (``2C/h``) eso deja pasar
   ~5·10⁻⁵ V por paso, que se acumulan: un integrador con Rp quedaba a
   ~3·10⁻⁴ relativo a 20 τ, y el error no bajaba con h. Ahora siempre hay al
   menos un paso de Newton con la prueba de paso.
2. TR arrastra ``i_C`` de paso en paso sin amortiguar su error. El estado de
   t = 0 da ``i_C = 0`` (o la corriente DC de la fuente sustituta), que es
   falso con C en lazo con una fuente: el derivador oscilaba ±100 % del pico
   en muestras alternas. Ahora una sonda BE de ``h·10⁻⁶`` (no registrada) da
   ``i_C(0)`` y ``v_L(0)``; si la sonda no termina, el primer paso es BE.
   CI-6 D12 (2026-11-12, ``f8l-transient/1.3``): una C **con** IC (fuente de
   tensión en el estado de t = 0) y una L **con** IC (fuente de corriente) ya
   tienen ``i_C(0)``/``v_L(0)`` exactos de esa solución y la sonda no los pisa:
   el RC con IC sigue la recurrencia de TR al redondeo, sin el error O(δ).

Oráculos independientes del MNA: la recurrencia escalar de cada método para
un RC (derivada a mano), la solución cerrada RL y el coseno del derivador con
`mpmath`. Alcance: circuitos lineales a paso fijo. No cubre paso adaptativo,
no linealidades ni las esquinas de las fuentes PULSE (TR sigue sin reiniciar
con BE en las discontinuidades de la derivada de una fuente).
"""

from __future__ import annotations

from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna import transient as tr_mod
from academic_core.domain.circuits.mna.transient import (
    TransientConfig, TransientResult, TransientStatus, solve_transient,
)
from academic_core.domain.circuits.units import parse_quantity as q

mp.mp.dps = 50

R, C, V = mp.mpf("1e6"), mp.mpf("1e-8"), mp.mpf(5)       # τ = 10 ms, nodo de 1 MΩ
TAU = R * C


def _rc(metodo: str, h: D, pasos: int):
    ckt = Circuit("rc")
    ckt.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    ckt.add(Component("R1", "R", q("1 Mohm"), {"1": "in", "2": "a"}))
    ckt.add(Component("C1", "C", q("10 nF"), {"1": "a", "2": "0"}, {"ic": q("0 V")}))
    res = solve_transient(ckt, TransientConfig(metodo, h * pasos, h, h, h,
                                               D("1e-6"), D("1e-9"), False))
    assert res.status == TransientStatus.COMPLETED, res.diagnostics
    return res


def _recurrencia(metodo: str, h, pasos: int):
    """v_{n+1} de cada método aplicado a τ v' = V − v, v(0) = 0."""
    v, out = mp.mpf(0), [mp.mpf(0)]
    for _ in range(pasos):
        if metodo == "BE":
            v = (v + V * h / TAU) / (1 + h / TAU)
        else:
            a = h / (2 * TAU)
            v = (v * (1 - a) + 2 * a * V) / (1 + a)
        out.append(v)
    return out


@pytest.mark.parametrize("pasos", [500, 1000])
def test_be_sigue_su_recurrencia_exacta_en_un_nodo_de_alta_impedancia(pasos):
    h = D("0.1") / pasos                         # 10 τ en total
    res = _rc("BE", h, pasos)
    esperado = _recurrencia("BE", mp.mpf(str(h)), pasos)
    traj = res.node_trajectory("a")
    peor = max(abs(mp.mpf(str(traj[k])) - esperado[k]) for k in range(pasos + 1))
    assert peor < mp.mpf("1e-25"), peor


@pytest.mark.parametrize("pasos", [500, 1000, 2000])
def test_tr_sigue_su_recurrencia_exacta_con_ic(pasos):
    # D12: con la IC de C, i_C(0) sale exacto de la solución de t = 0 (antes, de
    # la sonda, con error ~10⁻⁹ V; antes aún, 10⁻⁵…10⁻³ V y errático en h)
    h = D("0.1") / pasos
    res = _rc("TR", h, pasos)
    esperado = _recurrencia("TR", mp.mpf(str(h)), pasos)
    traj = res.node_trajectory("a")
    peor = max(abs(mp.mpf(str(traj[k])) - esperado[k]) for k in range(pasos + 1))
    assert peor < mp.mpf("1e-25"), peor
    assert not any("BE probe" in d for d in res.diagnostics)


def test_tr_converge_con_orden_dos_hacia_la_exponencial():
    errs = []
    for pasos in (250, 500, 1000):
        h = D("0.05") / pasos                    # 5 τ
        traj = _rc("TR", h, pasos).node_trajectory("a")
        errs.append(abs(mp.mpf(str(traj[-1])) - V * (1 - mp.exp(-5))))
    for a, b in zip(errs, errs[1:]):
        assert mp.mpf("3.5") < a / b < mp.mpf("4.5"), errs


def _derivador_args(h: D, tstop: D):
    # C en lazo con la fuente a través de la masa virtual: i_C(0⁺) = C·dv/dt ≠ 0
    ckt = Circuit("der")
    ckt.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                      {"wave": {"type": "sine", "vo": q("0 V"), "va": q("1 V"),
                                "freq": D(1000), "td": D(0)}}))
    ckt.add(Component("C1", "C", q("10 nF"), {"1": "in", "2": "n"}, {"ic": q("0 V")}))
    ckt.add(Component("R1", "R", q("10 kohm"), {"1": "n", "2": "out"}))
    ckt.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "out"}))
    return ckt, TransientConfig("TR", tstop, h, h, h, D("1e-3"), D("1e-6"), False)


def _derivador_tr(h: D, tstop: D):
    res = solve_transient(*_derivador_args(h, tstop))
    assert res.status == TransientStatus.COMPLETED, res.diagnostics
    return res


def _peor_relativo(res):
    pico = 2 * mp.pi * 1000 * mp.mpf("1e-4")
    traj = res.node_trajectory("out")
    return max(abs(mp.mpf(str(traj[k])) + pico * mp.cos(2 * mp.pi * 1000 * mp.mpf(str(res.times[k]))))
               for k in range(1, len(traj))) / pico


def test_tr_sin_oscilacion_de_arranque_en_un_lazo_c_fuente():
    # antes: muestras impares a ±100 % del pico, para siempre
    e1 = _peor_relativo(_derivador_tr(D("1e-6"), D("0.0005")))
    e2 = _peor_relativo(_derivador_tr(D("5e-7"), D("0.0005")))
    w_h = 2 * mp.pi * 1000 * mp.mpf("1e-6")
    assert e1 < w_h ** 2 / 6 * mp.mpf("1.1"), e1      # error intrínseco de TR
    assert mp.mpf("3.5") < e1 / e2 < mp.mpf("4.5"), (e1, e2)


def test_rl_con_ic_tr_toma_v_l_exacto_y_sigue_la_exponencial():
    # V = 1 V, R = 1 kΩ, L = 10 mH ⇒ τ = 10 µs, i_L(0) = 0
    ckt = Circuit("rl")
    ckt.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    ckt.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "a"}))
    ckt.add(Component("L1", "L", q("10 mH"), {"1": "a", "2": "0"}, {"ic": q("0 A")}))
    h = D("1e-7")
    res = solve_transient(ckt, TransientConfig("TR", D("5e-5"), h, h, h, D("1e-6"), D("1e-12"), False))
    assert res.status == TransientStatus.COMPLETED, res.diagnostics
    assert not any("BE probe" in d for d in res.diagnostics)     # D12: v_L(0) exacto
    il = res.inductor_current("L1")
    tau = mp.mpf("1e-5")
    for k in (1, 2, 10, 100, 500):
        exacto = (1 - mp.exp(-mp.mpf(str(res.times[k])) / tau)) / 1000
        # TR: error global ~ (h/τ)²/12 relativo a I∞ = 1 mA
        assert abs(mp.mpf(str(il[k])) - exacto) < mp.mpf("1e-3") * mp.mpf("1e-4"), k


def _sin_sonda(monkeypatch):
    original = tr_mod.solve_transient

    def sin_sonda(circuit, config, observer=None, **kw):
        if kw.get("_probe"):
            return TransientResult(status=TransientStatus.DIVERGED, diagnostics=("simulada",))
        return original(circuit, config, observer, **kw)

    monkeypatch.setattr(tr_mod, "solve_transient", sin_sonda)
    return original


def test_si_la_sonda_no_termina_el_primer_paso_tr_es_be(monkeypatch):
    # RC con un escalón en t = 0⁺ y C SIN IC (desde D12 la sonda solo se usa
    # para las C/L sin IC): el estado de t=0 es único, falta i_C(0) para TR
    original = _sin_sonda(monkeypatch)
    h = D("0.0001")
    ckt = Circuit("rc")
    ckt.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                      {"wave": {"type": "pwl", "points": ((D(0), q("0 V")), (h, q("5 V")),
                                                          (h * 1000, q("5 V")))}}))
    ckt.add(Component("R1", "R", q("1 Mohm"), {"1": "in", "2": "a"}))
    ckt.add(Component("C1", "C", q("10 nF"), {"1": "a", "2": "0"}))
    res = original(ckt, TransientConfig("TR", h * 500, h, h, h, D("1e-6"), D("1e-9"), False))
    assert res.status == TransientStatus.COMPLETED
    assert any("first step BE" in d for d in res.diagnostics)
    assert res.stats["be_startup_steps"] == 1
    # rampa de un paso y luego TR: a ~5 τ queda cerca de la exponencial retrasada h/2
    v_fin = mp.mpf(str(res.node_trajectory("a")[-1]))
    assert abs(v_fin - V * (1 - mp.exp(-(mp.mpf("0.05") - mp.mpf("0.00005")) / TAU))) < mp.mpf("1e-3")


def test_si_la_sonda_no_termina_y_t0_no_es_unico_falla_cerrado(monkeypatch):
    # derivador: V(out) en t=0 no lo fija el circuito DC sustituto
    original = _sin_sonda(monkeypatch)
    res = original(*_derivador_args(D("5e-7"), D("0.0005")))
    assert res.status == TransientStatus.INVALID
    assert any("not unique" in d for d in res.diagnostics)


@pytest.mark.parametrize("metodo", ["BE", "TR", "BDF2"])
def test_t0_no_unico_toma_vo_de_la_sonda(metodo):
    # derivador con senoide: Vo(0⁺) = −R·C·ω·Va = −0,6283 V (antes salía 0)
    ckt, cfg = _derivador_args(D("5e-7"), D("0.00001"))
    res = solve_transient(ckt, TransientConfig(metodo, cfg.tstop, cfg.h_init, cfg.h_min,
                                               cfg.h_max, cfg.reltol, cfg.abstol, False))
    assert res.status == TransientStatus.COMPLETED, res.diagnostics
    assert any("not unique" in d for d in res.diagnostics)
    pico = 2 * mp.pi * 1000 * mp.mpf("1e-4")
    assert abs(mp.mpf(str(res.node_trajectory("out")[0])) + pico) < mp.mpf("1e-9")
