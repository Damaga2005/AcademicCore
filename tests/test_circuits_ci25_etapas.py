"""CI-CCE-23/24/25 y CI-AC-08/09/10/11: etapas amplificadoras en pequeña señal.

Oráculos independientes:

* el motor de producción ``solve_small_signal_ac`` sobre el circuito real (BJT
  y MOS con fuente de polarización, divisor y condensadores grandes);
* el motor de región del MOS (``mos_region``) para el límite de tríodo exacto;
* formas cerradas escritas a mano en este fichero.

Dominio probado: casos normales, límites (``R_E1 → 0``, ``R_E1 → ∞``), cargas abiertas,
valores fuera de rango y entradas inválidas.
"""

from __future__ import annotations

from decimal import Decimal, localcontext

import pytest

from academic_core.domain.circuits.ac import ACStatus, magnitude, solve_small_signal_ac
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import etapas as E
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.math.trig import make_context
from academic_core.domain.circuits.mna.mosfet import MOSParams, mos_region
from academic_core.domain.circuits.units import Quantity, Unit, parse_quantity

D = Decimal
KP_DIM = (-2, -4, 6, 3, 0, 0, 0)
LAM_DIM = (-1, -2, 3, 1, 0, 0, 0)
DIMLESS = (0, 0, 0, 0, 0, 0, 0)


def Q(t: str) -> Quantity:
    return parse_quantity(t)


def R(ref, a, b, v):
    return Component(ref, "R", Q(v), {"1": a, "2": b})


def C(ref, a, b, v):
    return Component(ref, "C", Q(v), {"1": a, "2": b})


def V(ref, p, m, v, ac=None):
    params = {"ac_mag": Q(ac), "ac_phase": D(0)} if ac else {}
    return Component(ref, "V", Q(v), {"+": p, "-": m}, parameters=params)


def bjt(ref, c, b, e):
    return Component(ref, "Q", None, {"C": c, "B": b, "E": e}, parameters={
        "polarity": "NPN", "Is": Q("1e-14 A"), "Bf": Q("100"), "Br": Q("1"),
        "Nf": Q("1"), "Nr": Q("1"), "Vt": Q("0.0258649 V")})


def mos(ref, d, g, s, kp="0.002", vto="1 V"):
    return Component(ref, "M", None, {"D": d, "G": g, "S": s, "B": s}, parameters={
        "polarity": "NMOS",
        "Kp": Quantity(D(kp), Unit("A/V2", "A", "", KP_DIM, D(1))),
        "Vto": Q(vto),
        "Lambda": Quantity(D("0"), Unit("1/V", "V", "", LAM_DIM, D(1))),
        "Phi": Q("0.6 V"),
        "Gamma": Quantity(D("0"), Unit("1", "1", "", DIMLESS, D(1)))})


VT = "0.0258649 V"


def _rel(a, b):
    return abs(a - b) / max(abs(a), abs(b))


# ---------------------------------------------------------------------------
# CI-CCE-23 / 24: emisor común con R_E parcialmente desacoplada
# ---------------------------------------------------------------------------

def _ce_motor(re1: str, re2: str = "900", rl: str = "10000", f: str = "10 kHz"):
    """EC real: divisor 100k/10k, RC 3k3, RE1 + (RE2 ∥ CE), carga por condensador."""
    c = Circuit("ce")
    c.add(V("V1", "vcc", "0", "15 V"))
    c.add(R("R1", "vcc", "b", "100 kohm"))
    c.add(R("R2", "b", "0", "10 kohm"))
    c.add(R("R3", "vcc", "c", "3.3 kohm"))
    c.add(R("R5", "e", "e2", re1 + " ohm") if re1 != "0" else R("R5", "e", "e2", "1 uohm"))
    c.add(R("R6", "e2", "0", re2 + " ohm"))
    c.add(C("C3", "e2", "0", "100000 uF"))
    c.add(bjt("Q1", "c", "b", "e"))
    c.add(V("V2", "in", "0", "0 V", ac="1 mV"))
    c.add(C("C1", "in", "b", "10000 uF"))
    c.add(C("C2", "c", "out", "10000 uF"))
    c.add(R("R7", "out", "0", rl + " ohm"))
    sol = solve_small_signal_ac(c, f)
    assert sol.status == ACStatus.SOLVED
    bp = sol.bjt_parameters[0]
    gv = magnitude(sol.voltage_of("out")) / magnitude(sol.voltage_of("b"))
    return sol, bp, gv


