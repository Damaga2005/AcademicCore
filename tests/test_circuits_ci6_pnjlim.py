# SPDX-License-Identifier: MIT
"""CI-6 §8.3: `pnjlim` (limitación del paso de Newton en uniones pn).

Oráculos:

- la regla de SPICE3 (`DEVpnjlim`) reescrita aquí en coma flotante con
  `math.log`, en una rejilla de (vnew, vold) — otra implementación, otra
  aritmética;
- Lambert W (`mpmath`, 40 cifras) para el diodo en serie con una R;
- el Newton **sin** limitar donde converge: con `pnjlim` sale la misma raíz;
- la KCL con el ensamblado propio de `sim_op.verifica_no_lineal` (otro
  código que el estampado del motor) donde solo converge con `pnjlim`.

Límites: un corpus aleatorio con semilla fija (diodos en redes de R); los
BJT, en dos circuitos. Que la opción por defecto deja el motor certificado
igual lo prueban sus propias pruebas (no cambian) y aquí que la procedencia
no lleva la marca.
"""

from __future__ import annotations

import math
import random
from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_op
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna import pnjlim as P
from academic_core.domain.circuits.mna.nonlinear import NonlinearStatus, solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q

VT = "0.025852"

@pytest.fixture(autouse=True)
def _precision_mpmath():
    """Precisión de los oráculos sin tocar la global de mpmath para otras pruebas."""
    previa = mp.mp.dps
    mp.mp.dps = 40
    yield
    mp.mp.dps = previa



def _pnjlim_float(vnew, vold, vt, vcrit):
    """SPICE3 DEVpnjlim, sin el contador `icheck`."""
    if vnew > vcrit and abs(vnew - vold) > 2 * vt:
        if vold > 0:
            arg = 1 + (vnew - vold) / vt
            return vold + vt * math.log(arg) if arg > 0 else vcrit
        return vt * math.log(vnew / vt)
    return vnew


@pytest.mark.parametrize("i_s", ["1e-14", "1e-9", "1e-18"])
def test_pnjlim_igual_que_spice_en_coma_flotante(i_s):
    vt = D(VT)
    vc = P.vcrit(vt, D(i_s))
    vcf = float(vt) * math.log(float(vt) / (math.sqrt(2) * float(i_s)))
    assert abs(float(vc) - vcf) < 1e-12
    vals = [-5, -0.5, 0, 0.1, 0.3, 0.6, 0.65, 0.7, 0.8, 1, 2, 10, 100, 5000]
    for vnew in vals:
        for vold in vals:
            a = float(P.pnjlim(D(str(vnew)), D(str(vold)), vt, vc))
            b = _pnjlim_float(vnew, vold, float(vt), float(vc))
            assert abs(a - b) <= 1e-12 * max(1, abs(b)), (vnew, vold)


def test_factor_limita_la_union_que_manda_y_respeta_las_demas():
    vt = D(VT)
    vc = P.vcrit(vt, D("1e-14"))
    x = (D("0.5"), D(0), D(3))
    dx = (D(10), D(0), D(1))
    uniones = [(0, None, 1, vt, vc), (2, 1, 1, vt, vc)]
    a = P.factor(x, dx, uniones)
    assert 0 < a < 1
    v0 = x[0] + a * dx[0]
    vlim0 = P.pnjlim(x[0] + dx[0], x[0], vt, vc)
    vlim2 = P.pnjlim(x[2] + dx[2], x[2], vt, vc)
    # la que manda queda justo en su límite; la otra no pasa del suyo
    assert abs(v0 - vlim0) < D("1e-25")
    assert x[2] + a * dx[2] <= vlim2 + D("1e-25")
    # paso que baja la unión, o dentro del límite: no se toca
    assert P.factor(x, (D(-10), D(0), D(0)), uniones) == 1
    assert P.factor(x, (D("0.01"), D(0), D(0)), uniones) == 1
    # PNP: la unión es V(−) − V(+)
    assert P.factor((D(0), D(0)), (D(-10), D(0)), [(0, None, -1, vt, vc)]) < 1
    assert P.factor((D(0), D(0)), (D(10), D(0)), [(0, None, -1, vt, vc)]) == 1


