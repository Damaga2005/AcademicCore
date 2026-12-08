"""DL-13 (§16.3): cálculos largos en un hilo, con avance y cancelación.

Dominio: ``domain/digital/control.py`` (``bajo_control``/``comprobar``/``Cancelado``)
alcanza la reducción algebraica y Quine-McCluskey. Interfaz: la pestaña «Álgebra»
calcula en un hilo; lo rápido se pinta antes de volver y lo lento se puede cancelar.

No prueba: la latencia de la cancelación en otras máquinas (se mide aquí con un margen
amplio) ni otras pestañas (Karnaugh llega a 6 variables y no usa el hilo).
"""
from __future__ import annotations

import os
import random
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from academic_core.application import digital_lab
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.control import (
    Cancelado,
    Control,
    bajo_control,
    comprobar,
)


def _lenta(n: int = 8, semilla: int = 1026) -> str:
    """Una función que el álgebra tarda minutos en reducir (medido: 192 s con 8 variables)."""
    rr = random.Random(semilla)
    unos = [i for i in range(1 << n) if rr.random() < 0.4]
    return f"F({','.join('ABCDEFGHIJKL'[:n])}) = Σm({','.join(map(str, unos))})"


# -- dominio -----------------------------------------------------------------------------

def test_sin_control_no_hace_nada():
    comprobar("qm", 5)                    # fuera de bajo_control: nada


def test_control_anidado_y_restaurado():
    vistos = []
    with bajo_control(Control(progreso=lambda e, k: vistos.append(("fuera", e, k)))):
        with bajo_control(Control(progreso=lambda e, k: vistos.append(("dentro", e, k)))):
            comprobar("x", 1)
        comprobar("x", 2)
    comprobar("x", 3)
    assert vistos == [("dentro", "x", 1), ("fuera", "x", 2)]


def test_el_control_es_de_cada_hilo():
    """Un cálculo en otro hilo no ve la cancelación de este."""
    resultado = []
    with bajo_control(Control(cancelar=lambda: True)):
        with pytest.raises(Cancelado):
            comprobar()
        h = threading.Thread(target=lambda: resultado.append(digital_lab.reducir("A + AB").final))
        h.start()
        h.join(30)
    assert resultado == ["A"]


def test_cancelar_la_reduccion_algebraica():
    pasos = []
    t0 = time.perf_counter()
    with pytest.raises(Cancelado):
        digital_lab.reducir_controlado(_lenta(), cancelar=lambda: len(pasos) >= 3,
                                       progreso=lambda e, k: pasos.append((e, k)))
    assert time.perf_counter() - t0 < 60            # sin cancelar tarda minutos
    assert [k for e, k in pasos if e == "álgebra"][:3] == [1, 2, 3]


def test_cancelar_quine_mccluskey_por_el_control_comun():
    rr = random.Random(1025)
    unos = [i for i in range(256) if rr.random() < 0.4]
    dc = [i for i in range(256) if i not in unos and rr.random() < 0.1]
    vistos = []
    control = Control(cancelar=lambda: len(vistos) >= 2,
                      progreso=lambda e, k: vistos.append((e, k)))
    with bajo_control(control), pytest.raises(Cancelado):
        quine_mccluskey(8, unos, dc)
    assert vistos and all(e == "qm" for e, _k in vistos)


# -- interfaz ----------------------------------------------------------------------------

@pytest.fixture
def vista(qtbot):
    from academic_core.ui.digital_boolean_view import DigitalBooleanView
    v = DigitalBooleanView()
    qtbot.addWidget(v)
    yield v
    if v._worker is not None:                       # no dejar hilos vivos
        v.cancelar()
        qtbot.waitUntil(lambda: v._worker is None, timeout=30000)


def test_lo_rapido_se_pinta_antes_de_volver(vista):
    vista.entrada.setText("A'BC + AB'C + ABC' + ABC")
    vista.simplificar()
    assert vista._worker is None and "F = AB + AC + BC" in vista.resultado.text()
    assert vista.btn.isEnabled() and not vista.btn_cancelar.isEnabled()


def test_lo_lento_no_bloquea_avanza_y_se_cancela(vista, qtbot):
    vista.entrada.setText(_lenta())
    t0 = time.perf_counter()
    vista.simplificar()
    assert time.perf_counter() - t0 < 5             # vuelve sin esperar los minutos
    assert vista._worker is not None
    assert not vista.btn.isEnabled() and vista.btn_cancelar.isEnabled()
    qtbot.waitUntil(lambda: "pasos del álgebra" in vista.estado.text(), timeout=30000)
    vista.simplificar()                              # mientras calcula: no se lanza otro
    t1 = time.perf_counter()
    vista.btn_cancelar.click()
    qtbot.waitUntil(lambda: vista._worker is None, timeout=30000)
    print(f"\ncancelación atendida en {time.perf_counter() - t1:.2f} s")
    assert vista.estado.text() == "Simplificación cancelada."
    assert vista.resultado.text() == "" and vista.lista.count() == 0
    assert vista.btn.isEnabled() and not vista.btn_cancelar.isEnabled()
    vista.entrada.setText("A + AB")                  # y se puede seguir
    vista.simplificar()
    assert vista.resultado.text().startswith("F = A ")


def test_cancelar_tiene_nombre_accesible(vista):
    assert vista.btn_cancelar.accessibleName() == "Cancelar la simplificación"
