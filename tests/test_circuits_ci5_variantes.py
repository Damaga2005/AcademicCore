# SPDX-License-Identifier: MIT
"""CI-5 §7.6.3: variantes de exportación `ngspice` / `ltspice` / `pspice`.

Qué se prueba aquí (sin programas externos):

* la variante desconocida se rechaza; `ngspice` sigue siendo el canónico;
* cada regla de `spice.TRADUCCION` que cambia el texto o añade un aviso;
* ida y vuelta: el netlist de cada variante, vuelto a importar, da el mismo
  punto de trabajo que el circuito original.

El contraste con un simulador está en `test_circuits_ci5_variantes_ngspice.py`
(ngspice en sus modos `lt` y `ps`) y, con LTspice y PSpice reales, fila a fila,
en `test_circuits_ci5_traduccion_real.py` (externas).
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q

NMOS = ("nmos\nVDD vdd 0 DC 10\nRD vdd d 4.7k\nVG g 0 DC 3\n"
        "M1 d g s s NM W=20u L=2u\nRS s 0 1k\n"
        ".model NM NMOS(LEVEL=1 KP=50u VTO=1 LAMBDA=0.02)\n.end\n")
NMOS_SIN_WL = NMOS.replace(" W=20u L=2u", "")


def _sin_origen(c: Circuit) -> Circuit:
    """El mismo circuito como si se hubiera dibujado en el editor (sin .MODEL)."""
    n = Circuit(c.name)
    for x in c.components:
        n.add(Component(x.ref, x.type, x.value, dict(x.pins), dict(x.parameters)))
    return n


def _op(c: Circuit) -> dict:
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED", r.status
    return {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}


def test_variante_desconocida_se_rechaza():
    c, _ = SP.parse_spice(NMOS)
    with pytest.raises(ValueError, match="variante SPICE desconocida"):
        SP.genera_spice_informe(c, "hspice")
    assert SP.VARIANTES == ("ngspice", "ltspice", "pspice")


def test_ngspice_es_el_defecto_y_no_lleva_cabecera_de_destino():
    c, _ = SP.parse_spice(NMOS)
    assert SP.genera_spice_informe(c)[0] == SP.genera_spice_informe(c, "ngspice")[0]
    assert "destino:" not in SP.genera_spice(c)


@pytest.mark.parametrize("variante", ["ltspice", "pspice"])
def test_la_cabecera_dice_que_este_netlist_no_se_ha_simulado(variante):
    c, _ = SP.parse_spice(NMOS)
    texto, _ = SP.genera_spice_informe(c, variante)
    assert f"* destino: {variante}" in texto and "no se ha simulado" in texto


@pytest.mark.parametrize("variante", ["ltspice", "pspice"])
def test_mosfet_importado_sin_w_l_los_escribe(variante):
    c, _ = SP.parse_spice(NMOS_SIN_WL)
    texto, _ = SP.genera_spice_informe(c, variante)
    linea = next(x for x in texto.splitlines() if x.startswith("M1 "))
    assert "W=100u" in linea and "L=100u" in linea
    assert "W=100u" not in SP.genera_spice(c)


@pytest.mark.parametrize("variante", ["ltspice", "pspice"])
def test_mosfet_con_w_l_no_se_duplican(variante):
    c, _ = SP.parse_spice(NMOS)
    linea = next(x for x in SP.genera_spice_informe(c, variante)[0].splitlines()
                 if x.startswith("M1 "))
    assert linea.upper().count("W=") == 1 and linea.upper().count(" L=") == 1


def test_mosfet_del_editor_omite_los_nulos_fuera_de_ngspice():
    c, _ = SP.parse_spice(NMOS_SIN_WL.replace(" LAMBDA=0.02", ""))
    c = _sin_origen(c)
    ng = SP.genera_spice(c)
    lt = SP.genera_spice_informe(c, "ltspice")[0]
    assert "LAMBDA=0" in ng and "GAMMA=0" in ng
    assert "LAMBDA" not in lt and "GAMMA" not in lt
    assert "PHI=0.6" in lt                  # no nulo (defecto de ngspice al importar): se escribe
    assert "M1 d g s s M_M1 W=100u L=100u" in lt


def test_model_importado_se_avisa_fuera_de_ngspice():
    c, _ = SP.parse_spice(NMOS)
    _, ng = SP.genera_spice_informe(c)
    _, lt = SP.genera_spice_informe(c, "ltspice")
    assert not any(".MODEL NM" in a for a in ng)
    assert any(".MODEL NM" in a and "ltspice" in a for a in lt)


def test_extras_de_rcl_se_avisan_fuera_de_ngspice():
    c, _ = SP.parse_spice("t\nV1 1 0 DC 5\nR1 1 0 1k TC=0.001\n.end\n")
    assert not SP.genera_spice_informe(c)[1]
    _, av = SP.genera_spice_informe(c, "pspice")
    assert any("R1" in a and "TC=0.001" in a for a in av)


def test_pspice_avisa_del_nudo_con_una_sola_conexion():
    c, _ = SP.parse_spice("t\nV1 1 0 DC 5\nR1 1 0 1k\nR2 1 colgado 1k\n.end\n")
    _, ps = SP.genera_spice_informe(c, "pspice")
    _, lt = SP.genera_spice_informe(c, "ltspice")
    assert any("nudo colgado" in a and "Less than 2 connections" in a for a in ps)
    assert not any("Less than 2" in a for a in lt)


@pytest.mark.parametrize("variante", SP.VARIANTES)
def test_nudo_flotante_se_avisa_en_las_tres(variante):
    c = Circuit("f")
    c.add(Component("V1", "V", q("5 V"), {"+": "1", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "1", "2": "0"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "1", "2": "isla"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "isla", "2": "isla2"}))
    c.add(Component("C2", "C", q("1 uF"), {"1": "isla2", "2": "0"}))
    _, av = SP.genera_spice_informe(c, variante)
    cola = ("Node … is floating" if variante == "ltspice" else f"{variante} no podrá resolverlo")
    assert any(cola in a for a in av)


def test_pspice_no_cuenta_las_conexiones_de_piezas_comentadas():
    c = Circuit("o")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "0"}))
    c.add(Component("O1", "O", None, {"+": "in", "-": "0", "o": "x"}))
    c.add(Component("R3", "R", q("1 kohm"), {"1": "x", "2": "0"}))
    _, av = SP.genera_spice_informe(c, "pspice")
    assert any("nudo x: una sola conexión" in a for a in av), av


@pytest.mark.parametrize("instancia,esperada", [
    ("AREA=2", "D1 2 0 DM 2"), ("area={ar}", "D1 2 0 DM {ar}"), ("3", "D1 2 0 DM 3")])
def test_pspice_escribe_el_area_posicional(instancia, esperada):
    c, _ = SP.parse_spice(f"d\n.param ar=2\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DM {instancia}\n"
                          ".model DM D(IS=1e-14)\n.end\n")
    assert esperada in SP.genera_spice_informe(c, "pspice")[0].splitlines()
    if instancia != "3":                          # LTspice lee `area=`: se deja
        assert esperada not in SP.genera_spice_informe(c, "ltspice")[0].splitlines()


def test_pspice_corta_las_lineas_largas_y_el_laboratorio_las_relee():
    tarjeta = ("CJE=1p VJE=0.75 MJE=0.33 CJC=1p VJC=0.75 MJC=0.33 TF=0.3n TR=10n XTF=1 "
               "ITF=0.1 VTF=10 FC=0.5 XTB=1.5 EG=1.11 XTI=3")
    c, _ = SP.parse_spice("q\nVCC vcc 0 DC 12\nRB vcc b 470k\nQ1 vcc b 0 QN\n"
                          f".model QN NPN(IS=1e-15 BF=150 {tarjeta})\n.end\n")
    texto = SP.genera_spice_informe(c, "pspice")[0]
    assert max(map(len, texto.splitlines())) <= SP.ANCHO_PSPICE
    assert "\n+ " in texto
    assert max(map(len, SP.genera_spice_informe(c, "ltspice")[0].splitlines())) > SP.ANCHO_PSPICE
    c2, inf = SP.parse_spice(texto)
    assert not inf.ignoradas and _op(c2)["b"] == pytest.approx(_op(c)["b"], rel=1e-12)


def test_pspice_no_corta_dentro_de_llaves():
    linea = ".MODEL QN NPN(" + " ".join(f"P{i}=1" for i in range(20)) + " IS={is0 * (1 + k)})"
    for corte in range(len(linea) - 25, len(linea)):     # el ancho cae en cada punto de la {…}
        partes = SP._parte_lineas(linea, ancho=corte).splitlines()
        assert all(p.count("{") == p.count("}") for p in partes), partes
        assert " ".join(p.removeprefix("+ ") for p in partes) == linea


def test_pspice_quita_el_catalogo_y_avisa_de_lo_que_rechaza():
    c, _ = SP.parse_spice("d\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DX\n"
                          ".model DX D(IS=2e-14 PB=0.7 mfg=Acme Vpk=100)\n.end\n")
    texto, av = SP.genera_spice_informe(c, "pspice")
    assert "MFG" not in texto.upper() and "VPK" not in texto.upper() and "PB=0.7" in texto
    assert any("catálogo" in a for a in av) and any("PSpice rechaza PB" in a for a in av)
    texto_lt, av_lt = SP.genera_spice_informe(c, "ltspice")
    assert "MFG=" in texto_lt.upper() and any("LTspice ignora PB" in a for a in av_lt)
    assert not any("rechaza" in a or "ignora" in a for a in SP.genera_spice_informe(c)[1])


@pytest.mark.parametrize("pieza", ["C1 2 0 1u IC=1", "L1 2 0 1m IC=1m"])
def test_ic_en_c_o_l_se_avisa_como_op_distinto(pieza):
    c, _ = SP.parse_spice(f"t\nV1 1 0 DC 5\nR1 1 2 1k\n{pieza}\n.end\n")
    for variante in ("ltspice", "pspice"):
        assert any("punto de trabajo" in a for a in SP.genera_spice_informe(c, variante)[1])


CASOS = {
    "nmos": NMOS,
    "nmos_sin_wl": NMOS_SIN_WL,
    "diodo": "d\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DM AREA=2\n.model DM D(IS=2e-14 N=1.5 RS=10)\n.end\n",
    "bjt": ("b\nVCC vcc 0 DC 12\nRB vcc b 470k\nRC vcc c 2.2k\nQ1 c b e QN\nRE e 0 1k\n"
            ".model QN NPN(IS=1e-15 BF=150 BR=2 RB=50)\n.end\n"),
    "jfet": ("j\nVDD vdd 0 DC 15\nRD vdd d 2k\nJ1 d 0 s JN\nRS s 0 500\n"
             ".model JN NJF(BETA=1m VTO=-2.5)\n.end\n"),
}


@pytest.mark.parametrize("variante", SP.VARIANTES)
@pytest.mark.parametrize("caso", sorted(CASOS))
@pytest.mark.parametrize("editor", [False, True])
def test_ida_y_vuelta_conserva_el_punto_de_trabajo(caso, variante, editor):
    c, _ = SP.parse_spice(CASOS[caso])
    if editor:
        c = _sin_origen(c)
    texto, _ = SP.genera_spice_informe(c, variante)
    c2, inf = SP.parse_spice(texto)
    assert not inf.ignoradas, inf.ignoradas
    a, b = _op(c), _op(c2)
    comunes = [n for n in a if n in b and not n.startswith(("D1_", "Q1_", "J1_"))]
    assert len(comunes) >= 2, (a, b)          # no vale comparar el vacío
    for nudo in comunes:
        assert abs(a[nudo] - b[nudo]) <= abs(a[nudo]) * 1e-12 + 1e-15, (nudo, a, b)


def test_la_ui_pregunta_el_destino(qtbot, tmp_path, monkeypatch):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.circuits import EngineeringPanel
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    c, _ = SP.parse_spice(NMOS_SIN_WL)
    c.name = "nm"
    app.engineering.create_project("P")
    app.engineering.repo.save_circuit("P", c)
    panel = EngineeringPanel(app)
    qtbot.addWidget(panel)
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    monkeypatch.setattr("PySide6.QtWidgets.QInputDialog.getItem",
                        lambda *a, **k: ("PSpice (traducción medida con PSpice 16.6, solo .OP)",
                                         True))
    texto = panel._spice_para_destino("ORIGINAL")
    assert "* destino: pspice" in texto and "W=100u L=100u" in texto
    monkeypatch.setattr("PySide6.QtWidgets.QInputDialog.getItem",
                        lambda *a, **k: ("ngspice (recomendado)", True))
    assert panel._spice_para_destino("ORIGINAL") == "ORIGINAL"
    monkeypatch.setattr("PySide6.QtWidgets.QInputDialog.getItem",
                        lambda *a, **k: ("", False))
    assert panel._spice_para_destino("ORIGINAL") is None


# ------------------------------------------------- .subckt jerárquico (§7.6.3) ----

from academic_core.domain.circuits.circuits.bloques import BLOCK, SubSheet, aplanar  # noqa: E402
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida  # noqa: E402


def _x(ref, hoja, iface, nodos):
    return Component(ref, BLOCK, None, {p: n for (p, _), n in zip(iface, nodos)},
                     {"sheet": hoja, "pins": [[p, lado] for p, lado in iface]})


def _diodo(ref, is_, a, k):
    from academic_core.domain.circuits.circuits.spice_modelos import VT_TNOM
    return Component(ref, "D", None, {"A": a, "K": k},
                     {"Is": q(is_), "n": q("1"), "Vt": q(f"{VT_TNOM} V")})


def _jerarquia():
    """`top` → X1 (hoja `ETAPA`) → X1 (hoja `DIV`); un diodo en cada nivel."""
    i_div = (("a", "l"), ("b", "r"))
    div = Circuit("DIV")
    div.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "m"}))
    div.add(Component("R2", "R", q("2 kohm"), {"1": "m", "2": "b"}))
    div.add(_diodo("D1", "1e-14 A", "m", "0"))
    i_et = (("ent", "l"), ("sal", "r"))
    etapa = Circuit("ETAPA")
    etapa.add(_x("X1", "DIV", i_div, ["ent", "int"]))
    etapa.add(Component("R1", "R", q("3 kohm"), {"1": "int", "2": "sal"}))
    etapa.add(_diodo("D1", "5e-14 A", "int", "0"))
    top = Circuit("top")
    top.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    top.add(_x("X1", "ETAPA", i_et, ["in", "out"]))
    top.add(Component("R9", "R", q("10 kohm"), {"1": "out", "2": "0"}))
    top.add(_diodo("D1", "2e-14 A", "out", "0"))
    bib = {"DIV": SubSheet("DIV", i_div, div), "ETAPA": SubSheet("ETAPA", i_et, etapa)}
    return top, bib


@pytest.mark.parametrize("variante", SP.VARIANTES)
def test_jerarquia_sale_como_subckt_sin_aplanar(variante):
    top, bib = _jerarquia()
    texto, _ = SP.genera_spice_jerarquico(top, bib, variante)
    assert "X1 in out ETAPA" in texto
    assert ".subckt ETAPA ent sal" in texto and ".subckt DIV a b" in texto
    assert texto.count(".subckt ") == 2 and texto.count(".ends ") == 2
    assert "X1 ent int DIV" in texto              # anidado: la instancia dentro de ETAPA
    # un .MODEL por diodo aunque los tres se llamen D1, cada uno con su IS
    for nombre, is_ in (("M_D1", "2E-14"), ("M_ETAPA_D1", "5E-14"), ("M_DIV_D1", "1E-14")):
        linea = next(x for x in texto.splitlines() if x.startswith(f".MODEL {nombre} "))
        assert f"IS={is_}" in linea.upper()
    assert texto.index(".subckt") < texto.index(".MODEL") < texto.index(".OP")


@pytest.mark.parametrize("variante", SP.VARIANTES)
def test_jerarquia_vuelve_y_da_el_punto_del_aplanado(variante):
    top, bib = _jerarquia()
    texto, _ = SP.genera_spice_jerarquico(top, bib, variante)
    c2, inf = SP.parse_spice(texto)
    assert not inf.ignoradas, inf.ignoradas
    a, b = _op(aplanar(top, bib)), _op(c2)
    for nudo in ("in", "out"):
        assert abs(a[nudo] - b[nudo]) <= abs(a[nudo]) * 1e-12, (nudo, a[nudo], b[nudo])


def test_jerarquia_con_hoja_que_falta_da_el_error_de_aplanar():
    top, bib = _jerarquia()
    del bib["DIV"]
    with pytest.raises(EntradaInvalida, match="no está en la biblioteca"):
        SP.genera_spice_jerarquico(top, bib)


def test_jerarquia_no_da_falsos_flotantes_de_las_hojas():
    top, bib = _jerarquia()
    _, avisos = SP.genera_spice_jerarquico(top, bib, "pspice")
    assert not any("no podrá resolverlo" in a or "una sola conexión" in a for a in avisos), avisos


def test_sin_biblioteca_el_bloque_sigue_siendo_comentario_y_aviso():
    top, _ = _jerarquia()
    texto, avisos = SP.genera_spice_informe(top)
    assert "* X1 (X) sin SPICE nativo" in texto and any("X1" in a for a in avisos)
