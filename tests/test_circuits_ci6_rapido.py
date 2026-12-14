# SPDX-License-Identifier: MIT
"""CI-6 §8.15: el motor rápido (`mna.rapido`) y su uso en `corre`.

Oráculos, ninguno el propio motor:

- la LU dispersa en coma flotante frente a `solve_exact` (fracciones) en
  sistemas aleatorios reales y complejos;
- OP frente a `solve_linear_dc` (fracciones) con E, G, H, F, O, T, I;
- AC frente a `frequency_response` (motor de CA en Decimal de 50 cifras) y
  frente a la fórmula cerrada del RC;
- transitorio frente a `solve_transient` (Decimal, mismo método) y frente a
  la carga exacta del RC (el error de TR baja como h²);
- en `corre`: la misma petición con `motor="exacto"` y `motor="rapido"`;
- los segundos caminos de `corre` con el motor rápido **detectan** un motor
  rápido estropeado (se estropea a propósito con monkeypatch).

Límites: son casos concretos (y semillas fijas); prueban esos casos, no la
doble precisión en general. El motor rápido no acota su error de redondeo.
"""

from __future__ import annotations

import cmath
import math
import random
from decimal import Decimal as D
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_mc
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna import rapido as R
from academic_core.domain.circuits.mna.linear import LinearSolveStatus, solve_exact
from academic_core.domain.circuits.units import parse_quantity as q


def escalera(n: int, condensadores: bool = False) -> Circuit:
    c = Circuit(f"escalera{n}")
    c.add(Component("V1", "V", q("1 V"), {"+": "n0", "-": "0"},
                    {"wave": {"type": "step", "v1": q("0 V"), "v2": q("1 V"), "t0": D(0)}}
                    if condensadores else {}, {}))
    for i in range(n):
        c.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": f"n{i}", "2": f"n{i + 1}"}))
        if condensadores:
            c.add(Component(f"C{i + 1}", "C", q("1 nF"), {"1": f"n{i + 1}", "2": "0"}))
        else:
            c.add(Component(f"R{1000 + i}", "R", q("10 kohm"), {"1": f"n{i + 1}", "2": "0"}))
    return c


def _cerca(a: float, b: float, rel: float = 1e-12, abs_: float = 1e-15) -> bool:
    return abs(a - b) <= rel * max(abs(a), abs(b)) + abs_


# ------------------------------------------------------------- LU dispersa --

@pytest.mark.parametrize("semilla", range(30))
@pytest.mark.parametrize("complejo", [False, True])
def test_lu_dispersa_frente_a_fracciones(semilla, complejo):
    rng = random.Random(semilla)
    n = rng.randint(1, 15)
    filas = []
    for i in range(n):
        f = {}
        for j in range(n):
            if i == j or rng.random() < 0.3:
                v = rng.randint(-9, 9) or 1
                f[j] = complex(v, rng.randint(-5, 5)) if complejo else float(v)
        filas.append(f)
    b = [float(rng.randint(-9, 9)) for _ in range(n)]
    if complejo:
        # el exacto: parte real e imaginaria como sistema real 2n×2n
        a2 = [[Fraction(0)] * (2 * n) for _ in range(2 * n)]
        for i, f in enumerate(filas):
            for j, v in f.items():
                a2[i][j] = Fraction(v.real)
                a2[i][n + j] = Fraction(-v.imag)
                a2[n + i][j] = Fraction(v.imag)
                a2[n + i][n + j] = Fraction(v.real)
        ex = solve_exact(a2, [Fraction(x) for x in b] + [Fraction(0)] * n)
    else:
        ex = solve_exact([[Fraction(f.get(j, 0)) for j in range(n)] for f in filas],
                         [Fraction(x) for x in b])
    if ex.status is not LinearSolveStatus.UNIQUE:
        with pytest.raises(R.SingularRapido):
            R.factoriza(filas).resuelve(b)
        return
    try:
        x = R.factoriza(filas).resuelve(b)
    except R.SingularRapido:
        pytest.fail("singular en coma flotante y regular en fracciones")
    for i in range(n):
        ref = complex(float(ex.solution[i]), float(ex.solution[n + i])) if complejo \
            else float(ex.solution[i])
        assert abs(x[i] - ref) <= 1e-9 * max(1.0, abs(ref))
    assert R.residuo_relativo(filas, x, b) < 1e-14


