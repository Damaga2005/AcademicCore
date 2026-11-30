# SPDX-License-Identifier: MIT
"""L5 (2026-11-09): transitorio por tramos con transistores (Q, M), numérico.

Antes `solve_transitorio` con un MOSFET o un BJT se paraba al buscar la Rth del
almacenador («M1: component type 'M' is unsupported…»). Ahora va por
`transitorio_numerico`: cada tramo por `solve_transient`, el estado de cada C y L
pasa al siguiente como `ic`, rotulado `exacto = False`, con el error estimado
partiendo el paso por 2.

Oráculos **en forma cerrada**, a mano y en mpmath (no usan el motor):

* C = 1 µF cargada a 10 V, R = 1 MΩ en paralelo y un NMOS (Kp = 2 mA/V², Vto = 1 V,
  λ = 0) con V_GS = 3 V: en saturación I_D = Kp/2·(V_GS − Vto)² = 4 mA constante,
  así que v(t) = (v0 + I·R)·e^{−t/RC} − I·R mientras v ≥ V_ov = 2 V; con V_GS = 0
  el NMOS corta y v(t) = v1·e^{−(t − t1)/RC};
* lo mismo con un NPN de Ebers-Moll en activa: la unión B-C va a −8 V, así que
  e^{(v_B − v_C)/V_T} ≈ e^{−320} y la base fija v_B por (2 − v_B)/R_B = I_B(v_B)
  (`mpmath.findroot`), con I_C = Is·e^{v_B/V_T} + Is/Br constante;
* un JFET de canal N (Idss = 4 mA, Vp = 2 V, λ = 0) con V_GS = 0: en saturación
  I_D = Idss constante mientras v ≥ Vp; con V_GS = −3 V corta (desde el 2026-11-09);
* una L con un NMOS cortado: i(t) = i0·e^{−R·t/L}, y el permanente previo
  (L en corto) i0 = 5 V/5 Ω = 1 A.

No cubre: un transistor que cambia de región
dentro de un tramo contra un oráculo (solo con el error estimado). Las ondas en
un tramo que no empieza en 0 (tiempo absoluto, desde el 2026-11-09) se prueban en
`test_onda_en_un_tramo_que_no_empieza_en_0_va_en_tiempo_absoluto`.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits import transitorio_numerico as TN
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.units import Quantity, Unit, parse_quantity as q

mp = pytest.importorskip("mpmath")

KP_DIM, LAM_DIM, DIMLESS = (-2, -4, 6, 3, 0, 0, 0), (-1, -2, 3, 1, 0, 0, 0), (0,) * 7


def _nmos(d="x", g="g"):
    return Component("M1", "M", None, {"D": d, "G": g, "S": "0", "B": "0"}, {
        "polarity": "NMOS", "Kp": Quantity(D("0.002"), Unit("A/V2", "A", "", KP_DIM, D(1))),
        "Vto": q("1 V"), "Lambda": Quantity(D(0), Unit("1/V", "V", "", LAM_DIM, D(1))),
        "Phi": q("0.6 V"), "Gamma": Quantity(D(0), Unit("1", "1", "", DIMLESS, D(1)))})


def red_mos(vg):
    c = Circuit("m")
    c.add(Component("V1", "V", q(f"{vg} V"), {"+": "g", "-": "0"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "x", "2": "0"}))
    c.add(_nmos())
    c.add(Component("R1", "R", q("1 Mohm"), {"1": "x", "2": "0"}))
    return c


def _cerca(sol, f, ts, tol):
    for t in ts:
        got = mp.mpf(str(sol.evalua(D(t))))
        ref = f(mp.mpf(t))
        assert abs(got - ref) < mp.mpf(tol) * max(1, abs(ref)), (t, got, ref)


def _descarga(v0, i, t, rc=1):
    return (v0 + i * 10 ** 6) * mp.exp(-t / rc) - i * 10 ** 6


def test_nmos_en_saturacion_y_corte_contra_la_forma_cerrada():
    tramos = [T.Tramo(red_mos(3), F(0), F(1, 1000)), T.Tramo(red_mos(0), F(1, 1000), F(2, 1000))]
    traza = Traza()
    s = T.solve_transitorio(tramos, "C1", T.EstadoInicial("valor", F(10)), traza)
    assert isinstance(s, TN.SolucionTransitorioNumerica) and not s.exacto
    i = mp.mpf("0.004")
    v1 = _descarga(10, i, mp.mpf("0.001"))
    assert v1 > 2                                     # sigue en saturación todo el tramo

    def ref(t):
        return _descarga(10, i, t) if t <= mp.mpf("0.001") else v1 * mp.exp(-(t - mp.mpf("0.001")))
    _cerca(s, ref, ("0", "0.0002", "0.0007", "0.001", "0.0013", "0.002"), "1e-9")
    assert s.error_estimado < D("1e-9")
    assert any("TRANSITORIO_NUMERICO" == p.metodo for p in traza.pasos) or \
        any("numérico" in p.motivo for p in traza.pasos)


def test_partir_un_tramo_en_dos_no_cambia_nada():
    """Metamórfica: el paso de estado entre tramos no pierde nada."""
    uno = [T.Tramo(red_mos(3), F(0), F(1, 1000))]
    dos = [T.Tramo(red_mos(3), F(0), F(4, 10000)), T.Tramo(red_mos(3), F(4, 10000), F(1, 1000))]
    est = T.EstadoInicial("valor", F(10))
    a = T.solve_transitorio(uno, "C1", est)
    b = T.solve_transitorio(dos, "C1", est)
    for t in ("0.0004", "0.0008", "0.001"):
        assert abs(a.evalua(D(t)) - b.evalua(D(t))) < D("1e-9"), t


def _npn():
    return Component("Q1", "Q", None, {"C": "x", "B": "b", "E": "0"}, {
        "polarity": "NPN", "Is": q("1e-14 A"), "Bf": q("100"), "Br": q("1"), "Nf": q("1"),
        "Nr": q("1"), "Vt": q("0.025 V")})


def red_bjt(vbb):
    c = Circuit("q")
    c.add(Component("V2", "V", q(f"{vbb} V"), {"+": "s", "-": "0"}))
    c.add(Component("R2", "R", q("100 kohm"), {"1": "s", "2": "b"}))
    c.add(_npn())
    c.add(Component("C1", "C", q("1 uF"), {"1": "x", "2": "0"}))
    c.add(Component("R1", "R", q("1 Mohm"), {"1": "x", "2": "0"}))
    return c


def test_npn_en_activa_contra_ebers_moll_a_mano():
    with mp.workdps(40):
        i_s, vt = mp.mpf("1e-14"), mp.mpf("0.025")
        vb = mp.findroot(lambda v: (2 - v) / mp.mpf(100000)
                         - (i_s / 100 * (mp.exp(v / vt) - 1) - i_s), mp.mpf("0.6"))
        ic = i_s * mp.exp(vb / vt) + i_s
        tramos = [T.Tramo(red_bjt(2), F(0), F(2, 1000)), T.Tramo(red_bjt(0), F(2, 1000), F(3, 1000))]
        s = T.solve_transitorio(tramos, "C1", T.EstadoInicial("valor", F(10)))
        v1 = _descarga(10, ic, mp.mpf("0.002"))
        assert v1 > 8 - 7                          # la unión B-C sigue en inversa fuerte

        def ref(t):
            if t <= mp.mpf("0.002"):
                return _descarga(10, ic, t)
            return v1 * mp.exp(-(t - mp.mpf("0.002")))
        _cerca(s, ref, ("0.0005", "0.0015", "0.002", "0.0025", "0.003"), "1e-8")


def red_l(vg="0"):
    c = Circuit("l")
    c.add(Component("V1", "V", q(f"{vg} V"), {"+": "g", "-": "0"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "x", "2": "0"}))
    c.add(Component("R1", "R", q("10 ohm"), {"1": "x", "2": "0"}))
    c.add(_nmos())
    return c


def _previo_l():
    c = Circuit("p")
    c.add(Component("V9", "V", q("5 V"), {"+": "y", "-": "0"}))
    c.add(Component("R9", "R", q("5 ohm"), {"1": "y", "2": "x"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "x", "2": "0"}))
    c.add(Component("R1", "R", q("10 ohm"), {"1": "x", "2": "0"}))
    c.add(_nmos())
    c.add(Component("V1", "V", q("0 V"), {"+": "g", "-": "0"}))
    return c


@pytest.mark.parametrize("estado, i0", [
    (T.EstadoInicial("valores", valores={"L1": F(1)}), 1),
    (T.EstadoInicial("valores", valores={"L1": F(-2)}), -2),
    (T.EstadoInicial("permanente", circuito_previo=_previo_l()), 1),
])
def test_bobina_con_el_nmos_cortado_y_el_estado_inicial(estado, i0):
    # Puerta a -20 V (antes 0 V): con i_L > 0 el drenador baja a -10·i_L y, con la puerta a 0 V, VGD > VT: el
    # NMOS conduce al revés y NO está cortado. El modelo antiguo no intercambiaba drenador y fuente y lo daba
    # por cortado; el arreglo del 2026-11-29 (tests/test_circuits_mos_simetria.py) lo hizo ver.
    s = T.solve_transitorio([T.Tramo(red_l("-20"), F(0), F(1, 5))], "L1", estado)
    assert s.unidad_x == "A"
    _cerca(s, lambda t: i0 * mp.exp(-10 * t), ("0.01", "0.1", "0.2"), "1e-7")


def test_entradas_que_se_rehusan_con_motivo():
    est = T.EstadoInicial("valor", F(10))
    # un tramo sin final por la vía de solve_transitorio (no hay 'horizonte')
    with pytest.raises(EntradaInvalida, match="horizonte"):
        T.solve_transitorio([T.Tramo(red_mos(3), F(0), None)], "C1", est)
    # con horizonte, directo
    s = TN.solve_transitorio_numerico([T.Tramo(red_mos(0), F(0), None)], "C1", est,
                                      horizonte=F(1, 10))
    assert abs(mp.mpf(str(s.evalua(D("0.1")))) - 10 * mp.exp(mp.mpf("-0.1"))) < mp.mpf("1e-8")
    # dos almacenadores con un solo valor: no se supone reposo
    c = red_mos(3)
    c.add(Component("C2", "C", q("1 uF"), {"1": "g", "2": "x"}))
    with pytest.raises(EntradaInvalida, match="uno por almacenador"):
        T.solve_transitorio([T.Tramo(c, F(0), F(1, 1000))], "C1", est)
    # un almacenador nuevo en el segundo tramo
    with pytest.raises(EntradaInvalida, match="añade C2"):
        T.solve_transitorio([T.Tramo(red_mos(3), F(0), F(1, 1000)), T.Tramo(c, F(1, 1000), F(2, 1000))],
                            "C1", est)


def test_si_el_paso_partido_cambia_mas_que_la_tolerancia_se_rehusa():
    with pytest.raises(InvarianteRota, match="partir el paso"):
        TN.solve_transitorio_numerico([T.Tramo(red_mos(3), F(0), F(1, 1000))], "C1",
                                      T.EstadoInicial("valor", F(10)), tolerancia=D("1e-30"))


def test_onda_desde_t0_se_integra():
    """Con la onda en el primer tramo (desde 0) sí vale: v_GS = 3 + sin no baja de 2
    y el NMOS sigue en saturación; contra RK4 propio en mpmath de
    C·v' = −Kp/2·(v_GS(t) − 1)² − v/R."""
    v1 = Component("V1", "V", q("3 V"), {"+": "g", "-": "0"},
                   {"wave": {"type": "sine", "vo": q("3 V"), "va": q("1 V"), "freq": D(1000),
                             "td": D(0)}})
    c = Circuit("o")
    for comp in red_mos(3).components:
        c.add(v1 if comp.ref == "V1" else comp)
    s = T.solve_transitorio([T.Tramo(c, F(0), F(1, 1000))], "C1", T.EstadoInicial("valor", F(10)))
    with mp.workdps(30):
        def f(t, v):
            vgs = 3 + mp.sin(2 * mp.pi * 1000 * t)
            return (-mp.mpf("0.001") * (vgs - 1) ** 2 - v / 10 ** 6) / mp.mpf("1e-6")
        h, t, v, out = mp.mpf("1e-6"), mp.mpf(0), mp.mpf(10), {}
        peor = mp.mpf(0)
        for k in range(1, 1001):
            k1 = f(t, v); k2 = f(t + h / 2, v + h * k1 / 2)
            k3 = f(t + h / 2, v + h * k2 / 2); k4 = f(t + h, v + h * k3)
            v, t = v + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6, t + h
            if k % 250 == 0:
                out[k] = v
        for k, ref in out.items():
            got = mp.mpf(str(s.evalua(D(k) / 10 ** 6)))
            # TR con reltol = 10⁻⁶ (lo de por defecto): medido 1,5·10⁻⁶ en 6,5 V
            assert abs(got - ref) < mp.mpf("1e-5"), (k, got, ref)
            peor = max(peor, abs(got - ref) / abs(ref))
    # la estimación (paso partido por 2) no es una cota, pero no queda un orden por debajo
    # (medido: 1,6·10⁻⁷ estimado frente a 2,3·10⁻⁷ real)
    assert mp.mpf(str(s.error_estimado)) * 10 > peor


