# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04 (quinta tanda): **dónde** el análisis de tiempos no garantiza nada
(``sta.puntos_de_metaestabilidad``).

La metaestabilidad queda fuera del análisis por definición: si un dato cambia dentro de la
ventana de setup/hold, el modelo no dice qué captura el biestable. Lo que sí se puede decir
es en qué elementos puede pasar sin que el análisis lo vea: los que capturan una entrada
**sin restricción**. Oráculos:

- un recorrido hacia atrás por la red escrito aquí (DFS), en redes al azar;
- el **motor de eventos** (DL-5), que da X cuando el dato cambia en el instante del flanco
  (en un biestable de flanco, si el motor procesa antes el cambio del dato que el del reloj):
  una entrada asíncrona que cambia justo en el flanco da X en el elemento señalado; si la
  misma entrada no llega a ningún elemento secuencial, ningún elemento ve X aunque cambie en
  los flancos;
- casos a mano (sincronizador de dos etapas, lógica antes del primer biestable, latch).

No se estima aquí ninguna probabilidad: eso es el MTBF (``seq.metaestabilidad``).
"""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction as Fr

from test_dl8b_sta import _red_aleatoria

from academic_core.application import digital_seq as Q
from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital.seq import sta as S


def _dfs(red, j):
    """Entradas sin restricción que llegan a ``j`` (recorrido hacia atrás)."""
    vistas, pila, out = set(), list(red.preds[j]), set()
    while pila:
        n = pila.pop()
        if n in vistas:
            continue
        vistas.add(n)
        if n in red.entradas:
            out.add(n)
        elif red.elementos[n].tipo == "comb":
            pila += red.preds[n]
    return out


def test_contra_recorrido_hacia_atras():
    rng = random.Random(5101)
    con = sin = 0
    for _ in range(400):
        red = _red_aleatoria(rng)[0]
        pts = {p.elemento: p for p in S.puntos_de_metaestabilidad(red)}
        for j, e in red.elementos.items():
            if e.tipo not in ("ff", "latch"):
                continue
            esperado = _dfs(red, j)
            if esperado:
                con += 1
                assert set(pts[j].entradas) == esperado
                assert pts[j].directa == all(p in red.entradas for p in red.preds[j])
            else:
                sin += 1
                assert j not in pts
    assert con > 100 and sin > 100


def test_casos_a_mano():
    rel = [S.reloj("P", 10, 0, 5)]
    # sincronizador: A → F1 → F2 (mismo reloj y flanco, sin lógica)
    red = S.crear_red(rel, [S.ff("F1", 1, 1, 1, 0, "P"), S.ff("F2", 1, 1, 1, 0, "P")], ["A"],
                      [("A", "F1"), ("F1", "F2")])
    assert S.puntos_de_metaestabilidad(red) == [S.PuntoMetaestable("F1", ("A",), True, True)]
    # con lógica antes del primero, o segunda etapa de otro flanco: no es sincronizador
    red = S.crear_red(rel, [S.ff("F1", 1, 1, 1, 0, "P"), S.ff("F2", 1, 1, 1, 0, "P"),
                            S.comb("G", 1, 1)], ["A"],
                      [("A", "G"), ("G", "F1"), ("F1", "F2")])
    assert S.puntos_de_metaestabilidad(red) == [S.PuntoMetaestable("F1", ("A",), False, False)]
    red = S.crear_red(rel, [S.ff("F1", 1, 1, 1, 0, "P"), S.ff("F2", 1, 1, 1, 0, "P", "desc")],
                      ["A"], [("A", "F1"), ("F1", "F2")])
    assert not S.puntos_de_metaestabilidad(red)[0].sincronizador
    # un latch que la captura: punto, nunca sincronizador
    red = S.crear_red(rel, [S.latch("L", 1, 1, 1, 1, 0, 0, "P"), S.ff("F2", 1, 1, 1, 0, "P")],
                      ["A"], [("A", "L"), ("L", "F2")])
    assert S.puntos_de_metaestabilidad(red) == [S.PuntoMetaestable("L", ("A",), True, False)]
    # una entrada con restricción no es punto de metaestabilidad
    red = S.crear_red(rel, [S.entrada_ext("A", "P", 1, 2), S.ff("F1", 1, 1, 1, 0, "P")], [],
                      [("A", "F1")])
    assert S.puntos_de_metaestabilidad(red) == []


def test_aviso_en_el_informe():
    texto = """reloj P periodo=10 subida=0 bajada=5