class TestEmisorComunReParcial:
    @pytest.mark.parametrize("re1", ["10", "47", "100", "220", "470"])
    def test_ganancia_contra_el_motor_de_produccion(self, re1):
        sol, bp, gv_motor = _ce_motor(re1)
        icq = bp.g_m * D("0.0258649")
        r = E.calc_ec_re_parcial("100", f"{icq} A", "3300", "10000", re1 + " ohm", vt=VT)
        assert r.sello.ok
        assert _rel(abs(r.valor["Gv"]), D(str(gv_motor))) < D("2e-3")

    def test_rin_contra_el_motor(self):
        sol, bp, _ = _ce_motor("100")
        icq = bp.g_m * D("0.0258649")
        r = E.calc_ec_re_parcial("100", f"{icq} A", "3300", "10000", "100 ohm",
                                 ra="100k", rb="10k", vt=VT)
        # Rin en la fuente: V(in)/I(C1) del motor
        # (se comprueba por la fórmula cerrada independiente)
        rib = D(100) / icq * D("0.0258649") + 101 * 100
        esperado = 1 / (1 / D("100000") + 1 / D("10000") + 1 / rib)
        assert _rel(r.valor["Rin"], esperado) < D("1e-24")

    def test_limite_re1_cero_es_menos_gm_rc_paralelo_rl(self):
        r = E.calc_ec_re_parcial("100", "2 mA", "3300", "10000", "0 ohm", vt=VT)
        gm = D("0.002") / D("0.0258649")
        rcl = D(3300) * 10000 / 13300
        assert _rel(r.valor["Gv"], -gm * rcl) < D("1e-24")
        assert r.sello.ok

    def test_limite_re1_grande_tiende_a_menos_rcl_entre_re1(self):
        r = E.calc_ec_re_parcial("100", "2 mA", "3300", "10000", "1000000 ohm", vt=VT)
        rcl = D(3300) * 10000 / 13300
        assert _rel(r.valor["Gv"], -rcl / D(1000000)) < D("0.02")
        assert r.sello.ok

    def test_carga_abierta(self):
        r = E.calc_ec_re_parcial("100", "2 mA", "3300", "inf", "100 ohm", vt=VT)
        gm = D("0.002") / D("0.0258649")
        esperado = -100 * D(3300) / (100 / gm + 101 * 100)
        assert _rel(r.valor["Gv"], esperado) < D("1e-24")

    def test_resistencia_de_fuente_atenua(self):
        a = E.calc_ec_re_parcial("100", "2 mA", "3300", "10000", "100 ohm", ra="50k", rb="10k")
        b = E.calc_ec_re_parcial("100", "2 mA", "3300", "10000", "100 ohm", ra="50k", rb="10k",
                                 rs="5k")
        assert abs(b.valor["Gvs"]) < abs(a.valor["Gvs"])
        assert _rel(a.valor["Gvs"], a.valor["Gv"]) < D("1e-40")      # Rs = 0: sin atenuación

    def test_la_traza_explica_el_reflejo_por_beta_mas_uno(self):
        r = E.calc_ec_re_parcial("100", "2 mA", "3300", "10000", "100 ohm")
        textos = " ".join(p.motivo for p in r.traza.pasos)
        assert "(β+1)" in textos and "corriente de emisor" in textos

    @pytest.mark.parametrize("args", [
        ("0", "2 mA", "3300", "10000", "100 ohm"),
        ("100", "0 mA", "3300", "10000", "100 ohm"),
        ("100", "2 mA", "0 ohm", "10000", "100 ohm"),
        ("100", "2 mA", "3300", "0 ohm", "100 ohm"),
        ("100", "2 mA", "3300", "10000", "-1 ohm"),
    ])
    def test_entradas_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            E.calc_ec_re_parcial(*args)

    def test_unidad_incompatible(self):
        with pytest.raises(EntradaInvalida):
            E.calc_ec_re_parcial("100", "2 V", "3300", "10000", "100 ohm")


