# SPDX-License-Identifier: MIT
"""CI-4 §7.9 (salidas): BOM, netlist con jerarquía e informe de práctica.

Tres vistas de texto del mismo `Circuit`: la lista de materiales agrupada, el
netlist de arriba con un `.subckt` por hoja alcanzable y el informe de práctica
como `Document` de `documents/` (Markdown, HTML o LaTeX). Todo es dominio puro:
nada de UI ni de persistencia.
"""

from __future__ import annotations

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component, BLOCK
from academic_core.domain.engineering.circuits.bloques import SubSheet
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.salidas import (
    BomRow, bom, bom_csv, informe_practica, netlist_jerarquico, render_informe,
)
from academic_core.domain.engineering.units import parse_quantity as q


def comp(ref, tipo, valor, pines, md=None, params=None):
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     params or {}, md or {})


def divisor():
    """V1 → R1 → OUT → R2 → 0."""
    c = Circuit("divisor")
    c.add(comp("V1", "V", "5 V", {"+": "IN", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "IN", "2": "OUT"}))
    c.add(comp("R2", "R", "2 kohm", {"1": "OUT", "2": "0"}))
    return c


# ---------------------------------------------------------------------------
# Lista de materiales (BOM)
# ---------------------------------------------------------------------------
def test_bom_agrupa_por_tipo_valor_y_unidad():
    c = Circuit("par")
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "b", "2": "c"}))
    c.add(comp("R3", "R", "2 kohm", {"1": "c", "2": "0"}))
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}))
    filas = bom(c)
    assert [f.as_row() for f in filas] == [
        ("R", "1", "kΩ", 2, "R1, R2"),
        ("R", "2", "kΩ", 1, "R3"),
        ("V", "5", "V", 1, "V1"),
    ]
    assert isinstance(filas[0], BomRow) and filas[0].cantidad == 2


def test_bom_sin_aplanar_lista_el_bloque_como_x_con_su_hoja():
    """Un bloque no lleva valor: la BOM lo lista como `X` con el nombre de la hoja."""
    c = divisor()
    c.add(comp("X1", BLOCK, "", {"p": "OUT", "q": "0"},
               params={"sheet": "etapa", "pins": [["p", "l"], ["q", "r"]]}))
    as_drawn = {r.tipo for r in bom(c)}
    assert "X" in as_drawn


def test_bom_aplanada_muestra_las_piezas_de_dentro():
    hoja_c = Circuit("etapa")
    hoja_c.add(comp("R9", "R", "10 kohm", {"1": "p", "2": "q"}))
    hoja = SubSheet("etapa", (("p", "l"), ("q", "r")), hoja_c)
    c = Circuit("arriba")
    c.add(comp("X1", BLOCK, "", {"p": "p", "q": "q"},
               params={"sheet": "etapa", "pins": [["p", "l"], ["q", "r"]]}))
    arriba = {r.tipo for r in bom(c, {"etapa": hoja})}
    plano = {r.as_row() for r in bom(c, {"etapa": hoja}, aplanar_jerarquia=True)}
    assert arriba == {"X"}
    assert ("R", "10", "kΩ", 1, "R1") in plano


def test_bom_aplanar_sin_biblioteca_denuncia():
    c = Circuit("arriba")
    c.add(comp("X1", BLOCK, "", {"p": "p"},
               params={"sheet": "etapa", "pins": [["p", "l"]]}))
    with pytest.raises(EntradaInvalida):
        bom(c, None, aplanar_jerarquia=True)


def test_bom_csv_cabecera_y_escapes():
    c = Circuit("x")
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    texto = bom_csv(bom(c))
    lineas = texto.splitlines()
    assert lineas[0] == "Tipo,Valor,Unidad,Cantidad,Referencias"
    assert lineas[1] == "R,1,kΩ,1,R1"
    assert texto.endswith("\n")
    # un campo con coma se entrecomilla
    filas = [BomRow("X", "hoja, rara", "", ("X1",))]
    assert bom_csv(filas).splitlines()[1] == 'X,"hoja, rara",,1,X1'