def _rk4_mos(vgs_de_t, t_fin_us, marcas):
    """RK4 propio (mpmath, h = 1 µs) de C·v' = −Kp/2·(v_GS(t) − 1)² − v/R, v(0) = 10."""
    with mp.workdps(30):
        h, t, v, out = mp.mpf("1e-6"), mp.mpf(0), mp.mpf(10), {}
        for k in range(1, t_fin_us + 1):
            t_paso = k                    # la fase (DC u onda) la fija el paso (k ≤ 250: DC):
            def f(tt, vv):                # la fuente salta en la frontera de los tramos
                return (-mp.mpf("0.001") * (vgs_de_t(tt, t_paso) - 1) ** 2 - vv / 10 ** 6) / mp.mpf("1e-6")
            k1 = f(t, v); k2 = f(t + h / 2, v + h * k1 / 2)
            k3 = f(t + h / 2, v + h * k2 / 2); k4 = f(t + h, v + h * k3)
            v, t = v + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6, t + h
            if k in marcas:
                out[k] = v
        return out


def test_onda_en_un_tramo_que_no_empieza_en_0_va_en_tiempo_absoluto():
    """Antes se rehusaba. Tramo 0 en DC (3 V) hasta 250 µs; tramo 1 con
    v_GS = 3 + sin(2π·1000·t), t **absoluto** (a 250 µs es un cuarto de periodo:
    si el integrador contara desde el principio del tramo saldría un seno en vez de
    un coseno, y el oráculo lo distingue). RK4 propio con la onda absoluta."""
    v1 = Component("V1", "V", q("3 V"), {"+": "g", "-": "0"},
                   {"wave": {"type": "sine", "vo": q("3 V"), "va": q("1 V"), "freq": D(1000),
                             "td": D(0)}})
    c = Circuit("o")
    for comp in red_mos(3).components:
        c.add(v1 if comp.ref == "V1" else comp)
    tramos = [T.Tramo(red_mos(3), F(0), F(1, 4000)), T.Tramo(c, F(1, 4000), F(1, 1000))]
    s = T.solve_transitorio(tramos, "C1", T.EstadoInicial("valor", F(10)))
    assert isinstance(s, TN.SolucionTransitorioNumerica)
    marcas = (250, 400, 600, 800, 1000)
    t1 = mp.mpf("0.00025")
    bien = _rk4_mos(lambda t, k: 3 if k <= 250 else 3 + mp.sin(2 * mp.pi * 1000 * t), 1000, marcas)
    mal = _rk4_mos(lambda t, k: 3 if k <= 250 else 3 + mp.sin(2 * mp.pi * 1000 * (t - t1)),
                   1000, marcas)
    for k in marcas:
        got = mp.mpf(str(s.evalua(D(k) / 10 ** 6)))
        assert abs(got - bien[k]) < mp.mpf("1e-5"), (k, got, bien[k])
    # el oráculo separa las dos lecturas: con la onda relativa la diferencia es ≫ 10⁻⁵
    assert abs(bien[1000] - mal[1000]) > mp.mpf("1e-2")


