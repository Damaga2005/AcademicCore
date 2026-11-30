# SPDX-License-Identifier: MIT
"""CI-15 §18.2/§19.1: el informe con convenciones, método, sellos y esquema; el menú
«Archivo»; el autoguardado; escribir ficheros sin pisar nada.

Oráculos: el PNG que entra es el PNG que sale (HTML: se decodifica el `data:`; DOCX: lo lee
`python-docx` y se compara el blob); los sellos del informe se comparan con las huellas
calculadas por otro camino (`circuit_digest`, SQL); el estado de reproducción del sello se
fuerza a cambiar alterando el circuito; el contenido de los ficheros exportados se lee de
vuelta con el lector del formato; todo contraejemplo (sobrescribir, enlace simbólico, fallo a
mitad de escritura, fichero enorme) debe dejar el estado anterior intacto.

Límites: Qt sin pantalla (no se ve el aspecto ni el foco); el PDF solo se comprueba hasta
«es PDF y trae el texto», no la imagen incrustada; DOCX en Word/LibreOffice no se abre aquí.
"""

from __future__ import annotations

import base64
import getpass
import io
import os
import re
import struct
import zlib
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.application.circuits_archivos import escribe_fichero
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis
from academic_core.domain.circuits.units import parse_quantity as q


def _png(ancho=4, alto=3) -> bytes:
    """Un PNG RGB válido escrito a mano (sin Qt ni PIL): el oráculo no es el escritor."""
    def trozo(tipo, datos):
        c = struct.pack(">I", len(datos)) + tipo + datos
        return c + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)
    fila = b"\x00" + bytes([200, 30, 30]) * ancho
    return (b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0))
            + trozo(b"IDAT", zlib.compress(fila * alto)) + trozo(b"IEND", b""))


