# SPDX-License-Identifier: MIT
"""CI-7: el trazador de curvas (§8.10).

Oráculos independientes del barrido:

- Diodo: `I = Is·(e^(V/(n·Vt)) − 1)` evaluada con ``mpmath`` y la inversa.
- BJT: la **formulación de transporte** de Ebers-Moll
  (`Ic = Is·(e^(Vbe/Vt) − e^(Vbc/Vt)) − Is/βR·(e^(Vbc/Vt) − 1)`), distinta
  de la de inyección que usa el motor, resuelta con ``mpmath.findroot``.
- MOSFET: la ley cuadrática de nivel 1 a mano.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal as D

import mpmath
import pytest

from academic_core.domain.circuits.circuits import trazador as T
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


@pytest.fixture(autouse=True)
def _restaura_mpmath():
    # algunas pruebas de aquí cambian mpmath.mp.dps: se deja como estaba
    import mpmath as _mpm
    antes = _mpm.mp.dps
    yield
    _mpm.mp.dps = antes


VT = D("0.025852")


def _cerca(a, b, rel="1e-12"):
    return abs(D(str(a)) - D(str(b))) <= abs(D(str(b))) * D(rel) + D("1e-30")


# --------------------------------------------------------------------------- #
# Diodo
# --------------------------------------------------------------------------- #

def test_la_iv_del_diodo_coincide_con_shockley_en_mpmath():
    r = T.traza_diodo(D("1e-14"), D(1), VT, D("-0.5"), D("0.7"), 13)
    assert r.status == "SOLVED"
    mpmath.mp.dps = 40
    for v, i in r.curvas[0].puntos:
        esperado = mpmath.mpf("1e-14") * (mpmath.e ** (mpmath.mpf(str(v)) / mpmath.mpf(str(VT))) - 1)
        assert _cerca(i, mpmath.nstr(esperado, 30)), (v, i, esperado)
    # en inversa la corriente tiende a −Is
    assert r.curvas[0].puntos[0][1] < 0
    assert r.verificacion[0][2] is True


def test_el_limite_de_potencia_corta_la_curva_del_diodo():
    r = T.traza_diodo(D("1e-14"), D(1), VT, D(0), D("0.9"), 91, p_max=D("0.01"))
    curva = r.curvas[0]
    assert curva.corte is not None
    assert all(abs(v * i) <= D("0.01") for v, i in curva.puntos)
    assert curva.corte[0] * curva.corte[1] > D("0.01")
    assert r.hiperbola and all(_cerca(x * y, D("0.01")) for x, y in r.hiperbola)
    assert "cortó por potencia" in r.avisos[0]


# --------------------------------------------------------------------------- #
# BJT
# --------------------------------------------------------------------------- #

def _ic_transporte(ib, vce, i_s, bf, br, vt):
    """Ic con la formulación de transporte, para la Ib impuesta (NPN)."""
    mpmath.mp.dps = 40
    i_s, bf, br, vt = (mpmath.mpf(str(x)) for x in (i_s, bf, br, vt))
    ib, vce = mpmath.mpf(str(ib)), mpmath.mpf(str(vce))

    def ib_de(vbe):
        vbc = vbe - vce
        return i_s / bf * (mpmath.e ** (vbe / vt) - 1) + i_s / br * (mpmath.e ** (vbc / vt) - 1)
    bajo, alto = mpmath.mpf(0), mpmath.mpf("1.2")
    for _ in range(200):                      # bisección: Ib crece con Vbe
        medio = (bajo + alto) / 2
        if ib_de(medio) > ib:
            alto = medio
        else:
            bajo = medio
    vbe = (bajo + alto) / 2
    vbc = vbe - vce
    return (i_s * (mpmath.e ** (vbe / vt) - mpmath.e ** (vbc / vt))
            - i_s / br * (mpmath.e ** (vbc / vt) - 1))


def test_la_familia_ic_vce_coincide_con_la_formulacion_de_transporte():
    r = T.traza_bjt("NPN", D("1e-15"), D(100), D(1), D(1), D(1), VT, D(5),
                    [D("10e-6"), D("30e-6")], 11)
    assert r.status == "SOLVED"
    for ib, curva in zip((D("10e-6"), D("30e-6")), r.curvas):
        for vce, ic in curva.puntos[1:]:          # Vce = 0 es un caso límite de findroot
            esperado = _ic_transporte(ib, vce, D("1e-15"), D(100), D(1), VT)
            assert _cerca(ic, mpmath.nstr(esperado, 30), "1e-9"), (ib, vce, ic, esperado)
    # en activa Ic ≈ βF·Ib y en Vce pequeña el transistor está saturado
    assert _cerca(r.curvas[0].puntos[-1][1], D("1e-3"), "1e-6")
    assert r.curvas[0].regiones[0] == "saturación"
    assert r.curvas[0].regiones[-1] == "activa"


def test_el_bjt_pnp_es_el_espejo_del_npn():
    args = (D("1e-15"), D(50), D(1), D(1), D(1), VT, D(5), [D("10e-6")], 11)
    npn = T.traza_bjt("NPN", *args)
    pnp = T.traza_bjt("PNP", *args)
    for (x1, y1), (x2, y2) in zip(npn.curvas[0].puntos, pnp.curvas[0].puntos):
        assert x1 == x2 and _cerca(y1, y2, "1e-20")
    assert any("PNP" in a for a in pnp.avisos)


def test_el_limite_de_potencia_corta_las_curvas_del_bjt():
    r = T.traza_bjt("NPN", D("1e-15"), D(100), D(1), D(1), D(1), VT, D(10),
                    [D("10e-6"), D("40e-6")], 41, p_max=D("0.02"))
    baja, alta = r.curvas
    assert baja.corte is None                     # 1 mA · 10 V = 10 mW < 20 mW
    assert alta.corte is not None and alta.corte[0] <= D(5) + D("0.25")
    for curva in r.curvas:
        assert all(x * y <= D("0.02") for x, y in curva.puntos)


# --------------------------------------------------------------------------- #
# MOSFET
# --------------------------------------------------------------------------- #

def test_la_familia_id_vds_coincide_con_la_ley_cuadratica_a_mano():
    r = T.traza_mosfet("NMOS", D("2e-3"), D(1), D("0.02"), D(5), [D(2)], 11)
    puntos = dict(r.curvas[0].puntos)
    # óhmica: Kp·(Vov·Vds − Vds²/2)·(1 + λ·Vds) con Vov = 1 V, Vds = 0,5 V
    assert _cerca(puntos[D("0.5")], D("2e-3") * (D("0.5") - D("0.125")) * D("1.01"))
    # saturación: Kp/2·Vov²·(1 + λ·Vds) con Vds = 5 V
    assert _cerca(puntos[D(5)], D("1e-3") * D("1.1"))
    assert puntos[D(0)] == 0
    assert set(r.curvas[0].regiones) == {"óhmica", "saturación"}
    assert all(v[2] for v in r.verificacion)


def test_un_vgs_por_debajo_del_umbral_da_corte_y_se_dice():
    r = T.traza_mosfet("NMOS", D("2e-3"), D(1), D(0), D(5), [D("0.5"), D(2)], 6)
    assert all(y == 0 for _, y in r.curvas[0].puntos)
    assert set(r.curvas[0].regiones) == {"corte"}
    assert any("no supera Vto" in a for a in r.avisos)


def test_el_pmos_es_el_espejo_del_nmos():
    n = T.traza_mosfet("NMOS", D("2e-3"), D(1), D("0.02"), D(5), [D(3)], 11)
    p = T.traza_mosfet("PMOS", D("2e-3"), D(1), D("0.02"), D(5), [D(3)], 11)
    assert n.curvas[0].puntos == p.curvas[0].puntos


# --------------------------------------------------------------------------- #
# Entradas
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("llamada", [
    lambda: T.traza_diodo(1e-14, D(1), VT, D(0), D(1)),            # float
    lambda: T.traza_diodo(D("1e-14"), D(1), VT, D(1), D(0)),       # rango al revés
    lambda: T.traza_diodo(D("1e-14"), D(1), VT, D(0), D(1), 1),    # un solo punto
    lambda: T.traza_diodo(D("1e-14"), D(1), VT, D(0), D(1), p_max=D(0)),
    lambda: T.traza_bjt("NPX", D("1e-15"), D(100), D(1), D(1), D(1), VT, D(5), [D("1e-5")]),
    lambda: T.traza_bjt("NPN", D("1e-15"), D(100), D(1), D(1), D(1), VT, D(5), [D("-1e-5")]),
    lambda: T.traza_bjt("NPN", D("1e-15"), D(100), D(1), D(1), D(1), VT, D(5), []),
    lambda: T.traza_bjt("NPN", D("1e-15"), D(100), D(1), D(1), D(1), VT, D(5),
                        [D(i) / 10**6 for i in range(1, 14)]),     # 13 escalones
    lambda: T.traza_mosfet("NMOS", D("2e-3"), D(1), D(-1), D(5), [D(2)]),   # λ < 0
    lambda: T.traza_mosfet("NMOS", D("2e-3"), D(1), D(0), D(5), [D(2), D(2)]),
])
def test_las_entradas_malas_se_rechazan(llamada):
    with pytest.raises(EntradaInvalida):
        llamada()


# --------------------------------------------------------------------------- #
# Servicio y vista
# --------------------------------------------------------------------------- #

@pytest.fixture
def app():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    a = AcademicApp(Settings.load())
    a.settings.ensure_dirs()
    return a


def _campos(disp):
    from academic_core.ui.circuits import EngineeringPanel
    return {k: d for k, _, d in EngineeringPanel._CAMPOS_TRAZADOR[disp]}


@pytest.mark.parametrize("disp", ["diodo", "bjt", "mosfet"])
def test_el_servicio_traza_con_los_valores_por_defecto_del_formulario(app, disp):
    vista = app.engineering.trazador(disp, _campos(disp))
    assert vista.estado == "SOLVED", vista.motivo
    assert vista.curvas and all(c[1] for c in vista.curvas)
    assert all(ok for _, _, ok in vista.verificacion)


def test_el_servicio_declara_una_entrada_mala(app):
    assert app.engineering.trazador("bjt", {"i_s": "1e-15 A"}).estado == "INVALID_INPUT"
    assert app.engineering.trazador("triodo", {}).estado == "INVALID_INPUT"
    malo = dict(_campos("mosfet"), x_max="cinco voltios")
    assert app.engineering.trazador("mosfet", malo).estado == "INVALID_INPUT"


def test_la_vista_pinta_la_familia_la_hiperbola_y_los_cortes(qtbot, app):
    from academic_core.ui.trazador import TrazadorPanel
    panel = TrazadorPanel()
    qtbot.addWidget(panel)
    panel.fijar(app.engineering.trazador("bjt", _campos("bjt")))
    nombres = [c.nombre for c in panel.grafica.curvas]
    assert nombres[:3] == ["Ib = 10 µA", "Ib = 20 µA", "Ib = 40 µA"]
    assert nombres[-1].startswith("P_max")
    assert any(m.etiqueta.startswith("P_max") for m in panel.grafica.marcadores)
    assert "cumple" in panel.etiqueta.text()
    assert not panel.grafica.trazo().vacio


def test_la_vista_dice_por_que_no_hay_trazado(qtbot):
    from academic_core.application.circuits import TrazadorView
    from academic_core.ui.trazador import TrazadorPanel
    panel = TrazadorPanel()
    qtbot.addWidget(panel)
    panel.fijar(TrazadorView("INVALID_INPUT", motivo="falta Is"))
    assert panel.grafica.curvas == ()
    assert "No se ha trazado: falta Is" in panel.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_el_trazador(qtbot, app):
    from academic_core.ui.circuits import EngineeringPanel
    panel = EngineeringPanel(app)
    qtbot.addWidget(panel)
    assert panel.btn_trazador.text().startswith("Trazador de curvas")
    assert "§8.10" in panel.btn_trazador.toolTip()