def test_t_origin_del_integrador_contra_la_cola_de_una_sola_corrida():
    """`TransientConfig.t_origin`: RC con un PWL; corrida de 0 a 2 ms y otra de 1 a 2 ms
    con t_origin = 1 ms y v_C(1 ms) de la primera como ic: deben coincidir a la
    tolerancia del integrador. Y t_origin < 0 se rehúsa."""
    from academic_core.domain.circuits.mna.errors import InvalidCircuitError
    from academic_core.domain.circuits.mna.transient import TransientConfig, solve_transient
    def red(ic=None):
        c = Circuit("rc")
        c.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                        {"wave": {"type": "pwl", "points": ((D(0), q("0 V")), (D("0.002"), q("4 V")))}}))
        c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "x"}))
        c.add(Component("C1", "C", q("1 uF"), {"1": "x", "2": "0"}, {"ic": q(f"{ic} V")} if ic is not None else {}))
        return c
    cfg = dict(method="TR", h_init=D("1e-7"), h_min=D("1e-15"), h_max=D("2e-5"),
               reltol=D("1e-6"), abstol=D("1e-9"))
    r = solve_transient(red(0), TransientConfig(tstop=D("0.002"), **cfg))
    r1 = solve_transient(red(0), TransientConfig(tstop=D("0.001"), **cfg))
    r2 = solve_transient(red(r1.node_trajectories["x"][-1]),
                         TransientConfig(tstop=D("0.001"), t_origin=D("0.001"), **cfg))
    # forma cerrada de la rampa a = 2000 V/s: v = a(t − τ) + aτ·e^{−t/τ}, τ = 1 ms
    with mp.workdps(30):
        a, tau = 2000, mp.mpf("0.001")
        ref = a * (mp.mpf("0.002") - tau) + a * tau * mp.exp(-2)
    assert abs(mp.mpf(str(r2.node_trajectories["x"][-1])) - ref) < mp.mpf("1e-5")
    assert abs(r2.node_trajectories["x"][-1] - r.node_trajectories["x"][-1]) < D("1e-5")
    # sin t_origin (la rampa desde 0 otra vez) sale otra cosa: el oráculo lo separa
    r3 = solve_transient(red(r1.node_trajectories["x"][-1]), TransientConfig(tstop=D("0.001"), **cfg))
    assert abs(mp.mpf(str(r3.node_trajectories["x"][-1])) - ref) > mp.mpf("0.5")
    # el estado en t = 0 del integrador usa la onda en t_origin: v_in = PWL(1 ms) = 2 V
    assert r2.node_trajectories["in"][0] == 2
    with pytest.raises(InvalidCircuitError, match="t_origin"):
        TransientConfig(tstop=D(1), t_origin=D(-1), **cfg)