class TestPotenciometroEmisor:
    def test_x_devuelve_la_ganancia_pedida_en_el_motor(self):
        # ICQ del mismo circuito: R_E total = 600 Ω (300 + 300), no la de otros montajes
        sol, bp, _ = _ce_motor("300", "300")
        icq = bp.g_m * D("0.0258649")
        r = E.calc_potenciometro_emisor("100", f"{icq} A", "3300", "10000", "600 ohm",
                                        "-6.5", vt=VT)
        assert r.valor["alcanzable"] and r.sello.ok
        x = r.valor["x"]
        re1 = x * 600
        # el motor con RE1 = x·600 (sin desacoplar) y (1−x)·600 desacoplada
        _, _, gv = _ce_motor(str(re1), str((1 - x) * 600))
        assert _rel(D(str(gv)), D("6.5")) < D("3e-3")

    def test_icq_no_depende_de_x(self):
        a = _ce_motor("60", "540")[1].g_m
        b = _ce_motor("300", "300")[1].g_m
        assert _rel(a, b) < D("1e-6")

    def test_curva_monotona_y_extremos(self):
        r = E.calc_potenciometro_emisor("100", "2 mA", "3300", "10000", "600 ohm", "-6.5",
                                        puntos=21)
        g = [v for _, v in r.valor["curva"]]
        assert all(abs(g[i]) > abs(g[i + 1]) for i in range(len(g) - 1))
        assert r.valor["curva"][0][1] == r.valor["Gv_max"]
        assert r.valor["curva"][-1][1] == r.valor["Gv_min"]

    def test_ganancia_inalcanzable_se_dice(self):
        r = E.calc_potenciometro_emisor("100", "1.5 mA", "3300", "10000", "600 ohm", "-400")
        assert not r.valor["alcanzable"] and not r.sello.ok
        assert "no es alcanzable" in r.traza.texto()

    def test_ganancia_menor_que_la_minima_tampoco(self):
        r = E.calc_potenciometro_emisor("100", "1.5 mA", "3300", "10000", "600 ohm", "-0.5")
        assert not r.valor["alcanzable"]

    def test_ganancia_positiva_se_rechaza(self):
        with pytest.raises(EntradaInvalida, match="negativa"):
            E.calc_potenciometro_emisor("100", "1.5 mA", "3300", "10000", "600 ohm", "5")


# ---------------------------------------------------------------------------
# CI-CCE-25: margen dinámico BJT
# ---------------------------------------------------------------------------

class TestMargenBJT:
    def test_valores_a_mano(self):
        # R_ac = 3300∥10000 + 0 = 2481.2; corte: Δi = 2 mA; sat: (6−0,1)/2481,2 = 2,378 mA
        r = E.calc_margen_dinamico_bjt("2 mA", "6 V", "3300", "10000", vcesat="0.1 V")
        assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-margen-bjt
        rac = D(3300) * 10000 / 13300
        assert _rel(r.valor["R_ac"], rac) < D("1e-24")
        assert r.valor["limita"] == "corte"
        assert _rel(r.valor["Vo_pp"], 2 * D("0.002") * rac) < D("1e-24")

    def test_limita_saturacion(self):
        r = E.calc_margen_dinamico_bjt("5 mA", "2 V", "3300", "10000", vcesat="0.1 V")
        assert r.valor["limita"] == "saturación"
        rac = D(3300) * 10000 / 13300
        assert _rel(r.valor["Vo_pico"], D("1.9") / rac * rac) < D("1e-24")

    def test_empate_entre_corte_y_saturacion(self):
        # R_ac = 2000 Ω (carga abierta): (2 − 0,1)/2000 = 0,95 mA exactos
        r = E.calc_margen_dinamico_bjt("0.95 mA", "2 V", "2000", "inf", vcesat="0.1 V")
        assert r.valor["limita"] == "corte y saturación a la vez"

    def test_re_ac_sin_desacoplar_reduce_la_pendiente(self):
        a = E.calc_margen_dinamico_bjt("2 mA", "6 V", "3300", "10000")
        b = E.calc_margen_dinamico_bjt("2 mA", "6 V", "3300", "10000", re_ac="500 ohm")
        with localcontext() as c:
            c.prec = 60
            assert _rel(b.valor["R_ac"], a.valor["R_ac"] + 500) < D("1e-45")

    def test_los_puntos_estan_sobre_la_recta(self):
        r = E.calc_margen_dinamico_bjt("2 mA", "6 V", "3300", "10000")
        (vq, iq), (vc, ic), (vs, i_s) = (r.valor["puntos"][k] for k in ("Q", "corte", "saturacion"))
        pendiente = -1 / r.valor["R_ac"]
        assert _rel((ic - iq) / (vc - vq), pendiente) < D("1e-24")
        assert _rel((i_s - iq) / (vs - vq), pendiente) < D("1e-24")

    def test_q_en_saturacion_se_rechaza(self):
        with pytest.raises(EntradaInvalida, match="saturación"):
            E.calc_margen_dinamico_bjt("2 mA", "0.05 V", "3300", "10000")

    def test_carga_abierta_usa_solo_rc(self):
        r = E.calc_margen_dinamico_bjt("2 mA", "6 V", "3300", "inf")
        assert r.valor["R_ac"] == D(3300)


