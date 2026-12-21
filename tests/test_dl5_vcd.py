# SPDX-License-Identifier: MIT
"""DL-5: exportar la traza a VCD (``digital2/vcd.py``).

Oráculo: un lector escrito aquí a partir de la gramática del VCD de IEEE 1364 §18.2
(declaraciones ``$...$end``, ``#tiempo``, cambios escalares ``<valor><código>``), separado del
escritor. Comprueba que el fichero es bien formado y que, leído, da en **cada** instante el
mismo valor que la traza (con X y U → x). No es un visor de terceros (no hay ninguno
instalado): es una evidencia más débil que abrirlo en GTKWave."""

from __future__ import annotations

import itertools
import random
import re
from decimal import Decimal

import pytest

from academic_core.domain.digital.digital2.motor import (
    Circuito,
    Estimulo,
    Puerta,
    Simulador,
)
from academic_core.domain.digital.digital2.vcd import a_vcd
from academic_core.errors import ValidationError

_ESCALAS = {"s": 0, "ms": -3, "us": -6, "ns": -9, "ps": -12, "fs": -15}


def leer_vcd(texto: str):
    """→ (paso en segundos como Decimal, {nombre: [(tiempo_s, valor)]}). Falla si no es VCD."""
    tokens = texto.split()
    i, codigos, cambios, t, paso = 0, {}, {}, None, None
    en_defs = True
    while i < len(tokens):
        tok = tokens[i]
        if tok.startswith("$") and tok not in ("$end", "$dumpvars", "$dumpall", "$dumpon",
                                                "$dumpoff"):
            j = tokens.index("$end", i)
            cuerpo = tokens[i + 1:j]
            if tok == "$timescale":
                m = re.fullmatch(r"(1|10|100)\s*(s|ms|us|ns|ps|fs)", "".join(cuerpo))
                assert m, cuerpo
                paso = Decimal(m.group(1)) * Decimal(10) ** _ESCALAS[m.group(2)]
            elif tok == "$var":
                tipo, ancho, cod, nombre = cuerpo[:4]
                assert tipo == "wire" and ancho == "1" and re.fullmatch(r"[!-~]+", cod)
                assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nombre)
                codigos.setdefault(cod, []).append(nombre)
                cambios[nombre] = []
            elif tok == "$enddefinitions":
                en_defs = False
            i = j + 1
            continue
        assert not en_defs, tok
        if tok in ("$dumpvars", "$end", "$dumpall", "$dumpon", "$dumpoff"):
            i += 1
            continue
        if tok.startswith("#"):
            nt = int(tok[1:])
            assert t is None or nt > t, "los tiempos tienen que crecer"
            t = nt
        else:
            assert t is not None and tok[0] in "01xzXZ", tok
            for n in codigos[tok[1:]]:
                cambios[n].append((t * paso, tok[0].lower()))
        i += 1
    assert paso is not None
    return paso, cambios


def _valor_en(cambios, t):
    v = None
    for tc, x in cambios:
        if tc <= t:
            v = x
    return v


def _comparar(traza, redes, texto):
    paso, cambios = leer_vcd(texto)
    unidad = Decimal("1e-9")
    instantes = sorted({Decimal(0), traza.fin} | {t for _, r in redes for t, _ in traza.cambios[r]})
    medios = [(a + b) / 2 for a, b in itertools.pairwise(instantes)]
    for nombre, red in redes:
        for t in instantes + medios:
            esperado = {"0": "0", "1": "1", "Z": "z", "X": "x", "U": "x"}[traza.valor_en(red, t)]
            nv = re.sub(r"[^A-Za-z0-9_]", "_", nombre)
            assert _valor_en(cambios[nv], t * unidad) == esperado, (nombre, t)
    return paso


def _bus():
    c = Circuito()
    for r, v in (("d0", "1"), ("d1", "0"), ("e0", "0"), ("e1", "0")):
        c.red(r, v)
    c.red("bus", "U")
    c.estimulo(Estimulo("s0", "e0", ((0, "1"), (10, "0"), (30, "1"))))
    c.estimulo(Estimulo("s1", "e1", ((0, "0"), (20, "1"))))
    c.estimulo(Estimulo("sd0", "d0", ((0, "1"),)))
    c.estimulo(Estimulo("sd1", "d1", ((0, "0"),)))
    c.puerta(Puerta("b0", "BUFIF1", ("d0", "e0"), "bus", 1, 1))
    c.puerta(Puerta("b1", "BUFIF1", ("d1", "e1"), "bus", Decimal("1.5"), Decimal("1.5")))
    return Simulador(c).ejecutar()