# ---------------------------------------------------------------------------
# Netlist con jerarquía
# ---------------------------------------------------------------------------
def test_netlist_jerarquico_lleva_la_hoja_y_cierra_con_end():
    hoja_c = Circuit("etapa")
    hoja_c.add(comp("R9", "R", "10 kohm", {"1": "p", "2": "q"}))
    hoja = SubSheet("etapa", (("p", "l"), ("q", "r")), hoja_c)
    c = Circuit("arriba")
    c.add(comp("X1", BLOCK, "", {"p": "p", "q": "q"},
               params={"sheet": "etapa", "pins": [["p", "l"], ["q", "r"]]}))
    texto = netlist_jerarquico(c, {"etapa": hoja})
    assert "X1 p=p q=q etapa" in texto
    assert ".subckt etapa p q" in texto and ".ends etapa" in texto
    assert texto.rstrip().endswith(".end")
    assert [ln for ln in texto.splitlines() if ln.strip() == ".end"] == [".end"]  # solo el cierre


def test_netlist_jerarquico_baja_hasta_las_hojas_de_las_hojas():
    circ_b = Circuit("b")
    circ_b.add(comp("R1", "R", "1 kohm", {"1": "p", "2": "q"}))
    hoja_b = SubSheet("b", (("p", "l"), ("q", "r")), circ_b)
    circ_a = Circuit("a")
    circ_a.add(comp("X2", BLOCK, "", {"p": "p", "q": "q"},
                    params={"sheet": "b", "pins": [["p", "l"], ["q", "r"]]}))
    hoja_a = SubSheet("a", (("m", "l"), ("n", "r")), circ_a)
    top = Circuit("top")
    top.add(comp("X1", BLOCK, "", {"m": "m", "n": "n"},
                 params={"sheet": "a", "pins": [["m", "l"], ["n", "r"]]}))
    texto = netlist_jerarquico(top, {"a": hoja_a, "b": hoja_b})
    assert ".subckt a m n" in texto and ".subckt b p q" in texto


def test_netlist_jerarquico_hoja_desconocida_denuncia():
    c = Circuit("arriba")
    c.add(comp("X1", BLOCK, "", {"p": "p"},
               params={"sheet": "fantasma", "pins": [["p", "l"]]}))
    with pytest.raises(EntradaInvalida):
        netlist_jerarquico(c, {})


# ---------------------------------------------------------------------------
# Informe de práctica
# ---------------------------------------------------------------------------
def test_informe_markdown_lleva_enunciado_componentes_netlist_y_tablas():
    doc = informe_practica(divisor(), {}, titulo="Práctica 1",
                           enunciado="Mide OUT.", hipotesis="R1 y R2 en serie.",
                           resultados=[("Vout", "1.67 V")],
                           medidas=[("Vout", "1.667 V", "1.667 V", "1.65 V")])
    md = render_informe(doc, "md")
    for esperado in ("# Práctica 1", "## Enunciado", "Mide OUT.", "## Componentes",
                     "| Tipo | Valor |", "## Netlist", "R1 IN OUT 1kohm",
                     "## Hipótesis", "## Resultados", "| Vout | 1.67 V |",
                     "## Comparación teoría–simulación–medida", "1.65 V"):
        assert esperado in md, esperado


def test_informe_omite_las_secciones_sin_datos():
    doc = informe_practica(divisor(), {})
    md = render_informe(doc, "md")
    assert "## Hipótesis" not in md and "## Resultados" not in md
    assert "## Enunciado" in md and "## Componentes" in md


def test_informe_recoge_las_notas_del_circuito():
    c = divisor()
    c.notes = "Medido con el polígono del banco 3."
    assert "banco 3" in render_informe(informe_practica(c, {}), "md")


def test_render_informe_html_y_latex_salen_completos():
    doc = informe_practica(divisor(), {}, enunciado="x")
    html = render_informe(doc, "html")
    assert html.startswith("<!DOCTYPE html>") and "</html>" in html
    assert "<title>divisor</title>" in html
    tex = render_informe(doc, "latex")
    assert tex.startswith("% !TEX program") and "\\documentclass" in tex
    assert tex.rstrip().endswith("\\end{document}")
    assert "\\maketitle" in tex


def test_render_informe_formato_desconocido_denuncia():
    doc = informe_practica(divisor(), {})
    with pytest.raises(EntradaInvalida):
        render_informe(doc, "docx")
