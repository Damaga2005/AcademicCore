# SPDX-License-Identifier: MIT
"""Corrección paso a paso: estados, siguiente paso y pistas graduadas."""

from academic_core.domain.circuits.physics import correccion_guiada as G
from academic_core.domain.circuits.physics.muestras import MUESTRAS

OP = "ciclo_carnot"


def _guia(texto=""):
    return G.guiar(OP, MUESTRAS[OP], texto)


def test_sin_texto_todo_pendiente_y_el_siguiente_es_el_primero():
    g = _guia()
    assert g.pasos and all(p.estado == G.PENDIENTE for p in g.pasos)
    assert g.siguiente.numero == 1 and g.hechos == 0 and g.correccion is None


def test_las_pistas_se_dan_por_niveles():
    paso = next(p for p in _guia().pasos if p.formula)
    uno, dos, tres = paso.pista(1), paso.pista(2), paso.pista(3)
    assert "Usa" not in uno and "Usa" in dos and "Da " not in dos and "Da " in tres


def test_un_paso_bien_queda_marcado_y_se_avanza():
    primero = _guia().pasos[0]
    g = _guia(f"{primero.nombre} = {primero.valor}")
    assert g.pasos[0].estado == G.BIEN and g.pasos[0].linea == 1
    assert g.siguiente is None or g.siguiente.numero > 1


def test_un_paso_mal_es_lo_siguiente_que_hay_que_rehacer():
    ultimo = [p for p in _guia().pasos][-1]
    g = _guia(f"{ultimo.nombre} = {ultimo.valor * 3 + 1}")
    assert g.siguiente.estado == G.MAL and g.siguiente.nombre == ultimo.nombre


def test_funciona_en_todas_las_operaciones():
    for op, entrada in MUESTRAS.items():
        g = G.guiar(op, entrada)
        assert g.pasos, op
        assert g.siguiente is not None, op
