# SPDX-License-Identifier: MIT
"""Pruebas de ``inverso_tramos`` (despeje de fuentes y identificación de parámetros).

Oráculos independientes del motor: fórmulas cerradas escritas a mano para cada red
(divisor, superposición, inversor RTL con el BJT a tramos). Pruebas diferenciales: el
circuito directo con las fuentes despejadas se resuelve con ``solve_piecewise_bjt``.
Metamórfica: escalar RC y RBB a la vez no cambia los parámetros identificados. También se
prueban los rechazos y los casos indeterminados o no exactos.
"""

from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.inverso_tramos import (
    Incognita, Medida, Objetivo, despeja_fuentes, identifica_parametros,
)
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, ModeloInconsistente
from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos, solve_piecewise_bjt


def red(texto: str):
    c, info = parse_spice("* prueba\n" + texto)
    assert not info.ignoradas
    return c


# ----------------------------------------------------------------- despeje lineal

PUENTE = """V1 a 0 0
V2 b 0 0
R1 a m 1k
R2 m 0 2k
R3 m b 1k
"""


def test_lineal_dos_fuentes_formula_cerrada():
    # nodo m: (V1 − vm)/1k + (V2 − vm)/1k = vm/2k. Con vm = 2 V e I(R1) = 1 mA:
    # V1 = vm + 1 = 3 V; I(R3, m→b) = vm/2k − 1 mA = 0 → V2 = vm = 2 V
    s = despeja_fuentes(red(PUENTE), {}, ["V1", "V2"],
                        [Medida.tension("m", "0", 2), Medida.corriente("R1", F(1, 1000))])
    assert s.valores == {"V1": F(3), "V2": F(2)}
    assert s.solucion.v("m") == 2
    assert s.solucion.potencia_entregada("V1") == F(3, 1000)
    assert len(s.todas) == 1 and not s.indeterminados


def test_lineal_medidas_sobrantes_compatibles_e_incompatibles():
    medidas = [Medida.tension("m", "0", 2), Medida.corriente("R1", F(1, 1000)),
               Medida.corriente("R2", F(1, 1000))]
    assert despeja_fuentes(red(PUENTE), {}, ["V1", "V2"], medidas).valores == {"V1": 3, "V2": 2}
    malas = medidas[:2] + [Medida.corriente("R2", F(2, 1000))]
    with pytest.raises(ModeloInconsistente):
        despeja_fuentes(red(PUENTE), {}, ["V1", "V2"], malas)


def test_lineal_indeterminado_no_elige():
    # dos medidas de la misma tensión: rango 1 < 2
    with pytest.raises(ModeloInconsistente, match="indeterminado"):
        despeja_fuentes(red(PUENTE), {}, ["V1", "V2"],
                        [Medida.tension("m", "0", 2), Medida.corriente("R2", F(1, 1000))])


def test_valor_no_decimal_finito_con_tolerancia():
    # V1 —1k— m —2k— 0: vm = V1·2/3
    c = red("V1 a 0 0\nR1 a m 1k\nR2 m 0 2k\n")
    s = despeja_fuentes(c, {}, ["V1"], [Medida.corriente("R1", F(1, 1000))])
    assert s.valores == {"V1": F(3)}
    s = despeja_fuentes(c, {}, ["V1"], [Medida.tension("m", "0", F(10, 9))])
    assert s.valores == {"V1": F(5, 3)}   # 5/3 no es decimal finito: entra redondeado


def test_fuente_de_corriente_incognita():
    c = red("I1 0 m 0\nR1 m 0 2k\n")
    s = despeja_fuentes(c, {}, ["I1"], [Medida.tension("m", "0", 4)])
    # el valor va en la convención del componente del motor: parse_spice guarda las I con el
    # signo cambiado respecto a la línea SPICE (``I1 0 m 2m`` es −2 mA en el motor)
    assert s.valores == {"I1": F(-2, 1000)}
    assert s.solucion.v("m") == 4


# ----------------------------------------------------------------- despeje a tramos

def test_diodo_estado_y_valor():
    # V1 —1k— a —D(0.7)— 0 y a —1k— 0. Con V(a) = 0.7 y I(R1) = 1.2 mA:
    # V1 = 0.7 + 1.2 = 1.9 V; I(D) = 1.2 − 0.7 = 0.5 mA (ON)
    c = red("V1 in 0 0\nR1 in a 1k\nD1 a 0 DX\nR2 a 0 1k\n.model DX D\n")
    s = despeja_fuentes(c, {"D1": ModeloDiodo("D1", vgamma=F("0.7"))}, ["V1"],
                        [Medida.corriente("R1", F("1.2e-3"))])
    assert s.valores == {"V1": F("1.9")}
    assert s.solucion.estados == {"D1": "ON"}
    assert s.solucion.corriente("D1") == F("0.5e-3")