def _div(r2="4.7 kohm", nombre="div") -> Circuit:
    c = Circuit(nombre)
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("4.7 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q(r2), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


@pytest.fixture()
def svc(core):
    s = core.engineering
    s.create_project("P")
    s.create_project("Q")
    s.save_circuit("P", _div(), notes="una nota")
    return s


def _panel(qtbot, core):
    from academic_core.ui.circuits import EngineeringPanel
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(panel._pnames.index("P"))
    panel.circuits.setCurrentRow(0)
    return panel


# --------------------------------------------------------------------------------------
# Informe: secciones nuevas
# --------------------------------------------------------------------------------------
def test_sin_pedirlo_el_informe_no_cambia(svc):
    md = svc.informe_practica("P", "div")
    for seccion in ("Método", "Convenciones", "Sellos", "Esquema"):
        assert seccion not in md


def test_metodo_convenciones_y_sellos_salen_cuando_se_piden(svc):
    svc.guarda_resultado("P", "div", Analisis("OP"))
    md = svc.informe_practica("P", "div", titulo="T", metodo="Divisor de tensión.\nSegunda línea.",
                              convenciones={"Amplitud": "pico", "Fasor": "e^{+jωt}"},
                              con_sellos=True)
    for texto in ("Método", "Divisor de tensión.", "Segunda línea.", "Convenciones", "Amplitud",
                  "pico", "Sellos"):
        assert texto in md, texto
    assert "supuesto" not in md                       # lo declarado no se marca como supuesto
    assert svc.circuit_digest("P", "div") in md       # el sello es el digest de otro camino
    from academic_core.domain.circuits.mna.analysis import circuit_digest
    assert circuit_digest(svc.repo.load_circuit("P", "div")) in md
    assert "COINCIDE" in md
    # orden de las secciones: Método y Convenciones antes de Componentes; Sellos al final
    assert md.index("Método") < md.index("Convenciones") < md.index("Componentes")
    assert md.index("Notas") < md.index("Sellos")


def test_las_convenciones_supuestas_se_marcan_como_supuestas(svc):
    md = svc.informe_practica("P", "div", convenciones="supuestas")
    assert md.count("(supuesto)") == 7 and "300 K" in md and "50 Ω" in md and "e^{+jωt}" in md
    assert "Convenciones" not in svc.informe_practica("P", "div", convenciones={})


def test_el_sello_de_un_resultado_deja_de_ser_coincide_si_el_circuito_cambia(svc):
    g = svc.guarda_resultado("P", "div", Analisis("OP"))
    assert any(g.digest in v and "COINCIDE" in v for _, v in svc.sellos_del_circuito("P", "div"))
    svc.save_circuit("P", _div("9 kohm"))
    sellos = svc.sellos_del_circuito("P", "div")
    assert any(g.digest in v and "CIRCUITO_CAMBIADO" in v for _, v in sellos)
    assert not any("COINCIDE" in v for _, v in sellos)
    with pytest.raises(ValueError, match="unknown circuit"):
        svc.sellos_del_circuito("P", "nope")


def test_el_informe_no_lleva_rutas_ni_usuario_en_ningun_formato(svc, tmp_path):
    ajenos = {str(tmp_path), "/home", "/root", "/tmp", "C:\\", "Users\\", getpass.getuser(),
              os.path.expanduser("~")} - {"", "/", "~"}
    svc.guarda_resultado("P", "div", Analisis("OP"))
    salidas = [svc.informe_practica("P", "div", f, metodo="m", convenciones="supuestas",
                                    con_sellos=True, esquema_png=_png() if f == "html" else None)
               for f in ("md", "html", "latex")]
    salidas.append(svc.informe_practica_docx("P", "div", con_sellos=True).decode("latin-1"))
    for texto in salidas:
        limpio = re.sub(r"data:image/png;base64,[A-Za-z0-9+/=]+", "", texto)   # base64 no es texto
        for ajeno in ajenos:
            assert ajeno not in limpio, ajeno


# --------------------------------------------------------------------------------------
# Esquema como imagen
# --------------------------------------------------------------------------------------
def test_html_incrusta_el_png_tal_cual_tras_el_titulo(svc):
    png = _png()
    html = svc.informe_practica("P", "div", "html", titulo="Mi práctica", esquema_png=png)
    m = re.search(r'<img alt="([^"]*)" src="data:image/png;base64,([A-Za-z0-9+/=]+)">', html)
    assert m and base64.b64decode(m.group(2)) == png and "Mi práctica" in m.group(1)
    assert html.index("</h1>") < html.index("<h2>Esquema</h2>") < html.index("Enunciado")
    assert "Esquema" not in svc.informe_practica("P", "div", "html")


def test_el_titulo_hostil_no_rompe_el_atributo_alt(svc):
    html = svc.informe_practica("P", "div", "html", titulo='x" onerror="alert(1)',
                                esquema_png=_png())
    assert 'onerror="alert' not in html and "&quot;" in html


def test_un_no_png_se_rechaza_en_html_y_docx(svc):
    # (en Markdown y LaTeX la imagen se incrusta/referencia desde la 3.ª pasada)
    for malo in (b"GIF89a....", b"<svg/>", b"", b"\x89PNG"):
        if malo:
            with pytest.raises(EntradaInvalida, match="PNG"):
                svc.informe_practica("P", "div", "html", esquema_png=malo)
            with pytest.raises(EntradaInvalida, match="PNG"):
                svc.informe_practica_docx("P", "div", esquema_png=malo)
    with pytest.raises(EntradaInvalida, match="grande"):
        svc.informe_practica("P", "div", "html", esquema_png=_png() + b"0" * (9 * 1024 * 1024))


def test_docx_con_esquema_lo_lee_python_docx_y_es_determinista(svc):
    docx = pytest.importorskip("docx")
    png = _png(8, 6)
    b = svc.informe_practica_docx("P", "div", esquema_png=png, con_sellos=True)
    assert b == svc.informe_practica_docx("P", "div", esquema_png=png, con_sellos=True)
    d = docx.Document(io.BytesIO(b))
    assert len(d.inline_shapes) == 1
    assert d.inline_shapes[0].width == docx.shared.Cm(14)
    blobs = [p.blob for p in d.part.package.iter_parts() if p.content_type == "image/png"]
    assert blobs == [png]
    titulos = [p.text for p in d.paragraphs if p.style.name == "Heading 2"]
    assert titulos[0] == "Esquema" and titulos[1] == "Enunciado" and titulos[-1] == "Sellos"
    # sin imagen: exactamente los bytes del renderizador, sin tocar
    from academic_core.documents import render_docx
    from academic_core.domain.circuits.circuits.salidas import informe_practica
    c, bib = svc._circuito_y_biblioteca("P", "div")
    assert svc.informe_practica_docx("P", "div") == render_docx.render(informe_practica(c, bib, notas="una nota"))


# --------------------------------------------------------------------------------------
# escribe_fichero (§19.1)
# --------------------------------------------------------------------------------------
def test_escribir_no_pisa_sin_permiso_y_normaliza_los_fines_de_linea(tmp_path):
    ruta = tmp_path / "a.txt"
    escribe_fichero(ruta, "uno\r\ndos\rtres\n")
    assert ruta.read_bytes() == b"uno\ndos\ntres\n"
    with pytest.raises(FileExistsError):
        escribe_fichero(ruta, "otro")
    assert ruta.read_bytes() == b"uno\ndos\ntres\n"
    escribe_fichero(ruta, b"\x00\xffbytes\r\n", sobrescribir=True)        # bytes: tal cual
    assert ruta.read_bytes() == b"\x00\xffbytes\r\n"


def test_escribir_no_atraviesa_enlaces_ni_carpetas(tmp_path):
    destino = tmp_path / "real.txt"; destino.write_text("intacto")
    enlace = tmp_path / "enlace.txt"
    try:
        enlace.symlink_to(destino)
    except OSError:
        pytest.skip("el sistema no permite enlaces simbólicos")
    with pytest.raises(OSError, match="enlace"):
        escribe_fichero(enlace, "x", sobrescribir=True)
    assert destino.read_text() == "intacto"
    (tmp_path / "carpeta").mkdir()
    with pytest.raises(IsADirectoryError):
        escribe_fichero(tmp_path / "carpeta", "x", sobrescribir=True)


def test_un_fallo_a_mitad_deja_el_original_y_ningun_temporal(tmp_path, monkeypatch):
    ruta = tmp_path / "a.txt"; ruta.write_text("original")
    def revienta(*a, **k):
        raise OSError("disco lleno")
    monkeypatch.setattr(os, "replace", revienta)
    with pytest.raises(OSError, match="disco lleno"):
        escribe_fichero(ruta, "nuevo", sobrescribir=True)
    assert ruta.read_text() == "original"
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]               # sin `.tmp` huérfanos


def test_escribir_crea_carpetas_que_falten(tmp_path):
    escribe_fichero(tmp_path / "x" / "y" / "a.txt", "ok")
    assert (tmp_path / "x" / "y" / "a.txt").read_text() == "ok"


# --------------------------------------------------------------------------------------
# Menú «Archivo»
# --------------------------------------------------------------------------------------
def test_el_menu_se_activa_segun_haya_proyecto_y_circuito(qtbot, core, svc):
    from academic_core.ui.circuits import EngineeringPanel
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.refresh_projects()
    a = panel.archivos.acciones
    assert a["imp_proyecto"].isEnabled() and a["imp_s"].isEnabled()
    assert not a["exp_circuito"].isEnabled() and not a["recuperar"].isEnabled()
    panel.projects.setCurrentRow(panel._pnames.index("P"))
    assert a["exp_proyecto"].isEnabled() and not a["duplicar"].isEnabled()
    panel.circuits.setCurrentRow(0)
    assert all(a[k].isEnabled() for k in a)
    assert panel.archivos.boton.accessibleName()


