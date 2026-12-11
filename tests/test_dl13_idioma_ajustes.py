"""DL-13 corte 24: el idioma de la página «Lógica digital» se elige en Ajustes (y con
``ACORE_IDIOMA_DIGITAL``, que manda), y los textos comunes de la cabecera y de la barra de
navegación que la página muestra salen en ese idioma.
"""

from __future__ import annotations

import pytest

from academic_core.ui import textos_digital as TX


@pytest.fixture
def datos(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path))
    monkeypatch.delenv(TX.VARIABLE_IDIOMA, raising=False)
    try:
        yield tmp_path
    finally:
        TX.usar("es")


def test_sin_eleccion_queda_el_espanol(datos):
    assert TX.idioma_guardado() == ""
    assert TX.usar_el_del_entorno() == "es"


def test_lo_guardado_se_usa(qapp, datos):
    TX.guardar_idioma("en")
    assert TX.idioma_guardado() == "en"
    assert (datos / "ui-state.ini").exists()
    assert TX.usar_el_del_entorno() == "en"
    assert TX.t("comun.estado") == "Status"


def test_la_variable_manda_sobre_lo_guardado(qapp, datos, monkeypatch):
    TX.guardar_idioma("en")
    monkeypatch.setenv(TX.VARIABLE_IDIOMA, "es")
    assert TX.usar_el_del_entorno() == "es"


def test_no_se_guarda_un_idioma_que_no_existe(qapp, datos):
    with pytest.raises(KeyError):
        TX.guardar_idioma("xx")
    assert TX.idioma_guardado() == ""


def test_un_idioma_guardado_roto_se_ignora(qapp, datos):
    from academic_core.ui.state_store import shell_settings
    st = shell_settings()
    st.setValue(TX.CLAVE_AJUSTE, "klingon")
    st.sync()
    assert TX.usar_el_del_entorno() == "es"


def _ventana():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    return AcademicMainWindow(core)


@pytest.mark.parametrize("idioma, pagina, estado, mas", [
    ("", "Lógica digital", "Estado", "Más acciones"),
    ("en", "Digital logic", "Status", "More actions"),
])
def test_ventana_en_el_idioma_elegido(qapp, datos, idioma, pagina, estado, mas):
    if idioma:
        TX.guardar_idioma(idioma)
    w = _ventana()
    try:
        item = w.rail.items["engineering/digital-logic"]
        assert item.text() == item.accessibleName() == item.toolTip() == pagina
        hdr = w.logic_analyzer_panel.page_header
        assert hdr.status_caption.text() == estado
        assert hdr.overflow_button.accessibleName() == hdr.overflow_button.toolTip() == mas
        # el resto de la barra no cambia de idioma: es de toda la aplicación
        assert w.rail.items["engineering/circuits"].text() == "Circuitos"
        caja = w.idioma_digital_box
        assert [caja.itemData(i) for i in range(caja.count())] == ["es", "en"]
        assert caja.currentData() == (idioma or "es")
    finally:
        w.close()
        TX.usar("es")


def test_cambiar_en_ajustes_lo_guarda(qapp, datos):
    w = _ventana()
    try:
        caja = w.idioma_digital_box
        caja.setCurrentIndex(caja.findData("en"))
        assert TX.idioma_guardado() == "en"
        assert TX.idioma() == "es"           # se aplica al volver a abrir, no a medias
        caja.setCurrentIndex(caja.findData("es"))
        assert TX.idioma_guardado() == "es"
    finally:
        w.close()
        TX.usar("es")
