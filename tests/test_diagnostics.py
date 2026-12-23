# SPDX-License-Identifier: MIT
"""Errores no controlados: quedan en el log y se avisan una vez."""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest
from PySide6.QtWidgets import QPushButton

from academic_core import diagnostics
from academic_core.ui import error_notice


def _log(carpeta: Path) -> str:
    return (carpeta / diagnostics.LOG_NAME).read_text(encoding="utf-8")


@pytest.mark.qt_no_exception_capture
def test_fallo_en_un_boton_sin_consola_se_registra_y_se_avisa(qtbot, tmp_path, monkeypatch):
    avisos = []
    monkeypatch.setattr(error_notice.dialogs, "show_message", lambda *a: avisos.append(a))
    notice = error_notice.ErrorNotice()
    quitar = diagnostics.install(tmp_path, notice)
    monkeypatch.setattr(sys, "stderr", None)  # como el .exe con console=False
    try:
        boton = QPushButton()
        qtbot.addWidget(boton)
        boton.clicked.connect(lambda: 1 / 0)
        boton.click()
        boton.click()
        qtbot.waitUntil(lambda: bool(avisos), timeout=2000)
        qtbot.wait(50)
    finally:
        quitar()
    assert len(avisos) == 1  # mismo error y línea: un solo aviso
    assert _log(tmp_path).count("ZeroDivisionError") == 2  # el log sí guarda los dos


def test_fallo_en_otro_hilo_y_sin_carpeta_personal(tmp_path):
    firmas = []
    quitar = diagnostics.install(tmp_path, lambda firma, ruta: firmas.append(firma))
    try:
        def falla():
            raise ValueError(f"fichero en {Path.home() / 'x.txt'}")
        hilo = threading.Thread(target=falla)
        hilo.start()
        hilo.join()
    finally:
        quitar()
    texto = _log(tmp_path)
    assert firmas and firmas[0].startswith("ValueError@")
    assert "<home>" in texto and str(Path.home() / "x.txt") not in texto


@pytest.mark.qt_no_exception_capture
def test_un_aviso_que_falla_no_rompe_y_quitar_restaura(tmp_path):
    antes = (sys.excepthook, threading.excepthook)

    def avisar(firma, ruta):
        raise RuntimeError("sin pantalla")

    quitar = diagnostics.install(tmp_path, avisar)
    try:
        sys.excepthook(KeyError, KeyError("a"), None)
    finally:
        quitar()
    assert "no se pudo mostrar el aviso" in _log(tmp_path)
    assert (sys.excepthook, threading.excepthook) == antes


@pytest.mark.qt_no_exception_capture
def test_carpeta_no_escribible_no_impide_arrancar(tmp_path):
    fichero = tmp_path / "ocupado"
    fichero.write_text("x")
    firmas = []
    quitar = diagnostics.install(fichero / "logs", lambda f, r: firmas.append(f))
    try:
        sys.excepthook(TypeError, TypeError("t"), None)
    finally:
        quitar()
    assert firmas == ["TypeError@?"]