def test_circuito_exportar_e_importar_por_el_menu_con_confirmacion_de_sobrescritura(
        qtbot, core, svc, tmp_path, monkeypatch):
    panel = _panel(qtbot, core)
    ruta = tmp_path / "d.circuits"
    panel.archivos.exportar_circuito(ruta)
    original = ruta.read_bytes()
    from academic_core.ui import circuits_archivos as CA
    monkeypatch.setattr(CA, "confirm", lambda *a, **k: False)
    with pytest.raises(InterruptedError):
        panel.archivos.exportar_circuito(ruta)
    assert ruta.read_bytes() == original                                     # negó: intacto
    monkeypatch.setattr(CA, "confirm", lambda *a, **k: True)
    panel.archivos.exportar_circuito(ruta)
    n = panel.archivos.importar_circuito(ruta)
    assert n == "div (2)" and "div (2)" in panel._cnames
    assert svc.repo.get_circuit_row("P", "div (2)")["notes"] == "una nota"


def test_importar_un_fichero_enorme_se_rechaza_antes_de_leerlo(qtbot, core, svc, tmp_path,
                                                                 monkeypatch):
    panel = _panel(qtbot, core)
    from academic_core.ui import circuits_archivos as CA
    ruta = tmp_path / "grande.circuits"; ruta.write_bytes(b"x" * 100)
    monkeypatch.setattr(CA, "MAX_CIRCUIT_FILE_BYTES", 50)
    leido = []
    monkeypatch.setattr(Path, "read_bytes", lambda self: leido.append(self) or b"")
    with pytest.raises(ValueError, match="supera"):
        panel.archivos.importar_circuito(ruta)
    assert leido == []


def test_proyecto_exportar_e_importar_por_el_menu(qtbot, core, svc, tmp_path):
    panel = _panel(qtbot, core)
    ruta = tmp_path / "p.circuits-project"
    panel.archivos.exportar_proyecto(ruta)
    r = panel.archivos.importar_proyecto(ruta, "P-copia")
    assert r["proyecto"] == "P-copia" and "P-copia" in panel._pnames
    with pytest.raises(ValueError, match="project exists"):
        panel.archivos.importar_proyecto(ruta, "P-copia")
    ruta.write_text(ruta.read_text().replace("una nota", "otra nota"))        # alterado
    with pytest.raises(EntradaInvalida, match="huella"):
        panel.archivos.importar_proyecto(ruta, "P-alterado")
    assert "P-alterado" not in panel._pnames and svc.repo.get_project("P-alterado") is None


def test_touchstone_exportar_e_importar_por_el_menu(qtbot, core, svc, tmp_path):
    pytest.importorskip("numpy")
    c = Circuit("pi")
    c.add(Component("R1", "R", q("100 ohm"), {"1": "1", "2": "2"}))
    c.add(Component("C1", "C", q("1 nF"), {"1": "1", "2": "0"}))
    c.add(Component("C2", "C", q("1 nF"), {"1": "2", "2": "0"}))
    svc.save_circuit("P", c)
    panel = _panel(qtbot, core)
    panel.circuits.setCurrentRow(panel._cnames.index("pi"))
    ruta = tmp_path / "pi.s2p"
    datos = {"p1a": "1", "p1b": "0", "p2a": "2", "p2b": "0", "f_inicio": "1 MHz", "ppd": 3,
             "n": 4, "z0": "50 ohm", "unidad": "MHz", "formato": "MA"}
    panel.archivos.exportar_touchstone(ruta, datos)
    red, vista = panel.archivos.importar_touchstone(ruta)
    assert red.puertos == 2 and vista.estado == "UNVERIFIED" and vista.puntos
    from academic_core.ui.sparams import SParamsPanel
    sp = SParamsPanel(); qtbot.addWidget(sp)
    sp.fijar(vista)
    assert "sin segundo camino" in sp.etiqueta.text() or "sin verificar" in sp.etiqueta.text()
    # un .s1p se lee, pero no tiene vista de 2 puertas
    (tmp_path / "a.s1p").write_text("# Hz S RI R 50\n1 0.5 0\n")
    red1, vista1 = panel.archivos.importar_touchstone(tmp_path / "a.s1p")
    assert red1.puertos == 1 and vista1 is None


def test_duplicar_renombrar_mover_borrar_y_recuperar_por_el_menu(qtbot, core, svc):
    panel = _panel(qtbot, core)
    assert panel.archivos.duplicar("copia") == "copia" and "copia" in panel._cnames
    panel.circuits.setCurrentRow(panel._cnames.index("copia"))
    assert panel.archivos.renombrar("otra") == "otra" and "otra" in panel._cnames
    assert "copia" not in panel._cnames
    panel.circuits.setCurrentRow(panel._cnames.index("otra"))
    panel.archivos.mover("Q")
    assert "otra" not in panel._cnames and svc.repo.circuits_of("Q") == ["otra"]
    panel.circuits.setCurrentRow(panel._cnames.index("div"))
    panel.archivos.borrar()
    assert panel._cnames == [] and svc.borrados_recuperables("P") == ["div"]
    panel.archivos.recuperar("div")
    assert panel._cnames == ["div"]
    with pytest.raises(ValueError):
        panel.archivos.duplicar("div")                                         # ya existe


