# SPDX-License-Identifier: MIT
"""Ola 45 (§17.7): cronómetro opcional y ampliable del modo examen.

Oráculo: un reloj falso que la prueba mueve a mano; las cuentas esperadas
(restante, exceso, pausas, ampliaciones) se escriben aquí a partir de los
instantes que se fijan.
"""

from __future__ import annotations

import os
from decimal import Decimal as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.cronometro import Cronometro, formatea


class Reloj:
    def __init__(self):
        self.t = D(1000)

    def __call__(self):
        return self.t


def test_cuenta_pausa_amplia_y_no_bloquea():
    r = Reloj()
    c = Cronometro(600, r)
    assert not c.en_marcha and c.restante() == 600
    r.t += 50                                   # parado: no cuenta
    assert c.transcurrido() == 0
    c.arranca()
    r.t += D("100.5")
    assert c.transcurrido() == D("100.5") and c.restante() == D("499.5")
    c.pausa()
    r.t += 1000                                 # en pausa: no cuenta
    assert c.transcurrido() == D("100.5")
    c.arranca()
    r.t += 10
    c.arranca()                                 # arrancar dos veces no reinicia
    assert c.transcurrido() == D("110.5")
    assert c.exceso() == 0                      # antes del límite no hay exceso (ni negativo)
    r.t += 390
    assert c.restante() == D("99.5") and not c.agotado
    r.t += D("99.5")
    assert c.agotado and c.restante() == 0 and c.exceso() == 0     # justo en el límite
    r.t += 30
    assert c.exceso() == 30 and c.transcurrido() == D("630")       # sigue contando
    assert c.amplia(porcentaje=25) == 150                           # del límite inicial
    assert not c.agotado and c.restante() == 120
    assert c.amplia(segundos=60) == 60 and c.limite == 810
    assert c.ampliaciones == [150, 60]
    assert c.amplia(porcentaje=25) == 150                           # sigue siendo el 25 % de 600


def test_entradas_no_validas():
    for malo in (0, -5, "a", "inf", "nan"):
        with pytest.raises(EntradaInvalida):
            Cronometro(malo, Reloj())
    c = Cronometro(10, Reloj())
    for kw in ({}, {"segundos": 5, "porcentaje": 5}, {"segundos": 0}, {"porcentaje": -1}):
        with pytest.raises(EntradaInvalida):
            c.amplia(**kw)


def test_formatea():
    assert formatea(0) == "0:00" and formatea(D("0.2")) == "0:01"          # hacia arriba
    assert formatea(59) == "0:59" and formatea(60) == "1:00" and formatea(D("3599.01")) == "1:00:00"
    assert formatea(3661) == "1:01:01"
    with pytest.raises(EntradaInvalida):
        formatea(-1)


def test_pagina_transformar(qtbot):
    from academic_core.ui.schematic import TransformPage
    p = TransformPage()
    qtbot.addWidget(p)
    r = Reloj()
    p._reloj = r
    assert not p.crono_box.isVisibleTo(p)             # solo en el modo examen
    p.rep.setCurrentIndex(p.rep.findData("examen"))
    assert p.crono_box.isVisibleTo(p)
    assert p.cronometro is None and p.crono_txt.text() == "sin cronómetro"   # opcional: apagado
    assert not p.crono_mas.isEnabled()
    p.crono_min.setValue(2)
    p.crono_on.setChecked(True)
    assert p.cronometro.limite == 120 and not p.crono_min.isEnabled()
    r.t += 30
    p._crono_refresca()
    assert p.crono_txt.text() == "quedan 1:30"
    p.crono_pct.click()                                # +25 % de 2 min = 30 s
    assert "quedan 2:00 (ampliado 0:30)" == p.crono_txt.text()
    r.t += 200                                         # 230 s de 150: 80 s pasado
    p._crono_refresca()
    assert "tiempo agotado hace 1:20" in p.crono_txt.text() and "puedes seguir" in p.crono_txt.text()
    # no bloquea: los controles de la página siguen como estaban
    assert p.rep.isEnabled() and p.modo.isEnabled() and p.crono_mas.isEnabled()
    p.crono_mas.click()                                # +5 min después de agotarse: 450 − 230
    assert p.crono_txt.text().startswith("quedan 3:40")
    p.crono_pausa.click()
    r.t += 100
    p._crono_refresca()
    assert "en pausa" in p.crono_txt.text() and p.crono_txt.text().startswith("quedan 3:40")
    assert p.crono_pausa.text() == "Reanudar"
    p.crono_pausa.click()
    # salir del modo examen lo pausa y lo esconde
    p.rep.setCurrentIndex(p.rep.findData("manual"))
    assert not p.crono_box.isVisibleTo(p) and not p.cronometro.en_marcha
    r.t += 500
    p.rep.setCurrentIndex(p.rep.findData("examen"))
    p._crono_refresca()
    assert "quedan 3:40" in p.crono_txt.text()                     # la pausa no contó
    p.crono_on.setChecked(False)
    assert p.cronometro is None and p.crono_txt.text() == "sin cronómetro" and p.crono_min.isEnabled()


def test_nombres_accesibles(qtbot):
    from PySide6.QtWidgets import QCheckBox, QPushButton, QSpinBox
    from academic_core.ui.schematic import TransformPage
    p = TransformPage()
    qtbot.addWidget(p)
    for tipo in (QCheckBox, QPushButton, QSpinBox, type(p.crono_txt)):
        hijos = p.crono_box.findChildren(tipo)
        assert hijos
        for w in hijos:
            assert w.accessibleName(), w