def test_lu_singular_y_casos_limite():
    with pytest.raises(R.SingularRapido):
        R.factoriza([{0: 1.0, 1: 2.0}, {0: 2.0, 1: 4.0}]).resuelve([1.0, 2.0])
    with pytest.raises(R.SingularRapido):
        R.factoriza([{0: 1.0}, {}])
    with pytest.raises(R.SingularRapido):
        R.factoriza([{}])
    assert R.factoriza([{1: 2.0}, {0: 4.0}]).resuelve([2.0, 8.0]) == [2.0, 1.0]
    with pytest.raises(ValueError):
        R.factoriza([{3: 1.0}])
    # casi singular: el umbral relativo lo declara, no devuelve basura
    with pytest.raises(R.SingularRapido):
        R.factoriza([{0: 1.0, 1: 1.0}, {0: 1.0, 1: 1.0 + 1e-15}])


# --------------------------------------------------------------------- OP --

def _mixto() -> Circuit:
    c = Circuit("mixto")
    add = c.add
    add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    add(Component("R2", "R", q("2 kohm"), {"1": "b", "2": "0"}))
    add(Component("E1", "E", q("3"), {"+": "c", "-": "0"}, {"cp": "b", "cn": "0"}))
    add(Component("R3", "R", q("4 kohm"), {"1": "c", "2": "d"}))
    add(Component("G1", "G", q("0.001 S"), {"+": "d", "-": "0"}, {"cp": "a", "cn": "b"}))
    add(Component("R4", "R", q("3 kohm"), {"1": "d", "2": "0"}))
    add(Component("H1", "H", q("500 ohm"), {"+": "e", "-": "0"}, {"control_ref": "V1"}))
    add(Component("R5", "R", q("1 kohm"), {"1": "e", "2": "f"}))
    add(Component("F1", "F", q("2"), {"+": "f", "-": "0"}, {"control_ref": "E1"}))
    add(Component("R6", "R", q("7 kohm"), {"1": "f", "2": "0"}))
    add(Component("I1", "I", q("1 mA"), {"+": "g", "-": "0"}))
    add(Component("R7", "R", q("1 kohm"), {"1": "g", "2": "m"}))
    add(Component("R8", "R", q("10 kohm"), {"1": "m", "2": "o"}))
    add(Component("O1", "O", None, {"+": "0", "-": "m", "o": "o"}))
    add(Component("T1", "T", q("2"), {"1": "o", "2": "0", "3": "s", "4": "0"}))
    add(Component("R9", "R", q("50 ohm"), {"1": "s", "2": "0"}))
    return c


def test_op_rapido_frente_al_exacto_con_todas_las_piezas_lineales():
    from academic_core.domain.circuits.mna.solver import solve_linear_dc
    c = _mixto()
    ex = solve_linear_dc(c)
    assert ex.status.value == "solved"
    sis = R.ensambla(c)
    x = R.op(sis)
    for nv in ex.node_voltages:
        assert _cerca(sis.tension(x, nv.node), float(nv.voltage.to_base()), 1e-12, 1e-12), nv


