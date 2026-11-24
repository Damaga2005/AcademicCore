# SPDX-License-Identifier: MIT
"""CI-16 A1 (§17.7, §20.3.11): el flujo principal de Circuitos, **solo con el teclado**.

La prueba no llama a ningún método de la página ni hace clic: solo envía teclas (Tab, Mayús+Tab,
Espacio, flechas, letras, Intro y Escape) al control que tiene el foco, como haría alguien sin
ratón, y lee lo que la ventana muestra. El flujo es:

1. desde la página «Circuitos», Tab hasta «Nuevo proyecto», Espacio, escribir el nombre, Intro;
2. Tab hasta la lista «Proyectos», flecha abajo para elegir el proyecto;
3. Tab hasta «Nuevo circuito», Espacio, nombre, Intro (el circuito queda elegido);
4. tres veces «Añadir componente»: elegir el tipo escribiendo su letra en el desplegable, Intro,
   rellenar referencia, nudos y valor con Tab entre campos, Intro (V1 = 10 V, R1 = R2 = 1 kΩ, un
   divisor);
5. Tab hasta «Menú Análisis», Espacio, flechas hasta «Punto de trabajo…», Intro;
6. leer el resultado en el diálogo y cerrarlo con Escape;
7. el foco vuelve a la página (no se queda en un diálogo cerrado ni se pierde).

El valor esperado, V(out) = 5 V, sale **a mano** del divisor (10 V · 1 kΩ / 2 kΩ), no del motor.

También comprueba que Tab recorre la ventana **sin trampas**: desde la página, dando la vuelta
entera, el foco vuelve a la página. **Defecto hallado y corregido** al escribir esta prueba: la
barra de pestañas oculta de la pila de páginas era el *focus proxy* de esa pila; como no podía
tomar el foco, Tab se quedaba para siempre en el área de desplazamiento de la página (con el
código anterior falla `test_tab_da_la_vuelta_sin_trampas`).

Qué **no** demuestra:
- el punto de partida es la página ya abierta (`navigate_to`); llegar a ella con el teclado desde la
  barra lateral no se recorre aquí;
- el resto de acciones de la página (más de 60 diálogos), el lienzo con el ratón, la importación
  ni la exportación: solo este flujo;
- que funcione con un lector de pantalla real (A16) ni en Windows o macOS reales: se ejecuta con
  Qt `offscreen`, que entrega el foco y las teclas como una pantalla, pero no es una. En
  `offscreen`, al cerrarse un diálogo modal nadie reactiva la ventana principal (en un escritorio
  lo hace el gestor de ventanas); la prueba la reactiva (`activateWindow`) sin mover el foco;
- que el flujo sea **cómodo**: se cuentan las pulsaciones, pero no hay umbral.
"""

from __future__ import annotations

import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLineEdit, QMenu

MAX_TAB = 120          # pulsaciones de Tab antes de dar un control por inalcanzable


