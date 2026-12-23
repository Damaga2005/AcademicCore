# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04: periodo **exacto** del análisis con fases (``sta.periodo_exacto``).

Sustituye la bisección con el supuesto «la viabilidad es monótona en T», que es **falso** en
general: con una salida externa de máximo negativo hay redes que cumplen en [13,75; 40] y en
ningún otro periodo (caso a mano), y la bisección respondía «no hay periodo».

Lo que se demuestra (comentario de la sección en ``seq/sta.py``): fijado el orden de las
fases, cada holgura es mínimo de rectas en la escala s y la convergencia de los latches es un
conjunto de desigualdades lineales, así que el conjunto viable es un intervalo; los extremos se
hallan por Newton sobre una función cóncava a trozos, en aritmética racional.

Oráculos de estas pruebas:

- ``sta.analizar`` (el análisis numérico de siempre) en una rejilla de periodos: cumple si y
  solo si el periodo está en [mínimo, máximo]; y en los extremos exactos y justo fuera;
- la evaluación por rectas (``_evaluar``) contra ``analizar`` en escalas al azar: mismo
  veredicto y la recta activa vale la peor holgura (el código comparte con ``analizar`` qué
  ventana captura cada dato, que es la definición del modelo, no el cálculo);
- ``seq.temporizacion`` (un reloj): el mínimo exacto es su periodo mínimo (en
  ``test_dl8b_sta.py``);
