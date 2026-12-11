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


def test_dos_bjt_saturados_en_paralelo_reparto_por_intervalo():
    # dos VCE,sat en paralelo: V(o) = 0.2 queda fijada, I_C1 + I_C2 = (5 − 0.2)/1k = 4.8 mA,
    # I_B = (5 − 0.7)/10k = 0.43 mA cada uno y β·I_B = 43 mA no limita: cada I_C ∈ [0, 4.8 mA]
    c = red("V1 a 0 5\nV2 b 0 5\nV3 cc 0 5\nR1 a x 10k\nR2 b y 10k\nR3 cc o 1k\n"
            "Q1 o x 0 QP\nQ2 o y 0 QP\n")
    s = solve_piecewise_bjt(c, {"Q1": q("Q1"), "Q2": q("Q2")})
    assert s.estados == {"Q1": "SATURACION", "Q2": "SATURACION"} and s.alternativas == 0
    assert s.v("o") == F(1, 5) and s.corriente("V3") == -F(48, 10**4)
    assert s.corriente("Q1.B") == s.corriente("Q2.B") == F(43, 10**5)
    assert s.reparto_indeterminado == {"Q1.C": (0, F(48, 10**4)), "Q2.C": (0, F(48, 10**4))}
    # el reparto no se inventa: pedir la corriente (o la potencia) de colector falla
    for pedido in ("Q1.C", "Q2.E"):
        with pytest.raises(ModeloInconsistente, match="no está determinada"):
            s.corriente(pedido)
    with pytest.raises(ModeloInconsistente):
        s.potencia_absorbida("Q1")


def _reparto_de(s, estado):
    """El reparto indeterminado del estado consistente ``estado`` (el primero u otro)."""
    for e, r in [(s.estados, s.reparto_indeterminado), *zip(s.otros_estados, s.otros_repartos)]:
        if e == estado:
            return r
    raise AssertionError(f"{estado} no es consistente")


def test_bjt_saturados_en_paralelo_con_beta_que_limita():
    # β = 6: β·I_B = 2.58 mA por transistor e I_C1 + I_C2 = 4.8 mA: ambos saturados con
    # I_C ∈ [4.8 − 2.58, 2.58] = [2.22, 2.58] mA; los extremos (uno en activa justo en
    # V_CE = V_CE,sat, frontera) también son consistentes y se cuentan como alternativas
    c = ("V1 a 0 5\nV2 b 0 5\nV3 cc 0 5\nR1 a x 10k\nR2 b y 10k\nR3 cc o 1k\n"
         "Q1 o x 0 QP\nQ2 o y 0 QP\n")
    s6 = solve_piecewise_bjt(red(c), {"Q1": q("Q1", beta=6), "Q2": q("Q2", beta=6)})
    todos = [s6.estados, *s6.otros_estados]
    assert sorted(tuple(sorted(e.values())) for e in todos) == [
        ("ACTIVA", "SATURACION"), ("ACTIVA", "SATURACION"), ("SATURACION", "SATURACION")]
    assert s6.alternativas == 2 and s6.v("o") == F(1, 5)
    assert all(t["o"] == F(1, 5) for t in s6.otras_tensiones)
    sat = _reparto_de(s6, {"Q1": "SATURACION", "Q2": "SATURACION"})
    assert sat == {"Q1.C": (F(222, 10**5), F(258, 10**5)), "Q2.C": (F(222, 10**5), F(258, 10**5))}
    assert _reparto_de(s6, {"Q1": "ACTIVA", "Q2": "SATURACION"}) == {}
    # con β = 5 (2.15 mA cada uno) 4.8 mA no caben: ambos en activa, V(o) = 5 − 1k·4.3 mA
    s5 = solve_piecewise_bjt(red(c), {"Q1": q("Q1", beta=5), "Q2": q("Q2", beta=5)})
    assert s5.estados == {"Q1": "ACTIVA", "Q2": "ACTIVA"} and not s5.reparto_indeterminado
    assert s5.v("o") == F(7, 10) and s5.alternativas == 0
    assert any("ningún reparto" in m for _, m in s5.refutados)