def test_resultados_por_el_menu(qtbot, core, svc, monkeypatch):
    panel = _panel(qtbot, core)
    mensajes = []
    from academic_core.ui import circuits_archivos as CA
    monkeypatch.setattr(CA, "information", lambda p, t, m: mensajes.append((t, m)))
    monkeypatch.setattr(CA, "prompt_form", lambda *a, **k: {})
    panel.archivos.resultado_dialogo()
    assert mensajes and "COINCIDE" in mensajes[0][1]
    panel.archivos.verificar_dialogo()
    assert "COINCIDE 1" in mensajes[-1][1]
    svc.save_circuit("P", _div("9 kohm"))
    panel.archivos.verificar_dialogo()
    assert "CIRCUITO_CAMBIADO 1" in mensajes[-1][1] and "COINCIDE" not in mensajes[-1][1].split(":")[1].split(".")[0]


def test_un_error_en_el_menu_se_muestra_sin_rutas_ni_trazas(qtbot, core, svc, tmp_path, monkeypatch):
    panel = _panel(qtbot, core)
    vistos = []
    from academic_core.ui import circuits_archivos as CA
    monkeypatch.setattr(CA, "show_ui_error", lambda parent, exc, titulo: vistos.append(str(exc)))
    monkeypatch.setattr(CA, "QFileDialog", type("F", (), {
        "getOpenFileName": staticmethod(lambda *a, **k: (str(tmp_path / "malo.circuits"), ""))}))
    (tmp_path / "malo.circuits").write_text("{no es json")
    panel.archivos.importar_circuito_dialogo()
    assert len(vistos) == 1 and "Traceback" not in vistos[0] and str(tmp_path) not in vistos[0]


# --------------------------------------------------------------------------------------
# Informe desde la pantalla
# --------------------------------------------------------------------------------------
def test_guardar_informe_incluye_secciones_nuevas_y_la_imagen_del_esquema(qtbot, core, svc, tmp_path):
    panel = _panel(qtbot, core)
    ruta = panel.guardar_informe(str(tmp_path / "i"), "HTML (*.html)")
    html = ruta.read_text(encoding="utf-8")
    assert "Convenciones" in html and "Sellos" in html and "(supuesto)" in html
    m = re.search(r'src="data:image/png;base64,([A-Za-z0-9+/=]+)"', html)
    assert m and base64.b64decode(m.group(1)).startswith(b"\x89PNG\r\n\x1a\n")
    assert "\r" not in html
    d = panel.guardar_informe(str(tmp_path / "w.docx"), "")
    docx = pytest.importorskip("docx")
    doc = docx.Document(str(d))
    assert len(doc.inline_shapes) == 1


def test_guardar_informe_pregunta_antes_de_pisar_el_nombre_con_otra_extension(
        qtbot, core, svc, tmp_path, monkeypatch):
    panel = _panel(qtbot, core)
    existente = tmp_path / "i.html"; existente.write_text("NO TOCAR")
    from academic_core.ui import dialogs
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: False)
    with pytest.raises(InterruptedError):
        panel.guardar_informe(str(tmp_path / "i"), "HTML (*.html)")             # «i» → «i.html»
    assert existente.read_text() == "NO TOCAR"
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: True)
    panel.guardar_informe(str(tmp_path / "i"), "HTML (*.html)")
    assert existente.read_text() != "NO TOCAR"


def test_guardar_informe_pdf_trae_el_texto_de_las_secciones_nuevas(qtbot, core, svc, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    panel = _panel(qtbot, core)
    ruta = panel.guardar_informe(str(tmp_path / "i.pdf"), "")
    texto = "".join(p.extract_text() or "" for p in pypdf.PdfReader(str(ruta)).pages)
    plano = re.sub(r"\s+", "", texto)           # el PDF parte las líneas largas: se compara sin blancos
    assert "Convenciones" in texto and "Sellos" in texto
    assert svc.circuit_digest("P", "div").removeprefix("sha256:") in plano       # la huella entera


# --------------------------------------------------------------------------------------
# Autoguardado desde la pantalla
# --------------------------------------------------------------------------------------
def test_el_reloj_de_autoguardado_existe_y_guarda_solo_con_cambios(qtbot, core, svc):
    from academic_core.ui.circuits import AUTOGUARDADO_MS
    panel = _panel(qtbot, core)
    assert panel._reloj_auto.isActive() and panel._reloj_auto.interval() == AUTOGUARDADO_MS == 60_000
    assert panel._autoguarda() == 1                      # primera instantánea
    assert panel._autoguarda() is None                   # nada ha cambiado
    svc.save_circuit("P", _div("9 kohm"))
    assert panel._autoguarda() is None                   # cambió, pero no ha pasado el intervalo
    assert [v["label"] for v in svc.list_versions("P", "div")] == ["autoguardado"]


def test_el_autoguardado_no_rompe_sin_circuito_ni_ante_un_error(qtbot, core, svc, monkeypatch):
    from academic_core.ui.circuits import EngineeringPanel
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    assert panel._autoguarda() is None                   # sin proyecto ni circuito
    panel = _panel(qtbot, core)
    monkeypatch.setattr(panel.eng, "autoguarda", lambda *a, **k: (_ for _ in ()).throw(OSError("x")))
    assert panel._autoguarda() is None


def test_importar_raw_por_el_menu_lee_y_rechaza(qtbot, core, svc, tmp_path, monkeypatch):
    panel = _panel(qtbot, core)
    fx = Path(__file__).parent / "fixtures" / "ci15_raw"
    g = panel.archivos.importar_raw(fx / "multi_b.raw")
    assert [x.nombre for x in g] == ["Transient Analysis", "AC Analysis"]
    (tmp_path / "x.raw").write_bytes(b"no es raw")
    with pytest.raises(EntradaInvalida):
        panel.archivos.importar_raw(tmp_path / "x.raw")
    # el diálogo muestra la curva (sin exec: se sustituye el marco)
    from academic_core.ui import circuits_archivos as CA
    monkeypatch.setattr(CA, "QFileDialog", type("F", (), {
        "getOpenFileName": staticmethod(lambda *a, **k: (str(fx / "ac_b.raw"), ""))}))
    from academic_core.ui import dialogs
    vistos = []
    monkeypatch.setattr(dialogs.DialogFrame, "exec", lambda self: vistos.append(self) or 0)
    panel.archivos.importar_raw_dialogo()
    assert len(vistos) == 1 and vistos[0].plot.accessibleName()


def test_exportar_salida_cancelada_no_muestra_error_y_no_escribe(qtbot, core, svc, tmp_path, monkeypatch):
    panel = _panel(qtbot, core)
    from PySide6 import QtWidgets
    from academic_core.ui import circuits as C
    existente = tmp_path / "i.html"; existente.write_text("NO TOCAR")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: (str(tmp_path / "i"), "HTML (*.html)")))
    from academic_core.ui import dialogs
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: False)
    errores, infos = [], []
    monkeypatch.setattr(C, "show_ui_error", lambda *a, **k: errores.append(a))
    monkeypatch.setattr(C, "information", lambda *a, **k: infos.append(a))
    panel._exportar_salida("informe", "")
    assert errores == [] and infos == [] and existente.read_text() == "NO TOCAR"