def test_t_origin_en_una_fuente_de_corriente():
    """Lo mismo con una I con PWL (rampa de 0 a 4 mA en 2 ms) sobre R ‖ C: forma cerrada
    v = R·a·(t − τ + τ·e^{−t/τ}), a = 2 A/s, τ = 1 ms; la segunda mitad con
    t_origin = 1 ms y v(1 ms) como ic, y el primer punto con i = 2 mA ya (v_R inicial)."""
    from academic_core.domain.circuits.mna.transient import TransientConfig, solve_transient
    def red(ic):
        c = Circuit("ri")
        c.add(Component("I1", "I", q("0 A"), {"+": "x", "-": "0"},
                        {"wave": {"type": "pwl", "points": ((D(0), q("0 A")), (D("0.002"), q("4 mA")))}}))
        c.add(Component("R1", "R", q("1 kohm"), {"1": "x", "2": "0"}))
        c.add(Component("C1", "C", q("1 uF"), {"1": "x", "2": "0"}, {"ic": q(f"{ic} V")}))
        return c
    cfg = dict(method="TR", h_init=D("1e-7"), h_min=D("1e-15"), h_max=D("2e-5"),
               reltol=D("1e-6"), abstol=D("1e-9"))
    with mp.workdps(30):
        def v(t):
            return 1000 * 2 * (t - mp.mpf("0.001") + mp.mpf("0.001") * mp.exp(-t / mp.mpf("0.001")))
        v1, v2 = v(mp.mpf("0.001")), v(mp.mpf("0.002"))
    r2 = solve_transient(red(mp.nstr(v1, 25)), TransientConfig(tstop=D("0.001"), t_origin=D("0.001"), **cfg))
    assert abs(mp.mpf(str(r2.node_trajectories["x"][-1])) - v2) < mp.mpf("1e-5")
    r3 = solve_transient(red(mp.nstr(v1, 25)), TransientConfig(tstop=D("0.001"), **cfg))
    assert abs(mp.mpf(str(r3.node_trajectories["x"][-1])) - v2) > mp.mpf("0.5")