entradas: A
ff F1 tcd=1 tpd=1 ts=1 th=0 reloj=P
ff F2 tcd=1 tpd=1 ts=1 th=0 reloj=P
A -> F1
F1 -> F2"""
    out = Q.temporizacion(texto)
    assert "⚠ Posible metaestabilidad en F1: captura A sin restricción" in out
    assert "primera etapa de un sincronizador de dos" in out
    out = Q.temporizacion(texto.replace("entradas: A\n", "").replace(
        "A -> F1", "A -> F1").replace("reloj P periodo=10 subida=0 bajada=5",
                                      "reloj P periodo=10 subida=0 bajada=5\n"
                                      "entrada A reloj=P min=1 max=2"))
    assert "metaestabilidad" not in out


def _lienzo(T_, ciclos, cambio, al_biestable):
    """CLK, una entrada A que cambia en cada periodo ``cambio`` después de la subida, y dos
    biestables en cadena. A va directa al primero o solo a una salida por una puerta."""
    d = DigitalDesign()
    # A antes que CLK: en un biestable de flanco el motor solo da X si, en el mismo instante,
    # el cambio del dato se procesa antes que el del reloj (orden de creación de los estímulos)
    a = d.add_input(0, 40)
    clk = d.add_input(0, 0)
    d.set_stimulus(clk, mode="toggle", first="HIGH", start=str(2 * T_), period=str(Fr(T_, 2)),
                   count=2 * ciclos)
    d.set_stimulus(a, mode="pattern", states="HL" * ciclos, start=str(2 * T_ + cambio),
                   step=str(T_))
    f1, f2 = d.add_gate("DFF", 100, 0), d.add_gate("DFF", 200, 0)
    for f in (f1, f2):
        d.set_flipflop(f, flanco="asc", inicial=0)
        d.set_delay(f, 1)
        d.connect(clk, f, 1)
    g = d.add_gate("NOT", 100, 80)
    d.set_delay(g, 1)
    d.connect(a, g, 0)
    y = d.add_output(200, 80)
    d.connect(g, y, 0)
    d.connect(a if al_biestable else f2, f1, 0)
    d.connect(f1, f2, 0)
    return d, f1, f2


def _hay_x(d, f, T_, ciclos):
    from academic_core.domain.digital.digital2.motor import Simulador
    from academic_core.domain.digital.digital2.puente import desde_plano
    els, wires = d.datos_planos()
    c, _ = desde_plano(els, wires)
    tr = Simulador(c).ejecutar(2 * T_ + (ciclos + 1) * T_)
    return any(tr.valor_en(f, Decimal(t) / 4) == "X"
               for t in range(8 * T_, 4 * (2 * T_ + (ciclos + 1) * T_)))


def test_contra_el_motor_de_eventos():
    for T_ in (8, 10, 16):
        ciclos = 4
        # A directa a F1 y cambiando justo en la subida: el motor da X en F1; el análisis
        # lo señala (y reconoce el sincronizador F1 → F2)
        d, f1, _f2 = _lienzo(T_, ciclos, 0, True)
        pts = S.puntos_de_metaestabilidad(Q.red_sta_de_esquema(d, str(T_), "0", "0"))
        o = d.plano().origen
        assert [(p.elemento, p.sincronizador) for p in pts] == [(o.get(f1, f1), True)]
        assert _hay_x(d, f1, T_, ciclos)
        # la misma entrada cambiando a mitad de periodo: sin X (el riesgo depende de cuándo
        # cambie, que el análisis no sabe: por eso avisa en vez de garantizar)
        d, f1, _f2 = _lienzo(T_, ciclos, Fr(T_, 2), True)
        assert not _hay_x(d, f1, T_, ciclos)
        # A solo llega a una salida: ningún punto, y ningún biestable ve X aunque A cambie en
        # el flanco
        d, f1, f2 = _lienzo(T_, ciclos, 0, False)
        assert S.puntos_de_metaestabilidad(Q.red_sta_de_esquema(d, str(T_), "0", "0")) == []
        assert not _hay_x(d, f1, T_, ciclos) and not _hay_x(d, f2, T_, ciclos)


def test_entrada_directa_y_por_logica_a_la_vez():
    rel = [S.reloj("P", 10, 0, 5)]
    red = S.crear_red(rel, [S.ff("F1", 1, 1, 1, 0, "P", ), S.comb("G", 1, 1),
                            S.ff("F2", 1, 1, 1, 0, "P")], ["A", "B"],
                      [("A", "F1"), ("B", "G"), ("G", "F1"), ("F1", "F2")])
    assert S.puntos_de_metaestabilidad(red) == [
        S.PuntoMetaestable("F1", ("A", "B"), False, False)]