def test_el_pdf_lleva_la_imagen_del_esquema(qtbot, core, svc, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    panel = _panel(qtbot, core)
    ruta = panel.guardar_informe(str(tmp_path / "i.pdf"), "")
    lector = pypdf.PdfReader(str(ruta))
    # Sin Pillow: `pagina.images` lo exige para descodificar. Se recorren los XObject
    # (también los de formularios anidados) y se cuentan los de /Subtype /Image.
    imagenes = []

    def recorre(recursos, vistos):
        xobj = (recursos or {}).get("/XObject")
        for ref in (xobj.get_object().values() if xobj is not None else ()):
            o = ref.get_object()
            if id(o) in vistos:
                continue
            vistos.add(id(o))
            if o.get("/Subtype") == "/Image":
                imagenes.append(o)
            elif o.get("/Subtype") == "/Form":
                recorre(o.get("/Resources"), vistos)

    for pagina in lector.pages:
        recorre(pagina.get("/Resources"), set())
    assert len(imagenes) == 1, len(imagenes)
    im = imagenes[0]
    assert int(im["/Width"]) > 0 and int(im["/Height"]) > 0 and len(im.get_data()) > 0


@pytest.mark.parametrize("nombre", ["a/b", "..\\x", "con", "t:u*v"])
def test_los_dialogos_previos_sugieren_nombres_de_fichero_seguros(qtbot, core, svc, monkeypatch, nombre):
    svc.save_circuit("P", _div(nombre=nombre))
    from PySide6 import QtWidgets
    from academic_core.ui import circuits as C
    panel = _panel(qtbot, core)
    panel.circuits.setCurrentRow(panel._cnames.index(nombre))
    sugeridos = []

    def captura(parent, titulo, sugerido, filtro, *a, **k):
        sugeridos.append(sugerido)
        return "", ""                                      # el usuario cancela
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(captura))
    panel._exportar_esquema()
    panel._exportar_salida("netlist", "texto")
    panel._exportar_salida("informe", "")
    assert len(sugeridos) == 3
    for s in sugeridos:
        assert "/" not in s and "\\" not in s and ":" not in s and "*" not in s
        assert ".." not in s.rsplit(".", 1)[0] and s.split(".")[0].upper() != "CON"
        assert s.rsplit(".", 1)[1] in ("svg", "cir", "md")
    assert C is not None


# --------------------------------------------------------------------------------------
# CI-15 (cierre de huecos): Método desde la traza real, apertura verificada, adjuntos,
# conflictos de sincronización
# --------------------------------------------------------------------------------------
METODOS_DC = {"SERIE_PARALELO", "NODAL", "MALLAS", "MNA", "MILLMAN", "SUPERPOSICION",
              "THEVENIN", "NORTON"}


def test_el_metodo_del_informe_sale_de_la_traza_real_y_nombra_un_metodo_conocido(svc):
    texto = svc.metodo_de_resolucion("P", "div")
    assert texto.startswith("Punto de trabajo en continua por el método ")
    nombre = texto.split("método ")[1].split(".")[0]
    assert nombre in METODOS_DC
    assert "Hipótesis: " in texto and "Huella de la resolución: " in texto
    assert "segundo camino: ✔ verificado (" in texto        # el segundo camino se nombra
    assert " Elegido porque " in texto                         # y por qué se eligió ese método
    doc = svc.informe_practica("P", "div", "md", metodo=texto)
    assert "Método" in doc and nombre in doc


def test_si_no_se_puede_resolver_el_informe_no_inventa_un_metodo(svc):
    c = Circuit("roto")                       # sin fuentes ni tierra: la tubería DC rehúsa
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}, {}, {"x": 0, "y": 0}))
    svc.save_circuit("P", c)
    assert svc.metodo_de_resolucion("P", "roto") == ""
    with pytest.raises(ValueError):
        svc.metodo_de_resolucion("P", "no-existe")


def test_guardar_informe_de_la_interfaz_rellena_el_metodo(qtbot, core, svc, tmp_path):
    panel = _panel(qtbot, core)
    ruta = panel.guardar_informe(str(tmp_path / "m.md"), "")
    md = ruta.read_text(encoding="utf-8")
    assert "Método" in md and "Punto de trabajo en continua por el método" in md
    assert md.count("Huella de la resolución: ") == 1