def test_lazo_de_fuentes_contradictorio_se_refuta():
    # V_CE,sat distintos (0.2 y 0.3) en paralelo: KVL imposible; ambos saturados se refuta
    c = red("V1 a 0 5\nV2 b 0 5\nV3 cc 0 5\nR1 a x 10k\nR2 b y 10k\nR3 cc o 1k\n"
            "Q1 o x 0 QP\nQ2 o y 0 QP\n")
    with pytest.raises(ModeloInconsistente) as e:
        solve_piecewise_bjt(c, {"Q1": q("Q1"), "Q2": q("Q2", vce_sat=F(3, 10))})
    assert any("KVL contradictoria" in m for _, m in e.value.refutados)


def test_diodos_iguales_en_paralelo_reparto_por_intervalo():
    # dos diodos 0.7 en paralelo desde 5 V por 1k: V(o) = 0.7 y 4.3 mA en total. Uno ON y el
    # otro OFF (justo en V = Vγ, frontera) son los extremos del reparto; ambos ON, el interior
    c = red("V1 a 0 5\nR1 a o 1k\nD1 o 0 DG\nD2 o 0 DG\n")
    s = solve_piecewise_bjt(c, {"D1": _dg("D1"), "D2": _dg("D2")})
    todos = [s.estados, *s.otros_estados]
    assert sorted(tuple(sorted(e.items())) for e in todos) == [
        (("D1", "OFF"), ("D2", "ON")), (("D1", "ON"), ("D2", "OFF")), (("D1", "ON"), ("D2", "ON"))]
    assert s.v("o") == F(7, 10) and all(t["o"] == F(7, 10) for t in s.otras_tensiones)
    assert s.estados == {"D1": "OFF", "D2": "ON"} and s.corriente("D2") == F(43, 10**4)
    assert _reparto_de(s, {"D1": "ON", "D2": "ON"}) == {"D1": (0, F(43, 10**4)),
                                                         "D2": (0, F(43, 10**4))}


def test_diodo_en_paralelo_con_fuente_de_igual_valor():
    # D1 (0.7) en paralelo con V2 = 0.7: con D1 ON su corriente es libre en [0, ∞) y la de
    # V2 (+→− por dentro) la complementa, sin cota inferior; D1 OFF (frontera) es el extremo 0
    c = red("V1 a 0 5\nR1 a o 1k\nV2 o 0 0.7\nD1 o 0 DG\n")
    s = solve_piecewise_bjt(c, {"D1": _dg("D1")})
    assert s.v("o") == F(7, 10)
    assert s.estados == {"D1": "OFF"} and s.otros_estados == ({"D1": "ON"},)
    assert s.corriente("V2") == F(43, 10**4)
    assert s.otros_repartos == ({"D1": (0, None), "V2": (None, F(43, 10**4))},)


def test_tres_diodos_en_paralelo_dos_lazos_por_eliminacion():
    # tres diodos iguales: con los tres ON hay dos lazos (dos corrientes libres); los 7
    # estados con algún ON son consistentes (los que tienen OFF, en la frontera V = Vγ) y en
    # el de los tres ON cada corriente va de 0 a la total, (5 − 0.7)/1k = 4.3 mA
    c = red("V1 a 0 5\nR1 a o 1k\nD1 o 0 DG\nD2 o 0 DG\nD3 o 0 DG\n")
    s = solve_piecewise_bjt(c, {k: _dg(k) for k in ("D1", "D2", "D3")})
    assert s.v("o") == F(7, 10) and s.sin_resolver == ()
    on = lambda e: sum(v == "ON" for v in e.values())
    assert sorted(on(e) for e in [s.estados, *s.otros_estados]) == [1, 1, 1, 2, 2, 2, 3]
    total = F(43, 10**4)
    assert _reparto_de(s, {"D1": "ON", "D2": "ON", "D3": "ON"}) == {
        k: (0, total) for k in ("D1", "D2", "D3")}