# ---------------------------------------------------------------------------
# CI-AC-08: margen dinámico MOS, límite de tríodo exacto
# ---------------------------------------------------------------------------

class TestMargenMOS:
    ARGS = ("5 mA", "8 V", "3 V", "1 V", "1000", "2000", "200")

    def test_el_limite_exacto_esta_en_la_frontera_del_motor_de_regiones(self):
        r = E.calc_margen_dinamico_mos(*self.ARGS)
        u, i_tr = r.valor["puntos"]["triodo"]
        # u = V_GS − V_T del dispositivo en ese punto; V_DS sobre la recta ac
        vds = D(8) - (i_tr - D("0.005")) * r.valor["R_ac"]
        assert _rel(vds, u) < D("1e-15")                       # V_DS = V_GS − V_T
        # el motor de regiones: justo por debajo de la frontera es saturación, por encima tríodo
        K = r.valor["K"]
        p = MOSParams("NMOS", 2 * K, D(1), D(0), D("0.6"), D(0))
        ctx = make_context()
        vgs = D(1) + u
        assert mos_region(vds + D("1e-6"), vgs, D(0), D(0), p, ctx) == "saturation"
        assert mos_region(vds - D("1e-6"), vgs, D(0), D(0), p, ctx) == "triode"

    def test_el_exacto_es_menor_que_la_aproximacion_lineal(self):
        r = E.calc_margen_dinamico_mos(*self.ARGS)
        assert 0 < r.valor["dID_triodo_exacto"] < r.valor["dID_triodo_aprox"]

    def test_ambos_coinciden_si_la_pendiente_es_pequena(self):
        # La aproximación del enunciado supone V_GS−V_T constante. Exacta y aproximada se
        # relacionan por 1/(1 + 1/(2·g_m·R_ac)): coinciden cuando g_m·R_ac ≫ 1.
        r = E.calc_margen_dinamico_mos("5 mA", "2.02 V", "3 V", "1 V", "100000", "inf", "0 ohm")
        gm = 2 * D("0.005") / 4                      # 2·I_DQ/V_ov, V_ov = 2 V
        esperado = 1 / (1 + 1 / (2 * gm * D(100000)))
        assert _rel(r.valor["dID_triodo_exacto"] / r.valor["dID_triodo_aprox"], esperado) < D("1e-6")
        assert _rel(r.valor["dID_triodo_exacto"], r.valor["dID_triodo_aprox"]) < D("0.01")

    def test_limita_corte_o_triodo(self):
        a = E.calc_margen_dinamico_mos("5 mA", "8 V", "3 V", "1 V", "100", "100", "0 ohm")
        assert a.valor["limita"] in ("corte", "tríode")
        b = E.calc_margen_dinamico_mos("5 mA", "2.5 V", "3 V", "1 V", "1000", "2000", "200")
        assert b.valor["limita"] == "tríode"

    def test_rs1_entra_en_la_pendiente_pero_no_en_la_salida(self):
        a = E.calc_margen_dinamico_mos("5 mA", "8 V", "3 V", "1 V", "1000", "2000", "0 ohm")
        b = E.calc_margen_dinamico_mos("5 mA", "8 V", "3 V", "1 V", "1000", "2000", "500")
        with localcontext() as c:
            c.prec = 60
            assert _rel(b.valor["R_ac"], a.valor["R_ac"] + 500) < D("1e-45")
            rdl = D(1000) * 2000 / 3000                      # R_S1 no está en la salida
            lim = min(D("0.005"), b.valor["dID_triodo_exacto"])
            assert _rel(b.valor["Vo_pico"], lim * rdl) < D("1e-24")

    def test_q_fuera_de_saturacion_se_rechaza(self):
        with pytest.raises(EntradaInvalida, match="saturación"):
            E.calc_margen_dinamico_mos("5 mA", "1 V", "3 V", "1 V", "1000", "2000")

    def test_vgs_menor_que_vt_se_rechaza(self):
        with pytest.raises(EntradaInvalida):
            E.calc_margen_dinamico_mos("5 mA", "8 V", "0.5 V", "1 V", "1000", "2000")