def test_dominio_del_motor_rapido():
    c = Circuit("d")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "0"}))
    # el motor rápido ya admite no lineales (Newton flotante); un diodo sin
    # parámetros lo rechaza el extractor certificado, como en el exacto
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    with pytest.raises(InvalidCircuitError, match="diode needs exactly"):
        R.ensambla(c)
    c = Circuit("h")
    c.add(Component("I1", "I", q("1 mA"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    c.add(Component("H1", "H", q("1 ohm"), {"+": "b", "-": "0"}, {"control_ref": "I1"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "b", "2": "0"}))
    with pytest.raises(R.NoSoportado, match="fuente de corriente"):
        R.ensambla(c)
    assert R.conviene(c)[0] is False                    # pequeño y fuera de dominio
    assert R.conviene(escalera(38))[0] is False          # 39 nudos (n0…n38) < 40
    assert R.conviene(escalera(39))[0] is True           # 40 nudos


# --------------------------------------------------------------------- AC --

def _rlc() -> Circuit:
    c = Circuit("rlc")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"}))
    c.add(Component("R1", "R", q("50 ohm"), {"1": "i", "2": "a"}))
    c.add(Component("L1", "L", q("1 mH"), {"1": "a", "2": "b"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "b", "2": "0"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "b", "2": "m"}))
    c.add(Component("R3", "R", q("2 kohm"), {"1": "m", "2": "o"}))
    c.add(Component("C2", "C", q("10 nF"), {"1": "m", "2": "o"}))
    c.add(Component("O1", "O", None, {"+": "0", "-": "m", "o": "o"}))
    return c


def test_ac_rapido_frente_al_motor_de_ca():
    from academic_core.domain.circuits.ac.response import (
        Endpoint, ResponseDefinition, frequency_response,
    )
    from academic_core.domain.circuits.units import Quantity, parse_unit
    c = _rlc()
    fs = ["10", "1000", "5032.9", "1e5", "1e7"]
    d = ResponseDefinition("transfer", (Endpoint("voltage", "i", "0"),
                                        Endpoint("voltage", "o", "0"), "V1"))
    ex = frequency_response(c, d, [Quantity(D(f), parse_unit("Hz")) for f in fs])
    hs = R.barrido_ac(R.ensambla(c), [float(f) for f in fs], "V1", "o", "i")
    for (_f, h), p in zip(hs, ex.points):
        z = complex(float(p.value.value.re), float(p.value.value.im))
        assert abs(h - z) <= 1e-11 * abs(z), (_f, h, z)


def test_ac_rapido_frente_a_la_formula_del_rc():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "o"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    sis = R.ensambla(c)
    for f in (0.1, 159.15494309189535, 1e4, 1e9):
        (_f, h), = R.barrido_ac(sis, [f], "V1", "o", "i")
        assert abs(h - 1 / (1 + 2j * math.pi * f * 1e-3)) < 1e-14


def test_corre_ac_rapido_igual_que_exacto_y_su_contraste():
    c = _rlc()
    p = {"f1": "10", "f2": "1e6", "n": 25, "fuente": "V1", "entrada": "i", "salida": "o"}
    a = corre(c, Analisis("AC", {**p, "motor": "exacto"}))
    b = corre(c, Analisis("AC", {**p, "motor": "rapido"}))
    assert b.medidas["motor"] == "rapido" and "motor" not in a.medidas
    assert [f for f, _ in a.puntos] == [f for f, _ in b.puntos]
    assert max(abs(x - y) for (_f, x), (_g, y) in zip(a.puntos, b.puntos)) < D("1e-9")
    assert b.medidas["residuo_contraste"] < 1e-14
    assert "motor rapido" in b.traza.texto() or any(
        "motor rapido" in getattr(s, "que", "") for s in b.traza.pasos)


def test_el_contraste_ac_detecta_un_motor_rapido_mal_ensamblado(monkeypatch):
    c = escalera(45, condensadores=True)
    original = R.matriz_ac

    def sin_un_condensador(sis, f):
        filas = original(sis, f)
        _ref, i1, _i2, cap = sis.caps[0]
        filas[i1][i1] -= 2j * math.pi * f * cap        # quita C1
        return filas
    monkeypatch.setattr(R, "matriz_ac", sin_un_condensador)
    with pytest.raises(InvarianteRota, match="no resuelve el sistema del motor de CA"):
        corre(c, Analisis("AC", {"f1": "1e3", "f2": "1e6", "n": 5, "fuente": "V1",
                                 "entrada": "n0", "salida": "n45"}))


# ------------------------------------------------------------ transitorio --

def _rlc_tran() -> Circuit:
    c = Circuit("rlct")
    c.add(Component("V1", "V", q("0 V"), {"+": "i", "-": "0"},
                    {"wave": {"type": "sine", "vo": q("0.5 V"), "va": q("1 V"),
                              "freq": D(2000), "td": D(0)}}, {}))
    c.add(Component("R1", "R", q("20 ohm"), {"1": "i", "2": "a"}))
    c.add(Component("L1", "L", q("1 mH"), {"1": "a", "2": "b"}))
    c.add(Component("C1", "C", q("2 uF"), {"1": "b", "2": "0"}))
    c.add(Component("R2", "R", q("500 ohm"), {"1": "b", "2": "0"}))
    return c


@pytest.mark.parametrize("metodo", ["BE", "TR"])
def test_transitorio_rapido_frente_al_exacto(metodo):
    from academic_core.domain.circuits.mna.transient import TransientConfig, solve_transient
    c = _rlc_tran()
    h = D("5e-6")
    cfg = TransientConfig(metodo, h * 60, h, h, h, D("1e-9"), D("1e-12"), adaptive=False)
    ex = solve_transient(c, cfg)
    tr = R.transitorio(R.ensambla(c), float(h), 60, metodo)
    # TR: el exacto arranca con iC(0) y vL(0) de una sonda BE de 5 ps («TR start…
    # BE probe»); con la fuente senoidal con pendiente en t = 0 eso le mete
    # O(5 ps·dV/dt) ≈ 10⁻⁸ V en vL(0) que TR arrastra. El rápido usa los valores
    # consistentes exactos del punto de trabajo (iC = 0, vL = 0). BE no los usa.
    tol = 1e-9 if metodo == "BE" else 1e-8
    assert any("BE probe" in d for d in ex.diagnostics) == (metodo == "TR")
    for red in ("a", "b"):
        ye = [float(v) for v in ex.node_trajectory(red)]
        yr = tr.nudo(red)
        assert len(ye) == len(yr) == 61
        assert max(abs(u - v) for u, v in zip(ye, yr)) < tol
    il = [float(v) for v in ex.inductor_current("L1")]
    assert max(abs(u - v) for u, v in zip(il, tr.corriente_l("L1"))) < tol


def test_transitorio_rapido_tr_converge_como_h2_en_el_rc():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "o"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    sis = R.ensambla(c)
    errores = []
    for pasos in (50, 100, 200):
        h = 2e-3 / pasos
        tr = R.transitorio(sis, h, pasos, "TR", R.estado_inicial(sis, "estado", {"C1": 0}))
        errores.append(max(abs(v - (1 - math.exp(-t / 1e-3)))
                           for t, v in zip(tr.tiempos, tr.nudo("o"))))
    assert 3.5 < errores[0] / errores[1] < 4.5 and 3.5 < errores[1] / errores[2] < 4.5


def test_transitorio_rapido_paso_final_mas_corto():
    c = _rlc_tran()
    sis = R.ensambla(c)
    largo = R.transitorio(sis, 1e-6, 10, "BE")
    corto = R.transitorio(sis, 1e-6, 9, "BE", h_final=1e-6)
    assert largo.tiempos == pytest.approx(corto.tiempos)
    assert largo.nudo("b") == pytest.approx(corto.nudo("b"), rel=1e-12, abs=1e-15)


def test_corre_tran_rapido_igual_que_exacto_con_cruces_e_ic():
    from academic_core.domain.circuits.units import parse_quantity
    pulso = {"type": "pulse", "v1": parse_quantity("0 V"), "v2": parse_quantity("1 V"),
             "td": D("0.0003"), "tr": D("0.0001"), "tf": D("0.0001"),
             "width": D("0.0005"), "period": D("0.002")}
    c = Circuit("rc")
    c.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"}, {"wave": pulso}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    for extra in ({"cruces": [{"nivel": "0.2"}]}, {"ic": {"C1": "0.7"}},
                  {"inicio": "op"}):
        p = {"mira": "out", "tstop": "0.003", "h": "0.000007", **extra}
        a = corre(c, Analisis("TRAN", {**p, "motor": "exacto"}))
        b = corre(c, Analisis("TRAN", {**p, "motor": "rapido"}))
        assert b.medidas["motor"] == "rapido" and a.medidas["motor"] == "exacto"
        assert [t for t, _ in a.puntos] == [t for t, _ in b.puntos]
        # el exacto itera Newton con su tolerancia también en lineales
        assert max(abs(x - y) for (_t, x), (_u, y) in zip(a.puntos, b.puntos)) < D("1e-8")
        for k in a.medidas:
            if k.startswith("cruce_"):
                assert all(abs(x - y) < D("1e-9") for x, y in zip(a.medidas[k], b.medidas[k]))


def test_elige_motor_rehusa_lo_que_el_rapido_no_hace():
    c = _rlc_tran()
    with pytest.raises(EntradaInvalida, match="BE o TR de paso fijo"):
        corre(c, Analisis("TRAN", {"mira": "b", "tstop": "1e-4", "metodo": "BDF2",
                                   "motor": "rapido"}))
    with pytest.raises(EntradaInvalida, match="BE o TR de paso fijo"):
        corre(c, Analisis("TRAN", {"mira": "b", "tstop": "1e-4", "paso": "adaptativo",
                                   "motor": "rapido"}))
    d = Circuit("d")
    d.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    d.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "k"}))
    d.add(Component("D1", "D", None, {"A": "k", "K": "0"}))
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    with pytest.raises(InvalidCircuitError, match="diode needs exactly"):
        corre(d, Analisis("TRAN", {"mira": "k", "tstop": "1e-4", "motor": "rapido"}))
    with pytest.raises(EntradaInvalida, match="motor"):
        corre(c, Analisis("TRAN", {"mira": "b", "tstop": "1e-4", "motor": "turbo"}))


