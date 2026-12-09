# SPDX-License-Identifier: MIT
"""Pruebas de ``tramos_bjt``: BJT y diodos a tramos (2026-12-08).

Oráculo independiente: fórmulas cerradas a mano de cada configuración (malla de base y
malla de colector), que no pasan por el MNA. Además: espejo NPN↔PNP (invertir todas las
fuentes y la polaridad invierte todas las tensiones), frontera exacta entre estados,
activa inversa (no modelada: debe fallar cerrado), tope de la enumeración, entradas
inválidas y rechazos de ``niveles_logicos``. Las pruebas contra soluciones oficiales están
en ``test_circuits_tramos_bjt_oficial.py``.

Ojo: ``parse_spice`` sigue el convenio SPICE de que la primera línea es el título; por eso
cada red empieza con ``* título``.
"""
from __future__ import annotations

from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, ModeloInconsistente
from academic_core.domain.circuits.circuits.tramos_bjt import (
    TOPE_COMBINACIONES, ModeloBJTTramos, caracteristica_bjt, niveles_logicos,
    solve_piecewise_bjt, tabla_verdad,
)


def red(texto: str):
    c, info = parse_spice("* prueba\n" + texto)
    assert not info.ignoradas, info.ignoradas   # una línea ilegible no se pierde en silencio
    return c


def q(ref="Q1", **k):
    k.setdefault("beta", 100)
    return ModeloBJTTramos(ref, **k)


def emisor_comun(vbb, vcc=10, rb="100k", rc="1k"):
    vbb = float(vbb) if isinstance(vbb, F) else vbb   # «1/2» no es SPICE
    return red(f"V1 a 0 {vbb}\nV2 cc 0 {vcc}\nR1 a b {rb}\nR2 cc c {rc}\nQ1 c b 0 QP\n")


# ------------------------------------------------------ oráculo a mano -------- #
def test_activa_contra_formula_cerrada():
    # I_B = (VBB − VBE,on)/RB = 1.3/100k; I_C = β·I_B; V_C = VCC − RC·I_C
    s = solve_piecewise_bjt(emisor_comun(2), {"Q1": q()})
    assert s.estados == {"Q1": "ACTIVA"}
    assert s.bjt["Q1"].ib == F(13, 1000000)
    assert s.bjt["Q1"].ic == 100 * F(13, 1000000)
    assert s.v("c") == 10 - 1000 * 100 * F(13, 1000000)
    # potencia del BJT: V_BE·I_B + V_CE·I_C
    assert s.potencia_absorbida("Q1") == F(7, 10) * F(13, 10**6) + F(87, 10) * F(13, 10**4)


def test_saturacion_contra_formula_cerrada():
    # I_B = 19.3/100k = 193 µA; I_C = (10 − 0.2)/1k = 9.8 mA < β·I_B = 19.3 mA
    s = solve_piecewise_bjt(emisor_comun(20), {"Q1": q()})
    assert s.estados == {"Q1": "SATURACION"}
    assert s.bjt["Q1"].ib == F(193, 10**6) and s.bjt["Q1"].ic == F(98, 10**4)
    assert s.v("c") == F(1, 5)


def test_corte_contra_formula_cerrada():
    s = solve_piecewise_bjt(emisor_comun(F("0.5")), {"Q1": q()})
    assert s.estados == {"Q1": "CORTE"}
    assert s.v("c") == 10 and s.bjt["Q1"].ic == 0


def test_vbe_sat_y_vce_sat_propios():
    s = solve_piecewise_bjt(emisor_comun(20), {"Q1": q(vbe_sat=F("0.8"), vce_sat=F("0.1"))})
    assert s.estados == {"Q1": "SATURACION"}
    assert s.v("b") == F("0.8") and s.v("c") == F("0.1")
    assert s.bjt["Q1"].ib == (20 - F("0.8")) / 100000


def test_beta_cambia_el_resultado():
    # mutación del dato: si β no se usara, I_C no cambiaría
    a = solve_piecewise_bjt(emisor_comun(2), {"Q1": q(beta=100)}).bjt["Q1"].ic
    b = solve_piecewise_bjt(emisor_comun(2), {"Q1": q(beta=50)}).bjt["Q1"].ic
    assert a == 2 * b