def test_diodo_en_corte_y_soluciones_multiples():
    c = red("V1 in 0 0\nR1 in a 1k\nD1 a 0 DX\nR2 a 0 1k\n.model DX D\n")
    mods = {"D1": ModeloDiodo("D1", vgamma=F("0.7"))}
    s = despeja_fuentes(c, mods, ["V1"], [Medida.tension("a", "0", F("0.5"))])
    assert s.valores == {"V1": F(1)} and s.solucion.estados == {"D1": "OFF"}
    # V(a) = 0.7 la alcanzan V1 = 1.4 (OFF, en la frontera) y cualquier V1 ≥ 1.4 con D ON:
    # en ON V(a) no depende de V1 → indeterminado; en OFF, V1 = 1.4
    s = despeja_fuentes(c, mods, ["V1"], [Medida.tension("a", "0", F("0.7"))])
    assert s.valores == {"V1": F("1.4")}
    assert [e for e, _m in s.indeterminados] == [{"D1": "ON"}]


def test_bjt_vi_para_vo_formula_cerrada_y_diferencial():
    # RTL: vo = VCC − β·RC·(vi − VBE)/RB en activa → vi = VBE + (VCC − vo)·RB/(β·RC)
    c = red("VCC v 0 5\nV2 i 0 0\nRB i b 10k\nRC v o 1k\nQ1 o b 0 QX\n.model QX NPN\n")
    mods = {"Q1": ModeloBJTTramos("Q1", beta=100, vbe_on=F("0.7"), vce_sat=F("0.2"))}
    s = despeja_fuentes(c, mods, ["V2"], [Medida.tension("o", "0", F("1.7"))])
    esperado = F("0.7") + (5 - F("1.7")) * 10000 / (100 * 1000)
    assert s.valores == {"V2": esperado}
    assert s.solucion.estados == {"Q1": "ACTIVA"}
    # diferencial: el directo con VI despejada da la misma vo
    directo = solve_piecewise_bjt(red(f"VCC v 0 5\nV2 i 0 {float(esperado)}\nRB i b 10k\n"
                                      "RC v o 1k\nQ1 o b 0 QX\n.model QX NPN\n"), mods)
    assert directo.v("o") == F("1.7")


def test_rechazos_despeje():
    c = red(PUENTE)
    with pytest.raises(EntradaInvalida):
        despeja_fuentes(c, {}, [], [Medida.tension("m", "0", 1)])
    with pytest.raises(EntradaInvalida):
        despeja_fuentes(c, {}, ["R1"], [Medida.tension("m", "0", 1)])
    with pytest.raises(EntradaInvalida):
        despeja_fuentes(c, {}, ["V1", "V2"], [Medida.tension("m", "0", 1)])
    with pytest.raises(EntradaInvalida):
        despeja_fuentes(c, {}, ["V1"], [Medida.corriente("R9", 1)])
    d = red("V1 in 0 0\nR1 in a 1k\nD1 a 0 DX\n.model DX D\n")
    with pytest.raises(EntradaInvalida):
        despeja_fuentes(d, {}, ["V1"], [Medida.tension("a", "0", 1)])


# ----------------------------------------------------------------- identificación

def rtl(rc="1k", rb="5k"):
    return red(f"V1 vcc 0 3\nV2 va 0 0\nR1 vcc c {rc}\nR2 va b {rb}\nQ1 c b 0 QX\n.model QX NPN\n")


INCS = [Incognita("Q1", "beta"), Incognita("Q1", "vbe_on"), Incognita("Q1", "vce_sat")]


def objetivos(nml, tw, ls):
    return [Objetivo.igual("nml", nml), Objetivo.igual("tw", tw), Objetivo.igual("ls", ls)]


def test_identifica_formula_cerrada_rtl():
    # VOL = VCE,sat, VIL = VBE,on, VOH = VCC, VIH = VBE,on + RB·(VCC − VCE,sat)/(β·RC).
    # Con VCE,sat = 0.3, VBE,on = 0.6, β = 40, RB/RC = 5: NML = 0.3, LS = 2.7,
    # TW = 5·2.7/40 = 0.3375
    mods = {"Q1": ModeloBJTTramos("Q1", beta=100)}
    r = identifica_parametros(rtl(), mods, "V2", "c", 0, 3, INCS,
                              objetivos(F("0.3"), F("0.3375"), F("2.7")))
    assert r.exacto and r.residuo == 0
    assert r.valores == {("Q1", "beta"): 40, ("Q1", "vbe_on"): F("0.6"), ("Q1", "vce_sat"): F("0.3")}
    assert not r.unicidad_probada