- casos a mano (intervalo acotado, mínimo 0, vacío).
"""

from __future__ import annotations

import random
from fractions import Fraction as Fr

from test_dl8b_sta import _red_aleatoria
from test_dl8b_sta_externas import _red_periodos_io
from test_dl8b_sta_periodos import _red

from academic_core.domain.digital.seq import sta as S


def _acotada(rng):
    """Latch transparente que recibe un dato lanzado durante su transparencia y lo entrega a
    una salida externa que cierra entre la apertura del latch y ese lanzamiento: con un
    máximo de salida negativo, a partir de cierto periodo el dato llega tarde."""
    T_ = 20
    oL = rng.randint(0, 4)
    cO = oL + rng.randint(1, 4)
    oF = cO + rng.randint(1, 4)
    cL = oF + rng.randint(1, 5)
    rel = [S.reloj("P", T_, oL, cL), S.reloj("Q", T_, oF, (oF + 10) % T_),
           S.reloj("R", T_, cO, (cO + 10) % T_)]
    tcd = rng.randint(0, 2)
    mx = -rng.randint(5, 30)
    els = [S.latch("L", tcd, tcd + rng.randint(0, 2), tcd, tcd + rng.randint(0, 2),
                   rng.randint(0, 2), rng.randint(0, 2), "P"),
           S.ff("F", tcd, tcd + rng.randint(0, 3), rng.randint(0, 2), rng.randint(0, 2), "Q"),
           S.comb("C", 0, rng.randint(0, 3)),
           S.salida_ext("O", "R", mx, mx - rng.randint(0, 20))]
    return S.crear_red(rel, els, ["E"], [("E", "F"), ("F", "C"), ("C", "L"), ("L", "O")])


def _comprobar_intervalo(red, p):
    T0 = red.periodo
    if p.vacio:
        assert not any(S.analizar(red, Fr(t, 8)).cumple for t in range(1, 400, 3))
        return
    lo, hi = p.minimo / T0, (None if p.maximo is None else p.maximo / T0)
    if lo > 0:
        assert S.analizar(red, lo).cumple
        assert not S.analizar(red, lo * Fr(999, 1000)).cumple
    if hi is not None:
        assert S.analizar(red, hi).cumple
        assert not S.analizar(red, hi * Fr(1001, 1000)).cumple
    for t in range(1, 400, 3):
        s = Fr(t, 8)
        dentro = s >= lo and (hi is None or s <= hi)
        assert S.analizar(red, s).cumple == dentro, (s, lo, hi)


def test_intervalo_contra_rejilla_de_analizar():
    rng = random.Random(77)
    cuenta = {"vacio": 0, "acotado": 0, "abierto": 0}
    gens = (lambda: _red_aleatoria(rng)[0], lambda: _red(rng), lambda: _red_periodos_io(rng),
            lambda: _acotada(rng))
    for k in range(400):
        red = gens[k % 4]()
        p = S.periodo_exacto(red)
        _comprobar_intervalo(red, p)
        cuenta["vacio" if p.vacio else "acotado" if p.maximo is not None else "abierto"] += 1
        if all((e.ts or 0) >= 0 for e in red.elementos.values()):
            assert p.maximo is None          # corolario: con todo ts ≥ 0, monótona
    assert cuenta["vacio"] > 50 and cuenta["abierto"] > 100 and cuenta["acotado"] > 30


def test_evaluacion_por_rectas_contra_analizar():
    rng = random.Random(78)
    comparadas = 0
    for k in range(300):
        red = (_red_aleatoria(rng)[0], _red(rng), _red_periodos_io(rng), _acotada(rng))[k % 4]
        est = S._estructura(red)
        for _ in range(4):
            s = Fr(rng.randint(1, 200), rng.randint(1, 20))
            ok, linea = S._evaluar(red, est, s)
            inf = S.analizar(red, s)
            assert ok == inf.cumple
            if linea is None:                 # nada que comprobar
                assert inf.converge and not inf.setup_ventanas + inf.hold_ventanas
                continue
            a, b = linea
            if inf.converge:
                comparadas += 1
                peor = min(p.holgura for p in inf.setup_ventanas + inf.hold_ventanas)
                assert a * s + b == peor
            else:
                assert a * s + b < 0          # la recta de un ciclo de peso positivo
    assert comparadas > 500


def test_caso_acotado_a_mano():
    """P (periodo 10) abre el latch L en 0 y lo cierra en 6; F captura en la subida de Q (4)
    y L lo deja pasar; la salida O captura en la subida de R (2) y exige el dato 10 *después*
    del flanco (máximo −10) y estable hasta 12 después (mínimo −12). Con todos los retardos
    a 1 y escala s:

    - setup L→O por el camino de F: 2s + 10 − (4s + 1 + 1) ≥ 0 → s ≤ 4 (T ≤ 40);
    - hold L→O: 0 + 1 − (2s − 10s + 12) ≥ 0 → s ≥ 11/8 (T ≥ 13,75).
    """
    rel = [S.reloj("P", 10, 0, 6), S.reloj("Q", 10, 4, 8), S.reloj("R", 10, 2, 7)]
    els = [S.latch("L", 1, 1, 1, 1, 0, 0, "P", "alto"), S.ff("F", 1, 1, 0, 0, "Q"),
           S.salida_ext("O", "R", -10, -12)]
    red = S.crear_red(rel, els, ["E"], [("E", "F"), ("F", "L"), ("L", "O")])
    p = S.periodo_exacto(red)
    assert (p.vacio, p.minimo, p.maximo) == (False, Fr(55, 4), 40)
    assert S.periodo_minimo(red, "1/4") == (Fr(55, 4) - Fr(1, 4), Fr(55, 4))
    _comprobar_intervalo(red, p)


def test_minimo_cero_y_vacio():
    # un latch alimentado solo por una entrada sin restricción: nada que comprobar
    red = S.crear_red([S.reloj("P", 10, 0, 5)], [S.latch("L", 1, 2, 1, 2, 1, 1, "P")], ["E"],
                      [("E", "L")])
    p = S.periodo_exacto(red)
    assert (p.vacio, p.minimo, p.maximo) == (False, 0, None)
    assert S.periodo_minimo(red, "1/8") == (0, Fr(1, 8))
    # retardos nulos entre dos biestables del mismo flanco: cualquier periodo vale
    red = S.crear_red([S.reloj("P", 10, 0, 5)],
                      [S.ff("A", 0, 0, 0, 0, "P"), S.ff("B", 0, 0, 0, 0, "P")], [],
                      [("B", "A"), ("A", "B")])
    assert S.periodo_exacto(red).minimo == 0
    # hold imposible: vacío
    red = S.crear_red([S.reloj("P", 10, 0, 5)],
                      [S.ff("A", 0, 1, 1, 5, "P"), S.ff("B", 0, 1, 1, 5, "P")], ["E"],
                      [("E", "A"), ("A", "B")])
    assert S.periodo_exacto(red).vacio and S.periodo_minimo(red) is None


def test_dos_fases_minimo_exacto_es_el_lazo():
    """Dos latches con fases que no se solapan y préstamo: con el lazo dominante, el periodo
    mínimo exacto es 2·tpdq + tpd1 + tpd2 (Harris & Harris, §3.5)."""
    from test_dl8b_sta import _dos_fases
    for tpd1, tpd2 in ((14, 2), (6, 6), (3, 9)):
        red = _dos_fases(20, 0, tpd1, tpd2, 0, 0, (0, 1, 0, 1, 0, 0))
        p = S.periodo_exacto(red)
        assert p.minimo == 2 * 1 + tpd1 + tpd2 and p.maximo is None


def test_servicio_informa_del_maximo():
    from academic_core.application import digital_seq as SV
    texto = """reloj P periodo=10 subida=0 bajada=6
