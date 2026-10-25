"""CI-DEV-14 (ruptura), CI-AC-03 (modelos π y T del BJT), CI-DEV-20 (r_d del diodo),
CI-DEV-41 (banco de cuestiones) y CI-AC-46 (calculadora de nota).

Oráculos independientes:

* ruptura: la fórmula empírica de Sze en ``float`` y el campo de Poisson; anclas de libro;
* BJT y diodo: el motor de producción ``solve_small_signal_ac`` sobre circuitos polarizados;
* cuestiones: cada respuesta se contrasta con el motor correspondiente (y se prueba que la
  verificación **puede fallar**);
* nota: barrido exhaustivo de la nota final en ``Fraction`` y propiedades (monotonía, cotas).
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.application import nota_final as N
from academic_core.domain.engineering.ac import ACStatus, solve_small_signal_ac
from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import cuestiones as C
from academic_core.domain.engineering.circuits import etapas as E
from academic_core.domain.engineering.circuits import semiconductores as S
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.units import parse_quantity as Q
from academic_core.errors import ValidationError

constants = pytest.importorskip("scipy.constants")
optimize = pytest.importorskip("scipy.optimize")
D = Decimal
Q_E, K_B = constants.e, constants.k


def _f(x) -> float:
    return float(x)


def _close(a, b, rel=1e-9) -> bool:
    return abs(a - b) <= rel * max(1.0, abs(a), abs(b))


# ---------------------------------------------------------------------------
# CI-DEV-14: ruptura
# ---------------------------------------------------------------------------

def _sze(n_cm3: float) -> float:
    return 60.0 * (n_cm3 / 1e16) ** -0.75


class TestRuptura:
    @pytest.mark.parametrize("n,esperado,tipo", [
        ("1e15 cm-3", 337.4, "avalancha"), ("1e16 cm-3", 60.0, "avalancha"),
        ("1e17 cm-3", 10.7, "avalancha"), ("1e18 cm-3", 1.9, "Zener"),
    ])
    def test_anclas_de_libro(self, n, esperado, tipo):
        r = S.calc_ruptura(n, "1e22 cm-3")                     # p⁺–n: manda el lado poco dopado
        assert abs(_f(r.valor["VBR"]) - esperado) / esperado < 5e-3
        na = float(n.split()[0])
        n_ef = na * 1e22 / (na + 1e22)                              # dopaje efectivo exacto
        assert abs(_f(r.valor["VBR"]) - _sze(n_ef)) / esperado < 1e-9   # la fórmula de Sze
        assert tipo in r.valor["tipo"]
        assert r.sello.ok

    def test_dopaje_efectivo_en_union_simetrica(self):
        r = S.calc_ruptura("1e16 cm-3", "1e16 cm-3")
        assert _close(_f(r.valor["N_efectivo"]), 0.5e22)
        assert _close(_f(r.valor["VBR_300K"]), _sze(0.5e16), 1e-12)

    def test_vbr_decrece_al_aumentar_el_dopaje(self):
        v = [_f(S.calc_ruptura(f"{n} cm-3", "1e22 cm-3").valor["VBR"]) for n in ("1e15", "1e16", "1e17", "1e18")]
        assert v == sorted(v, reverse=True)

    def test_clasificacion_por_umbrales(self):
        assert "Zener" in S.calc_ruptura("1e18 cm-3", "1e22 cm-3").valor["tipo"]
        assert "mixto" in S.calc_ruptura("2e17 cm-3", "1e22 cm-3").valor["tipo"]
        assert "avalancha" in S.calc_ruptura("1e16 cm-3", "1e22 cm-3").valor["tipo"]

    def test_coeficiente_de_temperatura_segun_el_mecanismo(self):
        av_300 = S.calc_ruptura("1e16 cm-3", "1e22 cm-3", "300 K").valor["VBR"]
        av_400 = S.calc_ruptura("1e16 cm-3", "1e22 cm-3", "400 K").valor["VBR"]
        z_300 = S.calc_ruptura("1e18 cm-3", "1e22 cm-3", "300 K").valor["VBR"]
        z_400 = S.calc_ruptura("1e18 cm-3", "1e22 cm-3", "400 K").valor["VBR"]
        assert av_400 > av_300 and z_400 < z_300

    def test_campo_maximo_contra_poisson_en_float(self):
        r = S.calc_ruptura("1e16 cm-3", "1e22 cm-3")
        eps = 11.7 * 8.8541878128e-12
        n_ef = 1e22 * 1e28 / (1e22 + 1e28)
        vbi = K_B * 300 / Q_E * math.log(1e22 * 1e28 / (1.5e16) ** 2)
        e_max = math.sqrt(2 * Q_E * n_ef * (vbi + _f(r.valor["VBR"])) / eps)
        assert _close(_f(r.valor["E_max"]), e_max, 1e-9)
        assert 1.5e5 < _f(r.valor["E_max_V_cm"]) < 2e6              # banda del campo crítico del Si
        w = eps * e_max / (Q_E * n_ef)
        assert _close(_f(r.valor["W_br"]), w, 1e-9)

    def test_multiplicacion(self):
        vbr = S.calc_ruptura("1e16 cm-3", "1e22 cm-3").valor["VBR"]   # N_efectivo difiere ~1e-6 de 1e16
        vf = _f(vbr)
        r = S.calc_ruptura("1e16 cm-3", "1e22 cm-3", "300 K", "3",
                           ["0 V", "30 V", "59 V", f"{vbr} V", f"{vbr + 1} V"])
        m = [x for _, x in r.valor["M"]]
        assert m[0] == 1
        assert _close(_f(m[1]), 1 / (1 - (30 / vf) ** 3), 1e-9)
        assert _close(_f(m[2]), 1 / (1 - (59 / vf) ** 3), 1e-9)
        # en V_BR exacto M → ∞; la cadena de texto redondea V_BR a 50 cifras y puede quedar un
        # 10⁻⁵⁰ por debajo: M enorme pero finita. Por encima, siempre None.
        assert (m[3] is None or m[3] > 1e20) and m[4] is None

    def test_exponente_de_miller(self):
        a = S.calc_ruptura("1e16 cm-3", "1e22 cm-3", "300 K", "3", ["50 V"]).valor["M"][0][1]
        b = S.calc_ruptura("1e16 cm-3", "1e22 cm-3", "300 K", "6", ["50 V"]).valor["M"][0][1]
        vbr = _f(S.calc_ruptura("1e16 cm-3", "1e22 cm-3").valor["VBR"])
        assert a != b and _close(_f(b), 1 / (1 - (50 / vbr) ** 6), 1e-9)

    def test_el_modelo_se_declara_empirico(self):
        r = S.calc_ruptura("1e16 cm-3", "1e22 cm-3")
        assert "empírico" in r.valor["modelo"] and "empírico" in r.traza.texto()

    @pytest.mark.parametrize("args", [
        ("0 cm-3", "1e22 cm-3"), ("1e16 cm-3", "-1 cm-3"), ("1e16", "1e22 cm-3"),
        ("1e16 cm-3", "1e22 cm-3", "0 K"), ("1e16 cm-3", "1e22 cm-3", "300 K", "1"),
        ("1e16 cm-3", "1e22 cm-3", "300 K", "9"),
    ])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            S.calc_ruptura(*args)

    def test_tension_negativa_se_rechaza(self):
        with pytest.raises(EntradaInvalida):
            S.calc_ruptura("1e16 cm-3", "1e22 cm-3", "300 K", "3", ["-5 V"])


# ---------------------------------------------------------------------------
# CI-AC-03 y CI-DEV-20 contra el motor de producción
# ---------------------------------------------------------------------------

def _bjt():
    return Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"}, parameters={
        "polarity": "NPN", "Is": Q("1e-14 A"), "Bf": Q("100"), "Br": Q("1"), "Nf": Q("1"),
        "Nr": Q("1"), "Vt": Q("0.0258649 V")})


def _polarizado():
    c = Circuit("ce")
    c.add(Component("V1", "V", Q("15 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("R1", "R", Q("100 kohm"), {"1": "vcc", "2": "b"}))
    c.add(Component("R2", "R", Q("10 kohm"), {"1": "b", "2": "0"}))
    c.add(Component("R3", "R", Q("3.3 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R4", "R", Q("1 kohm"), {"1": "e", "2": "0"}))
    c.add(_bjt())
    c.add(Component("V2", "V", Q("0 V"), {"+": "in", "-": "0"},
                    parameters={"ac_mag": Q("1 mV"), "ac_phase": D(0)}))
    c.add(Component("C1", "C", Q("10 uF"), {"1": "in", "2": "b"}))
    return c


class TestBjtModelos:
    def test_gm_y_rpi_contra_el_motor(self):
        sol = solve_small_signal_ac(_polarizado(), "1000 Hz")
        assert sol.status == ACStatus.SOLVED
        bp = sol.bjt_parameters[0]
        r = E.calc_bjt_modelos(f"{bp.i_c0} A", "100", vt="0.0258649 V")
        assert _close(_f(r.valor["gm"]), _f(bp.g_m), 1e-6)
        assert _close(_f(r.valor["r_pi"]), _f(bp.r_pi), 1e-6)
        assert r.sello.ok

    def test_re_es_vt_entre_ie(self):
        bp = solve_small_signal_ac(_polarizado(), "1000 Hz").bjt_parameters[0]
        r = E.calc_bjt_modelos(f"{bp.i_c0} A", "100", vt="0.0258649 V")
        assert _close(_f(r.valor["re"]), 0.0258649 / abs(_f(bp.i_e0)), 1e-6)

    @pytest.mark.parametrize("ic,beta", [("1 mA", "50"), ("2 mA", "100"), ("10 mA", "300")])
    def test_equivalencias_pi_t(self, ic, beta):
        r = E.calc_bjt_modelos(ic, beta)
        v = r.valor
        b = float(beta)
        assert _close(_f(v["r_pi"]), (b + 1) * _f(v["re"]), 1e-12)
        assert _close(_f(v["gm"]) * _f(v["r_pi"]), b, 1e-12)
        assert _close(_f(v["alfa"]), b / (b + 1), 1e-12)
        assert _close(_f(v["gm"]), _f(v["alfa"]) / _f(v["re"]), 1e-12)
        assert r.sello.ok

    def test_ro_con_tension_de_early(self):
        r = E.calc_bjt_modelos("2 mA", "100", va="100 V")
        assert _close(_f(r.valor["ro"]), 100 / 2e-3, 1e-12)
        assert E.calc_bjt_modelos("2 mA", "100").valor["ro"] is None

    @pytest.mark.parametrize("args", [("0 mA", "100"), ("2 mA", "0"), ("2 mA", "100", None, "0 V")])
    def test_invalidas(self, args):
        with pytest.raises(EntradaInvalida):
            E.calc_bjt_modelos(*args)


class TestDiodoPequenaSenal:
    def test_gd_contra_el_motor_y_contra_brentq(self):
        c = Circuit("d")
        c.add(Component("V1", "V", Q("5 V"), {"+": "a", "-": "0"}))
        c.add(Component("R1", "R", Q("1 kohm"), {"1": "a", "2": "k"}))
        c.add(Component("D1", "D", None, {"A": "k", "K": "0"},
                        parameters={"Is": Q("1e-14 A"), "n": Q("1"), "Vt": Q("0.02585 V")}))
        c.add(Component("V2", "V", Q("0 V"), {"+": "in", "-": "0"},
                        parameters={"ac_mag": Q("1 mV"), "ac_phase": D(0)}))
        c.add(Component("C1", "C", Q("10 uF"), {"1": "in", "2": "k"}))
        sol = solve_small_signal_ac(c, "1000 Hz")
        assert sol.status == ACStatus.SOLVED
        dp = sol.diode_parameters[0]
        # oráculo independiente: I_D de la ecuación (5 − V)/1000 = Is(e^{V/Vt} − 1)
        vd = optimize.brentq(lambda v: (5 - v) / 1000 - 1e-14 * (math.exp(v / 0.02585) - 1), 0.1, 1.0, xtol=1e-15)
        i_d = (5 - vd) / 1000
        assert _close(_f(dp.i_d0), i_d, 1e-6)
        assert _close(_f(dp.g_d), (i_d + 1e-14) / 0.02585, 1e-6)
        assert _close(_f(dp.r_d) * _f(dp.g_d), 1.0, 1e-12)
        assert 5 < _f(dp.r_d) < 7                               # ≈ 6 Ω a 4,3 mA


# ---------------------------------------------------------------------------
# CI-DEV-41: cuestiones
# ---------------------------------------------------------------------------

class TestCuestiones:
    def test_todas_las_variantes_se_verifican_con_el_motor(self):
        r = C.verifica_banco(15)
        assert r["preguntas"] == 12 and r["total"] == 180
        assert r["verificadas"] == r["total"], r["fallos"][:3]

    def test_determinismo_por_semilla(self):
        for id_ in C.banco():
            assert C.genera(id_, 7) == C.genera(id_, 7)

    def test_las_semillas_varian_los_parametros(self):
        for id_ in ("Q01", "Q03", "Q04"):
            assert len({C.genera(id_, s).enunciado for s in range(20)}) > 2

    def test_cada_cuestion_lleva_justificacion_y_detalle(self):
        for id_ in C.banco():
            c = C.genera(id_, 3)
            assert c.justificacion and c.detalle and c.enunciado and c.tema

    def test_responde_ignora_tildes_y_mayusculas(self):
        c = C.genera("Q07", 0)
        assert C.responde(c, "  DESACOPLADA ")[0]
        assert C.responde(c, "sin desacoplar")[0] is False
        assert C.responde(c, "")[0] is False
        c4 = C.genera("Q04", 1)
        assert C.responde(c4, c4.respuesta.upper())[0]
        assert C.responde(C.Cuestion("X", "t", "e", (), "saturacion", "j"), "Saturación")[0]
        assert C.responde(C.Cuestion("X", "t", "e", (), "triodo", "j"), "TRÍODO")[0]

    def test_la_clave_correcta_siempre_esta_entre_las_opciones(self):
        for id_ in C.banco():
            for s in range(6):
                c = C.genera(id_, s)
                if c.opciones:
                    assert c.respuesta in c.opciones

    def test_q01_region_contra_la_regla_a_mano(self):
        for s in range(30):
            c = C.genera("Q01", s)
            vt, vgs, vds = c.datos["vt"], c.datos["vgs"], c.datos["vds"]
            esperado = "corte" if vgs <= vt else "triodo" if vds < vgs - vt else "saturacion"
            assert c.respuesta == esperado

    def test_q08_ganancia_del_inversor(self):
        for s in range(10):
            c = C.genera("Q08", s)
            rin = int(c.datos["rin"].replace("k", "000"))
            rf = int(c.datos["rf"].replace("k", "000"))
            assert Fraction(c.respuesta) == -Fraction(rf, rin)

    def test_la_verificacion_puede_fallar(self, monkeypatch):
        """Una clave de respuestas errónea no puede salir como verificada."""
        malo = C.Cuestion("Q04", "Diodo", "x", ("si", "no"), "no", "j", {}, False, "motor discrepa")
        monkeypatch.setitem(C._GENERADORES, "Q04", lambda g: malo)
        r = C.verifica_banco(2)
        assert r["verificadas"] < r["total"] and any(f[0] == "Q04" for f in r["fallos"])

    def test_q03_las_tres_regiones_aparecen_y_se_verifican(self):
        vistos = {C.genera("Q03", s).respuesta for s in range(40)}
        assert vistos == {"activa", "saturacion", "corte"}

    def test_id_o_semilla_invalidos(self):
        for bad in (("Q99", 0), ("Q01", -1), ("Q01", True), ("Q01", 1.5)):
            with pytest.raises(EntradaInvalida):
                C.genera(*bad)
        with pytest.raises(EntradaInvalida):
            C.verifica_banco(0)


# ---------------------------------------------------------------------------
# CI-AC-46: nota final
# ---------------------------------------------------------------------------

def _cce(lab, prob, expar, exfin):
    a = 0.1 * lab + 0.1 * prob + 0.3 * expar + 0.5 * exfin
    b = 0.1 * lab + 0.1 * prob + 0.8 * exfin
    return max(a, b)


def _ac(ef, ep1, ep2):
    return max(ef, 0.6 * ef + 0.2 * ep1 + 0.2 * ep2, 0.8 * ef + 0.2 * ep1, 0.8 * ef + 0.2 * ep2)


class TestNotaFinal:
    def test_cce_a_mano(self):
        r = N.nota_final_cce("8", "7", "6,5", "5")
        assert r.nota == Fraction(119, 20) and r.redondeada == D("5.95") and r.aprueba
        assert r.ganadora == "0,1·LAB + 0,1·PROB + 0,3·EXPAR + 0,5·EXFIN"

    def test_cce_gana_la_segunda_cuando_el_parcial_es_malo(self):
        r = N.nota_final_cce("8", "7", "0", "9")
        assert r.ganadora == "0,1·LAB + 0,1·PROB + 0,8·EXFIN" and r.nota == Fraction(1.5 + 7.2).limit_denominator(100)

    def test_ac_a_mano(self):
        r = N.nota_final_ac("4", "8", "9")
        assert r.nota == Fraction(29, 5) and r.ganadora == "0,6·EF + 0,2·EP1 + 0,2·EP2"

    def test_ac_el_final_solo_si_es_lo_mejor(self):
        r = N.nota_final_ac("9", "2", "1")
        assert r.nota == 9 and r.ganadora == "EF"

    @pytest.mark.parametrize("vals", [(10, 10, 10, 10), (0, 0, 0, 0), (5, 5, 5, 5), (3.5, 8, 2, 6.5), (9, 1, 10, 0)])
    def test_cce_contra_float(self, vals):
        r = N.nota_final_cce(*(str(v) for v in vals))
        assert abs(float(r.nota) - _cce(*vals)) < 1e-12

    @pytest.mark.parametrize("vals", [(10, 10, 10), (0, 0, 0), (5, 3, 8), (2.5, 9, 4), (7, 0, 10)])
    def test_ac_contra_float(self, vals):
        r = N.nota_final_ac(*(str(v) for v in vals))
        assert abs(float(r.nota) - _ac(*vals)) < 1e-12

    def test_la_nota_nunca_baja_de_cada_candidata(self):
        for ef in range(0, 11):
            r = N.nota_final_ac(str(ef), "3", "6")
            assert all(r.nota >= v for _, v in r.candidatas)

    def test_monotonia_en_el_examen_final(self):
        prev = Fraction(-1)
        for k in range(0, 101):
            n = N.nota_final_cce("6", "6", "4", Fraction(k, 10)).nota
            assert n >= prev
            prev = n

    def test_el_redondeo_no_decide_el_aprobado(self):
        # 4,996 se muestra como 5,00 pero no aprueba: el redondeo oficial no consta en la guía
        r = N.nota_final_ac("4.996", "0", "0")
        assert r.redondeada == D("5.00") and not r.aprueba

    def test_coma_decimal_y_punto(self):
        assert N.nota_final_ac("6,5", "5", "5").nota == N.nota_final_ac("6.5", "5", "5").nota

    @pytest.mark.parametrize("args", [("11", "5", "5", "5"), ("-1", "5", "5", "5"), ("x", "5", "5", "5"),
                                      (5.0, "5", "5", "5"), (True, "5", "5", "5"), ("", "5", "5", "5")])
    def test_notas_invalidas(self, args):
        with pytest.raises(ValidationError):
            N.nota_final_cce(*args)

    def test_ac_invalida(self):
        with pytest.raises(ValidationError):
            N.nota_final_ac("5", "5", "10,01")


class TestNotaNecesaria:
    def test_cce_a_mano_y_barrido(self):
        r = N.nota_necesaria_cce("8", "7", "4")
        assert r.minima == Fraction(35, 8) and r.alcanzable and r.verificada
        # contra un barrido propio: la menor nota (paso 0,001) con NF ≥ 5
        barrido = next(k / 1000 for k in range(0, 10001) if _cce(8, 7, 4, k / 1000) >= 5)
        assert abs(float(r.minima) - barrido) < 1e-3

    def test_ac_a_mano(self):
        r = N.nota_necesaria_ac("6", "3")
        assert r.minima == Fraction(19, 4) and r.verificada
        barrido = next(k / 1000 for k in range(0, 10001) if _ac(k / 1000, 6, 3) >= 5)
        assert abs(float(r.minima) - barrido) < 1e-3

    def test_no_alcanzable(self):
        r = N.nota_necesaria_cce("0", "0", "0", "9")
        assert not r.alcanzable and r.minima is None and "ni con un 10" in r.mensaje and r.verificada

    def test_ya_conseguida(self):
        r = N.nota_necesaria_cce("10", "10", "10", "5")
        assert r.ya_conseguida and r.minima == 0 and "ya llegas" in r.mensaje

    def test_al_limite_se_alcanza_con_un_diez(self):
        r = N.nota_necesaria_cce("0", "0", "0", "8")                 # 0,8·10 = 8 justo
        assert r.alcanzable and r.minima == 10

    def test_con_el_minimo_se_llega_y_un_poco_menos_no(self):
        for args in (("8", "7", "4"), ("5", "5", "2"), ("9", "3", "1")):
            r = N.nota_necesaria_cce(*args, objetivo="6")
            if r.alcanzable and r.minima > 0:
                assert N.nota_final_cce(*args, r.minima).nota >= 6
                assert N.nota_final_cce(*args, r.minima - Fraction(1, 100)).nota < 6

    def test_objetivo_ac_con_parciales_altos(self):
        r = N.nota_necesaria_ac("10", "10", "7")                      # 0,6·EF + 4 ≥ 7 → EF ≥ 5, 0,8·EF + 2 → 6,25
        assert r.minima == 5 and r.formula.startswith("0,6")

    @pytest.mark.parametrize("args,kw", [(("11", "5", "5"), {}), (("5", "5", "5"), {"objetivo": "11"}),
                                         (("5", "5", "x"), {}), ((5.0, "5", "5"), {})])
    def test_invalidas(self, args, kw):
        with pytest.raises(ValidationError):
            N.nota_necesaria_cce(*args, **kw)