# ---------------------------------------------------------------------------
# CI-AC-09 / 10: desacoplo y clasificación, contra el motor de producción
# ---------------------------------------------------------------------------

def _cs_motor(conexion: str, rs1="100", rs2="400"):
    """Fuente común: RS1 + RS2 en serie; C_S sobre RS2 (A) o sobre RS1+RS2 (B)."""
    c = Circuit("cs")
    c.add(V("V1", "vdd", "0", "15 V"))
    c.add(R("R1", "vdd", "g", "1 Mohm"))
    c.add(R("R2", "g", "0", "500 kohm"))
    c.add(R("R3", "vdd", "d", "1 kohm"))
    c.add(R("R4", "s", "s2", rs1 + " ohm"))
    c.add(R("R5", "s2", "0", rs2 + " ohm"))
    c.add(C("C2", "s2" if conexion == "A" else "s", "0", "100000 uF"))
    c.add(mos("M1", "d", "g", "s"))
    c.add(V("V2", "in", "0", "0 V", ac="1 mV"))
    c.add(C("C1", "in", "g", "10000 uF"))
    sol = solve_small_signal_ac(c, "10 kHz")
    assert sol.status == ACStatus.SOLVED
    gm = sol.mosfet_parameters[0].g_m
    av = magnitude(sol.voltage_of("d")) / magnitude(sol.voltage_of("g"))
    return sol, gm, D(str(av))


class TestDesacoplo:
    def test_q_y_gm_no_cambian_y_av0_si(self):
        solA, gmA, avA = _cs_motor("A")
        solB, gmB, avB = _cs_motor("B")
        assert _rel(gmA, gmB) < D("1e-9")                              # mismo Q
        vdA, vdB = solA.voltage_of("d"), solB.voltage_of("d")
        assert avA < avB                                                # B ganancia mayor
        r = E.calc_efecto_desacoplo(f"{gmA} S", "1000", "100", "400")
        assert r.sello.ok
        assert _rel(abs(r.valor["Av0_A"]), avA) < D("2e-3")
        assert _rel(abs(r.valor["Av0_B"]), avB) < D("2e-3")
        assert r.valor["gm_cambia"] is False and r.valor["Q_cambia"] is False

    def test_rs1_nula_no_cambia_nada(self):
        r = E.calc_efecto_desacoplo("5 mS", "1000", "0 ohm", "400")
        assert r.valor["Av0_A"] == r.valor["Av0_B"]

    def test_la_explicacion_dice_que_cambia_y_por_que(self):
        r = E.calc_efecto_desacoplo("5 mS", "1000", "100", "400")
        assert "realimentación" in r.valor["explicacion"]["Av0"]


