# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04: entradas y salidas externas con restricción en la red leída del lienzo.

Oráculos:

- la misma red escrita en texto (``red_sta_de_texto``) da las mismas holguras (comprueba la
  lectura del esquema, no el análisis);
- **motor de eventos** (DL-5): una entrada de dato que cambia exactamente ``d`` después de
  cada subida del reloj (estímulo de patrón) atraviesa puertas con sus retardos hasta un
  biestable. Con ``A: CLK min=d max=d``, si el análisis da holguras estrictamente positivas,
  el biestable captura en el motor lo mismo que el modelo ideal en cada flanco; en una parte
  de los que no, el fallo se ve;
- caso a mano y errores.
"""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction as Fr

import pytest

from academic_core.application import digital_seq as Q
from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital.seq import sta as S
from academic_core.errors import ValidationError


def _hand():
    d = DigitalDesign()
    clk = d.add_input(0, 0)
    a = d.add_input(0, 40)
    g = d.add_gate("NOT", 40, 40)
    f = d.add_gate("DFF", 100, 0)
    y = d.add_output(160, 0)
    d.set_delay(g, 2)
    d.set_delay(f, 1)
    d.connect(a, g, 0)
    d.connect(g, f, 0)
    d.connect(clk, f, 1)
    d.connect(f, y, 0)
    o = d.plano().origen
    return d, {k: o.get(k, k) for k in (clk, a, g, f, y)}, (clk, a, g, f, y)


def test_caso_a_mano_y_como_texto():
    d, n, (clk, a, g, f, y) = _hand()
    ext = f"{n[a]}: {n[clk]} min=1 max=3; {n[y]}: {n[clk]} max=3 min=-1"
    red = Q.red_sta_de_esquema(d, "10", "1", "0", "", "1", ext)
    inf = S.analizar(red)
    su = {(p.origen, p.destino): p.holgura for p in inf.setup}
    ho = {(p.origen, p.destino): p.holgura for p in inf.hold}
    # A→F: 10 − 1 − (3 + 2) = 4; hold 1 + 2 − 0 = 3.  F→Y: 10 − 3 − 1 = 6; hold 1 − 1 = 0
    assert su == {(n[a], n[f]): 4, (n[f], n[y]): 6}
    assert ho == {(n[a], n[f]): 3, (n[f], n[y]): 0}
    texto = f"""reloj {n[clk]} periodo=10 subida=0 bajada=5