def test_auto_escoge_por_tamano():
    pequeño = corre(_rlc_tran(), Analisis("TRAN", {"mira": "b", "tstop": "2e-4"}))
    assert pequeño.medidas["motor"] == "exacto"
    grande = corre(escalera(40, True), Analisis("TRAN", {"mira": "n40", "tstop": "1e-6",
                                                         "h": "1e-8"}))
    assert grande.medidas["motor"] == "rapido"


# --------------------------------------------------------------------- MC --

def test_op_repetido_incremental_igual_que_reensamblar():
    from academic_core.domain.circuits.mna.analysis import ParamAddress, substitute
    base = _mixto()
    for nudo in ("s", "f"):       # s depende de I1 (y del op-amp); f, de V1, R1 y E1
        o = R.OpRepetido(nudo)
        s0 = R.ensambla(base)
        assert o(base) == pytest.approx(s0.tension(R.op(s0), nudo))
        for ref, campo, v in (("R1", "value", D("1500")), ("V1", "value", D("7")),
                              ("I1", "value", D("0.002")), ("E1", "value", D("5"))):
            var = substitute(base, {ParamAddress(ref, campo): v})
            s2 = R.ensambla(var)
            esperado = s2.tension(R.op(s2), nudo)
            assert esperado != pytest.approx(s0.tension(R.op(s0), nudo)) or \
                (nudo, ref) in {("s", "R1"), ("s", "V1"), ("s", "E1"), ("f", "I1")}
            assert o(var) == pytest.approx(esperado, rel=1e-12, abs=1e-15)
        assert o.incrementales == 3 and o.reensamblados == 2      # E1 no es R/V/I