# ----------------------------------------------------------- espejo PNP -------- #
@pytest.mark.parametrize("vbb", [F("0.5"), F(2), F(20)])
def test_espejo_pnp(vbb):
    n = solve_piecewise_bjt(emisor_comun(vbb), {"Q1": q()})
    p = solve_piecewise_bjt(emisor_comun(-vbb, vcc=-10), {"Q1": q(polaridad="PNP")})
    assert n.estados == p.estados
    for nodo in ("a", "b", "c", "cc"):
        assert p.v(nodo) == -n.v(nodo)
    # la lectura del PNP va en su convenio (V_EB, V_EC, corrientes que salen)
    assert (p.bjt["Q1"].ib, p.bjt["Q1"].ic) == (n.bjt["Q1"].ib, n.bjt["Q1"].ic)


# ------------------------------------------------- frontera y fallo cerrado -------- #
def test_frontera_exacta_avisa_alternativa():
    # en VBB = VBE,on exacto valen CORTE y ACTIVA (con I_B = 0): se avisa
    s = solve_piecewise_bjt(emisor_comun(F("0.7")), {"Q1": q()})
    assert s.alternativas == 1
    assert s.v("c") == 10


def test_activa_inversa_no_modelada_falla_cerrado():
    c = red("V1 a 0 10\nV2 v 0 5\nR1 a b 100k\nR2 v e 1k\nQ1 0 b e QP\n")
    with pytest.raises(ModeloInconsistente):
        solve_piecewise_bjt(c, {"Q1": q()})


def test_diodo_en_serie_con_la_base():
    # V_B = VBB − Vγ − ... : I_B = (2 − 0.7 − 0.7)/100k
    c = red("V1 a 0 2\nV2 cc 0 10\nR1 a d 100k\nD1 d b DG\nR2 cc c 1k\nQ1 c b 0 QP\n")
    s = solve_piecewise_bjt(c, {"Q1": q(), "D1": ModeloDiodo("D1", kind="VGAMMA", vgamma=F("0.7"))})
    assert s.estados == {"D1": "ON", "Q1": "ACTIVA"}
    assert s.bjt["Q1"].ib == F(6, 10) / 100000 == s.corriente("D1")


# ------------------------------------------------------- entradas inválidas -------- #
@pytest.mark.parametrize("k", [dict(beta=0), dict(beta=-1), dict(polaridad="XYZ"),
                               dict(vbe_on=F(-1)), dict(vce_sat=F(-1)), dict(vbe_sat=F(-1))])
def test_modelo_invalido(k):
    with pytest.raises(EntradaInvalida):
        q(**k)


def test_ref_inexistente_y_tipo_equivocado():
    with pytest.raises(EntradaInvalida):
        solve_piecewise_bjt(emisor_comun(2), {"Q9": q("Q9")})
    with pytest.raises(EntradaInvalida):
        solve_piecewise_bjt(emisor_comun(2), {"Q1": ModeloDiodo("Q1", kind="VGAMMA")})


def test_no_lineal_sin_modelo_se_rechaza():
    c = red("V1 a 0 2\nV2 cc 0 10\nR1 a b 100k\nR2 cc c 1k\nQ1 c b 0 QP\nD1 c 0 DG\n")
    with pytest.raises(EntradaInvalida, match="sin modelo"):
        solve_piecewise_bjt(c, {"Q1": q()})


def test_tope_de_combinaciones():
    # 9 BJT = 3^9 = 19 683 > 6 561
    lineas = "".join(f"R{i} cc c{i} 1k\nQ{i} c{i} b 0 QP\n" for i in range(1, 10))
    c = red("V1 a 0 2\nV2 cc 0 10\nR0 a b 100k\n" + lineas)
    modelos = {f"Q{i}": q(f"Q{i}") for i in range(1, 10)}
    assert 3 ** 9 > TOPE_COMBINACIONES
    with pytest.raises(EntradaInvalida, match="tope"):
        solve_piecewise_bjt(c, modelos)


def test_caracteristica_intervalo_y_fuente():
    c = emisor_comun(0)
    with pytest.raises(EntradaInvalida):
        caracteristica_bjt(c, {"Q1": q()}, "V1", "c", 5, 0)
    with pytest.raises(EntradaInvalida):
        caracteristica_bjt(c, {"Q1": q()}, "V9", "c", 0, 5)