def _diodo(c, ref, a, k, i_s="1e-14", n="1"):
    c.add(Component(ref, "D", None, {"A": a, "K": k},
                    {"Is": q(f"{i_s} A"), "n": q(n), "Vt": q(f"{VT} V")}))


def serie(v, r, i_s="1e-14"):
    c = Circuit("d")
    c.add(Component("V1", "V", q(f"{v} V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q(f"{r} ohm"), {"1": "a", "2": "b"}))
    _diodo(c, "D1", "b", "0", i_s)
    return c


def lambert(V, R, Is):
    nvt = mp.mpf(VT)
    V, R, Is = mp.mpf(V), mp.mpf(R), mp.mpf(Is)
    i = nvt / R * mp.lambertw(Is * R / nvt * mp.exp((V + Is * R) / nvt)).real - Is
    return V - i * R


def _vb(res):
    return next(nv.voltage.to_base() for nv in res.node_voltages if nv.node == "b")


@pytest.mark.parametrize("v,r", [(5000, 10), (5000, 1), (500, "0.1"), (1000, 100)])
def test_pnjlim_converge_donde_newton_no_y_da_lambert(v, r):
    c = serie(v, r)
    sin = solve_nonlinear_dc(c)
    con = solve_nonlinear_dc(c, limit_junctions=True)
    assert con.status == NonlinearStatus.CONVERGED
    assert abs(float(_vb(con)) - float(lambert(v, r, "1e-14"))) < 1e-9
    assert "junction_limiting=pnjlim" in con.provenance["warnings"]
    if sin.status == NonlinearStatus.CONVERGED:
        assert abs(_vb(sin) - _vb(con)) < D("1e-9")


def test_por_defecto_no_limita():
    r = solve_nonlinear_dc(serie(5, 1000))
    assert "junction_limiting=pnjlim" not in r.provenance["warnings"]
    assert solve_nonlinear_dc(serie(5000, 10)).status != NonlinearStatus.CONVERGED


def _red(rng):
    c = Circuit("r")
    nn = rng.randint(2, 4)
    nodos = [f"n{i}" for i in range(nn)]
    c.add(Component("V1", "V", q(f"{rng.choice([5, 50, 500, 5000])} V"),
                    {"+": "n0", "-": "0"}))
    k = 1
    for i in range(1, nn):
        c.add(Component(f"R{k}", "R", q(f"{rng.choice([0.1, 1, 10, 1000])} ohm"),
                        {"1": nodos[i - 1], "2": nodos[i]}))
        k += 1
    for j in range(rng.randint(1, 3)):
        a = rng.choice(nodos[1:])
        b = rng.choice(nodos[1:] + ["0"])
        _diodo(c, f"D{j + 1}", a, "0" if a == b else b,
               rng.choice(["1e-9", "1e-14", "1e-18"]), rng.choice(["1", "2"]))
    c.add(Component(f"R{k}", "R", q("1 kohm"), {"1": nodos[-1], "2": "0"}))
    return c


def test_corpus_aleatorio_misma_raiz_y_kcl_propia():
    rng = random.Random(1)
    gana = iguales = 0
    for _ in range(80):
        c = _red(rng)
        sin = solve_nonlinear_dc(c)
        con = solve_nonlinear_dc(c, limit_junctions=True)
        ok_sin = sin.status == NonlinearStatus.CONVERGED
        ok_con = con.status == NonlinearStatus.CONVERGED
        assert ok_con or not ok_sin, "pnjlim no debe perder un caso que Newton resuelve"
        if ok_sin:
            a = {nv.node: nv.voltage.to_base() for nv in sin.node_voltages}
            b = {nv.node: nv.voltage.to_base() for nv in con.node_voltages}
            assert all(abs(a[n] - b[n]) <= D("1e-9") * max(1, abs(a[n])) for n in a)
            iguales += 1
        elif ok_con:
            v, i = sim_op._resultado_a_dicts(con)
            disp = sim_op.dispositivos(c, v)
            kcl, _pot, bal, bruto = sim_op.verifica_no_lineal(c, v, i, disp)
            # la tolerancia del certificado del motor (ATOL + RTOL·máx(1, |x|)):
            # con 5 kV la KCL admite µA; `sim_op` exige 10⁻⁹ A absolutos y con
            # esos circuitos falla cerrado (InvarianteRota), no da un OP
            escala = max([D(1)] + [abs(x) for x in v.values()])
            assert kcl <= D("1e-12") + D("1e-9") * escala
            assert abs(bal) <= D("1e-9") * escala * bruto
            gana += 1
    # medido con esta semilla: 22 rescatados, 58 iguales, 0 perdidos
    assert gana == 22 and iguales == 58


def _bjt(v, rb="100 kohm", pol="NPN"):
    c = Circuit("q")
    s = 1 if pol == "NPN" else -1
    c.add(Component("V1", "V", q(f"{s * v} V"), {"+": "cc", "-": "0"}))
    c.add(Component("R1", "R", q(rb), {"1": "cc", "2": "b"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "cc", "2": "c"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": pol, "Is": q("1e-15 A"), "Bf": q("100"), "Br": q("1"),
                     "Nf": q("1"), "Nr": q("1"), "Vt": q(f"{VT} V")}))
    return c


@pytest.mark.parametrize("pol", ["NPN", "PNP"])
@pytest.mark.parametrize("v,rb", [(12, "100 kohm"), (1000, "10 ohm")])
def test_bjt_con_pnjlim_misma_solucion(pol, v, rb):
    c = _bjt(v, rb, pol)
    con = solve_nonlinear_dc(c, limit_junctions=True)
    assert con.status == NonlinearStatus.CONVERGED
    vv, ii = sim_op._resultado_a_dicts(con)
    kcl, _pot, bal, bruto = sim_op.verifica_no_lineal(c, vv, ii, sim_op.dispositivos(c, vv))
    assert kcl <= sim_op.TOL_KCL and abs(bal) <= sim_op.TOL_KCL * bruto
    sin = solve_nonlinear_dc(c)
    if sin.status == NonlinearStatus.CONVERGED:
        a = sim_op._resultado_a_dicts(sin)[0]
        assert all(abs(a[n] - vv[n]) < D("1e-9") * max(1, abs(a[n])) for n in a)


def test_corre_usa_pnjlim_como_rescate_y_lo_dice():
    r = corre(serie(5000, 10), Analisis("OP"))
    assert r.medidas["rescate"] == "Newton con pnjlim"
    assert abs(float(dict(r.puntos)["b"]) - float(lambert(5000, 10, "1e-14"))) < 1e-9
    pasos = " ".join(p.regla for p in r.traza.pasos)
    assert "no converge" in pasos and "pnjlim" in pasos


def test_uniones_del_bjt_be_y_bc_con_su_polaridad():
    from types import SimpleNamespace

    from academic_core.domain.circuits.mna.bjt import extract_bjt_params
    from academic_core.domain.circuits.mna.diode import extract_diode_params
    q1 = _bjt(12, pol="PNP").components[-1]
    d1 = serie(5, 100).components[-1]
    sis = SimpleNamespace(b_index={"Q1": 0}, e_index={"Q1": None}, c_index={"Q1": 1},
                          a_index={"D1": 2}, k_index={"D1": None})
    u = P.uniones_de(sis, {"D1": extract_diode_params(d1)}, {"Q1": extract_bjt_params(q1)})
    assert [(ip, im, s) for ip, im, s, _vt, _vc in u] == [(2, None, 1), (0, None, -1), (0, 1, -1)]
    # la B–C manda: un paso que la enciende de golpe (PNP: V(C) − V(B) sube 10 V)
    x = (D(0), D(0), D(0))
    a = P.factor(x, (D(0), D(10), D(0)), u)
    assert 0 < a < D("0.1")
