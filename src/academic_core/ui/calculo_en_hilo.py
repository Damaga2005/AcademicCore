# SPDX-License-Identifier: MIT
"""CI-16 E10 (§19.2): un cálculo de la página «Circuitos» fuera del hilo de la interfaz.

`calcula(padre, titulo, fn, *args, **kwargs)` corre `fn` en un `ServiceWorker` con el plazo de
`application.plazo` (60 s) y devuelve su resultado, o relanza su excepción, **como una llamada
normal**: el código que llama no cambia de forma. Mientras tanto un bucle de eventos local mantiene
viva la ventana (se repinta, no se congela) y un diálogo modal con «Cancelar» impide empezar otra
acción. El diálogo solo aparece si el cálculo pasa de `APARECE_MS`, para que lo rápido no parpadee.

Un cálculo detenido llega como `SimulacionTiempoAgotado` (AC-SIM-003) o `SimulacionCancelada`
(AC-SIM-004), que el `except Exception` de quien llama presenta con `show_ui_error`.
"""

from __future__ import annotations

from PySide6.QtCore import QEventLoop, Qt, QThreadPool, QTimer
from PySide6.QtWidgets import QProgressDialog

from academic_core.application import plazo as P
from academic_core.ui.workers import ServiceWorker

#: el diálogo de «calculando» aparece si el cálculo dura más que esto
APARECE_MS = 400


def calcula(padre, titulo: str, fn, *args, **kwargs):
    plazo_s = P.MAX_OPERACION_S
    detenedor = P.Detenedor()
    worker = ServiceWorker(fn, *args, **kwargs).limita(plazo_s, detenedor)
    salida: dict = {}
    bucle = QEventLoop()

    def acabado(valor):
        salida["valor"] = valor
        bucle.quit()

    def fallido(exc):
        salida["error"] = exc
        bucle.quit()

    worker.signals.finished.connect(acabado)
    worker.signals.failed.connect(fallido)
    dialogo = QProgressDialog(f"{titulo}: calculando… (se detiene sola a los {plazo_s:g} s)",
                              "Cancelar", 0, 0, padre)
    dialogo.setWindowTitle(titulo)
    dialogo.setAccessibleName(f"{titulo}: cálculo en curso")
    dialogo.setWindowModality(Qt.WindowModality.WindowModal)
    # el auto-mostrar de QProgressDialog depende de setValue, que una espera sin fin no llama
    dialogo.setMinimumDuration(10**9)
    aparece = QTimer(dialogo)
    aparece.setSingleShot(True)
    aparece.timeout.connect(dialogo.show)
    dialogo.setAutoClose(False)
    dialogo.setAutoReset(False)
    dialogo.canceled.connect(detenedor.cancelar)
    calcula.ultimo_dialogo = dialogo          # para las pruebas
    QThreadPool.globalInstance().start(worker)
    aparece.start(APARECE_MS)
    try:
        if not salida:                        # las señales cruzan de hilo en cola: llegan aquí
            bucle.exec()
    finally:
        aparece.stop()
        dialogo.canceled.disconnect(detenedor.cancelar)   # cerrar no es cancelar
        dialogo.close()
        dialogo.deleteLater()
    if "error" in salida:
        raise salida["error"]
    hechos = getattr(padre, "calculos_hechos", None)
    if isinstance(hechos, list):              # CI-16 G2: el tutorial sabe que se ha simulado
        hechos.append(titulo)
    return salida["valor"]


calcula.ultimo_dialogo = None


def fila_de_cancelar(boton):
    """La fila «Calculando… [Cancelar]» de Análisis y Laboratorio (CI-16 E10).

    Va en el cuerpo de la página, no en la cabecera: las acciones de la cabecera las fija §8.3
    (`test_single_primary`). Empieza oculta; la página la muestra solo mientras ejecuta.
    """
    from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget
    fila = QWidget()
    caja = QHBoxLayout(fila)
    caja.setContentsMargins(0, 0, 0, 0)
    aviso = QLabel("Calculando… se detiene sola a los 60 s.")
    aviso.setAccessibleName("Cálculo en curso")
    caja.addWidget(aviso)
    caja.addWidget(boton)
    caja.addStretch(1)
    fila.setVisible(False)
    return fila
