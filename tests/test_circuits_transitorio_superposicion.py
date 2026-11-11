# SPDX-License-Identifier: MIT
"""L6 (2026-11-10, decimonovena tanda): una `exp` junto a un pulso periódico en un
tramo sin final, que antes se rehusaba («no se repite(n) nunca junto al periodo»).

La red es lineal y se resuelve por superposición (`transitorio_ondas._superpone`).
Oráculo: la EDO del RC resuelta **a mano intervalo a intervalo** en mpmath, con la
fuente entera (pulso + exponencial a la vez, sin superponer nada):

    v' = (f(t) − v)/τ,  f(t) = K + Σ A_j·e^{−α_j·(t − t₀)}
    v(t) = K + Σ A_j/(1 − α_j·τ)·e^{−α_j·(t − t₀)} + (v₀ − K − Σ A_j/(1 − α_j·τ))·e^{−(t − t₀)/τ}

No prueba: órdenes > 2, un PWL que se repite junto a la exp (mismo camino, sin
oráculo propio aquí), tramos que no empiezan en 0 (la suma no se contrasta dentro
del motor en ese caso; se dice en la traza), ni diodos (van bajo demanda).
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits import transitorio_ondas as O
from academic_core.domain.circuits.circuits import transitorio_periodico as P
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.units import parse_quantity as q


@pytest.fixture(autouse=True)
def _dps():
    previa = mp.mp.dps
    mp.mp.dps = 60
    yield
    mp.mp.dps = previa


# R1 = 1 kΩ, C1 = 1 µF (τ = 1 ms). V1: pulso 0 → 2 V, ancho 1 ms, periodo 2 ms.
# I1 entra en b: exp 0 → 1 mA con τ1 = 0,5 ms desde 0 y vuelve desde td2 = 5 ms
# con τ2 = 0,25 ms. En b, la I equivale a una tensión R·i(t) en serie.
# (funciones y no constantes: una constante de módulo se quedaría a las 15 cifras
# de mpmath al importar)
def _c(nombre):
    return mp.mpf({"TAU": "0.001", "T1": "0.0005", "T2": "0.00025", "TD2": "0.005"}[nombre])


def _red(v0_pulso="0", ancho="0.001", per="0.002"):
    k = Circuit("rc")
    k.add(Component("V1", "V", q("0 V"), {"+": "a", "-": "0"},
                    {"wave": {"type": "pulse", "v1": q(f"{v0_pulso} V"), "v2": q("2 V"),
                              "td": D(0), "tr": D(0), "tf": D(0), "width": D(ancho),
                              "period": D(per)}}))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "b", "2": "0"}))
    k.add(Component("I1", "I", q("0 A"), {"+": "b", "-": "0"},
                    {"wave": {"type": "exp", "v1": q("0 A"), "v2": q("1 mA"), "td1": D(0),
                              "tau1": D("0.0005"), "td2": D("0.005"), "tau2": D("0.00025")}}))
    return k


def _signo_fuente_i():
    """El convenio de la I (¿entra o sale de «+»?) se calibra con el propio motor
    en un caso sin pulso ni dinámica que importe: solo fija el signo del oráculo."""
    k = Circuit("cal")
    k.add(Component("R1", "R", q("1 kohm"), {"1": "b", "2": "0"}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "b", "2": "0"}))
    k.add(Component("I1", "I", q("1 mA"), {"+": "b", "-": "0"}))
    sol = T.solve_transitorio([T.Tramo(k, F(0), None)], "C1", T.EstadoInicial("valor", F(0)),
                              Traza())
    return 1 if sol.evalua(D("0.02")) > 0 else -1


def _mano(t_fin, v0=mp.mpf(0), signo=1):
    """v_C(t_fin) encadenando intervalos donde el pulso es constante."""
    cortes = sorted({mp.mpf(k) / 1000 for k in range(0, int(t_fin * 1000) + 2)} | {_c("TD2")})
    t, v = mp.mpf(0), v0
    for c in cortes[1:]:
        fin = min(c, t_fin)
        if fin <= t:
            continue
        fase = int(mp.floor(t * 1000 + mp.mpf("1e-30")))
        k = mp.mpf(2) if fase % 2 == 0 else mp.mpf(0)
        # R·i(t) con origen en t: 1·(1 − e^{−t/τ1}) [V] y, desde td2, −1·(1 − e^{−(t − td2)/τ2})
        k += signo * 1
        exps = [(-signo * mp.exp(-t / _c("T1")), 1 / _c("T1"))]
        if t >= _c("TD2"):
            k -= signo * 1
            exps.append((signo * mp.exp(-(t - _c("TD2")) / _c("T2")), 1 / _c("T2")))
        part = [(a / (1 - al * _c("TAU")), al) for a, al in exps]
        libre = v - k - sum(a for a, _al in part)
        dt = fin - t
        v = k + sum(a * mp.exp(-al * dt) for a, al in part) + libre * mp.exp(-dt / _c("TAU"))
        t = fin
        if t >= t_fin:
            break
    return v


@pytest.fixture(scope="module")
def resuelto():
    tz = Traza()
    sol = T.solve_transitorio([T.Tramo(_red(), F(0), None)], "C1",
                              T.EstadoInicial("valor", F(1, 4)), tz)
    return sol, tz, _signo_fuente_i()


def test_ya_no_se_rehusa_y_dice_como(resuelto):
    sol, tz, _s = resuelto
    assert any("superposición" in p.regla for p in tz.pasos)
    assert sol.tramos[-1].t_fin is None and len(sol.tramos[-1].terminos) == 2
    assert any("(superposición) contra transitorio numérico" in p.regla for p in tz.pasos)


@pytest.mark.parametrize("t", ["0", "0.0003", "0.001", "0.0017", "0.0049", "0.005",
                               "0.0053", "0.0105", "0.0502", "0.4007"])
def test_contra_la_edo_a_mano_con_la_fuente_entera(resuelto, t):
    sol, _tz, signo = resuelto
    esperado = _mano(mp.mpf(t), mp.mpf(1) / 4, signo)
    assert abs(mp.mpf(str(sol.evalua(D(t)))) - esperado) < mp.mpf(10) ** -38, (t, esperado)


def test_la_exp_pesa_no_es_solo_el_pulso(resuelto):
    """Si la mitad B se perdiera, el valor en 0,3 ms cambiaría en ~0,06 V."""
    sol, _tz, signo = resuelto
    con = _mano(mp.mpf("0.0003"), mp.mpf(1) / 4, signo)
    sin = mp.mpf(2) + (mp.mpf(1) / 4 - 2) * mp.exp(-mp.mpf("0.3"))
    assert abs(con - sin) > mp.mpf("0.03")
    assert abs(mp.mpf(str(sol.evalua(D("0.0003")))) - sin) > mp.mpf("0.03")


def test_metamorfica_el_estado_inicial_solo_entra_en_la_mitad_periodica():
    """x(t; v0) − x(t; 0) = v0·e^{−t/τ}: lo libre va entero con la mitad A."""
    a = T.solve_transitorio([T.Tramo(_red(), F(0), None)], "C1",
                            T.EstadoInicial("valor", F(3)), Traza())
    b = T.solve_transitorio([T.Tramo(_red(), F(0), None)], "C1",
                            T.EstadoInicial("valor", F(0)), Traza())
    for t in ("0.0004", "0.0031"):
        dif = mp.mpf(str(a.evalua(D(t)))) - mp.mpf(str(b.evalua(D(t))))
        assert abs(dif - 3 * mp.exp(-mp.mpf(t) / _c("TAU"))) < mp.mpf(10) ** -40


def test_solo_fuentes_anula_las_demas_y_respeta_las_dependientes():
    k = _red()
    k.add(Component("E1", "E", q("2"), {"+": "z", "-": "0"}, {"cp": "b", "cn": "0"}))
    solo_b = O._solo_fuentes(k, {"I1"}, "B")
    por_ref = {c.ref: c for c in solo_b.components}
    assert por_ref["V1"].value.to_base() == 0 and "wave" not in (por_ref["V1"].parameters or {})
    assert por_ref["I1"].parameters["wave"]["type"] == "exp"
    assert por_ref["E1"] is next(c for c in k.components if c.ref == "E1")


def test_con_final_sigue_por_trozos_sin_superponer():
    tz = Traza()
    sol = T.solve_transitorio([T.Tramo(_red(), F(0), F(3, 1000))], "C1",
                              T.EstadoInicial("valor", F(1, 4)), tz)
    assert not any("superposición" in p.regla for p in tz.pasos)
    esperado = _mano(mp.mpf("0.0025"), mp.mpf(1) / 4, _signo_fuente_i())
    assert abs(mp.mpf(str(sol.evalua(D("0.0025")))) - esperado) < mp.mpf(10) ** -38


def test_la_suma_mal_hecha_no_pasa_el_contraste(monkeypatch):
    """Si la mitad B llevara la exponencial al doble, el TR de la red entera lo ve."""
    real = O._solo_fuentes

    def torcida(circuito, vivas, nombre):
        out = real(circuito, vivas, nombre)
        if nombre != "B":
            return out
        doble = Circuit(out.name)
        for c in out.components:
            if c.ref == "I1":
                onda = dict(c.parameters["wave"], v2=q("2 mA"))
                doble.add(Component(c.ref, c.type, c.value, dict(c.pins), {"wave": onda}))
            else:
                doble.add(c)
        return doble
    monkeypatch.setattr(O, "_solo_fuentes", torcida)
    with pytest.raises(InvarianteRota, match="superposición"):
        T.solve_transitorio([T.Tramo(_red(), F(0), None)], "C1",
                            T.EstadoInicial("valor", F(1, 4)), Traza())


def test_una_mitad_b_con_fuentes_periodicas_no_se_resuelve(monkeypatch):
    """Guarda: si en la mitad B quedara el pulso, la superposición se llamaría a sí
    misma sin fin; se rehúsa antes."""
    real = O._solo_fuentes
    monkeypatch.setattr(O, "_solo_fuentes", lambda circuito, vivas, nombre: real(
        circuito, vivas | {"V1"} if nombre == "B" else vivas, nombre))
    with pytest.raises(InvarianteRota, match="mitad B"):
        T.solve_transitorio([T.Tramo(_red(), F(0), None)], "C1",
                            T.EstadoInicial("valor", F(1, 4)), Traza())


def test_el_plan_dice_que_fuentes_no_se_repiten():
    with pytest.raises(P.SinPeriodoComun) as info:
        P.plan_periodico(_red(), D(0), None)
    assert info.value.refs == ["I1"]
    assert P.plan_periodico(_red(), D(0), D("0.003")) is None