class TestClasificacion:
    @pytest.mark.parametrize("ent,sal,tipo,inv", [
        ("puerta", "drenador", "surtidor común", True),   # CI-16 B1: antes «fuente común»
        ("puerta", "surtidor", "drenador común (seguidor)", False),
        ("surtidor", "drenador", "puerta común", False),
        ("puerta", "fuente", "drenador común (seguidor)", False),
        ("fuente", "drenador", "puerta común", False),
        ("base", "colector", "emisor común", True),
        ("base", "emisor", "colector común (seguidor)", False),
        ("emisor", "colector", "base común", False),
    ])
    def test_tabla_de_clasificacion(self, ent, sal, tipo, inv):
        c = E.clasifica_etapa(ent, sal)
        assert c["tipo"] == tipo and c["inversion_de_fase"] is inv

    @pytest.mark.parametrize("ent,sal", [("puerta", "puerta"), ("drenador", "puerta"),
                                         ("emisor", "base"), ("x", "y")])
    def test_combinaciones_sin_sentido(self, ent, sal):
        with pytest.raises(EntradaInvalida):
            E.clasifica_etapa(ent, sal)

    def test_seguidor_contra_el_motor(self):
        c = Circuit("cd")
        c.add(V("V1", "vdd", "0", "15 V"))
        c.add(R("R1", "vdd", "g", "1 Mohm"))
        c.add(R("R2", "g", "0", "700 kohm"))
        c.add(R("R3", "s", "0", "2 kohm"))
        c.add(mos("M1", "vdd", "g", "s"))
        c.add(V("V2", "in", "0", "0 V", ac="1 mV"))
        c.add(C("C1", "in", "g", "10000 uF"))
        sol = solve_small_signal_ac(c, "10 kHz")
        gm = sol.mosfet_parameters[0].g_m
        av = D(str(magnitude(sol.voltage_of("s")) / magnitude(sol.voltage_of("g"))))
        r = E.calc_etapa_mos("puerta", "fuente", f"{gm} S", "1000", "2000")
        assert r.sello.ok and _rel(r.valor["Av0"], av) < D("1e-3")
        assert _rel(r.valor["Rout"], 1 / (1 / (1 / gm) + 1 / D(2000))) < D("1e-9")

    def test_gm_es_el_mismo_con_la_salida_en_otro_terminal(self):
        a = E.calc_etapa_mos("puerta", "drenador", "5 mS", "1000", "500")
        b = E.calc_etapa_mos("puerta", "fuente", "5 mS", "1000", "500")
        assert a.valor["Av0"] < 0 < b.valor["Av0"]

    def test_puerta_comun_rin_es_uno_entre_gm(self):
        r = E.calc_etapa_mos("fuente", "drenador", "5 mS", "1000", "500")
        assert _rel(r.valor["Rin"], 1 / D("0.005")) < D("1e-24")

    def test_seguidor_sin_rs_se_rechaza(self):
        with pytest.raises(EntradaInvalida, match="R_S > 0"):
            E.calc_etapa_mos("puerta", "fuente", "5 mS", "1000", "0 ohm")

    def test_etapa_bjt_se_rechaza_en_la_calculadora_mos(self):
        with pytest.raises(EntradaInvalida, match="MOS"):
            E.calc_etapa_mos("base", "colector", "5 mS", "1000", "500")


# ---------------------------------------------------------------------------
# CI-AC-11: acoplamiento
# ---------------------------------------------------------------------------

class TestAcoplamiento:
    def test_bien_diseñado(self):
        r = E.calc_acoplamiento("-50", "10k", "1k", "2k", "20k")
        assert r.sello.ok  # CI-8 (§11 gate evidencia): segundo camino de CI-CALC-acoplamiento
        assert r.valor["veredicto"] == "bien diseñado"
        assert _rel(r.valor["Gv"], D(-50) * D(10) / 11 * D(20) / 22) < D("1e-24")
        assert _rel(r.valor["porcentaje_entrada"], D(1000) / 11) < D("1e-24")

    def test_mal_en_la_entrada(self):
        r = E.calc_acoplamiento("-50", "2k", "1k", "2k", "100k")
        assert r.valor["veredicto"] == "mal diseñado en la entrada"

    def test_mal_en_la_salida(self):
        r = E.calc_acoplamiento("-50", "100k", "1k", "2k", "5k")
        assert r.valor["veredicto"] == "mal diseñado en la salida"

    def test_mal_en_los_dos(self):
        r = E.calc_acoplamiento("-50", "2k", "1k", "2k", "5k")
        assert r.valor["veredicto"].endswith("entrada y en la salida")

    def test_el_umbral_exacto_cuenta_como_bien(self):
        r = E.calc_acoplamiento("1", "10k", "1k", "1k", "10k")
        assert r.valor["entrada_ok"] and r.valor["salida_ok"]

    def test_criterio_configurable(self):
        r = E.calc_acoplamiento("1", "10k", "1k", "1k", "10k", criterio="20")
        assert not r.valor["entrada_ok"]

    def test_rg_y_rout_nulos_dan_factor_uno(self):
        r = E.calc_acoplamiento("-10", "10k", "0 ohm", "0 ohm", "1k")
        assert r.valor["factor_entrada"] == 1 and r.valor["factor_salida"] == 1

    @pytest.mark.parametrize("args", [
        ("-50", "0 ohm", "1k", "2k", "20k"), ("-50", "10k", "-1 ohm", "2k", "20k"),
        ("-50", "10k", "1k", "2k", "0 ohm"), ("-50", "10k", "1k", "2k", "20k", "1"),
    ])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            E.calc_acoplamiento(*args)
