# SPDX-License-Identifier: MIT
"""CI-14: pruebas añadidas tras la ronda de mutaciones (cada una mata un mutante superviviente)."""

from __future__ import annotations

import dataclasses
from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits.contrato import DIFIERE, FUERA_DE_RANGO, Sello
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.application.circuits_tutor_e0 import desde_e0
from academic_core.domain.circuits.tutor import explicable as X
from academic_core.domain.circuits.tutor import faq as FQ
from academic_core.domain.circuits.tutor import honestidad as HO
from academic_core.domain.circuits.tutor import niveles as NV
from academic_core.domain.execution import EventKind, TraceRecorder, TraceValue

PUENTE = "br\nV1 A 0 12\nR1 A B 1k\nR2 B 0 2k\nR3 B C 3k\nR4 C 0 1k\nR5 A C 4k\n.end\n"


@pytest.fixture(scope="module")
def inf():
    return resolver_dc(parse_spice(PUENTE)[0])


@pytest.fixture(scope="module")
def ex(inf):
    return X.desde_informe_dc(inf)


def test_la_frase_trae_como_mucho_tres_resultados_y_el_resumen_la_validez(ex):
    frase = NV.explica(ex, "frase").texto.split("\n")[0]
    assert frase.count(" = ") == NV.MAX_RESULTADOS_FRASE == 3 and len(ex.resultados) > 3
    assert "Válido si: red lineal resistiva en continua." in NV.explica(ex, "resumen").texto


def test_limite_de_modelo_distingue_supuesta_y_refutada(ex):
    sup = X.Explicable(**{**ex.__dict__, "hipotesis": (("se desprecia r_o", "SUPUESTA"),)})
    lm = HO.limite_de_modelo(sup)
    assert lm.depende_de_modelo and lm.motivos == ("supuesta y no comprobada: se desprecia r_o",)
    ref = X.Explicable(**{**ex.__dict__, "hipotesis": (("diodo ideal", "REFUTADA"),)})
    assert HO.limite_de_modelo(ref).motivos == ("refutada: diodo ideal",)
    conf = X.Explicable(**{**ex.__dict__, "hipotesis": (("diodo ideal", "CONFIRMADA"),)})
    assert not HO.limite_de_modelo(conf).depende_de_modelo


def test_discrepancia_por_redondeo_en_los_dos_modos():
    # 2.5 a 1 cifra: a la par (HALF_EVEN) da 2, hacia arriba (HALF_UP) da 3; el oficial pudo usar cualquiera
    assert HO.discrepancia(Decimal(2), Decimal("2.5"), 1)["causa"] == "redondeo"
    assert HO.discrepancia(Decimal(3), Decimal("2.5"), 1)["causa"] == "redondeo"
    assert HO.discrepancia(Decimal(4), Decimal("2.5"), 1)["causa"] != "redondeo"


def test_una_pregunta_larga_no_se_clasifica_aunque_encajaria_sin_el_limite():
    assert FQ.clasifica("¿por qué usas nodos?")[0] == "por_que_metodo"
    assert FQ.clasifica("¿por qué usas nodos?" + " " * 600) is None
    assert FQ.clasifica("¿por qué usas nodos?" + "?" * 481) is None


def test_si_el_alumno_cita_el_metodo_que_se_uso_no_se_le_dice_que_no_se_uso(ex):
    assert ex.metodo == "NODAL"
    r = FQ.responde(ex, "¿por qué usas nodos?")
    assert "no se usó" not in r.texto and r.texto.startswith("Se usa NODAL porque")
    assert FQ.responde(ex, "¿por qué usas mallas?").texto.startswith("En esta resolución no se usó MALLAS, sino NODAL")


def test_despreciar_sin_decir_que_no_se_contesta_con_la_primera_hipotesis(ex):
    e2 = X.Explicable(**{**ex.__dict__, "hipotesis": (("se desprecia r_o", "CONFIRMADA"),)})
    r = FQ.responde(e2, "¿se puede despreciar?")
    assert FQ.SIN_RESPUESTA in r.texto and r.hipotesis is None


# -- sellos desde cada origen ------------------------------------------------------------------

def test_informe_sin_sello_es_ninguno_y_con_sello_no_verificado_si_no_lo_es(inf):
    sin = X.desde_informe_dc(dataclasses.replace(inf, sello=None))
    assert sin.sello.veredicto == X.NINGUNO and not sin.verificada
    assert "⚠ no verificado" in NV.explica(sin, "frase").texto
    assert X.desde_informe_dc(inf).sello.veredicto == X.VERIFICADO


