"""DL-13 (§16.3): cálculos largos en un hilo, con avance y cancelación.

Dominio: ``domain/digital/control.py`` (``bajo_control``/``comprobar``/``Cancelado``)
alcanza la reducción algebraica y Quine-McCluskey. Interfaz: la pestaña «Álgebra»
calcula en un hilo; lo rápido se pinta antes de volver y lo lento se puede cancelar.

La pestaña «Karnaugh y síntesis» hace lo mismo con «Síntesis», «Multisalida» y «Otras
realizaciones» (``digital_lab.controlado``); Petrick consulta el control también dentro
de su absorción, que es cuadrática.

No prueba: la latencia de la cancelación en otras máquinas (se mide aquí con un margen
amplio), ni el botón «Resolver» del mapa ni «Tus grupos» (siguen en el hilo de la
interfaz; el mapa llega a 6 variables).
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
    """Una función de 8 variables que el álgebra tarda en reducir: 192 s y error antes del
    corte 5 de DL-13; ~10 s después (237 pasos), tiempo de sobra para cancelarla."""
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
    assert time.perf_counter() - t0 < 60
    assert [k for e, k in pasos if e == "álgebra"][:3] == [1, 2, 3]


def test_cancelar_quine_mccluskey_por_el_control_comun():
    # la función de 10 variables de R2 (≈21 600 nodos): se cancela en el 2.º aviso
    rr = random.Random(10)
    unos = [i for i in range(1024) if rr.random() < 0.4]
    dc = [i for i in range(1024) if i not in unos and rr.random() < 0.1]
    vistos = []
    control = Control(cancelar=lambda: len(vistos) >= 2,
                      progreso=lambda e, k: vistos.append((e, k)))
    t0 = time.perf_counter()
    with bajo_control(control), pytest.raises(Cancelado):
        quine_mccluskey(10, unos, dc)
    assert time.perf_counter() - t0 < 15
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
    assert time.perf_counter() - t0 < 5             # vuelve sin esperar al cálculo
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


# -- Karnaugh y síntesis: síntesis, multisalida y otras realizaciones ------------------------

def _multi_lenta() -> str:
    """Dos salidas de 8 variables: la multisalida tarda unos 2 minutos (medido: 118-132 s)."""
    return _lenta(8, 1026) + "\n" + _lenta(8, 1027).replace("F(", "G(", 1)


def test_controlado_cancela_la_multisalida_a_tiempo():
    """Sin hueco largo entre dos consultas: el peor medido aquí fue 0,38 s (antes de los
    puntos de cancelación en la absorción de Petrick, 9,6 s)."""
    t0 = time.perf_counter()
    ultimo, hueco, etapas = [t0], [0.0], set()

    def cancelar():
        ahora = time.perf_counter()
        hueco[0] = max(hueco[0], ahora - ultimo[0])
        ultimo[0] = ahora
        return ahora - t0 > 8

    with pytest.raises(Cancelado):
        digital_lab.controlado(digital_lab.multisalida, _multi_lenta(), cancelar=cancelar,
                               progreso=lambda e, k: etapas.add(e))
    assert time.perf_counter() - t0 < 8 + 5
    assert hueco[0] < 3, hueco[0]                     # margen amplio para CI
    assert "multisalida" in etapas


def test_controlado_devuelve_lo_mismo_que_sin_control():
    texto = "F(A,B,C,D) = Σm(0,2,5,7,8,10,13,15)"
    assert digital_lab.controlado(digital_lab.multisalida, texto) == digital_lab.multisalida(texto)
    a = digital_lab.controlado(digital_lab.sintesis, texto, "nand")
    b = digital_lab.sintesis(texto, "nand")
    assert (a.explicacion, a.avisos) == (b.explicacion, b.avisos)


@pytest.fixture
def kvista(qtbot):
    from academic_core.ui.digital_karnaugh_view import DigitalKarnaughView
    v = DigitalKarnaughView()
    qtbot.addWidget(v)
    yield v
    if v.calculando():
        v.cancelar()
        qtbot.waitUntil(lambda: not v.calculando(), timeout=30000)


def test_karnaugh_sintesis_rapida_se_pinta_antes_de_volver(kvista):
    kvista.entrada.setText("F(A,B,C) = Σm(3,5,6,7)")
    kvista.sintetizar()
    assert not kvista.calculando()
    assert "AB" in kvista.sint_txt.toPlainText() and kvista.btn_editor.isEnabled()
    assert kvista.btn_sint.isEnabled() and not kvista.btn_sint_cancelar.isEnabled()


def test_karnaugh_errores_siguen_en_la_salida(kvista):
    kvista.multi_in.setPlainText("F(A,B) = Σm(1)\nG(A,C) = Σm(1)")
    kvista.minimizar_juntas()
    assert kvista.multi_out.toPlainText().startswith("✘ ")
    kvista.entrada.setText("esto no es una función")
    kvista.sintetizar()
    assert kvista.sint_txt.toPlainText().startswith("✘ ") and not kvista.btn_editor.isEnabled()


def test_karnaugh_multisalida_lenta_no_bloquea_y_se_cancela(kvista, qtbot):
    kvista.multi_in.setPlainText(_multi_lenta())
    t0 = time.perf_counter()
    kvista.minimizar_juntas()
    assert time.perf_counter() - t0 < 5
    assert kvista.calculando()
    assert not any(b.isEnabled() for b in (kvista.btn_sint, kvista.btn_multi, kvista.btn_real))
    assert kvista.btn_multi_cancelar.isEnabled()
    qtbot.waitUntil(lambda: "revisadas" in kvista.multi_out.toPlainText()
                    or "nodos" in kvista.multi_out.toPlainText(), timeout=60000)
    kvista.sintetizar()                                  # mientras calcula: no se lanza otro
    assert kvista.sint_txt.toPlainText() == ""
    t1 = time.perf_counter()
    kvista.btn_multi_cancelar.click()
    qtbot.waitUntil(lambda: not kvista.calculando(), timeout=30000)
    print(f"\ncancelación atendida en {time.perf_counter() - t1:.2f} s")
    assert kvista.multi_out.toPlainText() == "Cálculo cancelado."
    assert all(b.isEnabled() for b in (kvista.btn_sint, kvista.btn_multi, kvista.btn_real))
    assert not kvista.btn_multi_cancelar.isEnabled()
    kvista.multi_in.setPlainText("F(A,B) = Σm(1,3)\nG(A,B) = Σm(3)")   # y se puede seguir
    kvista.minimizar_juntas()
    assert not kvista.calculando() and "F" in kvista.multi_out.toPlainText()


def test_karnaugh_cancelar_tiene_nombres_accesibles(kvista):
    assert [b.accessibleName() for b in (kvista.btn_sint_cancelar, kvista.btn_multi_cancelar,
                                         kvista.btn_real_cancelar)] == [
        "Cancelar la síntesis", "Cancelar la multisalida", "Cancelar la realización"]


# -- DL-13 corte 25: «Resolver» y «Revisar mis grupos» también en un hilo ------------------
def _lento(*_a, **_k):
    """Un cálculo que no acaba hasta que se cancela (consulta el control como QM)."""
    from academic_core.domain.digital.control import comprobar
    k = 0
    while True:
        k += 1
        comprobar("qm", k)
        time.sleep(0.01)


def test_karnaugh_resolver_rapido_se_pinta_antes_de_volver(kvista):
    kvista.entrada.setText("F(A,B,C) = Σm(3,5,6,7)")
    kvista.resolver()
    assert not kvista.calculando()
    assert kvista.vista is not None and kvista.solucion.count() >= 1
    assert "certificada" in kvista.sello.text()
    kvista.grupos.setText("3,7; 5,7; 6,7")
    kvista.revisar()
    assert not kvista.calculando() and "Grupo 1" in kvista.veredicto.text()


def test_karnaugh_resolver_error_va_al_estado(kvista):
    kvista.entrada.setText("esto no es una función")
    kvista.resolver()
    assert kvista.vista is None and kvista.estado.text() and not kvista.estado.text().startswith("✘")
    kvista.revisar()
    assert kvista.veredicto.text().startswith("✘ ")


@pytest.mark.parametrize("accion,boton,salida", [
    ("resolver", "btn_resolver_cancelar", "estado"),
    ("revisar", "btn_revisar_cancelar", "veredicto"),
])
def test_karnaugh_resolver_y_revisar_lentos_no_bloquean_y_se_cancelan(
        kvista, qtbot, monkeypatch, accion, boton, salida):
    monkeypatch.setattr(digital_lab, "karnaugh", _lento)
    monkeypatch.setattr(digital_lab, "revisar", _lento)
    kvista.entrada.setText("F(A,B,C) = Σm(3,5,6,7)")
    t0 = time.perf_counter()
    getattr(kvista, accion)()
    assert time.perf_counter() - t0 < 5
    assert kvista.calculando()
    assert not any(b.isEnabled() for b in kvista._botones())
    assert getattr(kvista, boton).isEnabled()
    qtbot.waitUntil(lambda: "nodos" in getattr(kvista, salida).text(), timeout=30000)
    getattr(kvista, boton).click()
    qtbot.waitUntil(lambda: not kvista.calculando(), timeout=30000)
    assert "cancelado" in getattr(kvista, salida).text().lower()
    assert all(b.isEnabled() for b in kvista._botones()) and not getattr(kvista, boton).isEnabled()


def test_karnaugh_cancelar_resolver_y_revisar_con_nombre(kvista):
    assert kvista.btn_resolver_cancelar.accessibleName() == "Cancelar la resolución del mapa"
    assert kvista.btn_revisar_cancelar.accessibleName() == "Cancelar la revisión de tus grupos"