entrada {n[a]} reloj={n[clk]} min=1 max=3
comb {n[g]} tcd=2 tpd=2
ff {n[f]} tcd=1 tpd=1 ts=1 th=0 reloj={n[clk]}
salida {n[y]} reloj={n[clk]} max=3 min=-1
{n[a]} -> {n[g]}
{n[g]} -> {n[f]}
{n[f]} -> {n[y]}"""
    inf_t = S.analizar(Q.red_sta_de_texto(texto))
    assert sorted((p.origen, p.destino, p.holgura) for p in inf_t.setup) == \
        sorted((p.origen, p.destino, p.holgura) for p in inf.setup)
    assert sorted((p.origen, p.destino, p.holgura) for p in inf_t.hold) == \
        sorted((p.origen, p.destino, p.holgura) for p in inf.hold)
    out = Q.temporizacion_lienzo(d, "10", "1", "0", "", "1", ext)
    assert f"Entrada externa {n[a]}: cambia entre 1 y 3 tras la subida de {n[clk]}" in out
    assert f"{n[f]}→{n[y]}: holgura 0 ✔" in out
    # sin restricciones, como antes: la entrada no se comprueba y la salida no se analiza
    sin = S.analizar(Q.red_sta_de_esquema(d, "10", "1", "0"))
    assert [(p.origen, p.destino) for p in sin.setup] == []
    # en la bajada: A lanza en 5 y F captura en 10: 10 − 5 − 1 − 5 = −1
    red_b = Q.red_sta_de_esquema(d, "10", "1", "0", "", "1",
                                 f"{n[a]}: {n[clk]} min=1 max=3 bajada")
    assert {(p.origen, p.destino): p.holgura for p in S.analizar(red_b).setup} == {
        (n[a], n[f]): -1}


def test_errores():
    d, n, (clk, a, g, _f, y) = _hand()
    casos = [(f"{n[a]} {n[clk]} min=1 max=3", "NOMBRE: RELOJ"),
             (f"{n[a]}: XX min=1 max=3", "no es una entrada de reloj"),
             (f"{n[a]}: {n[clk]} min=1", "necesita min= y max="),
             (f"{n[y]}: {n[clk]} min=1", "necesita max="),
             (f"{n[g]}: {n[clk]} max=1", "no es una entrada de dato ni una salida"),
             (f"{n[clk]}: {n[clk]} min=0 max=1", "no es una entrada de dato"),
             (f"{n[a]}: {n[clk]} min=3 max=1", "mínimo mayor"),
             (f"{n[a]}: {n[clk]} min=1 max=3 raro", "clave=valor"),
             (f"{n[a]}: {n[clk]} min=1 max=3; {n[a]}: {n[clk]} min=1 max=3", "dos veces")]
    for ext, trozo in casos:
        with pytest.raises(ValidationError, match=trozo):
            Q.red_sta_de_esquema(d, "10", "1", "0", "", "1", ext)


def _cadena(rng, T_, ciclos, dd, bits):
    d = DigitalDesign()
    clk = d.add_input(0, 0)
    d.set_stimulus(clk, mode="toggle", first="HIGH", start=str(2 * T_), period=str(Fr(T_, 2)),
                   count=2 * ciclos)
    a = d.add_input(0, 40)
    d.set_stimulus(a, mode="pattern", states="".join("H" if b else "L" for b in bits),
                   start=str(2 * T_ + dd), step=str(T_))
    prev, n_not = a, 0
    for i in range(rng.randint(1, 4)):
        tipo = rng.choice(("NOT", "AND"))           # AND(x, x) = x: un buffer con retardo
        g = d.add_gate(tipo, 40 + 40 * i, 40)
        r = rng.randint(1, 4)
        d.set_delay(g, r, r + rng.randint(0, 2))
        for p in range(d.elements[g]["n"]):
            d.connect(prev, g, p)
        prev = g
        n_not += tipo == "NOT"
    f = d.add_gate("DFF", 300, 0)
    d.set_flipflop(f, flanco="asc", inicial=0)
    d.set_delay(f, rng.randint(1, 2))
    d.connect(prev, f, 0)
    d.connect(clk, f, 1)
    return d, clk, a, f, n_not % 2


def test_entrada_externa_contra_el_motor_de_eventos():
    from academic_core.domain.digital.digital2.motor import Simulador
    from academic_core.domain.digital.digital2.puente import desde_plano
    rng = random.Random(2412)
    seguros = fallos_visibles = 0
    for _ in range(150):
        T_ = rng.choice((8, 10, 12, 16))
        ciclos = 8
        dd = rng.randint(0, T_ - 1)
        bits = [rng.randint(0, 1) for _ in range(ciclos)]
        d, clk, a, f, inv = _cadena(rng, T_, ciclos, dd, bits)
        o = d.plano().origen
        ext = f"{o.get(a, a)}: {o.get(clk, clk)} min={dd} max={dd}"
        inf = S.analizar(Q.red_sta_de_esquema(d, str(T_), "0", "0", "", "1", ext))
        estricto = inf.cumple and all(p.holgura > 0 for p in inf.setup + inf.hold)
        els, wires = d.datos_planos()
        c, _ = desde_plano(els, wires)
        tr = Simulador(c).ejecutar(2 * T_ + (ciclos + 1) * T_)
        # flanco k (en 2T + kT) captura el valor que A tenía justo antes: el bit k − 1
        coincide = all(
            tr.valor_en(f, Decimal(2 * T_ + k * T_ + T_) - Decimal("0.01"))
            == str(bits[k - 1] ^ inv)
            for k in range(1, ciclos))
        if estricto:
            seguros += 1
            assert coincide, (T_, dd, [(p.origen, p.destino, p.holgura) for p in inf.setup])
        elif not coincide:
            fallos_visibles += 1
    assert seguros > 40 and fallos_visibles > 15