@pytest.mark.parametrize("veredicto,esperado", [("verificado", X.VERIFICADO), (DIFIERE, X.NO_VERIFICADO),
                                                  (FUERA_DE_RANGO, X.NO_VERIFICADO)])
def test_resultado_de_calculadora_mapea_su_sello(veredicto, esperado):
    from academic_core.domain.circuits.circuits.calc_dispositivos import calc_bjt_ps
    r = calc_bjt_ps("1 mA")
    r2 = dataclasses.replace(r, sello=Sello(veredicto, "otro camino", "detalle"), digest="")
    e = X.desde_resultado(r2)
    assert e.sello.veredicto == esperado
    if esperado == X.NO_VERIFICADO:
        assert veredicto in e.sello.detalle and not e.verificada


def test_traza_e0_simbolica_es_verificada_numerica_es_numerica_y_fallida_no_verificada():
    from academic_core.domain.execution import analog, engineering_deep
    sim = desde_e0(analog.explain_linear_dc("* d\nV1 in 0 12V\nR1 in out 1kohm\nR2 out 0 2kohm\n.end\n"))
    assert sim.sello.veredicto == X.VERIFICADO
    num = desde_e0(engineering_deep.explain_routh("1", "1, 2, 3, 4, 5"))
    assert num.sello.veredicto == X.NUMERICO
    rec = TraceRecorder("engineering.prueba")
    i = rec.input("x", TraceValue.of_number(1))
    rec.event(EventKind.STEP, "calcular", refs=(i,), why="porque sí")
    rec.check("x = 2", TraceValue.of_number(1), TraceValue.of_number(2), False, refs=(i,))
    rec.event(EventKind.RESULT, "resultado", result=TraceValue.of_number(1))
    malo = desde_e0(rec.finish())
    assert malo.sello.veredicto == X.NO_VERIFICADO and "fallaron" in malo.sello.detalle
    sin = TraceRecorder("engineering.prueba")
    j = sin.input("x", TraceValue.of_number(1))
    sin.event(EventKind.STEP, "calcular", refs=(j,))
    sin.event(EventKind.RESULT, "resultado", result=TraceValue.of_number(1))
    assert desde_e0(sin.finish()).sello.veredicto == X.NINGUNO


def test_elementos_citados_distingue_r1_de_r10_y_no_repite_nudos_como_componentes():
    p = X.PasoE(1, "SOLVE", "m", "paso R10", "", "V(OUT) = 5 V en R10", "", "")
    assert X.elementos_citados(p, ["R1", "R10"], ["OUT", "IN"]) == (("R10",), ("OUT",))
    # un nombre que es a la vez componente y nudo se cuenta como componente
    assert X.elementos_citados(p, ["OUT"], ["OUT"]) == (("OUT",), ())
    p2 = X.PasoE(1, "SOLVE", "m", "nudo IN", "", "", "", "")
    assert X.elementos_citados(p2, ["R1"], ["IN", "OUT"]) == ((), ("IN",))
    assert X.elementos_citados(p2, [], []) == ((), ())


# -- modos: matar los supervivientes de la ronda de mutaciones ------------------------------------

from academic_core.domain.circuits.tutor import modos as MO  # noqa: E402
from academic_core.domain.circuits.tutor import cuaderno as CU  # noqa: E402


def test_un_valor_en_radianes_no_se_explica_con_un_error_de_dc(ex):
    """``fase-radianes`` (×π/180) es del catálogo de fase, no de continua: no debe salir en DC."""
    p = next(p for p in MO.preguntas_de(ex, 12) if p.id == "num:V(B)")
    import math
    ev = MO.evalua(p, f"{float(p.correcta) * math.pi / 180:.8f} V")
    assert not ev.ok and ev.error_tipico is None


def test_hipotesis_refutada_genera_pregunta_con_respuesta_no(ex):
    e2 = X.Explicable(**{**ex.__dict__, "hipotesis": (("diodo ideal", "REFUTADA"), ("lineal", "CONFIRMADA"),
                                                      ("algo", "SUPUESTA"))})
    hs = [p for p in MO.preguntas_de(e2, 12) if p.id.startswith("hip")]
    assert [(p.enunciado.split("«")[1].rstrip("»?"), p.correcta) for p in hs] == [("diodo ideal", "no"), ("lineal", "sí")]