@pytest.mark.parametrize("beta, esperado", [
    # N = 3 BJT saturados en paralelo, I_B = 0.43 mA cada uno, I_C total = 4.8 mA:
    # I_C de cada uno ∈ [máx(0, 4.8 − 2·β·0.43), mín(β·0.43, 4.8)] mA (fórmula cerrada)
    (100, (0, F(48, 10**4))),
    (5, (F(48, 10**4) - 2 * 5 * F(43, 10**5), 5 * F(43, 10**5))),
    (4, (F(48, 10**4) - 2 * 4 * F(43, 10**5), 4 * F(43, 10**5))),
])
def test_tres_bjt_saturados_en_paralelo_formula_cerrada(beta, esperado):
    c = red("V1 a 0 5\nV3 cc 0 5\nR3 cc o 1k\n"
            "R1 a x 10k\nR2 a y 10k\nR4 a z 10k\nQ1 o x 0 QP\nQ2 o y 0 QP\nQ3 o z 0 QP\n")
    s = solve_piecewise_bjt(c, {k: q(k, beta=beta) for k in ("Q1", "Q2", "Q3")})
    sat = {k: "SATURACION" for k in ("Q1", "Q2", "Q3")}
    assert _reparto_de(s, sat) == {f"{k}.C": esperado for k in ("Q1", "Q2", "Q3")}
    assert s.v("o") == F(1, 5)


def test_tres_bjt_en_paralelo_con_beta_que_no_llega():
    # β = 3: 3·β·I_B = 3.87 mA < 4.8 mA, no caben saturados; todos en activa
    c = red("V1 a 0 5\nV3 cc 0 5\nR3 cc o 1k\n"
            "R1 a x 10k\nR2 a y 10k\nR4 a z 10k\nQ1 o x 0 QP\nQ2 o y 0 QP\nQ3 o z 0 QP\n")
    s = solve_piecewise_bjt(c, {k: q(k, beta=3) for k in ("Q1", "Q2", "Q3")})
    assert s.estados == {k: "ACTIVA" for k in ("Q1", "Q2", "Q3")} and s.alternativas == 0
    assert s.v("o") == 5 - 1000 * 3 * 3 * F(43, 10**5)


def test_mas_lazos_que_el_tope_quedan_sin_resolver():
    # seis diodos iguales: con los seis ON hay cinco lazos > TOPE_LAZOS = 4 → sin resolver
    refs = [f"D{k}" for k in range(1, 7)]
    c = red("V1 a 0 5\nR1 a o 1k\n" + "".join(f"{r} o 0 DG\n" for r in refs))
    s = solve_piecewise_bjt(c, {r: _dg(r) for r in refs})
    assert [sum(v == "ON" for v in e.values()) for e, _ in s.sin_resolver] == [6]
    assert "tope" in s.sin_resolver[0][1]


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


def test_fourier_motzkin_frente_a_linprog():
    # oráculo independiente: programación lineal en coma flotante (HiGHS de scipy) sobre
    # poliedros aleatorios acotados de 2 y 3 variables; tolerancia 1e-7 (la de HiGHS)
    import random
    linprog = pytest.importorskip("scipy.optimize").linprog
    from academic_core.domain.circuits.circuits.tramos_bjt import _factible, _fm_rango
    rnd = random.Random(20261210)
    comparados = 0
    for _ in range(150):
        n = rnd.choice((2, 3))
        xs = [f"x{j}" for j in range(n)]
        desig = []
        for x in xs:                                           # caja −5 ≤ x ≤ 5
            desig += [({x: F(1)}, F(5)), ({x: F(-1)}, F(5))]
        for _ in range(rnd.randint(1, 5)):
            co = {x: F(rnd.randint(-4, 4)) for x in xs}
            desig.append(({x: a for x, a in co.items() if a}, F(rnd.randint(-6, 6))))
        obj = {x: F(rnd.randint(-3, 3)) for x in xs}
        obj = {x: a for x, a in obj.items() if a} or {xs[0]: F(1)}
        A = [[-float(co.get(x, 0)) for x in xs] for co, _ in desig]   # −coef·x ≤ c
        b = [float(c) for _, c in desig]
        c_vec = [float(obj.get(x, 0)) for x in xs]
        mn = linprog(c_vec, A_ub=A, b_ub=b, bounds=[(None, None)] * n, method="highs")
        assert _factible(desig, xs) == (mn.status == 0), desig
        if mn.status != 0:
            continue
        mx = linprog([-v for v in c_vec], A_ub=A, b_ub=b, bounds=[(None, None)] * n,
                     method="highs")
        lo, hi = _fm_rango(desig, xs, (F(0), obj))
        assert float(lo) == pytest.approx(mn.fun, abs=1e-7)
        assert float(hi) == pytest.approx(-mx.fun, abs=1e-7)
        comparados += 1
    assert comparados >= 50          # que no pase por no comparar nada