def test_abrir_un_proyecto_verifica_y_lo_dice_en_la_barra(qtbot, core, svc):
    from academic_core.domain.circuits.circuits.simulacion import Analisis
    svc.guarda_resultado("P", "div", Analisis("OP"))
    panel = _panel(qtbot, core)
    panel.projects.setCurrentRow(panel._pnames.index("P"))
    assert panel.verificacion_apertura.startswith("Proyecto verificado: 1 resultado(s)")
    assert panel.verif.text() == panel.verificacion_apertura
    svc.save_circuit("P", _div("9 kohm"))
    panel.projects.setCurrentRow(panel._pnames.index("Q"))
    panel.projects.setCurrentRow(panel._pnames.index("P"))
    assert panel.verificacion_apertura.startswith("⚠ Sin verificar por completo")
    assert "CIRCUITO_CAMBIADO 1" in panel.verificacion_apertura


def test_la_verificacion_solo_ocurre_al_cambiar_de_proyecto_y_un_fallo_se_dice(
        qtbot, core, svc, monkeypatch):
    from academic_core.ui.circuits import EngineeringPanel
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    llamadas = []
    original = svc.abre_proyecto
    monkeypatch.setattr(svc, "abre_proyecto", lambda p: (llamadas.append(p), original(p))[1])
    panel.refresh_projects()
    assert llamadas == []                                    # sin proyecto abierto no se verifica
    panel.projects.setCurrentRow(panel._pnames.index("P"))
    panel._select_project(); panel._select_project()           # recargas del mismo proyecto
    assert llamadas == ["P"]
    monkeypatch.setattr(svc, "abre_proyecto", lambda p: (_ for _ in ()).throw(OSError("x")))
    panel.projects.setCurrentRow(panel._pnames.index("Q"))
    assert panel.verificacion_apertura == "⚠ No se pudo verificar el proyecto en este momento."
    assert "/" not in panel.verif.text() and panel.verif.text() == panel.verificacion_apertura


def test_adjuntar_por_el_menu_valida_copia_y_quita(qtbot, core, svc, tmp_path):
    panel = _panel(qtbot, core)
    f = tmp_path / "practica.md"; f.write_bytes(b"# Practica\r\nVout = 3 V\r\n")
    ref = panel.archivos.adjuntar(f, "informe")
    (it,) = svc.adjuntos("P")
    assert it["ref"] == ref and it["contenido"] == "# Practica\nVout = 3 V\n"   # \r\n → \n
    assert it["titulo"] == "practica"
    # ficheros que no valen: binario, JSON roto como cuaderno, enorme
    b = tmp_path / "b.bin"; b.write_bytes(b"\xff\xfe\x00\x01")
    with pytest.raises(ValueError):
        panel.archivos.adjuntar(b, "informe")
    j = tmp_path / "j.json"; j.write_text("{no es json")
    with pytest.raises(EntradaInvalida):
        panel.archivos.adjuntar(j, "cuaderno")
    grande = tmp_path / "g.md"; grande.write_bytes(b"x" * (20 * 1024 * 1024 + 1))
    with pytest.raises(ValueError):
        panel.archivos.adjuntar(grande, "informe")
    assert len(svc.adjuntos("P")) == 1
    assert panel.archivos.quitar("informe", ref) is True and svc.adjuntos("P") == []


def test_los_dialogos_de_adjuntos_informan_sin_rutas(qtbot, core, svc, tmp_path, monkeypatch):
    panel = _panel(qtbot, core)
    from academic_core.ui import circuits_archivos as CA
    mensajes = []
    monkeypatch.setattr(CA, "information", lambda p, t, m: mensajes.append((t, m)))
    panel.archivos.adjuntos_dialogo()
    assert mensajes[-1] == ("Adjuntos", "Este proyecto no tiene adjuntos.")
    svc.adjunta("P", "informe", "r", "Mi informe", "texto")
    panel.archivos.adjuntos_dialogo()
    assert mensajes[-1][1] == "informe · Mi informe · OK"
    cx = __import__("sqlite3").connect(svc.repo.db.path)
    cx.execute("UPDATE circuit_project_items SET contenido='manipulado'"); cx.commit(); cx.close()
    panel.archivos.adjuntos_dialogo()
    assert "ALTERADO" in mensajes[-1][1] and str(tmp_path) not in mensajes[-1][1]


def test_conflictos_de_sincronizacion_por_el_menu(qtbot, core, svc, tmp_path):
    # un segundo equipo con el mismo proyecto y otro contenido: sin base común, conflicto
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "otro")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    otro = AcademicApp(Settings.load()); otro.settings.ensure_dirs()
    otro.engineering.create_project("P")
    otro.engineering.save_circuit("P", _div("1 kohm"))
    from academic_core.domain import sync as S
    snap = S.export_snapshot(otro.sync.export_local(1000), otro.sync.device_id, 1000)
    antes = svc.exportar_proyecto("P")
    core.sync.synchronize(snap, now_ms=2000)
    panel = _panel(qtbot, core)
    (c,) = panel.archivos.conflictos()
    assert c["nombre"] == "P" and c["copia"] in [p.name for p in svc.repo.list_projects()]
    assert svc.exportar_proyecto("P") == antes
    assert "P (conflicto" in " ".join(panel._pnames)
    assert panel.archivos.resolver_conflicto("P", "local") == "local"
    assert panel.archivos.conflictos() == []
    with pytest.raises(Exception):
        panel.archivos.resolver_conflicto("P", "local")           # ya no está en conflicto


def test_el_dialogo_de_conflictos_sin_conflictos_lo_dice(qtbot, core, svc, monkeypatch):
    panel = _panel(qtbot, core)
    from academic_core.ui import circuits_archivos as CA
    mensajes = []
    monkeypatch.setattr(CA, "information", lambda p, t, m: mensajes.append((t, m)))
    panel.archivos.conflictos_dialogo()
    assert mensajes == [("Conflictos de sincronización", "No hay proyectos en conflicto.")]