# ------------------------------------------------------- característica -------- #
def test_caracteristica_emisor_comun_contra_formula():
    car = caracteristica_bjt(emisor_comun(0), {"Q1": q()}, "V1", "c", 0, 20)
    assert [dict(t.estados)["Q1"] for t in car.tramos] == ["CORTE", "ACTIVA", "SATURACION"]
    # activa: vo = VCC − RC·β·(vi − 0.7)/RB = 10.7 − vi; satura cuando vo = 0.2 → vi = 10.5
    act = car.tramo_de({"Q1": "ACTIVA"})
    assert (act.pendiente, act.ordenada) == (-1, F("10.7"))
    assert car.rupturas == (F("0.7"), F("10.5"))
    n = niveles_logicos(car)
    assert (n.voh, n.vol, n.vil, n.vih) == (10, F("0.2"), F("0.7"), F("10.5"))
    assert n.valor_logico(0) == "0" and n.valor_logico(20) == "1" and n.valor_logico(5) is None


def test_niveles_rechaza_lo_que_no_es_inversor():
    # seguidor de emisor: la salida crece
    c = red("V1 cc 0 10\nV2 a 0 0\nR1 a b 1k\nR2 e 0 1k\nQ1 cc b e QP\n")
    car = caracteristica_bjt(c, {"Q1": q()}, "V2", "e", 0, 5)
    with pytest.raises(EntradaInvalida, match="crece"):
        niveles_logicos(car)


def test_niveles_rechaza_extremo_no_plano():
    # barrido que acaba en activa: el extremo derecho no es plano
    car = caracteristica_bjt(emisor_comun(0), {"Q1": q()}, "V1", "c", 0, 5)
    with pytest.raises(EntradaInvalida, match="planos"):
        niveles_logicos(car)


def test_niveles_rechaza_un_solo_tramo():
    car = caracteristica_bjt(emisor_comun(0), {"Q1": q()}, "V1", "c", 0, F("0.5"))
    with pytest.raises(EntradaInvalida, match="un solo tramo"):
        niveles_logicos(car)


def test_lecturas_de_elementos():
    s = solve_piecewise_bjt(emisor_comun(2), {"Q1": q()})
    assert s.tension_elemento("R2") == 1000 * s.corriente("R2")
    assert s.corriente("R2") == s.corriente("Q1.C")
    assert s.corriente("Q1.E") == s.corriente("Q1.B") + s.corriente("Q1.C")
    # V2 entrega VCC·I_C
    assert s.potencia_entregada("V2") == 10 * s.corriente("Q1.C")
    assert s.corriente_entregada("V2") == s.corriente("Q1.C")
    with pytest.raises(KeyError):
        s.potencia_entregada("R1")
    with pytest.raises(KeyError):
        s.corriente("Q1.X")


# ----------------------------------------------- tabla de verdad (2026-12-09) -- #
def _dg(ref):
    return ModeloDiodo(ref, kind="VGAMMA", vgamma=F("0.7"))


def test_tabla_verdad_inversor_rtl_es_not():
    # Vi = 0: Q en corte, VO = VCC = 5; Vi = 5: satura, VO = VCEsat = 0.2 (a mano)
    t = tabla_verdad(red("V1 vi 0 0\nV2 cc 0 5\nR1 vi b 10k\nR2 cc c 1k\nQ1 c b 0 QP\n"),
                     {"Q1": q()}, ["V1"], "c", 0, 5)
    assert [f[1] for f in t.filas] == [5, F(1, 5)]
    assert t.bits == (1, 0) and t.funcion == "NOT" and not t.motivo


def test_tabla_verdad_rtl_suma_en_base_es_nor():
    # NOR RTL de un transistor con dos R de base. Con una entrada a 5:
    # I_B = 4.3/10k − 0.7/10k = 0.36 mA, β·I_B = 36 mA > I_C = 4.8/1k: satura (VO = 0.2)
    c = red("V1 a 0 0\nV2 b 0 0\nV3 cc 0 5\nR1 a x 10k\nR2 b x 10k\nR3 cc o 1k\n"
            "Q1 o x 0 QP\n")
    t = tabla_verdad(c, {"Q1": q()}, ["V1", "V2"], "o", 0, 5)
    assert [f[1] for f in t.filas] == [5] + [F(1, 5)] * 3
    assert t.bits == (1, 0, 0, 0) and t.funcion == "NOR"


def test_dos_bjt_saturados_en_paralelo_no_se_resuelven():
    # límite conocido (2026-12-09): dos VCEsat en paralelo dejan el MNA singular y el estado
    # se descarta; falla cerrado en vez de dar un reparto inventado
    c = red("V1 a 0 5\nV2 b 0 5\nV3 cc 0 5\nR1 a x 10k\nR2 b y 10k\nR3 cc o 1k\n"
            "Q1 o x 0 QP\nQ2 o y 0 QP\n")
    with pytest.raises(ModeloInconsistente):
        solve_piecewise_bjt(c, {"Q1": q("Q1"), "Q2": q("Q2")})