# --------------------------------------------------------------------------- #
# Activa inversa (beta_r): valores deducidos a mano
# --------------------------------------------------------------------------- #

INVERSA = "V1 bs 0 5\nRB bs b 100k\nV2 ee 0 10\nRE ee e 1k\nQ1 0 b e QP\n"


def test_activa_inversa_npn_a_mano():
    # colector a masa, base por 100k desde 5 V, emisor por 1k a 10 V: la unión de colector
    # conduce (V_BC = V_BC,on = 0.7 − 0.2 = 0.5), I_B = (5 − 0.5)/100k = 45 µA,
    # I_E = −β_R·I_B = −90 µA (entra), V(e) = 10 − 1k·90 µA = 9.91, I_C = −3·45 µA
    s = solve_piecewise_bjt(red(INVERSA), {"Q1": q("Q1", beta_r=2)})
    assert s.estados == {"Q1": "INVERSA"} and s.alternativas == 0
    assert s.v("b") == F(1, 2) and s.v("e") == F(991, 100)
    lec = s.bjt["Q1"]
    assert (lec.ib, lec.ic, lec.vbe, lec.vce) == (F(45, 10**6), -F(135, 10**6),
                                                 F(1, 2) - F(991, 100), -F(991, 100))
    assert s.corriente("Q1.E") == -F(90, 10**6)
    # sin β_R no se modela: falla cerrado
    with pytest.raises(ModeloInconsistente):
        solve_piecewise_bjt(red(INVERSA), {"Q1": q("Q1")})


def test_activa_inversa_pnp_espejo():
    # el mismo circuito con todas las tensiones cambiadas de signo y un PNP: las lecturas
    # (V_EB, V_EC y corrientes que salen) son las mismas
    c = red("V1 bs 0 -5\nRB bs b 100k\nV2 ee 0 -10\nRE ee e 1k\nQ1 0 b e QPN\n")
    s = solve_piecewise_bjt(c, {"Q1": q("Q1", beta_r=2, polaridad="PNP")})
    assert s.estados == {"Q1": "INVERSA"}
    assert s.v("b") == -F(1, 2) and s.v("e") == -F(991, 100)
    assert (s.bjt["Q1"].ib, s.bjt["Q1"].ic) == (F(45, 10**6), -F(135, 10**6))


def test_con_beta_r_las_regiones_encajan_sin_huecos():
    # barrido de V2 de −10 a 10 V en pasos de 0.25: siempre hay un estado y solo uno (la
    # saturación inversa I_C ≥ −(β_R + 1)·I_B cubre el paso entre saturación e inversa)
    for k in range(-40, 41):
        c = red(INVERSA.replace("V2 ee 0 10", f"V2 ee 0 {k / 4}"))
        s = solve_piecewise_bjt(c, {"Q1": q("Q1", beta_r=2)})
        assert s.alternativas == 0, (k, s.estados, s.otros_estados)


def test_caracteristica_con_activa_inversa_rupturas_a_mano():
    # V(e) frente a V2: ACTIVA, SATURACION e INVERSA. Rupturas: saturación-inversa cuando
    # V_BE llega a 0.7 con V(e) = −0.2, V2 = −0.2 + 1k·90 µA = −0.11; activa-saturación
    # cuando I_C = β·I_B = 4.5 mA, I_E = 4.545 mA, V2 = −0.2 − 4.545 = −4.745
    car = caracteristica_bjt(red(INVERSA), {"Q1": q("Q1", beta_r=2)}, "V2", "e", -10, 10)
    assert [t.estados for t in car.tramos] == [
        (("Q1", "ACTIVA"),), (("Q1", "SATURACION"),), (("Q1", "INVERSA"),)]
    assert [t.hasta for t in car.tramos[:2]] == [-F(4745, 1000), -F(11, 100)]
    assert car.tramos[1].pendiente == 0 and car.tramos[2].pendiente == 1


def test_beta_r_no_positiva_se_rechaza():
    with pytest.raises(EntradaInvalida):
        q("Q1", beta_r=0)