# -- CI-15 3.ª pasada: pasos y resultados reales, esquema en Markdown y LaTeX -------------
def test_resolucion_para_informe_coincide_con_el_calculo_a_mano(svc):
    pasos, res = svc.resolucion_para_informe("P", "div")
    r = dict(res)
    assert r["V(in)"] == "12 V" and r["V(out)"] == "6 V"       # divisor 12 V, 4.7k/4.7k, a mano
    assert any(k.startswith("I(R1)") for k in r)
    i = r["I(R1)"].replace("A", "").strip()
    from fractions import Fraction
    assert abs(Fraction(i.split("≈")[0])) == Fraction(12, 9400)  # 12 V / 9,4 kΩ
    assert pasos and all(p.startswith("[") for p in pasos)


def test_resolucion_para_informe_vacia_si_no_resuelve_y_rehusa_lo_inexistente(svc):
    c = Circuit("roto")
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}, {}, {"x": 0, "y": 0}))
    svc.save_circuit("P", c)
    assert svc.resolucion_para_informe("P", "roto") == ([], [])
    with pytest.raises(ValueError):
        svc.resolucion_para_informe("P", "no-existe")


def test_el_informe_con_pasos_y_resultados_los_lleva_y_sin_ellos_no(svc):
    pasos, res = svc.resolucion_para_informe("P", "div")
    for f in ("md", "html", "latex"):
        con = svc.informe_practica("P", "div", f, pasos=pasos, resultados=res)
        assert "Pasos de transformación" in con and "Resultados" in con
        assert "V(out)" in con
        sin = svc.informe_practica("P", "div", f)
        assert "Pasos de transformación" not in sin and "V(out)" not in sin
    import zipfile
    d = svc.informe_practica_docx("P", "div", pasos=pasos, resultados=res)
    with zipfile.ZipFile(io.BytesIO(d)) as z:             # lector sin python-docx
        xml = z.read("word/document.xml").decode("utf-8")
    assert "Pasos de transformación" in xml and "V(out)" in xml
    docx = pytest.importorskip("docx")                   # y, si está, también con python-docx
    Document = docx.Document
    texto = "\n".join(p.text for p in Document(io.BytesIO(d)).paragraphs)
    celdas = "".join(c.text for t in Document(io.BytesIO(d)).tables for r in t.rows for c in r.cells)
    assert "Pasos de transformación" in texto and "V(out)" in celdas


def test_markdown_incrusta_el_png_exacto_tras_el_titulo(svc):
    png = _png()
    md = svc.informe_practica("P", "div", "md", esquema_png=png)
    m = re.search(r"!\[([^\]]*)\]\(data:image/png;base64,([A-Za-z0-9+/=]+)\)", md)
    assert m and base64.b64decode(m.group(2)) == png
    assert md.index("# div") < md.index("![") < md.index("Componentes")
    assert "![" not in svc.informe_practica("P", "div", "md")


def test_markdown_el_titulo_con_corchetes_no_rompe_la_imagen(svc):
    png = _png()
    svc.save_circuit("P", _div(nombre="a[1]]b"))
    md = svc.informe_practica("P", "a[1]]b", "md", esquema_png=png)
    m = re.search(r"!\[([^\n]*?)\]\(data:image/png;base64,", md)
    assert m and "[" not in m.group(1) and "]" not in m.group(1)


def test_latex_referencia_el_png_y_el_nombre_se_valida(svc):
    png = _png()
    tex = svc.informe_practica("P", "div", "latex", esquema_png=png, nombre_imagen="mi_esquema.png")
    assert "\\includegraphics[width=\\linewidth]{mi_esquema.png}" in tex
    assert tex.index("\\includegraphics") < tex.index("Componentes")
    assert "base64" not in tex and "includegraphics" not in svc.informe_practica("P", "div", "latex")
    for malo in ("../x.png", "a b.png", "a}.png", "x.jpg", "", "a\\b.png", "a/b.png"):
        with pytest.raises(EntradaInvalida):
            svc.informe_practica("P", "div", "latex", esquema_png=png, nombre_imagen=malo)


@pytest.mark.parametrize("f", ["md", "latex"])
def test_md_y_latex_rechazan_lo_que_no_es_png_o_es_enorme(svc, f):
    with pytest.raises(EntradaInvalida):
        svc.informe_practica("P", "div", f, esquema_png=b"GIF89a....")
    with pytest.raises(EntradaInvalida):
        svc.informe_practica("P", "div", f, esquema_png=_png() + b"\0" * (8 * 1024 * 1024))


def test_guardar_informe_de_la_interfaz_incluye_pasos_resultados_y_esquema(qtbot, core, svc, tmp_path):
    panel = _panel(qtbot, core)
    md = panel.guardar_informe(str(tmp_path / "a.md"), "").read_text(encoding="utf-8")
    assert "Pasos de transformación" in md and "V(out)" in md and "![Esquema" in md
    tex_ruta = panel.guardar_informe(str(tmp_path / "con espacio.tex"), "")
    tex = tex_ruta.read_text(encoding="utf-8")
    nombre = re.search(r"\\includegraphics\[[^\]]*\]\{([^}]+)\}", tex).group(1)
    png = (tmp_path / nombre).read_bytes()
    assert png.startswith(b"\x89PNG\r\n\x1a\n") and re.fullmatch(r"[A-Za-z0-9_-]+\.png", nombre)
    assert "\r" not in md and "\r" not in tex