@pytest.fixture()
def win(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    w = AcademicMainWindow(core)
    w.resize(1440, 900)
    w.show()
    w.activateWindow()
    qapp.processEvents()
    w.navigate_to("engineering/circuits")
    qapp.processEvents()
    w.engineering_panel.setFocus(Qt.FocusReason.OtherFocusReason)
    qapp.processEvents()
    yield w
    w.close()


class Teclado:
    """Solo teclas al control con el foco; cuenta las pulsaciones."""

    def __init__(self, app, ventana):
        self.app = app
        self.ventana = ventana
        self.pulsaciones = 0

    def foco(self):
        if QApplication.activeWindow() is None and QApplication.activeModalWidget() is None:
            # Qt `offscreen` no reactiva la ventana al cerrarse un diálogo modal; en un escritorio
            # lo hace el gestor de ventanas. Se reactiva la ventana, no se mueve el foco: vuelve
            # el control que lo tenía dentro de ella (`QWidget.focusWidget`).
            self.ventana.activateWindow()
            self.app.processEvents()
        return QApplication.focusWidget()

    def tecla(self, key, mod=Qt.KeyboardModifier.NoModifier):
        w = QApplication.activePopupWidget() or self.foco()
        assert w is not None, "nadie tiene el foco: el teclado no llega a ningún sitio"
        QTest.keyClick(w, key, mod)
        self.pulsaciones += 1
        self.app.processEvents()

    def escribe(self, texto):
        w = self.foco()
        QTest.keyClicks(w, texto)
        self.pulsaciones += len(texto)
        self.app.processEvents()

    def tab_hasta(self, nombre, tipo=None):
        """Tab hasta el control visible y activo cuyo nombre accesible o texto es `nombre`."""
        for _ in range(MAX_TAB):
            w = self.foco()
            if w is not None and w.isVisible() and w.isEnabled() and (
                    tipo is None or isinstance(w, tipo)) and nombre in (
                    w.accessibleName(), getattr(w, "text", lambda: "")()):
                return w
            self.tecla(Qt.Key.Key_Tab)
        raise AssertionError(f"«{nombre}» no se alcanza con Tab en {MAX_TAB} pulsaciones")


def cuando_aparezca(app, pred, accion, plazo_ms=20000):
    """Ejecuta `accion(widget)` en cuanto haya un diálogo modal o menú que cumpla `pred`.

    Hace falta porque `exec()` de un diálogo modal no vuelve hasta que se cierra: las teclas se
    envían desde dentro de su bucle de eventos, igual que las recibiría de una persona.
    """
    estado = {"hecho": False, "error": None, "t": 0}

    def mira():
        w = QApplication.activePopupWidget() or QApplication.activeModalWidget()
        foco = QApplication.focusWidget()
        # se espera a que la ventana nueva tenga el foco, como espera una persona a verla (un
        # menú emergente no toma el foco: recibe las teclas mientras está abierto)
        listo = isinstance(w, QMenu) or (foco is not None and w is not None and w.isAncestorOf(foco))
        if w is not None and pred(w) and listo:
            estado["hecho"] = True
            try:
                accion(w)
            except BaseException as e:  # noqa: BLE001 — se relanza fuera del bucle modal
                estado["error"] = e
                w.close()
            return
        estado["t"] += 20
        if estado["t"] < plazo_ms:
            QTimer.singleShot(20, mira)

    QTimer.singleShot(0, mira)
    return estado


def _comprueba(estado):
    if estado["error"] is not None:
        raise estado["error"]
    assert estado["hecho"], "el diálogo esperado no llegó a abrirse"


def _es_dialogo(titulo):
    return lambda w: isinstance(w, QDialog) and w.windowTitle() == titulo


def test_tab_da_la_vuelta_sin_trampas(win, qapp):
    """Desde la página, Tab sale de ella y vuelve: ningún control retiene el foco."""
    t = Teclado(qapp, win)
    pagina = win.engineering_panel
    salio = False
    for _ in range(MAX_TAB):
        t.tecla(Qt.Key.Key_Tab)
        dentro = pagina.isAncestorOf(t.foco())
        if not dentro:
            salio = True
        elif salio:
            return
    raise AssertionError("Tab no vuelve a la página: hay una trampa de teclado en la ventana")


def test_el_flujo_principal_solo_con_teclado(win, qapp):
    t = Teclado(qapp, win)
    pagina = win.engineering_panel

    # 1. Nuevo proyecto
    def nombre(texto):
        def accion(dlg):
            assert isinstance(t.foco(), QLineEdit) and dlg.isAncestorOf(t.foco())
            t.escribe(texto)
            t.tecla(Qt.Key.Key_Return)
        return accion

    t.tab_hasta("Nuevo proyecto")
    e = cuando_aparezca(qapp, _es_dialogo("Nuevo proyecto"), nombre("Divisor"))
    t.tecla(Qt.Key.Key_Space)
    _comprueba(e)
    assert pagina._pnames == ["Divisor"]

    # 2. elegir el proyecto en la lista
    t.tab_hasta("Proyectos")
    t.tecla(Qt.Key.Key_Down)
    if pagina.project is None:          # la lista empieza sin fila actual: Abajo elige la primera
        t.tecla(Qt.Key.Key_Home)
    assert pagina.project == "Divisor"

    # 3. Nuevo circuito
    t.tab_hasta("Nuevo circuito")
    e = cuando_aparezca(qapp, _es_dialogo("Nuevo circuito"), nombre("c1"))
    t.tecla(Qt.Key.Key_Space)
    _comprueba(e)
    assert pagina.circuit_name == "c1"

    # 4. tres componentes
    def componente(letra, campos):
        def segundo(dlg):
            for i, valor in enumerate(campos):
                if i:
                    t.tecla(Qt.Key.Key_Tab)
                if valor is None:              # se deja lo que propone (la referencia)
                    continue
                t.tecla(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
                t.escribe(valor)
            t.tecla(Qt.Key.Key_Return)

        def primero(dlg):
            t.escribe(letra)               # el desplegable salta al tipo que empieza por la letra
            estado["segundo"] = cuando_aparezca(qapp, _es_dialogo("Añadir componente"), segundo)
            t.tecla(Qt.Key.Key_Return)

        estado = {}
        t.tab_hasta("Añadir componente")
        e = cuando_aparezca(qapp, _es_dialogo("Añadir componente"), primero)
        t.tecla(Qt.Key.Key_Space)
        _comprueba(e)
        _comprueba(estado["segundo"])

    componente("V", [None, "in", "0", "10 V"])
    componente("R", [None, "in", "out", "1 kohm"])
    componente("R", [None, "out", "0", "1 kohm"])
    circuito = pagina._view_circuit()
    assert sorted(c.ref for c in circuito.components) == ["R1", "R2", "V1"]

    # 5. Análisis → Punto de trabajo…
    leido = {}

    def resultado(dlg):
        leido["texto"] = dlg.text.toPlainText()
        t.tecla(Qt.Key.Key_Escape)

    def menu(m):
        for _ in range(len(m.actions()) + 1):
            if m.activeAction() is not None and m.activeAction().text() == "Punto de trabajo…":
                break
            t.tecla(Qt.Key.Key_Down)
        assert m.activeAction().text() == "Punto de trabajo…"
        leido["dialogo"] = cuando_aparezca(qapp, _es_dialogo("Punto de trabajo"), resultado)
        t.tecla(Qt.Key.Key_Return)

    t.tab_hasta("Menú Análisis")
    e = cuando_aparezca(qapp, lambda w: isinstance(w, QMenu), menu)
    t.tecla(Qt.Key.Key_Space)
    _comprueba(e)
    _comprueba(leido["dialogo"])

    # 6. el resultado: V(out) = 10 V · 1 kΩ / (1 kΩ + 1 kΩ) = 5 V, calculado a mano
    lineas = {l.strip() for l in leido["texto"].splitlines()}
    assert "V(out) = 5" in lineas and "V(in) = 10" in lineas, leido["texto"]
    assert "I(R1) = 1/200" in lineas          # 10 V / 2 kΩ = 5 mA, también a mano

    # 7. el foco vuelve a la página
    qapp.processEvents()
    assert QApplication.activeModalWidget() is None
    assert pagina.isAncestorOf(t.foco()) or t.foco() is pagina
    assert t.pulsaciones > 0
