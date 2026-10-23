# SPDX-License-Identifier: MIT
"""CI-9 (ola 12): el diseño de la compensación del lazo (§10.8).

Los seis caminos del dominio se contrastan contra formas cerradas y contra el
motor `control.margins`:

- adelanto y retardo pasivos: componentes, polos, ceros y fase máxima;
- polo dominante por `Cc` (Miller): `p1`, `GBW`, `p2`, cero RHP y `MF` exacto;
- cero de realimentación de un TIA: `Cf`, `f_p`, `f_z` y `MF` exacto;
- carga capacitiva: `MF`, `CL` máxima y `Riso` de aislamiento;
- doble polo: `MF` sin cero, máximo con el cero y `fz` diseñado.

El oráculo numérico es el mismo del temario: un lazo con dos polos y `K` que
se compensa para `MF = 45°` o `60°`, y el `Cf` clásico de un TIA, que con el
modelo de dos polos deja **52,8°**, no 45°: la diferencia se declara.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.compensacion import (
    TIPOS,
    disena_adelanto,
    disena_carga_capacitiva,
    disena_cero_realimentacion,
    disena_doble_polo,
    disena_polo_dominante,
    disena_retardo,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.pasos import Traza


def _cerca(valor, esperado, relativo="1e-9") -> bool:
    if valor is None:
        return False
    return (abs(Decimal(valor) - Decimal(esperado))
            <= abs(Decimal(esperado)) * Decimal(relativo))


def _magnitudes(resultado) -> dict:
    return resultado.magnitudes


# -- 1. adelanto de fase ---------------------------------------------------

def test_el_adelanto_de_45_grados_en_1_khz():
    red = disena_adelanto("45", "1000", "10e-9")
    valores = _magnitudes(red)
    assert red.tipo == "adelanto"
    assert _cerca(valores["α (divisor de la red)"], "0.1715728752538099")
    assert _cerca(valores["R1"], "38423.40221311719", "1e-12")
    assert _cerca(valores["R2"], "7957.747154594767", "1e-12")
    assert _cerca(valores["f cero"], "414.21356237309505", "1e-12")
    assert _cerca(valores["f polo"], "2414.213562373095", "1e-12")
    assert _cerca(valores["ganancia en f_m (normalizada)"], "2.414213562373095")
    assert all(ok for _nombre, ok, _detalle in red.verificacion)
    assert red.mf is None  # la red sola no tiene margen de lazo
    assert red.motivo == ""


def test_el_adelanto_cumple_la_fase_y_la_media_geometrica():
    red = disena_adelanto("30", "2000", "22e-9")
    valores = _magnitudes(red)
    fase = red.verificacion[0]
    assert fase[0] == "la fase en f_m es φm"
    assert fase[1], fase[2]
    assert _cerca(valores["fase máxima"], "30", "1e-20")
    # f_m = √(f_cero·f_polo) y la ganancia normalizada, 1/√α.
    producto = Decimal(valores["f cero"]) * Decimal(valores["f polo"])
    assert _cerca(producto.sqrt(), "2000", "1e-9")


def test_la_traza_del_adelanto():
    traza = Traza()
    disena_adelanto("45", "1000", "10e-9", traza=traza)
    assert len(traza) == 5
    assert [paso.fase for paso in traza.pasos].count("SOLVE") == 3
    assert [paso.fase for paso in traza.pasos].count("VERIFY") == 1


# -- 2. retardo de fase ----------------------------------------------------

def test_el_retardo_de_beta_diez_con_polo_en_100_hz():
    red = disena_retardo("10", "100", "1e-6")
    valores = _magnitudes(red)
    assert red.tipo == "retardo"
    assert _cerca(valores["R1"], "1432.394487827058", "1e-12")
    assert _cerca(valores["R2"], "159.15494309189535", "1e-12")
    assert _cerca(valores["f cero"], "1000", "1e-12")
    assert _cerca(valores["f polo"], "100", "1e-12")
    assert _cerca(valores["atenuación en alta frecuencia"], "0.1")
    assert all(ok for _nombre, ok, _detalle in red.verificacion)
    assert len(red.pasos) == 4


def test_el_retardo_deja_la_continua_unitaria():
    red = disena_retardo("5", "1000", "100e-9")
    valores = _magnitudes(red)
    assert _cerca(valores["f cero"], "5000", "1e-9")
    assert _cerca(valores["f polo"], "1000", "1e-9")
    # H(0) = 1 y H(∞) = 1/β se declaran en la verificación.
    assert any("continua" in nombre and ok
               for nombre, ok, _detalle in red.verificacion)


# -- 3. polo dominante por Cc (Miller) -------------------------------------

def _polo(**cambios):
    valores = dict(
        gm1="0.1e-3", gm2="1e-3", r1="10e6", r2="1e6",
        cl="10e-12", pm_obj="60")
    valores.update(cambios)
    return disena_polo_dominante(**valores)


def test_el_polo_dominante_con_cc_conocido():
    red = _polo(cc="5e-12")
    valores = _magnitudes(red)
    assert _cerca(valores["A2 = gm2·r2"], "1000", "1e-12")
    assert _cerca(valores["A0 = gm1·r1·A2"], "1e6", "1e-12")
    assert _cerca(valores["polo dominante"], "3.179918942895012", "1e-12")
    assert _cerca(valores["GBW = A0·p1"], "3179918.942895012", "1e-12")
    assert _cerca(valores["segundo polo"], "15915494.30918953", "1e-12")
    assert _cerca(valores["cero RHP"], "31830988.61837907", "1e-12")
    assert _cerca(valores["Rz para anular el cero"], "1000", "1e-12")
    assert _cerca(red.mf, "73.23153884949733", "1e-12")
    assert _cerca(red.omega_c, "19698168.529651318", "1e-12")
    assert all(ok for _nombre, ok, _detalle in red.verificacion)


def test_el_polo_dominante_se_disena_para_60_grados():
    red = _polo()
    valores = _magnitudes(red)
    assert _cerca(red.mf, "60", "1e-9")
    assert _cerca(valores["Cc"], "1.971109565525696e-12", "1e-9")
    # El segundo camino (Bode) coincide con el analítico.
    nombre, ok, detalle = red.verificacion[0]
    assert nombre == "el MF analítico coincide con Bode"
    assert ok, detalle
    assert "Bode" in detalle
    # El cero RHP queda por encima del cruce.
    nombre, ok, detalle = red.verificacion[2]
    assert nombre == "el cero RHP queda por encima del cruce"
    assert ok, detalle


def test_el_polo_dominante_es_determinista():
    uno = _polo()
    otro = _polo()
    assert uno.mf == otro.mf
    assert _magnitudes(uno)["Cc"] == _magnitudes(otro)["Cc"]


# -- 4. cero de realimentación (TIA) ---------------------------------------

def _tia(**cambios):
    valores = dict(rf="1e6", cin="10e-12", gbw="10e6", pm_obj="45")
    valores.update(cambios)
    return disena_cero_realimentacion(**valores)


def test_el_cero_del_tia_para_45_grados():
    red = _tia()
    valores = _magnitudes(red)
    assert _cerca(valores["Cf"], "3.2402635868223385e-13", "1e-9")
    assert _cerca(valores["f polo de realimentación"],
                  "15415.976050666533", "1e-9")
    assert _cerca(valores["f cero de realimentación"],
                  "491179.0008046086", "1e-9")
    assert _cerca(red.mf, "45", "1e-9")
    assert _cerca(red.omega_c, "2885717.5073950796", "1e-9")
    assert all(ok for _nombre, ok, _detalle in red.verificacion)


def test_el_cf_clasico_del_tia_no_da_45_grados():
    red = _tia()
    valores = _magnitudes(red)
    assert _cerca(valores["Cf clásico (45°)"],
                  "3.989422804014327e-13", "1e-9")
    assert _cerca(valores["MF con el Cf clásico"], "52.80833440934", "1e-9")
    # La verificación lo dice de forma explícita: no es una igualdad.
    nombre, ok, detalle = red.verificacion[2]
    assert nombre == "el Cf clásico no es el de 45° en este modelo"
    assert ok
    assert "52.8" in detalle


def test_el_tia_sin_cf_tiene_poco_margen():
    red = _tia(cf="0")
    valores = _magnitudes(red)
    assert Decimal(valores["margen de fase"]) < Decimal("5")
    assert valores["f cero de realimentación"] is None
    assert all(ok for _nombre, ok, _detalle in red.verificacion)


# -- 5. carga capacitiva y Riso --------------------------------------------

def test_la_carga_de_1_nf_baja_el_margen():
    red = disena_carga_capacitiva("10e6", "50", "1e-9", "0", "45")
    valores = _magnitudes(red)
    assert _cerca(red.mf, "31.413171502390678", "1e-9")
    assert _cerca(valores["polo de carga"], "3183098.8618379067", "1e-9")
    assert _cerca(valores["CL máxima para el MF objetivo"],
                  "4.50158158078553e-10", "1e-9")
    assert valores["MF con realimentación antes de Riso"] == Decimal("90")
    assert valores["Riso sugerida (polo de carga a 5·GBW)"] == Decimal("0")
    assert all(ok for _nombre, ok, _detalle in red.verificacion)


def test_la_riso_sugerida_para_una_carga_pequena():
    red = disena_carga_capacitiva("10e6", "50", "10e-12", "0", "45")
    valores = _magnitudes(red)
    # 1/(2π·5·GBW·CL) − Ro = 318,31 − 50 = 268,31 Ω.
    assert _cerca(valores["Riso sugerida (polo de carga a 5·GBW)"],
                  "268.3098861837907", "1e-9")
    assert _cerca(valores["frecuencia del polo de carga sugerido"],
                  "5e7", "1e-12")
    assert all(ok for _nombre, ok, _detalle in red.verificacion)


def test_la_carga_capacitiva_sin_polo_declara_90_grados():
    red = disena_carga_capacitiva("10e6", "0", "1e-9", "0", "45")
    assert red.mf == Decimal("90")
    assert _magnitudes(red)["polo de carga"] is None
    assert _magnitudes(red)["CL máxima para el MF objetivo"] is None


# -- 6. doble polo ---------------------------------------------------------

def _doble(**cambios):
    valores = dict(f_dp="1e6", k="10", pm_obj="60")
    valores.update(cambios)
    return disena_doble_polo(**valores)


def test_el_doble_polo_sin_cero_da_36_9_grados():
    red = _doble(pm_obj="60")
    valores = _magnitudes(red)
    assert _cerca(valores["MF sin cero"], "36.86989764584402", "1e-12")
    assert _cerca(valores["MF máximo (cero en f_dp)"],
                  "95.73917047726679", "1e-12")
    assert _cerca(red.mf, "60", "1e-9")
    assert _cerca(valores["f cero"], "6806510.477567927", "1e-8")
    assert valores["K crítica"] == "sin K crítica finita"
    assert all(ok for _nombre, ok, _detalle in red.verificacion)


def test_el_doble_polo_compensado_no_tiene_k_critica():
    red = _doble(pm_obj="45")
    assert _cerca(red.mf, "45", "1e-9")
    assert any("K crítica" in nombre and ok
               for nombre, ok, _detalle in red.verificacion)
    # El cero queda por encima del doble polo.
    assert Decimal(_magnitudes(red)["f cero"]) > Decimal("1e6")


def test_el_doble_polo_rechaza_objetivos_fuera_del_rango():
    with pytest.raises(EntradaInvalida):
        _doble(pm_obj="30")   # sin cero ya da 36,87°
    with pytest.raises(EntradaInvalida):
        _doble(pm_obj="99")   # el máximo es 95,74°


# -- guardas ---------------------------------------------------------------

def test_las_guardas_de_las_seis_redes():
    with pytest.raises(EntradaInvalida):
        disena_adelanto("0", "1e3", "10e-9")
    with pytest.raises(EntradaInvalida):
        disena_adelanto("90", "1e3", "10e-9")
    with pytest.raises(EntradaInvalida):
        disena_adelanto("45", "0", "10e-9")
    with pytest.raises(EntradaInvalida):
        disena_retardo("1", "100", "1e-6")
    with pytest.raises(EntradaInvalida):
        disena_retardo("10", "0", "1e-6")
    with pytest.raises(EntradaInvalida):
        disena_polo_dominante("0", "1e-3", "1e7", "1e6", "10e-12")
    with pytest.raises(EntradaInvalida):
        disena_polo_dominante("0.1e-3", "1e-3", "1e7", "1e6", "10e-12",
                              pm_obj="90")
    with pytest.raises(EntradaInvalida):
        disena_cero_realimentacion("1e6", "10e-12", "10e6", "45", cf="-1")
    with pytest.raises(EntradaInvalida):
        disena_carga_capacitiva("10e6", "50", "1e-9", "-1", "45")
    with pytest.raises(EntradaInvalida):
        disena_carga_capacitiva("10e6", "50", "1e-9", "0", "90")
    with pytest.raises(EntradaInvalida):
        disena_doble_polo("1e6", "1", "45")


def test_los_tipos_declarados():
    assert TIPOS == ("adelanto", "retardo", "polo_dominante",
                     "cero_realimentacion", "carga_capacitiva", "doble_polo")


# -- el servicio y la vista ------------------------------------------------

def _app():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def test_el_servicio_disena_cada_tipo_con_unidades():
    app = _app()
    casos = (
        ("adelanto", dict(phi_m="45", f_m="1 kHz", c="10 nF"),
         "α (divisor de la red)"),
        ("retardo", dict(beta="10", f_p="100 Hz", c="1 uF"), "β"),
        ("polo_dominante",
         dict(gm1="0.1 mS", gm2="1 mS", r1="10 Mohm", r2="1 Mohm",
              cl="10 pF", pm_obj="60"), "A2 = gm2·r2"),
        ("cero_realimentacion",
         dict(rf="1 Mohm", cin="10 pF", gbw="10 MHz", pm_obj="45"), "Cf"),
        ("carga_capacitiva",
         dict(gbw="10 MHz", ro="50 ohm", cl="1 nF", riso="0 ohm",
              pm_obj="45"), "polo de carga"),
        ("doble_polo",
         dict(f_dp="1 MHz", k="10", pm_obj="45"), "doble polo"),
    )
    for tipo, campos, primera in casos:
        vista = app.engineering.compensacion(tipo, **campos)
        assert vista.estado == "SOLVED", (tipo, vista.motivo)
        assert vista.tipo == tipo
        assert vista.filas and vista.filas[0][0] == primera
        assert vista.verificacion and vista.convencion
    polo = app.engineering.compensacion("polo_dominante", **casos[2][1])
    assert _cerca(polo.mf, "60", "1e-9")
    tia = app.engineering.compensacion("cero_realimentacion", **casos[3][1])
    assert _cerca(tia.mf, "45", "1e-9")


def test_el_servicio_admite_ohm_con_mayuscula():
    app = _app()
    vista = app.engineering.compensacion(
        "carga_capacitiva", gbw="10 MHz", ro="50 Ohm", cl="1 nF",
        riso="0 Ohm", pm_obj="45")
    assert vista.estado == "SOLVED", vista.motivo
    assert _cerca(vista.mf, "31.413171502390678", "1e-9")


def test_el_servicio_declara_las_entradas_malas():
    app = _app()
    for tipo, campos in (
            ("desconocido", {}),
            ("adelanto", dict(phi_m="90", f_m="1 kHz", c="10 nF")),
            ("retardo", dict(beta="1", f_p="100 Hz", c="1 uF")),
            ("polo_dominante",
             dict(gm1="0.1 mS", gm2="1 mS", r1="10 Mohm", r2="1 Mohm",
                  cl="10 pF", pm_obj="45", cc="0")),
            ("carga_capacitiva",
             dict(gbw="10 MHz", ro="50 ohm", cl="1 nF", riso="0 ohm",
                  pm_obj="90"))):
        vista = app.engineering.compensacion(tipo, **campos)
        assert vista.estado == "INVALID_INPUT", (tipo, campos)
        assert vista.motivo


# -- el panel y el botón ---------------------------------------------------

def test_el_panel_muestra_las_filas_y_la_verificacion(qtbot):
    from academic_core.ui.compensacion import CompensacionPanel

    red = disena_adelanto("45", "1000", "10e-9")
    panel = CompensacionPanel()
    qtbot.addWidget(panel)
    panel.fijar(red)
    assert panel.tabla.rowCount() == len(red.filas)
    assert panel.tabla.columnCount() == 4
    assert panel.tabla.item(0, 0).text() == "α (divisor de la red)"
    assert panel.tabla.item(1, 0).text() == "R1"
    assert panel.tabla.item(1, 2).text() == "Ω"
    assert "✔" in panel.verificacion.text()
    assert "red pasiva de adelanto" in panel.etiqueta.text()


def test_el_panel_muestra_el_motivo_cuando_no_se_puede(qtbot):
    from academic_core.ui.compensacion import CompensacionPanel

    class _Mala:
        estado = "INVALID_INPUT"
        motivo = "φm tiene que estar en (0°, 90°)"

    panel = CompensacionPanel()
    qtbot.addWidget(panel)
    panel.fijar(_Mala())
    assert panel.tabla.rowCount() == 0
    assert "φm" in panel.etiqueta.text()


def test_el_panel_de_ingenieria_ofrece_el_boton():
    app = _app()
    from academic_core.ui.engineering import EngineeringPanel
    panel = EngineeringPanel(app)
    assert panel.btn_compensacion.text().startswith("Compensación")
    assert "Miller" in panel.btn_compensacion.toolTip()