def test_latex_con_el_png_compila_con_pdflatex_si_existe(qtbot, core, svc, tmp_path):
    import shutil
    import subprocess
    if shutil.which("pdflatex") is None:
        pytest.skip("pdflatex no está instalado")
    panel = _panel(qtbot, core)
    ruta = panel.guardar_informe(str(tmp_path / "r.tex"), "")
    out = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", ruta.name],
                         cwd=tmp_path, capture_output=True, timeout=120)
    assert out.returncode == 0 and (tmp_path / "r.pdf").exists()


def test_latex_compila_con_todos_los_simbolos_declarados_en_el_texto(svc, tmp_path):
    """Hallazgo de esta pasada: un informe con «✔» (sello) o «Ω» no compilaba con pdflatex."""
    import shutil
    import subprocess
    if shutil.which("pdflatex") is None:
        pytest.skip("pdflatex no está instalado")
    from academic_core.domain.circuits.circuits.salidas import _UNICODE_LATEX
    simbolos = "".join(_UNICODE_LATEX)
    tex = svc.informe_practica("P", "div", "latex", enunciado=f"Símbolos: {simbolos}",
                               metodo=f"✔ ≈ Ω {simbolos}")
    (tmp_path / "s.tex").write_text(tex, encoding="utf-8", newline="\n")
    out = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "s.tex"],
                         cwd=tmp_path, capture_output=True, timeout=120)
    assert out.returncode == 0, out.stdout[-600:]
    assert (tmp_path / "s.pdf").read_bytes().startswith(b"%PDF")


def test_cada_simbolo_declarado_falla_sin_la_declaracion(tmp_path):
    """Contraejemplo: sin el preámbulo, pdflatex aborta con cada uno de los símbolos que no
    conoce (`inputenc`): demuestra que la declaración hace falta y no es decorativa."""
    import shutil
    import subprocess
    if shutil.which("pdflatex") is None:
        pytest.skip("pdflatex no está instalado")
    pre = ("\\documentclass{article}\\usepackage[utf8]{inputenc}\\usepackage[T1]{fontenc}"
           "\\begin{document}✔\\end{document}")
    (tmp_path / "n.tex").write_text(pre, encoding="utf-8")
    out = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "n.tex"],
                         cwd=tmp_path, capture_output=True, timeout=120)
    assert out.returncode != 0


def test_la_papelera_de_la_sincronizacion_por_el_menu(qtbot, core, svc, tmp_path, monkeypatch):
    """Un borrado que llega del otro equipo deja el proyecto en la papelera y el menú lo
    recupera (con su contenido exacto) y lo dice cuando no hay nada."""
    from academic_core.domain import sync as S
    from academic_core.ui import circuits_archivos as CA
    from PySide6.QtWidgets import QInputDialog
    panel = _panel(qtbot, core)
    mensajes = []
    monkeypatch.setattr(CA, "information", lambda p, t, m: mensajes.append((t, m)))
    panel.archivos.papelera_dialogo()
    assert mensajes == [("Papelera de la sincronización",
                         "No hay proyectos borrados por la sincronización.")]
    # el otro equipo recibe P y lo borra; aquí se ve el borrado
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "otro")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    otro = AcademicApp(Settings.load()); otro.settings.ensure_dirs()
    core.sync.synchronize(S.export_snapshot(core.sync.export_local(1000), core.sync.device_id, 1000),
                          now_ms=1000)                       # (persiste el estado de P aquí)
    antes = svc.exportar_proyecto("P")
    otro.sync.synchronize(S.export_snapshot(core.sync.export_local(1100), core.sync.device_id, 1100),
                          now_ms=1100)
    assert otro.engineering.exportar_proyecto("P") == antes
    otro.engineering.repo.delete_project_cascade("P")
    snap_borrado = S.export_snapshot(otro.sync.export_local(1200), otro.sync.device_id, 1200)
    res = core.sync.synchronize(snap_borrado, now_ms=1300)
    assert res["rechazados"] == [] and svc.repo.get_project("P") is None
    panel.refresh_projects()
    assert panel.archivos.papelera() == [{"nombre": "P"}]
    mensajes.clear()
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: ("P", True)))
    panel.archivos.papelera_dialogo()
    assert mensajes and mensajes[0][0] == "Proyecto recuperado"
    assert svc.exportar_proyecto("P") == antes and panel.archivos.papelera() == []
    assert "P" in panel._pnames


def test_importar_raw_de_ltspice_con_step_dibuja_cada_paso(qtbot, core, svc, tmp_path, monkeypatch):
    """2026-11-28: el `.raw` de LTspice ya no se rechaza; con `.step` se dibujan todos los pasos."""
    from tests.test_circuits_ci15_raw_ltspice import TRAN_VARS, escribe
    panel = _panel(qtbot, core)
    filas = [(0.0, 0, 0), (1e-3, 1, 0), (0.0, 0, 0), (1e-3, 2, 0)]
    ruta = tmp_path / "lt.raw"
    ruta.write_bytes(escribe("Transient Analysis", "real forward stepped", TRAN_VARS, filas,
                             sobra=struct.pack("<dff", 0.0, 0.0, 0.0)))
    from academic_core.ui import circuits_archivos as CA
    monkeypatch.setattr(CA, "QFileDialog", type("F", (), {
        "getOpenFileName": staticmethod(lambda *a, **k: (str(ruta), ""))}))
    from academic_core.ui import dialogs
    vistos = []
    monkeypatch.setattr(dialogs.DialogFrame, "exec", lambda self: vistos.append(self) or 0)
    panel.archivos.importar_raw_dialogo()
    assert len(vistos) == 1 and vistos[0].plot.accessibleName() == "Resultados importados de LTspice"
    nombres = [c.nombre for c in vistos[0].plot.curvas]
    assert "V(out) (paso 1)" in nombres and "V(out) (paso 2)" in nombres