def test_metodos_validos_excluye_el_que_da_otra_solucion(monkeypatch):
    circ = parse_spice(PUENTE)[0]
    from academic_core.domain.circuits.circuits import solver
    real = solver.resolver_dc

    def roto(circuito, objetivo="DC_OP", puerto=None, metodo=None):
        i = real(circuito, objetivo, puerto, metodo)
        if metodo == "MALLAS":
            t = dict(i.solucion.tensiones)
            t["B"] += 1
            i = dataclasses.replace(i, solucion=dataclasses.replace(i.solucion, tensiones=t))
        return i
    monkeypatch.setattr(solver, "resolver_dc", roto)
    a = MO.SesionAsistida(circ, real(circ))
    assert a.metodos_validos() == ("NODAL", "MNA")
    assert not a.elige_metodo("MALLAS").ok


def test_propaga_contra_la_formula_cerrada_y_lo_que_no_cambia_no_se_lista():
    circ = parse_spice(PUENTE)[0]
    p = MO.propaga(circ, {"R2": "4k"})
    nombres = [c[0] for c in p.cambios]
    assert "V(A)" not in nombres and "V(B)" in nombres and "I(V1)" in nombres      # V(A) = 12 V no cambia
    d = parse_spice("d\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\n.end\n")[0]
    q = MO.propaga(d, {"R2": "4 kohm"})
    ref = {r.nombre: r for r in q.explicable.resultados}
    assert abs(Decimal(ref["V(OUT)"].valor) - Decimal(10) * 4 / 5) < Decimal("1e-20")
    assert dict((n, y) for n, _x, y in q.cambios)["V(OUT)"] == "8 V" and "R2 = 4 kohm" in q.texto
    m = MO.propaga(d, {"R1": "2k", "R2": "2k"})
    assert dict((n, y) for n, _x, y in m.cambios)["V(OUT)"] == "5 V"
    assert MO.propaga(d, {"R2": "2 kohm"}).cambios == () and "ningún resultado cambia" in MO.propaga(d, {"R2": "2k"}).texto


@pytest.mark.parametrize("cambios,fragmento", [
    ({}, "al menos un cambio"), (None, "al menos un cambio"), ({"R9": "1k"}, "no existe"),
    ({"R2": "2200 V"}, "dimensión"), ({"R2": "-3 kohm"}, "positivo"), ({"R2": "0"}, "positivo"), ({"R2": "x"}, "R2"),
])
def test_propaga_rehusa_lo_invalido(cambios, fragmento):
    d = parse_spice("d\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\n.end\n")[0]
    with pytest.raises(MO.ModoInvalido, match=fragmento):
        MO.propaga(d, cambios)


def test_propaga_tambien_cambia_una_fuente():
    d = parse_spice("d\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\n.end\n")[0]
    q = MO.propaga(d, {"V1": "5"})
    assert dict((n, y) for n, _x, y in q.cambios)["V(OUT)"] == "3.333 V"        # 5·2/3


def test_que_pasaria_si_con_valor_cero_dice_que_debe_ser_positivo():
    d = parse_spice("d\nV1 IN 0 10\nR1 IN OUT 1k\nR2 OUT 0 2k\n.end\n")[0]
    with pytest.raises(MO.ModoInvalido, match="positivo"):
        MO.que_pasaria_si(d, "R2", valor="0")


def test_el_desafio_depende_de_la_traza_ademas_de_la_semilla(ex):
    otro = X.desde_informe_dc(resolver_dc(parse_spice(PUENTE.replace("R2 B 0 2k", "R2 B 0 2200"))[0]))
    assert otro.digest != ex.digest and len(otro.resultados) == len(ex.resultados)
    difieren = [s for s in range(40) if (MO.desafio_error(ex, s).indice, MO.desafio_error(ex, s).error_id)
                != (MO.desafio_error(otro, s).indice, MO.desafio_error(otro, s).error_id)]
    assert len(difieren) >= 5


# -- cuaderno ------------------------------------------------------------------------------------

def test_cuaderno_convenciones_del_usuario_prevalecen_sobre_las_del_motor(ex):
    e2 = X.Explicable(**{**ex.__dict__, "convenciones": (("amplitud", "pico"), ("fasor", "e^{-jωt}"))})
    c = CU.crea(e2, convenciones=(("amplitud", "eficaz"),))
    d = {k: (v, g) for k, v, g in c.convenciones}
    assert d["amplitud"] == ("eficaz", True) and d["fasor"] == ("e^{-jωt}", True)
    assert d["temperatura"][1] is False and len(c.convenciones) == 7


def test_cuaderno_lleva_hipotesis_y_tabla_de_resultados(ex):
    md = CU.exporta(CU.crea(ex, nivel="frase"), "md")
    assert "## Hipótesis" in md and "red lineal: sin estados que suponer [CONFIRMADA]" in md
    assert "## Resultados" in md and "| V(B) | 7.164 V |" in md