def _njf():
    return Component("J1", "J", None, {"D": "x", "G": "g", "S": "0"}, {
        "polarity": "NCHAN", "Idss": q("4 mA"), "Vp": q("2 V"),
        "Lambda": Quantity(D(0), Unit("1/V", "V", "", LAM_DIM, D(1)))})


def red_jfet(vg):
    c = Circuit("j")
    c.add(Component("V1", "V", q(f"{vg} V"), {"+": "g", "-": "0"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "x", "2": "0"}))
    c.add(_njf())
    c.add(Component("R1", "R", q("1 Mohm"), {"1": "x", "2": "0"}))
    return c


def test_jfet_en_saturacion_y_corte_contra_la_forma_cerrada():
    """JFET N con V_GS = 0 (I_D = Idss = 4 mA, saturación mientras v ≥ 2 V) y luego
    V_GS = −3 V (corte, VGS ≤ −Vp): la misma forma cerrada que el NMOS."""
    tramos = [T.Tramo(red_jfet(0), F(0), F(1, 1000)), T.Tramo(red_jfet(-3), F(1, 1000), F(2, 1000))]
    s = T.solve_transitorio(tramos, "C1", T.EstadoInicial("valor", F(10)))
    assert isinstance(s, TN.SolucionTransitorioNumerica) and not s.exacto
    i = mp.mpf("0.004")
    v1 = _descarga(10, i, mp.mpf("0.001"))
    assert v1 > 2                                   # sigue en saturación todo el tramo
    _cerca(s, lambda t: _descarga(10, i, t), ("0.0002", "0.0005", "0.001"), "1e-9")
    _cerca(s, lambda t: v1 * mp.exp(-(t - mp.mpf("0.001"))), ("0.0015", "0.002"), "1e-9")