def test_identifica_escala_de_rc_no_cambia_los_parametros():
    mods = {"Q1": ModeloBJTTramos("Q1", beta=100)}
    objs = objetivos(F("0.3"), F("0.3375"), F("2.7"))
    a = identifica_parametros(rtl("1k", "5k"), mods, "V2", "c", 0, 3, INCS, objs)
    b = identifica_parametros(rtl("7k", "35k"), mods, "V2", "c", 0, 3, INCS, objs)
    assert a.valores == b.valores


def test_identifica_resistencia():
    # β = 50, VBE,on = 0.7, VCE,sat = 0.2: TW = RB·2.8/(50·1k); TW = 0.28 → RB = 5k
    mods = {"Q1": ModeloBJTTramos("Q1", beta=50)}
    r = identifica_parametros(rtl("1k", "1k"), mods, "V2", "c", 0, 3,
                              [Incognita("R2")], [Objetivo.igual("tw", F("0.28"))])
    assert r.valores == {("R2", "valor"): 5000} and r.exacto


def test_identifica_no_exacto_con_residuo():
    mods = {"Q1": ModeloBJTTramos("Q1", beta=100)}
    r = identifica_parametros(rtl(), mods, "V2", "c", 0, 3, [Incognita("Q1", "vbe_on")],
                              [Objetivo.igual("vil", F(1, 3))])
    assert not r.exacto and 0 < r.residuo <= F(1, 10**9)


def test_identifica_jacobiano_singular_y_rechazos():
    mods = {"Q1": ModeloBJTTramos("Q1", beta=100)}
    with pytest.raises(ModeloInconsistente):   # LS no depende de β
        identifica_parametros(rtl(), mods, "V2", "c", 0, 3, [Incognita("Q1", "beta")],
                              [Objetivo.igual("ls", F("2.5"))])
    with pytest.raises(EntradaInvalida):       # especificaciones ≠ incógnitas
        identifica_parametros(rtl(), mods, "V2", "c", 0, 3, INCS, [Objetivo.igual("ls", 2)])
    with pytest.raises(EntradaInvalida):       # nombre desconocido
        identifica_parametros(rtl(), mods, "V2", "c", 0, 3, [Incognita("Q1", "beta")],
                              [Objetivo.igual("vx", 1)])
    with pytest.raises(EntradaInvalida):       # campo no admitido
        identifica_parametros(rtl(), mods, "V2", "c", 0, 3, [Incognita("Q1", "ref")],
                              [Objetivo.igual("ls", 2)])
    with pytest.raises(EntradaInvalida):       # la fuente barrida no es incógnita
        identifica_parametros(rtl(), mods, "V2", "c", 0, 3, [Incognita("V2")],
                              [Objetivo.igual("ls", 2)])


def test_niveles_logicos_transicion_que_no_empieza_en_voh_se_rechaza():
    # regresión (2026-12-09): antes escapaba un StopIteration
    from academic_core.domain.circuits.circuits.tramos_bjt import (
        CaracteristicaBJT, TramoBJT, niveles_logicos,
    )
    car = CaracteristicaBJT("V2", "c", (
        TramoBJT(F(0), F(1), (("Q1", "CORTE"),), F(0), F(3)),
        TramoBJT(F(1), F(2), (("Q1", "ACTIVA"),), F(-1), F("3.9")),
        TramoBJT(F(2), F(3), (("Q1", "SATURACION"),), F(0), F("1.9")),
    ))
    with pytest.raises(EntradaInvalida, match="transición"):
        niveles_logicos(car)


def test_balance_potencias_formula_cerrada():
    # V1 = 10 V con R1 = 1k y R2 = 4k en serie: I = 2 mA; P(R1) = 4 mW, P(R2) = 16 mW,
    # V1 aporta 20 mW. Con un diodo de Vγ = 0.7 V en serie: I = 9.3/5k, P(D) = 0.7·I.
    from academic_core.domain.circuits.circuits.inverso_tramos import _solucion_lineal
    b = _solucion_lineal(red("V1 a 0 10\nR1 a m 1k\nR2 m 0 4k\n")).balance_potencias()
    assert b.consumida == b.aportada == F(20, 1000)
    assert b.aportan == ("V1",) and b.consumen == ("R1", "R2")
    assert b.por_elemento["R1"] == F(4, 1000) and b.por_elemento["R2"] == F(16, 1000)
    s = solve_piecewise_bjt(red("V1 a 0 10\nR1 a m 1k\nD1 m n DX\nR2 n 0 4k\n.model DX D\n"),
                            {"D1": ModeloDiodo("D1", vgamma=F("0.7"))})
    b = s.balance_potencias()
    i = F("9.3") / 5000
    assert b.por_elemento["D1"] == F("0.7") * i and b.aportada == 10 * i == b.consumida
    assert b.consumen == ("D1", "R1", "R2")
