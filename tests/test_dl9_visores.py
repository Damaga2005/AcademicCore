# SPDX-License-Identifier: MIT
"""DL-9 (§9.5): visualizadores de salida (``visores``) y su uso en el editor.

Oráculos: la tabla hexadecimal del visor contra la tabla del decodificador de la
biblioteca (``msi.SEGMENTOS``, escrita aparte) y contra el circuito ``SEG7`` en modo hex
simulado puerta a puerta; la lectura con signo contra la conversión de Python; la matriz
contra su definición bit a bit. Todas las anchuras y vistas se recorren enteras (dominio
finito: 6 vistas × 32 anchuras).
"""

from __future__ import annotations

import itertools

import pytest

from academic_core.application.digital_design import VISORES, DigitalDesign
from academic_core.domain.digital import esquema as E
from academic_core.domain.digital import msi as M
from academic_core.domain.digital import visores as V
from academic_core.errors import ValidationError


def test_tabla_hex_contra_la_biblioteca_y_el_circuito():
    c = M.siete_segmentos("hex")
    for v in range(16):
        assert set(V.HEX[v]) == set(M.SEGMENTOS[v])
        o = M.evaluar(c, D=v)
        assert {s for s in "abcdefg" if o[s]} == set(V.HEX[v])
        assert V.mostrar({"vista": "hex", "width": 4}, v) == {
            "vista": "hex", "segmentos": frozenset(V.HEX[v]), "texto": f"{v:X}"}


def test_dominio_de_vistas_y_anchuras():
    for vista, w in itertools.product(V.VISTAS, range(34)):
        filas = 1 if vista == "matriz" else None
        ok = V.comprobar(vista, w, filas) is None
        esperado = 1 <= w <= 32 and {
            "sonda": True, "led": w == 1, "barra": True, "7seg": w in (7, 8), "hex": w == 4,
            "matriz": True}[vista]
        assert ok == esperado, (vista, w)
    for w, f in itertools.product(range(1, 33), range(34)):
        assert (V.comprobar("matriz", w, f) is None) == (f >= 1 and w % f == 0)
    for malo in (("rara", 4, None, None), ("led", 1, 2, None), ("hex", 4, None, "dec"),
                 ("sonda", 4, None, "oct"), ("sonda", True, None, None),
                 ("matriz", 4, True, None)):
        assert V.comprobar(*malo) is not None, malo


@pytest.mark.parametrize("w", range(1, 13))
def test_lecturas_bit_a_bit(w):
    for v in range(1 << w):
        assert V.mostrar({"vista": "barra", "width": w}, v)["luces"] == tuple(
            bool(v >> k & 1) for k in range(w))
        assert V.texto(v, w, "bin") == bin(v)[2:].zfill(w)
        assert V.texto(v, w, "dec") == str(v)
        assert int(V.texto(v, w, "sdec")) == (v - (1 << w) if v >= 1 << (w - 1) else v)
        assert int(V.texto(v, w, "hex")[:-1], 16) == v
        for f in (x for x in range(1, w + 1) if w % x == 0):
            m = V.mostrar({"vista": "matriz", "width": w, "filas": f}, v)["matriz"]
            c = w // f
            assert len(m) == f and all(len(r) == c for r in m)
            assert all(m[i][j] == bool(v >> (i * c + j) & 1) for i in range(f) for j in range(c))


def test_siete_segmentos_con_punto_y_desconocidos():
    for v in range(256):
        m = V.mostrar({"vista": "7seg", "width": 8}, v)["segmentos"]
        assert m == {s for k, s in enumerate("abcdefg") if v >> k & 1} | (
            {"dp"} if v >> 7 else set())
    for x in ("X", "Z", "U", None, -1, 16, True):
        m = V.mostrar({"vista": "hex", "width": 4}, x)
        assert m["desconocido"] and "segmentos" not in m          # no se inventa un 0
    with pytest.raises(ValidationError, match="INVALID_VISTA"):
        V.mostrar({"vista": "hex", "width": 5}, 0)


def test_la_vista_es_solo_dibujo():
    d = DigitalDesign("t")
    a = d.add_input(width=4)
    o = d.add_output(width=4)
    d.connect(a, o, 0)
    antes = d.datos_planos()
    d.set_vista(o, "matriz", 2)
    assert d.datos_planos() == antes
    assert E.usa_v2(d.elements, d.wires)
    d2 = DigitalDesign.from_json(d.to_json())
    assert d2.elements[o] == {**d.elements[o]} and d2.elements[o]["filas"] == 2
    # anchura que ya no cabe en la vista: vuelve a sonda
    d.set_width(o, 3)
    assert "vista" not in d.elements[o] and "filas" not in d.elements[o]
    with pytest.raises(ValidationError):
        d.set_vista(o, "hex")
    with pytest.raises(ValidationError):
        d.set_vista(a, "led")
    # al abrir, una vista no válida se rechaza
    malo = DigitalDesign.from_json(d2.to_json())
    malo.elements[o]["filas"] = 3
    with pytest.raises(ValidationError):
        DigitalDesign.from_json(malo.to_json())


def test_paleta_coloca_visores_validos():
    d = DigitalDesign("t")
    for kind, (vista, w, filas) in VISORES.items():
        e = d.elements[d.add(kind)]
        assert (V.vista_de(e), V.anchura(e), e.get("filas")) == (vista, w, filas)
        V.validar(e)


def test_lienzo_muestra_los_visores_en_vivo(qapp):
    from academic_core.ui import digital_geometria as G
    from academic_core.ui.digital_editor import ALIAS, DigitalEditorView
    assert {ALIAS[k] for k in ("led", "hex", "matriz", "7 segmentos", "barra")} == set(VISORES)
    c = DigitalEditorView()
    a = c.place("INPUT", 0, 0)
    c._do("w", c.design.set_width, a, 4)
    h = c.place("HEXD", 6, 0)
    c.wire(a, h, 0)
    assert G.tamano_local(c.design.elements[h]) == (4.0, 6.0)
    assert c.visor(h)["desconocido"]                       # fuera del modo en vivo
    c.set_live(True)
    for v in range(16):
        c.live_inputs[a] = v
        c._update_live()
        assert c.visor(h)["segmentos"] == frozenset(V.HEX[v])
        c.grab()
    assert c.set_vista(h, "sonda", None, "sdec")
    assert c._label(h, c.design.elements[h]).endswith("= -1")
    assert not c.set_vista(h, "led")
    assert c.undo() and "vista" in c.design.elements[h]