def test_mc_rapido_igual_que_exacto_y_contrastado():
    c = escalera(42)
    vars_ = {f"R{i + 1}": {"tipo": "uniforme", "min": 990, "max": 1010} for i in range(4)}
    me, mr = sim_mc.medida_nudo("n42", "exacto"), sim_mc.medida_nudo("n42")
    a = sim_mc.monte_carlo(c, vars_, me, 6, 3)
    b = sim_mc.monte_carlo(c, vars_, mr, 6, 3)
    assert me.motor() == "exacto" and mr.motor() == "rapido"
    assert max(abs(x - y) / abs(x) for x, y in zip(a["salidas"], b["salidas"])) < D("1e-12")
    r = corre(c, Analisis("MC", {"vars": vars_, "n": 20, "semilla": 3, "mira": ["n42"]}))
    assert r.medidas["motor"] == "rapido"


def test_el_contraste_mc_detecta_un_op_rapido_erroneo(monkeypatch):
    original = R.OpRepetido.__call__
    monkeypatch.setattr(R.OpRepetido, "__call__",
                        lambda self, c: original(self, c) * (1 + 1e-6))
    m = sim_mc.medida_nudo("n42")
    with pytest.raises(InvarianteRota, match="OP rápido"):
        m(escalera(42))


def test_mc_motor_invalido():
    with pytest.raises(EntradaInvalida):
        sim_mc.medida_nudo("x", "turbo")


def test_d12_tr_exacto_con_ic_arranca_consistente_y_coincide_con_el_rapido():
    # D12 (2026-11-12): con condición inicial en C y L el circuito sustituto de
    # t = 0 da iC(0) y vL(0) exactos; ya no se pisan con la sonda BE de 5 ps.
    # Antes, con la fuente senoidal con pendiente en t = 0, la diferencia con el
    # rápido (que usa los valores consistentes) era ~10⁻⁸ V; ahora es redondeo.
    from academic_core.domain.circuits.mna.transient import TransientConfig, solve_transient
    # ic = el punto de trabajo en t = 0 (fuente a 0,5 V; L en corto, C abierto),
    # que es donde arranca el rápido
    from academic_core.domain.circuits.units import Quantity, parse_unit
    from decimal import localcontext
    with localcontext() as cx:
        cx.prec = 50
        il0, vc0 = D("0.5") / 520, D("0.5") * 500 / 520
    c = Circuit("rlct_ic")
    for x in _rlc_tran().components:
        extra = ({"ic": Quantity(vc0, parse_unit("V"))} if x.type == "C" else
                 {"ic": Quantity(il0, parse_unit("A"))} if x.type == "L" else {})
        c.add(Component(x.ref, x.type, x.value, dict(x.pins), {**x.parameters, **extra},
                        dict(x.metadata)))
    h = D("5e-6")
    ex = solve_transient(c, TransientConfig("TR", h * 60, h, h, h, D("1e-9"), D("1e-12"),
                                            adaptive=False))
    assert not any("BE probe" in d for d in ex.diagnostics)
    tr = R.transitorio(R.ensambla(_rlc_tran()), float(h), 60, "TR")
    for red in ("a", "b"):
        ye = [float(v) for v in ex.node_trajectory(red)]
        assert max(abs(u - v) for u, v in zip(ye, tr.nudo(red))) < 1e-12
    il = [float(v) for v in ex.inductor_current("L1")]
    assert max(abs(u - v) for u, v in zip(il, tr.corriente_l("L1"))) < 1e-12