reloj Q periodo=10 subida=4 bajada=8
reloj R periodo=10 subida=2 bajada=7
entradas: E
latch L tcd=1 tpd=1 tcdq=1 tpdq=1 ts=0 th=0 reloj=P nivel=alto
ff F tcd=1 tpd=1 ts=0 th=0 reloj=Q
salida O reloj=R max=-10 min=-12
E -> F
F -> L
L -> O"""
    out = SV.temporizacion(texto)
    assert "Periodo mínimo (fases como fracciones del periodo, exacto): 13.75" in out
    assert "Periodo máximo: 40 (por encima falla" in out
    assert "Periodo máximo" not in SV.temporizacion(texto.replace("max=-10 min=-12", "max=1"))


def test_solo_setup_contra_rejilla_de_analizar():
    """``periodo_exacto(..., solo_setup=True)``: cumple el setup (``cumple_setup``) si y solo
    si el periodo está en el intervalo; contiene al intervalo completo (quita restricciones)."""
    rng = random.Random(79)
    sin_hold = 0
    gens = (lambda: _red_aleatoria(rng)[0], lambda: _red(rng), lambda: _red_periodos_io(rng),
            lambda: _acotada(rng))
    for k in range(300):
        red = gens[k % 4]()
        ps = S.periodo_exacto(red, solo_setup=True)
        p = S.periodo_exacto(red)
        T0 = red.periodo
        if ps.vacio:
            assert p.vacio
            assert not any(S.analizar(red, Fr(t, 8)).cumple_setup for t in range(1, 400, 3))
            continue
        lo, hi = ps.minimo / T0, (None if ps.maximo is None else ps.maximo / T0)
        for t in range(1, 400, 3):
            s = Fr(t, 8)
            assert S.analizar(red, s).cumple_setup == (s >= lo and (hi is None or s <= hi))
        if not p.vacio:
            assert ps.minimo <= p.minimo
            assert ps.maximo is None or (p.maximo is not None and p.maximo <= ps.maximo)
        else:
            sin_hold += 1        # solo el hold lo impedía
    assert sin_hold > 20


def test_servicio_da_el_periodo_solo_por_el_setup_si_difiere():
    from academic_core.application import digital_seq as SV
    texto = """reloj P periodo=10 subida=0 bajada=5
entradas: E
ff A tcd=0 tpd=2 ts=1 th=0 reloj=P
ff B tcd=0 tpd=2 ts=1 th=0 reloj=P
E -> A
A -> B
incertidumbre 1"""
    out = SV.temporizacion(texto)
    # hold A → B: 0 − 0 − 1 < 0, ningún periodo; por el setup, 2 + 1 + 1 = 4
    assert "Periodo mínimo: no hay" in out
    assert "Solo por el setup (sin mirar el hold): periodo mínimo 4" in out
    assert "Solo por el setup" not in SV.temporizacion(texto.replace("incertidumbre 1", ""))
