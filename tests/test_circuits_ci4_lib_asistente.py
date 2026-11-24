# SPDX-License-Identifier: MIT
"""CI-4 §7.3: importación de `.lib` de fabricante, banco de caracterización y asistente.

Oráculos independientes del motor (Newton exacto en `Decimal`):

* banco del diodo: Shockley en `float`, `I = Is·(e^{V/(n·Vt)} − 1)`;
* banco del BJT: Ebers-Moll de transporte resuelto en la prueba (bisección
  en `Vbe` con `Ib` fija) para cada `Vce`;
* banco del MOSFET y del JFET: las leyes cuadráticas a mano (triodo y
  saturación, con `λ`);
* importación: la correspondencia `spice_modelos.aplica` (certificada en CI-5)
  y el SHA-256 calculado por `hashlib` en la prueba.

El contraste del banco con ngspice está en `…_param_modelo_ngspice.py`.

Qué **no** cubre: modelos reales de un fabricante concreto (el repositorio no
trae ninguno, ni debe: la licencia es del fabricante), macromodelos `.SUBCKT`
(se rechazan con motivo) ni la parte dinámica de las tarjetas (CJO, TT…).
"""

from __future__ import annotations

import hashlib
import math
import os
from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits import asistente_componente as A
from academic_core.domain.circuits.circuits import banco_caracterizacion as BC
from academic_core.domain.circuits.circuits.biblioteca_componentes import (
    SERIE_AULA,
    ComponentLibrary,
    avisos_de,
    componente_de,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.importa_lib import MAX_BYTES as MAX_BYTES_LIB
from academic_core.domain.circuits.circuits.importa_lib import importa_lib

_LIB = """* modelos de prueba (no son de ningún fabricante)
.model DTEST D(IS=2.5n RS=0.5 N=1.75 CJO=4p BV=100 IBV=100u)
.model QTEST NPN(IS=6.7f BF=416 BR=0.7 NF=1 VAF=74 RB=10 CJE=4.5p)
+ TF=301p
.model MTEST NMOS(LEVEL=1 KP=50u VTO=0.8 LAMBDA=0.02)
.model JTEST NJF(BETA=1.3m VTO=-2 LAMBDA=0.01)
.model MBAD NMOS(LEVEL=3 KP=1u VTO=1)
.model RRARA R(TC1=0.001)
.subckt OPX 1 2 3 4 5
R1 1 2 1k
.ends
"""


def test_lib_convierte_lo_que_el_motor_simula_y_dice_lo_demas():
    lib, inf = importa_lib(_LIB, "prueba.lib", "fichero de prueba, 2026-11-03")
    assert [i.id for i in lib.items] == ["fab.prueba.DTEST", "fab.prueba.QTEST",
                                         "fab.prueba.MTEST", "fab.prueba.JTEST"]
    assert inf.sha256 == hashlib.sha256(_LIB.encode()).hexdigest()
    ignorados = dict(inf.ignoradas)
    assert "LEVEL=3" in ignorados["MBAD"] and "fuera de B.6" in ignorados["RRARA"]
    assert "macromodelo" in ignorados["OPX"]
    for i in lib.items:
        assert i.provenance == "modelo de fabricante" and inf.sha256 in i.datasheet_ref
        assert i.valida() == [] and not i.no_fisico
    d, q, m, j = lib.items
    # lo que cambia el punto de trabajo y el motor no modela marca la pieza
    assert d.aproximado and "RS" in d.notes or "resistencias parásitas" in d.notes
    assert q.aproximado and "VAF" in q.notes and "TF=301p" in q.notes      # continuación +
    assert not m.aproximado and not j.aproximado
    # oráculo: la correspondencia certificada SPICE → motor
    assert d.params_default["Is"] == "2.5E-9 A" and d.params_default["n"] == "1.75"
    assert q.params_default["Bf"] == "416" and q.params_default["Br"] == "0.7"
    jc = componente_de(j, "J1", {"D": "d", "G": "g", "S": "s"})
    assert jc.parameters["Idss"].to_base() == Decimal("0.0013") * 4      # BETA·VTO²
    assert jc.parameters["Vp"].to_base() == 2


def test_lib_json_ida_y_vuelta_y_avisos():
    lib, _ = importa_lib(_LIB, "prueba.lib", "origen")
    assert ComponentLibrary.from_json(lib.to_json()).items == lib.items
    avisos = avisos_de(lib.items[0])
    assert any("modelo de fabricante" in a for a in avisos)
    assert any("aproximados" in a for a in avisos)


@pytest.mark.parametrize("texto, origen, motivo", [
    (_LIB, "", "di de dónde"),
    (".model D1 D(IS=1n)\n.include otro.lib\n", "o", "lee otros ficheros"),
    (".lib otro.lib tt\n", "o", "lee otros ficheros"),
    ("$CDNENCSTART\nxxxx\n$CDNENCFINISH\n", "o", "cifrado"),
    ("* Encrypted\n.model X D\n", "o", "cifrado"),
    ("x" * (MAX_BYTES_LIB + 1), "o", "MB"),       # tope común (CI-16 E7: 20 MiB; antes 2 MiB)
], ids=["sin-origen", "include", "lib", "cdn-cifrado", "encrypted", "mas-del-tope"])
# ids explícitos: el texto de 2 MB como id pasa a PYTEST_CURRENT_TEST y Windows limita las
# variables de entorno a 32 767 caracteres (la prueba daba error antes de ejecutarse).
def test_lib_falla_cerrado(texto, origen, motivo):
    with pytest.raises(EntradaInvalida, match=motivo):
        importa_lib(texto, "f.lib", origen)


def test_fabricante_sin_referencia_no_valida():
    lib, _ = importa_lib(_LIB, "prueba.lib", "o")
    from dataclasses import replace
    malo = replace(lib.items[0], datasheet_ref="")
    assert any("sin datasheet_ref" in f for f in malo.valida())


def test_lib_tarjeta_repetida_vale_la_ultima():
    lib, inf = importa_lib(".model DX D(IS=1n)\n.model DX D(IS=2n)\n", "r.lib", "o")
    assert lib.items[0].params_default["Is"] == "2E-9 A"
    assert any("repetida" in a for a in inf.avisos)


# ------------------------------------------------------------------ banco ----

def _p(item_id):
    from academic_core.domain.circuits.circuit import COMPONENT_PINS
    it = SERIE_AULA.item(item_id)
    return componente_de(it, f"{it.kind}1", {p: f"n{i}" for i, p in enumerate(COMPONENT_PINS[it.kind])}).parameters


def test_banco_diodo_contra_shockley():
    p = _p("aula.D")
    is_, n, vt = (float(p[k].to_base()) for k in ("Is", "n", "Vt"))
    b = BC.caracteriza("D", p)
    assert b.estado == "COMPLETA" and len(b.curvas[0].puntos) == 17
    for v, i in b.curvas[0].puntos:
        assert float(i) == pytest.approx(is_ * math.expm1(float(v) / (n * vt)), rel=1e-9, abs=1e-24)


def _ebers_moll_ic(ib, vce, is_, bf, br, vt):
    """Ic con Ib fija: bisección en Vbe (oráculo aparte, en float)."""
    def corrientes(vbe):
        vbc = vbe - vce
        i_f, i_r = is_ * math.expm1(vbe / vt), is_ * math.expm1(vbc / vt)
        ar = br / (1 + br)
        return i_f - i_r / ar, i_f / bf + i_r / br
    lo, hi = -1.0, 1.2
    for _ in range(300):
        m = (lo + hi) / 2
        if corrientes(m)[1] > ib:
            hi = m
        else:
            lo = m
    return corrientes(lo)[0]


@pytest.mark.parametrize("item_id", ["aula.Q.npn", "aula.Q.pnp"])
def test_banco_bjt_contra_ebers_moll(item_id):
    p = _p(item_id)
    is_, bf, br, vt = (float(p[k].to_base()) for k in ("Is", "Bf", "Br", "Vt"))
    b = BC.caracteriza("Q", p)
    assert b.estado == "COMPLETA" and [c.etiqueta for c in b.curvas] == [
        "Ib = 10 µA", "Ib = 20 µA", "Ib = 50 µA"]
    for curva, ib in zip(b.curvas, (10e-6, 20e-6, 50e-6)):
        for vce, ic in curva.puntos:
            assert float(ic) == pytest.approx(_ebers_moll_ic(ib, float(vce), is_, bf, br, vt),
                                              rel=1e-7, abs=1e-13), (curva.etiqueta, vce)
    # zona activa: Ic ≈ Bf·Ib (comprobación física, no solo numérica)
    assert float(b.curvas[0].puntos[-1][1]) == pytest.approx(100 * 10e-6, rel=1e-3)


def _id_mos(vgs, vds, kp, vto, lam):
    vov = vgs - vto
    if vov <= 0:
        return 0.0
    if vds < vov:
        return kp * (vov * vds - vds * vds / 2) * (1 + lam * vds)
    return kp / 2 * vov * vov * (1 + lam * vds)


@pytest.mark.parametrize("item_id", ["aula.M.n", "aula.M.p"])
def test_banco_mos_contra_ley_cuadratica(item_id):
    p = _p(item_id)
    kp, vto, lam = (float(p[k].to_base()) for k in ("Kp", "Vto", "Lambda"))
    b = BC.caracteriza("M", p)
    assert b.estado == "COMPLETA"
    for curva, vov in zip(b.curvas, (0.5, 1.0, 1.5)):
        for vds, i in curva.puntos:
            assert float(i) == pytest.approx(_id_mos(vto + vov, float(vds), kp, vto, lam),
                                             rel=1e-9, abs=1e-15)


def test_banco_jfet_contra_shockley_cuadratica():
    p = _p("aula.J.n")
    idss, vp, lam = (float(p[k].to_base()) for k in ("Idss", "Vp", "Lambda"))
    b = BC.caracteriza("J", p)
    for curva, frac in zip(b.curvas, (0, 1 / 3, 2 / 3)):
        vgs = -vp * frac
        for vds, i in curva.puntos:
            vds = float(vds)
            if vds < vgs + vp:
                esperado = idss * (2 * (1 + vgs / vp) * (vds / vp) - (vds / vp) ** 2) * (1 + lam * vds)
            else:
                esperado = idss * (1 + vgs / vp) ** 2 * (1 + lam * vds)
            assert float(i) == pytest.approx(esperado, rel=1e-9, abs=1e-15), (curva.etiqueta, vds)


def test_banco_resistencia_es_la_ley_de_ohm():
    b = BC.caracteriza_item(SERIE_AULA.item("aula.R"))
    assert [(float(v), float(i)) for v, i in b.curvas[0].puntos] == [
        (v, v / 1000) for v in (0, 1, 2, 3, 4, 5)]


def test_banco_sin_curva_lo_dice():
    for k in ("aula.C", "aula.L", "aula.V", "aula.O", "aula.T"):
        b = BC.caracteriza_item(SERIE_AULA.item(k))
        assert b.estado == "SIN_BANCO" and b.avisos and not b.curvas


def test_banco_punto_que_no_converge_sale_como_none(monkeypatch):
    # un Newton que falla en un punto no se convierte en número ni se interpola
    real = BC._resuelve
    llamadas = {"n": 0}

    def falla_el_tercero(circuito, fuente, x_init=None):
        llamadas["n"] += 1
        v = next(c for c in circuito.components if c.ref == "V1").value.to_base()
        if v == Decimal("0.10"):
            return None, None
        return real(circuito, fuente, x_init)

    monkeypatch.setattr(BC, "_resuelve", falla_el_tercero)
    b = BC.caracteriza("D", _p("aula.D"))
    assert b.estado == "PARCIAL" and b.curvas[0].puntos[2] == (Decimal("0.10"), None)
    assert any("sin convergencia" in a for a in b.avisos)
    assert "sin convergencia" in b.tabla()


def test_banco_reintenta_en_frio_si_el_arranque_en_caliente_falla(monkeypatch):
    real = BC._resuelve

    def caliente_falla(circuito, fuente, x_init=None):
        if x_init is not None:
            return None, None
        return real(circuito, fuente, None)

    monkeypatch.setattr(BC, "_resuelve", caliente_falla)
    b = BC.caracteriza("D", _p("aula.D"))
    assert b.estado == "COMPLETA" and all(i is not None for _v, i in b.curvas[0].puntos)


def test_banco_avisa_de_pmax():
    from dataclasses import replace
    item = replace(SERIE_AULA.item("aula.D"), provenance="usuario", no_fisico=False,
                   limits={"Pmax": "10 mW"})
    b = BC.caracteriza_item(item)
    assert any("superan Pmax" in a for a in b.avisos)


# --------------------------------------------------------------- asistente ----

def test_plantilla_trae_todos_los_parametros_del_motor():
    from academic_core.domain.circuits.mna.analysis import PARAM_REGISTRY
    for t in ("D", "Q", "M", "J"):
        p = A.plantilla(t)
        claves = set(p["params_default"]) - {"polarity"}
        assert claves <= set(PARAM_REGISTRY[t])
    with pytest.raises(EntradaInvalida):
        A.plantilla("X")


def test_asistente_crea_pieza_valida():
    p = A.plantilla("Q")
    item = A.crea_item("Q", "Mi NPN de práctica", parametros={**p["params_default"], "Bf": "250"},
                       limites={"Pmax": "0.5 W", "Imax": "0.2 A"}, notas="medido en el lab")
    assert item.id == "usr.q.mi_npn_de_pr_ctica" and item.provenance == "usuario"
    assert item.valida() == [] and item.limits == {"Pmax": "0.5 W", "Imax": "0.2 A"}
    b = BC.caracteriza_item(item)
    assert b.estado == "COMPLETA"
    assert float(b.curvas[0].puntos[-1][1]) == pytest.approx(250 * 10e-6, rel=1e-3)


@pytest.mark.parametrize("kw, motivo", [
    (dict(nombre=""), "nombre"),
    (dict(procedencia="modelo docente"), "procedencia"),
    (dict(procedencia="hoja de datos"), "sin datasheet_ref"),
    (dict(parametros={"Is": "1e-14 A"}), "faltan"),
    (dict(parametros_extra={"Vaf": "50 V"}), "no tiene"),
    (dict(parametros_extra={"Bf": "-3"}), "> 0"),
    (dict(parametros_extra={"polarity": "NMOS"}), "polaridad"),
    (dict(limites={"Tmax": "150"}), "desconocidos"),
    (dict(limites={"Pmax": "1 A"}), "positivo en W"),
    (dict(categoria="Juguetes"), "categoría"),
])
def test_asistente_falla_cerrado(kw, motivo):
    p = A.plantilla("Q")
    params = kw.pop("parametros", None) or {**p["params_default"], **kw.pop("parametros_extra", {})}
    datos = {"nombre": "x", **kw}
    nombre = datos.pop("nombre")
    with pytest.raises(EntradaInvalida, match=motivo):
        A.crea_item("Q", nombre, parametros=params, **datos)


def test_asistente_resistencia_necesita_valor():
    with pytest.raises(EntradaInvalida, match="valor"):
        A.crea_item("R", "R de precisión", valor="")
    item = A.crea_item("R", "R de precisión", valor="10 kohm", procedencia="hoja de datos",
                       referencia="fabricante, serie X, rev. 2", tolerancia="0.1%")
    assert item.tolerances == {"value": "0.1%"} and item.valida() == []


# ------------------------------------------------------------ servicio y UI ----

@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def test_servicio_importa_lib_y_guarda_pieza(core):
    eng = core.engineering
    eng.create_project("P")
    ids, inf = eng.importar_lib("P", _LIB, "prueba.lib", "origen de prueba")
    assert ids == ["fab.prueba.DTEST", "fab.prueba.QTEST", "fab.prueba.MTEST", "fab.prueba.JTEST"]
    assert eng.importar_lib("P", _LIB, "prueba.lib", "origen de prueba")[0] == []   # idéntico
    item = A.crea_item("D", "Mi diodo", parametros=A.plantilla("D")["params_default"])
    assert eng.banco_componente(item).estado == "COMPLETA"
    assert eng.guardar_componente("P", item) == ["usr.d.mi_diodo"]
    assert [p.id for p in eng.piezas_disponibles("P")][-5:] == [*ids, "usr.d.mi_diodo"]


def _panel(qtbot, core):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    from academic_core.ui.circuits import EngineeringPanel
    core.engineering.create_project("P")
    c = Circuit("d")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    core.engineering.repo.save_circuit("P", c)
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    return panel


def test_ui_asistente_tres_pasos(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core)
    assert panel.btn_nueva_pieza.isEnabled() and panel.btn_lib_fab.isEnabled()
    respuestas = iter([{"tipo": "D"},
                       {"nombre": "Diodo del grupo", "categoria": "Diodos", "procedencia": "usuario",
                        "referencia": "", "p:Is": "2e-14 A", "p:n": "1.2", "p:Vt": "25.85 mV",
                        "l:Vmax": "", "l:Imax": "", "l:Pmax": "1 W", "notas": ""}])
    monkeypatch.setattr("academic_core.ui.circuits.prompt_form", lambda *a, **k: next(respuestas))
    vistos = []
    monkeypatch.setattr("academic_core.ui.dialogs.confirm",
                        lambda parent, text, **k: vistos.append((text, k)) or True)
    assert panel._nuevo_componente() == ["usr.d.diodo_del_grupo"]
    assert "I(V) directa" in vistos[0][0] and "COMPLETA" in vistos[0][1]["context"]
    assert "Diodo del grupo" in panel.status.text()
    lib = core.engineering.biblioteca_componentes("P")
    assert lib.items[0].params_default["n"] == "1.2" and lib.items[0].limits == {"Pmax": "1 W"}


def test_ui_asistente_cancelar_en_el_banco_no_guarda(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core)
    respuestas = iter([{"tipo": "R"},
                       {"nombre": "R", "categoria": "Pasivos", "procedencia": "usuario",
                        "referencia": "", "valor": "1 kohm", "l:Vmax": "", "l:Imax": "",
                        "l:Pmax": "", "notas": ""}])
    monkeypatch.setattr("academic_core.ui.circuits.prompt_form", lambda *a, **k: next(respuestas))
    monkeypatch.setattr("academic_core.ui.dialogs.confirm", lambda *a, **k: False)
    assert panel._nuevo_componente() == []
    assert core.engineering.biblioteca_componentes("P").items == []


def test_ui_importa_lib(qtbot, core, monkeypatch, tmp_path):
    panel = _panel(qtbot, core)
    ruta = tmp_path / "prueba.lib"
    ruta.write_text(_LIB, encoding="utf-8")
    mensajes = []
    monkeypatch.setattr("academic_core.ui.circuits.information",
                        lambda parent, titulo, texto: mensajes.append(texto))
    ids = panel._importar_lib_fabricante(str(ruta), "origen de prueba")
    assert len(ids) == 4 and "macromodelo" in mensajes[0] and "MBAD" in mensajes[0]


# -------------------------------------------- hallazgos con las bibliotecas reales ----

def test_diodo_por_tramos_de_ltspice_se_rechaza():
    # SMBJ24CA de LTspice 26: sin IS, otro modelo; antes entraba como Shockley con el
    # IS por defecto y sin marcar (test_circuits_ci4_lib_ltspice.py lo detectó)
    card = ".model TVS D(Ron=.65 Roff=50Meg Vfwd=25 epsilon=6 Vrev=25 Vpk=24 type=TVS)\n"
    lib, inf = importa_lib(card, "t.lib", "o")
    assert lib.items == [] and "diodo por tramos" in dict(inf.ignoradas)["TVS"]
    from academic_core.domain.circuits.circuits import spice as SP
    c, inf2 = SP.parse_spice("t\nV1 a 0 DC 1\nD1 a 0 TVS\n" + card + ".end\n")
    d = next(x for x in c.components if x.type == "D")
    assert d.parameters == {} and any("diodo por tramos" in a for a in inf2.avisos)


def test_parametro_desconocido_marca_aproximada():
    lib, _ = importa_lib(".model DX D(IS=1n N=1.5 XYZ=3)\n.model DY D(IS=1n CJO=2p mfg=X)\n",
                         "t.lib", "o")
    dx, dy = lib.items
    assert dx.aproximado and "desconocidos" in dx.notes
    assert not dy.aproximado and "Fabricante según la tarjeta: X" in dy.notes


def test_limites_de_catalogo_de_la_tarjeta():
    lib, _ = importa_lib(".model QX NPN(IS=1f BF=200 Vceo=40 Icrating=200m mfg=Y)\n"
                         ".model DX D(IS=1n Vpk=75 Iave=200m)\n", "t.lib", "o")
    q, d = lib.items
    assert q.limits == {"Vmax": "40 V", "Imax": "0.2 A"} and not q.aproximado
    assert d.limits == {"Vmax": "75 V", "Imax": "0.2 A"}


def test_lib_en_utf16_y_latin1():
    texto = "* © fabricante\n.model DX D(IS=1n)\n"
    for datos in (texto.encode("utf-16"), texto.encode("utf-16-le"), texto.encode("latin-1")):
        lib, inf = importa_lib(datos, "t.lib", "o")
        assert [i.name for i in lib.items] == ["DX"]
        assert inf.sha256 == hashlib.sha256(datos).hexdigest()