def test_tabla_verdad_diodos_y_resistencia_es_and():
    # lógica de diodos: una entrada a 0 fija la salida en Vγ = 0.7; las dos a 5, salida 5
    c = red("V1 a 0 0\nV2 b 0 0\nV3 cc 0 5\nR1 cc o 10k\nD1 o a DG\nD2 o b DG\n")
    t = tabla_verdad(c, {"D1": _dg("D1"), "D2": _dg("D2")}, ["V1", "V2"], "o", 0, 5)
    assert [f[1] for f in t.filas] == [F(7, 10)] * 3 + [5]
    assert t.funcion == "AND"
    # con tres entradas, la misma estructura sigue siendo AND
    c3 = red("V1 a 0 0\nV2 b 0 0\nV4 d 0 0\nV3 cc 0 5\nR1 cc o 10k\n"
             "D1 o a DG\nD2 o b DG\nD3 o d DG\n")
    t3 = tabla_verdad(c3, {k: _dg(k) for k in ("D1", "D2", "D3")}, ["V1", "V2", "V4"], "o", 0, 5)
    assert t3.funcion == "AND" and t3.bits == (0,) * 7 + (1,)


def test_tabla_verdad_sin_dos_niveles_no_nombra():
    # salida que sigue a la entrada por un divisor: dos niveles (0 y 2.5) -> BUFFER
    div = "V1 a 0 0\nR1 a o 1k\nR2 o 0 1k\nV3 cc 0 5\nR3 cc m 1k\nD1 m 0 DG\n"
    assert tabla_verdad(red(div), {"D1": _dg("D1")}, ["V1"], "o", 0, 5).funcion == "BUFFER"
    # salida constante: un solo nivel, sin umbral no se lee
    t = tabla_verdad(red(div), {"D1": _dg("D1")}, ["V1"], "m", 0, 5)
    assert t.funcion is None and "1 nivel" in t.motivo and t.bits == (None, None)
    # tres niveles (suma de dos entradas por divisor): sin umbral, sin nombre
    suma = "V1 a 0 0\nV2 b 0 0\nR1 a o 1k\nR2 b o 1k\nV3 cc 0 5\nR3 cc m 1k\nD1 m 0 DG\n"
    t = tabla_verdad(red(suma), {"D1": _dg("D1")}, ["V1", "V2"], "o", 0, 5)
    assert t.funcion is None and "3 nivel" in t.motivo
    # con umbral dado por quien llama, sí: 2.5 ≥ 2 → OR; 2.5 < 3 → AND
    assert tabla_verdad(red(suma), {"D1": _dg("D1")}, ["V1", "V2"], "o", 0, 5,
                        umbral=2).funcion == "OR"
    assert tabla_verdad(red(suma), {"D1": _dg("D1")}, ["V1", "V2"], "o", 0, 5,
                        umbral=3).funcion == "AND"


def test_tabla_verdad_sin_nombre_y_rechazos():
    # la salida sigue a una sola entrada (B): la tabla (0, 1, 0, 1) no es ninguna de las
    # seis con nombre de dos entradas; se da la tabla y el motivo
    t = tabla_verdad(red("V1 a 0 0\nV2 b 0 0\nR1 a 0 1k\nR2 b o 1k\nR4 o 0 1k\nV3 cc 0 5\n"
                         "R3 cc m 1k\nD1 m 0 DG\n"), {"D1": _dg("D1")}, ["V1", "V2"], "o",
                     0, 5)
    assert t.bits == (0, 1, 0, 1) and t.funcion is None and "ninguna" in t.motivo
    c = red("V1 vi 0 0\nV2 cc 0 5\nR1 vi b 10k\nR2 cc c 1k\nQ1 c b 0 QP\n")
    with pytest.raises(EntradaInvalida):
        tabla_verdad(c, {"Q1": q()}, [], "c", 0, 5)
    with pytest.raises(EntradaInvalida):
        tabla_verdad(c, {"Q1": q()}, ["R1"], "c", 0, 5)
    with pytest.raises(EntradaInvalida):
        tabla_verdad(c, {"Q1": q()}, ["V1"], "c", 5, 0)