def test_bus_con_u_x_z_y_tiempos_fraccionarios():
    tr = _bus()
    redes = [("e0", "e0"), ("e1", "e1"), ("bus salida", "bus")]
    texto = a_vcd(tr, redes)
    paso = _comparar(tr, redes, texto)
    assert paso == Decimal("1e-10") and "$timescale 100 ps $end" in texto   # 21.5 ns → 100 ps
    assert "bus_salida" in texto and "$date" not in texto
    assert a_vcd(tr, redes) == texto                                          # determinista
    assert "$date" in a_vcd(tr, redes, fecha="2026-11-29")


@pytest.mark.parametrize("semilla", range(4))
def test_circuitos_aleatorios_leidos_dan_la_traza(semilla):
    rng = random.Random(semilla)
    tipos = ("AND", "OR", "XOR", "NAND", "NOR", "NOT")
    for _ in range(15):
        c = Circuito()
        redes = [c.red(f"i{k}", "0") for k in range(3)]
        for k in range(3):
            ts = sorted(rng.sample(range(1, 60), 4))
            vs = [rng.choice("01") for _ in ts]
            c.estimulo(Estimulo(f"s{k}", f"i{k}", tuple(zip(ts, vs))))
        for g in range(rng.randint(2, 6)):
            t = rng.choice(tipos)
            ins = (rng.choice(redes),) if t == "NOT" else tuple(rng.sample(redes, 2))
            out = c.red(f"n{g}", "U")
            d = Decimal(rng.randint(0, 30)) / rng.choice((1, 2, 4, 10))
            c.puerta(Puerta(f"g{g}", t, ins, out, d, d, rng.choice(("inercial", "transporte"))))
            redes.append(out)
        tr = Simulador(c).ejecutar()
        pares = [(r, r) for r in redes]
        _comparar(tr, pares, a_vcd(tr, pares))


def test_nombres_unidades_y_errores():
    tr = _bus()
    t = a_vcd(tr, [("a b", "e0"), ("a_b", "e1"), ("a b", "bus")])
    assert {"a_b", "a_b_2", "a_b_3"} <= set(re.findall(r"\$var wire 1 \S+ (\S+) \$end", t))
    assert "$timescale 1 ps $end" in a_vcd(tr, [("e0", "e0")], "ps")      # 0, 10, 30, 31
    assert "$timescale 100 fs $end" in a_vcd(tr, [("bus", "bus")], "ps")   # 1.5 y 21.5
    with pytest.raises(ValidationError):
        a_vcd(tr, [])
    with pytest.raises(ValidationError):
        a_vcd(tr, [("x", "nada")])
    with pytest.raises(ValidationError):
        a_vcd(tr, [("e0", "e0")], "min")
    c = Circuito()
    c.red("a", "0")
    c.estimulo(Estimulo("s", "a", ((Decimal("1e-20"), "1"),)))
    with pytest.raises(ValidationError):
        a_vcd(Simulador(c).ejecutar(), [("a", "a")])


def test_el_lector_de_la_prueba_rechaza_vcd_mal_formado():
    tr = _bus()
    bueno = a_vcd(tr, [("e0", "e0")])
    for malo in (re.sub(r"\$timescale [^$]*\$end", "$timescale 3 ps $end", bueno),
                 bueno.replace("#10", "#5", 1).replace("#5", "#100", 1) + "#1\n1!\n",
                 bueno.replace("$enddefinitions $end", "")):
        with pytest.raises((AssertionError, ValueError, KeyError)):
            leer_vcd(malo)


def test_fachada_y_vista_exportan(qtbot):
    from academic_core.application import digital_lab
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.ui.digital_check_view import DigitalCheckView
    d = DigitalDesign()
    a = d.add_input()
    d.set_stimulus(a, mode="pattern", start="0", step="10", states="LHL")
    n = d.add_gate("NOT")
    d.connect(a, n, 0)
    o = d.add_output()
    d.connect(n, o, 0)
    r = digital_lab.simular_con_retardos(d, "1", "transporte")
    texto = digital_lab.exportar_vcd(r)
    _, cambios = leer_vcd(texto)
    assert set(cambios) == {a, o} and cambios[o][-1][1] == "1"
    v = DigitalCheckView(diseno=lambda: d)
    qtbot.addWidget(v)
    assert v.vcd_texto() is None                       # sin simular todavía
    v.modelo.setCurrentIndex(v.modelo.findData("transporte"))
    v.btn_sim.click()
    assert v.vcd_texto().startswith("$version") and v.btn_vcd.isEnabled()
